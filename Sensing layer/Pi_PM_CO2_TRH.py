# Import libraries for PMS sensor
import serial
import sys
import time
import requests
import os
import sensirion_i2c_driver
import sensirion_i2c_scd
## this is the RPI pi_serial = "00000000db5b17e8", DO NOT USE THIS AS DEVICE ID, use the get_serial_number() function instead to get the actual Pi serial number from the system. This is just a placeholder for testing on non-Pi systems.

debug = 0
# GPIO Serial may be ttyAMA0 or ttyS0

# ===== USER CONFIGURATION =================================================
# Toggle each server on (True) or off (False)
SEND_TO_OLD_SERVER = False      # Original Cardiff Uni PHP endpoint
SEND_TO_NEW_SERVER = True       # New IAA FastAPI endpoint

# Server URLs
URL_OLD = 'http://u001.arch.cf.ac.uk/datasites/dataupload.php'
URL_NEW = 'https://www.talk2futurebuildings.systems/api/readings/'

# How often to collect a reading (seconds). Default: 30
DATA_COLLECTION_INTERVAL = 30
# ===========================================================================

# Try both common UART device names used on Raspberry Pi OS.
PM_SERIAL_PORTS = ["/dev/ttyAMA0", "/dev/ttyS0"]


class g3sensor():  # Class with all functions relating to decoding of serial messages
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
                elif token2_hex == '00':  # fixme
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
        sum = int('42', 16) + int('4d', 16)
        for i in range(0, len(data) - 4, n):
            # print(data[i:i+n])
            sum = sum + int(data[i:i + n], 16)
        versum = int(data[40] + data[41] + data[42] + data[43], 16)
        if debug:
            print(sum)
        if debug:
            print(versum)
        if sum == versum:
            print("data correct")

    def read_data(self):
        data = self.serial.read(22)
        data_hex = data.hex()
        if debug:
            self.vertify_data(data_hex)
        pm1_cf = int(data_hex[4] + data_hex[5] + data_hex[6] + data_hex[7], 16)
        pm25_cf = int(data_hex[8] + data_hex[9] + data_hex[10] + data_hex[11], 16)
        pm10_cf = int(data_hex[12] + data_hex[13] + data_hex[14] + data_hex[15], 16)
        pm1 = int(data_hex[16] + data_hex[17] + data_hex[18] + data_hex[19], 16)
        pm25 = int(data_hex[20] + data_hex[21] + data_hex[22] + data_hex[23], 16)
        pm10 = int(data_hex[24] + data_hex[25] + data_hex[26] + data_hex[27], 16)
        if debug:
            print("pm1_cf: " + str(pm1_cf))
        if debug:
            print("pm25_cf: " + str(pm25_cf))
        if debug:
            print("pm10_cf: " + str(pm10_cf))
        if debug:
            print("pm1: " + str(pm1))
        if debug:
            print("pm25: " + str(pm25))
        if debug:
            print("pm10: " + str(pm10))
        data = [pm1, pm25, pm10]
        self.serial.close()
        return data

    def read(self, argv):
        tty = argv[0:]
        self.conn_serial_port(tty)
        if self.check_keyword() == True:
            self.data = self.read_data()
            if debug:
                print(self.data)
            return self.data


# from https://github.com/pimoroni/enviroplus-python/blob/master/examples/luftdaten.py
# Get Raspberry Pi serial number to use as ID
def get_serial_number():
    with open('/proc/cpuinfo', 'r') as f:
        for line in f:
            if line[0:6] == 'Serial':
                return line.split(":")[1].strip()


#if __name__ == '__main__':
# set up the static stuff
time.sleep(30)  # Set this wait for the Pi to startup
pi_serial = get_serial_number()
send_to_filename = '/home/pi/output/send_this.csv'

# Ensure output folder exists even after fresh OS install.
os.makedirs('/home/pi/output', exist_ok=True)


