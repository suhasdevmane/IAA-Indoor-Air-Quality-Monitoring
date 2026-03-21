"""
Unified multi-device live data sender.

This script discovers all files matching:
    send_live_data Home*Device*.py
in the project root, extracts each device config, and sends readings to one API
endpoint in a continuous round-robin loop.

Behavior:
- Sends one device reading every N seconds (default: 5)
- Cycles through all discovered devices repeatedly
- Optionally auto-registers each device before streaming

Usage examples:
    python send_live_data_all_devices.py
    python send_live_data_all_devices.py --interval 5 --url https://www.talk2futurebuildings.systems
    python send_live_data_all_devices.py --no-register

Requirements:
    pip install requests
"""

from __future__ import annotations

import argparse
import glob
import math
import random
import re
import signal
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import requests

# Default target requested by user.
DEFAULT_URL = "https://www.talk2futurebuildings.systems"
SCRIPT_GLOB = "send_live_data Home*Device*.py"

# Realistic indoor ranges
TEMP_BASE = 20.0
TEMP_AMPLITUDE = 3.0
RH_BASE = 55.0
RH_AMPLITUDE = 15.0
CO2_BASE = 700
CO2_AMPLITUDE = 500
PM25_BASE = 5.0
PM25_SPIKE = 25.0

running = True


@dataclass
class DeviceConfig:
    source_file: str
    device_id: str
    home_name: str
    lat: float
    lng: float


@dataclass
class DeviceProfile:
    temp_base: float
    temp_amp: float
    rh_base: float
    rh_amp: float
    co2_base: float
    co2_amp: float
    pm_base: float
    pm_amp: float
    co2_spike_prob: float
    pm_spike_prob: float
    vent_quality: float
    noise_scale: float


def signal_handler(sig, frame):
    global running
    print("\n[STOP] Stopping sender...")
    running = False


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


def _extract_value(text: str, field: str) -> str | None:
    pattern = rf"^{field}\s*=\s*[\"']([^\"']+)[\"']"
    m = re.search(pattern, text, flags=re.MULTILINE)
    return m.group(1).strip() if m else None


def _extract_float(text: str, field: str) -> float | None:
    pattern = rf"^{field}\s*=\s*([-+]?\d+(?:\.\d+)?)"
    m = re.search(pattern, text, flags=re.MULTILINE)
    return float(m.group(1)) if m else None


def _device_order_key(path: str) -> tuple[int, str]:
    name = Path(path).stem
    m = re.search(r"Home(\d+)Device(\d+)", name)
    if not m:
        return (10_000, name)
    return (int(m.group(1)), name)


def load_devices_from_scripts(root: Path) -> list[DeviceConfig]:
    files = sorted(glob.glob(str(root / SCRIPT_GLOB)), key=_device_order_key)
    if not files:
        return []

    devices: list[DeviceConfig] = []
    seen_ids: set[str] = set()

    for f in files:
        txt = Path(f).read_text(encoding="utf-8", errors="ignore")
        device_id = _extract_value(txt, "DEFAULT_DEVICE_ID")
        home_name = _extract_value(txt, "DEFAULT_HOME_NAME")
        lat = _extract_float(txt, "DEFAULT_LAT")
        lng = _extract_float(txt, "DEFAULT_LNG")

        if not (device_id and home_name and lat is not None and lng is not None):
            print(f"[WARN] Skipping {Path(f).name}: missing defaults")
            continue

        device_id = device_id.lower()
        if device_id in seen_ids:
            print(f"[WARN] Duplicate device_id {device_id} in {Path(f).name}; skipping")
            continue

        seen_ids.add(device_id)
        devices.append(
            DeviceConfig(
                source_file=Path(f).name,
                device_id=device_id,
                home_name=home_name,
                lat=lat,
                lng=lng,
            )
        )

    return devices


