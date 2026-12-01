"""Generate the LCD adapter schematic and unrouted PCB from one netlist.

Run with KiCad's bundled python (build.sh does this). Every pin of the
45P panel connector is 「待核」 until the KD028QVRMD073 datasheet arrives:
edit PANEL below and rerun build.sh.
"""
import json, os, re, sys, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.environ["KICAD_SHARE"]  # .../share/kicad
NAME = "adapter"
NS = uuid.UUID("6f1c2b8e-3d4a-4e7b-9a51-0b7c0d2e9f10")


def uid(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


# ---------------------------------------------------------------- netlist
# DevKit-LCD 22P, adapter side. A same-side (type A) FFC reverses the order,
# so adapter pin k carries board pin 23-k (SiFli wiki SF32LB52-DevKit-LCD-Adapter).
DEVKIT = {  # board pin: (board signal, net)
    1: ("LEDK", "DK_LEDK"), 2: ("LEDA", "DK_LEDA"),
    3: ("DB0 PA07", "DB0"), 4: ("DB1 PA08", "DB1"), 5: ("DB2 PA37", "DB2"),
    6: ("DB3 PA39", "DB3"), 7: ("DB4 PA40", "DB4"), 8: ("DB5 PA41", "DB5"),
    9: ("DB6 PA42", "DB6"), 10: ("DB7 PA43", "DB7"), 11: ("TE PA02", "TE"),
    12: ("RESX PA00", "RESX"), 13: ("WRX PA04", "J1_WRX"), 14: ("RDX PA05", "DK_RDX"),
    15: ("CSX PA03", "J1_CSX"), 16: ("DCX PA06", "J1_DCX"), 17: ("VDD_3V3", "+3V3"),
    18: ("TP_INT PA31", None), 19: ("TP_SDA PA33", None), 20: ("TP_SCL PA30", None),
    21: ("TP_RTN PA09", None), 22: ("GND", "GND"),
}
J1 = [(str(23 - b), f"{s} (板{b})", n) for b, (s, n) in sorted(DEVKIT.items(), reverse=True)]
J1.append(("MP", "MP", "GND"))

# KD028QVRMD073 45P 0.3 mm, all 待核 (ST7789 generic naming).
PANEL = {1: ("GND", "GND"), 2: ("LED-K", "LED_K"), 3: ("LED-A", "LED_A"), 4: ("NC", None),
         5: ("GND", "GND"), 6: ("IM0", "GND"), 7: ("IM1", "IM12"), 8: ("IM2", "IM12"),
         9: ("RESX", "RESX"), 10: ("CSX", "CSX"), 11: ("DCX/SCL", "P_DCX"),
         12: ("WRX/D-C", "P_WRX"), 13: ("RDX", "P_RDX"), 14: ("SDA", "P_SDA"), 15: ("TE", "TE"),
         16: ("VDDI", "+3V3"), 17: ("VDD", "+3V3"), 18: ("GND", "GND")}
PANEL.update({19 + i: (f"DB{i}", f"DB{i}") for i in range(8)})
PANEL.update({27 + i: (f"DB{8 + i}", "GND") for i in range(8)})
PANEL.update({35: ("VSYNC", "GND"), 36: ("HSYNC", "GND"), 37: ("DOTCLK", "GND"),
              38: ("ENABLE", "GND"), 39: ("GND", "GND"), 40: ("XL", None), 41: ("XR", None),
              42: ("YU", None), 43: ("YD", None), 44: ("NC", None), 45: ("GND", "GND")})
J2 = [(str(p), f"{s} 待核", n) for p, (s, n) in sorted(PANEL.items())] + [("MP", "MP", "GND")]

R0603, C0603 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"

# 0R strap options. Each group picks exactly one option; DEFAULT is what JLC fits.
STRAPS = {
    "接口": {"8080 8 位": {"R1", "R2", "R5", "R8", "R9"}, "SPI 4 线 8 位": {"R3", "R4", "R6", "R7", "R10"}},
    "背光来源": {"转接板 TPS61169": {"R11", "R13"}, "开发板 AW9962": {"R12", "R14"}},
    "TPS61169 亮度": {"J3 接 PA01": set(), "常亮": {"R17"}},
}
DEFAULT = {"接口": "8080 8 位", "背光来源": "转接板 TPS61169", "TPS61169 亮度": "J3 接 PA01"}


def fitted(choice):
    """Refs of strap resistors fitted for choice {group: option}."""
    return set().union(*(STRAPS[g][o] for g, o in choice.items()))


STRAP_REFS = set().union(*(r for opts in STRAPS.values() for r in opts.values()))
# ref, symbol, value, footprint, LCSC, {pin: net}, sch (x, y), pcb (x, y, rot). DNP comes from STRAPS.
PARTS = [
    ("J1", "adapter:DevKit_22P", "FPC 22P 0.5mm FH12-22S-0.5SH(55)", "Connector_FFC-FPC:Hirose_FH12-22S-0.5SH_1x22-1MP_P0.50mm_Horizontal",
     "C597981", {p: n for p, _, n in J1}, (75, 65), (105.5, 116, 270)),
    ("J2", "adapter:KD028_45P", "FPC 45P 0.3mm AFH26-S45FIA-1H", "Connector_FFC-FPC:Hirose_FH26-45S-0.3SHW_2Rows-45Pins-1MP_P0.60mm_Horizontal",
     "C5139800", {p: n for p, _, n in J2}, (372, 100), (146, 116, 180)),
    # interface straps (STRAPS["接口"])
    ("R1", "Device:R", "0R", R0603, "C21189", {"1": "DK_WRX", "2": "P_WRX"}, (120, 50), (128, 104, 90)),
    ("R2", "Device:R", "0R", R0603, "C21189", {"1": "DK_DCX", "2": "P_DCX"}, (140, 50), (128, 107, 90)),
    ("R3", "Device:R", "0R", R0603, "C21189", {"1": "DK_WRX", "2": "P_DCX"}, (160, 50), (128, 110, 90)),
    ("R4", "Device:R", "0R", R0603, "C21189", {"1": "DK_DCX", "2": "P_WRX"}, (180, 50), (128, 113, 90)),
    ("R5", "Device:R", "0R", R0603, "C21189", {"1": "DK_RDX", "2": "P_RDX"}, (200, 50), (128, 116, 90)),
    ("R6", "Device:R", "0R", R0603, "C21189", {"1": "DK_RDX", "2": "P_SDA"}, (220, 50), (128, 119, 90)),
    ("R7", "Device:R", "0R", R0603, "C21189", {"1": "+3V3", "2": "P_RDX"}, (240, 50), (128, 122, 90)),
    ("R8", "Device:R", "0R", R0603, "C21189", {"1": "P_SDA", "2": "GND"}, (260, 50), (128, 125, 90)),
    ("R9", "Device:R", "0R", R0603, "C21189", {"1": "IM12", "2": "GND"}, (280, 50), (135, 104, 90)),
    ("R10", "Device:R", "0R", R0603, "C21189", {"1": "+3V3", "2": "IM12"}, (300, 50), (135, 107, 90)),
    # 33R at J1 on the three 8080 strobes: no series resistor rang the 70 mm WR path back under VIH in the 1D sim
    # (hw-audit si F11); 0R also fits for an A/B check
    ("R18", "Device:R", "33R", R0603, "", {"1": "J1_WRX", "2": "DK_WRX"}, (120, 30), (114, 112.5, 90)),
    ("R19", "Device:R", "33R", R0603, "", {"1": "J1_CSX", "2": "CSX"}, (140, 30), (114, 116.0, 90)),
    ("R20", "Device:R", "33R", R0603, "", {"1": "J1_DCX", "2": "DK_DCX"}, (160, 30), (114, 119.5, 90)),
    ("TP1", "Connector:TestPoint", "LED_A", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "LED_A"}, (330, 160), (140, 103.5, 0)),
    ("H1", "Mechanical:MountingHole", "M2", "MountingHole:MountingHole_2.2mm_M2", "", {}, (60, 250), (103, 103, 0)),
    ("H2", "Mechanical:MountingHole", "M2", "MountingHole:MountingHole_2.2mm_M2", "", {}, (80, 250), (103, 129, 0)),
    # panel decoupling
    ("C3", "Device:C", "10uF 10V", C0603, "C19702", {"1": "+3V3", "2": "GND"}, (300, 110), (139, 122, 90)),
    ("C4", "Device:C", "100nF", C0603, "C14663", {"1": "+3V3", "2": "GND"}, (320, 110), (139, 125, 90)),
    ("C5", "Device:C", "100nF", C0603, "C14663", {"1": "+3V3", "2": "GND"}, (340, 110), (139, 128, 90)),
    # backlight: TPS61169 boost, 6 LEDs in series 19.2 V; 188-220 mV / 11R = 17.1-20.0 mA, never above the 20 mA rating
    ("U1", "adapter:TPS61169", "TPS61169DCKR", "Package_TO_SOT_SMD:SOT-353_SC-70-5",
     "C71045", {"5": "+3V3", "4": "BL_CTRL", "2": "GND", "1": "BL_SW", "3": "BL_FB"}, (150, 180), (118, 126, 0)),
    ("L1", "Device:L", "10uH SWPA4018S100MT", "Inductor_SMD:L_Sunlord_SWPA4018S", "C83442",
     {"1": "+3V3", "2": "BL_SW"}, (110, 160), (111, 126, 90)),
    ("D1", "Device:D_Schottky", "60V 0.5A 肖特基 SOD-123（如 MBR0560，待选）", "Diode_SMD:D_SOD-123", "",
     {"2": "BL_SW", "1": "BL_OUT"}, (180, 160), (118, 121, 0)),
    ("C1", "Device:C", "10uF 10V", C0603, "C19702", {"1": "+3V3", "2": "GND"}, (90, 180), (122.0, 126, 90)),
    ("C2", "Device:C", "2.2uF 50V X7R", "Capacitor_SMD:C_0805_2012Metric", "",
     {"1": "BL_OUT", "2": "GND"}, (200, 180), (123, 121, 90)),
    ("R15", "Device:R", "11R 1%", R0603, "", {"1": "BL_FB", "2": "GND"}, (220, 200), (122, 129.5, 0)),
    ("R16", "Device:R", "100k", R0603, "C25803", {"1": "BL_CTRL", "2": "GND"}, (120, 210), (114, 130.5, 0)),
    ("R17", "Device:R", "0R", R0603, "C21189", {"1": "+3V3", "2": "BL_CTRL"}, (100, 210), (110, 130.5, 0)),
    ("J3", "Connector_Generic:Conn_01x02", "Header 1x02 2.54mm", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
     "C124375", {"1": "BL_CTRL", "2": "GND"}, (60, 210), (110, 104, 90)),
    # backlight source straps (STRAPS["背光来源"])
    ("R11", "Device:R", "0R", R0603, "C21189", {"1": "BL_OUT", "2": "LED_A"}, (250, 160), (132, 113, 90)),
    ("R12", "Device:R", "0R", R0603, "C21189", {"1": "DK_LEDA", "2": "LED_A"}, (270, 160), (132, 110, 90)),
    ("R13", "Device:R", "0R", R0603, "C21189", {"1": "LED_K", "2": "BL_FB"}, (290, 160), (132, 119, 90)),
    ("R14", "Device:R", "0R", R0603, "C21189", {"1": "LED_K", "2": "DK_LEDK"}, (310, 160), (132, 122, 90)),
]
DNP = STRAP_REFS - fitted(DEFAULT)


