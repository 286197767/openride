"""Generate the v0.2 mainboard: hierarchical schematic, footprints and the placed PCB.

Run with KiCad's bundled python (build.sh does this). One parts table below is
the source for both the schematic and the PCB: every pin gets a global label,
so sheets connect by net name. Design notes are in docs/PROTOTYPE.md §12.
"""
import json, os, re, sys, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.environ["KICAD_SHARE"]  # .../share/kicad
NAME = "mainboard"
NS = uuid.UUID("2b7e51c3-9a0d-4f61-8c3e-5d4a1f0b7e22")


def uid(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


SHEETS = [("power", "电源"), ("mcu", "主控"), ("storage", "存储"), ("gnss", "定位"),
          ("sensors", "传感器"), ("ui", "屏与按键"), ("ant", "ANT+ 与扩展口"), ("light", "光边与扬声器")]

R0402, C0402, C0603, C0805 = ("Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric",
                              "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric")
# LCSC numbers of basic parts. A fitted part without one gets "待核" in the BOM.
LR = {"0R": "C17168", "22R": "C25092", "100R": "C25076", "1k": "C11702", "4.7k": "C25900", "5.1k": "C25905",
      "10k": "C25744", "100k": "C25741", "1M": "C26083"}
LC = {"100nF": "C1525", "1uF": "C52923", "10nF": "C15195", "4.7uF": "C23733", "10uF": "C19702",
      "1uF 50V": "C28323"}

NOBOM = ("TestPoint:", "RF_Antenna:", "mainboard:Speaker_Pads", "Fiducial:", "mainboard:NPTH", "NetTie:")  # bare copper, nothing to buy
PARTS = []  # dicts: sheet ref sym val fp lcsc nets dnp grp
_n = {}


def add(sheet, prefix, sym, val, fp, lcsc, nets, dnp=False, grp=None, key=None, near=None):
    """key names a part that has a fixed spot on the PCB (FIXED). near = (anchor key, pin, mm, rot): place it that
    far out from the anchor's pin, away from the anchor's centre (decoupling caps, series resistors)."""
    _n[prefix] = _n.get(prefix, 0) + 1
    ref = f"{prefix}{_n[prefix]}"
    if not lcsc and not dnp and not fp.startswith(NOBOM):
        lcsc = "待核"
    PARTS.append(dict(sheet=sheet, ref=ref, sym=sym, val=val, fp=fp, lcsc=lcsc, key=key, near=near,
                      nets={str(k): v for k, v in nets.items()}, dnp=dnp, grp=grp or sheet))
    return ref


def R(sheet, val, a, b, dnp=False, grp=None, fp=R0402, lcsc=None, key=None, near=None):
    return add(sheet, "R", "Device:R", val, fp, LR.get(val, "") if lcsc is None else lcsc,
               {1: a, 2: b}, dnp, grp, key, near)


def C(sheet, val, a, b="GND", dnp=False, grp=None, fp=None, lcsc=None, key=None, near=None):
    fp = fp or (C0805 if val in ("10uF 25V", "2.2uF 50V") else C0603 if val in ("10uF", "22uF") or "25V" in val
                else C0402)
    return add(sheet, "C", "Device:C", val, fp, LC.get(val, "") if lcsc is None else lcsc, {1: a, 2: b}, dnp, grp,
               key, near)


# 0R straps: each group picks one option; DEFAULT is what gets fitted.
STRAPS = {}


def strap(group, option, sheet, a, b, grp=None, key=None, fp=R0402):
    r = R(sheet, "0R", a, b, grp=grp, key=key, fp=fp)
    STRAPS.setdefault(group, {}).setdefault(option, set()).add(r)
    return r


# ================================================================ mcu (主控)
S = "mcu"
PA = {0: "LCD_RST", 1: "BL_PWM", 2: "LCD_TE", 3: "LCD_CS", 4: "LCD_WR", 5: "KEY5", 6: "LCD_DC",
      7: "LCD_D0", 8: "LCD_D1", 9: "GNSS_RXD", 10: "GNSS_TXD", 11: "GNSS_PPS", 12: "SD_D2", 13: "SD_D3",
      14: "SD_CLK", 15: "SD_CMD", 16: "SD_D0", 17: "SD_D1", 18: "DBG_RXD", 19: "DBG_TXD", 20: "ANT_TXD",
      21: "SD_PWR_EN", 22: "XTAL32K_XI", 23: "XTAL32K_XO", 24: "KEY2", 25: "KEY3", 26: "KEY4",
      27: "VBUS_DET", 28: "ANT_RXD", 29: "ANT_RTS", 30: "I2C_SCL", 31: "CHG_INT", 32: "HW_ID",
      33: "I2C_SDA", 34: "PWR_KEY", 35: "USB_DP", 36: "USB_DM", 37: "LCD_D2", 38: "IMU_INT1",
      39: "LCD_D3", 40: "LCD_D4", 41: "LCD_D5", 42: "LCD_D6", 43: "LCD_D7", 44: "FG_GPOUT"}
# QFN68 pin number of each PA (DS5202 table 5-2)
PA_PIN = {0: 51, 1: 50, 2: 49, 3: 48, 4: 47, 5: 46, 6: 45, 7: 44, 8: 43, 9: 42, 10: 35, 11: 34, 12: 33,
          13: 32, 14: 31, 15: 30, 16: 29, 17: 28, 18: 27, 19: 26, 20: 25, 21: 24, 22: 11, 23: 10, 24: 9,
          25: 8, 26: 7, 27: 6, 28: 5, 29: 4, 30: 3, 31: 2, 32: 1, 33: 67, 34: 66, 35: 65, 36: 64, 37: 63,
          38: 62, 39: 61, 40: 60, 41: 59, 42: 58, 43: 57, 44: 56}
# dedicated pins (DS5202 table 5-3; VDD_VOUT1/2 = 16/15 from DS5201, missing in DS5202)
MCU_PWR = {12: ("VDD_RTC", "VDD_RTC"), 13: ("VDD_RET", "VDD_RET"), 14: ("AVDD33", "+3V3"),
           15: ("VDD_VOUT2", "VDD_VOUT2"), 16: ("VDD_VOUT1", "VDD_VOUT1"), 17: ("BUCK_FB", "BUCK_FB"),
           18: ("BUCK_LX", "BUCK_LX"), 19: ("PVDD", "+3V3"), 20: ("VBATS", "VBATS"), 21: ("VDDIOA", "+3V3"),
           22: ("NC", None), 23: ("VDD_SIP", "VDD_SIP"), 36: ("DACN", "AUD_N"), 37: ("DACP", "AUD_P"),
           38: ("AVDD33_AUD", "+3V3"), 39: ("AUD_VREF", "AUD_VREF"), 40: ("MIC_BIAS", "MIC_BIAS"),
           41: ("ADCP", None), 52: ("AVDD_BRF", "+3V3"), 53: ("BRF_ANT", "BRF_ANT"),
           54: ("XTAL48M_XO", "XTAL48M_XO"), 55: ("XTAL48M_XI", "XTAL48M_XI"), 68: ("GPADC_VREF", "GPADC_VREF"),
           69: ("EPAD", "GND")}
MCU_NETS = {PA_PIN[i]: n for i, n in PA.items()} | {p: n for p, (_, n) in MCU_PWR.items()}
add(S, "U", "mainboard:SF32LB52J", "SF32LB52JUD6", "Package_DFN_QFN:ArtInChip_QFN-68-1EP_7x7mm_P0.35mm_EP5.49x5.49mm",
    "", MCU_NETS, grp="mcu", key="mcu")
# internal buck: inductor and FB cap at pins 17/18 (指南B DCDC 电路走线), away from the 32 kHz crystal
add(S, "L", "Device:L", "4.7uH WPN201610U4R7MT", "Inductor_SMD:L_Murata_DFE201610P", "C97018",
    {1: "BUCK_LX", 2: "BUCK_FB"}, grp="mcu", key="buckl")
# decoupling per 指南B table 4-1, one cap per pin, at the pin (+3V3 pins are tied to their cap: PAIRS below)
MCU_CAPS = [("10uF", "+3V3", 19), ("4.7uF", "BUCK_FB", 17), ("4.7uF", "+3V3", 14), ("4.7uF", "+3V3", 52),
            ("4.7uF", "VDD_VOUT1", 16), ("4.7uF", "VDD_VOUT2", 15), ("470nF", "VDD_RET", 13), ("1uF", "VDD_RTC", 12),
            ("1uF", "+3V3", 21), ("1uF", "VDD_SIP", 23), ("2.2uF", "+3V3", 38), ("1uF", "MIC_BIAS", 40),
            ("1uF", "AUD_VREF", 39), ("1uF", "GPADC_VREF", 68)]
PAIRS = []  # (ref, pad, ref, pad): a plane-net pin the router wires to a given pad instead of a via of its own
for v, n, pin in MCU_CAPS:
    k = "brfcap" if pin == 52 else "fbcap" if pin == 17 else None
    r = C(S, v, n, grp="mcu", key=k, near=None if k else ("mcu", str(pin), 2.6 if v in ("10uF", "4.7uF") else 2.1, None))

add(S, "Y", "Device:Crystal_GND24", "48MHz E1SB48E000006E", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm", "C2689436",
    {1: "XTAL48M_XI", 2: "GND", 3: "XTAL48M_XO", 4: "GND"}, grp="rf", key="x48")
C(S, "8.2pF", "XTAL48M_XI", dnp=True, grp="rf", near=("x48", "1", 1.0, None))  # load caps only if CL is below spec
C(S, "8.2pF", "XTAL48M_XO", dnp=True, grp="rf", near=("x48", "3", 1.0, None))
add(S, "Y", "Device:Crystal", "32.768kHz Q13FC13500002", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "C48615",
    {1: "XTAL32K_XI", 2: "XTAL32K_XO"}, grp="mcu", key="x32")
C(S, "6.8pF", "XTAL32K_XI", dnp=True, grp="mcu", near=("x32", "1", 1.0, None))
C(S, "6.8pF", "XTAL32K_XO", dnp=True, grp="mcu", near=("x32", "2", 1.0, None))
# BLE RF: pi match in one line from pin 53 (shunt, series, shunt), then the 0R choice right at the feed:
# the U.FL strap's pad sits on the line, so either option leaves under 1 mm of stub (rf F5)
C(S, "DNP", "BRF_ANT", dnp=True, grp="rf", lcsc="", key="blec1")
add(S, "L", "Device:L", "0R 待调", "Inductor_SMD:L_0402_1005Metric", "C17168", {1: "BRF_ANT", 2: "BLE_RF"}, grp="rf",
    key="blel")
C(S, "DNP", "BLE_RF", dnp=True, grp="rf", lcsc="", key="blec2")
strap("BLE 天线", "板载 PCB 天线", S, "BLE_RF", "BLE_ANT", grp="ble", key="blesel")
strap("BLE 天线", "U.FL", S, "BLE_RF", "BLE_UFL", grp="ble", key="bleufl")
add(S, "AE", "mainboard:Antenna_Feed_GND", "BLE PCB antenna", "RF_Antenna:Texas_SWRA117D_2.4GHz_Right", "",
    {1: "BLE_ANT", 2: "GND"}, grp="bleant", key="bleant")
add(S, "J", "Connector:Conn_Coaxial", "U.FL BLE", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", "C5299419",
    {1: "BLE_UFL", 2: "GND"}, grp="ble", key="bleufl_j")
# board revision: HW_ID = 3.3 V x R2 / (1M + R2); v0.2 = 220k = 0.60 V (table in PROTOTYPE 12.3). 1M/220k instead
# of 100k/22k: the divider sits on the always-on 3V3 and drew 27 uA in ship mode (pi F11); 100 nF feeds the ADC.
R(S, "1M", "+3V3", "HW_ID", grp="mcu")
R(S, "220k", "HW_ID", "GND", grp="mcu")
C(S, "100nF", "HW_ID", grp="mcu")
# debug: five spring-pin pads at the bottom end, reachable with the back cover off and the battery in (dft F12/F13).
# Pad 1 is only a reference for the adapter (1k), RX takes 4.7k so an idle USB-UART TX cannot power the 3V3 rail.
DBG = {1: "DBG_VREF", 2: "GND", 3: "DBG_RX_PAD", 4: "DBG_TXD", 5: "DBG_RST"}
for pin, net in DBG.items():
    add(S, "TP", "Connector:TestPoint", f"DBG{pin} {net}", "TestPoint:TestPoint_Pad_D1.5mm", "", {1: net}, grp="dbg",
        key=f"dbg{pin}")
R(S, "1k", "DBG_VREF", "+3V3", grp="dbg")
R(S, "4.7k", "DBG_RX_PAD", "DBG_RXD", grp="dbg")
for net in ("BL_PWM",):  # factory test points (指南B 产线烧录)
    add(S, "TP", "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm", "", {1: net}, grp="tp")

# ================================================================ power (电源)
S = "power"
USB = {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "A4": "VBUS", "B4": "VBUS", "A9": "VBUS",
       "B9": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM",
       "B7": "USB_DM", "A8": None, "B8": None, "S1": "GND"}
add(S, "J", "mainboard:USB_C_16P", "TYPEC-315DSL-ACP16X7", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "C2909604", USB, grp="usb", key="usb")
# TVS and ESD within 3 mm of the receptacle, VBUS passes the TVS pad before the charger (emc F5, F6)
add(S, "D", "Device:D_TVS", "SMF12A", "Diode_SMD:D_SMF", "C123800", {1: "VBUS", 2: "GND"}, grp="usb", key="tvs")
# USBLC6 rail pin on +3V3, not VBUS: its ~6 V internal zener would clamp VBUS before the 12 V TVS (emc F7, 待核 ST DS)
add(S, "U", "mainboard:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "C7519",
    {1: "USB_DP", 6: "USB_DP", 3: "USB_DM", 4: "USB_DM", 2: "GND", 5: "+3V3"}, grp="usb", key="esd")
R(S, "5.1k", "CC1", "GND", grp="usb", near=("usb", "A5", 2.0, None))
R(S, "5.1k", "CC2", "GND", grp="usb", near=("usb", "B5", 2.0, None))
R(S, "100k", "VBUS", "VBUS_DET", grp="usb")
R(S, "150k", "VBUS_DET", "GND", grp="usb")

# charger BQ25622E (I2C 0x6B), laid out in TI's order (SLUSFA3C 11.1): PMID cap, SYS/REGN/VBUS/BAT caps, inductor
add(S, "U", "mainboard:BQ25622E", "BQ25622ERYKR", "mainboard:TI_RYK0018A_WQFN-HR-18", "C17702457",
    {1: "CHG_BTST", 2: "CHG_REGN", 3: None, 4: "CHG_ILIM", 5: "TS_BIAS", 6: "TS", 7: "QON", 8: "BAT",
     9: "VSYS", 10: None, 11: "CHG_INT", 12: "I2C_SDA", 13: "I2C_SCL", 14: "CHG_CE", 15: "GND",
     16: "CHG_SW", 17: "PMID", 18: "VBUS"}, grp="chg", key="chg")
add(S, "L", "Device:L", "1uH DFE322512F-1R0M", "Inductor_SMD:L_1210_3225Metric", "C3224227",
    {1: "CHG_SW", 2: "VSYS"}, grp="chg", near=("chg", "16", 2.6, 90))
C(S, "47nF", "CHG_BTST", "CHG_SW", grp="chg", near=("chg", "1", 1.2, None))
C(S, "4.7uF 25V", "CHG_REGN", grp="chg", near=("chg", "2", 1.5, None))
C(S, "1uF 25V", "VBUS", grp="chg", near=("chg", "18", 1.5, None))
C(S, "10uF 25V", "PMID", grp="chg", near=("chg", "17", 1.8, None))
C(S, "100nF", "PMID", grp="chg", near=("chg", "17", 1.0, None))
C(S, "10uF", "VSYS", grp="chg", near=("chg", "9", 1.6, None))
C(S, "10uF", "VSYS", grp="chg", near=("chg", "9", 2.6, None))
C(S, "10uF", "BAT", grp="chg", near=("chg", "8", 1.6, None))
R(S, "1.8k", "CHG_ILIM", "GND", grp="chg", near=("chg", "4", 1.2, None))   # IINREG = 2500 / 1.8k = 1.39 A
R(S, "100k", "CHG_CE", "GND", grp="chg", near=("chg", "14", 1.2, None))    # charge always allowed; stop via EN_CHG
R(S, "10k", "CHG_INT", "+3V3", grp="chg")        # INT is open drain
R(S, "5.23k", "TS_BIAS", "TS", grp="chg", near=("chg", "5", 1.2, None))    # RT1/RT2 for 103AT (datasheet 8.3.5.4.2)
R(S, "30.1k", "TS", "GND", grp="chg", near=("chg", "6", 1.4, None))

# battery: 2-pin pack, 3-pin pack with NTC, or 2-pin pack + separate 2-pin NTC lead (BOM Q13). Next to the gauge
# shunt and the charger so the BAT path stays short (pi F6, F12). Pin 1 = + (silk), check the pack's lead order.
add(S, "J", "Connector_Generic:Conn_01x02", "BAT PH 2P", "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
    "C2763693", {1: "BATP", 2: "BATN"}, grp="bat", key="bat2")
add(S, "J", "Connector_Generic:Conn_01x03", "BAT PH 3P (NTC)", "Connector_JST:JST_PH_S3B-PH-SM4-TB_1x03-1MP_P2.00mm_Horizontal",
    "", {1: "BATP", 2: "TS", 3: "BATN"}, dnp=True, grp="bat", key="bat3")
add(S, "J", "Connector_Generic:Conn_01x02", "NTC PH 2P", "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
    "C2763693", {1: "TS", 2: "GND"}, grp="bat", key="ntc")
# pack TVS footprint, not fitted: BAT abs max 6 V on the gauge (BQ27220 p4); fit after a hot-plug scope shot (emc F20)
add(S, "D", "Device:D_TVS", "TVS 5V 单向（留位不贴）", "Diode_SMD:D_SOD-323", "", {1: "BATP", 2: "BATN"}, dnp=True,
    grp="bat", near=("bat2", "1", 2.5, None))
# optional protection (pack has its own): DW01A + FS8205A. The BATN-GND 0R is a strap, so the two are never fitted
# together (fitting the ICs with the 0R would short both MOSFETs).
add(S, "U", "mainboard:DW01A", "DW01A", "Package_TO_SOT_SMD:SOT-23-6", "C351410",
    {1: "PROT_OD", 2: "PROT_CS", 3: "PROT_OC", 4: None, 5: "PROT_VCC", 6: "BATN"}, dnp=True, grp="bat")
add(S, "Q", "mainboard:FS8205A", "FS8205A", "Package_TO_SOT_SMD:SOT-23-6", "C908265",
    {1: "BATN", 2: "PROT_D", 3: "GND", 4: "PROT_OC", 5: "PROT_D", 6: "PROT_OD"}, dnp=True, grp="bat")
R(S, "100R", "BATP", "PROT_VCC", dnp=True, grp="bat")
C(S, "100nF", "PROT_VCC", "BATN", dnp=True, grp="bat")
R(S, "1k", "PROT_CS", "GND", dnp=True, grp="bat")
strap("电池保护", "电池自带保护", S, "BATN", "GND", grp="bat")
STRAPS["电池保护"]["板上 DW01A"] = set()
PROTECTION = ("DW01A", "FS8205A")  # fitted only with the 板上 DW01A option (test_gen)

# gauge BQ27220 (I2C 0x55), system-side sensing. SRP, SRN and BAT are Kelvin taps: their own nets, joined to the
# power path only by net ties on the shunt pads and on the battery pin (BQ27220 SLUSCB7A p15; pi F6).
add(S, "R", "Device:R", "10mR 1% WSL0805", "Resistor_SMD:R_0805_2012Metric", "C844478",
    {1: "BATP", 2: "BAT"}, grp="gauge", key="shunt")
NETTIE = "NetTie:NetTie-2_SMD_Pad0.5mm"
TIES = {}  # net tie ref -> (part key, pad) it sits on
for k, (sense, power, at) in {"srp": ("FG_SRP", "BATP", ("shunt", "1")), "srn": ("FG_SRN", "BAT", ("shunt", "2")),
                              "fgbat": ("FG_BAT", "BATP", ("bat2", "1"))}.items():
    TIES[add(S, "NT", "Device:NetTie_2", "NetTie", NETTIE, "", {1: power, 2: sense}, grp="gauge", key=k)] = at
add(S, "U", "mainboard:BQ27220", "BQ27220YZFR", "Package_BGA:BGA-9_1.6x1.6mm_Layout3x3_P0.5mm", "C528617",
    {"A1": "FG_GPOUT", "A2": "I2C_SDA", "A3": "I2C_SCL", "B1": "FG_BIN", "B2": "GND", "B3": "FG_VDD",
     "C1": "FG_SRP", "C2": "FG_SRN", "C3": "FG_BAT"}, grp="gauge", key="gauge")
C(S, "2.2uF", "FG_VDD", grp="gauge", near=("gauge", "B3", 1.2, None))
C(S, "1uF", "FG_BAT", grp="gauge", near=("gauge", "C3", 1.2, None))
R(S, "10k", "FG_BIN", "GND", grp="gauge")
R(S, "10k", "FG_GPOUT", "+3V3", grp="gauge")
R(S, "0R", "BATP", "VBATS", dnp=True, grp="gauge")  # VBATS only for comparison (PROTOTYPE 2.4)

# 3.3 V buck-boost TPS63802 (SLVSEU9D 12.1: input and output caps within 1 mm, GND on F with vias). MODE on TCA9535
# P10 (10k pull-down = power save by default; firmware forces PWM while GNSS runs, pi F14). Its output reaches the
# +3V3 net through a 0805 0R, the first cut for bring-up (dft F10).
add(S, "U", "mainboard:TPS63802", "TPS63802DLAR", "mainboard:TI_DLA0010A_VSON-HR-10", "C2845237",
    {1: "BB_EN", 2: "BB_MODE", 3: "GND", 4: "BB_FB", 5: None, 6: "BB_OUT", 7: "BB_L2", 8: "GND", 9: "BB_L1",
     10: "VSYS"}, grp="bb", key="bb")
add(S, "L", "Device:L", "0.47uH DFE252012F-R47M", "Inductor_SMD:L_1008_2520Metric", "C703140",
    {1: "BB_L1", 2: "BB_L2"}, grp="bb", near=("bb", "8", 2.4, 90))
C(S, "10uF 25V", "VSYS", grp="bb", near=("bb", "10", 1.6, None))
C(S, "22uF", "BB_OUT", grp="bb", near=("bb", "6", 1.6, None))
C(S, "22uF", "BB_OUT", grp="bb", near=("bb", "6", 2.8, None))
R(S, "510k", "BB_OUT", "BB_FB", grp="bb", near=("bb", "4", 1.2, None))          # 0.5 V x (1 + 510/91) = 3.30 V
R(S, "91k", "BB_FB", "GND", grp="bb", near=("bb", "4", 2.2, None))
R(S, "100k", "VSYS", "BB_EN", grp="bb", near=("bb", "1", 1.4, None))
R(S, "0R", "BB_OUT", "+3V3", grp="bb", fp="Resistor_SMD:R_0805_2012Metric", near=("bb", "6", 4.0, None))
# debug RST takes a USB-UART RTS# pin: low pulls EN under its 0.97 V threshold and cuts 3V3; high or
# unconnected leaves EN on VSYS. BAT54 instead of B5819W: tens of uA reverse leakage would sag EN when hot (dft F13).
add(S, "D", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323", "", {1: "DBG_RST", 2: "BB_EN"}, grp="bb")

# power key: ship-mode exit through QON and active-high PA34 (PROTOTYPE 2.4). All keys are side-push switches
# on the board edge, plunger out through the inner shell wall (PROTOTYPE 13.3 E1). Each key node has a TVS at the
# switch; the 1M PWRKEY_N node also gets 10 nF (emc F18).
SIDE_KEY, SIDE_KEY_FP = "侧按开关 EVQP7C 类（待选型）", "Button_Switch_SMD:SW_SPST_EVQP7C"
KEY_TVS = ("ESD 5V 单向低容（待选型）", "Diode_SMD:D_SOD-523")
add(S, "SW", "Switch:SW_Push", SIDE_KEY, SIDE_KEY_FP, "", {1: "PWRKEY_N", 2: "GND"}, grp="k1", key="k1")
add(S, "D", "Device:D_TVS", *KEY_TVS, "", {1: "PWRKEY_N", 2: "GND"}, grp="k1", near=("k1", "1", 2.0, None))
C(S, "10nF", "PWRKEY_N", grp="k1", near=("k1", "1", 3.2, None))
R(S, "1M", "+3V3", "PWRKEY_N", grp="k1")
add(S, "D", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323", "", {1: "PWRKEY_N", 2: "QON"}, grp="k1")
add(S, "Q", "Transistor_FET:Q_PMOS_GSD", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "C15127",
    {1: "PWRKEY_N", 2: "+3V3", 3: "PWR_KEY"}, grp="k1")
R(S, "100k", "PWR_KEY", "GND", grp="k1")

# load switches: SD NAND (EN = PA21, boot ROM), GNSS and D52M (EN = TCA9535 P00, P02; pulled down = off).
# TPS22917 CT = 1 nF to VIN (SLVSDH8 pin table): inrush ~40 mA instead of ~0.9 A into the shared 3V3 (pi T1, dft F11).
add(S, "U", "mainboard:SY6280", "SY6280AAAC", "Package_TO_SOT_SMD:SOT-23-5", "C207620",
    {1: "+3V3_SD", 2: "GND", 3: "SD_ISET", 4: "SD_PWR_EN", 5: "+3V3"}, grp="sdsw", key="sdsw")
R(S, "15k", "SD_ISET", "GND", grp="sdsw", near=("sdsw", "3", 1.2, None))   # ILIM = 6800 / 15k = 0.45 A (pi T1)
R(S, "100k", "SD_PWR_EN", "GND", grp="sdsw")
C(S, "1uF", "+3V3", grp="sdsw", near=("sdsw", "5", 1.2, None))
C(S, "4.7uF", "+3V3_SD", grp="sdsw", near=("sdsw", "1", 1.2, None))
for en, out, k in (("GNSS_EN", "+3V3_GNSS", "gsw"), ("ANT_PWR_EN", "+3V3_ANT", "asw")):
    add(S, "U", "mainboard:TPS22917", "TPS22917DBVR", "Package_TO_SOT_SMD:SOT-23-6", "C2681320",
        {1: "+3V3", 2: "GND", 3: en, 4: f"{k.upper()}_CT", 5: out, 6: out}, grp=k, key=k)
    C(S, "1nF", f"{k.upper()}_CT", "+3V3", grp=k, near=(k, "4", 1.2, None))
    R(S, "100k", en, "GND", grp=k)
    C(S, "1uF", "+3V3", grp=k, near=(k, "1", 1.2, None))
    C(S, "10uF", out, grp=k, near=(k, "5", 1.4, None))

# ================================================================ storage (存储)
S = "storage"
# SD NAND close to the SDIO pins; series parts at the MCU (<= 3 mm), CLK 22R by default, data 0R (si F7)
add(S, "U", "mainboard:SD_NAND", "SD NAND 8GB（未选型）", "mainboard:SD_NAND_LGA-8_6x8mm", "",
    {1: "SDN_D2", 2: "SDN_D3", 3: "SDN_CMD", 4: "+3V3_SD", 5: "SDN_CLK", 6: "GND", 7: "SDN_D0", 8: "SDN_D1"},
    grp="sd", key="sdn")
SD_PIN = {"D0": 29, "D1": 28, "D2": 33, "D3": 32, "CMD": 30, "CLK": 31}
for s, pin in SD_PIN.items():
    R(S, "22R" if s == "CLK" else "0R", f"SD_{s}", f"SDN_{s}", grp="sd", near=("mcu", str(pin), 5.0, 90))
C(S, "100nF", "+3V3_SD", grp="sd", near=("sdn", "4", 1.2, None))
C(S, "10uF", "+3V3_SD", grp="sd", near=("sdn", "4", 2.4, None))   # write bursts at the chip, not 25 mm away (pi F8)
# PA13 high = boot from SD NAND; PA13/PA15 7.5k pull-ups (指南B table 4-13). Their rail is a 0R choice:
# +3V3 keeps the strap valid while SD power is off but back-feeds the unpowered SD NAND (PROTOTYPE 12).
R(S, "7.5k", "SD_D3", "SD_PU", grp="sd")
R(S, "7.5k", "SD_CMD", "SD_PU", grp="sd")
strap("SD 上拉电源", "+3V3", S, "SD_PU", "+3V3", grp="sd")
strap("SD 上拉电源", "+3V3_SD", S, "SD_PU", "+3V3_SD", grp="sd")

# ================================================================ gnss (定位)
S = "gnss"
# LC29H pins and IO levels: Quectel LC29H Hardware Design V1.3 (figure 4, table 6). Pad geometry is still
# the third-party footprint (U2). D_SEL1/2 and WAKEUP have internal pull-downs: floating = UART1, no wake pin.
add(S, "U", "mainboard:LC29H", "LC29H(AA)", "mainboard:Quectel_LC29H_LCC-24", "",
    {1: None, 2: None, 3: "GNSS_PPS_2V8", 4: None, 5: None, 6: None, 7: "GNSS_2V8", 8: "GNSS_RST", 9: None,
     10: "GND", 11: "GNSS_RF", 12: "GND", 13: "GND", 14: None, 15: None, 16: None, 17: None, 18: None,
     19: None, 20: "GNSS_TX_2V8", 21: "GNSS_RX_2V8", 22: "GNSS_BCKP", 23: "GNSS_VCC", 24: "GND"}, grp="gnss",
    key="gnss")
# VCC from the load switch through a bead footprint (0R fitted) so a pi filter can go in if PFM ripple shows in
# C/N0 (LC29H manual p31/p34, pi F14). Caps at the pins, smallest nearest (manual p31).
add(S, "FB", "Device:FerriteBead_Small", "0R（可换磁珠）", "Resistor_SMD:R_0603_1608Metric", "", {1: "+3V3_GNSS", 2: "GNSS_VCC"},
    grp="gnss", near=("gnss", "23", 4.6, None))
for v, d in (("33pF", 1.1), ("100nF", 2.0), ("10uF", 3.2)):
    C(S, v, "GNSS_VCC", grp="gnss", near=("gnss", "23", d, None))
add(S, "D", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", {1: "GNSS_BCKP", 2: "+3V3"}, grp="gnss")
for v, d in (("33pF", 1.1), ("100nF", 2.0), ("10uF", 3.2)):
    C(S, v, "GNSS_BCKP", grp="gnss", near=("gnss", "22", d, None))
C(S, "100nF", "GNSS_2V8", grp="gnss", near=("gnss", "7", 1.4, None))
# Every UART/1PPS line goes through SN74LVC1T45 (A = 3.3 V, B = LC29H VDD_EXT 2.8 V): LC29H VOH min is
# 2.1 V, below the SF32 VIH of 2.31 V, and its inputs max out at 3.08 V. With VDD_EXT off both sides go Hi-Z.
# The RX shifter has no output enable, so a 0R between it and the module lets a PC drive LC29H directly (dft F12).
LS = "mainboard:SN74LVC1T45"
for a, b, d in (("GNSS_RXD", "GNSS_RX_LS", "+3V3"), ("GNSS_TXD", "GNSS_TX_2V8", "GND"),
                ("GNSS_PPS", "GNSS_PPS_2V8", "GND")):
    u = add(S, "U", LS, "SN74LVC1T45DBVR", "Package_TO_SOT_SMD:SOT-23-6", "C7843",
            {1: "+3V3", 2: "GND", 3: a, 4: b, 5: d, 6: "GNSS_2V8"}, grp="gnss", key=f"ls_{a}")
    C(S, "100nF", "+3V3", grp="gnss", near=(f"ls_{a}", "1", 1.2, None))
R(S, "0R", "GNSS_RX_LS", "GNSS_RX_2V8", grp="gnss")
# antenna: patch (or U.FL for testing) -> SAW (B39162B8389P810, L1+L5, fitted; 0R bypass for A/B tests) -> pi
# match -> RF_IN, all within 10 mm of the feed (rf F3, F7; user 2026-12-01). ESD footprint at RF_IN, not fitted.
add(S, "AE", "mainboard:Antenna_Feed", "双频陶瓷贴片 18x18（未选型）", "mainboard:GNSS_Patch_18x18", "",
    {1: "GNSS_ANT"}, grp="patch", key="patch")
add(S, "J", "Connector:Conn_Coaxial", "U.FL GNSS", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", "C5299419",
    {1: "GNSS_UFL", 2: "GND"}, grp="gnssrf", key="gufl")
strap("GNSS 天线", "贴片天线", S, "GNSS_ANT", "GNSS_M", grp="gnssrf", key="gsel")
strap("GNSS 天线", "U.FL", S, "GNSS_UFL", "GNSS_M", grp="gnssrf", key="gselufl")
add(S, "U", "mainboard:SAW_GNSS", "B39162B8389P810（封装待核）", "mainboard:SAW_GNSS_placeholder_1.4x1.1", "",
    {"IN": "GNSS_M", "OUT": "GNSS_F", "GND": "GND"}, grp="gnssrf", key="saw")
R(S, "0R", "GNSS_M", "GNSS_F", dnp=True, grp="gnssrf", key="sawbyp")  # SAW bypass, for C/N0 comparison only
C(S, "DNP", "GNSS_F", dnp=True, grp="gnssrf", lcsc="", key="gc1")
add(S, "L", "Device:L", "0R 待调", "Inductor_SMD:L_0402_1005Metric", "C17168", {1: "GNSS_F", 2: "GNSS_RF"}, grp="gnssrf",
    key="gl")
C(S, "DNP", "GNSS_RF", dnp=True, grp="gnssrf", lcsc="", key="gc2")
add(S, "D", "Device:D_TVS", "ESD ≤0.6pF（留位不贴）", "Diode_SMD:D_0402_1005Metric", "", {1: "GNSS_RF", 2: "GND"},
    dnp=True, grp="gnssrf", key="gesd")

# ================================================================ sensors (传感器)
S = "sensors"
# sensors share one 0R-cut rail so a misplaced placeholder pad cannot pull the 3V3 net down at bring-up (dft F10)
R(S, "0R", "+3V3", "+3V3_SENS", grp="sens")
add(S, "U", "mainboard:LSM6DSV16X", "LSM6DSV16X", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "C5267406",
    {1: "GND", 2: "GND", 3: "GND", 4: "IMU_INT1", 5: "+3V3_SENS", 6: "GND", 7: "GND", 8: "+3V3_SENS", 9: None,
     10: None, 11: None, 12: "+3V3_SENS", 13: "I2C_SCL", 14: "I2C_SDA"}, grp="sens", key="imu")
C(S, "100nF", "+3V3_SENS", grp="sens", near=("imu", "8", 1.2, None))
C(S, "100nF", "+3V3_SENS", grp="sens", near=("imu", "5", 1.2, None))
add(S, "U", "mainboard:BMP581", "BMP581", "Package_LGA:ST_HLGA-10_2x2mm_P0.5mm_LayoutBorder3x2y", "C5362283",
    {1: "+3V3_SENS", 2: "I2C_SCL", 3: "GND", 4: "I2C_SDA", 5: "GND", 6: "+3V3_SENS", 7: "GND", 8: "GND", 9: "GND",
     10: "+3V3_SENS"}, grp="sens", key="baro")
C(S, "100nF", "+3V3_SENS", grp="sens", near=("baro", "10", 1.2, None))
C(S, "100nF", "+3V3_SENS", grp="sens", near=("baro", "1", 1.2, None))
add(S, "U", "mainboard:MMC5603NJ", "MMC5603NJ", "mainboard:WLP-4_0.8x0.8mm_P0.4mm", "C404328",
    {"A1": "GND", "A2": "I2C_SCL", "B1": "+3V3_SENS", "B2": "I2C_SDA"}, dnp=True, grp="sens")
C(S, "2.2uF", "+3V3_SENS", dnp=True, grp="sens")
R(S, "4.7k", "I2C_SCL", "+3V3", grp="sens")
R(S, "4.7k", "I2C_SDA", "+3V3", grp="sens")
# ambient light sensor on the B side (faces the rider, window in the nameplate): the one B-side SMT part, see
# PROTOTYPE 12.2 for the single-sided assembly question. Model not chosen: pads are named after the signals until
# it is (PROTOTYPE U23). INT has no free PA, so the sensor is polled.
add(S, "U", "mainboard:ALS", "环境光传感器（未选型）", "mainboard:ALS_placeholder_2x2", "",
    {"VDD": "+3V3_SENS", "GND": "GND", "SCL": "I2C_SCL", "SDA": "I2C_SDA", "INT": None, "NC": None}, grp="als", key="als")
C(S, "100nF", "+3V3_SENS", grp="als", key="alscap")

# ================================================================ ui (屏与按键)
S = "ui"
# KD028QVRMD073 45P 0.3 mm, ST7789 generic naming, all 待核 (same table as hardware/adapter)
PANEL = {1: ("GND", "GND"), 2: ("LED-K", "LED_K"), 3: ("LED-A", "LED_A"), 4: ("NC", None), 5: ("GND", "GND"),
         6: ("IM0", "GND"), 7: ("IM1", "GND"), 8: ("IM2", "GND"), 9: ("RESX", "LCD_RST"), 10: ("CSX", "P_CSX"),
         11: ("DCX/SCL", "P_DCX"), 12: ("WRX/D-C", "P_WRX"), 13: ("RDX", "+3V3"), 14: ("SDA", "GND"),
         15: ("TE", "LCD_TE"), 16: ("VDDI", "+3V3"), 17: ("VDD", "+3V3"), 18: ("GND", "GND")}
PANEL.update({19 + i: (f"DB{i}", f"P_DB{i}") for i in range(8)})
PANEL.update({27 + i: (f"DB{8 + i}", "GND") for i in range(8)})
PANEL.update({35: ("VSYNC", "GND"), 36: ("HSYNC", "GND"), 37: ("DOTCLK", "GND"), 38: ("ENABLE", "GND"),
              39: ("GND", "GND"), 40: ("XL", None), 41: ("XR", None), 42: ("YU", None), 43: ("YD", None),
              44: ("NC", None), 45: ("GND", "GND")})
add(S, "J", "mainboard:KD028_45P", "FPC 45P 0.3mm AFH26-S45FIA-1H",
    "Connector_FFC-FPC:Hirose_FH26-45S-0.3SHW_2Rows-45Pins-1MP_P0.60mm_Horizontal", "C5139800",
    {**{p: n for p, (_, n) in PANEL.items()}, "MP": "GND"}, grp="lcd", key="lcd")
# bus series resistors at the MCU pins (si F6): 33R, 47R on WR and CS (si F10: 22R overshot +0.6-0.9 V in the
# 1D sim, no resistor rang back under VIH). Final values from a scope at the panel (si M1).
LCD_PIN = {"LCD_D0": 44, "LCD_D1": 43, "LCD_D2": 63, "LCD_D3": 61, "LCD_D4": 60, "LCD_D5": 59, "LCD_D6": 58,
           "LCD_D7": 57, "LCD_CS": 48, "LCD_WR": 47, "LCD_DC": 45}
for i in range(8):
    bottom = LCD_PIN[f"LCD_D{i}"] > 51  # pins 57-63 face the 48 MHz crystal: their resistors sit right of it
    R(S, "33R", f"LCD_D{i}", f"P_DB{i}", grp="lcd", key=f"lcdr{i}" if bottom else None,
      near=None if bottom else ("mcu", str(LCD_PIN[f"LCD_D{i}"]), 5.0, 90))
R(S, "47R", "LCD_CS", "P_CSX", grp="lcd", near=("mcu", "48", 5.0, 0))
R(S, "47R", "LCD_WR", "P_WRX", grp="lcd", near=("mcu", "47", 5.0, 0))  # 8080 8 bit only (PROTOTYPE 3.4)
R(S, "33R", "LCD_DC", "P_DCX", grp="lcd", near=("mcu", "45", 5.0, 0))
R(S, "10k", "LCD_CS", "+3V3", grp="lcd")
R(S, "100k", "LCD_RST", "+3V3", grp="lcd", near=("lcd", "9", 2.4, None))
C(S, "10nF", "LCD_RST", grp="lcd", near=("lcd", "9", 3.6, None))  # reset filter at the connector (emc F19)
C(S, "10uF", "+3V3", grp="lcd", near=("lcd", "17", 3.0, None))
C(S, "100nF", "+3V3", grp="lcd", near=("lcd", "16", 2.2, None))
# backlight TPS61169 from VSYS through a 0R cut: KD028 has 6 LEDs in series, 19.2 V 20 mA. VREF 188-220 mV, so
# 11R gives 17.1-20.0 mA and never exceeds the panel's 20 mA (si F12). 2.2 uF 50 V: 1 uF 0805 keeps ~0.5 uF at
# 19 V bias, under TI's 1 uF minimum. 60 V diode: the OVP of 36-39 V left B5819W 1 V of margin (dft F8).
add(S, "U", "mainboard:TPS61169", "TPS61169DCKR", "Package_TO_SOT_SMD:SOT-353_SC-70-5", "C71045",
    {5: "BL_VIN", 4: "BL_PWM", 2: "GND", 1: "BL_SW", 3: "LED_K"}, grp="bl", key="bl")
R(S, "0R", "VSYS", "BL_VIN", grp="bl", fp="Resistor_SMD:R_0603_1608Metric")
add(S, "L", "Device:L", "10uH SWPA4018S100MT", "Inductor_SMD:L_Sunlord_SWPA4018S", "C83442",
    {1: "BL_VIN", 2: "BL_SW"}, grp="bl", near=("bl", "1", 2.6, None))
add(S, "D", "Device:D_Schottky", "60V 0.5A 肖特基 SOD-123（如 MBR0560，待选）", "Diode_SMD:D_SOD-123", "",
    {1: "LED_A", 2: "BL_SW"}, grp="bl", near=("bl", "1", 4.6, None))
C(S, "10uF", "BL_VIN", grp="bl", near=("bl", "5", 1.4, None))
C(S, "2.2uF 50V", "LED_A", grp="bl", near=("bl", "2", 3.2, None))
R(S, "11R 1%", "LED_K", "GND", grp="bl", lcsc="", near=("bl", "3", 1.2, None))
R(S, "100k", "BL_PWM", "GND", grp="bl")
# keys K2-K4 on wake pins, K5 on PA05 (not a wake pin); 100k pull-up at the MCU, 1k series and a TVS at the switch
for k in (2, 3, 4, 5):
    add(S, "SW", "Switch:SW_Push", SIDE_KEY, SIDE_KEY_FP, "", {1: f"KEY{k}_SW", 2: "GND"}, grp=f"k{k}", key=f"k{k}")
    add(S, "D", "Device:D_TVS", *KEY_TVS, "", {1: f"KEY{k}_SW", 2: "GND"}, grp=f"k{k}", near=(f"k{k}", "1", 2.0, None))
    R(S, "1k", f"KEY{k}_SW", f"KEY{k}", grp=f"k{k}", near=(f"k{k}", "1", 3.4, None))
    R(S, "100k", f"KEY{k}", "+3V3", grp=f"k{k}")

# ================================================================ ant (ANT+ 与扩展口)
S = "ant"
# TCA9535 (I2C 0x20, A0-A2 low): outputs only, INT not wired (PROTOTYPE 3.2). Power-up = all inputs, so every
# enable has a pull-down and both resets stay high-Z. PW pin order: TI SCPS201F figure 4-1. No internal pull-ups,
# so unused ports need ~10k to a rail (SCPS201F table 4-1 note 1): P10-P17 get one each. P10 drives the
# TPS63802 MODE pin (the pull-down keeps power-save mode until firmware asks for PWM).
TCA = {"P00": "GNSS_EN", "P01": "GNSS_RST", "P02": "ANT_PWR_EN", "P03": "ANT_nRST", "P04": "ANT_SLEEP",
       "P05": "ANT_nSUSPEND", "P06": "AMP_EN", "P07": "LED_DRV_EN", "INT": None, "A0": "GND", "A1": "GND", "A2": "GND",
       "GND": "GND", "VCC": "+3V3", "SCL": "I2C_SCL", "SDA": "I2C_SDA"}
TCA_PIN = {"INT": 1, "A1": 2, "A2": 3, **{f"P0{i}": 4 + i for i in range(8)}, "GND": 12,
           **{f"P1{i}": 13 + i for i in range(8)}, "A0": 21, "SCL": 22, "SDA": 23, "VCC": 24}
TCA.update({f"P1{i}": f"TCA_P1{i}" for i in range(8)})
TCA["P10"] = "BB_MODE"
add(S, "U", "mainboard:TCA9535", "TCA9535PWR", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", "C130204",
    {p: TCA.get(n) for n, p in TCA_PIN.items()}, grp="tca", key="tca")
C(S, "100nF", "+3V3", grp="tca", near=("tca", "24", 1.2, None))
for i in range(8):
    R(S, "10k", TCA[f"P1{i}"], "GND", grp="tca")
# Garmin D52M (D52MD2M8IA) with the ANT network processor, async UART 115200 (research/ant-plus.md 4.1). Its own
# printed antenna sits at the board edge. Land pattern and keep-out not in hand (U22): pads are named after signals.
# Straps tie to the switched rail so nothing back-feeds the module while it is off. Testability (dft F9): the
# UART has 0R at the MCU (swap for 470R-1k if firmware leaves a pin driven while the module is off), the module
# supply has a 0603 0R that takes an ammeter, and every control line has a test point next to the module.
ANT_UART = {"ANT_TXD": "ANT_M_RXD", "ANT_RXD": "ANT_M_TXD", "ANT_RTS": "ANT_M_RTS"}  # MCU side -> module side
for mcu_net, mod_net in ANT_UART.items():
    R(S, "0R", mcu_net, mod_net, grp="ant")
R(S, "0R", "+3V3_ANT", "ANT_VCC", grp="ant", fp="Resistor_SMD:R_0603_1608Metric")
add(S, "U", "mainboard:D52M", "D52MD2M8IA", "mainboard:Garmin_D52M_placeholder", "",
    {"VCC": "ANT_VCC", "GND": "GND", "RXD0": "ANT_M_RXD", "TXD0": "ANT_M_TXD", "RTS": "ANT_M_RTS", "nRST": "ANT_nRST",
     "SLEEP": "ANT_SLEEP", "nSUSPEND": "ANT_nSUSPEND", "PORTSEL": "GND", "BR3": "ANT_VCC", "BR2": "GND", "BR1": "GND",
     "SWDIO": "ANT_SWDIO", "SWDCLK": "ANT_SWDCLK"}, grp="ant", key="d52")
C(S, "1uF", "ANT_VCC", grp="ant", near=("d52", "VCC", 1.4, None))
C(S, "100nF", "ANT_VCC", grp="ant", near=("d52", "VCC", 2.4, None))
for n in ("ANT_SLEEP", "ANT_nSUSPEND"):  # default level per the D52 datasheet (U22): both pulls placed, none fitted
    R(S, "100k", n, "ANT_VCC", dnp=True, grp="ant")
    R(S, "100k", n, "GND", dnp=True, grp="ant")

# ================================================================ light (光边与扬声器)
S = "light"
# light edge: 6 side-view RGB LEDs on the F side along the shoulders and the top edge (2 per zone, design/light.md),
# light out through the board edge; F side keeps the assembly single-sided and puts two ground planes between the
# LEDs and the GNSS patch (rf F10). Sunk by one 18-channel I2C driver. Neither is chosen (U23): pads are named after
# signals. Anodes on VSYS through a 0R cut: blue VF ~3 V plus sink headroom does not fit under 3V3. LEDn is lamp n
# of design/light.md section 1 (0-5: left shoulder low, high, top left, right, right shoulder high, low as the
# rider sees them); OUT 3n+1..3n+3 = its R, G, B.
R(S, "0R", "+3V3", "LED_VCC", grp="ledd")
R(S, "0R", "VSYS", "LED_VSYS", grp="ledd", fp="Resistor_SMD:R_0603_1608Metric")
add(S, "U", "mainboard:LED_DRV18", "18 通道 I2C LED 驱动（未选型）", "mainboard:LED_DRV18_placeholder_QFN24", "",
    {"VCC": "LED_VCC", "GND": "GND", "SCL": "I2C_SCL", "SDA": "I2C_SDA", "EN": "LED_DRV_EN",
     **{f"OUT{i + 1}": f"LED{i // 3}_{'RGB'[i % 3]}" for i in range(18)}}, grp="ledd", key="ledd")
C(S, "1uF", "LED_VCC", grp="ledd", near=("ledd", "VCC", 1.4, None))
C(S, "100nF", "LED_VCC", grp="ledd", near=("ledd", "VCC", 2.4, None))
C(S, "10uF", "LED_VSYS", grp="ledd")
R(S, "100k", "LED_DRV_EN", "GND", grp="ledd")
for i in range(6):
    add(S, "D", "mainboard:LED_RGB_CA", "侧发光 RGB LED（未选型）", "mainboard:LED_RGB_SideView_placeholder", "",
        {"A": "LED_VSYS", **{c: f"LED{i}_{c}" for c in "RGB"}}, grp="leds", key=f"led{i}")
# speaker: class-D amp fed by the SF32 audio DAC (DACP/DACN are dedicated pins), EN = TCA9535 P06. Amp next to the
# DAC pins (指南B: DAC pair < 2 cm); the speaker lines run on B to the contact pads. Amp not chosen (U23, U24): pads
# named after signals; add the gain parts its datasheet asks for. EMI filter footprints on both outputs, 0R fitted.
R(S, "0R", "VSYS", "AMP_VDD", grp="amp", fp="Resistor_SMD:R_0805_2012Metric")
add(S, "U", "mainboard:AMP", "D 类功放（未选型）", "mainboard:AMP_placeholder_DFN8", "",
    {"VDD": "AMP_VDD", "GND": "GND", "INP": "AMP_INP", "INN": "AMP_INN", "OUTP": "AMP_OUTP", "OUTN": "AMP_OUTN",
     "EN": "AMP_EN"}, grp="amp", key="amp")
C(S, "100nF", "AUD_P", "AMP_INP", grp="amp", near=("amp", "INP", 1.4, None))
C(S, "100nF", "AUD_N", "AMP_INN", grp="amp", near=("amp", "INN", 1.4, None))
C(S, "10uF", "AMP_VDD", grp="amp", near=("amp", "VDD", 1.8, None))
C(S, "100nF", "AMP_VDD", grp="amp", near=("amp", "VDD", 1.0, None))
R(S, "100k", "AMP_EN", "GND", grp="amp")
for o, s in (("OUTP", "SPK_P"), ("OUTN", "SPK_N")):
    R(S, "0R", f"AMP_{o}", s, grp="amp", fp="Resistor_SMD:R_0603_1608Metric")  # ferrite bead footprint
    C(S, "DNP", s, dnp=True, grp="amp", lcsc="")
# Spring-contact box speaker pressed onto two ENIG pads on the B side (user 2026-12-01). Pad pattern for Same Sky
# CMS-151125-078S-67 class (15 x 11 x 2.5 mm, spring contacts) until a part with a contact drawing is bought (dfm F16).
add(S, "J", "Connector_Generic:Conn_01x02", "扬声器弹片触点", "mainboard:Speaker_Pads_Spring", "",
    {1: "SPK_P", 2: "SPK_N"}, grp="spk", key="spk")

# ================================================================ test points (dft F9, F12)
# one table: test_gen checks every net here has a test point; they sit at the bottom end beside the debug pads
TEST_NETS = ["VBUS", "VSYS", "BAT", "+3V3", "+3V3_SD", "+3V3_GNSS", "+3V3_ANT", "ANT_VCC", "GNSS_2V8", "LED_A", "LED_K",
             "I2C_SCL", "I2C_SDA", "GNSS_TX_2V8", "GNSS_RX_2V8", "GNSS_PPS", "SD_CLK", "SD_CMD", "PWR_KEY", "QON",
             "LCD_TE", "ANT_M_TXD", "ANT_M_RXD", "ANT_M_RTS", "ANT_nRST", "ANT_SLEEP", "ANT_nSUSPEND", "ANT_SWDIO",
             "ANT_SWDCLK"]
for net in TEST_NETS:
    add("power", "TP", "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm", "", {1: net},
        grp="anttp" if net.startswith("ANT") else "tp")
for g in ("tp", "tp", "anttp"):
    add("power", "TP", "Connector:TestPoint", "GND", "TestPoint:TestPoint_Pad_D1.0mm", "", {1: "GND"}, grp=g)
# assembly: fiducials for the 0.35 mm QFN and the 0.5 mm WLCSP, two NPTH holes for the back-cover locating pins
for i in range(3):
    add("mcu", "FID", "Mechanical:Fiducial", "Fiducial", "Fiducial:Fiducial_1mm_Mask2mm", "", {}, grp="fid",
        key=f"fid{i}")
for i in range(2):
    add("mcu", "H", "Mechanical:MountingHole", "定位孔 1.6", "mainboard:NPTH_1.6mm", "", {}, grp="hole", key=f"hole{i}")

STRAP_REFS = {r for g in STRAPS.values() for o in g.values() for r in o}
DEFAULT = {"BLE 天线": "板载 PCB 天线", "GNSS 天线": "贴片天线", "SD 上拉电源": "+3V3", "电池保护": "电池自带保护"}


def fitted(choice):
    return set().union(*(STRAPS[g][o] for g, o in choice.items()))


for p in PARTS:
    if p["ref"] in STRAP_REFS:
        p["dnp"] = p["ref"] not in fitted(DEFAULT)


def nets():
    """{net: [(ref, pin)]}"""
    out = {}
    for p in PARTS:
        for pin, n in p["nets"].items():
            if n:
                out.setdefault(n, []).append((p["ref"], pin))
    return out


# ---------------------------------------------------------------- symbols
def eff(hide=False, justify=None, size=1.27):
    return (f'(effects (font (size {size} {size}))' + (f' (justify {justify})' if justify else '')
            + (' (hide yes)' if hide else '') + ')')


def pin_sx(x, y, a, name, num):
    return (f'(pin passive line (at {x} {y} {a}) (length 2.54) '
            f'(name "{name}" {eff()}) (number "{num}" {eff()}))')


def ic(name, left, right, ref="U", desc="", w=None):
    """left/right: [(num, pin name)] from the top. All pins passive; ERC checks connectivity only."""
    n = max(len(left), len(right))
    w = w or max(15.24, 2.54 * round((max(len(s) for _, s in left + right) * 1.6 + 6) / 2.54))
    top = round((n - 1) / 2 * 2.54 / 1.27) * 1.27
    body = (f'(rectangle (start {-w / 2} {top + 2.54}) (end {w / 2} {round(top - n * 2.54, 2)}) '
            f'(stroke (width 0.254) (type default)) (fill (type background)))')
    pins = [pin_sx(-w / 2 - 2.54, round(top - i * 2.54, 2), 0, s, num) for i, (num, s) in enumerate(left)]
    pins += [pin_sx(w / 2 + 2.54, round(top - i * 2.54, 2), 180, s, num) for i, (num, s) in enumerate(right)]
    props = "".join(f'(property "{k}" "{v}" (at 0 {top + 5.08} 0) {eff(hide=k != "Reference")})'
                    for k, v in [("Reference", ref), ("Value", name), ("Footprint", ""), ("Datasheet", ""),
                                 ("Description", desc)])
    return (f'(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes) {props} '
            f'(symbol "{name}_0_1" {body}) (symbol "{name}_1_1" {" ".join(pins)}))')


def mcu_sym():
    left = [(PA_PIN[i], f"PA{i:02d}") for i in range(0, 23)]
    right = [(PA_PIN[i], f"PA{i:02d}") for i in range(23, 45)]
    pwr = sorted(MCU_PWR.items())
    left += [(p, s) for p, (s, _) in pwr[:12]]
    right += [(p, s) for p, (s, _) in pwr[12:]]
    return ic("SF32LB52J", left, right, desc="SF32LB52JUD6 QFN68L 7x7 0.35 mm, 16 MB PSRAM")


L_ = lambda *a: list(a)
CUSTOM = {
    "SF32LB52J": mcu_sym(),
    "USB_C_16P": ic("USB_C_16P", L_(("A4", "VBUS"), ("A9", "VBUS"), ("B4", "VBUS"), ("B9", "VBUS"), ("A5", "CC1"),
                                    ("B5", "CC2"), ("A6", "DP1"), ("B6", "DP2"), ("A7", "DM1"), ("B7", "DM2"),
                                    ("A8", "SBU1"), ("B8", "SBU2")),
                    L_(("A1", "GND"), ("A12", "GND"), ("B1", "GND"), ("B12", "GND"), ("S1", "SHIELD")), "J",
                    "USB-C 16P receptacle"),
    "USBLC6-2SC6": ic("USBLC6-2SC6", L_((1, "IO1"), (3, "IO2"), (2, "GND")), L_((6, "IO1"), (4, "IO2"), (5, "VBUS"))),
    "BQ25622E": ic("BQ25622E", L_((18, "VBUS"), (17, "PMID"), (4, "ILIM"), (5, "TS_BIAS"), (6, "TS"), (7, "QON"),
                                  (14, "CE"), (13, "SCL"), (12, "SDA"), (15, "GND")),
                   L_((16, "SW"), (1, "BTST"), (2, "REGN"), (9, "SYS"), (8, "BAT"), (11, "INT"), (10, "STAT"),
                      (3, "PG"))),
    "DW01A": ic("DW01A", L_((5, "VCC"), (2, "CS"), (4, "TD"), (6, "GND")), L_((1, "OD"), (3, "OC"))),
    "FS8205A": ic("FS8205A", L_((1, "S1"), (6, "G1"), (2, "D"), (5, "D")), L_((3, "S2"), (4, "G2")), "Q"),
    "BQ27220": ic("BQ27220", L_(("C3", "BAT"), ("C1", "SRP"), ("C2", "SRN"), ("B1", "BIN"), ("B2", "VSS")),
                  L_(("B3", "VDD"), ("A3", "SCL"), ("A2", "SDA"), ("A1", "GPOUT"))),
    "TPS63802": ic("TPS63802", L_((10, "VIN"), (1, "EN"), (2, "MODE"), (3, "AGND"), (8, "GND")),
                   L_((9, "L1"), (7, "L2"), (6, "VOUT"), (4, "FB"), (5, "PG"))),
    "SY6280": ic("SY6280", L_((5, "IN"), (4, "EN"), (2, "GND")), L_((1, "OUT"), (3, "ISET"))),
    "TPS22917": ic("TPS22917", L_((1, "VIN"), (3, "ON"), (2, "GND")), L_((6, "VOUT"), (5, "QOD"), (4, "CT"))),
    "SD_NAND": ic("SD_NAND", L_((4, "VCC"), (5, "CLK"), (3, "CMD"), (6, "VSS")),
                  L_((7, "DAT0"), (8, "DAT1"), (1, "DAT2"), (2, "DAT3")), desc="SD NAND LGA-8, microSD pin order, 待核"),
    "LC29H": ic("LC29H", L_((23, "VCC"), (22, "V_BCKP"), (7, "VDD_EXT"), (9, "VDD_RF"), (11, "RF_IN"), (14, "ANT_ON"),
                            (10, "GND"), (12, "GND"), (13, "GND"), (24, "GND")),
                L_((20, "TXD1"), (21, "RXD1"), (3, "1PPS"), (8, "RESET_N"), (1, "WAKEUP"), (5, "D_SEL1"), (6, "D_SEL2"),
                   (15, "TXD2"), (16, "RXD2"), (18, "I2C_SDA"), (19, "I2C_SCL"), (2, "RSVD"), (4, "RSVD"), (17, "RSVD")),
                desc="Quectel LC29H(AA), pinout per HW design V1.3"),
    "SN74LVC1T45": ic("SN74LVC1T45", L_((1, "VCCA"), (3, "A"), (5, "DIR"), (2, "GND")), L_((6, "VCCB"), (4, "B"))),
    "LSM6DSV16X": ic("LSM6DSV16X", L_((8, "VDD"), (5, "VDDIO"), (12, "CS"), (1, "SDO/SA0"), (2, "SDX"), (3, "SCX"),
                                      (6, "GND"), (7, "GND")),
                     L_((13, "SCL"), (14, "SDA"), (4, "INT1"), (9, "INT2"), (10, "OCS_AUX"), (11, "SDO_AUX"))),
    "BMP581": ic("BMP581", L_((10, "VDD"), (1, "VDDIO"), (6, "CSB"), (5, "SDO"), (3, "VSS"), (8, "VSS"), (9, "VSS")),
                 L_((2, "SCK"), (4, "SDI"), (7, "INT"))),
    "MMC5603NJ": ic("MMC5603NJ", L_(("B1", "VDD"), ("A1", "VSA")), L_(("A2", "SCL"), ("B2", "SDA"))),
    "TPS61169": ic("TPS61169", L_((5, "VIN"), (4, "CTRL"), (2, "GND")), L_((1, "SW"), (3, "FB"))),
    "KD028_45P": ic("KD028_45P", [(str(p), f"{s} 待核") for p, (s, _) in sorted(PANEL.items())] + [("MP", "MP")], [],
                    "J", "KD028QVRMD073 45P 0.3 mm FPC, pinout 待核"),
    "TCA9535": ic("TCA9535", L_((24, "VCC"), (22, "SCL"), (23, "SDA"), (21, "A0"), (2, "A1"), (3, "A2"), (1, "INT"),
                                (12, "GND")), [(TCA_PIN[n], n) for n in sorted(TCA_PIN) if n[0] == "P"],
                  desc="TI TCA9535PWR TSSOP-24, pins per SCPS201F"),
    "D52M": ic("D52M", [(n, n) for n in ("VCC", "GND", "PORTSEL", "BR3", "BR2", "BR1", "SWDIO", "SWDCLK")],
               [(n, n) for n in ("RXD0", "TXD0", "RTS", "nRST", "SLEEP", "nSUSPEND")],
               desc="Garmin D52M ANT network processor, pads named by signal (U22)"),
    "ALS": ic("ALS", [(n, n) for n in ("VDD", "GND", "NC")], [(n, n) for n in ("SCL", "SDA", "INT")],
              desc="ambient light sensor, model not chosen"),
    "LED_DRV18": ic("LED_DRV18", [(n, n) for n in ("VCC", "GND", "SCL", "SDA", "EN")],
                    [(f"OUT{i}", f"OUT{i}") for i in range(1, 19)], desc="18-channel I2C LED driver, model not chosen"),
    "LED_RGB_CA": ic("LED_RGB_CA", L_(("A", "A")), [(n, n) for n in "RGB"], "D", "RGB LED, common anode"),
    "AMP": ic("AMP", [(n, n) for n in ("VDD", "INP", "INN", "EN", "GND")], [(n, n) for n in ("OUTP", "OUTN")],
              desc="mono class-D amplifier, differential in, model not chosen"),
    "SAW_GNSS": ic("SAW_GNSS", L_(("IN", "IN"), ("GND", "GND")), L_(("OUT", "OUT")), desc="GNSS SAW filter L1+L5"),
    "Antenna_Feed": ic("Antenna_Feed", L_((1, "FEED")), [], "AE", "GNSS patch, single feed pin"),
    "Antenna_Feed_GND": ic("Antenna_Feed_GND", L_((1, "FEED"), (2, "GND")), [], "AE", "PCB inverted-F antenna"),
}


def lib_block(lib, name):
    text = open(os.path.join(KICAD, "symbols", lib + ".kicad_sym"), encoding="utf-8").read()
    i = text.index(f'\t(symbol "{name}"\n') + 1
    d = 0
    for j in range(i, len(text)):
        d += {"(": 1, ")": -1}.get(text[j], 0)
        if d == 0:
            return text[i:j + 1].strip()


def symdef(lib_id):
    lib, name = lib_id.split(":")
    blk = CUSTOM[name] if lib == NAME else lib_block(lib, name)
    return blk, blk.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


PIN_RE = re.compile(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\).*?\(number "([^"]*)"', re.S)
_pins = {}


def pins_of(lib_id):
    if lib_id not in _pins:
        _pins[lib_id] = {m[3]: (float(m[0]), float(m[1]), int(float(m[2]))) for m in PIN_RE.findall(symdef(lib_id)[0])}
    return _pins[lib_id]


# ---------------------------------------------------------------- schematic
def g(v):
    return round(round(v / 1.27) * 1.27, 2)


OUT = {0: (-1, 0, 180), 180: (1, 0, 0), 90: (0, 1, 270), 270: (0, -1, 90)}  # pin angle -> outward dx, dy, label angle
POWER = ("GND", "+3V3")


def rot(px, py, a, r):
    """Symbol-space pin (y up) rotated r degrees CCW -> sheet offset (y down) and new pin angle."""
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[r]
    return round(px * c - py * s, 2), round(-(px * s + py * c), 2), (a + r) % 360


def schematic():
    root = uid("root")
    pwr = [0]
    files = {}
    for si, (sheet, title) in enumerate(SHEETS):
        sid = uid("sheet", sheet)
        out, used = [], set()

        def inst(lib_id, ref, val, x, y, r=0, fp="", lcsc="", dnp=False, power=False):
            used.add(lib_id)
            lx, ly = (x + 2.54, y - 1.27) if not power else (x, y)
            props = [("Reference", ref, (lx, ly), power), ("Value", val, (lx, ly + 2.54), power and val != "GND"),
                     ("Footprint", fp, (x, y), True), ("Datasheet", "", (x, y), True), ("Description", "", (x, y), True)]
            if lcsc:
                props.append(("LCSC", lcsc, (x, y), True))
            p = "".join(f'(property "{k}" "{v}" (at {px} {py} 0) {eff(h, "left")})' for k, v, (px, py), h in props)
            pins = "".join(f'(pin "{n}" (uuid "{uid("pin", ref, n)}"))' for n in pins_of(lib_id))
            bom = not power and not fp.startswith(NOBOM)
            out.append(f'(symbol (lib_id "{lib_id}") (at {x} {y} {r}) (unit 1) (exclude_from_sim no) '
                       f'(in_bom {"yes" if bom else "no"}) (on_board {"no" if power else "yes"}) '
                       f'(dnp {"yes" if dnp else "no"}) (uuid "{uid("sym", ref)}") {p} {pins} '
                       f'(instances (project "{NAME}" (path "/{root}/{sid}" (reference "{ref}") (unit 1)))))')

        def hook(x, y, a, net):
            if net is None:
                out.append(f'(no_connect (at {x} {y}) (uuid "{uid("nc", sheet, x, y)}"))')
                return
            dx, dy, la = OUT[a]
            ex, ey = round(x + dx * 2.54, 2), round(y + dy * 2.54, 2)
            out.append(f'(wire (pts (xy {x} {y}) (xy {ex} {ey})) (stroke (width 0) (type default)) '
                       f'(uuid "{uid("w", sheet, x, y)}"))')
            if net in POWER:
                pwr[0] += 1
                r = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[(dx, dy)]
                if net == "+3V3":
                    r = (r + 180) % 360
                inst(f"power:{net}", f"#PWR{pwr[0]:03d}", net, ex, ey, r, power=True)
            else:
                j = {0: "left", 180: "right", 90: "left", 270: "right"}[la]
                out.append(f'(global_label "{net}" (shape passive) (at {ex} {ey} {la}) (fields_autoplaced yes) '
                           f'{eff(justify=j)} (uuid "{uid("gl", sheet, x, y)}") '
                           f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ex} {ey} 0) {eff(hide=True)}))')

        # flow layout: two-pin parts lie horizontal, ICs upright; cells sized by pins and label lengths
        x0, y, x, row_h, W = 25.4, 38.1, 25.4, 0, 560
        for p in [q for q in PARTS if q["sheet"] == sheet]:
            pins = pins_of(p["sym"])
            r = 90 if len(pins) == 2 and p["sym"].startswith(("Device:", "Switch:")) else 0
            lab = max([len(n or "") for n in p["nets"].values()] + [3]) * 1.3 + 6
            pos = [rot(px, py, a, r) for px, py, a in pins.values()]
            xs, ys = [q[0] for q in pos] or [0], [q[1] for q in pos] or [0]  # fiducials and holes have no pins
            left = -min(xs) + (lab if any(q[2] == 0 for q in pos) else 4)
            right = max(xs) + (lab if any(q[2] == 180 for q in pos) else 4) + 12
            top = -min(ys) + (lab if any(q[2] == 270 for q in pos) else 6)
            bot = max(ys) + (lab if any(q[2] == 90 for q in pos) else 6)
            if x + left + right > W:
                x, y, row_h = x0, y + row_h, 0
            sx, sy = g(x + left), g(y + top)
            inst(p["sym"], p["ref"], p["val"], sx, sy, r, p["fp"], p["lcsc"], p["dnp"])
            for num, (px, py, a) in pins.items():
                ox, oy, na = rot(px, py, a, r)
                hook(round(sx + ox, 2), round(sy + oy, 2), na, p["nets"][num])
            x += left + right
            row_h = max(row_h, top + bot + 4)

        if sheet == "power":
            for i, net in enumerate(POWER):
                pwr[0] += 1
                fx = g(400 + 25 * i)
                inst(f"power:{net}", f"#PWR{pwr[0]:03d}", net, fx, g(20), 0, power=True)
                inst("power:PWR_FLAG", f"#FLG{i + 1:02d}", "PWR_FLAG", fx, g(20), 180 if net == "GND" else 0, power=True)
        for i, t in enumerate(NOTES.get(sheet, [])):
            out.append(f'(text "{t}" (exclude_from_sim no) (at 25.4 {g(395 - 25 * i)} 0) {eff(justify="left bottom")} '
                       f'(uuid "{uid("t", sheet, i)}"))')
        libs = " ".join(symdef(l)[1] for l in sorted(used))
        tb = (f'(title_block (title "openride v0.2 主板：{title}") (date "2026-12-01") (rev "0.2") '
              f'(comment 1 "docs/PROTOTYPE.md §12；标「待核」的脚序和封装核实前不要下单"))')
        files[sheet] = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") '
                        f'(uuid "{uid("file", sheet)}") (paper "A2") {tb} (lib_symbols {libs}) {" ".join(out)} '
                        f'(embedded_fonts no))')
    # root: one sheet block per page
    blocks = []
    for i, (sheet, title) in enumerate(SHEETS):
        x, y = 30 + (i % 3) * 70, 40 + (i // 3) * 45
        blocks.append(
            f'(sheet (at {x} {y}) (size 50 25) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
            f'(fields_autoplaced yes) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) '
            f'(uuid "{uid("sheet", sheet)}") '
            f'(property "Sheetname" "{title}" (at {x} {y - 0.71} 0) {eff(justify="left bottom")}) '
            f'(property "Sheetfile" "{sheet}.kicad_sch" (at {x} {y + 25.6} 0) {eff(justify="left top")}) '
            f'(instances (project "{NAME}" (path "/{root}" (page "{i + 2}")))))')
    note = "\\n".join(ROOT_NOTE)
    blocks.append(f'(text "{note}" (exclude_from_sim no) (at 30 180 0) {eff(justify="left bottom")} '
                  f'(uuid "{uid("t", "root")}"))')
    tb = ('(title_block (title "openride v0.2 主板") (date "2026-12-01") (rev "0.2") '
          '(comment 1 "SF32LB52J + SD NAND + LC29H(AA) + D52M；docs/PROTOTYPE.md §12"))')
    files[NAME] = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{root}") '
                   f'(paper "A3") {tb} (lib_symbols) {" ".join(blocks)} '
                   f'(sheet_instances (path "/" (page "1"))) (embedded_fonts no))')
    for f, text in files.items():
        open(os.path.join(HERE, f + ".kicad_sch"), "w", encoding="utf-8").write(text)
    lib = "(kicad_symbol_lib (version 20241209) (generator \"gen.py\") " + " ".join(CUSTOM.values()) + ")"
    open(os.path.join(HERE, NAME + ".kicad_sym"), "w", encoding="utf-8").write(lib)
    libs = [(NAME, "${KIPRJMOD}/" + NAME + ".kicad_sym")] + [
        (l, "${KICAD9_SYMBOL_DIR}/" + l + ".kicad_sym")
        for l in ("Device", "Connector", "Connector_Generic", "Switch", "Transistor_FET", "Mechanical", "power")]
    open(os.path.join(HERE, "sym-lib-table"), "w").write("(sym_lib_table (version 7)\n" + "".join(
        f'  (lib (name "{n}")(type "KiCad")(uri "{u}")(options "")(descr ""))\n' for n, u in libs) + ")\n")
    open(os.path.join(HERE, "fp-lib-table"), "w").write(
        f'(fp_lib_table (version 7)\n  (lib (name "{NAME}")(type "KiCad")(uri "${{KIPRJMOD}}/{NAME}.pretty")'
        f'(options "")(descr ""))\n)\n')


