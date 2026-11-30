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

NOBOM = ("TestPoint:", "RF_Antenna:", "mainboard:Speaker_Pads")  # bare copper, nothing to buy
PARTS = []  # dicts: sheet ref sym val fp lcsc nets dnp grp
_n = {}


def add(sheet, prefix, sym, val, fp, lcsc, nets, dnp=False, grp=None, key=None):
    """key names a part that has a fixed spot on the PCB (FIXED)."""
    _n[prefix] = _n.get(prefix, 0) + 1
    ref = f"{prefix}{_n[prefix]}"
    if not lcsc and not dnp and not fp.startswith(NOBOM):
        lcsc = "待核"
    PARTS.append(dict(sheet=sheet, ref=ref, sym=sym, val=val, fp=fp, lcsc=lcsc, key=key,
                      nets={str(k): v for k, v in nets.items()}, dnp=dnp, grp=grp or sheet))
    return ref


def R(sheet, val, a, b, dnp=False, grp=None, fp=R0402, lcsc=None):
    return add(sheet, "R", "Device:R", val, fp, LR.get(val, "") if lcsc is None else lcsc,
               {1: a, 2: b}, dnp, grp)


def C(sheet, val, a, b="GND", dnp=False, grp=None, fp=None, lcsc=None):
    fp = fp or (C0805 if val == "10uF 25V" else C0603 if val in ("10uF", "22uF") or "25V" in val else C0402)
    return add(sheet, "C", "Device:C", val, fp, LC.get(val, "") if lcsc is None else lcsc, {1: a, 2: b}, dnp, grp)


# 0R straps: each group picks one option; DEFAULT is what gets fitted.
STRAPS = {}


def strap(group, option, sheet, a, b, grp=None):
    r = R(sheet, "0R", a, b, grp=grp)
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
add(S, "L", "Device:L", "4.7uH WPN201610U4R7MT", "Inductor_SMD:L_Murata_DFE201610P", "C97018",
    {1: "BUCK_LX", 2: "BUCK_FB"}, grp="mcu")
# decoupling per 指南B table 4-1; AUD_VREF and GPADC_VREF values are not given there (待核)
for v, n in [("10uF", "+3V3"), ("4.7uF", "BUCK_FB"), ("4.7uF", "+3V3"), ("4.7uF", "+3V3"), ("4.7uF", "VDD_VOUT1"),
             ("4.7uF", "VDD_VOUT2"), ("470nF", "VDD_RET"), ("1uF", "VDD_RTC"), ("1uF", "+3V3"), ("1uF", "VDD_SIP"),
             ("2.2uF", "+3V3"), ("1uF", "MIC_BIAS"), ("1uF", "AUD_VREF"), ("1uF", "GPADC_VREF")]:
    C(S, v, n, grp="mcu")
add(S, "Y", "Device:Crystal_GND24", "48MHz E1SB48E000006E", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm", "C2689436",
    {1: "XTAL48M_XI", 2: "GND", 3: "XTAL48M_XO", 4: "GND"}, grp="rf")
C(S, "8.2pF", "XTAL48M_XI", dnp=True, grp="rf")  # load caps only if CL is below spec (指南B)
C(S, "8.2pF", "XTAL48M_XO", dnp=True, grp="rf")
add(S, "Y", "Device:Crystal", "32.768kHz Q13FC13500002", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "C48615",
    {1: "XTAL32K_XI", 2: "XTAL32K_XO"}, grp="mcu")
C(S, "6.8pF", "XTAL32K_XI", dnp=True, grp="mcu")
C(S, "6.8pF", "XTAL32K_XO", dnp=True, grp="mcu")
# BLE RF: pi match close to the chip, then 0R choice of PCB antenna or U.FL
C(S, "DNP", "BRF_ANT", dnp=True, grp="rf", lcsc="")
add(S, "L", "Device:L", "0R 待调", "Inductor_SMD:L_0402_1005Metric", "C17168", {1: "BRF_ANT", 2: "BLE_RF"}, grp="rf")
C(S, "DNP", "BLE_RF", dnp=True, grp="rf", lcsc="")
strap("BLE 天线", "板载 PCB 天线", S, "BLE_RF", "BLE_ANT", grp="ble")
PARTS[-1]["key"] = "blesel"  # sits right above the feed; pcb() lays the last stub (the router cannot reach the feed)
strap("BLE 天线", "U.FL", S, "BLE_RF", "BLE_UFL", grp="ble")
add(S, "AE", "mainboard:Antenna_Feed_GND", "BLE PCB antenna", "RF_Antenna:Texas_SWRA117D_2.4GHz_Right", "",
    {1: "BLE_ANT", 2: "GND"}, grp="bleant", key="bleant")
add(S, "J", "Connector:Conn_Coaxial", "U.FL BLE", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", "C5299419",
    {1: "BLE_UFL", 2: "GND"}, grp="ble")
# board revision: HW_ID = 3.3 V x R2 / (100k + R2); v0.2 = 22k = 0.60 V (table in PROTOTYPE 12.3)
R(S, "100k", "+3V3", "HW_ID", grp="mcu")
R(S, "22k", "HW_ID", "GND", grp="mcu")
add(S, "J", "Connector_Generic:Conn_01x05", "DEBUG 3V3 GND RX TX RST", "Connector_PinHeader_1.27mm:PinHeader_1x05_P1.27mm_Vertical_SMD_Pin1Left",
    "", {1: "+3V3", 2: "GND", 3: "DBG_RXD", 4: "DBG_TXD", 5: "DBG_RST"}, grp="dbg", key="dbg")
for net in ("DBG_RXD", "DBG_TXD", "BL_PWM"):  # factory test points (指南B 产线烧录); PVDD/AVDD33 = +3V3 TP
    add(S, "TP", "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm", "", {1: net}, grp="tp")

# ================================================================ power (电源)
S = "power"
USB = {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "A4": "VBUS", "B4": "VBUS", "A9": "VBUS",
       "B9": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM",
       "B7": "USB_DM", "A8": None, "B8": None, "S1": "GND"}
add(S, "J", "mainboard:USB_C_16P", "TYPEC-315DSL-ACP16X7", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "C2909604", USB, grp="usb", key="usb")
add(S, "D", "Device:D_TVS", "SMF12A", "Diode_SMD:D_SMF", "C123800", {1: "VBUS", 2: "GND"}, grp="usb")
add(S, "U", "mainboard:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "C7519",
    {1: "USB_DP", 6: "USB_DP", 3: "USB_DM", 4: "USB_DM", 2: "GND", 5: "VBUS"}, grp="usb")
R(S, "5.1k", "CC1", "GND", grp="usb")
R(S, "5.1k", "CC2", "GND", grp="usb")
R(S, "100k", "VBUS", "VBUS_DET", grp="usb")
R(S, "150k", "VBUS_DET", "GND", grp="usb")

