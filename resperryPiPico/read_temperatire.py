from machine import Pin, I2C
from time import sleep
import bme280_float

i2c = I2C(0, scl=Pin(5), sda=Pin(4), freq=100000)

sensor = bme280_float.BME280(i2c=i2c, address=0x77)

while True:
    temperature, pressure, humidity = sensor.values

    print("Temperature:", temperature)
    print("Pressure:", pressure)
    print("Humidity:", humidity)
    print("\n")

    sleep(10)