# ---------------------------------------------------------------- symbols
def lib_block(lib, name):
    text = open(os.path.join(KICAD, "symbols", lib + ".kicad_sym"), encoding="utf-8").read()
    i = text.index(f'\t(symbol "{name}"\n') + 1
    d = 0
    for j in range(i, len(text)):
        d += {"(": 1, ")": -1}.get(text[j], 0)
        if d == 0:
            return text[i:j + 1].strip()


def eff(hide=False, justify=None):
    return (f'(effects (font (size 1.27 1.27))' + (f' (justify {justify})' if justify else '')
            + (' (hide yes)' if hide else '') + ')')


def pin_sx(kind, x, y, a, name, num, length=2.54):
    return (f'(pin {kind} line (at {x} {y} {a}) (length {length}) '
            f'(name "{name}" {eff()}) (number "{num}" {eff()}))')


def custom_sym(name, pins, side, ref, desc, w=30.48):
    """pins: [(num, name, kind)] stacked from the top; side 'L' or 'R'."""
    n = len(pins)
    top = round((n - 1) / 2 * 2.54 / 1.27) * 1.27
    x0, x1 = (0, w) if side == "L" else (-w, 0)
    px, pa = (x0 - 2.54, 0) if side == "L" else (x1 + 2.54, 180)
    body = [f'(rectangle (start {x0} {top + 2.54}) (end {x1} {round(top - n * 2.54, 2)}) '
            f'(stroke (width 0.254) (type default)) (fill (type background)))']
    pinsx = [pin_sx(k, px, round(top - i * 2.54, 2), pa, nm, num) for i, (num, nm, k) in enumerate(pins)]
    props = "".join(
        f'(property "{k}" "{v}" (at 0 {top + 5.08} 0) {eff(hide=k != "Reference")})'
        for k, v in [("Reference", ref), ("Value", name), ("Footprint", ""), ("Datasheet", ""),
                     ("Description", desc)])
    return (f'(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes) {props} '
            f'(symbol "{name}_0_1" {" ".join(body)}) (symbol "{name}_1_1" {" ".join(pinsx)}))')


