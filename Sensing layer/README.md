# Pi PM + CO2 Data Logger

Raspberry Pi-based environmental monitoring station that collects **Particulate Matter** (PM1, PM2.5, PM10) and **CO2 / Temperature / Humidity** data from two sensors, saves it locally to CSV files, and sends it to a remote server via HTTP POST. The system is designed to run **headless** — plug in power and it starts collecting automatically.

**RPi Serial ID:** `00000000db5b17e8`

---

## Sensors Connected

| Sensor | Measures | Interface | Connection |
|--------|----------|-----------|------------|
| **Plantower PMS5003** (G3) | PM1, PM2.5, PM10 (ug/m3) | UART Serial | `/dev/ttyAMA0` at 9600 baud |
| **Sensirion SCD4x** (SCD40/SCD41) | CO2 (ppm), Temperature (°C), Relative Humidity (%) | I2C | `/dev/i2c-1` |

### PMS5003 — Particulate Matter Sensor
- Connected via GPIO UART serial port (`/dev/ttyAMA0`)
- Uses the Plantower protocol: waits for magic bytes `0x42 0x4D`, then reads 22 bytes of data
- Returns PM1.0, PM2.5 and PM10 concentrations in **ug/m3**
- The `g3sensor` class in the script handles all serial communication and data decoding

### Sensirion SCD4x — CO2 Sensor
- Connected via I2C bus (`/dev/i2c-1`)
- Uses the `sensirion_i2c_scd` Python driver library
- Returns CO2 in **ppm**, Temperature in **°C**, Relative Humidity in **%**
- The sensor is initialized with `stop_periodic_measurement()` then `start_periodic_measurement()` on startup

---

## Project Structure (Current)

```
Pi_PM_Gas_data/
│
├── Pi_PM_CO2_data.py              # ACTIVE SCRIPT — currently running on the RPi
├── Pi_PM_data.py                  # Old v1: PM-only (no gas/CO2)
├── Pi_PM_Gas_data.py              # Old v2: PM + MICS6814 gas (used Enviro+ board)
├── Pi_Co2.py                      # Standalone CO2 test script (Sensirion example)
├── README.md                      # This file
├── raspberry-pi-i2c-scd4x-0.2.2.zip  # C-language SCD4x reference driver (not used at runtime)
│
├── output/                        # All collected data
│   ├── YYYYMMDD-Output_00000000db5b17e8.csv   # Daily CSV files
│   └── send_this.csv              # Offline buffer — rows that failed to POST
│
├── rpi zero/                      # SEPARATE PROJECT — Enviro+ with RPi Zero W v1.1
│   ├── enviroplus-python/         # Pimoroni Enviro+ Python library
│   ├── Pimoroni/                  # Pimoroni config backups & examples
│   └── sensirion-i2c-scd-0.1.2/  # Python SCD4x driver source (also used by main project)
│
└── other/                         # Unrelated files
    ├── Bookshelf/                 # RPi Beginner's Guide PDF
    ├── pi-hats/                   # Waveshare HAT repos (ADC, CAN, RTC, GROVE-AI)
    └── raspberry-pi-i2c-scd4x-0.2.2/  # C-language SCD4x reference driver (unpacked)
```

### Script Evolution

| Script | Version | Sensors | Status |
|--------|---------|---------|--------|
| `Pi_PM_data.py` | v1 | PMS5003 only | Old / unused |
| `Pi_PM_Gas_data.py` | v2 | PMS5003 + MICS6814 gas (Enviro+ board) | Old / belongs to RPi Zero project |
| **`Pi_PM_CO2_data.py`** | **v3** | **PMS5003 + SCD4x (CO2/Temp/RH)** | **Currently running** |
| `Pi_Co2.py` | — | SCD4x only (60 readings then stops) | Test / debug script |

---

## How Data Flows

```
                         POWER ON
                            │
                            ▼
                 Pi_PM_CO2_data.py starts
                 (via crontab @reboot or systemd)
                            │
                     wait 30 seconds
                     (Pi boot stabilization)
                            │
                   Read RPi serial from
                      /proc/cpuinfo
                            │
                  Initialize SCD4x (I2C)
                  Initialize PMS5003 (UART)
                            │
                  ┌─────────┴─────────┐
                  │    MAIN LOOP      │
                  │  (every ~10 sec)  │
                  └─────────┬─────────┘
                            │
               ┌────────────┼────────────┐
               ▼            ▼            ▼
          Read SCD4x    Read PMS5003   Timestamp
          CO2, T, RH    PM1,PM2.5,PM10
               │            │            │
               └────────────┼────────────┘
                            │
                    Append row to daily CSV
          /home/pi/output/YYYYMMDD-Output_<serial>.csv
                            │
                    Try HTTP POST to server
                            │
                   ┌────────┴────────┐
                   │                 │
              SUCCESS            FAILURE
              (done)         (timeout/error)
                                 │
                          Append row to
                     /home/pi/output/send_this.csv
                        (offline buffer)
```

### Data Collection Interval
- **~10 seconds** between readings (configured via `time.sleep(10)` in the main loop)