# Create SCD4x device
scd4x = sensirion_i2c_scd.Scd4xI2cDevice(sensirion_i2c_driver.I2cConnection(sensirion_i2c_driver.LinuxI2cTransceiver('/dev/i2c-1')))

# Make sure measurement is stopped, else we can't read serial number or
# start a new measurement
scd4x.stop_periodic_measurement()

scd4x.start_periodic_measurement()


air = g3sensor()
while True:
    time.sleep(DATA_COLLECTION_INTERVAL)
    pmdata = 0
    co2, temperature, humidity = scd4x.read_measurement()
    out_co2 = str(co2).split()[0]
    out_temperature = str(temperature).split()[0]
    out_humidity = str(humidity).split()[0]

    for pm_port in PM_SERIAL_PORTS:
        try:
            pmdata = air.read(pm_port)
            break
        except Exception as e:
            print("PM read failed on " + pm_port + ": " + str(e))
            pmdata = 0

    if pmdata != 0:
        timestr = "/home/pi/output/" + time.strftime("%Y%m%d") + "-Output_" + pi_serial + ".csv"
        if not os.path.isfile(timestr):
            # file doesn't exists write headers
            text_file = open(timestr, "a")
            text_file.write("datetime,,PM1,PM2.5,PM10,CO2,Temperature,RH\n")
            text_file.write(',,ug/m3,ug/m3,ug\/m3,ppm,Deg C,%\n')
            text_file.close()

        datetime_out = time.strftime("%Y-%m-%d %H:%M:%S")
        print("date_time;" + datetime_out + "," + "data;" + str(pmdata[0]) + "," + str(pmdata[0]) + "," + str(pmdata[0]) + "," + str(out_co2) + "," + str(out_temperature) + "," + str(out_humidity))
        text_file = open(timestr, "a")
        data_str = datetime_out + ",0," + str(pmdata[0]) + "," + str(pmdata[1]) + "," + str(pmdata[2]) + "," + str(out_co2) + "," + str(out_temperature) + "," + str(out_humidity)
        text_file.write(data_str + "\n")
        text_file.close()

        # ---- Send to OLD server (Cardiff Uni PHP) ----
        if SEND_TO_OLD_SERVER:
            myobj_old = {
                'inid': pi_serial,
                'indatetime': datetime_out,
                'indata': data_str,
                'inheader': 'datetime,,PM1,PM2.5,PM10,CO2,Temperature,RH',
                'inunits': '"","","ug/m3","ug/m3","ug\/m3","ppm","Deg C","%"'
            }
            try:
                x = requests.post(URL_OLD, data=myobj_old, timeout=2.0)
                print("OLD server: OK")
            except requests.exceptions.Timeout:
                print("OLD server: Http timeout")
                text_file = open(send_to_filename, "a")
                text_file.write(data_str + "\n")
                text_file.close()
            except requests.exceptions.RequestException as e:
                print("OLD server: " + str(e))
                text_file = open(send_to_filename, "a")
                text_file.write(data_str + "\n")
                text_file.close()

        # ---- Send to NEW server (IAA FastAPI) ----
        if SEND_TO_NEW_SERVER:
            myobj_new = {
                'device_id': pi_serial,
                'recorded_at': datetime_out,
                'pm1': float(pmdata[0]),
                'pm25': float(pmdata[1]),
                'pm10': float(pmdata[2]),
                'co2': float(out_co2),
                'temperature': float(out_temperature),
                'humidity': float(out_humidity)
            }
            try:
                x = requests.post(URL_NEW, json=myobj_new, timeout=5.0)
                print("NEW server: OK")
            except requests.exceptions.Timeout:
                print("NEW server: Http timeout")
                text_file = open(send_to_filename, "a")
                text_file.write(data_str + "\n")
                text_file.close()
            except requests.exceptions.RequestException as e:
                print("NEW server: " + str(e))
                text_file = open(send_to_filename, "a")
                text_file.write(data_str + "\n")
                text_file.close()