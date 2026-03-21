#!/usr/bin/env python3
"""
Pi_PM_Gas_data.py - Enhanced Sensor Data Collection for Raspberry Pi Zero W
with Enviro+ board.

Sensors:
  - PMS5003 PM sensor via UART (always enabled)
  - BME280 Temperature / Pressure / Humidity (toggle ENABLE_WEATHER)
  - LTR559 Light sensor (toggle ENABLE_LIGHT)
  - MICS6814 Gas sensor - Oxidising / Reducing / NH3 (toggle ENABLE_GAS)
  - ST7735 0.96" LCD display (toggle ENABLE_LCD)

Data is saved to daily CSV and sent to remote server via HTTP POST.
"""

import serial
import sys
import time
import requests
import os
from subprocess import PIPE, Popen

# ============================================================
# USER CONFIGURATION — set True / False to enable each group
# ============================================================
ENABLE_LIGHT   = True   # Group 1: Light (LTR559)
ENABLE_WEATHER = True   # Group 2: Temperature, Pressure, Humidity (BME280)
ENABLE_GAS     = True   # Group 3: Oxidising, Reducing, NH3 (MICS6814)
ENABLE_LCD     = True   # ST7735 LCD display on Enviro+ board
# PM sensor (PMS5003) is ALWAYS enabled — no toggle needed
# ============================================================

debug = 0

# ------ Conditional imports based on enabled features ------
if ENABLE_GAS:
    from enviroplus import gas

if ENABLE_WEATHER:
    from bme280 import BME280

if ENABLE_LIGHT:
    try:
        from ltr559 import LTR559
        ltr559 = LTR559()
    except ImportError:
        import ltr559

if ENABLE_LCD:
    import ST7735
    from PIL import Image, ImageDraw, ImageFont
    from fonts.ttf import RobotoMedium as UserFont


# ============================================================
# PM Sensor Class (PMS5003) — original logic preserved
# ============================================================
class g3sensor():
    def __init__(self):
        if debug:
            print("init")
        self.endian = sys.byteorder

    def conn_serial_port(self, device):
        if debug:
            print(device)
        self.serial = serial.Serial(device, baudrate=9600)
        if debug:
            print("conn ok")

    def check_keyword(self):
        if debug:
            print("check_keyword")
        while True:
            token = self.serial.read()
            token_hex = token.hex()
            if debug:
                print(token_hex)
            if token_hex == '42':
                if debug:
                    print("get 42")
                token2 = self.serial.read()
                token2_hex = token2.hex()
                if debug:
                    print(token2_hex)
                if token2_hex == '4d':
                    if debug:
                        print("get 4d")
                    return True
                elif token2_hex == '00':
                    if debug:
                        print("get 00")
                    token3 = self.serial.read()
                    token3_hex = token3.hex()
                    if token3_hex == '4d':
                        if debug:
                            print("get 4d")
                        return True

    def vertify_data(self, data):
        if debug:
            print(data)
        n = 2
        checksum = int('42', 16) + int('4d', 16)
        for i in range(0, len(data) - 4, n):
            checksum = checksum + int(data[i:i + n], 16)
        versum = int(data[40:44], 16)
        if debug:
            print(checksum)
        if debug:
            print(versum)
        if checksum == versum:
            print("data correct")

    def read_data(self):
        data = self.serial.read(22)
        data_hex = data.hex()
        if debug:
            self.vertify_data(data_hex)
        pm1_cf = int(data_hex[4:8], 16)
        pm25_cf = int(data_hex[8:12], 16)
        pm10_cf = int(data_hex[12:16], 16)
        pm1 = int(data_hex[16:20], 16)
        pm25 = int(data_hex[20:24], 16)
        pm10 = int(data_hex[24:28], 16)
        if debug:
            print("pm1_cf: " + str(pm1_cf))
            print("pm25_cf: " + str(pm25_cf))
            print("pm10_cf: " + str(pm10_cf))
            print("pm1: " + str(pm1))
            print("pm25: " + str(pm25))
            print("pm10: " + str(pm10))
        data = [pm1, pm25, pm10]
        self.serial.close()
        return data

    def read(self, argv):
        tty = argv[0:]
        self.conn_serial_port(tty)
        if self.check_keyword():
            self.data = self.read_data()
            if debug:
                print(self.data)
            return self.data