### Output CSV Format

**Daily files** (`YYYYMMDD-Output_00000000db5b17e8.csv`):
```
datetime,,PM1,PM2.5,PM10,CO2,Temperature,RH
,,ug/m3,ug/m3,ug/m3,ppm,Deg C,%
2026-03-06 19:29:21,0,0,1,1,1172,23.5,36.0
2026-03-06 19:29:32,0,0,0,0,1076,23.2,36.5
```

**Offline buffer** (`send_this.csv`) — same format but without headers, just data rows:
```
2026-03-06 19:56:29,0,2,3,4,666,21.9,39.1
```

| Column | Description | Unit |
|--------|-------------|------|
| datetime | Timestamp (YYYY-MM-DD HH:MM:SS) | — |
| (empty) | Always `0` (placeholder) | — |
| PM1 | Particulate Matter < 1 micron | ug/m3 |
| PM2.5 | Particulate Matter < 2.5 micron | ug/m3 |
| PM10 | Particulate Matter < 10 micron | ug/m3 |
| CO2 | Carbon Dioxide concentration | ppm |
| Temperature | Ambient temperature | °C |
| RH | Relative Humidity | % |

---

## Current Data Destination (HTTP POST)

The script currently sends data to:
```
http://u001.arch.cf.ac.uk/datasites/dataupload.php
```

**POST payload:**
```python
{
    'inid': '00000000db5b17e8',        # RPi serial number
    'indatetime': '2026-03-06 19:29:21', # Timestamp
    'indata': '2026-03-06 19:29:21,0,0,1,1,1172,23.5,36.0',  # Full CSV row
    'inheader': 'datetime,,PM1,PM2.5,PM10,CO2,Temperature,RH',
    'inunits': '"","","ug/m3","ug/m3","ug/m3","ppm","Deg C","%"'
}
```

**Timeout:** 1 second. If the server doesn't respond, the data is saved to `send_this.csv`.

> **Note:** The `send_this.csv` file has accumulated ~371,000+ rows since October 2025, indicating the server has been frequently unreachable.

---

## Dependencies (on the Raspberry Pi)

### Python Packages
| Package | Purpose |
|---------|---------|
| `pyserial` | UART serial communication with PMS5003 |
| `sensirion-i2c-driver` | I2C bus abstraction for Sensirion sensors |
| `sensirion-i2c-scd` | SCD4x CO2 sensor driver (source in `sensirion-i2c-scd-0.1.2/`) |
| `requests` | HTTP POST to remote server |

### System Requirements
- I2C enabled: `sudo raspi-config nonint do_i2c 0`
- UART serial enabled: `sudo raspi-config nonint set_config_var enable_uart 1 /boot/config.txt`
- Serial terminal disabled: `sudo raspi-config nonint do_serial 1`
- May need `dtoverlay=pi3-miniuart-bt` in `/boot/config.txt`

### Auto-Start on Boot
The script runs automatically at power-on. Check with:
```bash
crontab -l                          # Look for: @reboot python /home/pi/Pi_PM_CO2_data.py &
# or
systemctl list-units --type=service # Look for a custom service
ls /etc/systemd/system/             # Check for a .service file
```

---

## How to Add MQTT and/or a Different HTTP URL

### Option 1: Send Data via HTTP POST to a Custom URL

In `Pi_PM_CO2_data.py`, change the `url` variable (around line 100):

```python
# BEFORE:
url = 'http://u001.arch.cf.ac.uk/datasites/dataupload.php'

# AFTER — replace with your own server URL:
url = 'http://your-server.com/api/sensor-data'
```

If your server expects JSON instead of form data, modify the POST call:

```python
import json

# Replace the existing requests.post() block with:
headers = {'Content-Type': 'application/json'}
payload = {
    'device_id': pi_serial,
    'timestamp': datetime_out,
    'pm1': pmdata[0],
    'pm25': pmdata[1],
    'pm10': pmdata[2],
    'co2': float(out_co2),
    'temperature': float(out_temperature),
    'humidity': float(out_humidity)
}
try:
    x = requests.post(url, json=payload, headers=headers, timeout=5.0)
    x.raise_for_status()
except requests.exceptions.RequestException as e:
    print(e)
    with open(send_to_filename, 'a') as f:
        f.write(data_str + '\n')
```

### Option 2: Send Data via MQTT

Install the MQTT client library on the Pi:
```bash
pip install paho-mqtt
```

Add MQTT support to `Pi_PM_CO2_data.py`:

