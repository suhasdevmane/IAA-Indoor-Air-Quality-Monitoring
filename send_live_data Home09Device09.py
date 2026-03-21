"""
Live Sensor Data Sender (Simulator)
====================================
Sends realistic dummy sensor readings to the IAA backend every N seconds
for testing the full pipeline: device registration, per-device table creation,
data ingestion, mould analysis, and dashboard updates.

Usage:
    # Send to localhost (default when SEND_TO_LOCAL = True):
    python send_live_data.py

    # Custom device & interval:
    python send_live_data.py --device-id a4f19c7e2b8d6a31 --interval 10

    Configure SEND_TO_LOCAL / SEND_TO_REMOTE at the top of this file
    to choose which servers receive the data.

Requirements:
    pip install requests
"""

import argparse
import math
import random
import signal
import sys
import time
from datetime import datetime

import requests

# ── Defaults ────────────────────────────────────────────────
# DEFAULT_DEVICE_ID = "00000000db5b17e8"   # this is real data in sample-device01
DEFAULT_DEVICE_ID = "00000000a5b5c5d5"     # this is dummy data 
DEFAULT_INTERVAL  = 30   # seconds between readings
DEFAULT_HOME_NAME = "Home09Device09"
DEFAULT_LAT       = 51.4894   # London latitude
DEFAULT_LNG       = -3.1784   # London longitude

# ===== USER CONFIGURATION =================================================
# Toggle each server on (True) or off (False)
SEND_TO_LOCAL  = False        # Send to localhost backend
SEND_TO_REMOTE = True       # Send to remote domain server

# Server URLs
URL_LOCAL  = "http://localhost:8000"
URL_REMOTE = "https://www.talk2futurebuildings.systems"
# ===========================================================================

# ── Realistic sensor value ranges (UK indoor winter) ────────
TEMP_BASE      = 20.0   # °C base indoor temperature
TEMP_AMPLITUDE = 3.0    # ±°C variation over 24h
RH_BASE        = 55.0   # % base relative humidity
RH_AMPLITUDE   = 15.0   # ±% over 24h
CO2_BASE       = 700    # ppm base CO2
CO2_AMPLITUDE  = 500    # ppm variation (spikes when occupied)
PM25_BASE      = 5.0    # µg/m³
PM25_SPIKE     = 25.0   # cooking / window open spike

running = True


def signal_handler(sig, frame):
    global running
    print("\n[STOP] Stopping sender...")
    running = False


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


def generate_reading(device_id: str) -> dict:
    """Generate a single realistic sensor reading based on time-of-day."""
    now = datetime.utcnow()
    hour_frac = now.hour + now.minute / 60.0

    # Diurnal temperature curve: cooler at night, warmer during day
    temp = TEMP_BASE + TEMP_AMPLITUDE * math.sin((hour_frac - 6) * math.pi / 12)
    temp += random.gauss(0, 0.3)  # sensor noise
    temp = round(max(10, min(35, temp)), 1)

    # Humidity inversely correlated with temperature
    rh = RH_BASE - RH_AMPLITUDE * math.sin((hour_frac - 6) * math.pi / 12)
    rh += random.gauss(0, 2)
    rh = round(max(20, min(95, rh)), 1)

    # CO2: higher at night (room occupied, windows closed), lower during day
    co2 = CO2_BASE + CO2_AMPLITUDE * math.sin((hour_frac - 2) * math.pi / 12)
    co2 += random.gauss(0, 30)
    # Occasional spike (cooking, many people)
    if random.random() < 0.05:
        co2 += random.uniform(200, 600)
    co2 = round(max(400, min(3000, co2)))

    # PM values: mostly low, occasional spikes
    pm1 = round(max(0, random.gauss(2, 1)), 1)
    pm25 = round(max(0, PM25_BASE + random.gauss(0, 3)), 1)
    pm10 = round(max(0, pm25 + random.gauss(1, 2)), 1)
    if random.random() < 0.03:  # cooking event
        spike = random.uniform(10, PM25_SPIKE)
        pm25 = round(pm25 + spike, 1)
        pm10 = round(pm10 + spike * 1.2, 1)

    return {
        "device_id": device_id,
        "recorded_at": now.strftime("%Y-%m-%dT%H:%M:%S"),
        "pm1": pm1,
        "pm25": pm25,
        "pm10": pm10,
        "co2": float(co2),
        "temperature": temp,
        "humidity": rh,
    }