def strap_note(group):
    opts = "；".join(f"{o}：贴 {' '.join(sorted(r, key=lambda x: int(x[1:]))) or '（无）'}"
                     for o, r in STRAPS[group].items())
    return f"{group}（0R 选一，默认 {DEFAULT[group]}）：{opts}"


NOTES = {
    "power": ["调试口 RST 接 USB 转串口的 RTS#：低电平经 B5819W 把 TPS63802 的 EN 拉到 1 V 以下，3V3 断电；"
              "高电平或不接时照常供电。和思澈 Nano 开发板同极性。调试板的 3V3 不要接到排针 1 脚，否则断不了电。",
              "电源键：按下拉低 QON（退出 ship 模式）并经 P-MOS 让 PA34 读高。上拉用 1 MΩ：ship 模式下 3V3 为 0，"
              "QON 内部 250 kΩ 上拉经二极管和这颗电阻分压，1 MΩ 时 QON 约 4 V，高于 VIH 1.3 V。",
              "电池三种接法：2 针电池 + 2 针 NTC 引线（默认），或 3 针带 NTC 电池（默认不贴）。电池自带保护板时"
              "DW01A/FS8205A 不贴，BATN 经 0R 接地（0R 和保护芯片二选一）。电量计 SRP、SRN、BAT 经网络短接件开尔文取样。",
              "C 编号下单前在嘉立创逐一核对；XUNPU 座暂用 HRO TYPE-C-31-M-12 封装占位，待按 XUNPU 规格书改。"],
    "mcu": ["BLE 天线图形暂用 TI SWRA117D 倒 F 天线占位，拿到思澈参考设计包后照抄（PROTOTYPE U8）。π 形匹配值待调。",
            "HW_ID：1M 上拉 + 下拉 R，v0.2 下拉 220k（0.60 V），档位表见 PROTOTYPE 12.3 节。晶振负载电容默认不贴。",
            "DACP/DACN 是音频专用脚，接光边与扬声器页的功放。PA05 = K5，PA20/PA28/PA29 = ANT 串口（PROTOTYPE 3.1）。"],
    "storage": ["SD NAND 型号未选，脚序按 microSD 顺序、LGA-8 6×8 mm 封装占位，选型后核对。",
                "PA13/PA15 上拉的电源二选一：+3V3 保证 SD NAND 断电时启动脚仍为高，但会经 IO 给断电的 SD NAND "
                "反灌；+3V3_SD 没有反灌，前提是启动 ROM 先拉高 PA21 再读 PA13（U14）。"],
    "gnss": ["LC29H 脚序按移远硬件设计手册 V1.3 图 4、表 6 核过；焊盘尺寸仍取第三方封装，待核（U2）。"
             "WAKEUP、D_SEL1/2 内部下拉，悬空 = UART1。RESET_N 内部上拉到 V_BCKP，不许外加上拉。",
             "电平：收、发、1PPS 三路都经 SN74LVC1T45（LC29H 的 VOH 最小 2.1 V，低于 SF32 的 VIH 2.31 V；"
             "输入最高 3.08 V）。B 侧电源取 LC29H 的 VDD_EXT（2.8 V），GNSS 断电时两侧高阻。",
             "使能和 RESET_N 接 TCA9535 P00、P01（ANT+ 与扩展口页）。贴片天线 18×18 未选型，馈针位置占位（U18、U23）。",
             "天线 → SAW（B39162B8389P810，贴）→ π 形匹配 → RF_IN，10 mm 内；SAW 旁 0R 旁路不贴，只做对比实测。"],
    "ui": ["屏 45P 脚序按 ST7789 通用定义，全部待核（U1）。固定 8080 8 位：IM0–IM2、SDA 接地，RDX 接 VDDI，"
           "不再留 SPI 的 0R（PA05 给了 K5）。背光 6 串 19.2 V，11 Ω 设 17.1–20.0 mA（不超过屏的 20 mA）。",
           "5 个键都是板边侧按开关（型号待选，封装暂用 EVQP7C）。K5 接 PA05，不是唤醒脚。每个键在开关旁有 TVS，经 1 kΩ 接主控。",
           "屏排线从屏下沿翻到背面后向 x 150 一侧伸出，绕过板边插 J8（J8 开口朝板边，第 1 脚在靠屏下沿一端）。尾长按背面照估 16 mm，待规格书。"],
    "ant": ["TCA9535 只当输出，INT 不接。上电全是输入：使能脚靠 100k 下拉保持关，两个复位脚只输出低或设成输入（「全关」逐口定，见 PROTOTYPE 3.2 节）。"
            "TCA9535 没有内部上拉，空着的 P10–P17 各经 10k 接地（TI SCPS201F 表 4-1 注 1）。",
            "D52M 封装和禁布区没拿到（U22），焊盘按信号名占位。BR3/BR2/BR1 = 1/0/0 选 115200，PORTSEL 接地选异步串口。"
            "BR3 和上拉都接 3V3_ANT，模组断电时不反灌。SLEEP、nSUSPEND 的默认电平待查，上下拉都留位不贴。"],
    "light": ["LED 驱动、RGB LED、功放、环境光传感器都没选型（U23），焊盘按信号名占位，选型后换成实际封装和外围。",
              "LED 共阳接 VSYS，驱动芯片吸电流。LED0–5 即 design/light.md 的灯珠 0–5，从骑手看依次是左肩下、左肩上、顶左、顶右、右肩上、右肩下。",
              "功放输入经 100 nF 隔直接 DACP/DACN，增益电阻按选定型号补（U24）。扬声器装在内壳上，经两个弹片触点接板。"],
}
ROOT_NOTE = ["openride v0.2 主板（芯片直贴）。设计说明和待核项见 docs/PROTOTYPE.md §12。",
             "所有芯片脚设为 passive：ERC 只查连通性（每个脚都接了网络或标了不接）。"]


