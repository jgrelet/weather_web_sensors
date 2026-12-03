# XIAO ESP32C3 perfboard prototype

[KiCad schematic](weather-web-sensors-esp32-c3.kicad_sch) ·
[SVG preview](weather-web-sensors-esp32-c3.svg)

Open [the KiCad project](weather-web-sensors-esp32-c3.kicad_pro), then its schematic.
This is a wiring schematic for a prototype assembled from modules on perfboard,
not a routed PCB. Earlier Pico schematics in the parent directory are independent.
The project-local `WeatherModules.kicad_sym` library is included and referenced
through `${KIPRJMOD}`. Its module symbols use the XIAO header numbers and the INA228
terminal markings; INA228 terminal names do not specify physical connector order.

## Connectors

Pin numbers are those in the schematic, viewed at the board connector. Always
identify pin 1 on the actual housing; the drawing is not a cable-side mirror view.
JST-XH uses **2.50 mm** pitch, while standard perfboard uses 2.54 mm. Use appropriate
adapters or check the fit without forcing the headers. Standard XH board headers
mate with female crimp contacts in cable housings.

| Reference | Connection | Pins in order |
|---|---|---|
| J1 | Raspberry-type 5 V supply input, connector to suit supply | 1 +5V_IN, 2 GND |
| J2 | BME680, XH 4-pin | 1 GND, 2 3V3, 3 SDA, 4 SCL |
| J3 | SSD1306, XH 4-pin | 1 GND, 2 3V3, 3 SDA, 4 SCL |
| J4 | DS3231 I2C module, XH 4-pin | 1 GND, 2 3V3, 3 SDA, 4 SCL |
| J5 | AM312, XH 3-pin | 1 GND, 2 3V3, 3 OUT |
| J6 | HC-12 module interface | 1 5V_STATION, 2 GND, 3 RXD, 4 TXD, 5 SET (unconnected) |
| J7 | External normally-open reset button, XH 2-pin | 1 GND, 2 XIAO_EN |
| J8 | Wind-vane reservation, connector TBD | 1 GND, 2 3V3, 3 analog signal |
| J9 | Wind-speed reservation, connector TBD | 1 GND, 2 contact signal |
| J10 | Rain-gauge reservation, connector TBD | 1 GND, 2 contact signal |

The common I2C connector order is the **carrier-board** convention. Adapt each
cable to the actual sensor/display pin order. No MOSFET is fitted: SSD1306 VCC is
always connected to 3V3; presence controls its display-on/off commands.

The XIAO has no reset pin on its two side headers. `EN_PAD` in U1 denotes a separate
solder connection to the module's EN/reset signal, in parallel with its onboard
reset button, **not a fifteenth header pin**. Locate the EN point on the actual
board before making this connection. The module already contains its reset circuit.

## GPIO and software

| Net | XIAO label | GPIO | Configuration |
|---|---|---|---|
| I2C SDA / SCL | D4 / D5 | 6 / 7 | I2C0, 100 kHz |
| HC12 RXD / TXD | D6 / D7 | 21 / 20 | XIAO TX -> radio RX, XIAO RX <- radio TX |
| PIR_ADC | D2 | 4 | ADC1, 11 dB attenuation, 2.4 V threshold |
| WIND_DIR_ADC | D1 | 3 | ADC1, sensor-specific calibration |
| WIND_SPEED_CONTACT | D10 | 10 | Input with internal pull-up |
| RAIN_CONTACT | D3 | 5 | Digital input with internal pull-up |

D0/GPIO2, D8/GPIO8 and D9/GPIO9 are unused. `config.py` matches this table.
AM312 hold time is 20 seconds. `app/display.py` reads calibrated microvolts through
`ADC.read_uv()`; use ESP32C3 MicroPython firmware providing this method. A HIGH
level near the top of the ADC range can saturate; verify that it remains above
the 2.4 V detection threshold. This adaptation still needs a physical prototype test.

## Power and assembly

- Connect supply +5 V to INA228 **VIN+**, and **VIN-** to the station 5 V rail.
  The R015 shunt is already fitted on the module. All loads, including XIAO and
  HC-12, must be downstream of that shunt. Route the supply leads to these
  terminals directly; J1 is a logical input interface, not an extra required adapter.
- Connect INA228 **VBUS** to VIN+ for upstream voltage sensing. Confirm whether
  the module already has a jumper making this connection. **VIN** is its separate
  logic supply and connects to XIAO 3V3; GND is common. ALRT is unused.
- Do not connect a second powered USB cable to the XIAO while measuring the station
  supply. It can bypass the shunt or join supply outputs. Use a suitable programming
  power arrangement and check the measured current with a known load.
- C1/C2: 100 nF + 10 uF close to the XIAO 3V3 rail. C3: 100 nF at the PIR connector.
  C4/C5: 100 uF + 100 nF close to HC-12 VCC. Use capacitors rated above their rail
  voltage; observe polarity if using electrolytics for C2/C4.
- R1/R2 are optional 4.7 kohm I2C pull-ups, **DNP by default**. Inspect the module
  pull-ups before fitting them; all must connect to 3.3 V. Check the DS3231 board's
  battery charging circuit and use a compatible backup cell.
- Keep PIR wiring away from the HC-12 antenna. Confirm AM312 and INA228 terminal
  markings on the actual modules before wiring; module variants may differ.
- Wind/rain inputs are reservations only. Define connector pinouts, wind-vane
  divider, cable protection, filtering and calibration after selecting the sensors.
  They are not a validated RJ11 pinout for the optional Gotronic kit.

## Editing and verification

The schematic can be edited directly in KiCad. `build_schematic.py` is its initial
generation source; rerunning it **overwrites the schematic**, including manual
edits. It requires `sexpdata` and KiCad's symbol libraries. With KiCad's Python,
the library path is inferred from the interpreter installation; otherwise set
`KICAD_SYMBOL_DIR` explicitly. Keep wiring changes synchronized with `config.py`,
the root README and this connector table.

Reference: [Seeed XIAO ESP32C3 pinout](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/)
and [MicroPython ESP32 ADC](https://docs.micropython.org/en/latest/esp32/quickref.html#adc-analog-to-digital-conversion).