# charger BQ25622E (I2C 0x6B)
add(S, "U", "mainboard:BQ25622E", "BQ25622ERYKR", "mainboard:TI_RYK0018A_WQFN-HR-18", "C17702457",
    {1: "CHG_BTST", 2: "CHG_REGN", 3: None, 4: "CHG_ILIM", 5: "TS_BIAS", 6: "TS", 7: "QON", 8: "BAT",
     9: "VSYS", 10: None, 11: "CHG_INT", 12: "I2C_SDA", 13: "I2C_SCL", 14: "CHG_CE", 15: "GND",
     16: "CHG_SW", 17: "PMID", 18: "VBUS"}, grp="chg")
add(S, "L", "Device:L", "1uH DFE322512F-1R0M", "Inductor_SMD:L_1210_3225Metric", "C3224227",
    {1: "CHG_SW", 2: "VSYS"}, grp="chg")
C(S, "47nF", "CHG_BTST", "CHG_SW", grp="chg")
C(S, "4.7uF 25V", "CHG_REGN", grp="chg")
C(S, "1uF 25V", "VBUS", grp="chg")
C(S, "10uF 25V", "PMID", grp="chg")
C(S, "10uF", "VSYS", grp="chg")
C(S, "10uF", "VSYS", grp="chg")
C(S, "10uF", "BAT", grp="chg")
R(S, "1.8k", "CHG_ILIM", "GND", grp="chg")       # IINREG = 2500 / 1.8k = 1.39 A
R(S, "100k", "CHG_CE", "GND", grp="chg")         # charge always allowed; stop via EN_CHG register
R(S, "10k", "CHG_INT", "+3V3", grp="chg")        # INT is open drain
R(S, "5.23k", "TS_BIAS", "TS", grp="chg")        # RT1/RT2 for 103AT (datasheet 8.3.5.4.2)
R(S, "30.1k", "TS", "GND", grp="chg")

# battery: 2-pin pack, 3-pin pack with NTC, or 2-pin pack + separate 2-pin NTC lead (BOM Q13)
add(S, "J", "Connector_Generic:Conn_01x02", "BAT PH 2P", "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
    "C2763693", {1: "BATP", 2: "BATN"}, grp="bat", key="bat2")
add(S, "J", "Connector_Generic:Conn_01x03", "BAT PH 3P (NTC)", "Connector_JST:JST_PH_S3B-PH-SM4-TB_1x03-1MP_P2.00mm_Horizontal",
    "", {1: "BATP", 2: "TS", 3: "BATN"}, dnp=True, grp="bat", key="bat3")
add(S, "J", "Connector_Generic:Conn_01x02", "NTC PH 2P", "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
    "C2763693", {1: "TS", 2: "GND"}, grp="bat", key="ntc")
# optional protection (pack has its own): DW01A + FS8205A, bypassed by R_BYP
add(S, "U", "mainboard:DW01A", "DW01A", "Package_TO_SOT_SMD:SOT-23-6", "C351410",
    {1: "PROT_OD", 2: "PROT_CS", 3: "PROT_OC", 4: None, 5: "PROT_VCC", 6: "BATN"}, dnp=True, grp="bat")
add(S, "Q", "mainboard:FS8205A", "FS8205A", "Package_TO_SOT_SMD:SOT-23-6", "C908265",
    {1: "BATN", 2: "PROT_D", 3: "GND", 4: "PROT_OC", 5: "PROT_D", 6: "PROT_OD"}, dnp=True, grp="bat")
R(S, "100R", "BATP", "PROT_VCC", dnp=True, grp="bat")
C(S, "100nF", "PROT_VCC", "BATN", dnp=True, grp="bat")
R(S, "1k", "PROT_CS", "GND", dnp=True, grp="bat")
R(S, "0R", "BATN", "GND", grp="bat")             # fitted while the pack has its own protection

# gauge BQ27220 (I2C 0x55), system-side sensing: SRP at the cell, SRN at the charger
add(S, "R", "Device:R", "10mR 1% WSL0805", "Resistor_SMD:R_0805_2012Metric", "C844478",
    {1: "BATP", 2: "BAT"}, grp="gauge")
add(S, "U", "mainboard:BQ27220", "BQ27220YZFR", "Package_BGA:BGA-9_1.6x1.6mm_Layout3x3_P0.5mm", "C528617",
    {"A1": "FG_GPOUT", "A2": "I2C_SDA", "A3": "I2C_SCL", "B1": "FG_BIN", "B2": "GND", "B3": "FG_VDD",
     "C1": "BATP", "C2": "BAT", "C3": "BATP"}, grp="gauge")
C(S, "2.2uF", "FG_VDD", grp="gauge")
C(S, "1uF", "BATP", grp="gauge")
R(S, "10k", "FG_BIN", "GND", grp="gauge")
R(S, "10k", "FG_GPOUT", "+3V3", grp="gauge")
R(S, "0R", "BATP", "VBATS", dnp=True, grp="gauge")  # VBATS only for comparison (PROTOTYPE 2.4)

# 3.3 V buck-boost TPS63802
add(S, "U", "mainboard:TPS63802", "TPS63802DLAR", "mainboard:TI_DLA0010A_VSON-HR-10", "C2845237",
    {1: "BB_EN", 2: "GND", 3: "GND", 4: "BB_FB", 5: None, 6: "+3V3", 7: "BB_L2", 8: "GND", 9: "BB_L1",
     10: "VSYS"}, grp="bb")
add(S, "L", "Device:L", "0.47uH DFE252012F-R47M", "Inductor_SMD:L_1008_2520Metric", "C703140",
    {1: "BB_L1", 2: "BB_L2"}, grp="bb")