def build_device_profile(device: DeviceConfig, idx: int) -> DeviceProfile:
    """Create deterministic per-device profile for richer cross-device deviation."""
    seed = int(device.device_id[-8:], 16) if len(device.device_id) >= 8 else (idx + 1) * 913
    rng = random.Random(seed)

    group = idx % 5
    if group == 0:
        # Cooler and better ventilated homes
        return DeviceProfile(
            temp_base=18.5 + rng.uniform(-0.8, 0.6),
            temp_amp=2.6 + rng.uniform(-0.6, 0.5),
            rh_base=47 + rng.uniform(-4, 5),
            rh_amp=12 + rng.uniform(-2.5, 2.5),
            co2_base=560 + rng.uniform(-80, 70),
            co2_amp=300 + rng.uniform(-60, 80),
            pm_base=3.5 + rng.uniform(-1.2, 1.5),
            pm_amp=2.8 + rng.uniform(-1.0, 1.2),
            co2_spike_prob=0.02,
            pm_spike_prob=0.015,
            vent_quality=1.2,
            noise_scale=0.8,
        )
    if group == 1:
        # Humid homes with intermittent damp patterns
        return DeviceProfile(
            temp_base=20.0 + rng.uniform(-1.0, 0.8),
            temp_amp=2.3 + rng.uniform(-0.5, 0.8),
            rh_base=66 + rng.uniform(-5, 6),
            rh_amp=17 + rng.uniform(-2, 4),
            co2_base=760 + rng.uniform(-120, 90),
            co2_amp=440 + rng.uniform(-80, 120),
            pm_base=6.0 + rng.uniform(-1.5, 2.0),
            pm_amp=4.2 + rng.uniform(-1.2, 2.2),
            co2_spike_prob=0.06,
            pm_spike_prob=0.04,
            vent_quality=0.85,
            noise_scale=1.05,
        )
    if group == 2:
        # High occupancy homes
        return DeviceProfile(
            temp_base=21.5 + rng.uniform(-1.2, 1.0),
            temp_amp=3.1 + rng.uniform(-0.8, 0.9),
            rh_base=56 + rng.uniform(-5, 5),
            rh_amp=14 + rng.uniform(-3, 4),
            co2_base=980 + rng.uniform(-130, 160),
            co2_amp=700 + rng.uniform(-120, 170),
            pm_base=7.5 + rng.uniform(-1.7, 2.6),
            pm_amp=5.3 + rng.uniform(-1.4, 2.6),
            co2_spike_prob=0.09,
            pm_spike_prob=0.05,
            vent_quality=0.72,
            noise_scale=1.12,
        )
    if group == 3:
        # Cleaner modern homes
        return DeviceProfile(
            temp_base=22.0 + rng.uniform(-0.7, 0.7),
            temp_amp=2.0 + rng.uniform(-0.3, 0.5),
            rh_base=49 + rng.uniform(-4, 4),
            rh_amp=10 + rng.uniform(-2, 2),
            co2_base=630 + rng.uniform(-90, 80),
            co2_amp=320 + rng.uniform(-80, 70),
            pm_base=2.8 + rng.uniform(-0.8, 1.0),
            pm_amp=2.2 + rng.uniform(-0.7, 1.0),
            co2_spike_prob=0.025,
            pm_spike_prob=0.012,
            vent_quality=1.1,
            noise_scale=0.75,
        )

    # Polluted/noisy environment profile
    return DeviceProfile(
        temp_base=19.8 + rng.uniform(-1.5, 1.3),
        temp_amp=3.5 + rng.uniform(-0.9, 1.2),
        rh_base=60 + rng.uniform(-6, 7),
        rh_amp=16 + rng.uniform(-3, 4),
        co2_base=860 + rng.uniform(-120, 140),
        co2_amp=610 + rng.uniform(-140, 160),
        pm_base=10.5 + rng.uniform(-2.5, 3.0),
        pm_amp=7.0 + rng.uniform(-2.0, 2.8),
        co2_spike_prob=0.08,
        pm_spike_prob=0.09,
        vent_quality=0.68,
        noise_scale=1.28,
    )


def generate_reading(device_id: str, idx: int, profile: DeviceProfile) -> dict:
    """Generate one realistic reading with strong per-device behavioral variance."""
    now = datetime.utcnow()
    hour_frac = now.hour + now.minute / 60.0

    # Per-device phase shift keeps traces distinct across homes.
    phase = (idx % 8) * 0.55
    workday_factor = 1.15 if now.weekday() < 5 and 8 <= now.hour <= 20 else 0.88
    evening_factor = 1.2 if 18 <= now.hour <= 23 else 1.0

    temp = profile.temp_base + profile.temp_amp * math.sin((hour_frac - 6 + phase) * math.pi / 12)
    temp += random.gauss(0, 0.35 * profile.noise_scale)
    temp = round(max(10, min(35, temp)), 1)

    rh = profile.rh_base - profile.rh_amp * math.sin((hour_frac - 6 + phase) * math.pi / 12)
    rh += (1.0 - profile.vent_quality) * 8.0
    rh += random.gauss(0, 2.4 * profile.noise_scale)
    if random.random() < 0.07 and 5 <= now.hour <= 8:
        # Morning moisture burst (bath/cooking)
        rh += random.uniform(5, 14)
    rh = round(max(20, min(95, rh)), 1)

    co2 = profile.co2_base + profile.co2_amp * math.sin((hour_frac - 2 + phase) * math.pi / 12)
    co2 *= (0.92 + (1.0 - profile.vent_quality) * 0.22)
    co2 *= workday_factor
    co2 += random.gauss(0, 35 * profile.noise_scale)
    if random.random() < profile.co2_spike_prob * evening_factor:
        co2 += random.uniform(180, 850)
    co2 = round(max(400, min(3000, co2)))

    pm1 = round(max(0, random.gauss(2.0 + profile.pm_base * 0.12, 1.2 * profile.noise_scale)), 1)
    pm25 = round(max(0, profile.pm_base + random.gauss(0, profile.pm_amp * 0.7)), 1)
    pm10 = round(max(0, pm25 + random.gauss(1.5 + profile.pm_amp * 0.2, 2.0 * profile.noise_scale)), 1)
    if random.random() < profile.pm_spike_prob * evening_factor:
        spike = random.uniform(8, 32 + profile.pm_amp * 2.5)
        pm25 = round(pm25 + spike, 1)
        pm10 = round(pm10 + spike * 1.2, 1)

    if random.random() < 0.02:
        # Ventilation burst or window opening: CO2 drops while PM can temporarily rise.
        co2 = round(max(400, co2 - random.uniform(120, 380)))
        pm25 = round(max(0, pm25 + random.uniform(-2.5, 8.0)), 1)
        pm10 = round(max(0, pm10 + random.uniform(-2.0, 10.0)), 1)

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