TPS = ('(symbol "TPS61169" (exclude_from_sim no) (in_bom yes) (on_board yes) '
       f'(property "Reference" "U" (at 0 7.62 0) {eff()}) (property "Value" "TPS61169" (at 0 -10.16 0) {eff()}) '
       f'(property "Footprint" "Package_TO_SOT_SMD:SOT-353_SC-70-5" (at 0 0 0) {eff(True)}) '
       f'(property "Datasheet" "https://www.ti.com/lit/ds/symlink/tps61169.pdf" (at 0 0 0) {eff(True)}) '
       f'(property "Description" "LED boost driver, 204 mV FB, 36-39 V OVP, SC70-5" (at 0 0 0) {eff(True)}) '
       '(symbol "TPS61169_0_1" (rectangle (start -7.62 5.08) (end 7.62 -5.08) '
       '(stroke (width 0.254) (type default)) (fill (type background)))) '
       '(symbol "TPS61169_1_1" '
       + pin_sx("power_in", -10.16, 2.54, 0, "VIN", "5") + pin_sx("input", -10.16, -2.54, 0, "CTRL", "4")
       + pin_sx("passive", 10.16, 2.54, 180, "SW", "1") + pin_sx("input", 10.16, -2.54, 180, "FB", "3")
       + pin_sx("power_in", 0, -7.62, 90, "GND", "2") + '))')

