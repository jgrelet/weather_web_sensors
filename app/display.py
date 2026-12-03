import time

from machine import ADC, Pin
from ssd1306 import SSD1306_I2C
from config import APP
from app.timezone_utils import get_timezone_config, localtime_from_utc


class Display:
    def __init__(self, i2c, width=128, height=64, addr=None,
                 timezone_cfg=None, presence_cfg=None, boot_message_seconds=0,
                 power_cfg=None):
        self._i2c = i2c
        self._width = width
        self._height = height
        self._addr = 0x3C if addr is None else addr
        self._timezone_cfg = timezone_cfg or get_timezone_config(APP)
        self._boot_message_ms = max(0, int(boot_message_seconds * 1000))
        self._last_reading = None
        self._oled = None
        self._visible = False
        self._display_until_ms = None
        self._last_attempt = None
        self._presence_suppressed_until_low = False
        power_cfg = power_cfg or {}
        self._power_on_value = int(bool(power_cfg.get("active_high", False)))
        self._startup_ms = max(0, int(power_cfg.get("startup_ms", 100)))
        self._retry_ms = max(100, int(power_cfg.get("retry_ms", 5000)))
        self._power_pin = None
        if power_cfg.get("enabled", False):
            self._power_pin = Pin(power_cfg["pin"], Pin.OUT,
                                  value=1 - self._power_on_value)
        presence_cfg = presence_cfg or {}
        self._presence_enabled = presence_cfg.get("enabled", False)
        self._hold_ms = max(1, int(presence_cfg.get("hold_seconds", 20))) * 1000
        self._presence_pin = None
        self._presence_adc = None
        if self._presence_enabled:
            if presence_cfg.get("input_mode", "digital") == "adc":
                self._presence_adc = ADC(Pin(presence_cfg["pin"]))
                attenuation = {0: ADC.ATTN_0DB, 2.5: ADC.ATTN_2_5DB,
                               6: ADC.ATTN_6DB, 11: ADC.ATTN_11DB}
                self._presence_adc.atten(attenuation[presence_cfg.get("attenuation_db", 11)])
                self._presence_threshold_uv = int(presence_cfg.get("threshold_volts", 2.4) * 1000000)
            else:
                pull = {"up": Pin.PULL_UP, "down": Pin.PULL_DOWN}.get(presence_cfg.get("pull"))
                self._presence_pin = Pin(presence_cfg["pin"], Pin.IN, pull)
        self._extend_visibility()

    def _extend_visibility(self):
        self._display_until_ms = time.ticks_add(time.ticks_ms(), self._hold_ms)

    def _power_on(self):
        if self._visible:
            return True
        now = time.ticks_ms()
        if self._last_attempt is not None and time.ticks_diff(now, self._last_attempt) < self._retry_ms:
            return False
        self._last_attempt = now
        try:
            if self._power_pin is not None:
                self._power_pin.value(self._power_on_value)
                time.sleep_ms(self._startup_ms)
            if self._oled is None:
                self._oled = SSD1306_I2C(self._width, self._height, self._i2c, addr=self._addr)
            else:
                self._oled.poweron()
            self._visible = True
            return True
        except OSError as exc:
            self._failed(exc)
            return False

    def _failed(self, exc):
        print("OLED unavailable:", exc)
        self._oled = None
        self._visible = False
        self._last_attempt = time.ticks_ms()
        if self._power_pin is not None:
            self._power_pin.value(1 - self._power_on_value)

    def _power_off(self):
        if self._power_pin is not None:
            self._power_pin.value(1 - self._power_on_value)
            self._oled = None  # Full controller initialization after power returns.
        elif self._oled is not None:
            try:
                self._oled.poweroff()
            except OSError as exc:
                self._failed(exc)
        self._visible = False
        self._last_attempt = None

    def _read_presence(self):
        if self._presence_adc is not None:
            return int(self._presence_adc.read_uv() >= self._presence_threshold_uv)
        return self._presence_pin.value() if self._presence_pin is not None else 0

    def poll(self):
        if not self._presence_enabled:
            if not self._visible and self._power_on() and self._last_reading:
                self._draw(self._last_reading)
            return
        presence = self._read_presence()
        if self._presence_suppressed_until_low and not presence:
            self._presence_suppressed_until_low = False
        if presence and not self._presence_suppressed_until_low:
            self._extend_visibility()
        wanted = time.ticks_diff(self._display_until_ms, time.ticks_ms()) > 0
        if wanted and not self._visible:
            if self._power_on() and self._last_reading:
                self._draw(self._last_reading)
        elif not wanted and self._visible:
            self._power_off()

    def suppress_presence_until_low(self):
        if self._presence_enabled:
            self._presence_suppressed_until_low = True

    def show_boot(self, lines):
        self._extend_visibility()
        if not self._power_on():
            return
        try:
            self._oled.fill(0)
            for row, line in enumerate(lines):
                self._oled.text(line, 0, row * 12)
            self._oled.show()
            if self._boot_message_ms:
                time.sleep_ms(self._boot_message_ms)
        except OSError as exc:
            self._failed(exc)

    def show_reading(self, data):
        self._last_reading = dict(data or {})
        self.poll()
        if self._visible:
            self._draw(self._last_reading)

    def _draw(self, data):
        try:
            self._render_reading(data)
        except OSError as exc:
            self._failed(exc)

    def _render_reading(self, data):
        self._oled.fill(0)
        now = localtime_from_utc(time.localtime(), self._timezone_cfg)
        self._oled.text(
            "{:02d}/{:02d} {:02d}:{:02d}:{:02d}".format(
                now[1], now[2], now[3], now[4], now[5]
            ),
            0,
            0,
        )
        self._oled.hline(0, 10, 128, 1)
        self._oled.text(
            "T:{}C H:{}%".format(
                data.get("temperature_c", "-"), data.get("humidity_pct", "-")
            ),
            0,
            18,
        )
        self._oled.text("P:{}hPa".format(data.get("pressure_hpa", "-")), 0, 30)
        self._oled.text(
            "W:{}km/h {}".format(
                data.get("wind_speed_kmh", "-"), data.get("wind_dir_cardinal", "-")
            ),
            0,
            42,
        )
        self._oled.text("R:{}mm".format(data.get("rain_mm_total", "-")), 0, 54)
        self._oled.show()
