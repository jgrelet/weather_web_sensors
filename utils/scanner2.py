# I2C Scanner MicroPython
from machine import Pin, SoftI2C

from config import SENSORS
cfg = SENSORS["i2c"]
i2c = SoftI2C(scl=Pin(cfg["scl_pin"]), sda=Pin(cfg["sda_pin"]), freq=cfg["freq"])

print('I2C SCANNER')
devices = i2c.scan()

if len(devices) == 0:
  print("No i2c device !")
else:
  print('i2c devices found:', len(devices))

  for device in devices:
    print("I2C hexadecimal address: ", hex(device))
