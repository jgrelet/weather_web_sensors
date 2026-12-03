# Weather Web Sensors - XIAO ESP32C3

MicroPython weather station with a local web dashboard, wifi and/or HC-12 radio transmission
and power monitoring. It measures temperature, humidity, atmospheric pressure,
gas resistance, wind speed, wind direction and rainfall. An INA228 monitors the
station's supply voltage, current, power and energy consumption.
The data can be viewed through the companion project, [RPI-meteo](https://github.com/jgrelet/rpi-meteo). 
The data acquisition rate can be adjusted remotely, and data calculations (mean, median, standard deviation) are available.

## Hardware

- [Seeed Studio XIAO ESP32C3](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/)
- [BME680](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme680-ds001.pdf): temperature, humidity, pressure and gas resistance
- SSD1306 128x64 I2C OLED display
- Wind-speed sensor, wind vane and rain gauge
- [HC-12](https://www.datasheethub.com/hc12-si4463-433mhz-wireless-rf-serial-port-module/) serial radio module
- AM312 PIR presence sensor for software OLED on/off control (no MOSFET)
- [DS3231](https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf) battery-backed RTC module
- [INA228](https://www.ti.com/lit/ds/symlink/ina228.pdf) I2C power monitor with a 0.015-ohm shunt (`R015`)
- USB 5 V supply, wiring and local supply decoupling
- [Visual Studio Code](https://code.visualstudio.com/) with [MicroPico](https://github.com/paulober/MicroPico), or mpremote
- MicroPython firmware for ESP32C3 with USB console support independent of UART0

## Hardware overview

### Front

<img width="7680" height="4320" alt="image" src="https://github.com/user-attachments/assets/3aa1de66-1851-4aaa-a44d-64165d687443" />

### Back

<img width="7680" height="4320" alt="image" src="https://github.com/user-attachments/assets/96219d48-32c8-4e9f-8359-921f0dafd9eb" />

### Diagram

The perfboard prototype wiring is documented in
[the KiCad schematic](hardware/esp32-c3/weather-web-sensors-esp32-c3.kicad_sch)
and [its SVG preview](hardware/esp32-c3/weather-web-sensors-esp32-c3.svg).
See [the connector and assembly guide](hardware/esp32-c3/README.md) for pin numbering,
module connections and the external reset connection.

The `D` labels refer to the XIAO ESP32C3 board. The GPIO numbers are the values
used in `config.py`; they differ from those of the XIAO ESP32S3.

```text
USB 5 V --- INA228 VIN+ [R015 shunt] VIN- --- station 5 V supply
USB GND ---------------------------------- common ground

XIAO D4 / GPIO6 --- SDA: BME680, DS3231, SSD1306, INA228
XIAO D5 / GPIO7 --- SCL: BME680, DS3231, SSD1306, INA228
XIAO D6 / GPIO21 -------------------------- HC-12 RXD
XIAO D7 / GPIO20 -------------------------- HC-12 TXD
XIAO D1 / GPIO3 --------------------------- wind vane analog output
XIAO D10 / GPIO10 ------------------------- wind-speed contact
XIAO D3 / GPIO5 --------------------------- rain-gauge contact
XIAO D2 / GPIO4 / ADC1 --------------------- AM312 OUT
XIAO 3V3 --------------------------------- SSD1306 VCC (always supplied)
```

### I2C0 Bus

- SDA: `D4/GPIO6`, SCL: `D5/GPIO7`, `id=0`, frequency: 100 kHz.
- `0x3C`: SSD1306 display.
- `0x68`: DS3231 RTC.
- `0x77`: BME680; `0x76` is also configurable. Chip ID must be `0x61`.
- `0x40`: INA228 power monitor.
- `0x57`: optional AT24C32 on the RTC module; the application does not use it.

Keep SDA/SCL pull-ups at **3.3 V**, including those fitted to the RTC module.
All devices share a common ground. Power the I2C modules from 3.3 V where their
board specifications allow it.

### Direct GPIO

| Function | XIAO pin | GPIO | Connection |
|---|---|---|---|
| Wind direction | D1 | 3 | Analog output, limited to 3.3 V |
| Wind speed | D10 | 10 | Contact to GND, internal pull-up enabled |
| Rain gauge | D3 | 5 | Contact to GND, internal pull-up enabled |
| Presence | D2 | 4 | AM312 OUT, ADC1 input, 2.4 V threshold |

Connect AM312 VCC to 3.3 V and GND to common ground, checking the markings on
its actual board. D0/GPIO2, D8/GPIO8 and D9/GPIO9 remain unused; these are
boot-strapping pins. GPIO10 has no ADC, so the PIR uses GPIO4 and the wind-speed
contact uses GPIO10. Wind/rain connectors and external-input conditioning remain
provisional until the sensor models are selected.

### UART0 / HC-12 radio

- XIAO `D6/GPIO21` TX -> HC-12 `RXD`.
- XIAO `D7/GPIO20` RX <- HC-12 `TXD`.
- HC-12 VCC -> a stable supply suitable for the module, downstream of the shunt.
- HC-12 GND -> common ground; UART signals must be compatible with 3.3 V logic.
- HC-12 SET remains unconnected in normal transparent mode.

Provide local supply decoupling and keep the antenna away from PIR wiring.
Use a USB console that does not share UART0 with the radio.

## Configuration

`config.py` contains sensor and bus settings in `SENSORS`, output settings in
`EXPORTS`, timing and clock settings in `APP`, and `TRANSPORT_MODE`.

### Wi-Fi credentials without exposing secrets

Create a local `wifi_secrets.py` on the board:

```python
ssid = "YOUR_WIFI_SSID"
password = "YOUR_WIFI_PASSWORD"
```

`config_wifi.py` loads these values. `wifi_secrets.py` is excluded from Git.

### Wind-vane calibration

Set `SENSORS["wind_dir"]["lookup"]` to an ascending list of
`(upper_read_u16_threshold, degrees, cardinal)` tuples, ending at 65535.
Measure each physical position using the configured ADC attenuation before
choosing the thresholds. With no calibration table, the station exports
`wind_dir_raw`, `wind_dir_deg: null` and `wind_dir_cardinal: "-"`.

### Power-monitor settings

`SENSORS["ina228"]` configures the address, shunt resistance, current range and
polling intervals. Defaults are `0x40`, 0.015 ohm, 2 A and a one-second polling
interval. A missing monitor does not stop weather acquisition; the application
reports its error state and retries every ten seconds. Set `enabled` to `False`
to disable monitoring.

## NTP and DS3231 RTC

The DS3231 initializes the internal RTC at startup. Both clocks store UTC;
the OLED and web dashboard display Europe/Paris time with seasonal changes.
Exported timestamps use Unix seconds, independently of MicroPython's native epoch.

Clock settings are under `APP`:

- `timezone`: local rendering, standard/DST offsets and `dst_rule`.
- `ntp_sync_mode`: `never`, `always`, `auto` or `pin`.
- `ntp_min_year`: minimum plausible year for automatic synchronization.
- `ntp_trigger_pin`, `ntp_trigger_active_high`, `ntp_trigger_pull`: pin-triggered synchronization.

A successful NTP synchronization also updates the DS3231.

### Time strategy for HC-12 deployment

Normal radio operation does not require Wi-Fi. The station loads the DS3231
at startup and timestamps radio messages from its internal clock. Set the time
through NTP while connected to Wi-Fi, or use the HC-12 `set_time` command.
Install a suitable RTC backup battery before autonomous operation.

The `auto` policy detects an implausible year; it does not correct normal clock
drift. Repeat synchronization as needed. NTP is skipped when Wi-Fi is disabled.

## Web UI

- Weather, wind and rainfall summary cards with aggregation statistics.
- Supply voltage, current, power, session energy and mean power over a complete period.
- NTP synchronization button using `GET /sync-ntp`.
- Automatic refresh using the latest cached acquisition; browser requests do not trigger measurements.

## Run

1. Install MicroPython for ESP32C3 and verify that the USB REPL is independent of UART0.
2. Copy `main.py`, `web_app.py`, `config.py`, `config_wifi.py`, `wlan.py`, `app/`
   and `sensors/` to the board. Copy the contents of `lib/` into `/lib`.
3. Add `wifi_secrets.py` and configure the hardware and transport in `config.py`.
4. Power the station; `main.py` starts acquisition automatically.
5. When Wi-Fi is active, open the IP address printed in the console.

Keep host-side tools, documentation and hardware-design files off the device.
For autonomous startup, disable MicroPico's automatic REPL connection if it
interrupts the running program. Fatal startup errors trigger a reset after ten seconds.

## Acquisition Mode

The station acquires continuously without microcontroller sleep. Timing profiles
are configured in `APP["timing_profiles"]`:

| Profile | Acquisition | Aggregation | Web refresh |
|---|---|---|---|
| `test` | 10 s | 60 s | 10 s |
| `prod` | 60 s | 3600 s | 60 s |

`APP["timing_profile"]` selects the initial profile. A saved remote profile takes
precedence. Raw readings and aggregated snapshots are exported separately.

## Transport Mode

```python
TRANSPORT_MODE = "hc-12"  # "wifi" or "hc-12"
```

- `wifi`: Wi-Fi/MQTT output and local HTTP dashboard.
- `hc-12`: UART0 radio output, with Wi-Fi off at startup.

Keep this selection aligned with `RPI3_METEO_TRANSMISSION_MODE` on the companion
Raspberry Pi service. HC-12 radio messages use newline-delimited `JSON_RAW` and
`JSON` prefixes for raw and aggregated data. Output is paced in 64-byte chunks
with a 75 ms delay to accommodate the radio buffer.

Temporary Wi-Fi access can be enabled by radio without replacing HC-12 as the
weather transport. MQTT uses the configured topic for aggregates and its `/raw`
suffix for raw readings.

### HC-12 bidirectional test

Run `tools/hc12_pico_test.py` on the XIAO and the following on the Raspberry Pi:

```bash
python3 tools/hc12_rpi_test.py --port /dev/serial0 --baudrate 9600
```

The device-side script uses GPIO21/20. Its filename and `PING_PICO`/`ACK_PICO`
messages are retained for the companion receiver. The Raspberry Pi sends
`PING_RPI` and replies with `ACK_RPI`. Check reception in both directions.

## Export Visualization (UDP and MQTT)

### UDP (direct JSON payload)

XIAO configuration (`config.py` -> `EXPORTS["udp"]`):

```python
"udp": {
    "enabled": True,
    "host": "192.168.1.48",  # PC IP running the receiver
    "port": 9999,
}
```

Receive on PC:

```bash
python tools/udp_receiver.py --host 0.0.0.0 --port 9999
```

Note:
- Export is sent on each autonomous acquisition cycle.
- Export payloads keep `timestamp` as Unix epoch.
- Local timezone rendering is now only used on the OLED display and web UI.

### MQTT (publish through broker)

Quick Mosquitto install on Windows with [Scoop](https://scoop.sh/) (a command-line installer for Windows):

```bash
scoop install mosquitto
```

Start broker with network listener (not local-only):

1. Create `mosquitto.conf` (without BOM, preferably ASCII) with:

```conf
listener 1883 0.0.0.0
allow_anonymous true
```

2. Start Mosquitto 'broker' with this config under msdos:

```dos
mosquitto -c .\mosquitto.conf -v
```

or under bash

```bash
mosquitto -c ./mosquitto.conf -v
```

3. Verify subscription from the PC:

```bash
mosquitto_sub -h 192.168.1.52 -p 1883 -t weather/sensors -v
```

If Mosquitto shows `Starting in local only mode`, the broker was not started with a network listener.

XIAO configuration (`config.py` -> `EXPORTS["mqtt"]`):

```python
"mqtt": {
    "enabled": True,
    "broker": "192.168.1.52",  # MQTT broker IP (for example Mosquitto)
    "port": 1883,
    "topic": "weather/sensors",
    ...
}
```

PC visualization (subscriber):

```bash
mosquitto_sub -h <PC IP> -p 1883 -t weather/sensors -v
mosquitto_sub -h 192.168.1.52 -p 1883 -t weather/sensors -v
```

Quick validation memo:

```bash
# 1) Show topic + JSON payload
mosquitto_sub -h 192.168.1.52 -p 1883 -t weather/sensors -v

# 2) Show MQTT client debug exchanges (CONNECT/SUBSCRIBE/PUBLISH)
mosquitto_sub -d -h 192.168.1.52 -p 1883 -t weather/sensors -v

# 3) Validate one JSON payload decoding
mosquitto_sub -h 192.168.1.52 -p 1883 -t weather/sensors -C 1| python -m json.tool

# 4) Validate all JSON payload decoding (use with Powershell)
mosquitto_sub -h 192.168.1.52 -p 1883 -t weather/sensors |
  ForEach-Object {
    if ($_ -and $_.Trim()) {
      $_ | python -m json.tool
    }
  }
```

Network analysis (optional, Wireshark):
- Display filter: `tcp.port == 1883` (or `mqtt`)
- Shows frames such as `CONNECT`, `CONNACK`, `PUBLISH`, and others

Why different ports:
- MQTT usually uses TCP/1883 (or 8883 with TLS) through a broker
- UDP export is a separate transport, here on UDP/9999 to a local receiver

Quick troubleshooting:
- `connection refused` on `192.168.1.52:1883`: broker not started, missing network listener, or Windows firewall blocking TCP 1883
- `Unknown configuration variable '...listener'`: `mosquitto.conf` saved with UTF-8 BOM. Save without BOM (ASCII or UTF-8 without BOM)

Timestamp fields in exported JSON:
- `timestamp`: Unix epoch, preserved for machine processing and compatibility

## Serial Port and Baud Rate

`SerialExporter` in this project writes through `print()` to USB serial output (CDC/REPL).
There is no `baudrate` setting in `config.py` for this exporter, unlike a classic TTL UART setup.

`tools/serial_receiver.py` (`--baudrate`) applies to PC-side serial reading when using a system/hardware serial port.

## Data visualisation

### Web interface

Open the station's IP address while Wi-Fi is active to view weather readings,
aggregation statistics and power consumption. The dashboard also provides manual
NTP synchronization.

### Mosquitto preview

```bash
mosquitto_sub -h 192.168.1.52 -p 1883 -t weather/sensors/raw -C 1 | python -m json.tool
```

Example raw payload (illustrative values):

```json
{
  "timestamp": 1796126400,
  "export_mode": "raw",
  "export_interval_seconds": 60,
  "temperature_c": 20.11,
  "humidity_pct": 59.54,
  "pressure_hpa": 978.34,
  "gas_kohms": 553.17,
  "wind_speed_kmh": 2.4,
  "wind_dir_raw": 12000,
  "wind_dir_deg": 270.0,
  "wind_dir_cardinal": "W",
  "rain_mm": 0.0,
  "rain_mm_total": 1.397,
  "energy_status": "ok",
  "energy_session": "12ab34cd-1",
  "supply_voltage_v": 5.0,
  "supply_current_ma": 50.0,
  "power_w": 0.25,
  "energy_total_wh": 0.125,
  "energy_duration_s": 1800,
  "power_session_mean_w": 0.25
}
```

## Technical appendix

### Remote configuration over HC-12

The station accepts newline-delimited `CMD` JSON messages and returns `ACK`
responses with matching identifiers. Supported commands are:

```text
CMD {"id":"status-1","action":"get_status"}
CMD {"id":"profile-1","action":"set_profile","profile":"prod"}
CMD {"id":"wifi-1","action":"set_wifi","enabled":true,"duration_seconds":900}
CMD {"id":"wifi-2","action":"set_wifi","enabled":false}
CMD {"id":"time-1","action":"set_time","utc":1796126400}
```

Replace the example UTC value with the current Unix time. Profile selection is
persistent. Temporary Wi-Fi sessions accept 60 to 3600 seconds, defaulting to
900 seconds. The HTTP server starts after connection and stops when the session
expires. The status response retains the `pico_time` field for the receiver.

### Presence-controlled OLED display

Both the AM312 and OLED remain supplied from 3.3 V. No supply-switching MOSFET
is fitted. The AM312 signal is sampled on D2/GPIO4 (ADC1), and the SSD1306 is
blanked or enabled through its I2C controller commands:

```text
3V3 ---------------- OLED VCC, AM312 VCC
GND ---------------- OLED GND, AM312 GND
GPIO4 / ADC1 ------- AM312 OUT
GPIO6 / GPIO7 ------ OLED SDA / SCL (shared I2C bus)
```

The presence input uses 11 dB attenuation and calibrated `ADC.read_uv()` with a
configurable 2.4 V threshold. This preserves the ADC-based presence strategy used
on the Pico prototype; verify the HIGH/LOW readings on the ESP32C3 prototype.
The ADC attenuation does not make the GPIO tolerant of 5 V.

Settings are under `SENSORS["display"]`. Presence extends visibility by 20 seconds.
The display resumes with the latest cached reading. Weather acquisition and radio
output continue while the display is off. Radio-related presence suppression is
rearmed after AM312 OUT returns low.
`boot_message_seconds` sets the duration of startup screens.

`power.enabled` is `False` for this prototype. Software display-off reduces OLED
consumption but does not disconnect the module from its supply.

### INA228 supply measurement

The main supply current flows through VIN+ and VIN-, not through the logic pin VIN:

| INA228 pin | Connection |
|---|---|
| VIN | XIAO 3V3, logic supply |
| GND | Common ground |
| SDA / SCL | GPIO6 / GPIO7 |
| VIN+ | USB supply +5 V |
| VIN- | Downstream +5 V rail for the entire station |
| VBUS | VIN+, by wire or the board's designated jumper |
| ALRT | Unconnected |

All station supply branches must be downstream of the shunt. Avoid a second USB
power path that bypasses it. The two side connectors carry I2C and logic power;
they are not the measured supply input/output.

Continuous conversions use 1052 microseconds per channel and 16-sample averaging.
The 2 A calibration range is not overcurrent protection. Check the shunt marking
and compare voltage/current readings against a known load and reference instrument.

### Energy data

The INA228 accumulates energy continuously, including while radio or HTTP work
holds up software polling. Power readings are averaged measurements, not peak-current
captures. Energy fields bypass the weather-statistics averaging.

| Field | Meaning |
|---|---|
| `energy_status` | `waiting`, `ok`, `error` or `disabled` |
| `energy_session` | Boot identifier and counter-session number |
| `energy_error` | Measurement error, when present |
| `supply_voltage_v`, `supply_current_ma`, `power_w` | Latest supply measurements |
| `energy_total_wh`, `energy_duration_s` | Energy and measured duration within the session |
| `power_session_mean_w` | Session energy divided by measured duration |
| `energy_window_complete` | Whether the aggregation period has complete coverage |
| `energy_window_duration_s` | Actual energy-period duration |
| `energy_window_wh`, `power_window_mean_w` | Energy and mean power for complete periods |

The first period is incomplete. Read faults, counter resets and overflows invalidate
the affected period; recovery starts a new session. No missing energy is extrapolated.
Counters are not periodically written to flash. Archive messages on the receiver,
respect session boundaries and do not sum cumulative counters or duplicate messages.

Daily Wh totals require complete, non-overlapping periods. Report missing coverage
rather than treating a partial day as complete. Supply measurements include the
station downstream of the shunt, but not USB adapter losses. Account for the monitor
itself and future conversion losses when sizing a solar/battery supply.

### RTC module DS3231

Check whether the RTC board includes a battery-charging circuit. Use a backup cell
compatible with the board; a non-rechargeable CR2032 must not be charged. Keep the
module's I2C pull-ups compatible with the XIAO's 3.3 V logic.

## MicroPython over SSH (Raspberry Pi)

If you develop remotely on a Raspberry Pi (for example a RPi4 running the companion `rpi3-meteo` service), the recommended workflow is to keep your SSH private key protected by a passphrase and use an SSH agent to cache the unlocked key during your session. This avoids repeatedly entering the passphrase while preserving good security.

Recommended steps (Option B - keep passphrase and cache it):

- Start the agent and add your key (enter the passphrase once per session):

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
```

- Make SSH automatically add keys to the agent by adding to `~/.ssh/config` (create if missing):

```text
Host *
  AddKeysToAgent yes
  IdentityFile ~/.ssh/id_ed25519
```

- Persist the unlocked key across logins on Debian/Ubuntu using `keychain` (optional):

```bash
sudo apt install keychain
# add to ~/.profile or ~/.bash_profile:
eval "$(keychain --eval --agents ssh id_ed25519)"
```

- VS Code Remote SSH tips:
  - Ensure VS Code forwards the local SSH agent: enable `remote.SSH.enableAgentForwarding` in settings when connecting through a jump host.
  - Start `ssh-agent` and `ssh-add` on the machine where you run VS Code (your workstation) so the key is available to the Remote-SSH extension.

Note about security:
- Do not remove the passphrase from your private key unless you fully understand the security consequences. Removing it permanently makes the key usable by anyone who can access the file.

Local memo (non-versioned):
- For convenience you can keep an operational memo on the Pi at `rpi3-meteo/docs/memo-ssh.md`. This file contains step-by-step commands and reminders and is intended to remain untracked for security reasons. See the repository `.gitignore` for the ignored path.