# ---------------------------------------------------------------- footprints we draw ourselves
def footprints():
    """Write mainboard.pretty from pad tables (dimensions from the cited land patterns)."""
    import pcbnew as P
    P.KIID.SeedGenerator(1)  # same uuids every run, so regenerating leaves git clean
    lib = os.path.join(HERE, NAME + ".pretty")
    os.makedirs(lib, exist_ok=True)
    io = P.PCB_IO_MGR.PluginFind(P.PCB_IO_MGR.KICAD_SEXP)

    def fp(name, descr, pads, body, smd_layer=P.F_Cu, tht=False):
        f = P.FOOTPRINT(None)
        f.SetFPID(P.LIB_ID(NAME, name))
        f.SetLibDescription(descr)
        f.SetAttributes(P.FP_SMD if not tht else P.FP_THROUGH_HOLE)
        for num, x, y, w, h, shape in pads:
            pad = P.PAD(f)
            pad.SetNumber(str(num))
            pad.SetPosition(P.VECTOR2I_MM(x, y))
            pad.SetSize(P.VECTOR2I_MM(w, h))
            if shape == "tht":
                pad.SetAttribute(P.PAD_ATTRIB_PTH)
                pad.SetShape(P.PAD_SHAPE_CIRCLE)
                pad.SetDrillSize(P.VECTOR2I_MM(1.3, 1.3))
                pad.SetLayerSet(P.PAD.PTHMask())
            elif shape == "npth":
                pad.SetAttribute(P.PAD_ATTRIB_NPTH)
                pad.SetShape(P.PAD_SHAPE_CIRCLE)
                pad.SetDrillSize(P.VECTOR2I_MM(w, h))
                pad.SetLayerSet(P.PAD.UnplatedHoleMask())
            else:
                pad.SetAttribute(P.PAD_ATTRIB_SMD)
                pad.SetShape(P.PAD_SHAPE_ROUNDRECT if shape == "rr" else P.PAD_SHAPE_OVAL)
                if shape == "rr":
                    pad.SetRoundRectRadiusRatio(0.25)
                pad.SetLayerSet(P.PAD.SMDMask())
            f.Add(pad)
        bw, bh = body
        px0 = min([-bw / 2] + [x - w / 2 for _, x, y, w, h, _ in pads])  # courtyard: body and pads
        px1 = max([bw / 2] + [x + w / 2 for _, x, y, w, h, _ in pads])
        py0 = min([-bh / 2] + [y - h / 2 for _, x, y, w, h, _ in pads])
        py1 = max([bh / 2] + [y + h / 2 for _, x, y, w, h, _ in pads])
        for layer, (x0, y0, x1, y1, m) in ((P.F_Fab, (-bw / 2, -bh / 2, bw / 2, bh / 2, 0)),
                                           (P.F_CrtYd, (px0, py0, px1, py1, 0.25))):
            r = P.PCB_SHAPE(f, P.SHAPE_T_RECT)
            r.SetStart(P.VECTOR2I_MM(x0 - m, y0 - m))
            r.SetEnd(P.VECTOR2I_MM(x1 + m, y1 + m))
            r.SetLayer(layer)
            r.SetWidth(P.FromMM(0.05 if layer == P.F_CrtYd else 0.1))
            f.Add(r)
        c = P.PCB_SHAPE(f, P.SHAPE_T_CIRCLE)  # pin 1 mark, outside pad 1
        _, x1, y1, w1, h1, _ = pads[0]
        cx, cy = (min(x1 - w1 / 2, -bw / 2) - 0.5, y1) if x1 < 0 else (x1, min(y1 - h1 / 2, -bh / 2) - 0.5)
        c.SetCenter(P.VECTOR2I_MM(cx, cy))
        c.SetEnd(P.VECTOR2I_MM(cx + 0.1, cy))
        c.SetLayer(P.F_SilkS)
        c.SetWidth(P.FromMM(0.15))
        f.Add(c)
        f.Reference().SetLayer(P.F_SilkS)
        f.Reference().SetPosition(P.VECTOR2I_MM(0, -bh / 2 - 1))
        f.Value().SetLayer(P.F_Fab)
        f.Value().SetPosition(P.VECTOR2I_MM(0, bh / 2 + 1))
        io.FootprintSave(lib, f)

    # LC29H LCC-24, 2.5 x 0.8 oval pads, 1.1 mm pitch, gap between 7 and 8 (Quectel footprint V1.4 as cited)
    ys = [-7, -5.9, -4.8, -3.7, -2.6, -1.5, -0.4, 2.6, 3.7, 4.8, 5.9, 7]
    fp("Quectel_LC29H_LCC-24", "Quectel LC29H LCC-24 12.2x16.0 mm, 待核",
       [(i + 1, -6.1, y, 2.5, 0.8, "oval") for i, y in enumerate(ys)]
       + [(24 - i, 6.1, y, 2.5, 0.8, "oval") for i, y in enumerate(ys)], (12.2, 16.0))
    # TI DLA0010A VSON-HR (TPS63802), TI land pattern 4223750/D
    fp("TI_DLA0010A_VSON-HR-10", "TI DLA0010A VSON-HR-10 2x3 mm",
       [(i + 1, -0.85, -1 + 0.5 * i, 0.6, 0.25, "rr") for i in range(5)]
       + [(10, 0.8, -1, 0.9, 0.25, "rr"), (9, 0.8, -0.5, 0.9, 0.25, "rr"), (8, 0.6, 0, 1.3, 0.25, "rr"),
          (7, 0.8, 0.5, 0.9, 0.25, "rr"), (6, 0.8, 1, 0.9, 0.25, "rr")], (2.0, 3.0))
    # TI RYK0018A WQFN-HR (BQ25622E), TI land pattern; corner pins are L-shaped (two pads, same number)
    fp("TI_RYK0018A_WQFN-HR-18", "TI RYK0018A WQFN-HR-18 2.5x3 mm",
       [(1, -1.3125, -0.85, 0.775, 0.2, "rr"), (1, -1.025, -1.1, 0.2, 0.7, "rr"),
        (2, -1.3875, -0.393, 0.625, 0.2, "rr"), (3, -1.3875, 0.007, 0.625, 0.2, "rr"),
        (4, -1.3875, 0.407, 0.625, 0.2, "rr"), (5, -1.3125, 0.85, 0.775, 0.2, "rr"), (5, -1.025, 1.1, 0.2, 0.7, "rr"),
        (6, -0.625, 1.15, 0.2, 0.6, "rr"), (7, -0.225, 1.15, 0.2, 0.6, "rr"), (8, 0.175, 0.95, 0.2, 1.0, "rr"),
        (9, 0.575, 0.95, 0.2, 1.0, "rr"), (10, 0.975, 1.1, 0.2, 0.7, "rr"), (10, 1.2875, 0.85, 0.825, 0.2, "rr"),
        (11, 1.4, 0.407, 0.6, 0.2, "rr"), (12, 1.4, 0.007, 0.6, 0.2, "rr"), (13, 1.4, -0.393, 0.6, 0.2, "rr"),
        (14, 0.975, -1.1, 0.2, 0.7, "rr"), (14, 1.2875, -0.85, 0.825, 0.2, "rr"), (15, 0.575, -0.95, 0.2, 1.0, "rr"),
        (16, 0.175, -0.95, 0.2, 1.0, "rr"), (17, -0.225, -0.95, 0.2, 1.0, "rr"), (18, -0.625, -1.141, 0.2, 0.6, "rr")],
       (3.0, 2.5))
    # SD NAND LGA-8 6x8 mm placeholder (model not chosen): 1-4 left top-down, 5-8 right bottom-up
    fp("SD_NAND_LGA-8_6x8mm", "SD NAND LGA-8 6x8 mm placeholder, 待核",
       [(i + 1, -2.6, -1.905 + 1.27 * i, 1.4, 0.8, "rr") for i in range(4)]
       + [(8 - i, 2.6, -1.905 + 1.27 * i, 1.4, 0.8, "rr") for i in range(4)], (6.0, 8.0))
    # MMC5603NJ WLP 0.8 x 0.8, 4 bumps 0.4 mm pitch (only pads, not fitted)
    fp("WLP-4_0.8x0.8mm_P0.4mm", "MEMSIC MMC5603NJ WLP-4",
       [("A1", -0.2, -0.2, 0.22, 0.22, "rr"), ("A2", 0.2, -0.2, 0.22, 0.22, "rr"),
        ("B1", -0.2, 0.2, 0.22, 0.22, "rr"), ("B2", 0.2, 0.2, 0.22, 0.22, "rr")], (0.8, 0.8))
    # Placeholders below: model not chosen or land pattern not in hand (PROTOTYPE U22, U23). Pads are named after
    # the signals so nothing pretends to know a pin number; replace with the real pattern before ordering.
    fp("GNSS_Patch_18x18", "dual-band ceramic patch 18x18 mm, model not chosen, feed pin position 待核",
       [(1, 0, -3.2, 2.2, 2.2, "tht")], (18.0, 18.0), tht=True)
    def side(names, at, start, pitch, w, h, row=False):
        """a column of pads at x = at (or a row at y = at), from start in steps of pitch"""
        return [(n, start + i * pitch, at, w, h, "rr") if row else (n, at, start + i * pitch, w, h, "rr")
                for i, n in enumerate(names)]
    fp("Garmin_D52M_placeholder", "Garmin D52M 14.0x9.8 mm, antenna at +x end, pads 待核 (U22)",
       side(("VCC", "GND", "RXD0", "TXD0", "RTS", "nRST", "SLEEP"), -4.4, -6.2, 1.1, 0.6, 1.0, True)
       + side(("nSUSPEND", "PORTSEL", "BR3", "BR2", "BR1", "SWDIO", "SWDCLK"), 4.4, -6.2, 1.1, 0.6, 1.0, True)
       + [("GND", -6.4, 0, 0.6, 1.0, "rr")], (14.0, 9.8))
    fp("LED_DRV18_placeholder_QFN24", "18-channel I2C LED driver QFN-24 4x4 placeholder, pads 待核",
       side([f"OUT{i}" for i in range(1, 7)], -1.95, -1.25, 0.5, 0.7, 0.25)
       + side([f"OUT{i}" for i in range(7, 13)], 1.95, -1.25, 0.5, 0.25, 0.7, True)
       + side([f"OUT{i}" for i in range(13, 19)], 1.95, -1.25, 0.5, 0.7, 0.25)
       + side(("VCC", "SDA", "SCL", "EN", "GND"), -1.95, -1.0, 0.5, 0.25, 0.7, True)
       + [("GND", 0, 0, 2.4, 2.4, "rr")], (4.0, 4.0))
    fp("AMP_placeholder_DFN8", "class-D amplifier DFN-8 3x3 placeholder, pads 待核",
       side(("EN", "INP", "INN", "GND"), -1.45, -0.975, 0.65, 0.8, 0.35)
       + side(("OUTN", "GND", "VDD", "OUTP"), 1.45, -0.975, 0.65, 0.8, 0.35) + [("GND", 0, 0, 1.4, 2.2, "rr")],
       (3.0, 3.0))
    fp("ALS_placeholder_2x2", "ambient light sensor 2x2 mm 6-pad placeholder, pads 待核",
       side(("VDD", "NC", "GND"), -0.75, -0.65, 0.65, 0.6, 0.35) + side(("SDA", "INT", "SCL"), 0.75, -0.65, 0.65, 0.6, 0.35),
       (2.0, 2.0))
    fp("LED_RGB_SideView_placeholder", "side-view RGB LED 3.0x1.5 mm placeholder, light exits at -y, pads 待核",
       side(("R", "A", "G", "B"), 0.45, -1.05, 0.7, 0.45, 0.8, True), (3.0, 1.5))
    # spring-contact box speaker (Same Sky CMS-151125-078S-67 class): contact spacing and size 待核 until the
    # drawing; ENIG pads 0.5 mm larger than the contact each side (dfm F16)
    fp("Speaker_Pads_Spring", "two ENIG pads for a spring-contact speaker, positions 待核",
       [(1, -3.0, 0, 2.5, 3.0, "rr"), (2, 3.0, 0, 2.5, 3.0, "rr")], (8.5, 3.0))
    # GNSS SAW filter (L1 + L5, B39162B8389P810 class): package drawing not in hand, pads named by signal
    fp("SAW_GNSS_placeholder_1.4x1.1", "GNSS SAW filter 1.4 x 1.1 mm placeholder, pads 待核",
       [("IN", -0.5, 0, 0.35, 0.5, "rr"), ("OUT", 0.5, 0, 0.35, 0.5, "rr"), ("GND", 0, 0, 0.3, 0.9, "rr")], (1.4, 1.1))
    # locating hole for a back-cover pin (dft F5): plain drilled hole, no copper
    fp("NPTH_1.6mm", "1.6 mm unplated locating hole", [("", 0, 0, 1.6, 1.6, "npth")], (2.2, 2.2))


