"""Rebuild the perfboard wiring schematic (overwrites the generated .kicad_sch).

Run with KiCad's Python (sexpdata required). Set KICAD_SYMBOL_DIR if needed.
Edit this source for wiring changes, or retain manual edits without rerunning it.
"""
import copy
import os
from pathlib import Path
import re
import sys
import uuid

import sexpdata as sx

HERE = Path(__file__).resolve().parent
NAME = "weather-web-sensors-esp32-c3"
LIBDIR = Path(os.environ.get("KICAD_SYMBOL_DIR", str(
    Path(sys.executable).resolve().parent.parent / "share/kicad/symbols")))
S = sx.Symbol


def node(key, *values):
    return [S(key), *values]


def child(tree, key):
    return next((v for v in tree if isinstance(v, list) and v and v[0] == S(key)), None)


def uid():
    return str(uuid.uuid4())


def pretty(tree, level=0):
    if not isinstance(tree, list):
        return sx.dumps(tree)
    if not any(isinstance(v, list) for v in tree):
        return sx.dumps(tree)
    head = []
    rest = []
    for v in tree:
        (rest if rest or isinstance(v, list) else head).append(v)
    return "(" + " ".join(sx.dumps(v) for v in head) + "\n" + "\n".join(
        "  " * (level + 1) + pretty(v, level + 1) for v in rest
    ) + "\n" + "  " * level + ")"


def effects(size=1.27, justify=None, hide=False):
    e = node("effects", node("font", node("size", size, size)))
    if justify:
        e.append(node("justify", S(justify)))
    if hide:
        e.append(node("hide", S("yes")))
    return e


root_id = uid()
root = [S("kicad_sch"), node("version", 20260101), node("generator", "eeschema"),
        node("generator_version", "10.0"), node("uuid", root_id), node("paper", "A3"),
        node("title_block", node("title", "Weather Web Sensors - XIAO ESP32C3"),
             node("date", "2026-12-03"), node("rev", "1.0"),
             node("comment", 1, "Prototype sur plaque pastillee - modules externes"))]
embedded = node("lib_symbols")
root.append(embedded)
symbols = {}
placed = {}


def symbol(lib_id):
    if lib_id not in symbols:
        library, name = lib_id.split(":")
        path = HERE / "WeatherModules.kicad_sym" if library == "WeatherModules" else LIBDIR / (library + ".kicad_sym")
        source = path.read_text(encoding="utf-8")
        # Parse only this top-level symbol, not the entire connector library.
        start = re.search(r'^\s*\(symbol "' + re.escape(name) + r'"\s*$', source, re.M).start()
        depth, quoted, escaped = 0, False, False
        for end in range(source.index("(", start), len(source)):
            char = source[end]
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    break
        definition = sx.loads(source[start:end + 1])
        if child(definition, "extends"):
            raise ValueError("Inherited symbol not supported: " + lib_id)
        definition[1] = lib_id
        embedded.append(definition)
        symbols[lib_id] = definition
    return symbols[lib_id]