# ============================================================
# Helper functions
# ============================================================
def get_serial_number():
    """Get Raspberry Pi serial number to use as device ID."""
    with open('/proc/cpuinfo', 'r') as f:
        for line in f:
            if line[0:6] == 'Serial':
                return line.split(":")[1].strip()


def get_cpu_temperature():
    """Get CPU temperature for BME280 heat compensation."""
    process = Popen(['vcgencmd', 'measure_temp'], stdout=PIPE, universal_newlines=True)
    output, _error = process.communicate()
    return float(output[output.index('=') + 1:output.rindex("'")])


# ============================================================
# LCD display setup & drawing helper
# ============================================================
if ENABLE_LCD:
    st7735 = ST7735.ST7735(
        port=0, cs=1, dc=9, backlight=12,
        rotation=270, spi_speed_hz=10000000
    )
    st7735.begin()
    LCD_WIDTH = st7735.width
    LCD_HEIGHT = st7735.height
    lcd_img = Image.new('RGB', (LCD_WIDTH, LCD_HEIGHT), color=(0, 0, 0))
    lcd_draw = ImageDraw.Draw(lcd_img)
    lcd_font = ImageFont.truetype(UserFont, 11)


def display_readings(rd):
    """Render all available sensor values on the 0.96-inch LCD."""
    if not ENABLE_LCD:
        return

    lcd_draw.rectangle((0, 0, LCD_WIDTH, LCD_HEIGHT), fill=(0, 0, 0))
    y = 0
    lh = 13  # line height in pixels

    # PM values — always shown when available
    if 'PM1' in rd:
        lcd_draw.text((0, y),
                      "PM1:{} 2.5:{} 10:{}".format(rd['PM1'], rd['PM2.5'], rd['PM10']),
                      font=lcd_font, fill=(0, 255, 0))
        y += lh

    # Weather (BME280)
    if ENABLE_WEATHER and 'temperature' in rd:
        lcd_draw.text((0, y),
                      "T:{:.1f}C H:{:.1f}%".format(rd['temperature'], rd['humidity']),
                      font=lcd_font, fill=(255, 255, 0))
        y += lh
        lcd_draw.text((0, y),
                      "P:{:.0f} hPa".format(rd['pressure']),
                      font=lcd_font, fill=(255, 255, 0))
        y += lh

    # Light (LTR559)
    if ENABLE_LIGHT and 'light' in rd:
        lcd_draw.text((0, y),
                      "Light:{:.1f} Lux".format(rd['light']),
                      font=lcd_font, fill=(0, 255, 255))
        y += lh

    # Gas (MICS6814) — display in kilo-ohms
    if ENABLE_GAS and 'oxidising' in rd:
        lcd_draw.text((0, y),
                      "Ox:{:.1f} Re:{:.1f} kO".format(
                          rd['oxidising'] / 1000, rd['reducing'] / 1000),
                      font=lcd_font, fill=(255, 165, 0))
        y += lh
        lcd_draw.text((0, y),
                      "NH3:{:.1f} kO".format(rd['nh3'] / 1000),
                      font=lcd_font, fill=(255, 165, 0))
        y += lh

    st7735.display(lcd_img)


# ============================================================
# Dynamic CSV header builder
# ============================================================
def build_headers():
    """Return (header_csv, units_csv) strings matching enabled sensors."""
    headers = ["datetime", ""]
    units = ["", ""]

    headers.extend(["PM1", "PM2.5", "PM10"])
    units.extend(["ug/m3", "ug/m3", "ug/m3"])

    if ENABLE_WEATHER:
        headers.extend(["temperature", "pressure", "humidity"])
        units.extend(["C", "hPa", "%"])

    if ENABLE_LIGHT:
        headers.append("light")
        units.append("Lux")

    if ENABLE_GAS:
        headers.extend(["oxidising", "reducing", "nh3"])
        units.extend(["ohms", "ohms", "ohms"])

    return ",".join(headers), ",".join(units)


# ============================================================
# Main program
# ============================================================
# time.sleep(30)  # Uncomment to wait for Pi startup