# ---------------------------------------------------------------- pcb
def read_netlist(path):
    """{net: [(ref, pin)]} from a KiCad s-expression netlist, in file order."""
    return {re.search(r'\(name "([^"]*)"', seg)[1]: re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', seg)
            for seg in open(path, encoding="utf-8").read().split("(net (code")[1:]}


BOARD = (99.75, 100, 50.5, 103.2)  # x, y, w, h (mm): as wide as the 50.5 mm panel (DESIGN), forehead 22 +
SCREEN = (99.75, 122, 150.25, 191.7)  # panel 69.7 + bottom 11.5. KD028 module on the B side (outline drawing)
# Front view (screen side, B) is the mirror of this F-side view: board x 150.25 is the rider's left.
OUTLINE = [(112, 100), (138, 100), (150.25, 112.25), (150.25, 203.2), (99.75, 203.2), (99.75, 112.25)]
# The panel FPC leaves the module's bottom edge, lies folded on its back and runs out past the x 150.25 edge
# (outline drawing, back photo: tail ~16 mm beyond the module, 14.3 mm wide, pin 1 at the bottom). It wraps round
# that board edge onto the F side and plugs into J8, which faces the edge. FPC_TAIL is read off the photo (待核):
# J8 sits so that a tail 15.5-17 mm long reaches it (a longer one bows inside the bend).
FPC_TAIL, FPC_W, FPC_BEND_R = 16.0, 14.3, 1.5
J8 = (140.5, SCREEN[3] - FPC_W / 2)  # pin 1 end toward the panel's bottom edge
KEEPOUT = {"BLE 天线净空": (99.75, 196.85, 118.2, 203.2), "D52M 天线净空（尺寸待核 U22）": (143.5, 190.5, 150.25, 203.2)}
# F-side strip the folded FPC lies on: no parts (tracks may pass under it)
FPC_KEEPOUT = ("屏排线（F 面，不放器件）", (J8[0] + 2.7, SCREEN[3] - FPC_W - 0.3, 150.25, SCREEN[3] + 0.3))
# back-cover posts press the F face here (enclosure params POSTS, front frame -> board); two get locating pins
POSTS = [(141.5, 108.6), (108.5, 108.6), (132, 201.1), (120, 201.1)]
# Board stack-up: JLCPCB 4-layer 1.2 mm with 7628 prepreg between L1 and L2 (name and core thickness 待核 on the
# order page impedance calculator). Impedance (hardware/mainboard/stackup.py, skrf): 50 ohm CPWG = 0.35 mm line,
# 0.20 mm gap to the F ground pour; 90 ohm USB pair = 0.25 mm lines, 0.15 mm gap.
STACKUP = [("F.Cu", "copper", 0.035, None), ("dielectric 1", "prepreg", 0.2104, 4.4), ("In1.Cu", "copper", 0.0152, None),
           ("dielectric 2", "core", 0.6788, 4.6), ("In2.Cu", "copper", 0.0152, None), ("dielectric 3", "prepreg", 0.2104, 4.4),
           ("B.Cu", "copper", 0.035, None)]
