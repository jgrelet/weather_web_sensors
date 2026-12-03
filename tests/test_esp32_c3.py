"""Host-side behavioral tests; no physical hardware or network required."""
import json
import sys
import time
import types
import unittest
from unittest.mock import Mock, patch


class Clock:
    now = 0
    period = 1 << 30

    @classmethod
    def diff(cls, a, b):
        return (a - b + cls.period // 2) % cls.period - cls.period // 2


class Pin:
    IN, OUT, PULL_UP, PULL_DOWN, IRQ_FALLING = range(5)
    pins = {}

    def __init__(self, number, mode=None, pull=None, value=None):
        self.number = number
        if value is not None:
            self.pins[number] = value

    def value(self, value=None):
        if value is not None:
            self.pins[self.number] = value
        return self.pins.get(self.number, 0)

    def irq(self, **kwargs):
        pass


class FakeOLED:
    instances = []

    def __init__(self, *args, **kwargs):
        self.calls = []
        self.instances.append(self)

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, args))


class Bus:
    def __init__(self):
        self.registers = {0x3E: 0x5449, 0x3F: 0x2281, 0x0B: 1}

    def readfrom_mem(self, address, register, count):
        return self.registers.get(register, 0).to_bytes(count, "big")

    def writeto_mem(self, address, register, data):
        self.registers[register] = int.from_bytes(data, "big")


class MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stubs = patch.dict(sys.modules, {
            "machine": types.SimpleNamespace(Pin=Pin, ADC=Mock(), I2C=Mock(),
                                             RTC=Mock(), UART=Mock(),
                                             disable_irq=Mock(), enable_irq=Mock()),
            "bme680": types.SimpleNamespace(BME680_I2C=Mock()),
            "ssd1306": types.SimpleNamespace(SSD1306_I2C=FakeOLED),
            "ntptime": types.SimpleNamespace(settime=Mock()),
            "wlan": types.SimpleNamespace(set_wlan=Mock(), start_wlan=Mock(),
                                          stop_wlan=Mock(), wlan_ip=Mock()),
        })
        cls.stubs.start()
        cls.time_patch = patch.multiple(time, create=True,
            localtime=lambda: (2026, 12, 1, 12, 0, 0, 1, 335),
            ticks_ms=lambda: Clock.now,
            ticks_diff=Clock.diff,
            ticks_add=lambda a, b: (a + b) % Clock.period,
            sleep_ms=lambda ms: None)
        cls.time_patch.start()
        from app.ina228 import INA228
        from app.energy import EnergyMonitor
        from app.display import Display
        from app import runtime
        cls.INA228, cls.EnergyMonitor, cls.Display = INA228, EnergyMonitor, Display
        cls.runtime = runtime

    @classmethod
    def tearDownClass(cls):
        cls.time_patch.stop()
        cls.stubs.stop()

    def setUp(self):
        Clock.now = 0
        Pin.pins = {}
        FakeOLED.instances = []

    def test_driver_scaling_and_signed_current(self):
        bus = Bus()
        driver = self.INA228(bus)
        bus.registers.update({5: 25600 << 4, 7: ((1 << 20) - 1000) << 4,
                              8: 10000, 9: 123456})
        sample = driver.read()
        self.assertAlmostEqual(sample["supply_voltage_v"], 5.0)
        self.assertAlmostEqual(sample["supply_current_ma"], -1000 * 2 / 524288 * 1000)
        self.assertAlmostEqual(sample["power_w"], 10000 * 3.2 * 2 / 524288)
        self.assertEqual(sample["energy_raw"], 123456)
        self.assertAlmostEqual(driver.energy_lsb_wh, 51.2 * 2 / 524288 / 3600)
        self.assertEqual(bus.registers[2], 750)
        self.assertEqual(bus.registers[1] >> 12, 0xB)

    def test_driver_rejects_wrong_identity(self):
        bus = Bus()
        bus.registers[0x3F] = 0x2380
        with self.assertRaisesRegex(ValueError, "identity"):
            self.INA228(bus)

    def test_driver_detects_reset_and_overflow(self):
        bus = Bus()
        driver = self.INA228(bus)
        bus.registers[2] = 0
        with self.assertRaisesRegex(ValueError, "reset"):
            driver.read()
        bus.registers[2] = driver.calibration
        bus.registers[0x0B] = 0x801
        with self.assertRaisesRegex(ValueError, "overflow"):
            driver.read()

    def test_driver_rejects_unrepresentable_current(self):
        with self.assertRaises(ValueError):
            self.INA228(Bus(), max_current_a=20)

    def monitor(self):
        driver = Mock(energy_lsb_wh=0.000001)
        driver.read.side_effect = lambda: {"energy_raw": Clock.now * 10, "power_w": 36.0}
        monitor = self.EnergyMonitor(None, {"enabled": True}, driver_factory=Mock(return_value=driver))
        monitor.poll()
        return monitor, driver

    def test_energy_mean_and_window_deltas(self):
        monitor, _ = self.monitor()
        Clock.now = 1000
        self.assertFalse(monitor.close_window()["energy_window_complete"])
        Clock.now = 3000
        result = monitor.close_window()
        self.assertTrue(result["energy_window_complete"])
        self.assertAlmostEqual(result["energy_window_wh"], 0.02)
        self.assertAlmostEqual(result["power_window_mean_w"], 36)
        self.assertAlmostEqual(result["energy_total_wh"], 0.03)
        self.assertAlmostEqual(result["power_session_mean_w"], 36)

    def test_read_error_invalidates_period_and_starts_new_session(self):
        monitor, driver = self.monitor()
        original = monitor.snapshot()["energy_session"]
        monitor.close_window()
        driver.read.side_effect = OSError("bus disconnected")
        Clock.now = 1000
        monitor.poll()
        self.assertEqual(monitor.snapshot()["energy_status"], "error")
        self.assertNotIn("power_w", monitor.snapshot())
        driver.read.side_effect = lambda: {"energy_raw": Clock.now, "power_w": 1}
        Clock.now = 11000
        monitor.poll()
        self.assertNotEqual(original, monitor.snapshot()["energy_session"])
        result = monitor.close_window()
        self.assertFalse(result["energy_window_complete"])
        self.assertNotIn("power_window_mean_w", result)
        Clock.now = 12000
        self.assertTrue(monitor.close_window()["energy_window_complete"])

    def test_decreasing_counter_is_not_negative_energy(self):
        monitor, driver = self.monitor()
        Clock.now = 1000
        monitor.poll()
        driver.read.side_effect = lambda: {"energy_raw": 1}
        Clock.now = 2000
        monitor.poll()
        self.assertEqual(monitor.snapshot()["energy_status"], "error")

    def test_energy_tick_wrap_and_fractional_poll_boundary(self):
        Clock.now = Clock.period - 500
        raw = [0]
        driver = Mock(energy_lsb_wh=0.000001)
        driver.read.side_effect = lambda: {"energy_raw": raw[0]}
        monitor = self.EnergyMonitor(None, {"enabled": True}, driver_factory=Mock(return_value=driver))
        monitor.poll()
        monitor.close_window()
        Clock.now = 250
        raw[0] = 1000
        result = monitor.close_window()  # Must force a read even before 1 s.
        self.assertEqual(result["energy_duration_s"], 0.75)
        self.assertAlmostEqual(result["power_window_mean_w"], 4.8)

    def test_disabled_monitor_does_not_access_bus(self):
        factory = Mock()
        monitor = self.EnergyMonitor(None, {"enabled": False}, driver_factory=factory)
        monitor.poll()
        self.assertEqual(monitor.snapshot()["energy_status"], "disabled")
        factory.assert_not_called()

    def test_weather_statistics_do_not_average_energy(self):
        from app.stats_buffer import CircularStatsBuffer
        stats = CircularStatsBuffer(2)
        stats.add({"temperature_c": 10, "energy_total_wh": 100, "energy_error": "old"})
        stats.add({"temperature_c": 20, "energy_total_wh": 200})
        result = stats.build_snapshot(60)
        self.assertEqual(result["temperature_c"], 15)
        self.assertNotIn("energy_total_wh", result)
        self.assertNotIn("energy_error", result)

    def display(self):
        return self.Display(None, presence_cfg={"enabled": True, "pin": 10, "hold_seconds": 1},
                            power_cfg={"enabled": True, "pin": 2, "active_high": False})

    def test_oled_fet_cycle_reinitializes_controller(self):
        display = self.display()
        self.assertEqual(Pin.pins[2], 1)
        display.show_reading({"temperature_c": 20})
        self.assertEqual(Pin.pins[2], 0)
        first = FakeOLED.instances[-1]
        Clock.now = 1100
        display.poll()
        self.assertEqual(Pin.pins[2], 1)
        Pin.pins[10] = 1
        display.poll()
        self.assertEqual(Pin.pins[2], 0)
        self.assertIsNot(first, FakeOLED.instances[-1])
        self.assertTrue(any(name == "show" for name, _ in FakeOLED.instances[-1].calls))

    def test_absent_oled_is_retried_without_stopping_station(self):
        display = self.display()
        with patch("app.display.SSD1306_I2C", side_effect=OSError("missing")) as factory:
            display.show_reading({})
            self.assertEqual(Pin.pins[2], 1)
            display.poll()
            self.assertEqual(factory.call_count, 1)
            Clock.now = 6000
            Pin.pins[10] = 1
            display.poll()
            self.assertEqual(factory.call_count, 2)

    def test_adc_presence_blanks_and_wakes_oled_without_supply_switch(self):
        adc = Mock()
        adc.read_uv.return_value = 0
        with patch("app.display.ADC") as adc_class:
            adc_class.return_value = adc
            display = self.Display(None, presence_cfg={
                "enabled": True, "input_mode": "adc", "pin": 4,
                "threshold_volts": 2.4, "attenuation_db": 11, "hold_seconds": 1,
            }, power_cfg={"enabled": False})
            adc.atten.assert_called_once_with(adc_class.ATTN_11DB)
            display.show_reading({"temperature_c": 20})
            oled = FakeOLED.instances[-1]
            Clock.now = 1100
            display.poll()
            self.assertIn(("poweroff", ()), oled.calls)
            adc.read_uv.return_value = 2399000
            display.poll()
            self.assertFalse(display._visible)
            adc.read_uv.return_value = 2400000
            display.poll()
            self.assertIn(("poweron", ()), oled.calls)
            self.assertIs(oled, FakeOLED.instances[-1])
            self.assertNotIn(2, Pin.pins)
            display.suppress_presence_until_low()
            Clock.now = 2200
            display.poll()
            self.assertFalse(display._visible)
            adc.read_uv.return_value = 0
            display.poll()
            adc.read_uv.return_value = 3000000
            display.poll()
            self.assertTrue(display._visible)

    def test_web_preserves_weather_and_displays_energy(self):
        from app.web import render_html
        html = render_html({"temperature_c": 20, "energy_status": "ok",
                            "energy_total_wh": 0.125, "power_window_mean_w": 0.25})
        self.assertIn("20 C", html)
        self.assertIn("0.2500 W", html)
        self.assertIn("0.12500 Wh", html)
        self.assertNotIn("BME280", html)

    def test_web_does_not_mix_energy_sessions(self):
        result = self.runtime._build_web_reading(
            {"energy_status": "ok", "energy_session": "new"},
            {"energy_session": "old", "power_window_mean_w": 1,
             "energy_window_complete": True})
        self.assertNotIn("power_window_mean_w", result)
        self.assertNotIn("energy_window_complete", result)

    def test_remote_status_protocol_still_works(self):
        exporter = Mock()
        state = {"profile": "prod", "acquisition_interval_ms": 60000,
                 "aggregation_interval_ms": 3600000, "rtc_valid": True}
        changed = self.runtime._handle_remote_command(
            'CMD {"id":"status-1","action":"get_status"}', exporter, {}, state)
        self.assertFalse(changed)
        prefix, response = exporter.write_control.call_args.args
        self.assertEqual(prefix, "ACK")
        self.assertTrue(response["ok"])
        self.assertIn("pico_time", response["result"])

    def test_remote_wifi_and_profile_protocol(self):
        exporter = Mock()
        state = {"profile": "test", "acquisition_interval_ms": 10000,
                 "aggregation_interval_ms": 60000, "rtc_valid": True}
        with patch.object(self.runtime, "_save_remote_profile"):
            changed = self.runtime._handle_remote_command(
                'CMD {"id":"p1","action":"set_profile","profile":"prod"}', exporter, {}, state)
        self.assertTrue(changed)
        self.assertEqual(state["aggregation_interval_ms"], 3600000)
        self.runtime._handle_remote_command(
            'CMD {"id":"w1","action":"set_wifi","enabled":true,"duration_seconds":900}',
            exporter, {}, state)
        self.assertEqual(state["wifi_state"], "connecting")
        self.runtime._handle_remote_command(
            'CMD {"id":"w2","action":"set_wifi","enabled":false}', exporter, {}, state)
        self.assertEqual(state["wifi_state"], "inactive")

    def test_bme680_rejects_bmp280_identity(self):
        from sensors.bme680_sensor import BME680Sensor
        bus = Mock()
        bus.scan.return_value = [0x77]
        bus.readfrom_mem.return_value = b"\x58"
        with self.assertRaisesRegex(RuntimeError, "0x61"):
            BME680Sensor(i2c=bus, address=0x77)

    def test_unix_clock_on_esp32_epoch(self):
        from app.clock import unix_time, unix_gmtime
        def esp_gmtime(seconds):
            return (2000, 1, 1, 0, 0, 0, 5, 1) if seconds == 0 else (2026, 12, 1, 0, 0, 0, 1, 335)
        with patch.object(time, "gmtime", side_effect=esp_gmtime) as convert:
            with patch.object(time, "time", return_value=849441600):
                self.assertEqual(unix_time(), 1796126400)
            unix_gmtime(1796126400)
            convert.assert_called_with(849441600)

    def test_unix_clock_on_rp2_epoch(self):
        from app.clock import unix_time
        with patch.object(time, "time", return_value=1796126400):
            self.assertEqual(unix_time(), 1796126400)

    def test_set_time_command_converts_unix_before_setting_rtc(self):
        state = {"profile": "prod", "acquisition_interval_ms": 60000,
                 "aggregation_interval_ms": 3600000, "rtc_valid": True}
        exporter = Mock()
        with patch.object(self.runtime, "unix_gmtime", return_value=(2026, 12, 1, 0, 0, 0, 1, 335)) as convert:
            with patch.object(self.runtime, "_save_rtc_to_ds3231", return_value=True):
                self.runtime._handle_remote_command(
                    'CMD {"id":"t1","action":"set_time","utc":1796126400}', exporter, {}, state)
        convert.assert_called_once_with(1796126400)
        self.runtime.RTC.return_value.datetime.assert_called_with((2026, 12, 1, 1, 0, 0, 0, 0))
        self.assertTrue(exporter.write_control.call_args.args[1]["ok"])

    def test_wind_and_rain_counts_across_acquisitions(self):
        from sensors.wind_speed_sensor import WindSpeedSensor
        from sensors.rain_gauge_sensor import RainGaugeSensor
        wind = WindSpeedSensor(pin=4)
        rain = RainGaugeSensor(pin=5)
        for _ in range(10):
            wind._on_pulse(None)
        for _ in range(3):
            rain._on_tip(None)
        Clock.now = 2000
        self.assertEqual(wind.read()["wind_speed_kmh"], 12)
        self.assertEqual(rain.read()["rain_tips"], 3)
        Clock.now = 4000
        self.assertEqual(wind.read()["wind_pulses"], 0)
        self.assertEqual(rain.read()["rain_mm_total"], 0.838)

    def test_wind_direction_requires_calibration(self):
        from sensors.wind_dir_sensor import WindDirectionSensor
        with patch("sensors.wind_dir_sensor.ADC") as adc:
            adc.return_value.read_u16.return_value = 12000
            sensor = WindDirectionSensor()
            self.assertIsNone(sensor.read()["wind_dir_deg"])
            sensor = WindDirectionSensor(lookup=[(15000, 0, "N"), (65535, 90, "E")])
            self.assertEqual(sensor.read()["wind_dir_cardinal"], "N")
            adc.return_value.read_u16.return_value = 30000
            self.assertEqual(sensor.read()["wind_dir_cardinal"], "E")


if __name__ == "__main__":
    unittest.main()