C(S, "10uF", "VSYS", grp="bb")
C(S, "22uF", "+3V3", grp="bb")
C(S, "22uF", "+3V3", grp="bb")
R(S, "510k", "+3V3", "BB_FB", grp="bb")          # 0.5 V x (1 + 510/91) = 3.30 V
R(S, "91k", "BB_FB", "GND", grp="bb")
R(S, "100k", "VSYS", "BB_EN", grp="bb")
# debug RST takes a USB-UART RTS# pin: low pulls EN under its 0.97 V threshold and cuts 3V3; high or
# unconnected leaves EN on VSYS. Same polarity as the SiFli Nano board (opening the port asserts RTS = off).
add(S, "D", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", {1: "DBG_RST", 2: "BB_EN"}, grp="bb")

# power key: ship-mode exit through QON and active-high PA34 (PROTOTYPE 2.4). All keys are side-push switches
# on the board edge, plunger out through the inner shell wall (PROTOTYPE 13.3 E1).
SIDE_KEY, SIDE_KEY_FP = "侧按开关 EVQP7C 类（待选型）", "Button_Switch_SMD:SW_SPST_EVQP7C"
add(S, "SW", "Switch:SW_Push", SIDE_KEY, SIDE_KEY_FP, "", {1: "PWRKEY_N", 2: "GND"}, grp="k1", key="k1")
R(S, "1M", "+3V3", "PWRKEY_N", grp="k1")
add(S, "D", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", {1: "PWRKEY_N", 2: "QON"}, grp="k1")
add(S, "Q", "Transistor_FET:Q_PMOS_GSD", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "C15127",
    {1: "PWRKEY_N", 2: "+3V3", 3: "PWR_KEY"}, grp="k1")
R(S, "100k", "PWR_KEY", "GND", grp="k1")

# load switches: SD NAND (EN = PA21, boot ROM), GNSS and D52M (EN = TCA9535 P00, P02; pulled down = off)
add(S, "U", "mainboard:SY6280", "SY6280AAAC", "Package_TO_SOT_SMD:SOT-23-5", "C207620",
    {1: "+3V3_SD", 2: "GND", 3: "SD_ISET", 4: "SD_PWR_EN", 5: "+3V3"}, grp="sdsw")
R(S, "10k", "SD_ISET", "GND", grp="sdsw")         # ILIM = 6800 / 10k = 0.68 A
R(S, "100k", "SD_PWR_EN", "GND", grp="sdsw")
C(S, "1uF", "+3V3", grp="sdsw")
C(S, "10uF", "+3V3_SD", grp="sdsw")
add(S, "U", "mainboard:TPS22917", "TPS22917DBVR", "Package_TO_SOT_SMD:SOT-23-6", "C2681320",
    {1: "+3V3", 2: "GND", 3: "GNSS_EN", 4: None, 5: "+3V3_GNSS", 6: "+3V3_GNSS"}, grp="gsw")
R(S, "100k", "GNSS_EN", "GND", grp="gsw")
C(S, "1uF", "+3V3", grp="gsw")
C(S, "10uF", "+3V3_GNSS", grp="gsw")
add(S, "U", "mainboard:TPS22917", "TPS22917DBVR", "Package_TO_SOT_SMD:SOT-23-6", "C2681320",
    {1: "+3V3", 2: "GND", 3: "ANT_PWR_EN", 4: None, 5: "+3V3_ANT", 6: "+3V3_ANT"}, grp="asw")
R(S, "100k", "ANT_PWR_EN", "GND", grp="asw")
C(S, "1uF", "+3V3", grp="asw")
C(S, "10uF", "+3V3_ANT", grp="asw")

for net in ("VBUS", "VSYS", "BAT", "+3V3", "GND"):
    add(S, "TP", "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm", "", {1: net}, grp="tp")

# ================================================================ storage (存储)
S = "storage"
add(S, "U", "mainboard:SD_NAND", "SD NAND 8GB（未选型）", "mainboard:SD_NAND_LGA-8_6x8mm", "",
    {1: "SDN_D2", 2: "SDN_D3", 3: "SDN_CMD", 4: "+3V3_SD", 5: "SDN_CLK", 6: "GND", 7: "SDN_D0", 8: "SDN_D1"},
    grp="sd")
for s in ("D0", "D1", "D2", "D3", "CMD", "CLK"):  # 0R until the SD NAND datasheet asks otherwise (BOM)
    R(S, "0R", f"SD_{s}", f"SDN_{s}", grp="sd")
C(S, "100nF", "+3V3_SD", grp="sd")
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
     19: None, 20: "GNSS_TX_2V8", 21: "GNSS_RX_2V8", 22: "GNSS_BCKP", 23: "+3V3_GNSS", 24: "GND"}, grp="gnss",
    key="gnss")
for v in ("10uF", "100nF", "33pF"):  # VCC and V_BCKP networks per manual figures 6 and 7
    C(S, v, "+3V3_GNSS", grp="gnss")