pi_serial = get_serial_number()
url = 'http://u001.arch.cf.ac.uk/datasites/dataupload.php'
air = g3sensor()

if ENABLE_WEATHER:
    bme280 = BME280()
    cpu_temps = [get_cpu_temperature()] * 5
    factor = 2.25  # Tuning factor — decrease to lower temp, increase to raise

header_str, units_str = build_headers()

print("=" * 50)
print("Sensor Configuration:")
print("  PM Sensor (PMS5003):  ALWAYS ON")
print("  Weather  (BME280):    {}".format("ON" if ENABLE_WEATHER else "OFF"))
print("  Light    (LTR559):    {}".format("ON" if ENABLE_LIGHT else "OFF"))
print("  Gas      (MICS6814):  {}".format("ON" if ENABLE_GAS else "OFF"))
print("  LCD Display:          {}".format("ON" if ENABLE_LCD else "OFF"))
print("  CSV Header: " + header_str)
print("=" * 50)

while True:
    readings = {}

    # ---- Gas sensor (MICS6814) ----
    if ENABLE_GAS:
        gas_data = gas.read_all()
        readings['oxidising'] = gas_data.oxidising
        readings['reducing'] = gas_data.reducing
        readings['nh3'] = gas_data.nh3

    # ---- Weather sensor (BME280) with CPU heat compensation ----
    if ENABLE_WEATHER:
        cpu_temp = get_cpu_temperature()
        cpu_temps = cpu_temps[1:] + [cpu_temp]
        avg_cpu_temp = sum(cpu_temps) / float(len(cpu_temps))
        raw_temp = bme280.get_temperature()
        readings['temperature'] = raw_temp - ((avg_cpu_temp - raw_temp) / factor)
        readings['pressure'] = bme280.get_pressure()
        readings['humidity'] = bme280.get_humidity()

    # ---- Light sensor (LTR559) ----
    if ENABLE_LIGHT:
        prox = ltr559.get_proximity()
        readings['light'] = ltr559.get_lux() if prox < 10 else 1

    # ---- PM sensor (PMS5003) — always enabled ----
    pmdata = 0
    try:
        pmdata = air.read("/dev/ttyAMA0")
    except Exception:
        pass

    if pmdata != 0 and pmdata is not None:
        readings['PM1'] = pmdata[0]
        readings['PM2.5'] = pmdata[1]
        readings['PM10'] = pmdata[2]

        # Update LCD with all current readings
        display_readings(readings)

        # Daily output CSV path
        timestr = "/home/pi/output/" + time.strftime("%Y%m%d") + "-Output_" + pi_serial + ".csv"

        # Create file with headers if it does not exist yet
        if not os.path.isfile(timestr):
            with open(timestr, "a") as f:
                f.write(header_str + "\n")
                f.write(units_str + "\n")

        datetime_out = time.strftime("%Y-%m-%d %H:%M:%S")

        # Build CSV data row (same column order as header)
        data_parts = [datetime_out, "0",
                      str(pmdata[0]), str(pmdata[1]), str(pmdata[2])]

        if ENABLE_WEATHER:
            data_parts.extend([
                "{:.2f}".format(readings['temperature']),
                "{:.2f}".format(readings['pressure']),
                "{:.2f}".format(readings['humidity'])
            ])

        if ENABLE_LIGHT:
            data_parts.append("{:.2f}".format(readings['light']))

        if ENABLE_GAS:
            data_parts.extend([
                str(readings['oxidising']),
                str(readings['reducing']),
                str(readings['nh3'])
            ])

        data_str = ",".join(data_parts)

        # Console output
        print("{} | {}".format(datetime_out, data_str))

        # Save to local CSV
        with open(timestr, "a") as f:
            f.write(data_str + "\n")

        # Send to server
        myobj = {
            'inid': pi_serial,
            'indatetime': datetime_out,
            'indata': data_str,
            'inheader': header_str,
            'inunits': units_str
        }
        try:
            requests.post(url, data=myobj, timeout=1.0)
        except requests.exceptions.Timeout:
            print("Http timeout")
        except requests.exceptions.TooManyRedirects:
            print("Too many redirects")
        except requests.exceptions.RequestException as e:
            print(e)

        time.sleep(10)  # Frequency of data collection (seconds)