def ensure_device_registered(api_url: str, device_id: str, home_name: str,
                              lat: float, lng: float) -> bool:
    """Register the device if it doesn't already exist. Returns True on success."""
    try:
        r = requests.get(f"{api_url}/api/homes/{device_id}", timeout=10)
        if r.status_code == 200:
            print(f"[OK] Device {device_id} already registered")
            return True
    except requests.ConnectionError:
        print(f"[ERROR] Cannot connect to {api_url} -- is the backend running?")
        return False

    print(f"[REG] Registering device {device_id}...")
    try:
        r = requests.post(f"{api_url}/api/homes/", json={
            "device_id": device_id,
            "home_name": home_name,
            "latitude": lat,
            "longitude": lng,
        }, timeout=10)
        if r.status_code == 201:
            print(f"[OK] Device registered -- table readings_{device_id} created")
            return True
        else:
            print(f"[ERROR] Registration failed ({r.status_code}): {r.text[:200]}")
            return False
    except requests.ConnectionError:
        print(f"[ERROR] Cannot connect to {api_url}")
        return False


def send_reading(api_url: str, reading: dict) -> bool:
    """Send one reading via the HTTP API. Returns True on success."""
    try:
        r = requests.post(f"{api_url}/api/readings/", json=reading, timeout=10)
        if r.status_code == 201:
            return True
        else:
            print(f"  [WARN] API returned {r.status_code}: {r.text[:200]}")
            return False
    except requests.ConnectionError:
        print("  [WARN] Connection lost -- will retry next cycle")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Send simulated sensor readings to the IAA backend"
    )
    parser.add_argument("--device-id", default=DEFAULT_DEVICE_ID,
                        help=f"Device serial ID (default: {DEFAULT_DEVICE_ID})")
    parser.add_argument("--interval", type=int, default=DEFAULT_INTERVAL,
                        help=f"Seconds between readings (default: {DEFAULT_INTERVAL})")
    parser.add_argument("--home-name", default=DEFAULT_HOME_NAME,
                        help="Home display name for device registration")
    parser.add_argument("--lat", type=float, default=DEFAULT_LAT,
                        help="Latitude for device location")
    parser.add_argument("--lng", type=float, default=DEFAULT_LNG,
                        help="Longitude for device location")
    args = parser.parse_args()

    # Build list of API targets from toggles at top of file
    targets = []
    if SEND_TO_LOCAL:
        targets.append(("LOCAL", URL_LOCAL))
    if SEND_TO_REMOTE:
        targets.append(("REMOTE", URL_REMOTE))

    if not targets:
        print("[ERROR] Both SEND_TO_LOCAL and SEND_TO_REMOTE are False. Nothing to do.")
        sys.exit(1)

    print("=" * 56)
    print("  IAA Live Sensor Data Sender (Simulator)")
    print("=" * 56)
    print(f"  Device ID : {args.device_id}")
    for label, url in targets:
        print(f"  {label:8s} : {url}")
    print(f"  Interval  : {args.interval}s")
    print(f"  Location  : {args.lat}, {args.lng}")
    print("=" * 56)
    print()

    # Step 1: Register device on all targets
    for label, url in targets:
        print(f"[{label}] Checking registration at {url}")
        if not ensure_device_registered(url, args.device_id,
                                         args.home_name, args.lat, args.lng):
            print(f"[{label}] WARNING: Registration failed -- will still try sending")

    print()
    print(f">> Sending readings every {args.interval} seconds (Ctrl+C to stop)...")
    print()

    count = 0
    errors = {label: 0 for label, _ in targets}

    while running:
        reading = generate_reading(args.device_id)
        count += 1

        results = []
        for label, url in targets:
            ok = send_reading(url, reading)
            if not ok:
                errors[label] += 1
            results.append((label, ok))

        status = "  ".join(f"{l}:{'OK' if ok else 'FAIL'}" for l, ok in results)
        print(
            f"  [{count:5d}] {reading['recorded_at']}  "
            f"T={reading['temperature']:5.1f}C  "
            f"RH={reading['humidity']:4.1f}%  "
            f"CO2={reading['co2']:6.0f}ppm  "
            f"PM2.5={reading['pm25']:5.1f}ug/m3  "
            f"| {status}"
        )

        # Wait for the next interval (interruptible)
        for _ in range(args.interval * 10):
            if not running:
                break
            time.sleep(0.1)

    print()
    print(f"Session summary: {count} readings sent")
    for label, url in targets:
        print(f"   {label:8s}: {errors[label]} errors")
    print(f"   Check dashboards:")
    for label, url in targets:
        base = url.replace(':8000', ':3001')
        print(f"   - {label} app:  {base}")


if __name__ == "__main__":
    main()