```python
# --- Add these imports at the top of the file ---
import paho.mqtt.client as mqtt
import json

# --- Add MQTT configuration after the url variable ---
MQTT_BROKER = 'your-broker-address.com'   # e.g., 'broker.hivemq.com' or your own
MQTT_PORT = 1883                           # Default MQTT port (8883 for TLS)
MQTT_TOPIC = 'sensors/pi/00000000db5b17e8' # Topic to publish to
MQTT_USERNAME = None                        # Set if broker requires auth
MQTT_PASSWORD = None                        # Set if broker requires auth

# --- Create MQTT client (add before the main while loop) ---
mqtt_client = mqtt.Client(client_id=pi_serial)
if MQTT_USERNAME:
    mqtt_client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
# For TLS/SSL (port 8883):
# mqtt_client.tls_set()
try:
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    mqtt_client.loop_start()  # Start background network loop
except Exception as e:
    print('MQTT connection failed: ' + str(e))

# --- Inside the main loop, after writing data to CSV, add: ---
mqtt_payload = json.dumps({
    'device_id': pi_serial,
    'timestamp': datetime_out,
    'pm1': pmdata[0],
    'pm25': pmdata[1],
    'pm10': pmdata[2],
    'co2': float(out_co2),
    'temperature': float(out_temperature),
    'humidity': float(out_humidity)
})
try:
    mqtt_client.publish(MQTT_TOPIC, mqtt_payload, qos=1)
except Exception as e:
    print('MQTT publish failed: ' + str(e))
```

### Option 3: Send Data via Both HTTP and MQTT Simultaneously

You can combine both methods. After writing to the daily CSV, first publish via MQTT, then POST via HTTP. Each method has independent error handling so one failing won't block the other:

```python
# After writing data_str to the daily CSV file:

# 1) MQTT publish
mqtt_payload = json.dumps({
    'device_id': pi_serial,
    'timestamp': datetime_out,
    'pm1': pmdata[0],
    'pm25': pmdata[1],
    'pm10': pmdata[2],
    'co2': float(out_co2),
    'temperature': float(out_temperature),
    'humidity': float(out_humidity)
})
try:
    mqtt_client.publish(MQTT_TOPIC, mqtt_payload, qos=1)
except Exception as e:
    print('MQTT publish failed: ' + str(e))

# 2) HTTP POST
myobj = {
    'inid': pi_serial,
    'indatetime': datetime_out,
    'indata': data_str,
    'inheader': 'datetime,,PM1,PM2.5,PM10,CO2,Temperature,RH',
    'inunits': '"","","ug/m3","ug/m3","ug/m3","ppm","Deg C","%"'
}
try:
    x = requests.post(url, data=myobj, timeout=5.0)
except requests.exceptions.RequestException as e:
    print(e)
    with open(send_to_filename, 'a') as f:
        f.write(data_str + '\n')
```

### Popular Free MQTT Brokers for Testing

| Broker | Address | Port | Notes |
|--------|---------|------|-------|
| HiveMQ Public | `broker.hivemq.com` | 1883 | Free, no auth needed, public |
| Eclipse Mosquitto | `test.mosquitto.org` | 1883 | Free, public test broker |
| EMQX Public | `broker.emqx.io` | 1883 | Free, no auth needed |
| Your own Mosquitto | `your-pi-ip` | 1883 | `sudo apt install mosquitto mosquitto-clients` |

> **Important:** Public brokers are for testing only. For production, use a private broker with authentication and TLS encryption (port 8883).

---

## RPi Zero W Project (Separate)

The `rpi zero/` folder contains a **different project** that uses a **Pimoroni Enviro+ board** with a **Raspberry Pi Zero W v1.1**:

- `enviroplus-python/` — Pimoroni Enviro+ Python library (drives MICS6814 gas sensor, noise sensor, LCD, BME280 weather sensor, LTR559 light sensor)
- `Pimoroni/` — Config backups from Enviro+ installation and example scripts
- `sensirion-i2c-scd-0.1.2/` — SCD4x Python driver package source

The Enviro+ project uses a **MICS6814** 3-channel gas sensor (oxidising, reducing, NH3 in Ohms) connected via ADS1015 ADC — this sensor is **NOT** connected to the current RPi running Pi_PM_CO2_data.py.

The `Pi_PM_Gas_data.py` script in the root folder was written for that Enviro+ setup (it imports `from enviroplus import gas`).

---

## Other / Unrelated Files

The `other/` folder contains items not needed for this project:

- `Bookshelf/` — Raspberry Pi Beginner's Guide PDF
- `pi-hats/` — Waveshare HAT driver repos (ADC-HAT, CAN-HAT, GROVE-AI-HAT, RTC-HAT)
- `raspberry-pi-i2c-scd4x-0.2.2/` — C-language SCD4x driver from Sensirion (reference only; the project uses the Python driver)

---

## Known Issues / Notes for Future Upgrades

1. **Python 2 syntax** — The code uses `print "..."` (Python 2). Should be migrated to Python 3 for long-term support.
2. **`send_this.csv` growing indefinitely** — No retry mechanism or cleanup; the file only grows. Consider adding a retry queue or periodic flush.
3. **`g3sensor` class duplicated** — The PMS5003 reader class is copy-pasted across all 4 scripts. Should be extracted into a shared module.
4. **No data validation** — PM and CO2 values are not range-checked before saving/sending.
5. **Bare `except` clause** — The PMS5003 read uses `except: next` which silently swallows all errors.
6. **HTTP timeout too short** — 1 second timeout causes most POSTs to fail, filling `send_this.csv`; consider increasing to 5-10 seconds.
7. **No logging** — Uses `print` statements; consider using Python `logging` module for better diagnostics.