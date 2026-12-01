"""Standalone on-board test; stop main.py before running this file."""
import time
import json
from machine import I2C, Pin
from config import SENSORS
from app.energy import EnergyMonitor

cfg = SENSORS["i2c"]
i2c = I2C(cfg["id"], sda=Pin(cfg["sda_pin"]), scl=Pin(cfg["scl_pin"]), freq=cfg["freq"])
monitor = EnergyMonitor(i2c, SENSORS["ina228"])
window_started = time.ticks_ms()
while True:
    monitor.poll()
    print(json.dumps(monitor.snapshot()))
    if time.ticks_diff(time.ticks_ms(), window_started) >= 60000:
        print("WINDOW", json.dumps(monitor.close_window()))
        window_started = time.ticks_ms()
    time.sleep_ms(1000)
