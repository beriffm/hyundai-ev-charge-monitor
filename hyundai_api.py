"""
Hyundai Bluelink EU API Client

Direct API access using a refresh token — no third-party library needed.
Handles token refresh, device registration, stamp generation, and
control token (PIN) authentication.

Tested with: Hyundai IONIQ 5, IONIQ 6 (EU region)
"""

import base64
import logging
import time
import uuid
import requests

logger = logging.getLogger(__name__)

# Hyundai EU Connected Car API
BASE_URL = "https://prd.eu-ccapi.hyundai.com:8080"
BASIC_AUTH = (
    "Basic NmQ0NzdjMzgtM2NhNC00Y2YzLTk1NTctMmExOTI5YTk0NjU0OktVe"
    "TQ5WHhQekxwTHVvSzB4aEJDNzdXNlZYaG10UVI5aVFobUlGampvWTRJcHhzVg=="
)
APP_ID = "1eba27d2-9a5b-4eba-8ec7-97eb6c62fb51"
CLIENT_ID = "6d477c38-3ca4-4cf3-9557-2a1929a94654"
STAMP_KEY = base64.b64decode(
    "RFtoRq/vDXJmRndoZaZQyfOot7OrIqGVFj96iY2WL3yyH5Z/pUvlUhqmCxD2t+D65SQ="
)


def generate_stamp() -> str:
    """Generate the Stamp header (XOR of AppID:timestamp with secret key)."""
    raw = f"{APP_ID}:{int(time.time() * 1000)}".encode("utf-8")
    length = min(len(STAMP_KEY), len(raw))
    result = bytes(STAMP_KEY[i] ^ raw[i] for i in range(length))
    return base64.b64encode(result).decode("utf-8")


class HyundaiAPI:
    """Hyundai Bluelink EU API client using refresh token authentication."""

    def __init__(self, refresh_token: str, pin: str):
        self.refresh_token = refresh_token
        self.pin = pin
        self.access_token = None
        self.control_token = None
        self.token_expires = 0
        self.control_expires = 0
        self.device_id = str(uuid.uuid4())
        self.vehicles = {}
        self._registered = False

    def _headers(self) -> dict:
        """Standard API headers with access token."""
        return {
            "Authorization": self.access_token,
            "ccsp-device-id": self.device_id,
            "ccsp-application-id": APP_ID,
            "Content-Type": "application/json",
            "Stamp": generate_stamp(),
            "offset": "1",
            "User-Agent": "okhttp/3.10.0",
        }

    def _control_headers(self) -> dict:
        """API headers with control token (required for vehicle data access)."""
        h = self._headers()
        h["Authorization"] = self.control_token
        return h

    # ─── Authentication ───────────────────────────────────

    def refresh_access_token(self):
        """Exchange refresh token for a new access token."""
        now = time.time()
        if self.access_token and now < self.token_expires:
            return  # Token still valid

        logger.info("Refreshing access token...")
        r = requests.post(
            f"{BASE_URL}/api/v1/user/oauth2/token",
            data=(
                f"grant_type=refresh_token"
                f"&redirect_uri=https://www.getpostman.com/oauth2/callback"
                f"&refresh_token={self.refresh_token}"
            ),
            headers={
                "Authorization": BASIC_AUTH,
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "okhttp/3.10.0",
            },
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()

        self.access_token = f"Bearer {data['access_token']}"
        self.token_expires = now + data.get("expires_in", 3600) - 60

        # Save rotated refresh token if provided
        new_rt = data.get("refresh_token")
        if new_rt and new_rt != self.refresh_token:
            logger.info("Refresh token rotated by server.")
            self.refresh_token = new_rt

        logger.info("Access token obtained.")

    def register_device(self):
        """Register this client as a device (required before vehicle access)."""
        if self._registered:
            return

        self.refresh_access_token()
        logger.info("Registering device...")

        push_id = uuid.uuid4().hex + uuid.uuid4().hex  # 64 hex chars

        r = requests.post(
            f"{BASE_URL}/api/v1/spa/notifications/register",
            json={
                "pushRegId": push_id,
                "pushType": "APNS",
                "uuid": self.device_id,
            },
            headers={
                "ccsp-service-id": CLIENT_ID,
                "Content-Type": "application/json;charset=UTF-8",
                "Host": "prd.eu-ccapi.hyundai.com:8080",
                "Connection": "Keep-Alive",
                "Accept-Encoding": "gzip",
                "User-Agent": "okhttp/3.10.0",
                "ccsp-application-id": APP_ID,
                "Stamp": generate_stamp(),
            },
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()

        # Server may assign a new device ID
        new_device_id = data.get("resMsg", {}).get("deviceId")
        if new_device_id:
            self.device_id = new_device_id

        self._registered = True
        logger.info("Device registered.")

    def get_control_token(self):
        """Authenticate with PIN to get control token (valid ~10 min)."""
        self.refresh_access_token()

        if self.control_token and time.time() < self.control_expires:
            return  # Still valid

        logger.info("Getting control token (PIN)...")
        r = requests.put(
            f"{BASE_URL}/api/v1/user/pin",
            json={"deviceId": self.device_id, "pin": self.pin},
            headers=self._headers(),
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()

        self.control_token = f"Bearer {data['controlToken']}"
        self.control_expires = time.time() + data.get("expiresTime", 600) - 30
        logger.info("Control token obtained.")

    # ─── Vehicle Data ─────────────────────────────────────

    def get_vehicles(self) -> dict:
        """Discover vehicles linked to the account."""
        self.refresh_access_token()
        self.register_device()

        r = requests.get(
            f"{BASE_URL}/api/v1/spa/vehicles",
            headers=self._headers(),
            timeout=15,
        )
        r.raise_for_status()

        vehicles = r.json().get("resMsg", {}).get("vehicles", [])
        self.vehicles = {}
        for v in vehicles:
            vid = v.get("vehicleId")
            self.vehicles[vid] = {
                "id": vid,
                "vin": v.get("vin", ""),
                "nickname": v.get("nickname", ""),
                "name": v.get("vehicleName", ""),
            }
            logger.info(f"Found: {v.get('nickname', '')} (VIN: {v.get('vin', vid)})")

        return self.vehicles

    def get_ev_status(self, vehicle_id: str) -> dict:
        """
        Get EV battery status from cached data (does NOT wake the car).

        Returns dict with:
            battery_level: int or None (percentage)
            is_charging: bool
            range_km: int or None (estimated range in km)
        """
        self.refresh_access_token()
        self.get_control_token()

        r = requests.get(
            f"{BASE_URL}/api/v2/spa/vehicles/{vehicle_id}/status/latest",
            headers=self._control_headers(),
            timeout=30,
        )
        r.raise_for_status()
        status_data = r.json().get("resMsg", {})

        # Navigate nested status structure
        vs = status_data.get("vehicleStatusInfo", {}).get(
            "vehicleStatus", status_data
        )
        ev = vs.get("evStatus", {})

        battery = ev.get("batteryStatus")
        charging = ev.get("batteryCharge", False)
        plugged = ev.get("batteryPlugin", 0) > 0

        # Extract driving range
        range_km = None
        drv = ev.get("drvDistance", [])
        if drv:
            rbf = drv[0].get("rangeByFuel", {})
            range_km = rbf.get("evModeRange", {}).get("value")
            if range_km is None:
                range_km = rbf.get("totalAvailableRange", {}).get("value")

        return {
            "battery_level": battery,
            "is_charging": charging or plugged,
            "range_km": range_km,
        }