THICKNESS = round(sum(t for _, _, t, _ in STACKUP), 4)
RF_W, RF_GAP, USB_W, USB_GAP = 0.35, 0.20, 0.25, 0.15
PLANE_3V3_Y = 190.4  # In2 3V3 plane ends here: below it only the antennas, amp, D52M and test pads
# Placement: FIXED parts first, then parts with a `near` spec at their anchor pin, then the rest at the next shelf
# spot of their group's region. Every part then goes to the nearest spot (rings of 0.2 mm) where its courtyard
# overlaps nothing on its side, stays 0.3 mm inside the outline and out of the keep-outs and post spots.
REGIONS = {
    "gnssrf": (113, 104, 119, 111), "gnss": (102.5, 112.5, 116.5, 124), "gsw": (133.5, 112.5, 141, 125), "tca": (141.5, 114, 149.6, 126),
    "als": (103, 113, 112, 121), "ledd": (103, 113, 112, 121), "k1": (141, 124, 149.6, 134), "k2": (100.5, 124, 108, 134),
    "chg": (101, 128, 118, 148), "bb": (117, 128, 130, 146), "gauge": (101, 122, 115, 130), "bat": (124, 124, 145, 150),
    "k5": (141, 146, 149.6, 156), "k3": (100.5, 156, 108, 164), "k4": (118, 196, 132, 202), "sdsw": (101, 150, 112, 158),
    "mcu": (112, 166, 130, 186), "sd": (101, 156, 116, 170), "bl": (125, 193, 140, 202.5), "usb": (134, 160, 146, 177),
    "rf": (112, 179, 124, 190), "sens": (126, 150, 140, 165), "lcd": (124, 176, 138, 195), "ble": (110, 186, 120, 196),
    "asw": (130, 184, 140, 194), "amp": (101, 166, 112, 178), "ant": (128, 186, 143, 194), "tp": (113, 146, 131, 162),
    "anttp": (131, 146, 141, 162), "dbg": (101, 182, 112, 194), "fid": (100, 100, 150, 203), "hole": (100, 100, 150, 203),
}
MCU_AT = (120.5, 176)
FIXED = {  # key: (x, y, rot, side). Side keys stick 0.3 mm out of the board edge (PROTOTYPE 13.3 E1).
    "mcu": (*MCU_AT, 180, "F"), "gnss": (125, 117.8, 270, "F"), "patch": (125, 111.8, 180, "B"),
    "usb": (146.05, 169, 90, "F"), "tvs": (141.6, 162.2, 0, "F"), "esd": (141.0, 165.6, 0, "F"),
    "bleant": (114.4, 196.6, 180, "F"), "d52": (142.85, 197.9, 0, "F"), "lcd": (*J8, 180, "F"),
    "k1": (148.2, 128, 90, "F"), "k5": (148.2, 152, 90, "F"), "k2": (101.8, 128, 270, "F"),
    "k3": (101.8, 160, 270, "F"), "k4": (125, 201.15, 0, "F"), "spk": (125, 197.5, 0, "B"), "als": (108.5, 114, 0, "B"),
    "alscap": (108.5, 118.6, 0, "B"),  # outside the light-shield tube round the sensor
    # light-edge LEDs on the F side along the shoulders and the top edge, light out through the board edge
    "led0": (145.08, 108.92, 315, "F"), "led1": (141.08, 104.92, 315, "F"), "led2": (131, 101.3, 0, "F"),
    "led3": (119, 101.3, 0, "F"), "led4": (108.92, 104.92, 45, "F"), "led5": (104.92, 108.92, 45, "F"),
    # BLE: pin 53 -> shunt, series, shunt in one column at x 114.4 -> U.FL strap pad on the line -> antenna strap
    "blec1": (113.92, 184.5, 180, "F"), "blel": (114.4, 186.0, 270, "F"), "blec2": (113.92, 187.5, 180, "F"),
    "bleufl": (114.88, 193.15, 0, "F"), "blesel": (114.4, 194.6, 270, "F"), "bleufl_j": (117.9, 193.15, 0, "F"),
    "brfcap": (115.9, 180.7, 270, "F"), "x48": (119.0, 183.0, 90, "F"),
    **{f"lcdr{i}": (122.3 + 1.1 * k, 184.4, 90, "F") for k, i in enumerate((7, 6, 5, 4, 3, 2))},
    # internal buck at pins 17/18, 32 kHz crystal at pins 10/11 on the other side of the corner (>= 5 mm apart)
    "buckl": (126.6, 170.4, 0, "F"), "fbcap": (127.0, 173.2, 0, "F"), "x32": (127.6, 175.5, 0, "F"),
    # GNSS: feed -> strap -> SAW -> pi -> RF_IN along y 108.6, U.FL above (rf F3: under 10 mm)
    "gsel": (122.6, 108.1, 180, "F"), "gselufl": (122.6, 106.6, 270, "F"), "gufl": (123.5, 103.6, 90, "F"),
    "saw": (120.7, 108.1, 180, "F"), "sawbyp": (120.7, 106.7, 180, "F"), "gc1": (118.62, 107.7, 180, "F"),
    "gl": (119.1, 109.2, 270, "F"), "gc2": (117.6, 109.45, 180, "F"), "gesd": (120.6, 109.45, 0, "F"),
    # power: charger, buck-boost, gauge shunt next to the battery connector
    "chg": (111.0, 140.5, 0, "F"), "bb": (122.0, 140.0, 0, "F"), "bat2": (108.3, 129.0, 180, "F"),
    "ntc": (128.0, 130.8, 180, "F"), "bat3": (138.5, 130.8, 180, "F"), "shunt": (113.5, 135.2, 0, "F"),
    "gauge": (115.2, 128.0, 0, "F"), "sdn": (110.0, 163.5, 0, "F"), "sdsw": (106.0, 154.0, 0, "F"),
    "gsw": (137.0, 118.0, 0, "F"), "asw": (134.0, 186.0, 0, "F"), "tca": (145.4, 120.5, 0, "F"),
    "ledd": (108.5, 118.0, 0, "F"), "imu": (130.0, 157.0, 0, "F"), "baro": (135.0, 157.0, 0, "F"),
    "bl": (131.5, 196.5, 0, "F"), "amp": (110.0, 172.5, 0, "F"),
    "ls_GNSS_RXD": (126.5, 128.0, 0, "F"), "ls_GNSS_TXD": (121.5, 128.0, 0, "F"), "ls_GNSS_PPS": (133.5, 107.0, 0, "F"),
    # net ties: pad 1 (power net) overlaps the shunt pad or the pack + pad, pad 2 (sense net) points away
    "srp": (111.9, 135.2, 180, "F"), "srn": (115.1, 135.2, 0, "F"), "fgbat": (109.3, 134.1, 270, "F"),
    "fid0": (102.5, 122.5, 0, "F"), "fid1": (147.5, 160.0, 0, "F"), "fid2": (102.5, 195.0, 0, "F"),
    "hole0": (*POSTS[1], 0, "F"), "hole1": (*POSTS[2], 0, "F"),
    **{f"dbg{i}": (121.0 + 2.2 * i, 194.5, 0, "F") for i in range(1, 6)},
}
NO_LEGALIZE = {"mcu", "gnss", "patch", "usb", "bleant", "d52", "lcd", "k1", "k2", "k3", "k4", "k5", "spk", "als", "alscap",
               "blec1", "blel", "blec2", "bleufl", "blesel", "bleufl_j", "brfcap", "x48", "gsel", "gselufl", "gufl",
               "saw", "sawbyp", "gc1", "gl", "gc2", "gesd", "srp", "srn", "fgbat", "hole0", "hole1", *[f"led{i}" for i in range(6)]}


