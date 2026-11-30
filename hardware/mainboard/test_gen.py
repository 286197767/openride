"""Behaviour checks on the parts table that gen.py turns into the schematic and PCB.

Run with KiCad's python (build.sh does): python test_gen.py
"""
import itertools
import gen

# What each strap option must connect. Anything else merged through a fitted strap is a short.
EXPECT = {
    "板载 PCB 天线": [("BLE_RF", "BLE_ANT")], "U.FL": None,  # U.FL appears in two groups, resolved below
    "贴片天线": [("GNSS_ANT", "GNSS_M")], "+3V3": [("SD_PU", "+3V3")], "+3V3_SD": [("SD_PU", "+3V3_SD")],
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


def by_key(key):
    return next(p for p in gen.PARTS if p["key"] == key)["nets"]


def conducting(*syms):
    """find(net) after joining the two ends of every fitted part of these symbols"""
    return joined((p["nets"]["1"], p["nets"]["2"]) for p in gen.PARTS if not p["dnp"] and p["sym"] in syms)


def test_mcu_pins_follow_the_prototype_table():
    """PROTOTYPE §3.1: every PA has exactly one function and sits where the table puts it."""
    u1 = by_key("mcu")
    table = {0: "LCD_RST", 1: "BL_PWM", 2: "LCD_TE", 3: "LCD_CS", 4: "LCD_WR", 5: "KEY5", 6: "LCD_DC", 7: "LCD_D0",
             8: "LCD_D1", 9: "GNSS_RXD", 10: "GNSS_TXD", 11: "GNSS_PPS", 12: "SD_D2", 13: "SD_D3", 14: "SD_CLK",
             15: "SD_CMD", 16: "SD_D0", 17: "SD_D1", 18: "DBG_RXD", 19: "DBG_TXD", 20: "ANT_TXD", 21: "SD_PWR_EN",
             22: "XTAL32K_XI", 23: "XTAL32K_XO", 24: "KEY2", 25: "KEY3", 26: "KEY4", 27: "VBUS_DET", 28: "ANT_RXD",
             29: "ANT_RTS", 30: "I2C_SCL", 31: "CHG_INT", 32: "HW_ID", 33: "I2C_SDA", 34: "PWR_KEY", 35: "USB_DP",
             36: "USB_DM", 37: "LCD_D2", 38: "IMU_INT1", 39: "LCD_D3", 40: "LCD_D4", 41: "LCD_D5", 42: "LCD_D6",
             43: "LCD_D7", 44: "FG_GPOUT"}
    assert {pa: u1[str(gen.PA_PIN[pa])] for pa in range(45)} == table
    assert len(set(gen.PA_PIN.values())) == 45 and len(set(table.values())) == 45
    assert (u1["37"], u1["36"]) == ("AUD_P", "AUD_N")  # DACP/DACN feed the speaker amp


def test_ant_uart_crosses_over():
    d52 = by_key("d52")
    assert (d52["RXD0"], d52["TXD0"], d52["RTS"]) == ("ANT_TXD", "ANT_RXD", "ANT_RTS")


def test_expander_ports_follow_the_prototype_table():
    """PROTOTYPE §3.2: TCA9535 powers up as inputs, so each enable needs a pull-down and each reset stays
    open-drain (no pull-up, the LC29H one is internal to V_BCKP). It has no internal pull-ups, so every unused
    port is tied to a rail through a resistor (TI SCPS201F table 4-1 note 1)."""
    tca = by_key("tca")
    ports = {gen.TCA_PIN[f"P0{i}"]: n for i, n in enumerate(
        ("GNSS_EN", "GNSS_RST", "ANT_PWR_EN", "ANT_NRST", "ANT_SLEEP", "ANT_NSUSPEND", "AMP_EN", "LED_DRV_EN"))}
    assert {p: tca[str(p)] for p in ports} == ports
    pulls = {}
    for p in gen.PARTS:
        if p["sym"] == "Device:R" and not p["dnp"]:
            a, b = p["nets"]["1"], p["nets"]["2"]
            pulls.setdefault(a, set()).add(b)
            pulls.setdefault(b, set()).add(a)
    for en in ("GNSS_EN", "ANT_PWR_EN", "AMP_EN", "LED_DRV_EN"):
        assert pulls.get(en) == {"GND"}, en
    for rst in ("GNSS_RST", "ANT_NRST"):
        assert rst not in pulls, rst
    for i in range(8):
        spare = tca[str(gen.TCA_PIN[f"P1{i}"])]
        assert pulls.get(spare) in ({"GND"}, {"+3V3"}) and len(gen.nets()[spare]) == 2, f"P1{i}"


def test_ant_module_only_sees_its_switched_rail():
    """A D52M pin tied to an always-on rail would back-feed the module while its load switch is off."""
    d52 = by_key("d52")
    assert set(d52.values()) & {"+3V3", "VSYS", "VBUS", "BAT"} == set()
    assert d52["VCC"] == "+3V3_ANT"
    for p in gen.PARTS:
        if p["sym"] == "Device:R" and set(p["nets"].values()) & {"ANT_SLEEP", "ANT_NSUSPEND"}:
            assert set(p["nets"].values()) & {"+3V3_ANT", "GND"}, p["ref"]


def test_gnss_logic_pins_reach_the_mcu_only_through_level_shifters():
    """LC29H VOH min 2.1 V < SF32 VIH 2.31 V and its inputs max out at 3.08 V (Quectel HW design V1.3, table 6)."""
    find = conducting("Device:R", "Device:L")
    gnss = by_key("gnss")
    mcu = {find(n) for n in gen.PA.values()}
    for pin in ("3", "20", "21"):  # 1PPS, TXD1, RXD1
        assert find(gnss[pin]) not in mcu, pin
        shifter = [p for p in gen.PARTS if p["val"] == "SN74LVC1T45DBVR" and p["nets"]["4"] == gnss[pin]]
        assert len(shifter) == 1 and not shifter[0]["dnp"] and shifter[0]["nets"]["6"] == gnss["7"], pin


def test_i2c_addresses_do_not_collide():
    """Address pins: LSM6DSV16X SA0 (pin 1) low = 0x6A, BMP581 SDO (pin 5) low = 0x46, TCA9535 A2..A0 add to 0x20;
    BQ27220 0x55, BQ25622E 0x6B and MMC5603NJ 0x30 are fixed. LED driver and light sensor are not chosen yet (3.3)."""
    imu = next(p for p in gen.PARTS if p["val"] == "LSM6DSV16X")["nets"]["1"]
    baro = next(p for p in gen.PARTS if p["val"] == "BMP581")["nets"]["5"]
    tca = by_key("tca")
    a = sum((tca[str(gen.TCA_PIN[f"A{i}"])] != "GND") << i for i in range(3))  # GND = 0; any other net taken as 1
    addrs = [0x6A if imu == "GND" else 0x6B, 0x46 if baro == "GND" else 0x47, 0x20 + a, 0x55, 0x6B, 0x30]
    assert len(addrs) == len(set(addrs)), addrs
    on_bus = [p for p in gen.PARTS if "I2C_SDA" in p["nets"].values() and p["sym"] != "Device:R" and p["key"] != "mcu"]
    assert len(on_bus) == len(addrs) + 2, [p["ref"] for p in on_bus]  # + LED driver, light sensor; new device: add it


def test_speaker_amp_is_ac_coupled_to_the_dac():
    """The amp inputs reach DACP/DACN only through a capacitor and are off until P06 is driven."""
    amp = by_key("amp")
    assert conducting("Device:R", "Device:L")(amp["INP"]) not in ("AUD_P", "AUD_N")
    caps = {frozenset(p["nets"].values()) for p in gen.PARTS if p["sym"] == "Device:C" and not p["dnp"]}
    assert {frozenset(("AUD_P", amp["INP"])), frozenset(("AUD_N", amp["INN"]))} <= caps
    assert amp["EN"] == "AMP_EN"


def test_light_edge_channels_map_one_to_one():
    """18 driver outputs, each to exactly one LED colour (design/light.md: 6 LEDs x RGB)."""
    drv = by_key("ledd")
    outs = [drv[f"OUT{i}"] for i in range(1, 19)]
    leds = [p["nets"] for p in gen.PARTS if p["sym"] == "mainboard:LED_RGB_CA"]
    assert len(leds) == 6 and sorted(outs) == sorted(n[c] for n in leds for c in "RGB")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