def ensure_device_registered(api_url: str, device: DeviceConfig) -> bool:
    try:
        r = requests.get(f"{api_url}/api/homes/{device.device_id}", timeout=10)
        if r.status_code == 200:
            return True
    except requests.ConnectionError:
        print(f"[ERROR] Cannot connect to {api_url}")
        return False

    try:
        r = requests.post(
            f"{api_url}/api/homes/",
            json={
                "device_id": device.device_id,
                "home_name": device.home_name,
                "latitude": device.lat,
                "longitude": device.lng,
            },
            timeout=10,
        )
        if r.status_code == 201:
            return True
        print(f"[WARN] Register failed for {device.device_id} ({r.status_code}): {r.text[:180]}")
        return False
    except requests.ConnectionError:
        print(f"[ERROR] Cannot connect to {api_url}")
        return False


def send_reading(api_url: str, reading: dict) -> bool:
    try:
        r = requests.post(f"{api_url}/api/readings/", json=reading, timeout=10)
        return r.status_code == 201
    except requests.ConnectionError:
        return False


def _interruptible_sleep(seconds: int) -> None:
    for _ in range(seconds * 10):
        if not running:
            return
        time.sleep(0.1)


def loop_devices(api_url: str, devices: Iterable[DeviceConfig], interval: int) -> None:
    devices = list(devices)
    profiles = [build_device_profile(d, idx) for idx, d in enumerate(devices)]
    count = 0
    failed = 0

    while running:
        for idx, device in enumerate(devices):
            if not running:
                break

            reading = generate_reading(device.device_id, idx, profiles[idx])
            count += 1
            ok = send_reading(api_url, reading)
            if not ok:
                failed += 1

            print(
                f"[{count:6d}] {device.home_name:<14} {device.device_id} "
                f"T={reading['temperature']:5.1f}C RH={reading['humidity']:4.1f}% "
                f"CO2={reading['co2']:6.0f} PM2.5={reading['pm25']:5.1f} "
                f"-> {'OK' if ok else 'FAIL'}"
            )

            _interruptible_sleep(interval)

    print("\nSession summary")
    print(f"  Total readings: {count}")
    print(f"  Failed sends  : {failed}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Send dummy readings for all Home**Device** scripts in one loop"
    )
    parser.add_argument("--url", default=DEFAULT_URL, help=f"API base URL (default: {DEFAULT_URL})")
    parser.add_argument("--interval", type=int, default=5, help="Seconds between each device send (default: 5)")
    parser.add_argument("--register", dest="register", action="store_true", help="Register devices before sending (default)")
    parser.add_argument("--no-register", dest="register", action="store_false", help="Skip registration step")
    parser.set_defaults(register=True)
    args = parser.parse_args()

    if args.interval < 1:
        print("[ERROR] --interval must be >= 1")
        sys.exit(1)

    root = Path(__file__).resolve().parent
    devices = load_devices_from_scripts(root)

    if not devices:
        print(f"[ERROR] No scripts found with pattern: {SCRIPT_GLOB}")
        sys.exit(1)

    print("=" * 72)
    print("IAA Unified Multi-Device Sender")
    print("=" * 72)
    print(f"Target URL       : {args.url}")
    print(f"Send interval    : {args.interval}s (between devices)")
    print(f"Discovered files : {len(devices)}")
    print("Devices:")
    for d in devices:
        print(f"  - {d.home_name:<14} {d.device_id}  ({d.source_file})")
    print("=" * 72)

    if args.register:
        print("\nRegistering devices (if missing)...")
        for d in devices:
            ok = ensure_device_registered(args.url, d)
            print(f"  {d.device_id}: {'OK' if ok else 'WARN'}")

    print("\nSending in round-robin. Press Ctrl+C to stop.\n")
    loop_devices(args.url, devices, args.interval)


if __name__ == "__main__":
    main()
