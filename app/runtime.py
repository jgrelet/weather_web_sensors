import gc
import os
import socket
import time
import ntptime

try:
    import ujson as json
except ImportError:
    import json

from machine import I2C, Pin, RTC

from wlan import set_wlan, start_wlan, stop_wlan, wlan_ip
from config import APP, EXPORTS, SENSORS, TRANSPORT_MODE
from sensors import (
    BME680Sensor,
    RainGaugeSensor,
    SensorManager,
    WindDirectionSensor,
    WindSpeedSensor,
)
from app.display import Display
from app.energy import EnergyMonitor
from app.clock import unix_time, unix_gmtime
from app.exporters import (
    ExportManager,
    Hc12Exporter,
    LoRaWanExporter,
    MqttExporter,
    SerialExporter,
    UdpExporter,
)
from app.stats_buffer import CircularStatsBuffer
from app.timezone_utils import format_datetime, get_timezone_config, localtime_from_utc, timezone_name
from app.web import render_html


REMOTE_CONFIG_PATH = "data/remote_config.json"
REMOTE_WIFI_CONNECT_TIMEOUT_MS = 20000
REMOTE_WIFI_DEFAULT_DURATION_SECONDS = 900


def _bcd_to_dec(value):
    return ((value >> 4) * 10) + (value & 0x0F)


