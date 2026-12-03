TRANSPORT_MODE = "hc-12"  # "wifi" or "hc-12"

SENSORS = {
    # XIAO ESP32C3: D4/GPIO6 SDA, D5/GPIO7 SCL.
    "i2c": {"id": 0, "sda_pin": 6, "scl_pin": 7, "freq": 100000},
    "display": {
        "enabled": True,
        "share_sensor_i2c": True,
        "addr": 0x3C,
        "width": 128,
        "height": 64,
        "boot_message_seconds": 2,
        "power": {
            "enabled": False,  # OLED stays on the 3V3 rail; software blanking.
            "pin": 2,  # Unused while power switching is disabled.
            "active_high": False,
            "startup_ms": 100,
            "retry_ms": 5000,
        },
        "presence_sensor": {
            "enabled": True,
            "input_mode": "adc",
            "pin": 4,  # D2 / ADC1_CH4; GPIO10 has no ADC.
            "attenuation_db": 11,
            "threshold_volts": 2.4,
            "pull": None,
            "hold_seconds": 20,
        },
    },
    "ina228": {
        "enabled": True,
        "address": 0x40,
        "shunt_ohms": 0.015,
        "max_current_a": 2.0,
        "poll_interval_ms": 1000,
        "retry_interval_ms": 10000,
    },
    "bme680": {
        "enabled": True,
        "address": 0x77,  # Set to 0x76 or 0x77. Use None for auto-detect.
        "temp_offset_c": 0.0,
        "humidity_offset_pct": 0.0,
        "pressure_offset_hpa": 0.0,
    },
    "rtc": {
        "enabled": True,
        "address": 0x68,
    },
    "eeprom": {
        "enabled": True,
        "address": 0x57,  # AT24C32 commonly bundled with DS3231 modules.
    },
    "wind_speed": {
        "enabled": True,
        "pin": 10,  # D10; moved to free ADC1 GPIO4 for AM312.
        "pull_up": True,
        "kmh_per_hz": 2.4,
    },
    "wind_dir": {
        "enabled": True,
        "adc_pin": 3,
        "attenuation_db": 11,
        "lookup": None,  # [(read_u16 upper threshold, degrees, cardinal), ...]
    },
    "rain_gauge": {
        "enabled": True,
        "pin": 5,
        "pull_up": True,
        "mm_per_tip": 0.2794,
    },
}

EXPORTS = {
    "mqtt": {
        "enabled": True,
        "broker": "192.168.1.70",
        "port": 1883,
        "topic": "weather/sensors",
        "client_id": "xiao-c3-weather",
        "user": None,
        "password": None,
        "keepalive": 60,
        "ssl": False,
        "qos": 0,
        "retain": False,
    },
    "serial": {
        "enabled": False,
        "prefix": "JSON",
    },
    "hc12": {
        "enabled": True,
        "uart_id": 0,
        "tx_pin": 21,
        "rx_pin": 20,
        "baudrate": 9600,
        "prefix": "JSON",
        "chunk_size": 64,
        "chunk_delay_ms": 75,
    },
    "udp": {
        "enabled": False,
        "host": "192.168.1.52",
        "port": 9999,
    },
    "lorawan": {
        "enabled": False,
        "port": 1,
    },
}

APP = {
    "status_led_pin": None,
    "timezone": {
        "name": "Europe/Paris",
        "standard_offset_minutes": 60,
        "dst_offset_minutes": 120,
        "dst_rule": "eu",  # "eu" or "none"
        "standard_abbrev": "CET",
        "dst_abbrev": "CEST",
    },
    # NTP policy:
    # - "never": never sync from NTP
    # - "always": sync at every boot
    # - "auto": sync only if RTC/system year is below ntp_min_year
    # - "pin": sync only when ntp_trigger_pin is active at boot
    "ntp_sync_mode": "auto",
    "ntp_min_year": 2024,
    "ntp_trigger_pin": None,  # Example: 22
    "ntp_trigger_active_high": True,
    "ntp_trigger_pull": "up",  # "up", "down", or None
    "use_ntp": True,  # Legacy compatibility; ignored when ntp_sync_mode is set.
    "timing_profile": "test",  # "test" or "prod"
    "timing_profiles": {
        "test": {
            "acquisition_interval_seconds": 10,
            "aggregation_interval_seconds": 60,
            "web_refresh_seconds": 10,
        },
        "prod": {
            "acquisition_interval_seconds": 60,
            "aggregation_interval_seconds": 3600,
            "web_refresh_seconds": 60,
        },
    },
}

_timing_profile_name = APP.get("timing_profile", "prod")
_timing_profiles = APP.get("timing_profiles", {})
_timing_profile = _timing_profiles.get(_timing_profile_name, _timing_profiles.get("prod", {}))

APP["acquisition_interval_seconds"] = _timing_profile.get("acquisition_interval_seconds", 60)
APP["aggregation_interval_seconds"] = _timing_profile.get("aggregation_interval_seconds", 3600)
APP["web_refresh_seconds"] = _timing_profile.get("web_refresh_seconds", 60)