add(S, "D", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", {1: "GNSS_BCKP", 2: "+3V3"}, grp="gnss")
for v in ("10uF", "100nF", "33pF"):
    C(S, v, "GNSS_BCKP", grp="gnss")
C(S, "100nF", "GNSS_2V8", grp="gnss")
# Every UART/1PPS line goes through SN74LVC1T45 (A = 3.3 V, B = LC29H VDD_EXT 2.8 V): LC29H VOH min is
# 2.1 V, below the SF32 VIH of 2.31 V, and its inputs max out at 3.08 V. With VDD_EXT off both sides go Hi-Z.
LS = "mainboard:SN74LVC1T45"
for a, b, d in (("GNSS_RXD", "GNSS_RX_2V8", "+3V3"), ("GNSS_TXD", "GNSS_TX_2V8", "GND"),
                ("GNSS_PPS", "GNSS_PPS_2V8", "GND")):
    add(S, "U", LS, "SN74LVC1T45DBVR", "Package_TO_SOT_SMD:SOT-23-6", "C7843",
        {1: "+3V3", 2: "GND", 3: a, 4: b, 5: d, 6: "GNSS_2V8"}, grp="gnss")
    C(S, "100nF", "+3V3", grp="gnss")
# antenna: patch (or U.FL for testing) -> pi match -> RF_IN
add(S, "AE", "mainboard:Antenna_Feed", "双频陶瓷贴片 18x18（未选型）", "mainboard:GNSS_Patch_18x18", "",
    {1: "GNSS_ANT"}, grp="patch", key="patch")
add(S, "J", "Connector:Conn_Coaxial", "U.FL GNSS", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", "C5299419",
    {1: "GNSS_UFL", 2: "GND"}, grp="gnssrf", key="gufl")
strap("GNSS 天线", "贴片天线", S, "GNSS_ANT", "GNSS_M", grp="gnssrf")
strap("GNSS 天线", "U.FL", S, "GNSS_UFL", "GNSS_M", grp="gnssrf")
C(S, "DNP", "GNSS_M", dnp=True, grp="gnssrf", lcsc="")
add(S, "L", "Device:L", "0R 待调", "Inductor_SMD:L_0402_1005Metric", "C17168", {1: "GNSS_M", 2: "GNSS_RF"}, grp="gnssrf")
C(S, "DNP", "GNSS_RF", dnp=True, grp="gnssrf", lcsc="")

# ================================================================ sensors (传感器)
S = "sensors"
add(S, "U", "mainboard:LSM6DSV16X", "LSM6DSV16X", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "C5267406",
    {1: "GND", 2: "GND", 3: "GND", 4: "IMU_INT1", 5: "+3V3", 6: "GND", 7: "GND", 8: "+3V3", 9: None, 10: None,
     11: None, 12: "+3V3", 13: "I2C_SCL", 14: "I2C_SDA"}, grp="sens")
C(S, "100nF", "+3V3", grp="sens")
C(S, "100nF", "+3V3", grp="sens")
add(S, "U", "mainboard:BMP581", "BMP581", "Package_LGA:ST_HLGA-10_2x2mm_P0.5mm_LayoutBorder3x2y", "C5362283",
    {1: "+3V3", 2: "I2C_SCL", 3: "GND", 4: "I2C_SDA", 5: "GND", 6: "+3V3", 7: "GND", 8: "GND", 9: "GND",
     10: "+3V3"}, grp="sens")
C(S, "100nF", "+3V3", grp="sens")
C(S, "100nF", "+3V3", grp="sens")
add(S, "U", "mainboard:MMC5603NJ", "MMC5603NJ", "mainboard:WLP-4_0.8x0.8mm_P0.4mm", "C404328",
    {"A1": "GND", "A2": "I2C_SCL", "B1": "+3V3", "B2": "I2C_SDA"}, dnp=True, grp="sens")
C(S, "2.2uF", "+3V3", dnp=True, grp="sens")
R(S, "4.7k", "I2C_SCL", "+3V3", grp="sens")
R(S, "4.7k", "I2C_SDA", "+3V3", grp="sens")
# ambient light sensor on the B side (faces the rider, window in the nameplate). Model not chosen: pads are
# named after the signals until it is (PROTOTYPE U23). INT has no free PA, so the sensor is polled.
add(S, "U", "mainboard:ALS", "环境光传感器（未选型）", "mainboard:ALS_placeholder_2x2", "",
    {"VDD": "+3V3", "GND": "GND", "SCL": "I2C_SCL", "SDA": "I2C_SDA", "INT": None, "NC": None}, grp="als", key="als")
C(S, "100nF", "+3V3", grp="als")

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
for i in range(8):  # bus series resistors (BOM: 22-33R, tune on the board)
    R(S, "22R", f"LCD_D{i}", f"P_DB{i}", grp="lcd")
R(S, "22R", "LCD_CS", "P_CSX", grp="lcd")
R(S, "22R", "LCD_WR", "P_WRX", grp="lcd")  # 8080 8 bit only: PA05 went to K5, so no SPI straps (PROTOTYPE 3.4)
R(S, "22R", "LCD_DC", "P_DCX", grp="lcd")
R(S, "10k", "LCD_CS", "+3V3", grp="lcd")
R(S, "100k", "LCD_RST", "+3V3", grp="lcd")
C(S, "10uF", "+3V3", grp="lcd")
C(S, "100nF", "+3V3", grp="lcd")
# backlight TPS61169 from VSYS: 204 mV / 10R = 20.4 mA, 4 LEDs in series assumed (待核 U1)
add(S, "U", "mainboard:TPS61169", "TPS61169DCKR", "Package_TO_SOT_SMD:SOT-353_SC-70-5", "C71045",
    {5: "VSYS", 4: "BL_PWM", 2: "GND", 1: "BL_SW", 3: "LED_K"}, grp="bl")
add(S, "L", "Device:L", "10uH SWPA4018S100MT", "Inductor_SMD:L_Sunlord_SWPA4018S", "C83442",
    {1: "VSYS", 2: "BL_SW"}, grp="bl")
add(S, "D", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", {1: "LED_A", 2: "BL_SW"}, grp="bl")
C(S, "10uF", "VSYS", grp="bl")
C(S, "1uF 50V", "LED_A", fp=C0805, grp="bl")
R(S, "10R 1%", "LED_K", "GND", grp="bl", lcsc="")
R(S, "100k", "BL_PWM", "GND", grp="bl")
# keys K2-K4 on wake pins, K5 on PA05 (not a wake pin); 100k pull-up, pressed = low
for k in (2, 3, 4, 5):
    add(S, "SW", "Switch:SW_Push", SIDE_KEY, SIDE_KEY_FP, "", {1: f"KEY{k}", 2: "GND"}, grp=f"k{k}", key=f"k{k}")
    R(S, "100k", f"KEY{k}", "+3V3", grp=f"k{k}")

# ================================================================ ant (ANT+ 与扩展口)
S = "ant"
# TCA9535 (I2C 0x20, A0-A2 low): outputs only, INT not wired (PROTOTYPE 3.2). Power-up = all inputs, so every
# enable has a pull-down and both resets stay high-Z. PW pin order: TI SCPS201F figure 4-1. No internal pull-ups,
# so unused ports need ~10k to a rail (SCPS201F table 4-1 note 1): P10-P17 get one each.
TCA = {"P00": "GNSS_EN", "P01": "GNSS_RST", "P02": "ANT_PWR_EN", "P03": "ANT_nRST", "P04": "ANT_SLEEP",
       "P05": "ANT_nSUSPEND", "P06": "AMP_EN", "P07": "LED_DRV_EN", "INT": None, "A0": "GND", "A1": "GND", "A2": "GND",
       "GND": "GND", "VCC": "+3V3", "SCL": "I2C_SCL", "SDA": "I2C_SDA"}
TCA_PIN = {"INT": 1, "A1": 2, "A2": 3, **{f"P0{i}": 4 + i for i in range(8)}, "GND": 12,
           **{f"P1{i}": 13 + i for i in range(8)}, "A0": 21, "SCL": 22, "SDA": 23, "VCC": 24}
TCA.update({f"P1{i}": f"TCA_P1{i}" for i in range(8)})
add(S, "U", "mainboard:TCA9535", "TCA9535PWR", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", "C130204",
    {p: TCA.get(n) for n, p in TCA_PIN.items()}, grp="tca", key="tca")
C(S, "100nF", "+3V3", grp="tca")
for i in range(8):
    R(S, "10k", f"TCA_P1{i}", "GND", grp="tca")
# Garmin D52M (D52MD2M8IA) with the ANT network processor, async UART 115200 (research/ant-plus.md 4.1). Its own
# printed antenna sits at the board edge. Land pattern and keep-out not in hand (U22): pads are named after signals.
# Straps tie to the switched rail so nothing back-feeds the module while it is off.
add(S, "U", "mainboard:D52M", "D52MD2M8IA", "mainboard:Garmin_D52M_placeholder", "",
    {"VCC": "+3V3_ANT", "GND": "GND", "RXD0": "ANT_TXD", "TXD0": "ANT_RXD", "RTS": "ANT_RTS", "nRST": "ANT_nRST",
     "SLEEP": "ANT_SLEEP", "nSUSPEND": "ANT_nSUSPEND", "PORTSEL": "GND", "BR3": "+3V3_ANT", "BR2": "GND", "BR1": "GND",
     "SWDIO": "ANT_SWDIO", "SWDCLK": "ANT_SWDCLK"}, grp="ant", key="d52")
C(S, "1uF", "+3V3_ANT", grp="ant")
C(S, "100nF", "+3V3_ANT", grp="ant")
for n in ("ANT_SLEEP", "ANT_nSUSPEND"):  # default level per the D52 datasheet (U22): both pulls placed, none fitted
    R(S, "100k", n, "+3V3_ANT", dnp=True, grp="ant")
    R(S, "100k", n, "GND", dnp=True, grp="ant")
for n in ("ANT_SWDIO", "ANT_SWDCLK"):
    add(S, "TP", "Connector:TestPoint", n, "TestPoint:TestPoint_Pad_D1.0mm", "", {1: n}, grp="ant")

# ================================================================ light (光边与扬声器)
S = "light"
# light edge: 6 side-view RGB LEDs on the B side (2 per zone, design/light.md), sunk by one 18-channel I2C driver.
# Neither is chosen (U23): pads are named after signals. Anodes on VSYS: blue VF ~3 V plus sink headroom does not
# fit under 3V3. LEDn is lamp n of design/light.md section 1 (0-5: left shoulder low, high, top left, right, right
# shoulder high, low as the rider sees them); OUT 3n+1..3n+3 = its R, G, B.
add(S, "U", "mainboard:LED_DRV18", "18 通道 I2C LED 驱动（未选型）", "mainboard:LED_DRV18_placeholder_QFN24", "",
    {"VCC": "+3V3", "GND": "GND", "SCL": "I2C_SCL", "SDA": "I2C_SDA", "EN": "LED_DRV_EN",
     **{f"OUT{i + 1}": f"LED{i // 3}_{'RGB'[i % 3]}" for i in range(18)}}, grp="ledd", key="ledd")
C(S, "1uF", "+3V3", grp="ledd")
C(S, "100nF", "+3V3", grp="ledd")
C(S, "10uF", "VSYS", grp="ledd")
R(S, "100k", "LED_DRV_EN", "GND", grp="ledd")
for i in range(6):
    add(S, "D", "mainboard:LED_RGB_CA", "侧发光 RGB LED（未选型）", "mainboard:LED_RGB_SideView_placeholder", "",
        {"A": "VSYS", **{c: f"LED{i}_{c}" for c in "RGB"}}, grp="leds", key=f"led{i}")
# speaker: class-D amp fed by the SF32 audio DAC (DACP/DACN are dedicated pins), EN = TCA9535 P06. Amp not chosen
# (U23, U24): pads named after signals; add the gain parts its datasheet asks for. Speaker sits on the inner shell
# and reaches the board through two spring-contact pads.
add(S, "U", "mainboard:AMP", "D 类功放（未选型）", "mainboard:AMP_placeholder_DFN8", "",
    {"VDD": "VSYS", "GND": "GND", "INP": "AMP_INP", "INN": "AMP_INN", "OUTP": "SPK_P", "OUTN": "SPK_N", "EN": "AMP_EN"},
    grp="amp", key="amp")
C(S, "100nF", "AUD_P", "AMP_INP", grp="amp")
C(S, "100nF", "AUD_N", "AMP_INN", grp="amp")
C(S, "10uF", "VSYS", grp="amp")
C(S, "100nF", "VSYS", grp="amp")
R(S, "100k", "AMP_EN", "GND", grp="amp")
add(S, "J", "Connector_Generic:Conn_01x02", "扬声器触点", "mainboard:Speaker_Pads_2x2mm", "",
    {1: "SPK_P", 2: "SPK_N"}, grp="spk", key="spk")

STRAP_REFS = {r for g in STRAPS.values() for o in g.values() for r in o}
DEFAULT = {"BLE 天线": "板载 PCB 天线", "GNSS 天线": "贴片天线", "SD 上拉电源": "+3V3"}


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
            xs, ys = [q[0] for q in pos], [q[1] for q in pos]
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
        for l in ("Device", "Connector", "Connector_Generic", "Switch", "Transistor_FET", "power")]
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
              "电池三种接法：2 针电池 + 2 针 NTC 引线（默认），或 3 针带 NTC 电池（J3，默认不贴）。电池自带保护板时"
              "DW01A/FS8205A 不贴，BATN 经 0R 接地。",
              "C 编号下单前在嘉立创逐一核对；XUNPU 座暂用 HRO TYPE-C-31-M-12 封装占位，待按 XUNPU 规格书改。"],
    "mcu": ["BLE 天线图形暂用 TI SWRA117D 倒 F 天线占位，拿到思澈参考设计包后照抄（PROTOTYPE U8）。π 形匹配值待调。",
            "HW_ID：100k 上拉 + 下拉 R，v0.2 下拉 22k（0.60 V），档位表见 PROTOTYPE 12.3 节。晶振负载电容默认不贴。",
            "DACP/DACN 是音频专用脚，接光边与扬声器页的功放。PA05 = K5，PA20/PA28/PA29 = ANT 串口（PROTOTYPE 3.1）。"],
    "storage": ["SD NAND 型号未选，脚序按 microSD 顺序、LGA-8 6×8 mm 封装占位，选型后核对。",
                "PA13/PA15 上拉的电源二选一：+3V3 保证 SD NAND 断电时启动脚仍为高，但会经 IO 给断电的 SD NAND "
                "反灌；+3V3_SD 没有反灌，前提是启动 ROM 先拉高 PA21 再读 PA13（U14）。"],
    "gnss": ["LC29H 脚序按移远硬件设计手册 V1.3 图 4、表 6 核过；焊盘尺寸仍取第三方封装，待核（U2）。"
             "WAKEUP、D_SEL1/2 内部下拉，悬空 = UART1。RESET_N 内部上拉到 V_BCKP，不许外加上拉。",
             "电平：收、发、1PPS 三路都经 SN74LVC1T45（LC29H 的 VOH 最小 2.1 V，低于 SF32 的 VIH 2.31 V；"
             "输入最高 3.08 V）。B 侧电源取 LC29H 的 VDD_EXT（2.8 V），GNSS 断电时两侧高阻。",
             "使能和 RESET_N 接 TCA9535 P00、P01（ANT+ 与扩展口页）。贴片天线 18×18 未选型，馈针位置占位（U18、U23）。"],
    "ui": ["屏 45P 脚序按 ST7789 通用定义，全部待核（U1）。固定 8080 8 位：IM0–IM2、SDA 接地，RDX 接 VDDI，"
           "不再留 SPI 的 0R（PA05 给了 K5）。背光按 4 串 20.4 mA 设计，待核。",
           "5 个键都是板边侧按开关（型号待选，封装暂用 EVQP7C）。K5 接 PA05，不是唤醒脚。"],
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
            else:
                pad.SetAttribute(P.PAD_ATTRIB_SMD)
                pad.SetShape(P.PAD_SHAPE_ROUNDRECT if shape == "rr" else P.PAD_SHAPE_OVAL)
                if shape == "rr":
                    pad.SetRoundRectRadiusRatio(0.25)
                pad.SetLayerSet(P.PAD.SMDMask())
            f.Add(pad)
        bw, bh = body
        for layer, m in ((P.F_Fab, 0), (P.F_CrtYd, 0.25)):
            r = P.PCB_SHAPE(f, P.SHAPE_T_RECT)
            r.SetStart(P.VECTOR2I_MM(-bw / 2 - m, -bh / 2 - m))
            r.SetEnd(P.VECTOR2I_MM(bw / 2 + m, bh / 2 + m))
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
    fp("Speaker_Pads_2x2mm", "two spring-contact pads for the speaker", [(1, -2, 0, 2, 2, "rr"), (2, 2, 0, 2, 2, "rr")],
       (6.0, 2.0))