def _dec_to_bcd(value):
    return ((value // 10) << 4) | (value % 10)


def _open_i2c_from_cfg(i2c_cfg):
    return I2C(
        i2c_cfg["id"],
        sda=Pin(i2c_cfg["sda_pin"]),
        scl=Pin(i2c_cfg["scl_pin"]),
        freq=i2c_cfg["freq"],
    )


def _read_ds3231_datetime(i2c, address):
    raw = i2c.readfrom_mem(address, 0x00, 7)
    second = _bcd_to_dec(raw[0] & 0x7F)
    minute = _bcd_to_dec(raw[1] & 0x7F)
    hour = _bcd_to_dec(raw[2] & 0x3F)
    weekday = (_bcd_to_dec(raw[3] & 0x07) - 1) % 7
    day = _bcd_to_dec(raw[4] & 0x3F)
    month = _bcd_to_dec(raw[5] & 0x1F)
    year = 2000 + _bcd_to_dec(raw[6])
    return (year, month, day, weekday, hour, minute, second, 0)


def _write_ds3231_datetime(i2c, address, dt):
    year, month, day, weekday, hour, minute, second, _ = dt
    payload = bytes(
        [
            _dec_to_bcd(second),
            _dec_to_bcd(minute),
            _dec_to_bcd(hour),
            _dec_to_bcd((weekday % 7) + 1),
            _dec_to_bcd(day),
            _dec_to_bcd(month),
            _dec_to_bcd(year % 100),
        ]
    )
    i2c.writeto_mem(address, 0x00, payload)


def _is_datetime_valid(min_year):
    year = time.localtime()[0]
    return year >= min_year


def _load_rtc_from_ds3231(i2c_cfg, rtc_cfg, min_year):
    if not rtc_cfg.get("enabled", False):
        return False
    try:
        i2c = _open_i2c_from_cfg(i2c_cfg)
        dt = _read_ds3231_datetime(i2c, rtc_cfg.get("address", 0x68))
        RTC().datetime(dt)
        return _is_datetime_valid(min_year)
    except Exception as exc:
        print("RTC load skipped:", exc)
        return False


def _save_rtc_to_ds3231(i2c_cfg, rtc_cfg):
    if not rtc_cfg.get("enabled", False):
        return False
    try:
        i2c = _open_i2c_from_cfg(i2c_cfg)
        _write_ds3231_datetime(i2c, rtc_cfg.get("address", 0x68), RTC().datetime())
        return True
    except Exception as exc:
        print("RTC save skipped:", exc)
        return False


def _resolve_ntp_mode(app_cfg):
    mode = app_cfg.get("ntp_sync_mode")
    if mode:
        return str(mode).lower()
    # Backward compatibility with legacy `use_ntp` setting.
    return "always" if app_cfg.get("use_ntp", False) else "never"


def _is_ntp_pin_requested(app_cfg):
    pin_no = app_cfg.get("ntp_trigger_pin")
    if pin_no is None:
        return False

    pull = app_cfg.get("ntp_trigger_pull", "up")
    pin_pull = None
    if pull == "up":
        pin_pull = Pin.PULL_UP
    elif pull == "down":
        pin_pull = Pin.PULL_DOWN

    if pin_pull is None:
        pin = Pin(pin_no, Pin.IN)
    else:
        pin = Pin(pin_no, Pin.IN, pin_pull)
    is_high = pin.value() == 1
    active_high = app_cfg.get("ntp_trigger_active_high", True)
    return is_high if active_high else not is_high


def _should_sync_ntp(app_cfg, rtc_valid):
    mode = _resolve_ntp_mode(app_cfg)
    if mode == "never":
        return False
    if mode == "always":
        return True
    if mode == "auto":
        return not rtc_valid
    if mode == "pin":
        return _is_ntp_pin_requested(app_cfg)
    # Safe fallback: do not sync if mode is unknown.
    return False


def _build_sensor_manager():
    i2c_cfg = SENSORS["i2c"]
    shared_i2c = _open_i2c_from_cfg(i2c_cfg)
    display_cfg = SENSORS.get("display", {})
    sensor_list = []

    bme = None
    bme_cfg = SENSORS["bme680"]
    if bme_cfg["enabled"]:
        bme = BME680Sensor(
            i2c=shared_i2c,
            i2c_id=i2c_cfg["id"],
            sda_pin=i2c_cfg["sda_pin"],
            scl_pin=i2c_cfg["scl_pin"],
            i2c_freq=i2c_cfg["freq"],
            address=bme_cfg.get("address"),
            temp_offset_c=bme_cfg["temp_offset_c"],
            humidity_offset_pct=bme_cfg["humidity_offset_pct"],
            pressure_offset_hpa=bme_cfg["pressure_offset_hpa"],
        )
        sensor_list.append(bme)

    ws_cfg = SENSORS["wind_speed"]
    if ws_cfg["enabled"]:
        sensor_list.append(
            WindSpeedSensor(
                pin=ws_cfg["pin"],
                pull_up=ws_cfg["pull_up"],
                kmh_per_hz=ws_cfg["kmh_per_hz"],
            )
        )

    wd_cfg = SENSORS["wind_dir"]
    if wd_cfg["enabled"]:
        sensor_list.append(WindDirectionSensor(
            adc_pin=wd_cfg["adc_pin"],
            attenuation_db=wd_cfg.get("attenuation_db", 11),
            lookup=wd_cfg.get("lookup"),
        ))

    rg_cfg = SENSORS["rain_gauge"]
    if rg_cfg["enabled"]:
        sensor_list.append(
            RainGaugeSensor(
                pin=rg_cfg["pin"],
                pull_up=rg_cfg["pull_up"],
                mm_per_tip=rg_cfg["mm_per_tip"],
            )
        )

    i2c_for_display = None
    display_addr = display_cfg.get("addr")
    if display_cfg.get("enabled", True):
        if display_cfg.get("share_sensor_i2c", False):
            i2c_for_display = shared_i2c
        else:
            i2c_for_display = I2C(
                display_cfg.get("id", i2c_cfg["id"]),
                sda=Pin(display_cfg.get("sda_pin", i2c_cfg["sda_pin"])),
                scl=Pin(display_cfg.get("scl_pin", i2c_cfg["scl_pin"])),
                freq=display_cfg.get("freq", i2c_cfg["freq"]),
            )
    return SensorManager(sensor_list), i2c_for_display, display_addr, display_cfg, shared_i2c


def _send_html(conn, html):
    body = html.encode("utf-8")
    headers = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        "Cache-Control: no-store\r\n"
        "Content-Length: {}\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).format(len(body))
    conn.sendall(headers.encode("utf-8"))
    conn.sendall(body)


def _send_redirect(conn, location="/"):
    headers = (
        "HTTP/1.1 303 See Other\r\n"
        "Location: {}\r\n"
        "Cache-Control: no-store\r\n"
        "Content-Length: 0\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).format(location)
    conn.sendall(headers.encode("utf-8"))


def _open_http_server(ip):
    bind_addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    except Exception:
        pass
    server.bind(bind_addr)
    server.listen(5)
    server.settimeout(0.1)
    print("HTTP server ready on http://{}".format(ip))
    print("HTTP bind address:", bind_addr)
    return server


def _close_http_server(server):
    if server:
        try:
            server.close()
        except Exception:
            pass


def _path_only(path):
    if not path:
        return "/"
    return path.split("?", 1)[0]


def _parse_http_path(request_bytes):
    try:
        request_line = request_bytes.decode().split("\r\n", 1)[0]
        parts = request_line.split(" ")
        if len(parts) >= 2:
            return parts[1]
    except Exception:
        pass
    return "/"


def _manual_ntp_sync(i2c_cfg, rtc_cfg, tz_cfg):
    try:
        ntptime.settime()
        _save_rtc_to_ds3231(i2c_cfg, rtc_cfg)
        ts = localtime_from_utc(time.localtime(), tz_cfg)
        return "NTP sync OK {} ({})".format(
            format_datetime(ts),
            timezone_name(time.localtime(), tz_cfg),
        )
    except Exception as exc:
        return "NTP sync failed: {}".format(exc)


def _print_export_modes(transport_mode, mqtt_cfg, serial_cfg, hc12_cfg, udp_cfg, lorawan_cfg):
    print("Transmission modes:")
    print("Selected transport:", transport_mode)
    if mqtt_cfg.get("enabled", False):
        topic = mqtt_cfg.get("topic", "weather/sensors")
        print(
            " - MQTT: ON -> {}:{} raw_topic={} every {} s | aggregated_topic={} every {} s".format(
                mqtt_cfg.get("broker"),
                mqtt_cfg.get("port", 1883),
                _mqtt_raw_topic(topic),
                APP.get("acquisition_interval_seconds", APP.get("web_refresh_seconds", 8)),
                topic,
                APP.get("aggregation_interval_seconds", 300),
            )
        )
    else:
        print(" - MQTT: OFF")

    if hc12_cfg.get("enabled", False) and transport_mode == "hc-12":
        print(
            " - HC-12: ON -> UART{} TX=GP{} RX=GP{} baud={} raw_prefix={} aggregated_prefix={}".format(
                hc12_cfg.get("uart_id", 0),
                hc12_cfg.get("tx_pin", 0),
                hc12_cfg.get("rx_pin", 1),
                hc12_cfg.get("baudrate", 9600),
                _serial_raw_prefix(hc12_cfg.get("prefix", "JSON")),
                hc12_cfg.get("prefix", "JSON"),
            )
        )
    else:
        print(" - HC-12: OFF")

    if udp_cfg.get("enabled", False):
        print(
            " - UDP: ON -> {}:{} raw every {} s | aggregated every {} s".format(
                udp_cfg.get("host"),
                udp_cfg.get("port", 9999),
                APP.get("acquisition_interval_seconds", APP.get("web_refresh_seconds", 8)),
                APP.get("aggregation_interval_seconds", 300),
            )
        )
    else:
        print(" - UDP: OFF")

    if serial_cfg.get("enabled", False):
        print(
            " - SERIAL: ON (raw_prefix={} every {} s | aggregated_prefix={} every {} s)".format(
                _serial_raw_prefix(serial_cfg.get("prefix", "JSON")),
                APP.get("acquisition_interval_seconds", APP.get("web_refresh_seconds", 8)),
                serial_cfg.get("prefix", "JSON"),
                APP.get("aggregation_interval_seconds", 300),
            )
        )
    else:
        print(" - SERIAL: OFF")

    if lorawan_cfg.get("enabled", False):
        print(
            " - LORAWAN: ON (port={} raw every {} s | aggregated every {} s)".format(
                lorawan_cfg.get("port", 1),
                APP.get("acquisition_interval_seconds", APP.get("web_refresh_seconds", 8)),
                APP.get("aggregation_interval_seconds", 300),
            )
        )
    else:
        print(" - LORAWAN: OFF")

    print("Export trigger: raw sensor snapshots and aggregated snapshots are exported separately.")


def _mqtt_raw_topic(base_topic):
    return "{}/raw".format(base_topic.rstrip("/"))


def _serial_raw_prefix(base_prefix):
    if not base_prefix:
        return "RAW"
    return "{}_RAW".format(base_prefix)


def _build_export_payload(reading, export_mode, emitted_at, interval_seconds):
    payload = dict(reading or {})
    payload["export_mode"] = export_mode
    payload["export_interval_seconds"] = int(interval_seconds)
    if payload.get("timestamp") is None:
        payload["timestamp"] = emitted_at
    return payload


def _interval_ms(seconds, default_seconds):
    if seconds is None:
        seconds = default_seconds
    try:
        seconds = float(seconds)
    except Exception:
        seconds = default_seconds
    if seconds <= 0:
        seconds = 1
    return int(seconds * 1000)


def _sensor_acquisition_interval_ms(app_cfg):
    seconds = app_cfg.get("acquisition_interval_seconds")
    if seconds is None:
        seconds = app_cfg.get("web_refresh_seconds", 8)
    return _interval_ms(seconds, 8)


def _aggregation_interval_ms(app_cfg, sensor_interval_ms):
    aggregation_ms = _interval_ms(
        app_cfg.get("aggregation_interval_seconds"),
        sensor_interval_ms / 1000,
    )
    if aggregation_ms < sensor_interval_ms:
        return sensor_interval_ms
    return aggregation_ms


def _buffer_capacity(sensor_interval_ms, aggregation_interval_ms):
    return max(1, (aggregation_interval_ms + sensor_interval_ms - 1) // sensor_interval_ms)


def _profile_timing(profile_name):
    profiles = APP.get("timing_profiles", {})
    if profile_name not in profiles:
        raise ValueError("unsupported profile: {}".format(profile_name))
    profile = profiles[profile_name]
    acquisition_ms = _interval_ms(profile.get("acquisition_interval_seconds"), 60)
    aggregation_ms = _interval_ms(profile.get("aggregation_interval_seconds"), 3600)
    if aggregation_ms < acquisition_ms:
        aggregation_ms = acquisition_ms
    return acquisition_ms, aggregation_ms


def _load_remote_profile():
    default_profile = APP.get("timing_profile", "prod")
    try:
        with open(REMOTE_CONFIG_PATH, "r") as config_file:
            remote_config = json.load(config_file)
        profile_name = remote_config.get("timing_profile", default_profile)
        _profile_timing(profile_name)
        return profile_name
    except OSError:
        return default_profile
    except Exception as exc:
        print("Remote configuration ignored:", exc)
        return default_profile


def _save_remote_profile(profile_name):
    temporary_path = REMOTE_CONFIG_PATH + ".tmp"
    with open(temporary_path, "w") as config_file:
        json.dump({"timing_profile": profile_name}, config_file)
    try:
        os.remove(REMOTE_CONFIG_PATH)
    except OSError:
        pass
    os.rename(temporary_path, REMOTE_CONFIG_PATH)


def _perform_acquisition(sensors, display):
    started_ms = time.ticks_ms()
    reading = sensors.read_all()
    if display:
        display.show_reading(reading)
    duration_ms = time.ticks_diff(time.ticks_ms(), started_ms)
    return reading, duration_ms


def _log_export_results(export_results, export_mode):
    for exporter_name, exporter_result in export_results.items():
        if isinstance(exporter_result, str):
            print(
                "Export error [{}:{}]: {}".format(
                    export_mode, exporter_name, exporter_result
                )
            )
        elif exporter_result:
            print("Exported {} via {}.".format(export_mode, exporter_name))


def _build_web_reading(last_reading, aggregate_reading=None):
    snapshot = dict(last_reading or {})
    if aggregate_reading:
        for key, value in aggregate_reading.items():
            if key.startswith("energy_window_") or key == "power_window_mean_w":
                if (snapshot.get("energy_status") == "ok"
                        and snapshot.get("energy_session") == aggregate_reading.get("energy_session")):
                    snapshot[key] = value
                continue
            if (
                key.startswith("aggregation_")
                or key.endswith("_mean")
                or key.endswith("_median")
                or key.endswith("_stddev")
                or key.endswith("_samples")
                or key.endswith("_sum")
            ):
                snapshot[key] = value
    return snapshot


def _remote_status_payload(runtime_state):
    remaining_seconds = None
    disable_at_ms = runtime_state.get("wifi_disable_at_ms")
    if disable_at_ms is not None:
        remaining_ms = time.ticks_diff(disable_at_ms, time.ticks_ms())
        remaining_seconds = max(0, remaining_ms // 1000)
    return {
        "transport": "hc-12",
        "profile": runtime_state["profile"],
        "acquisition_interval_seconds": runtime_state["acquisition_interval_ms"] // 1000,
        "aggregation_interval_seconds": runtime_state["aggregation_interval_ms"] // 1000,
        "wifi_enabled": runtime_state.get("wifi_state") == "active",
        "wifi_state": runtime_state.get("wifi_state", "inactive"),
        "wifi_ip": runtime_state.get("wifi_ip"),
        "wifi_remaining_seconds": remaining_seconds,
        "rtc_valid": bool(runtime_state["rtc_valid"]),
        "pico_time": unix_time(),
    }


def _handle_remote_command(
    line,
    hc12_exporter,
    rtc_cfg,
    runtime_state,
):
    profile_changed = False
    if not line.startswith("CMD "):
        print("Ignoring unsupported HC-12 control line:", line[:32])
        return False

    command_id = None
    action = None
    try:
        command = json.loads(line[4:].strip())
        if not isinstance(command, dict):
            raise ValueError("command must be a JSON object")
        command_id = command.get("id")
        action = command.get("action")
        if not command_id or not action:
            raise ValueError("command id and action are required")

        result = _remote_status_payload(runtime_state)
        if action == "set_time":
            utc_epoch = int(command.get("utc"))
            dt = unix_gmtime(utc_epoch)
            RTC().datetime((dt[0], dt[1], dt[2], dt[6], dt[3], dt[4], dt[5], 0))
            if not _save_rtc_to_ds3231(SENSORS["i2c"], rtc_cfg):
                raise OSError("unable to write DS3231")
            runtime_state["rtc_valid"] = _is_datetime_valid(
                APP.get("ntp_min_year", 2024)
            )
            result = _remote_status_payload(runtime_state)
        elif action == "set_profile":
            profile_name = str(command.get("profile", "")).lower()
            acquisition_ms, aggregation_ms = _profile_timing(profile_name)
            _save_remote_profile(profile_name)
            runtime_state["profile"] = profile_name
            runtime_state["acquisition_interval_ms"] = acquisition_ms
            runtime_state["aggregation_interval_ms"] = aggregation_ms
            profile_changed = True
            result = _remote_status_payload(runtime_state)
        elif action == "set_wifi":
            enabled = bool(command.get("enabled", False))
            if enabled:
                duration_seconds = int(
                    command.get("duration_seconds", REMOTE_WIFI_DEFAULT_DURATION_SECONDS)
                )
                if duration_seconds < 60 or duration_seconds > 3600:
                    raise ValueError("Wi-Fi duration must be between 60 and 3600 seconds")
                runtime_state["wifi_wlan"] = start_wlan()
                runtime_state["wifi_state"] = "connecting"
                runtime_state["wifi_ip"] = None
                runtime_state["wifi_connect_deadline_ms"] = time.ticks_add(
                    time.ticks_ms(), REMOTE_WIFI_CONNECT_TIMEOUT_MS
                )
                runtime_state["wifi_duration_seconds"] = duration_seconds
                runtime_state["wifi_pending_command"] = {
                    "id": command_id,
                    "action": action,
                }
                print("Remote Wi-Fi connection requested for", duration_seconds, "seconds")
            else:
                stop_wlan(runtime_state.get("wifi_wlan"))
                runtime_state["wifi_wlan"] = None
                runtime_state["wifi_state"] = "inactive"
                runtime_state["wifi_ip"] = None
                runtime_state["wifi_disable_at_ms"] = None
                runtime_state["wifi_server_close_requested"] = True
                print("Remote Wi-Fi disabled")
            result = _remote_status_payload(runtime_state)
        elif action != "get_status":
            raise ValueError("unsupported action: {}".format(action))

        response = {
            "id": command_id,
            "action": action,
            "ok": True,
            "result": result,
        }
    except Exception as exc:
        response = {
            "id": command_id,
            "action": action,
            "ok": False,
            "error": str(exc),
        }

    hc12_exporter.write_control("ACK", response)
    print("HC-12 command response:", response)
    return profile_changed


def _send_wifi_completion(hc12_exporter, runtime_state, ok, error=None):
    pending = runtime_state.get("wifi_pending_command")
    if not pending:
        return
    response = {
        "id": pending["id"],
        "action": pending["action"],
        "ok": ok,
        "result": _remote_status_payload(runtime_state),
    }
    if error:
        response["error"] = error
    hc12_exporter.write_control("ACK", response)
    runtime_state["wifi_pending_command"] = None
    print("HC-12 Wi-Fi completion response:", response)


def main():
    gc.collect()
    led_pin = APP.get("status_led_pin")
    led = Pin(led_pin, Pin.OUT) if led_pin is not None else None
    tz_cfg = get_timezone_config(APP)

    sensors, i2c, display_addr, display_cfg, shared_i2c = _build_sensor_manager()
    energy = EnergyMonitor(shared_i2c, SENSORS.get("ina228", {}))
    display = None
    if i2c:
        try:
            display = Display(
                i2c,
                width=display_cfg.get("width", 128),
                height=display_cfg.get("height", 64),
                power_cfg=display_cfg.get("power", {}),
                addr=display_addr,
                timezone_cfg=tz_cfg,
                presence_cfg=display_cfg.get("presence_sensor", {}),
                boot_message_seconds=display_cfg.get("boot_message_seconds", 0),
            )
        except OSError as e:
            print("OLED init skipped:", e)
    transport_mode = str(TRANSPORT_MODE).lower()
    if transport_mode not in ("wifi", "hc-12"):
        raise ValueError("TRANSPORT_MODE must be 'wifi' or 'hc-12'")
    mqtt_cfg = EXPORTS["mqtt"]
    serial_cfg = EXPORTS.get("serial", {})
    hc12_cfg = EXPORTS.get("hc12", {})
    udp_cfg = EXPORTS.get("udp", {})
    lorawan_cfg = EXPORTS["lorawan"]
    profile_name = _load_remote_profile()
    acquisition_interval_ms, aggregation_interval_ms = _profile_timing(profile_name)
    APP["acquisition_interval_seconds"] = acquisition_interval_ms // 1000
    APP["aggregation_interval_seconds"] = aggregation_interval_ms // 1000
    _print_export_modes(transport_mode, mqtt_cfg, serial_cfg, hc12_cfg, udp_cfg, lorawan_cfg)
    hc12_exporter = Hc12Exporter(
        enabled=transport_mode == "hc-12" and hc12_cfg.get("enabled", False),
        uart_id=hc12_cfg.get("uart_id", 0),
        tx_pin=hc12_cfg.get("tx_pin", 0),
        rx_pin=hc12_cfg.get("rx_pin", 1),
        baudrate=hc12_cfg.get("baudrate", 9600),
        prefix=hc12_cfg.get("prefix", "JSON"),
        chunk_size=hc12_cfg.get("chunk_size", 64),
        chunk_delay_ms=hc12_cfg.get("chunk_delay_ms", 75),
    )
    exporters = ExportManager(
        [
            MqttExporter(
                enabled=transport_mode == "wifi" and mqtt_cfg["enabled"],
                broker=mqtt_cfg["broker"],
                topic=mqtt_cfg["topic"],
                client_id=mqtt_cfg["client_id"],
                port=mqtt_cfg["port"],
                user=mqtt_cfg["user"],
                password=mqtt_cfg["password"],
                keepalive=mqtt_cfg["keepalive"],
                ssl=mqtt_cfg["ssl"],
                qos=mqtt_cfg["qos"],
                retain=mqtt_cfg["retain"],
            ),
            SerialExporter(
                enabled=serial_cfg.get("enabled", False),
                prefix=serial_cfg.get("prefix", "JSON"),
            ),
            hc12_exporter,
            UdpExporter(
                enabled=udp_cfg.get("enabled", False),
                host=udp_cfg.get("host"),
                port=udp_cfg.get("port", 9999),
            ),
            LoRaWanExporter(
                enabled=lorawan_cfg["enabled"],
                port=lorawan_cfg["port"],
            ),
        ]
    )

    if display:
        display.show_boot(["Initializing...", "Weather node"])
    if led is not None:
        led.value(1)

    wifi_enabled = transport_mode == "wifi"
    wlan = None
    ip = "hc-12"
    if wifi_enabled:
        wlan, ip = set_wlan(led)
        if display:
            display.show_boot(["Wifi OK"])
    else:
        print("Wi-Fi skipped because TRANSPORT_MODE=hc-12")
        if display:
            display.show_boot(["HC-12 transport", "Wi-Fi skipped"])

    rtc_cfg = SENSORS.get("rtc", {})
    ntp_min_year = APP.get("ntp_min_year", 2024)
    rtc_valid = _load_rtc_from_ds3231(SENSORS["i2c"], rtc_cfg, ntp_min_year)
    print("RTC valid:", rtc_valid, "year:", time.localtime()[0])
    if display and rtc_valid:
        display.show_boot(["Initializing...", "Weather node", "RTC OK"])

    ntp_required = _should_sync_ntp(APP, rtc_valid)
    print("NTP mode:", _resolve_ntp_mode(APP), "sync_required:", ntp_required)
    last_ntp_message = None
    if ntp_required and wifi_enabled:
        try:
            ntptime.settime()
            _save_rtc_to_ds3231(SENSORS["i2c"], rtc_cfg)
            ts = localtime_from_utc(time.localtime(), tz_cfg)
            last_ntp_message = "NTP sync OK {} ({})".format(
                format_datetime(ts),
                timezone_name(time.localtime(), tz_cfg),
            )
            if display:
                display.show_boot(["Wifi OK", "NTP OK"])
        except Exception as exc:
            print("NTP skipped:", exc)
            if display:
                display.show_boot(["Wifi OK", "NTP skipped"])
    elif ntp_required:
        print("NTP skipped because Wi-Fi is disabled in HC-12 mode")

    if led is not None:
        led.value(0)

    server = None
    if wifi_enabled:
        server = _open_http_server(ip)
    else:
        print("HTTP server disabled in HC-12 mode")
    buffer_capacity = _buffer_capacity(acquisition_interval_ms, aggregation_interval_ms)
    print("Sensor acquisition interval:", acquisition_interval_ms, "ms")
    print("Aggregation interval:", aggregation_interval_ms, "ms")
    print("Ring buffer capacity:", buffer_capacity, "samples")
    if display:
        if wifi_enabled:
            display.show_boot(["Wifi OK", ip, "Web ready", "Auto acquire"])
        else:
            display.show_boot(["HC-12 ready", "Auto acquire"])

    stats_buffer = CircularStatsBuffer(buffer_capacity)
    runtime_state = {
        "profile": profile_name,
        "acquisition_interval_ms": acquisition_interval_ms,
        "aggregation_interval_ms": aggregation_interval_ms,
        "rtc_valid": rtc_valid,
        "wifi_state": "active" if wifi_enabled else "inactive",
        "wifi_ip": ip if wifi_enabled else None,
        "wifi_wlan": wlan,
        "wifi_disable_at_ms": None,
        "wifi_pending_command": None,
        "wifi_server_close_requested": False,
    }
    last_reading = None
    last_aggregate_reading = None
    web_reading = None
    last_acquisition_ms = time.ticks_add(time.ticks_ms(), -acquisition_interval_ms)
    aggregation_started_ms = None

    while True:
        conn = None
        try:
            energy.poll()
            if display:
                display.poll()
            if gc.mem_free() < 102000:
                gc.collect()
            if wifi_enabled and wlan and not wlan.isconnected():
                print("Wi-Fi disconnected, reconnecting...")
                wlan, ip = set_wlan(led)
                print("HTTP server still listening on http://{}".format(ip))
                if display:
                    display.show_boot(["Wifi OK", ip, "Web ready", "Auto acquire"])

            now_ms = time.ticks_ms()
            if (
                last_reading is None
                or time.ticks_diff(now_ms, last_acquisition_ms) >= acquisition_interval_ms
            ):
                last_reading, acquisition_duration_ms = _perform_acquisition(sensors, display)
                last_acquisition_ms = now_ms
                last_reading.update(energy.snapshot())
                stats_buffer.add(last_reading)
                web_reading = _build_web_reading(last_reading, last_aggregate_reading)
                if aggregation_started_ms is None:
                    aggregation_started_ms = now_ms
                print(
                    "Acquisition updated at {} {}".format(
                        format_datetime(localtime_from_utc(time.localtime(), tz_cfg)),
                        timezone_name(time.localtime(), tz_cfg),
                    )
                )
                print("Acquisition duration:", acquisition_duration_ms, "ms")
                if acquisition_duration_ms > acquisition_interval_ms:
                    print(
                        "Acquisition overrun: cycle took longer than configured interval."
                    )
                raw_payload = _build_export_payload(
                    last_reading,
                    "raw",
                    unix_time(),
                    acquisition_interval_ms // 1000,
                )
                raw_route = {
                    "topic": _mqtt_raw_topic(mqtt_cfg.get("topic", "weather/sensors")),
                    "prefix": _serial_raw_prefix(
                        hc12_cfg.get("prefix", "JSON")
                        if transport_mode == "hc-12"
                        else serial_cfg.get("prefix", "JSON")
                    ),
                }
                if display and transport_mode == "hc-12":
                    display.suppress_presence_until_low()
                export_results = exporters.publish_due(raw_payload, route=raw_route)
                _log_export_results(export_results, "raw")
                if time.ticks_diff(now_ms, aggregation_started_ms) >= aggregation_interval_ms:
                    aggregate_reading = stats_buffer.build_snapshot(
                        window_seconds=aggregation_interval_ms // 1000,
                        closed_at=unix_time(),
                    )
                    aggregate_reading.update(energy.close_window())
                    last_aggregate_reading = _build_export_payload(
                        aggregate_reading,
                        "aggregated",
                        unix_time(),
                        aggregation_interval_ms // 1000,
                    )
                    web_reading = _build_web_reading(last_reading, last_aggregate_reading)
                    stats_buffer.reset()
                    aggregation_started_ms = now_ms
                    print(
                        "Aggregate snapshot ready with",
                        last_aggregate_reading.get("aggregation_samples", 0),
                        "samples.",
                    )
                    export_results = exporters.publish_due(last_aggregate_reading)
                    _log_export_results(export_results, "aggregated")

            if transport_mode == "hc-12":
                for control_line in hc12_exporter.read_lines():
                    if display:
                        display.suppress_presence_until_low()
                    profile_changed = _handle_remote_command(
                        control_line,
                        hc12_exporter,
                        rtc_cfg,
                        runtime_state,
                    )
                    rtc_valid = runtime_state["rtc_valid"]
                    if profile_changed:
                        acquisition_interval_ms = runtime_state["acquisition_interval_ms"]
                        aggregation_interval_ms = runtime_state["aggregation_interval_ms"]
                        stats_buffer = CircularStatsBuffer(
                            _buffer_capacity(acquisition_interval_ms, aggregation_interval_ms)
                        )
                        aggregation_started_ms = now_ms
                        energy.close_window()
                        print(
                            "Timing profile changed:",
                            runtime_state["profile"],
                            acquisition_interval_ms,
                            aggregation_interval_ms,
                        )

                if runtime_state.get("wifi_server_close_requested"):
                    _close_http_server(server)
                    server = None
                    runtime_state["wifi_server_close_requested"] = False

                wifi_state = runtime_state.get("wifi_state")
                remote_wlan = runtime_state.get("wifi_wlan")
                if wifi_state == "connecting":
                    connected_ip = wlan_ip(remote_wlan)
                    if connected_ip:
                        runtime_state["wifi_state"] = "active"
                        runtime_state["wifi_ip"] = connected_ip
                        runtime_state["wifi_disable_at_ms"] = time.ticks_add(
                            time.ticks_ms(),
                            runtime_state.get(
                                "wifi_duration_seconds",
                                REMOTE_WIFI_DEFAULT_DURATION_SECONDS,
                            )
                            * 1000,
                        )
                        try:
                            server = _open_http_server(connected_ip)
                            _send_wifi_completion(hc12_exporter, runtime_state, True)
                        except Exception as exc:
                            stop_wlan(remote_wlan)
                            runtime_state["wifi_state"] = "error"
                            runtime_state["wifi_ip"] = None
                            runtime_state["wifi_disable_at_ms"] = None
                            _send_wifi_completion(
                                hc12_exporter,
                                runtime_state,
                                False,
                                "HTTP server failed: {}".format(exc),
                            )
                    elif time.ticks_diff(
                        time.ticks_ms(),
                        runtime_state.get("wifi_connect_deadline_ms", time.ticks_ms()),
                    ) >= 0:
                        stop_wlan(remote_wlan)
                        runtime_state["wifi_state"] = "error"
                        runtime_state["wifi_ip"] = None
                        _send_wifi_completion(
                            hc12_exporter,
                            runtime_state,
                            False,
                            "Wi-Fi connection timeout",
                        )
                elif wifi_state == "active" and runtime_state.get("wifi_disable_at_ms") is not None:
                    if time.ticks_diff(
                        time.ticks_ms(), runtime_state["wifi_disable_at_ms"]
                    ) >= 0:
                        _close_http_server(server)
                        server = None
                        stop_wlan(remote_wlan)
                        runtime_state["wifi_wlan"] = None
                        runtime_state["wifi_state"] = "inactive"
                        runtime_state["wifi_ip"] = None
                        runtime_state["wifi_disable_at_ms"] = None
                        print("Remote Wi-Fi session expired")

            if not server:
                time.sleep_ms(100)
                continue

            conn, addr = server.accept()
            print("HTTP client connected:", addr)
            conn.settimeout(3.0)
            request = conn.recv(1024)
            print("HTTP request bytes:", len(request))
            conn.settimeout(None)
            path = _parse_http_path(request)
            route = _path_only(path)

            ntp_message = last_ntp_message
            if route == "/sync-ntp":
                last_ntp_message = _manual_ntp_sync(SENSORS["i2c"], rtc_cfg, tz_cfg)
                print(last_ntp_message)
                _send_redirect(conn, "/")
                conn.close()
                continue

            html = render_html(
                web_reading or last_reading or {},
                refresh_seconds=APP["web_refresh_seconds"],
                ntp_message=ntp_message,
                current_dt=localtime_from_utc(time.localtime(), tz_cfg),
                timezone_label=tz_cfg.get("name", timezone_name(time.localtime(), tz_cfg)),
            )

            _send_html(conn, html)
            conn.close()
            print("HTTP request served:", addr)
        except OSError as exc:
            if conn:
                conn.close()
            if exc.args and exc.args[0] in (110, "timed out"):
                continue
            print("HTTP server OSError:", exc)
            time.sleep_ms(100)