CUSTOM = {
    "DevKit_22P": custom_sym("DevKit_22P", [(p, nm, "passive") for p, nm, _ in J1], "R", "J",
                             "DevKit-LCD 22P 0.5 mm FPC, adapter side (crossed)"),
    "KD028_45P": custom_sym("KD028_45P", [(p, nm, "passive") for p, nm, _ in J2], "L", "J",
                            "KD028QVRMD073 45P 0.3 mm FPC, pinout 待核"),
    "TPS61169": TPS,
}


def symdef(lib_id):
    lib, name = lib_id.split(":")
    blk = CUSTOM[name] if lib == "adapter" else lib_block(lib, name)
    return blk, blk.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


PIN_RE = re.compile(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\).*?\(number "([^"]*)"', re.S)


def pins_of(lib_id):
    return {m[3]: (float(m[0]), float(m[1]), int(float(m[2]))) for m in PIN_RE.findall(symdef(lib_id)[0])}


# ---------------------------------------------------------------- schematic
def g(v):
    """Snap to the 1.27 mm schematic grid."""
    return round(round(v / 1.27) * 1.27, 2)


def schematic():
    root = uid("root")
    out, used, pwr = [], set(), [0]
    OUT = {0: (-1, 0, 180), 180: (1, 0, 0), 90: (0, 1, 270), 270: (0, -1, 90)}  # pin angle -> outward dx,dy,label angle

    def inst(lib_id, ref, val, x, y, rot=0, fp="", lcsc="", dnp=False, power=False):
        used.add(lib_id)
        u = uid("sym", ref)
        if lib_id.startswith("adapter:") and ref[0] == "J":
            lx, ly = x - 20, y - len(pins_of(lib_id)) * 1.27 - 6  # above the tall connector body
        elif ref[0] == "U":
            lx, ly = x - 7.62, y + 10
        else:
            lx, ly = x + 2.54, y - 1.27
        props = [("Reference", ref, (lx, ly), power), ("Value", val, (lx, ly + 2.54), False),
                 ("Footprint", fp, (x, y), True), ("Datasheet", "", (x, y), True), ("Description", "", (x, y), True)]
        if lcsc:
            props.append(("LCSC", lcsc, (x, y), True))
        p = "".join(f'(property "{k}" "{v}" (at {px} {py} 0) {eff(h, "left")})' for k, v, (px, py), h in props)
        pins = "".join(f'(pin "{n}" (uuid "{uid("pin", ref, n)}"))' for n in pins_of(lib_id))
        out.append(f'(symbol (lib_id "{lib_id}") (at {x} {y} {rot}) (unit 1) (exclude_from_sim no) '
                   f'(in_bom {"no" if power or ref.startswith(("TP", "H")) else "yes"}) (on_board {"no" if power else "yes"}) (dnp {"yes" if dnp else "no"}) '
                   f'(uuid "{u}") {p} {pins} (instances (project "{NAME}" (path "/{root}" (reference "{ref}") (unit 1)))))')
        return u

    def hook(x, y, a, net):
        if net is None:
            out.append(f'(no_connect (at {x} {y}) (uuid "{uid("nc", x, y)}"))')
            return
        dx, dy, la = OUT[a]
        ex, ey = round(x + dx * 2.54, 2), round(y + dy * 2.54, 2)
        out.append(f'(wire (pts (xy {x} {y}) (xy {ex} {ey})) (stroke (width 0) (type default)) (uuid "{uid("w", x, y)}"))')
        if net in ("GND", "+3V3"):
            pwr[0] += 1
            # GND hangs below its pin, +3V3 sits above: rotate so the body points outward
            rot = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[(dx, dy)]
            if net == "+3V3":
                rot = (rot + 180) % 360
            inst(f"power:{net}", f"#PWR{pwr[0]:02d}", net, ex, ey, rot, power=True)
        else:
            j = {0: "left", 180: "right", 90: "left", 270: "right"}[la]
            out.append(f'(label "{net}" (at {ex} {ey} {la}) {eff(justify=j + " bottom")} (uuid "{uid("l", x, y)}"))')

    for ref, lib_id, val, fp, lcsc, nets, (sx, sy), _ in PARTS:
        sx, sy = g(sx), g(sy)
        inst(lib_id, ref, val, sx, sy, fp=fp, lcsc=lcsc, dnp=ref in DNP)
        for num, (px, py, a) in pins_of(lib_id).items():
            hook(round(sx + px, 2), round(sy - py, 2), a, nets[num])

    for i, (net, x) in enumerate([("+3V3", 60), ("GND", 75)]):
        pwr[0] += 1
        inst(f"power:{net}", f"#PWR{pwr[0]:02d}", net, g(x), g(270), power=True)
        inst("power:PWR_FLAG", f"#FLG0{i + 1}", "PWR_FLAG", g(x), g(270), 180 if net == "GND" else 0, power=True)

    def straps(group):
        opts = "\\n".join(f"  {o}：贴 {' '.join(sorted(r, key=lambda x: int(x[1:]))) or '（无）'}"
                           for o, r in STRAPS[group].items())
        return f"{group}（0R 选一，默认 {DEFAULT[group]}，其余不贴）：\\n{opts}"

    notes = [
        (90, 25, straps("接口") + "\\n（ST7789 串口模式下 DCX 脚是时钟、WRX 脚是 D/C，所以 WR/DC 两线要交叉）"),
        (90, 135, straps("背光来源") + "（开发板 AW9962 约 40 mA，先把开发板 R0110 改成约 10 Ω）\\n"
                  + straps("TPS61169 亮度") + "\\nJ3 第 1 脚（丝印 PWM）用杜邦线接开发板 40P 第 33 脚（PA01 BL_PWM），"
                  "PWM 5–100 kHz；不接线时 R16 下拉，背光关。选常亮时 J3 不要接线。电流 = 188–220 mV / R15（11 Ω）= 17.1–20.0 mA。"),
        (230, 230, "J1 排线：同面（A 型）22P 0.5 mm FFC，转接板第 k 脚 = 开发板第 23-k 脚（官方要求交叉）。\\n"
                   "J2：KD028QVRMD073 规格书没拿到，45P 脚序、金手指朝向、IM 脚、背光 6 串 19.2 V 20 mA（屏规格页）。\\n"
                   "J2 料号 C5139800（JUSHUO AFH26-S45FIA-1H，0.3 mm 交错脚，下接触，后翻盖）。按它的规格书，\\n"
                   "信号焊盘和 Hirose FH26 封装一致，屏 FPC 从第 1 脚那一排（长焊盘）一侧插入，即板子右边。\\n"
                   "脚序核实前不要下单。C 编号下单前在嘉立创核对库存。"),
    ]
    for x, y, t in notes:
        out.append(f'(text "{t}" (exclude_from_sim no) (at {x} {y} 0) {eff(justify="left bottom")} (uuid "{uid("t", x, y)}"))')

    libs = " ".join(symdef(l)[1] for l in sorted(used))
    tb = ('(title_block (title "openride 屏幕转接板 DevKit-LCD 22P → KD028 45P") (date "2026-12-01") (rev "0.1") '
          '(comment 1 "PROTOTYPE 6.3；45P 脚序待核"))')
    sch = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{root}") '
           f'(paper "A3") {tb} (lib_symbols {libs}) {" ".join(out)} '
           f'(sheet_instances (path "/" (page "1"))) (embedded_fonts no))')
    open(os.path.join(HERE, NAME + ".kicad_sch"), "w", encoding="utf-8").write(sch)
    lib = "(kicad_symbol_lib (version 20241209) (generator \"gen.py\") " + " ".join(CUSTOM.values()) + ")"
    open(os.path.join(HERE, NAME + ".kicad_sym"), "w", encoding="utf-8").write(lib)
    libs = [("adapter", "${KIPRJMOD}/adapter.kicad_sym")] + [
        (l, "${KICAD9_SYMBOL_DIR}/" + l + ".kicad_sym") for l in ("Device", "Connector", "Connector_Generic", "Mechanical", "power")]
    open(os.path.join(HERE, "sym-lib-table"), "w").write("(sym_lib_table (version 7)\n" + "".join(
        f'  (lib (name "{n}")(type "KiCad")(uri "{u}")(options "")(descr ""))\n' for n, u in libs) + ")\n")
    return root