# ---------------------------------------------------------------- pcb
def read_netlist(path):
    """{net: [(ref, pin)]} from a KiCad s-expression netlist, in file order."""
    return {re.search(r'\(name "([^"]*)"', seg)[1]: re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', seg)
            for seg in open(path, encoding="utf-8").read().split("(net (code")[1:]}


BOARD = (100, 100, 50, 103.2)  # x, y, w, h (mm): forehead 22 + screen 69.2 + bottom 12 (PROTOTYPE 12.2)
SHOULDER = 12  # 45-degree shoulders: top edge 26 mm wide
# Front view (screen side, B) is the mirror of this F-side view: board x 150 is the rider's left.
OUTLINE = [(112, 100), (138, 100), (150, 112), (150, 203.2), (100, 203.2), (100, 112)]
SLOT = (119, 191.6, 134, 192.6)  # screen FPC folds from the B side through here to J8
KEEPOUT = {"BLE 天线净空": (100, 196.85, 118.2, 203.2), "D52M 天线净空（尺寸待核 U22）": (143.5, 190.5, 150, 203.2),
           "屏排线槽": (118.6, 191.2, 134.4, 193.0)}  # the router ignores edge clearance at the slot
# Placement regions (F side, x0 y0 x1 y1 in mm). Parts of a group are shelf-packed into their region by
# courtyard size; FIXED parts are placed first. Layout sketch: PROTOTYPE 12.2.
REGIONS = {
    "gnssrf": (114, 100.8, 136, 107.3), "gnss": (102.5, 112.5, 116.4, 124.6), "als": (104.5, 108.6, 113.5, 112.3),
    "gsw": (133.6, 112.5, 141.3, 125), "tca": (141.5, 112.5, 149.6, 125),
    "ledd": (104.3, 124.8, 112.3, 133.4), "k1": (143.9, 131.2, 149.6, 141), "k2": (104.3, 133.6, 112.3, 135.9),
    "chg": (104.3, 136.2, 118, 147.5), "bb": (118.3, 136.2, 130, 147.5), "gauge": (130.3, 136.2, 143.6, 141.5),
    "bat": (130.3, 141.8, 143.6, 150), "k5": (143.9, 155, 149.6, 158), "tp": (104.3, 147.8, 118, 152.8), "dbg": (104.3, 153, 118, 161.5),
    "sdsw": (118.3, 147.8, 130, 152.8), "k3": (104.3, 161.7, 107, 165), "k4": (107.2, 161.7, 110.3, 165),
    "mcu": (110.5, 160.5, 133.5, 170.5), "sd": (100.5, 165.2, 110.2, 182), "bl": (133.8, 150.3, 143.6, 166.2),
    "usb": (133.8, 166.5, 140.7, 178), "rf": (110.5, 179.5, 126.7, 185.8), "sens": (127, 179.8, 140.7, 185.8),
    "lcd": (100.5, 182.3, 116.6, 189.2), "ble": (100.5, 189.5, 116.5, 196.6), "asw": (133.4, 186, 143.2, 192.4),
    "amp": (118.3, 193, 126.5, 199.2), "ant": (126.8, 193, 135.2, 199.2),
}
FIXED = {  # key: (x, y, rot, side). Side keys stick 0.3 mm out of the board edge (PROTOTYPE 13.3 E1).
    "mcu": (122, 175, 180, "F"), "gnss": (125, 117.8, 270, "F"), "patch": (125, 111.8, 180, "B"),
    "usb": (145.8, 172, 90, "F"), "bleant": (114.4, 196.6, 180, "F"), "blesel": (114.4, 194.6, 270, "F"), "d52": (142.6, 197.9, 0, "F"),
    "lcd": (125, 188.8, 90, "F"), "bat2": (117, 130.5, 0, "F"), "ntc": (127, 130.5, 0, "F"), "bat3": (138, 130.5, 0, "F"),
    "k1": (147.95, 128, 90, "F"), "k5": (147.95, 152, 90, "F"), "k2": (102.05, 128, 270, "F"),
    "k3": (102.05, 160, 270, "F"), "k4": (125, 201.15, 0, "F"), "spk": (125, 197.5, 0, "B"), "als": (108.5, 114, 0, "B"),
    # light-edge LEDs on the B side along the shoulders and the top edge, light out through the board edge
    "led0": (145.08, 108.92, 135, "B"), "led1": (141.08, 104.92, 135, "B"), "led2": (131, 101.3, 180, "B"),
    "led3": (119, 101.3, 180, "B"), "led4": (108.92, 104.92, 225, "B"), "led5": (104.92, 108.92, 225, "B"),
}


