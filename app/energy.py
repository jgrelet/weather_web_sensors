"""Independent energy polling; cumulative values never enter weather averages."""
import os
import time
from binascii import hexlify

from app.ina228 import INA228


class EnergyMonitor:
    def __init__(self, i2c, config, driver_factory=INA228):
        self.i2c = i2c
        self.config = config
        self._factory = driver_factory
        self._driver = None
        self._boot_id = hexlify(os.urandom(4)).decode()
        self._session = 0
        self._session_raw = 0
        self._session_ms = 0
        self._previous_raw = None
        self._last_poll = None
        self._clock = time.ticks_ms()
        self._window_ms = 0
        self._window_raw = 0
        self._window_complete = False
        self._window_lsb = 0
        self._latest = {}
        self._status = "waiting" if config.get("enabled", False) else "disabled"
        self._error = None

    def poll(self, force=False):
        now = time.ticks_ms()
        elapsed = max(0, time.ticks_diff(now, self._clock))
        self._clock = now
        self._window_ms += elapsed
        if self._status == "disabled":
            return
        interval = self.config.get(
            "poll_interval_ms" if self._driver else "retry_interval_ms",
            1000 if self._driver else 10000,
        )
        if not force and self._last_poll is not None and time.ticks_diff(now, self._last_poll) < interval:
            return
        previous_poll = self._last_poll
        self._last_poll = now
        try:
            if self._driver is None:
                self._driver = self._factory(
                    self.i2c,
                    address=self.config.get("address", 0x40),
                    shunt_ohms=self.config.get("shunt_ohms", 0.015),
                    max_current_a=self.config.get("max_current_a", 2.0),
                )
                self._session += 1
                self._session_raw = 0
                self._session_ms = 0
                self._previous_raw = None
            sample = self._driver.read()
            raw = sample.pop("energy_raw")
            if self._previous_raw is not None:
                if raw < self._previous_raw:
                    raise ValueError("INA228 energy counter decreased")
                delta = raw - self._previous_raw  # Integer subtraction before scaling.
                self._session_raw += delta
                self._session_ms += max(0, time.ticks_diff(now, previous_poll))
                self._window_raw += delta
            self._previous_raw = raw
            self._window_lsb = self._driver.energy_lsb_wh
            self._latest = sample
            self._status = "ok"
            self._error = None
        except (OSError, ValueError) as exc:
            self._error = str(exc)
            if self._status != "error":
                print("Energy monitor unavailable:", exc)
            self._status = "error"
            self._window_complete = False
            self._driver = None
            self._latest = {}
            self._previous_raw = None

    def snapshot(self):
        result = {"energy_status": self._status,
                  "energy_session": "{}-{}".format(self._boot_id, self._session)}
        if self._error:
            result["energy_error"] = self._error
        if self._status == "ok":
            result.update(self._latest)
            result["energy_total_wh"] = self._session_raw * self._window_lsb
            result["energy_duration_s"] = self._session_ms / 1000
            if self._session_ms:
                result["power_session_mean_w"] = (
                    result["energy_total_wh"] * 3600000 / self._session_ms
                )
        return result

    def close_window(self):
        self.poll(force=True)
        result = self.snapshot()
        result["energy_window_complete"] = self._window_complete and self._status == "ok"
        result["energy_window_duration_s"] = self._window_ms / 1000
        if result["energy_window_complete"] and self._window_ms:
            energy = self._window_raw * self._window_lsb
            result["energy_window_wh"] = energy
            result["power_window_mean_w"] = energy * 3600000 / self._window_ms
        self._window_raw = 0
        self._window_ms = 0
        self._window_complete = self._status == "ok"
        return result
