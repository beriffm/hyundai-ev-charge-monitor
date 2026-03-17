#!/usr/bin/env python3
"""
Quick status check — run manually to see current charge level.

Usage:
    python3 check_now.py
    docker exec ev-charge-monitor python3 check_now.py
"""

import os
import sys
import logging
from dotenv import load_dotenv
from hyundai_api import HyundaiAPI

load_dotenv()
logging.basicConfig(level=logging.WARNING, format='%(message)s')

token = os.getenv('BLUELINK_REFRESH_TOKEN', '')
pin = os.getenv('BLUELINK_PIN', '')
vin = os.getenv('VEHICLE_VIN', '')
min_charge = int(os.getenv('MIN_CHARGE_PERCENT', '80'))

if not token or not pin:
    print("Error: BLUELINK_REFRESH_TOKEN and BLUELINK_PIN must be set in .env")
    sys.exit(1)

print("\n🔋 EV Charge Status\n")

try:
    api = HyundaiAPI(refresh_token=token, pin=pin)
    api.refresh_access_token()
    vehicles = api.get_vehicles()

    for vid, v in vehicles.items():
        if vin and v.get('vin') != vin:
            continue

        ev = api.get_ev_status(vid)
        battery = ev['battery_level']
        charging = ev['is_charging']
        range_km = ev['range_km']

        print(f"  Vehicle:  {v['nickname']} ({v['vin']})")
        print(f"  Battery:  {battery}%")
        print(f"  Charging: {'Yes ⚡' if charging else 'No'}")
        if range_km:
            print(f"  Range:    ~{range_km} km")
        print(f"  Minimum:  {min_charge}%")
        print()

        if battery is not None and battery >= min_charge:
            print("  ✅ Battery level sufficient.")
        elif charging:
            print("  ⚡ Below minimum, but charging.")
        else:
            print("  ⚠️  NOT CHARGING! Battery below minimum.")

except Exception as e:
    print(f"  ❌ Error: {e}")
    sys.exit(1)

print()