def manual_tracks():
    """RF lines and the pin-52 supply drawn by hand: [(net, width, [(x, y), ...])]. Positions follow FIXED."""
    cx, cy = MCU_AT
    p52, p53 = (cx - 2.8, cy + 3.45), (cx - 2.45, cy + 3.45)
    out = [("BRF_ANT", 0.2, [p53, (p53[0], 180.4)]),                       # pin width until clear of the pads
           ("BRF_ANT", RF_W, [(p53[0], 180.4), (114.4, 180.4 + p53[0] - 114.4), (114.4, 185.52)]),
           ("BLE_RF", RF_W, [(114.4, 186.48), (114.4, 194.12)]),
           ("BLE_ANT", RF_W, [(114.4, 195.08), (114.4, 196.6)]),
           ("BLE_UFL", RF_W, [(115.36, 193.15), (116.85, 193.15)]),
           ("+3V3", 0.2, [p52, (p52[0], 179.8), (116.18, 180.22)]),
           ("GNSS_ANT", RF_W, [(125, 108.6), (124.6, 108.1), (123.08, 108.1)]),
           ("GNSS_M", RF_W, [(122.12, 108.1), (121.2, 108.1)]),
           ("GNSS_M", RF_W, [(122.6, 107.08), (122.12, 107.56), (122.12, 108.1)]),
           ("GNSS_M", 0.3, [(121.18, 106.7), (121.2, 108.1)]),
           ("GNSS_F", 0.3, [(120.22, 106.7), (120.2, 108.1)]),
           ("GNSS_UFL", RF_W, [(123.5, 104.65), (123.5, 105.22), (122.6, 106.12)]),
           ("GNSS_F", RF_W, [(120.2, 108.1), (119.1, 108.1), (119.1, 108.715)]),
           ("GNSS_RF", RF_W, [(119.1, 109.685), (119.1, 111.7)])]
    return out


def pcb(netlist):
    import math
    import pcbnew as P
    P.KIID.SeedGenerator(2)
    b = P.BOARD()
    b.SetCopperLayerCount(4)
    netobj, padnet = {}, {}
    for n, nodes in read_netlist(netlist).items():
        netobj[n] = P.NETINFO_ITEM(b, n)
        b.Add(netobj[n])
        for ref, pin in nodes:
            padnet[ref, pin] = n

    def load(fp):
        lib, name = fp.split(":")
        return P.FootprintLoad(os.path.join(HERE, NAME + ".pretty") if lib == NAME else
                               os.path.join(KICAD, "footprints", lib + ".pretty"), name)

    def box(f):
        cy = f.GetCourtyard(P.F_CrtYd if f.GetLayer() == P.F_Cu else P.B_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
        return [P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]

    def inside(px, py, poly=OUTLINE):
        c = False
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i], poly[i - 1]
            if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                c = not c
        return c

    def edge_dist(px, py):
        d = 1e9
        for i in range(len(OUTLINE)):
            (ax, ay), (bx_, by_) = OUTLINE[i], OUTLINE[i - 1]
            dx, dy = bx_ - ax, by_ - ay
            t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
            d = min(d, math.hypot(px - ax - t * dx, py - ay - t * dy))
        return d

    placed = {"F": [], "B": []}  # courtyard boxes
    for kx0, ky0, kx1, ky1 in KEEPOUT.values():
        for s in "FB":
            placed[s].append((kx0, ky0, kx1, ky1))
    placed["F"].append(FPC_KEEPOUT[1])
    placed["F"].append((123.6, 107.2, 126.4, 110.0))  # GNSS patch feed pin (through hole)
    for _, w, pts in manual_tracks():  # RF lines keep their CPWG gap clear of parts
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.25))
            for k in range(n + 1):
                x, y = x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n
                h = w / 2 + RF_GAP
                placed["F"].append((x - h, y - h, x + h, y + h))
    for i, (px, py) in enumerate(POSTS):
        if i not in (1, 2):  # the two locating holes sit in their posts
            placed["F"].append((px - 2, py - 2, px + 2, py + 2))

    def free(bx, side):
        x0, y0, x1, y1 = bx
        if any(x0 < q[2] and x1 > q[0] and y0 < q[3] and y1 > q[1] for q in placed[side]):
            return False
        return all(inside(px, py) and edge_dist(px, py) >= 0.3 for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))

    def legalize(f, side, tx, ty):
        l, t, r, bt = box(f)
        fx, fy = P.ToMM(f.GetX()), P.ToMM(f.GetY())
        ox0, oy0, ox1, oy1 = l - fx, t - fy, r - fx, bt - fy
        for k in range(0, 90):
            rad = 0.2 * k
            n = max(1, int(2 * math.pi * rad / 0.2))
            for j in range(n):
                a = 2 * math.pi * j / n
                x, y = tx + rad * math.cos(a), ty + rad * math.sin(a)
                bx = (x + ox0, y + oy0, x + ox1, y + oy1)
                if free(bx, side):
                    f.SetPosition(P.VECTOR2I_MM(x, y))
                    return bx
        print(f"warning: no free spot for {f.GetReference()} near ({tx:.1f}, {ty:.1f})")
        f.SetPosition(P.VECTOR2I_MM(tx, ty))
        return (tx + ox0, ty + oy0, tx + ox1, ty + oy1)

    fps, shelf = {}, {}
    order = sorted(PARTS, key=lambda q: (q["key"] not in FIXED, q["near"] is None))
    for p in order:
        f = load(p["fp"])
        b.Add(f)
        fps[p["ref"]] = f
        f.SetReference(p["ref"])
        f.SetValue(p["val"])
        f.SetFPIDAsString(p["fp"])
        f.SetPosition(P.VECTOR2I_MM(0, 0))
        side = "F"
        if p["key"] in FIXED:
            x, y, r, side = FIXED[p["key"]]
            if side == "B":
                f.Flip(f.GetPosition(), P.FLIP_DIRECTION_TOP_BOTTOM)
            f.SetOrientationDegrees(r)
            f.SetPosition(P.VECTOR2I_MM(x, y))
            placed[side].append(box(f) if p["key"] in NO_LEGALIZE else legalize(f, side, x, y))
        elif p["near"]:
            key, pin, dist, rot = p["near"]
            anchor = fps[next(q["ref"] for q in PARTS if q["key"] == key)]
            pad = next(pd for pd in anchor.Pads() if pd.GetNumber() == pin)
            px, py = P.ToMM(pad.GetX()), P.ToMM(pad.GetY())
            ax, ay = P.ToMM(anchor.GetX()), P.ToMM(anchor.GetY())
            d = math.hypot(px - ax, py - ay) or 1
            ux, uy = (px - ax) / d, (py - ay) / d
            if rot is None:  # pad 1 toward the pin
                rot = round(math.degrees(math.atan2(-uy, ux)) / 90) * 90 % 360
            f.SetOrientationDegrees(rot)
            placed["F"].append(legalize(f, "F", px + ux * dist, py + uy * dist))
        else:
            x0_, y0_, x1_, y1_ = REGIONS[p["grp"]]
            cx, cy, rh = shelf.setdefault(p["grp"], [x0_, y0_, 0])
            l, t, rr, bt = box(f)
            w_, h_ = rr - l, bt - t
            if cx + w_ > x1_ and cx > x0_:
                cx, cy, rh = x0_, cy + rh + 0.2, 0
            if cy + h_ > y1_:
                cx, cy, rh = x0_, y0_, 0
            shelf[p["grp"]] = [cx + w_ + 0.2, cy, max(rh, h_)]
            placed["F"].append(legalize(f, "F", cx - l, cy - t))
        f.SetPath(P.KIID_PATH(f"/{uid('sheet', p['sheet'])}/{uid('sym', p['ref'])}"))
        f.SetSheetfile(p["sheet"] + ".kicad_sch")
        f.SetSheetname(dict(SHEETS)[p["sheet"]])
        f.SetField("LCSC", p["lcsc"])
        f.GetFieldByName("LCSC").SetVisible(False)
        f.SetDNP(p["dnp"])
        f.SetExcludedFromBOM(p["fp"].startswith(NOBOM))
        f.SetExcludedFromPosFiles(p["fp"].startswith(("TestPoint:", "RF_Antenna:", "mainboard:Speaker", "mainboard:NPTH",
                                                      "NetTie:", "Fiducial:")))
        f.Value().SetVisible(False)
        f.Reference().SetLayer(P.F_Fab if f.GetLayer() == P.F_Cu else P.B_Fab)  # dense board: refs on fab
        f.Reference().SetTextSize(P.VECTOR2I_MM(0.5, 0.5))
        f.Reference().SetTextThickness(P.FromMM(0.08))
        f.Reference().SetPosition(f.GetPosition())
        for item in f.GraphicalItems():  # dense board: footprint silk goes to fab (JLC places from the CPL file)
            if isinstance(item, P.PCB_TEXT) and item.GetText() == "REF**":
                item.SetText("${REFERENCE}")
            if item.GetLayer() in (P.F_SilkS, P.B_SilkS):
                item.SetLayer(P.F_Fab if item.GetLayer() == P.F_SilkS else P.B_Fab)
        for pad in f.Pads():
            n = padnet.get((p["ref"], pad.GetNumber()))
            if n:
                pad.SetNet(netobj[n])

    def poly(layer, pts, width=0.1):
        s = P.PCB_SHAPE(b, P.SHAPE_T_POLY)
        s.SetPolyPoints([P.VECTOR2I_MM(px, py) for px, py in pts])
        s.SetLayer(layer)
        s.SetWidth(P.FromMM(width))
        s.SetFilled(False)
        b.Add(s)

    poly(P.Edge_Cuts, OUTLINE)
    sx0, sy0, sx1, sy1 = SCREEN
    poly(P.B_Fab, [(sx0, sy0), (sx1, sy0), (sx1, sy1), (sx0, sy1)])  # panel outline (B side)
    fx0, fy0, fx1, fy1 = FPC_KEEPOUT[1]
    poly(P.F_Fab, [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)])
    texts = [("openride mainboard v0.2", 125, 146, P.F_Fab, 1.0), ("屏幕区（背面）50.5 x 69.7", 125, 160, P.B_Fab, 1.0),
             ("GNSS 贴片（背面）", 125, 121.3, P.B_Fab, 1.0), ("屏排线绕板边插入 J8", fx0 + 3.5, fy0 - 1.2, P.F_Fab, 0.8)]
    # battery polarity at each pack connector (dft/pi F16: PH 2.0 packs come with either lead order)
    for key in ("bat2", "bat3"):
        f = fps[next(q["ref"] for q in PARTS if q["key"] == key)]
        for pd in f.Pads():
            if pd.GetNumber() == "1":
                texts.append(("+", P.ToMM(pd.GetX()), P.ToMM(pd.GetY()) - 2.6, P.F_SilkS, 1.2))
            if pd.GetNumber() in ("2", "3") and pd.GetNetname() == "BATN":
                texts.append(("−", P.ToMM(pd.GetX()), P.ToMM(pd.GetY()) - 2.6, P.F_SilkS, 1.2))
    for text, x, y, layer, size in texts:
        t = P.PCB_TEXT(b)
        t.SetText(text)
        t.SetPosition(P.VECTOR2I_MM(x, y))
        t.SetLayer(layer)
        t.SetTextSize(P.VECTOR2I_MM(size, size))
        t.SetTextThickness(P.FromMM(0.15))
        if layer in (P.B_SilkS, P.B_Fab):
            t.SetMirrored(True)
        b.Add(t)

    def zone(layers, pts, net=None, keepout=False, name="", footprints_only=False):
        z = P.ZONE(b)
        ls = P.LSET()
        for l in layers:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetZoneName(name)
        if keepout:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(not footprints_only)
            z.SetDoNotAllowVias(not footprints_only)
            z.SetDoNotAllowCopperPour(not footprints_only)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(footprints_only)
        else:
            z.SetNet(netobj[net])
            z.SetLocalClearance(P.FromMM(RF_GAP))  # also the CPWG gap of the RF lines on F
            z.SetMinThickness(P.FromMM(0.2))
            z.SetPadConnection(P.ZONE_CONNECTION_FULL)
            z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in pts:
            o.Append(P.FromMM(px), P.FromMM(py))
        b.Add(z)

    cu = [P.F_Cu, P.In1_Cu, P.In2_Cu, P.B_Cu]
    inset = [(112.1, 100.3), (137.9, 100.3), (149.95, 112.35), (149.95, 202.9), (100.05, 202.9), (100.05, 112.35)]
    inset2 = [(112.5, 101.3), (137.5, 101.3), (148.95, 112.75), (148.95, 201.9), (101.05, 201.9), (101.05, 112.75)]
    zone([P.In1_Cu], inset, "GND", name="GND")  # L2: solid reference everywhere except the two antenna keep-outs
    zone([P.F_Cu], inset, "GND", name="GND_F")  # coplanar ground beside the RF lines, stitched to In1
    zone([P.B_Cu], inset, "GND", name="GND_B")  # under the patch and behind the screen
    # +3V3 plane 1 mm inside the In1 ground (emc F12), stops above the bottom band: antennas, amp and D52M
    zone([P.In2_Cu], [pt if pt[1] < 190 else (pt[0], PLANE_3V3_Y) for pt in inset2], "+3V3", name="+3V3")
    for name, (kx0, ky0, kx1, ky1) in KEEPOUT.items():
        zone(cu, [(kx0, ky0), (kx1, ky0), (kx1, ky1), (kx0, ky1)], keepout=True, name=name)
    zone([P.F_Cu], [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], keepout=True, name=FPC_KEEPOUT[0], footprints_only=True)
    b.SetLayerType(P.In1_Cu, P.LT_POWER)  # planes only: the router keeps signals on F and B
    b.SetLayerType(P.In2_Cu, P.LT_POWER)
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(P.FromMM(THICKNESS))
    ds.SetAuxOrigin(P.VECTOR2I_MM(BOARD[0], BOARD[1] + BOARD[3]))
    for net, w, pts in manual_tracks():
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = P.PCB_TRACK(b)
            t.SetStart(P.VECTOR2I_MM(x1, y1))
            t.SetEnd(P.VECTOR2I_MM(x2, y2))
            t.SetWidth(P.FromMM(w))
            t.SetLayer(P.F_Cu)
            t.SetNet(netobj[net])
            t.SetLocked(True)
            b.Add(t)
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    P.SaveBoard(path, b)
    stackup(path)
    project()  # SaveBoard rewrites .kicad_pro with default rules; DRC then reports 90 clearance errors


