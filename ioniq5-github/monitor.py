#!/usr/bin/env python3
"""
Hyundai/Kia EV Charge Monitor

Checks your vehicle's charge level at configurable times via the
Bluelink/Kia Connect API and sends Telegram alerts if the car
isn't plugged in.
"""

import os
import sys
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from hyundai_api import HyundaiAPI
from notifications import send_notification

load_dotenv()

# ─── Logging ──────────────────────────────────────────────
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%d.%m.%Y %H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/charge-monitor.log', encoding='utf-8'),
    ],
)
logger = logging.getLogger(__name__)

# ─── Configuration ────────────────────────────────────────
TIMEZONE = ZoneInfo(os.getenv('TIMEZONE', 'Europe/Berlin'))

CONFIG = {
    'refresh_token': os.getenv('BLUELINK_REFRESH_TOKEN', ''),
    'pin': os.getenv('BLUELINK_PIN', ''),
    'vin': os.getenv('VEHICLE_VIN', ''),
    'min_charge': int(os.getenv('MIN_CHARGE_PERCENT', '80')),
    'check_hours': os.getenv('CHECK_HOURS', '22,23,0'),
    'repeat_alerts': os.getenv('REPEAT_ALERTS', 'true').lower() == 'true',
    'telegram_bot_token': os.getenv('TELEGRAM_BOT_TOKEN', ''),
    'telegram_chat_id': os.getenv('TELEGRAM_CHAT_ID', ''),
}

# ─── State ────────────────────────────────────────────────
last_alert_sent = None
api: HyundaiAPI = None
vehicle_id: str = None
vehicle_name: str = "EV"


def connect():
    """Connect to Bluelink and discover vehicles."""
    global api, vehicle_id, vehicle_name

    logger.info("Connecting to Hyundai Bluelink...")
    api = HyundaiAPI(
        refresh_token=CONFIG['refresh_token'],
        pin=CONFIG['pin'],
    )

    api.refresh_access_token()
    vehicles = api.get_vehicles()

    if not vehicles:
        raise RuntimeError("No vehicles found in account.")

    target_vin = CONFIG['vin']
    for vid, v in vehicles.items():
        if not target_vin or v.get('vin') == target_vin:
            vehicle_id = vid
            vehicle_name = v.get('nickname') or v.get('name') or 'EV'
            logger.info(f"Active vehicle: {vehicle_name} ({v['vin']})")
            return

    raise RuntimeError(f"Vehicle with VIN {target_vin} not found.")


def check_charge_status():
    """Check battery level and send alert if needed."""
    global last_alert_sent

    now = datetime.now(TIMEZONE).strftime('%d.%m.%Y %H:%M:%S')
    logger.info(f"--- Check started: {now} ---")

    try:
        ev = api.get_ev_status(vehicle_id)

        battery = ev['battery_level']
        charging = ev['is_charging']
        range_km = ev['range_km']

        logger.info(f"Battery: {battery}%" if battery is not None else "Battery: unknown")
        logger.info(f"Charging: {'YES' if charging else 'NO'}")
        if range_km:
            logger.info(f"Range: ~{range_km} km")

        # Unknown battery level
        if battery is None:
            logger.warning("Could not determine battery level!")
            send_notification(
                f"{vehicle_name} – Battery level unknown",
                f"Could not read battery level ({now}).\nPlease check manually.",
                CONFIG,
            )
            return

        # Battery sufficient
        if battery >= CONFIG['min_charge']:
            logger.info(f"Battery {battery}% >= {CONFIG['min_charge']}% – OK.")
            last_alert_sent = None
            return

        # Below minimum but charging
        if charging:
            logger.info(f"Battery {battery}% < {CONFIG['min_charge']}%, but charging – OK.")
            last_alert_sent = None
            return

        # ALERT: Below minimum and NOT charging
        logger.warning(f"Battery {battery}% < {CONFIG['min_charge']}% and NOT charging!")

        if last_alert_sent and not CONFIG['repeat_alerts']:
            logger.info("Repeat alert suppressed (REPEAT_ALERTS=false).")
            return

        msg_parts = [
            f"Battery: {battery}% (minimum: {CONFIG['min_charge']}%)",
            "Status: Not plugged in",
        ]
        if range_km:
            msg_parts.append(f"Range: ~{range_km} km")
        msg_parts += ["", "Please plug in the charger!", "", f"Checked: {now}"]

        send_notification(
            f"{vehicle_name} – Not charging!",
            "\n".join(msg_parts),
            CONFIG,
        )
        last_alert_sent = datetime.now(TIMEZONE)

    except Exception as e:
        logger.error(f"Error: {e}")
        if 'token' in str(e).lower() or '401' in str(e):
            try:
                api.refresh_access_token()
                logger.info("Token refreshed.")
            except Exception as re_err:
                logger.error(f"Token refresh failed: {re_err}")
                send_notification(
                    f"{vehicle_name} Monitor – Connection error",
                    f"Lost connection to Bluelink.\nError: {re_err}",
                    CONFIG,
                )


def main():
    logger.info("=" * 50)
    logger.info("  Hyundai/Kia EV Charge Monitor")
    logger.info("=" * 50)
    logger.info(f"Min charge:    {CONFIG['min_charge']}%")
    logger.info(f"Check hours:   {CONFIG['check_hours']}")
    logger.info(f"Repeat alerts: {'yes' if CONFIG['repeat_alerts'] else 'no'}")

    if not CONFIG['refresh_token'] or not CONFIG['pin']:
        logger.error("BLUELINK_REFRESH_TOKEN or BLUELINK_PIN missing in .env!")
        sys.exit(1)

    if not CONFIG['telegram_bot_token'] or not CONFIG['telegram_chat_id']:
        logger.warning("Telegram not configured – no notifications will be sent!")

    # Connect
    try:
        connect()
    except Exception as e:
        logger.error(f"Initial connection failed: {e}")
        sys.exit(1)

    # Run first check immediately
    logger.info("Running initial check...")
    check_charge_status()

    # Schedule recurring checks
    scheduler = BlockingScheduler(timezone=TIMEZONE)
    hours = [int(h.strip()) for h in CONFIG['check_hours'].split(',')]
    for hour in hours:
        scheduler.add_job(
            check_charge_status,
            CronTrigger(hour=hour, minute=0, timezone=TIMEZONE),
            id=f'check_{hour}',
            name=f'Check {hour:02d}:00',
        )
        logger.info(f"  Scheduled: {hour:02d}:00")

    logger.info("Waiting for next check time...")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down.")


if __name__ == '__main__':
    main()