def add(ref, lib_id, value, x, y, nets, unused=(), footprint="", dnp=False):
    definition = symbol(lib_id)
    props = [node("property", "Reference", ref, node("at", x, y - 10.16, 0), effects()),
             node("property", "Value", value, node("at", x, y - 7.62, 0), effects()),
             node("property", "Footprint", footprint, node("at", x, y, 0), effects(hide=True))]
    if lib_id.startswith("Device:"):
        props[0] = node("property", "Reference", ref, node("at", x + 3.81, y - 1.27, 0), effects(justify="left"))
        props[1] = node("property", "Value", value, node("at", x + 3.81, y + 1.27, 0), effects(justify="left"))
    if lib_id.startswith("WeatherModules:"):
        props[0] = node("property", "Reference", ref, node("at", x, y - 29.21, 0), effects())
        props[1] = node("property", "Value", value, node("at", x, y - 26.67, 0), effects())
    inst = node("symbol", node("lib_id", lib_id), node("at", x, y, 0), node("unit", 1),
                node("in_bom", S("yes")), node("on_board", S("yes")),
                node("dnp", S("yes" if dnp else "no")), node("uuid", uid()), *props)
    pinmap = {}
    for sub in definition:
        if isinstance(sub, list) and sub and sub[0] == S("symbol"):
            for pin in sub:
                if isinstance(pin, list) and pin and pin[0] == S("pin"):
                    number = str(child(pin, "number")[1])
                    at = child(pin, "at")
                    px, py, angle = round(x + at[1], 4), round(y - at[2], 4), at[3]
                    pinmap[number] = (px, py, angle)
                    inst.append(node("pin", number, node("uuid", uid())))
    inst.append(node("instances", node("project", NAME,
                node("path", "/" + root_id, node("reference", ref), node("unit", 1)))))
    root.append(inst)
    placed[ref] = nets
    for number, (px, py, angle) in pinmap.items():
        if number in unused:
            root.append(node("no_connect", node("at", px, py), node("uuid", uid())))
        elif number in nets:
            # Extend each pin away from its body, keeping text outside the symbol.
            dx, dy = {0: (-7.62, 0), 180: (7.62, 0), 90: (0, 7.62), 270: (0, -7.62)}[angle]
            ex, ey = round(px + dx, 4), round(py + dy, 4)
            root.append(node("wire", node("pts", node("xy", px, py), node("xy", ex, ey)),
                             node("stroke", node("width", 0), node("type", S("default"))), node("uuid", uid())))
            label_angle = 0 if angle in (0, 180) else angle
            root.append(node("label", nets[number], node("at", ex, ey, label_angle),
                             effects(1.0, "right" if angle == 0 else "left"), node("uuid", uid())))
        else:
            raise ValueError(f"Unassigned pin {ref}.{number}")


def text(value, x, y, size=1.27):
    root.append(node("text", value, node("at", x, y, 0), effects(size, "left"), node("uuid", uid())))


def connector(ref, count, value, x, y, nets, xh=False, unused=()):
    footprint = f"Connector_JST:JST_XH_B{count}B-XH-A_1x{count:02d}_P2.50mm_Vertical" if xh else ""
    add(ref, f"Connector_Generic:Conn_01x{count:02d}", value, x, y,
        {str(i + 1): net for i, net in enumerate(nets) if net is not None}, unused, footprint)


text("CONTROLEUR", 45, 28, 2)
add("U1", "WeatherModules:XIAO_ESP32C3", "XIAO ESP32C3", 93.98, 76.2,
    {"2": "WIND_DIR_ADC", "3": "PIR_ADC", "4": "RAIN_CONTACT", "5": "I2C_SDA", "6": "I2C_SCL",
     "7": "HC12_RXD", "8": "HC12_TXD", "11": "WIND_SPEED_CONTACT", "12": "+3V3", "13": "GND",
     "14": "+5V_STATION", "EN_PAD": "XIAO_EN"}, unused=("1", "9", "10"))
text("EN_PAD : fil soude au point EN / bouton RESET.\nCe n'est PAS une broche des barrettes laterales.\nD0, D8, D9 libres (broches de demarrage).", 35, 115, 1.15)

text("ALIMENTATION 5 V ET MESURE", 35, 140, 2)
connector("J1", 2, "Alim Raspberry 5V", 43.18, 165.1, ["+5V_IN", "GND"])
add("U2", "WeatherModules:INA228_R015_MODULE", "INA228 module R015", 106.68, 172.72,
    {"VIN+": "+5V_IN", "VIN-": "+5V_STATION", "VBUS": "+5V_IN", "VIN": "+3V3", "GND": "GND",
     "SDA": "I2C_SDA", "SCL": "I2C_SCL"}, unused=("ALRT",))
text("Shunt 0,015 ohm DEJA sur le module entre VIN+ et VIN-.\nVBUS relie a VIN+ (mesure avant shunt).\nVIN = alimentation logique 3,3 V, distincte de VIN+/VIN-.\nBornes nommees d'apres la serigraphie : verifier le module.\nToutes les charges sur +5V_STATION, aucune sur +5V_IN.\nUSB du XIAO : pas de second chemin +5 V pendant la mesure.", 30, 205, 1.15)
add("#FLG01", "power:PWR_FLAG", "PWR_FLAG", 45.72, 238.76, {"1": "+5V_STATION"})
add("#FLG02", "power:PWR_FLAG", "PWR_FLAG", 99.06, 238.76, {"1": "GND"})