def stackup(path):
    """Write the JLCPCB 4-layer stack-up, ENIG finish and green mask into the board file (no pcbnew API for it)."""
    text = open(path, encoding="utf-8").read()
    layers = ['(layer "F.SilkS" (type "Top Silk Screen") (color "White"))',
              '(layer "F.Paste" (type "Top Solder Paste"))',
              '(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))']
    for name, kind, t, er in STACKUP:
        if kind == "copper":
            layers.append(f'(layer "{name}" (type "copper") (thickness {t}))')
        else:
            layers.append(f'(layer "{name}" (type "{kind}") (thickness {t}) (material "FR4") (epsilon_r {er}) '
                          f'(loss_tangent 0.02))')
    layers += ['(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))',
               '(layer "B.Paste" (type "Bottom Solder Paste"))',
               '(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))']
    st = ('(stackup ' + " ".join(layers) + ' (copper_finish "ENIG") (dielectric_constraints yes) '
          '(edge_connector no) (castellated_pads no) (edge_plating no))')
    text = re.sub(r"\(stackup .*?\(edge_plating no\)\)\s*", "", text, flags=re.S)
    text = text.replace("\t(setup\n", f"\t(setup\n\t\t{st}\n", 1)
    text = re.sub(r"\(general\s*\(thickness [\d.]+\)", f"(general\n\t\t(thickness {THICKNESS})", text, count=1)
    open(path, "w", encoding="utf-8").write(text)


# Net classes (track width mm, nets); every net not listed is Default. ROUTE1 nets are routed first on an empty
# board (RF, crystals, USB, internal buck), then fixed; everything else is routed in the second pass around them.
# GND and +3V3 are the In1/In2 planes: fanout() gives their pads vias, pads without room are tied to a nearby
# plane pad for the router (Freerouting 1.9 stalls on planes, so the planes never reach it).
ROUTE = {
    "RF": (RF_W, ["BLE_RF", "BLE_ANT", "BLE_UFL", "BRF_ANT", "GNSS_ANT", "GNSS_M", "GNSS_F", "GNSS_UFL", "GNSS_RF"]),
    "USB": (0.2, ["USB_DP", "USB_DM"]),
    "XTAL": (0.15, ["XTAL48M_XO", "XTAL48M_XI", "XTAL32K_XO", "XTAL32K_XI"]),
    "BUCK": (0.2, ["BUCK_LX", "BUCK_FB"]),
    "POWER": (0.3, ["VBUS", "PMID", "VSYS", "BAT", "BATP", "BATN", "CHG_SW", "BB_L1", "BB_L2", "BB_OUT", "AMP_VDD",
                    "LED_VSYS", "SPK_P", "SPK_N", "AMP_OUTP", "AMP_OUTN"]),
    "RAIL": (0.3, ["+3V3_SD", "+3V3_GNSS", "GNSS_VCC", "+3V3_ANT", "ANT_VCC", "CHG_REGN", "CHG_BTST", "GNSS_BCKP",
                   "GNSS_2V8", "LED_A", "LED_K", "BL_SW", "BL_VIN", "+3V3_SENS", "LED_VCC"]),
    "MCU_RAIL": (0.2, ["VDD_VOUT1", "VDD_VOUT2", "VDD_RET", "VDD_RTC", "VDD_SIP", "FG_VDD", "AUD_VREF", "MIC_BIAS",
                       "GPADC_VREF"]),  # 0.35 mm pitch pins and the 0.5 mm BGA
}
ROUTE1 = ("RF", "USB", "XTAL", "BUCK")
# Routed at the ROUTE width (Freerouting does not neck down into 0.35-0.5 mm pitch pads), then widen() takes every
# segment to the first of these widths that keeps 0.1 mm to other copper: power paths toward 0.8 mm (pi F12),
# the buck toward 0.3 mm (指南B: FB > 0.25 mm), USB to its 90 ohm width.
WIDEN = {"POWER": (0.8, 0.6, 0.5, 0.4), "BUCK": (0.3, 0.25), "USB": (USB_W,)}
PLANES = ("GND", "+3V3")
VIA = (0.5, 0.2)  # diameter, drill: 0.15 ring (JLC minimum) + 0.1 clearance
DEFAULT_W = 0.15


def class_of(net):
    return next((c for c, (_, ns) in ROUTE.items() if net in ns), None)


def width_of(net):
    c = class_of(net)
    return ROUTE[c][0] if c else DEFAULT_W


def obstacles(b):
    """Copper per outer layer as (bbox, net code, shape), plus drilled holes, for spot checks."""
    import pcbnew as P
    mm = P.ToMM
    items = {P.F_Cu: [], P.B_Cu: []}
    holes = []

    def add(item, layer):
        bb = item.GetBoundingBox()
        items[layer].append(((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())),
                             item.GetNetCode(), item.GetEffectiveShape(layer)))
    for pad in b.GetPads():
        for l in items:
            if pad.IsOnLayer(l):
                add(pad, l)
        if pad.GetDrillSizeX() > 0:
            holes.append((mm(pad.GetX()), mm(pad.GetY()), mm(pad.GetDrillSizeX()) / 2))
    for t in b.GetTracks():
        for l in items:
            if t.IsOnLayer(l):
                add(t, l)
        if t.GetClass() == "PCB_VIA":
            holes.append((mm(t.GetX()), mm(t.GetY()), mm(t.GetDrillValue()) / 2))
    return items, holes, add


