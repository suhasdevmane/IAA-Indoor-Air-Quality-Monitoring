# Import libraries for PMS sensor
import serial
import sys
import time
import requests
import os
from enviroplus import gas

debug=0
# GPIO Serial may be ttyAMA0 or ttyS0



class g3sensor(): # Class with all functions relating to decoding of serial messages
    def __init__(self):
        if debug: print "init"
	self.endian = sys.byteorder
    
    def conn_serial_port(self, device):
        if debug: print device
        self.serial = serial.Serial(device, baudrate=9600)
        if debug: print "conn ok"

    def check_keyword(self):
        if debug: print "check_keyword"
        while True:
            token = self.serial.read()
    	    token_hex=token.encode('hex')
    	    if debug: print token_hex
    	    if token_hex == '42':
    	        if debug: print "get 42"
    	        token2 = self.serial.read()
    	        token2_hex=token2.encode('hex')
    	        if debug: print token2_hex
    	        if token2_hex == '4d':
    	            if debug: print "get 4d"
                    return True
		elif token2_hex == '00': # fixme
		    if debug: print "get 00"
		    token3 = self.serial.read()
		    token3_hex=token3.encode('hex')
		    if token3_hex == '4d':
			if debug: print "get 4d"
			return True
		    
    def vertify_data(self, data):
	if debug: print data
        n = 2
	sum = int('42',16)+int('4d',16)
        for i in range(0, len(data)-4, n):
            #print data[i:i+n]
	    sum=sum+int(data[i:i+n],16)
	versum = int(data[40]+data[41]+data[42]+data[43],16)
	if debug: print sum
        if debug: print versum
	if sum == versum:
	    print "data correct"
	
    def read_data(self):
        data = self.serial.read(22)
        data_hex=data.encode('hex')
        if debug: self.vertify_data(data_hex)
        pm1_cf=int(data_hex[4]+data_hex[5]+data_hex[6]+data_hex[7],16)
        pm25_cf=int(data_hex[8]+data_hex[9]+data_hex[10]+data_hex[11],16)
        pm10_cf=int(data_hex[12]+data_hex[13]+data_hex[14]+data_hex[15],16)
        pm1=int(data_hex[16]+data_hex[17]+data_hex[18]+data_hex[19],16)
        pm25=int(data_hex[20]+data_hex[21]+data_hex[22]+data_hex[23],16)
        pm10=int(data_hex[24]+data_hex[25]+data_hex[26]+data_hex[27],16)
        if debug: print "pm1_cf: "+str(pm1_cf)
        if debug: print "pm25_cf: "+str(pm25_cf)
        if debug: print "pm10_cf: "+str(pm10_cf)
        if debug: print "pm1: "+str(pm1)
        if debug: print "pm25: "+str(pm25)
        if debug: print "pm10: "+str(pm10)
        data = [pm1, pm25, pm10]
    	self.serial.close()
        return data

    def read(self, argv):
        tty=argv[0:]
        self.conn_serial_port(tty)
        if self.check_keyword() == True:
            self.data = self.read_data()
            if debug: print self.data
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
#time.sleep(30) # Set this wait for the Pi to startup
pi_serial=get_serial_number()
url='http://u001.arch.cf.ac.uk/datasites/dataupload.php'
air=g3sensor()
while True:
# read the gas sensor
	gas_readings = gas.read_all()
	pmdata=0
	try:
		pmdata=air.read("/dev/ttyAMA0") # You may need to change ttyS0 to ttyAMA0
	except: 
		next
	if pmdata != 0:
		timestr = "/home/pi/output/"+time.strftime("%Y%m%d")+"-Output_"+pi_serial+".csv"
        if not os.path.isfile(timestr):
# file doesn't exists write headers
            text_file = open(timestr, "a")
            text_file.write("datetime,,PM1,PM2.5,PM10,oxidising,reducing,nh3\n")
            text_file.write(",,ug/m3,ug/m3,ug/m3,ohms,ohms,ohms\n")
            text_file.close()
        datetime_out = time.strftime("%Y-%m-%d %H:%M:%S")
        print "date_time;"+datetime_out+","+"data;"+str(pmdata[0])+","+str(pmdata[0])+","+str(pmdata[0])+","+str(gas_readings.oxidising)+","+str(gas_readings.reducing)+","+str(gas_readings.nh3)
        text_file = open(timestr, "a")
        data_str = datetime_out+",0,"+str(pmdata[0])+","+str(pmdata[1])+","+str(pmdata[2])+","+str(gas_readings.oxidising)+","+str(gas_readings.reducing)+","+str(gas_readings.nh3)
        text_file.write(data_str+"\n")
        text_file.close()
# send it to the server			
        myobj={'inid': pi_serial,'indatetime': datetime_out,'indata': data_str,'inheader': 'datetime,,PM1,PM2.5,PM10,oxidising,reducing,nh3','inunits': '"","","ug/m3","ug/m3","ug\/m3","ohms","ohms","ohms"'}
        try:
        	x=requests.post(url, data=myobj,timeout=1.0)
# taken from https://stackoverflow.com/questions/16511337/correct-way-to-try-except-using-python-requests-module
        except requests.exceptions.Timeout:
    # Maybe set up for a retry, or continue in a retry loop
        	print "Http timeout"
        except requests.exceptions.TooManyRedirects:
    # Tell the user their URL was bad and try a different one
        	print "Too many redirects"
        except requests.exceptions.RequestException as e:
    # catastrophic error. bail.
        	print e
	#	print(x.text)
		
        time.sleep(10) # Set this to change frequency of data collection
            