# ---------------------------------------------------------------- project (rules for DRC and routing)
def project():
    pro = {
        "board": {"design_settings": {
            "defaults": {},
            "rules": {"min_clearance": 0.127, "min_track_width": 0.127, "min_via_diameter": 0.45,
                      "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.075,
                      "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.2,
                      "min_silk_clearance": 0.0, "min_text_height": 0.6, "min_text_thickness": 0.1},
            "track_widths": [], "via_dimensions": [], "diff_pair_dimensions": [], "drc_exclusions": []}},
        "meta": {"filename": NAME + ".kicad_pro", "version": 3},
        "net_settings": {"meta": {"version": 4}, "classes": [
            {"name": "Default", "clearance": 0.2, "track_width": 0.2, "via_diameter": 0.6, "via_drill": 0.3,
             "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25,
             "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "priority": 2147483647,
             "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"},
            {"name": "Power", "clearance": 0.2, "track_width": 0.3, "via_diameter": 0.6, "via_drill": 0.3,
             "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25,
             "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "priority": 0,
             "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}],
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": [{"netclass": "Power", "pattern": p} for p in
                                  ["/BL_SW", "/BL_OUT", "/LED_A"]]},
        "sheets": [[uid("root"), "Root"]],
        "text_variables": {},
    }
    json.dump(pro, open(os.path.join(HERE, NAME + ".kicad_pro"), "w"), indent=2)


# ---------------------------------------------------------------- pcb (placement only; build.sh routes it)
def pcb(netlist):
    """Pad nets come from the schematic's exported netlist, so DRC parity holds."""
    import pcbnew as P
    b = P.BOARD()
    nets, padnet = {}, {}
    for seg in open(netlist, encoding="utf-8").read().split("(net (code")[1:]:
        n = re.search(r'\(name "([^"]*)"', seg)[1]
        nets[n] = P.NETINFO_ITEM(b, n)
        b.Add(nets[n])
        for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', seg):
            padnet[ref, pin] = n
    for ref, lib_id, val, fp, lcsc, _, _, (x, y, rot) in PARTS:
        lib, name = fp.split(":")
        f = P.FootprintLoad(os.path.join(KICAD, "footprints", lib + ".pretty"), name)
        f.SetReference(ref)
        f.SetValue(val)
        f.SetFPIDAsString(fp)
        f.SetPosition(P.VECTOR2I_MM(x, y))
        f.SetOrientationDegrees(rot)
        f.SetPath(P.KIID_PATH(f"/{uid('sym', ref)}"))
        f.SetSheetfile(NAME + ".kicad_sch")
        f.SetSheetname("Root")
        f.SetField("LCSC", lcsc)
        f.GetFieldByName("LCSC").SetVisible(False)
        f.SetDNP(ref in DNP)
        f.Value().SetVisible(False)
        f.SetExcludedFromBOM(ref.startswith(("TP", "H")))  # bare pad and hole: nothing to buy
        f.Reference().SetVisible(not ref.startswith(("TP", "H")))
        f.Reference().SetTextSize(P.VECTOR2I_MM(1.0, 1.0))  # JLC silk minimum 1.0 mm high, 0.15 mm line
        f.Reference().SetTextThickness(P.FromMM(0.15))
        for pad in f.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(nets[n])
        b.Add(f)
    # outline 50 x 32 mm, origin (100, 100)
    r = P.PCB_SHAPE(b, P.SHAPE_T_RECT)
    r.SetStart(P.VECTOR2I_MM(100, 100))
    r.SetEnd(P.VECTOR2I_MM(150, 132))
    r.SetLayer(P.Edge_Cuts)
    r.SetWidth(P.FromMM(0.1))
    b.Add(r)
    for text, x, y, size in [("openride LCD adapter v0.1", 130, 101.6, 1),
                             ("PWM GND", 111.27, 106.6, 1.0)]:  # J3 pin 1 = CTRL, wire to DevKit 40P pin 33
        t = P.PCB_TEXT(b)
        t.SetText(text)
        t.SetPosition(P.VECTOR2I_MM(x, y))
        t.SetLayer(P.F_SilkS)
        t.SetTextSize(P.VECTOR2I_MM(size, size))
        t.SetTextThickness(P.FromMM(size * 0.15))
        b.Add(t)
    b.GetDesignSettings().SetAuxOrigin(P.VECTOR2I_MM(100, 132))  # pick-and-place origin: board lower left
    P.SaveBoard(os.path.join(HERE, NAME + ".kicad_pcb"), b)
    project()  # SaveBoard of a project-less board overwrote it with defaults


def zones():
    """After routing: GND pour on both layers."""
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    gnd = b.FindNet("GND")
    for layer in (P.F_Cu, P.B_Cu):
        z = P.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(P.FromMM(0.2))
        z.SetMinThickness(P.FromMM(0.2))
        z.SetPadConnection(P.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for x, y in [(100.3, 100.3), (149.7, 100.3), (149.7, 131.7), (100.3, 131.7)]:
            o.Append(P.FromMM(x), P.FromMM(y))
        b.Add(z)
    P.ZONE_FILLER(b).Fill(b.Zones())
    P.SaveBoard(path, b)


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "sch":
        schematic()
        project()
    elif step == "pcb":
        pcb(sys.argv[2])
    elif step == "dsn":
        import pcbnew
        pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard(os.path.join(HERE, NAME + ".kicad_pcb")), sys.argv[2])
    elif step == "ses":
        import pcbnew
        b = pcbnew.LoadBoard(os.path.join(HERE, NAME + ".kicad_pcb"))
        pcbnew.ImportSpecctraSES(b, sys.argv[2])
        pcbnew.SaveBoard(os.path.join(HERE, NAME + ".kicad_pcb"), b)
    elif step == "zones":
        zones()