class Spots:
    """Free-spot checks for new vias and short tracks against copper on F and B, holes, edges and keep-outs."""

    def __init__(self, b):
        import pcbnew as P
        self.P, self.b = P, b
        self.items, self.holes, self._add = obstacles(b)
        self.keepouts = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
        self.keepouts += [z for f in b.GetFootprints() for z in f.Zones() if z.GetIsRuleArea()]
        self.edges = [(OUTLINE[i], OUTLINE[i - 1]) for i in range(len(OUTLINE))]

    def edge(self, px, py):
        import math
        d = 1e9
        for (ax, ay), (cx, cy) in self.edges:
            dx, dy = cx - ax, cy - ay
            t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
            d = min(d, math.hypot(px - ax - t * dx, py - ay - t * dy))
        return d

    def free(self, obj, layer, net, clr):
        sh = obj.GetEffectiveShape(layer)
        bb = obj.GetBoundingBox()
        box = [self.P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
        for (l, t, r, bt), n, other in self.items[layer]:
            if n != net and l < box[2] + clr and r > box[0] - clr and t < box[3] + clr and bt > box[1] - clr:
                if sh.Collide(other, self.P.FromMM(clr)):
                    return False
        return True

    def via_ok(self, vx, vy, net, clr=0.105, hole_clr=0.27, edge=0.45):
        import math
        P = self.P
        if self.edge(vx, vy) < edge or not self._inside(vx, vy):
            return None
        if net.GetNetname() == "+3V3" and (vy > PLANE_3V3_Y - 0.5 or self.edge(vx, vy) < 1.5):
            return None  # only where the In2 plane is
        if any(math.hypot(vx - x, vy - y) < VIA[0] / 2 + r + hole_clr for x, y, r in self.holes):
            return None
        if any(z.Outline().Collide(P.VECTOR2I_MM(vx, vy), P.FromMM(VIA[0] / 2 + 0.2)) for z in self.keepouts):
            return None
        via = P.PCB_VIA(self.b)
        via.SetPosition(P.VECTOR2I_MM(vx, vy))
        via.SetWidth(P.FromMM(VIA[0]))
        via.SetDrill(P.FromMM(VIA[1]))
        via.SetNet(net)
        if not all(self.free(via, l, net.GetNetCode(), clr) for l in (P.F_Cu, P.B_Cu)):
            return None
        return via

    def _inside(self, px, py):
        c = False
        for i in range(len(OUTLINE)):
            (x1, y1), (x2, y2) = OUTLINE[i], OUTLINE[i - 1]
            if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                c = not c
        return c

    def commit(self, item):
        P = self.P
        self.b.Add(item)
        for l in (P.F_Cu, P.B_Cu):
            if item.IsOnLayer(l):
                self._add(item, l)
        if item.GetClass() == "PCB_VIA":
            self.holes.append((P.ToMM(item.GetX()), P.ToMM(item.GetY()), VIA[1] / 2))


def fanout():
    """Give every SMD pad of a plane net a short track and a through via into its plane (exposed pads: an array of
    vias in the pad). Pads wired to their own cap (PAIRS) are skipped; pads with no free spot are written to
    out/ties.json and get a router-made link to the nearest plane pad that has a via."""
    import math
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    mm = P.ToMM
    sp = Spots(b)
    mcu = next(q["ref"] for q in PARTS if q["key"] == "mcu")
    paired = {(r, pin) for r, pin, _, _ in PAIRS} | {(mcu, "52")}  # pin 52: manual_tracks() wires it to its cap
    gauge = next(q["ref"] for q in PARTS if q["key"] == "gauge")
    placed, missed, done = 0, [], []
    escaped = mcu_escape(b, sp, mcu, paired)
    paired |= {(mcu, n) for n in escaped}
    done += [(mcu, n) for n in escaped if b.FindNet("GND").GetNetCode() and n in
             {pd.GetNumber() for pd in b.GetPads() if pd.GetParentFootprint().GetReference() == mcu and pd.GetNetname() in PLANES}]
    placed += len(escaped)
    for pad in b.GetPads():
        net = pad.GetNetname()
        ref = pad.GetParentFootprint().GetReference()
        if net not in PLANES or pad.GetAttribute() != P.PAD_ATTRIB_SMD or (ref, pad.GetNumber()) in paired:
            continue
        if ref == gauge and pad.GetNumber() == "B2":  # escapes between B1 and C1 with a 0.1 mm track (DRC rule)
            px, py = mm(pad.GetX()), mm(pad.GetY())
            pts = [(px, py), (px - 0.25, py + 0.25), (px - 1.4, py + 0.25)]
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                t = P.PCB_TRACK(b)
                t.SetStart(P.VECTOR2I_MM(x1, y1))
                t.SetEnd(P.VECTOR2I_MM(x2, y2))
                t.SetWidth(P.FromMM(0.1))
                t.SetLayer(P.F_Cu)
                t.SetNet(pad.GetNet())
                t.SetLocked(True)
                sp.commit(t)
            via = P.PCB_VIA(b)
            via.SetPosition(P.VECTOR2I_MM(px - 1.4, py + 0.25))
            via.SetWidth(P.FromMM(VIA[0]))
            via.SetDrill(P.FromMM(VIA[1]))
            via.SetNet(pad.GetNet())
            via.SetLocked(True)
            sp.commit(via)
            done.append((ref, pad.GetNumber()))
            placed += 1
            continue
        layer = P.F_Cu if pad.IsOnLayer(P.F_Cu) else P.B_Cu
        px, py = mm(pad.GetX()), mm(pad.GetY())
        bb = pad.GetBoundingBox()
        hw, hh = mm(bb.GetWidth()) / 2, mm(bb.GetHeight()) / 2
        if min(hw, hh) >= 1.0:  # exposed pad: via array in the pad (3 x 3 on the 5.49 mm QFN pad)
            k = 3 if min(hw, hh) >= 2.0 else 1
            step = min(hw, hh) * 0.6
            n = 0
            for i in range(k):
                for j in range(k):
                    vx, vy = px + (i - (k - 1) / 2) * step, py + (j - (k - 1) / 2) * step
                    via = sp.via_ok(vx, vy, pad.GetNet())
                    if via:
                        via.SetLocked(True)
                        sp.commit(via)
                        n += 1
            if n:
                placed += 1
                done.append((ref, pad.GetNumber()))
            else:
                missed.append((ref, pad.GetNumber(), net))
            continue
        fx, fy = mm(pad.GetParent().GetX()), mm(pad.GetParent().GetY())
        out = math.atan2(py - fy, px - fx) if (px, py) != (fx, fy) else 0
        dirs = sorted((math.radians(a) for a in range(0, 360, 45)), key=lambda a: -math.cos(a - out))
        width = min(0.25, 2 * min(hw, hh))
        ok = False
        for a in dirs:
            reach = abs(math.cos(a)) * hw + abs(math.sin(a)) * hh
            for g in (0.15, 0.3, 0.5, 0.8):
                vx, vy = px + math.cos(a) * (reach + VIA[0] / 2 + g), py + math.sin(a) * (reach + VIA[0] / 2 + g)
                via = sp.via_ok(vx, vy, pad.GetNet())
                if not via:
                    continue
                trk = P.PCB_TRACK(b)
                trk.SetStart(pad.GetPosition())
                trk.SetEnd(P.VECTOR2I_MM(vx, vy))
                trk.SetWidth(P.FromMM(width))
                trk.SetLayer(layer)
                trk.SetNet(pad.GetNet())
                if not sp.free(trk, layer, pad.GetNetCode(), 0.105) or any(
                        z.Outline().Collide(P.VECTOR2I_MM((px + vx) / 2, (py + vy) / 2), P.FromMM(width / 2 + 0.05))
                        for z in sp.keepouts):
                    continue
                trk.SetLocked(True)
                via.SetLocked(True)
                sp.commit(trk)
                sp.commit(via)
                placed += 1
                done.append((ref, pad.GetNumber()))
                ok = True
                break
            if ok:
                break
        if not ok:
            missed.append((ref, pad.GetNumber(), net))
    # the pads left over (and the PAIRS) get a router-made link: to their cap, or to the nearest plane pad with a via
    where = {(pd.GetParentFootprint().GetReference(), pd.GetNumber()): (mm(pd.GetX()), mm(pd.GetY()), pd.GetNetname())
             for pd in b.GetPads()}
    links = [((a, ap), (c, cp)) for a, ap, c, cp in PAIRS]
    for ref, pin, net in missed:
        x, y, _ = where[ref, pin]
        best = min((q for q in done if where[q][2] == net and q[0] != ref),
                   key=lambda q: (where[q][0] - x) ** 2 + (where[q][1] - y) ** 2)
        links.append(((ref, pin), best))
    root = {}

    def find(k):
        while root.get(k, k) != k:
            k = root[k]
        return k
    for u, v in links:
        root[find(u)] = find(v)
    groups = {}
    for u, v in links:
        for k in (u, v):
            groups.setdefault(find(k), set()).add(k)
    ties = [sorted(map(list, g)) for g in groups.values()]
    P.SaveBoard(path, b)
    json.dump(ties, open(os.path.join(HERE, "out", "ties.json"), "w"))
    print(f"fanout: {placed} plane pads with vias, {len(missed)} tied to a neighbour for the router")


def widen():
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    sp = Spots(b)
    boxes = []
    for z in sp.keepouts:
        bb = z.GetBoundingBox()
        boxes.append([P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())])
    done = 0
    for t in list(b.GetTracks()):
        c = class_of(t.GetNetname())
        if t.GetClass() == "PCB_VIA" or c not in WIDEN:
            continue
        w0 = t.GetWidth()
        for w in WIDEN[c]:
            if P.FromMM(w) <= w0:
                break
            t.SetWidth(P.FromMM(w))
            bb = t.GetBoundingBox()
            x0, y0, x1, y1 = (P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
            ok = sp.free(t, t.GetLayer(), t.GetNetCode(), 0.105) and min(
                sp.edge(P.ToMM(p.x), P.ToMM(p.y)) for p in (t.GetStart(), t.GetEnd())) >= w / 2 + 0.25 and not any(
                x0 < k[2] and x1 > k[0] and y0 < k[3] and y1 > k[1] for k in boxes)
            if ok:
                sp._add(t, t.GetLayer())
                done += 1
                break
            t.SetWidth(w0)
    P.SaveBoard(path, b)
    print(f"widen: {done} segments widened")


# MCU pins that stay on F: RF, crystals, USB, buck, DAC and the rails to their own caps
NO_ESCAPE = {n for c in ("RF", "USB", "XTAL", "BUCK", "MCU_RAIL") for n in ROUTE[c][1]} | {"AUD_P", "AUD_N"}


def mcu_escape(b, sp, mcu, skip):
    """Dog-bone fan-out of the 0.35 mm QFN: every other MCU pin gets a short track out to a via, the vias in four
    staggered rows 0.9-3.0 mm out (adjacent pins never share a row, so a track passes between two vias of a row).
    +3V3 pins drop straight into the In2 plane this way; signal pins reach B, where the area behind the screen is
    free. Pins without a free spot are left to the router. Returns the pad numbers given a via."""
    import math
    import pcbnew as P
    f = next(x for x in b.GetFootprints() if x.GetReference() == mcu)
    cx, cy = P.ToMM(f.GetX()), P.ToMM(f.GetY())
    out = []
    for pad in sorted(f.Pads(), key=lambda p: int(p.GetNumber() or 0)):
        num, net = pad.GetNumber(), pad.GetNetname()
        if not num or num == "69" or not net or net.startswith("unconnected") or (mcu, num) in skip or net in NO_ESCAPE:
            continue
        if net not in PLANES and net not in {n for n in nets()}:
            continue
        px, py = P.ToMM(pad.GetX()), P.ToMM(pad.GetY())
        dx, dy = px - cx, py - cy
        ux, uy = (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy > 0 else -1)
        k = (int(num) - 1) % 17
        rows = [(k % 4), (k + 2) % 4, (k + 1) % 4, (k + 3) % 4]
        for r in rows:
            d = 3.3 + 0.9 + 0.7 * r - (abs(dx) if ux else abs(dy))  # rows measured from the package centre
            vx, vy = px + ux * d, py + uy * d
            via = sp.via_ok(vx, vy, pad.GetNet())
            if not via:
                continue
            trk = P.PCB_TRACK(b)
            trk.SetStart(pad.GetPosition())
            trk.SetEnd(P.VECTOR2I_MM(vx, vy))
            trk.SetWidth(P.FromMM(0.15))
            trk.SetLayer(P.F_Cu)
            trk.SetNet(pad.GetNet())
            if not sp.free(trk, P.F_Cu, pad.GetNetCode(), 0.105):
                continue
            trk.SetLocked(True)
            via.SetLocked(True)
            sp.commit(trk)
            sp.commit(via)
            out.append(num)
            break
    return out


def stitch():
    """Ground vias joining the F and B pours to In1: a fence on both sides of every RF line (指南B 射频走线: 两边多打
    地孔), then a 2.5 mm grid wherever there is room."""
    import math
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    sp = Spots(b)
    gnd = b.FindNet("GND")
    n = 0
    rf = set(ROUTE["RF"][1])
    off = RF_W / 2 + RF_GAP + 0.15 + VIA[0] / 2
    for t in list(b.GetTracks()):
        if t.GetClass() == "PCB_VIA" or t.GetNetname() not in rf:
            continue
        (x1, y1), (x2, y2) = [(P.ToMM(v.x), P.ToMM(v.y)) for v in (t.GetStart(), t.GetEnd())]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 0.6:
            continue
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        for k in range(int(L / 1.2) + 1):
            cx, cy = x1 + ux * min(L, k * 1.2), y1 + uy * min(L, k * 1.2)
            for s in (-1, 1):
                via = sp.via_ok(cx - uy * off * s, cy + ux * off * s, gnd, clr=0.2)
                if via:
                    sp.commit(via)
                    n += 1
    x = 100.5
    while x < 150:
        y = 100.5
        while y < 203:
            via = sp.via_ok(x, y, gnd, clr=0.25, edge=0.8)
            if via:
                sp.commit(via)
                n += 1
            y += 2.5
        x += 2.5
    P.SaveBoard(path, b)
    print(f"stitch: {n} ground vias")


def dsn(out, passno):
    """Specctra export of a board copy. Pass 1: only the ROUTE1 nets. Pass 2: every net but the planes, plus one
    temporary net per tie in out/ties.json; fixed copper of the planes becomes keep-out, and the ROUTE1 copper is
    widened by its spacing so the router keeps clear of RF lines and crystals."""
    import pcbnew as P
    b = P.LoadBoard(os.path.join(HERE, NAME + ".kicad_pcb"))
    tracks = list(b.GetTracks())
    first = {n for c in ROUTE1 for n in ROUTE[c][1]}
    ties = json.load(open(os.path.join(HERE, "out", "ties.json"))) if passno == 2 else []  # pass 3: leftovers only
    tie_of = {}
    for i, group in enumerate(ties):
        net = P.NETINFO_ITEM(b, f"TIE{i}")
        b.Add(net)
        for ref, pin in group:
            tie_of[ref, pin] = net
    for pad in b.GetPads():
        key = (pad.GetParentFootprint().GetReference(), pad.GetNumber())
        n = pad.GetNetname()
        if key in tie_of and n in PLANES:
            pad.SetNet(tie_of[key])
        elif (passno == 1 and n not in first) or n in PLANES:
            pad.SetNetCode(0)
    pours = [z for z in b.Zones() if not z.GetIsRuleArea()]  # removed last: SWIG loses BOX2I's type after Remove

    def keepout(pts, layers):
        z = P.ZONE(b)
        ls = P.LSET()
        for l in layers:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        o = z.Outline()
        o.NewOutline()
        for px, py in pts:
            o.Append(P.FromMM(px), P.FromMM(py))
        b.Add(z)

    for t in tracks:
        n = t.GetNetname()
        if n in PLANES or passno == 1 and n not in first:
            bb = t.GetBoundingBox()
            x0, y0, x1, y1 = (P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
            layers = [P.F_Cu, P.B_Cu] if t.GetClass() == "PCB_VIA" else [t.GetLayer()]
            if t.GetClass() == "PCB_VIA" or t.GetLength() < P.FromMM(0.05):
                keepout([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layers)
            else:  # diagonal fanout or escape track: cover it with a thin polygon along the segment
                import math
                (ax, ay), (bx_, by_) = [(P.ToMM(v.x), P.ToMM(v.y)) for v in (t.GetStart(), t.GetEnd())]
                L = math.hypot(bx_ - ax, by_ - ay)
                w = P.ToMM(t.GetWidth()) / 2
                nx, ny = -(by_ - ay) / L * w, (bx_ - ax) / L * w
                keepout([(ax + nx, ay + ny), (bx_ + nx, by_ + ny), (bx_ - nx, by_ - ny), (ax - nx, ay - ny)], layers)
            b.Remove(t)
        elif passno >= 2 and n in first and t.GetClass() != "PCB_VIA":
            extra = 2 * (RF_GAP - 0.1) if n in ROUTE["RF"][1] else 0.2 if n in ROUTE["XTAL"][1] else 0
            t.SetWidth(t.GetWidth() + P.FromMM(extra))
    for pad in b.GetPads():  # plated holes keep 0.25 mm to other copper (Freerouting checks pad copper only)
        if pad.GetDrillSizeX() > 0 and pad.GetNetCode() == 0:
            r = P.ToMM(pad.GetDrillSizeX()) / 2 + 0.3
            cx_, cy_ = P.ToMM(pad.GetX()), P.ToMM(pad.GetY())
            keepout([(cx_ - r, cy_ - r), (cx_ + r, cy_ - r), (cx_ + r, cy_ + r), (cx_ - r, cy_ + r)], [P.F_Cu, P.B_Cu])
    for f in b.GetFootprints():  # fiducials keep a 2.6 mm clear ring
        if f.GetFPIDAsString().startswith("Fiducial:"):
            fx_, fy_ = P.ToMM(f.GetX()), P.ToMM(f.GetY())
            keepout([(fx_ - 1.3, fy_ - 1.3), (fx_ + 1.3, fy_ - 1.3), (fx_ + 1.3, fy_ + 1.3), (fx_ - 1.3, fy_ + 1.3)],
                    [P.F_Cu, P.B_Cu])
    for i in range(len(OUTLINE)):  # Freerouting ignores the copper-to-edge rule: a 0.5 mm band along the outline
        import math
        (ax, ay), (bx_, by_) = OUTLINE[i - 1], OUTLINE[i]
        L = math.hypot(bx_ - ax, by_ - ay)
        nx, ny = -(by_ - ay) / L * 0.5, (bx_ - ax) / L * 0.5
        keepout([(ax - nx, ay - ny), (bx_ - nx, by_ - ny), (bx_ + nx, by_ + ny), (ax + nx, ay + ny)], [P.F_Cu, P.B_Cu])
    if passno >= 2:  # nothing else under the 48 MHz crystal on F (指南B 时钟走线)
        x48 = next(f for f in b.GetFootprints() if f.GetReference() == next(q["ref"] for q in PARTS if q["key"] == "x48"))
        bb = x48.GetCourtyard(P.F_CrtYd).BBox()
        x0, y0, x1, y1 = (P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
        keepout([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [P.F_Cu])
    for z in pours:
        b.Remove(z)
    assert P.ExportSpecctraDSN(b, out)
    text = open(out, encoding="utf-8").read()  # Freerouting 1.9 hangs on non-ASCII part values
    open(out, "w", encoding="ascii").write(re.sub(r"[^\x00-\x7f]+", "_", text))


def ses(path_ses):
    """Import a Freerouting session, turn TIE nets back into their plane, keep every locked item (manual RF lines,
    fanout, escapes) exactly as it was, and give every routed track its class width."""
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    ties = json.load(open(os.path.join(HERE, "out", "ties.json"))) if os.path.exists(os.path.join(HERE, "out", "ties.json")) else []
    pad_net = {(pd.GetParentFootprint().GetReference(), pd.GetNumber()): pd.GetNetname() for pd in b.GetPads()}
    text = open(path_ses, encoding="utf-8").read()
    for i in reversed(range(len(ties))):
        text = re.sub(rf'\(net "?TIE{i}"?\s', f'(net "{pad_net[tuple(ties[i][0])]}" ', text)
    fixed = path_ses + ".fixed"
    open(fixed, "w", encoding="utf-8").write(text)

    def rec(t):
        if t.GetClass() == "PCB_VIA":
            return ("via", round(P.ToMM(t.GetX()), 3), round(P.ToMM(t.GetY()), 3), t.GetNetname(),
                    P.ToMM(t.GetWidth(P.F_Cu)), P.ToMM(t.GetDrillValue()))
        return ("track", round(P.ToMM(t.GetStart().x), 3), round(P.ToMM(t.GetStart().y), 3), round(P.ToMM(t.GetEnd().x), 3),
                round(P.ToMM(t.GetEnd().y), 3), t.GetNetname(), P.ToMM(t.GetWidth()), t.GetLayer())
    keep = [rec(t) for t in b.GetTracks() if t.IsLocked()]
    loose = [t for t in b.GetTracks() if not t.IsLocked()]
    if loose:  # the session carries them again (possibly rerouted); reload after Remove() to keep SWIG types
        for t in loose:
            b.Remove(t)
        P.SaveBoard(path, b)
        b = P.LoadBoard(path)
    assert P.ImportSpecctraSES(b, fixed)
    have, dupes = {}, []
    for t in list(b.GetTracks()):  # no GetTracks() after Remove(): SWIG loses the item types
        r = rec(t)
        k = r[:3] + r[3:4] if r[0] == "via" else r[:6] + r[7:]
        if k in have:  # a copy of a locked item already kept
            dupes.append(t)
            continue
        have[k] = t
    readded = []
    for r in keep:
        k = r[:3] + r[3:4] if r[0] == "via" else r[:6] + r[7:]
        t = have.get(k)
        if t is None:
            if r[0] == "via":
                t = P.PCB_VIA(b)
                t.SetPosition(P.VECTOR2I_MM(r[1], r[2]))
                t.SetDrill(P.FromMM(r[5]))
            else:
                t = P.PCB_TRACK(b)
                t.SetStart(P.VECTOR2I_MM(r[1], r[2]))
                t.SetEnd(P.VECTOR2I_MM(r[3], r[4]))
                t.SetLayer(r[7])
            t.SetNet(b.FindNet(r[3] if r[0] == "via" else r[5]))
            b.Add(t)
            readded.append(t)
        t.SetWidth(P.FromMM(r[4] if r[0] == "via" else r[6]))
        t.SetLocked(True)
    for t in have.values():  # Freerouting leaves sub-0.05 mm crumbs on some fixed lines
        if not t.IsLocked() and t.GetClass() != "PCB_VIA" and t.GetLength() < P.FromMM(0.05) and t not in dupes:
            dupes.append(t)
    for t in dupes:
        b.Remove(t)
    prune(b, [t for t in have.values() if t not in dupes] + [t for t in readded])
    P.SaveBoard(path, b)


def prune(b, tracks):
    """Remove router leftovers, repeatedly: track pieces with an end touching no copper of their net, and dead-end
    pieces lying entirely on another track of their net."""
    import pcbnew as P
    pads = [(pd, pd.GetEffectiveShape(P.F_Cu if pd.IsOnLayer(P.F_Cu) else P.B_Cu)) for pd in b.GetPads()]
    alive = list(tracks)
    while True:
        ends = {}
        for t in alive:
            for p in ([t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]):
                ends[(p.x, p.y)] = ends.get((p.x, p.y), 0) + 1

        def touches(t, p):
            if ends[(p.x, p.y)] > 1:
                return True
            if any(pd.IsOnLayer(t.GetLayer()) and pd.GetNetCode() == t.GetNetCode() and sh.Collide(p, 0) for pd, sh in pads):
                return True
            return any(o is not t and o.GetNetCode() == t.GetNetCode() and o.IsOnLayer(t.GetLayer()) and
                       o.GetEffectiveShape(t.GetLayer()).Collide(p, 0) for o in alive)
        gone = []
        for t in alive:
            if t.GetClass() == "PCB_VIA":
                continue
            pts = (t.GetStart(), t.GetEnd())
            if not all(touches(t, p) for p in pts):
                gone.append(t)
            elif any(ends[(p.x, p.y)] == 1 for p in pts) and any(
                    o is not t and o.GetClass() != "PCB_VIA" and o.GetNetCode() == t.GetNetCode() and
                    o.GetLayer() == t.GetLayer() and o.GetLength() >= t.GetLength() and
                    all(o.GetEffectiveShape(t.GetLayer()).Collide(q, 0) for q in pts) for o in alive):
                gone.append(t)  # a dead-end duplicate on top of another track
        if not gone:
            return
        for t in gone:
            alive.remove(t)
            b.Remove(t)


def lock(planes_only=False):
    """Lock tracks and vias so later passes and imports keep them: all of them after the first pass; after the
    second only the plane nets (the tie routes), so the third pass may still rip up and reroute signals."""
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    for t in b.GetTracks():
        if not planes_only or t.GetNetname() in PLANES:
            t.SetLocked(True)
    P.SaveBoard(path, b)


def project():
    cls = lambda name, w, prio: {
        "name": name, "clearance": 0.1, "track_width": w, "via_diameter": VIA[0], "via_drill": VIA[1],
        "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": USB_W, "diff_pair_gap": USB_GAP,
        "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "priority": prio,
        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
    pro = {
        "board": {"design_settings": {
            "defaults": {},
            "rules": {"min_clearance": 0.1, "min_track_width": 0.1, "min_via_diameter": 0.4,
                      "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.1,
                      "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.2,
                      "min_silk_clearance": 0.0, "min_text_height": 0.5, "min_text_thickness": 0.08},
            "track_widths": [], "via_dimensions": [], "diff_pair_dimensions": [], "drc_exclusions": [],
            # footprints differ from the library on purpose: their silk moved to the fab layer (pcb())
            "rule_severities": {"lib_footprint_mismatch": "ignore"}}},
        "meta": {"filename": NAME + ".kicad_pro", "version": 3},
        "net_settings": {"meta": {"version": 4},
                         "classes": [cls("Default", DEFAULT_W, 2147483647)]
                         + [cls(c, w, i) for i, (c, (w, _)) in enumerate(ROUTE.items())],
                         "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": c, "pattern": n} for c, (_, ns) in ROUTE.items()
                                               for n in ns]},
        "sheets": [[uid("root"), "Root"]] + [[uid("sheet", s), t] for s, t in SHEETS],
        "text_variables": {},
    }
    json.dump(pro, open(os.path.join(HERE, NAME + ".kicad_pro"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    # BQ27220 centre ball: a 0.1 mm track leaves between B1 and C1 at 0.075 mm, which JLCPCB accepts for BGA
    # fan-out (capabilities page: 3 mil). Only inside that part's courtyard.
    gauge = next(q["ref"] for q in PARTS if q["key"] == "gauge")
    open(os.path.join(HERE, NAME + ".kicad_dru"), "w", encoding="utf-8").write(
        "(version 1)\n"
        f'(rule "BQ27220 centre-ball escape"\n  (condition "A.Type == \'track\' && A.NetName == \'GND\' && '
        f"A.insideCourtyard('{gauge}')\")\n  (constraint clearance (min 0.075mm)))\n")


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "sch":
        schematic()
        project()
    elif step == "fp":
        footprints()
    elif step == "pcb":
        pcb(sys.argv[2])
    elif step == "check":  # the exported netlist joins exactly the pins the parts table names
        got = {n.lstrip("/"): sorted(v) for n, v in read_netlist(sys.argv[2]).items()
               if not n.startswith("unconnected-")}
        want = {n: sorted(v) for n, v in nets().items()}
        bad = {n for n in set(got) | set(want) if got.get(n) != want.get(n)}
        assert not bad, {n: (got.get(n), want.get(n)) for n in sorted(bad)[:5]}
        print(f"netlist matches parts table: {len(want)} nets")
    elif step == "dsn":
        dsn(sys.argv[2], int(sys.argv[3]))
    elif step == "ses":
        ses(sys.argv[2])
    elif step == "lock":
        lock(sys.argv[2:] == ["planes"])
    elif step == "fanout":
        fanout()
    elif step == "widen":
        widen()
    elif step == "stitch":
        stitch()
    elif step == "zones":  # filling needs a board loaded from disk (crashes on the in-memory one)
        import pcbnew as P
        path = os.path.join(HERE, NAME + ".kicad_pcb")
        b = P.LoadBoard(path)
        P.ZONE_FILLER(b).Fill(b.Zones())
        P.SaveBoard(path, b)