def pcb(netlist):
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
    shelf = {}  # grp -> [x, y, row height]

    def box(f):
        cy = f.GetCourtyard(P.F_CrtYd if f.GetLayer() == P.F_Cu else P.B_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
        return [P.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]

    def load(fp):
        lib, name = fp.split(":")
        return P.FootprintLoad(os.path.join(HERE, NAME + ".pretty") if lib == NAME else
                               os.path.join(KICAD, "footprints", lib + ".pretty"), name)

    tall = {fp: (lambda bx: bx[3] - bx[1])(box(load(fp))) for fp in {p["fp"] for p in PARTS}}
    # fixed parts first, then each group tallest first (first-fit decreasing shelves)
    for p in sorted(PARTS, key=lambda q: (q["key"] not in FIXED, -tall[q["fp"]])):
        f = load(p["fp"])
        b.Add(f)
        f.SetReference(p["ref"])
        f.SetValue(p["val"])
        f.SetFPIDAsString(p["fp"])
        f.SetPosition(P.VECTOR2I_MM(0, 0))
        if p["key"] in FIXED:
            x, y, r, side = FIXED[p["key"]]
            if side == "B":
                f.Flip(f.GetPosition(), P.FLIP_DIRECTION_TOP_BOTTOM)
            f.SetOrientationDegrees(r)
            f.SetPosition(P.VECTOR2I_MM(x, y))
        else:
            x0_, y0_, x1_, y1_ = REGIONS[p["grp"]]
            cx, cy, rh = shelf.setdefault(p["grp"], [x0_, y0_, 0])
            l, t, rr, bt = box(f)
            w_, h_ = rr - l, bt - t
            if cx + w_ > x1_ and cx > x0_:
                cx, cy, rh = x0_, cy + rh + 0.3, 0
            if cy + h_ > y1_:
                print(f"warning: region {p['grp']} full at {p['ref']}")
            f.SetPosition(P.VECTOR2I_MM(cx - l, cy - t))
            shelf[p["grp"]] = [cx + w_ + 0.3, cy, max(rh, h_)]
        f.SetPath(P.KIID_PATH(f"/{uid('sheet', p['sheet'])}/{uid('sym', p['ref'])}"))
        f.SetSheetfile(p["sheet"] + ".kicad_sch")
        f.SetSheetname(dict(SHEETS)[p["sheet"]])
        f.SetField("LCSC", p["lcsc"])
        f.GetFieldByName("LCSC").SetVisible(False)
        f.SetDNP(p["dnp"])
        f.SetExcludedFromBOM(p["fp"].startswith(NOBOM))
        f.Value().SetVisible(False)
        f.Reference().SetLayer(P.F_Fab if f.GetLayer() == P.F_Cu else P.B_Fab)  # dense board: refs on fab
        f.Reference().SetTextSize(P.VECTOR2I_MM(0.5, 0.5))
        f.Reference().SetTextThickness(P.FromMM(0.08))
        f.Reference().SetPosition(f.GetPosition())
        for item in f.GraphicalItems():  # some library footprints carry a literal REF** on silk
            if isinstance(item, P.PCB_TEXT) and item.GetText() == "REF**":
                item.SetText("${REFERENCE}")
        for pad in f.Pads():
            n = padnet.get((p["ref"], pad.GetNumber()))
            if n:
                pad.SetNet(netobj[n])
    x0, y0, w, h = BOARD
    feed = next(pd for f in b.GetFootprints() for pd in f.Pads() if pd.GetNetname() == "BLE_ANT" and
                f.GetFPIDAsString().startswith("RF_Antenna"))
    sel = next(pd for pd in b.GetPads() if pd.GetNetname() == "BLE_ANT" and pd.GetParent() is not feed.GetParent())
    stub = P.PCB_TRACK(b)
    stub.SetStart(sel.GetPosition())
    stub.SetEnd(feed.GetPosition())
    stub.SetWidth(P.FromMM(ROUTE["RF"][0]))
    stub.SetLayer(P.F_Cu)
    stub.SetNet(netobj["BLE_ANT"])
    b.Add(stub)

    def poly(layer, pts, width=0.1):
        s = P.PCB_SHAPE(b, P.SHAPE_T_POLY)
        s.SetPolyPoints([P.VECTOR2I_MM(px, py) for px, py in pts])
        s.SetLayer(layer)
        s.SetWidth(P.FromMM(width))
        s.SetFilled(False)
        b.Add(s)

    poly(P.Edge_Cuts, OUTLINE)
    sx0, sy0, sx1, sy1 = SLOT
    poly(P.Edge_Cuts, [(sx0, sy0), (sx1, sy0), (sx1, sy1), (sx0, sy1)])
    poly(P.B_Fab, [(x0, 122), (x0 + w, 122), (x0 + w, 191.2), (x0, 191.2)])  # screen outline (B side)
    for text, x, y, layer in [("openride mainboard v0.2", 125, 140, P.F_Fab),
                              ("屏幕区（背面）50 x 69.2", 125, 160, P.B_Fab),
                              ("GNSS 贴片（背面）", 125, 121, P.B_SilkS)]:
        t = P.PCB_TEXT(b)
        t.SetText(text)
        t.SetPosition(P.VECTOR2I_MM(x, y))
        t.SetLayer(layer)
        t.SetTextSize(P.VECTOR2I_MM(1, 1))
        t.SetTextThickness(P.FromMM(0.15))
        if layer in (P.B_SilkS, P.B_Fab):
            t.SetMirrored(True)
        b.Add(t)

    def zone(layers, pts, net=None, keepout=False, name="", solid=False):
        z = P.ZONE(b)
        ls = P.LSET()
        for l in layers:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetZoneName(name)
        if keepout:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowCopperPour(True)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
        else:
            z.SetNet(netobj[net])
            z.SetLocalClearance(P.FromMM(0.2))
            z.SetMinThickness(P.FromMM(0.2))
            z.SetPadConnection(P.ZONE_CONNECTION_FULL if solid else P.ZONE_CONNECTION_THERMAL)
            z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in pts:
            o.Append(P.FromMM(px), P.FromMM(py))
        b.Add(z)

    cu = [P.F_Cu, P.In1_Cu, P.In2_Cu, P.B_Cu]
    inset = [(112.1, 100.3), (137.9, 100.3), (149.7, 112.1), (149.7, 202.9), (100.3, 202.9), (100.3, 112.1)]
    zone([P.In1_Cu], inset, "GND", name="GND")  # solid reference everywhere except the two antenna keep-outs
    zone([P.B_Cu], inset, "GND", name="GND_B", solid=True)  # under the patch and behind the screen
    # +3V3 plane stops above the FPC slot: nothing below it but the antennas, amp and D52M
    zone([P.In2_Cu], [pt if pt[1] < 190 else (pt[0], 191.2) for pt in inset], "+3V3", name="+3V3")
    for name, (kx0, ky0, kx1, ky1) in KEEPOUT.items():
        zone(cu, [(kx0, ky0), (kx1, ky0), (kx1, ky1), (kx0, ky1)], keepout=True, name=name)
    b.SetLayerType(P.In1_Cu, P.LT_POWER)  # planes only: the router keeps signals on F and B
    b.SetLayerType(P.In2_Cu, P.LT_POWER)
    b.GetDesignSettings().SetAuxOrigin(P.VECTOR2I_MM(x0, y0 + h))
    P.SaveBoard(os.path.join(HERE, NAME + ".kicad_pcb"), b)
    project()  # SaveBoard rewrites .kicad_pro with default rules; DRC then reports 90 clearance errors


# Nets the autorouter lays (PROTOTYPE 12.1): class -> (track width mm, nets). Everything else stays a ratsnest.
# GND and +3V3 are the In1/In2 planes: fanout() gives each of their pads a via (Freerouting 1.9 stalls on planes, so
# they never reach it). Widths: RF ~50 ohm microstrip over In1
# and USB ~90 ohm pair are estimates until the stack-up is fixed; MCU-side rails sit on 0.35 mm pitch pads.
ROUTE = {
    "RF": (0.36, ["BLE_RF", "BLE_ANT", "BLE_UFL", "GNSS_ANT", "GNSS_M", "GNSS_UFL", "GNSS_RF"]),
    "RF_PIN": (0.2, ["BRF_ANT"]),
    "USB": (0.2, ["USB_DP", "USB_DM"]),
    "POWER": (0.4, ["VBUS", "PMID", "VSYS", "BAT", "BATP", "CHG_SW", "BB_L1", "BB_L2"]),
    "RAIL": (0.3, ["+3V3_SD", "+3V3_GNSS", "+3V3_ANT", "CHG_REGN", "CHG_BTST", "GNSS_BCKP", "GNSS_2V8",
                   "LED_A", "BL_SW"]),
    "MCU_RAIL": (0.2, ["BUCK_LX", "BUCK_FB", "VDD_VOUT1", "VDD_VOUT2", "VDD_RET", "VDD_RTC", "VDD_SIP",
                        "FG_VDD"]),  # BQ27220 LDO cap on a 0.5 mm BGA: 0.3 mm does not get out
}
PLANES = ("GND", "+3V3")
VIA = (0.5, 0.2)  # diameter, drill: 0.15 ring + 0.1 clearance keeps the hole 0.25 mm from foreign copper


def fanout():
    """Give every SMD pad of a plane net a short track and a through via into its plane. Each candidate spot is
    checked against all copper on F and B (the via goes through both), holes, the board edge and the keep-outs;
    pads with no free spot are counted and left as ratsnest."""
    import math
    import pcbnew as P
    path = os.path.join(HERE, NAME + ".kicad_pcb")
    b = P.LoadBoard(path)
    mm, iu = P.ToMM, P.FromMM
    VIA_D, DRILL, CLR, HOLE_CLR, EDGE = *VIA, 0.105, 0.27, 0.45
    sides = (P.F_Cu, P.B_Cu)
    items = {l: [] for l in sides}  # (bbox mm, net code, shape)
    holes = []  # (x, y, r)

    def add(item, layer):
        bb = item.GetBoundingBox()
        items[layer].append(((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())),
                             item.GetNetCode(), item.GetEffectiveShape(layer)))

    for pad in b.GetPads():
        for l in sides:
            if pad.IsOnLayer(l):
                add(pad, l)
        if pad.GetDrillSizeX() > 0:
            holes.append((mm(pad.GetX()), mm(pad.GetY()), mm(pad.GetDrillSizeX()) / 2))
    for t in b.GetTracks():
        for l in sides:
            if t.IsOnLayer(l):
                add(t, l)
        if t.GetClass() == "PCB_VIA":
            holes.append((mm(t.GetX()), mm(t.GetY()), mm(t.GetDrillValue()) / 2))
    keepouts = [z for z in b.Zones() if z.GetIsRuleArea()]
    keepouts += [z for f in b.GetFootprints() for z in f.Zones() if z.GetIsRuleArea()]  # e.g. under the U.FL
    edges = [(OUTLINE[i], OUTLINE[i - 1]) for i in range(len(OUTLINE))]
    sx0, sy0, sx1, sy1 = SLOT
    slot = [(sx0, sy0), (sx1, sy0), (sx1, sy1), (sx0, sy1)]
    edges += [(slot[i], slot[i - 1]) for i in range(4)]

    def seg_dist(px, py, a, c):
        (ax, ay), (cx, cy) = a, c
        dx, dy = cx - ax, cy - ay
        t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - ax - t * dx, py - ay - t * dy)

    def inside(px, py, poly):
        n, c = len(poly), False
        for i in range(n):
            (x1, y1), (x2, y2) = poly[i], poly[i - 1]
            if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                c = not c
        return c

    def free(obj, layer, net, box):
        sh = obj.GetEffectiveShape(layer)
        for (l, t, r, bt), n, other in items[layer]:
            if n != net and l < box[2] + CLR and r > box[0] - CLR and t < box[3] + CLR and bt > box[1] - CLR:
                if sh.Collide(other, iu(CLR)):
                    return False
        return True

    placed = missed = 0
    for pad in b.GetPads():
        net = pad.GetNetname()
        if net not in PLANES or pad.GetAttribute() != P.PAD_ATTRIB_SMD:
            continue
        layer = P.F_Cu if pad.IsOnLayer(P.F_Cu) else P.B_Cu
        px, py = mm(pad.GetX()), mm(pad.GetY())
        bb = pad.GetBoundingBox()
        hw, hh = mm(bb.GetWidth()) / 2, mm(bb.GetHeight()) / 2
        fx, fy = mm(pad.GetParent().GetX()), mm(pad.GetParent().GetY())
        out = math.atan2(py - fy, px - fx) if (px, py) != (fx, fy) else 0
        dirs = sorted((math.radians(a) for a in range(0, 360, 45)), key=lambda a: -math.cos(a - out))
        big = min(hw, hh) >= 1.0  # exposed pads and the like take the via in the pad
        cands = [(px, py)] if big else []
        for a in dirs:
            reach = abs(math.cos(a)) * hw + abs(math.sin(a)) * hh
            cands += [(px + math.cos(a) * (reach + VIA_D / 2 + g), py + math.sin(a) * (reach + VIA_D / 2 + g))
                      for g in (0.15, 0.3, 0.5, 0.8)]
        width = min(0.25, 2 * min(hw, hh))
        for vx, vy in cands:
            if not inside(vx, vy, OUTLINE) or inside(vx, vy, slot) or                     min(seg_dist(vx, vy, a, c) for a, c in edges) < EDGE or                     any(math.hypot(vx - x, vy - y) < VIA_D / 2 + r + HOLE_CLR for x, y, r in holes) or                     any(z.Outline().Collide(P.VECTOR2I_MM(vx, vy), iu(VIA_D / 2 + 0.2)) for z in keepouts):
                continue
            via = P.PCB_VIA(b)
            via.SetPosition(P.VECTOR2I_MM(vx, vy))
            via.SetWidth(iu(VIA_D))
            via.SetDrill(iu(DRILL))
            via.SetNet(pad.GetNet())
            vbox = (vx - VIA_D / 2, vy - VIA_D / 2, vx + VIA_D / 2, vy + VIA_D / 2)
            if not all(free(via, l, pad.GetNetCode(), vbox) for l in sides):
                continue
            trk = None
            if not big:
                trk = P.PCB_TRACK(b)
                trk.SetStart(pad.GetPosition())
                trk.SetEnd(P.VECTOR2I_MM(vx, vy))
                trk.SetWidth(iu(width))
                trk.SetLayer(layer)
                trk.SetNet(pad.GetNet())
                tbox = (min(px, vx) - width, min(py, vy) - width, max(px, vx) + width, max(py, vy) + width)
                mid = P.VECTOR2I_MM((px + vx) / 2, (py + vy) / 2)
                if not free(trk, layer, pad.GetNetCode(), tbox) or                         any(z.Outline().Collide(mid, iu(width / 2 + 0.05)) for z in keepouts):
                    continue
                b.Add(trk)
                add(trk, layer)
            b.Add(via)
            for l in sides:
                add(via, l)
            holes.append((vx, vy, DRILL / 2))
            placed += 1
            break
        else:
            missed += 1
    P.SaveBoard(path, b)
    print(f"fanout: {placed} plane vias, {missed} pads without a free spot")


