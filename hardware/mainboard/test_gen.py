"""Behaviour checks on the parts table that gen.py turns into the schematic and PCB.

Run with KiCad's python (build.sh does): python test_gen.py
"""
import itertools
import gen

# What each strap option must connect. Anything else merged through a fitted strap is a short.
EXPECT = {
    "板载 PCB 天线": [("BLE_RF", "BLE_ANT")], "U.FL": None,  # U.FL appears in two groups, resolved below
    "贴片天线": [("GNSS_ANT", "GNSS_M")], "+3V3": [("SD_PU", "+3V3")], "+3V3_SD": [("SD_PU", "+3V3_SD")],
    "8080 8 位": [("LCD_WR_S", "P_WRX"), ("LCD_DC_S", "P_DCX"), ("P_SDA", "GND"), ("IM12", "GND")],
    "SPI 4 线 8 位": [("LCD_WR_S", "P_DCX"), ("LCD_DC_S", "P_WRX"), ("PA05_LCD", "P_SDA"), ("IM12", "+3V3")],
}
BY_GROUP = {("BLE 天线", "U.FL"): [("BLE_RF", "BLE_UFL")], ("GNSS 天线", "U.FL"): [("GNSS_UFL", "GNSS_M")]}
PART = {p["ref"]: p for p in gen.PARTS}
STRAP_NETS = {n for r in gen.STRAP_REFS for n in PART[r]["nets"].values()}


def expect(group, option):
    return BY_GROUP.get((group, option)) or EXPECT[option]


def joined(pairs):
    """find(net) -> representative net after joining every (a, b) pair."""
    root = {}

    def find(n):
        while root.get(n, n) != n:
            n = root[n]
        return n
    for a, b in pairs:
        root[find(a)] = find(b)
    return find


def partition(pairs):
    find = joined(pairs)
    return {frozenset(m for m in STRAP_NETS if find(m) == find(n)) for n in STRAP_NETS}


def wired(refs):
    return partition((PART[r]["nets"]["1"], PART[r]["nets"]["2"]) for r in refs)


def choices():
    groups = list(gen.STRAPS)
    for opts in itertools.product(*(gen.STRAPS[g] for g in groups)):
        yield dict(zip(groups, opts))


def test_every_strap_choice_wires_as_intended():
    for c in choices():
        assert wired(gen.fitted(c)) == partition(p for g, o in c.items() for p in expect(g, o)), c


def test_default_fits_exactly_the_default_straps():
    fitted = {r for r in gen.STRAP_REFS if not PART[r]["dnp"]}
    assert fitted == gen.fitted(gen.DEFAULT)
    assert set(gen.DEFAULT) == set(gen.STRAPS)


def test_every_net_reaches_two_pins():
    lonely = {n: v for n, v in gen.nets().items() if len(v) < 2}
    assert not lonely, lonely


def test_refs_unique_and_pins_exist():
    refs = [p["ref"] for p in gen.PARTS]
    assert len(refs) == len(set(refs))
    for p in gen.PARTS:
        assert set(p["nets"]) == set(gen.pins_of(p["sym"])), p["ref"]


def test_mcu_pins_follow_the_prototype_table():
    """PROTOTYPE §3.1: every PA has exactly one function and the fixed LCD/SDIO/USB pins sit where the chip needs them."""
    u1 = next(p for p in gen.PARTS if p["key"] == "mcu")["nets"]
    fixed = {0: "LCD_RST", 2: "LCD_TE", 3: "LCD_CS", 4: "LCD_WR", 6: "LCD_DC", 7: "LCD_D0", 8: "LCD_D1",
             37: "LCD_D2", 39: "LCD_D3", 40: "LCD_D4", 41: "LCD_D5", 42: "LCD_D6", 43: "LCD_D7",
             12: "SD_D2", 13: "SD_D3", 14: "SD_CLK", 15: "SD_CMD", 16: "SD_D0", 17: "SD_D1", 35: "USB_DP",
             36: "USB_DM", 22: "XTAL32K_XI", 23: "XTAL32K_XO", 21: "SD_PWR_EN"}
    for pa, net in fixed.items():
        assert u1[str(gen.PA_PIN[pa])] == net, pa
    assert len(set(gen.PA_PIN.values())) == 45


def test_gnss_logic_pins_reach_the_mcu_only_through_level_shifters():
    """LC29H VOH min 2.1 V < SF32 VIH 2.31 V and its inputs max out at 3.08 V (Quectel HW design V1.3, table 6)."""
    find = joined((p["nets"]["1"], p["nets"]["2"]) for p in gen.PARTS  # fitted resistors and inductors conduct
                  if not p["dnp"] and p["sym"] in ("Device:R", "Device:L"))
    gnss = next(p for p in gen.PARTS if p["key"] == "gnss")["nets"]
    mcu = {find(n) for n in gen.PA.values()}
    for pin in ("3", "20", "21"):  # 1PPS, TXD1, RXD1
        assert find(gnss[pin]) not in mcu, pin
        shifter = [p for p in gen.PARTS if p["val"] == "SN74LVC1T45DBVR" and p["nets"]["4"] == gnss[pin]]
        assert len(shifter) == 1 and not shifter[0]["dnp"] and shifter[0]["nets"]["6"] == gnss["7"], pin


def test_i2c_addresses_do_not_collide():
    # address pins: LSM6DSV16X SA0 (pin 1) low = 0x6A, BMP581 SDO (pin 5) low = 0x46; fixed 0x55, 0x6B
    imu = next(p for p in gen.PARTS if p["val"] == "LSM6DSV16X")["nets"]["1"]
    baro = next(p for p in gen.PARTS if p["val"] == "BMP581")["nets"]["5"]
    addrs = [0x6A if imu == "GND" else 0x6B, 0x46 if baro == "GND" else 0x47, 0x55, 0x6B]
    assert len(addrs) == len(set(addrs)), addrs


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