text("BUS I2C 3,3 V - JST-XH 4 POINTS", 190, 28, 2)
for ref, value, x in [("J2", "BME680 0x77", 223.52), ("J3", "SSD1306 0x3C", 302.26), ("J4", "DS3231 0x68", 381)]:
    connector(ref, 4, value, x, 48.26, ["GND", "+3V3", "I2C_SDA", "I2C_SCL"], xh=True)
text("1 GND / 2 +3V3 / 3 SDA / 4 SCL : brochage cote PLATINE.\nAdapter les cables au brochage propre a chaque module.\nOLED toujours alimente ; extinction logicielle SSD1306.\nEmbase XH sur platine, boitier femelle a sertir cote cable (pas 2,50 mm).", 190, 72, 1.15)

text("PRESENCE / RADIO / RESET", 190, 99, 2)
connector("J5", 3, "AM312", 223.52, 114.3, ["GND", "+3V3", "PIR_ADC"], xh=True)
connector("J6", 5, "HC-12", 302.26, 114.3, ["+5V_STATION", "GND", "HC12_RXD", "HC12_TXD", None], unused=("5",))
connector("J7", 2, "RESET externe (NO)", 381, 114.3, ["GND", "XIAO_EN"], xh=True)
text("PIR : D2/GPIO4 ADC1, seuil logiciel 2,4 V.\nHC12 : RXD <- GPIO21 TX ; TXD -> GPIO20 RX.\nJ6 : ordre des broches du HC12, SET laisse libre.\nRESET : bouton normalement ouvert entre EN et GND.", 190, 144, 1.15)

text("RESERVES VENT / PLUIE - CONNECTIQUE A DEFINIR", 190, 170, 2)
connector("J8", 3, "Girouette (reserve)", 223.52, 185.42, ["GND", "+3V3", "WIND_DIR_ADC"])
connector("J9", 2, "Anemometre (reserve)", 302.26, 185.42, ["GND", "WIND_SPEED_CONTACT"])
connector("J10", 2, "Pluie (reserve)", 381, 185.42, ["GND", "RAIN_CONTACT"])
text("J8 : entree ADC <=3,3 V ; pont resistif a definir selon girouette.\nJ9/J10 : contacts secs vers GND, pull-up logiciel.\nCes reperes ne definissent PAS le brochage RJ11 du kit Gotronic.\nProtections / filtrage et calibration a definir avec les capteurs choisis.", 190, 208, 1.15)

text("DECOUPLAGE LOCAL ET RAPPELS I2C", 30, 248, 1.6)
for ref, value, x, rail in [("C1", "100n XIAO", 45.72, "+3V3"), ("C2", "10u XIAO", 96.52, "+3V3"),
                            ("C3", "100n PIR", 147.32, "+3V3"), ("C4", "100u HC12", 198.12, "+5V_STATION"),
                            ("C5", "100n HC12", 248.92, "+5V_STATION")]:
    add(ref, "Device:C", value, x, 266.7, {"1": rail, "2": "GND"})
for ref, net, x in [("R1", "I2C_SDA", 302.26), ("R2", "I2C_SCL", 353.06)]:
    add(ref, "Device:R", "4k7 DNP", x, 241.3, {"1": "+3V3", "2": net}, dnp=True)
text("R1/R2 non montes par defaut : verifier les pull-up des modules.\nPull-up I2C vers 3,3 V. RTC : pile adaptee au circuit de charge.", 190, 225, 1.0)
root.append(node("sheet_instances", node("path", "/", node("page", "1"))))
(HERE / (NAME + ".kicad_sch")).write_text(pretty(root) + "\n", encoding="utf-8")
(HERE / "sym-lib-table").write_text('(sym_lib_table\n  (version 7)\n  (lib (name "WeatherModules")(type "KiCad")(uri "${KIPRJMOD}/WeatherModules.kicad_sym")(options "")(descr "Prototype modules"))\n)\n', encoding="utf-8")
print(f"Generated {NAME}.kicad_sch: {len(placed)} symbols")