def project():
    cls = lambda name, w, prio: {
        "name": name, "clearance": 0.1, "track_width": w, "via_diameter": VIA[0], "via_drill": VIA[1],
        "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.15,
        "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "priority": prio,
        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
    pro = {
        "board": {"design_settings": {
            "defaults": {},
            "rules": {"min_clearance": 0.1, "min_track_width": 0.1, "min_via_diameter": 0.4,
                      "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.1,
                      "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.2,
                      "min_silk_clearance": 0.0, "min_text_height": 0.5, "min_text_thickness": 0.08},
            "track_widths": [], "via_dimensions": [], "diff_pair_dimensions": [], "drc_exclusions": []}},
        "meta": {"filename": NAME + ".kicad_pro", "version": 3},
        "net_settings": {"meta": {"version": 4},
                         "classes": [cls("Default", 0.15, 2147483647)]
                         + [cls(c, w, i) for i, (c, (w, _)) in enumerate(ROUTE.items())],
                         "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": c, "pattern": n} for c, (_, ns) in ROUTE.items()
                                               for n in ns]},
        "sheets": [[uid("root"), "Root"]] + [[uid("sheet", s), t] for s, t in SHEETS],
        "text_variables": {},
    }
    json.dump(pro, open(os.path.join(HERE, NAME + ".kicad_pro"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)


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
    elif step == "dsn":  # only the ROUTE nets go to the router; other pads become bare obstacles
        import pcbnew as P
        b = P.LoadBoard(os.path.join(HERE, NAME + ".kicad_pcb"))
        keep = {n for _, ns in ROUTE.values() for n in ns}
        for pad in b.GetPads():
            if pad.GetNetname() not in keep:
                pad.SetNetCode(0)
        for z in list(b.Zones()):
            if not z.GetIsRuleArea():
                b.Remove(z)
        assert P.ExportSpecctraDSN(b, sys.argv[2])
        text = open(sys.argv[2], encoding="utf-8").read()  # Freerouting 1.9 hangs on non-ASCII part values
        open(sys.argv[2], "w", encoding="ascii").write(re.sub(r"[^\x00-\x7f]+", "_", text))
    elif step == "fanout":
        fanout()
    elif step == "ses":
        import pcbnew as P
        path = os.path.join(HERE, NAME + ".kicad_pcb")
        b = P.LoadBoard(path)
        assert P.ImportSpecctraSES(b, sys.argv[2])
        P.SaveBoard(path, b)
    elif step == "zones":  # filling needs a board loaded from disk (crashes on the in-memory one)
        import pcbnew as P
        path = os.path.join(HERE, NAME + ".kicad_pcb")
        b = P.LoadBoard(path)
        P.ZONE_FILLER(b).Fill(b.Zones())
        P.SaveBoard(path, b)
