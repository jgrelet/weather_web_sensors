"""MicroPython INA228 driver. Register scaling: TI INA228 datasheet Rev. A.

https://www.ti.com/lit/ds/symlink/ina228.pdf
No CircuitPython dependencies. Continuous bus/shunt conversions.
"""
import time


class INA228:
    ADC_CONFIG = 0xB000 | (5 << 9) | (5 << 6) | 2  # 1052 us, 16 averages

    def __init__(self, i2c, address=0x40, shunt_ohms=0.015, max_current_a=2.0):
        if shunt_ohms <= 0 or max_current_a <= 0:
            raise ValueError("Positive shunt and current range required")
        if max_current_a * shunt_ohms > 0.16384:
            raise ValueError("Current range exceeds shunt ADC range")
        self.i2c = i2c
        self.address = address
        if self._read(0x3E, 2) != 0x5449 or self._read(0x3F, 2) >> 4 != 0x228:
            raise ValueError("INA228 identity mismatch")
        self.current_lsb = max_current_a / (1 << 19)
        self.calibration = round(13107.2e6 * self.current_lsb * shunt_ohms)
        if not 1 <= self.calibration <= 0x7FFF:
            raise ValueError("Invalid INA228 calibration")
        self.energy_lsb_wh = 51.2 * self.current_lsb / 3600
        self._write(0x00, 0x8000)
        time.sleep_ms(3)
        self._write(0x02, self.calibration)
        self._write(0x01, self.ADC_CONFIG)

    def _read(self, register, count):
        value = 0
        for byte in self.i2c.readfrom_mem(self.address, register, count):
            value = (value << 8) | byte
        return value

    def _write(self, register, value):
        self.i2c.writeto_mem(self.address, register, bytes((value >> 8, value & 255)))

    def read(self):
        # A power loss resets calibration/configuration, even if energy is still
        # larger than our previous reading by the time the bus recovers.
        if (self._read(0x02, 2) != self.calibration
                or self._read(0x01, 2) != self.ADC_CONFIG
                or self._read(0x00, 2) & 0x10):
            raise ValueError("INA228 reset or configuration changed")
        diagnostic = self._read(0x0B, 2)  # Read before ENERGY (clears ENERGYOF).
        energy_raw = self._read(0x09, 5)
        if diagnostic & 0xA00 or not diagnostic & 1:
            raise ValueError("INA228 overflow or trim memory fault")
        current = self._read(0x07, 3) >> 4
        if current & (1 << 19):
            current -= 1 << 20
        return {
            "supply_voltage_v": (self._read(0x05, 3) >> 4) * 195.3125e-6,
            "supply_current_ma": current * self.current_lsb * 1000,
            "power_w": self._read(0x08, 3) * 3.2 * self.current_lsb,
            "energy_raw": energy_raw,
        }
