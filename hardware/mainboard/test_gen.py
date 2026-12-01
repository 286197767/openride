"""Behaviour checks on the parts table that gen.py turns into the schematic and PCB.

Run with KiCad's python (build.sh does): python test_gen.py
"""
import itertools
import gen

# What each strap option must connect. Anything else merged through a fitted strap is a short.
EXPECT = {
    "板载 PCB 天线": [("BLE_RF", "BLE_ANT")], "U.FL": None,  # U.FL appears in two groups, resolved below
    "贴片天线": [("GNSS_ANT", "GNSS_M")], "+3V3": [("SD_PU", "+3V3")], "+3V3_SD": [("SD_PU", "+3V3_SD")],
    "电池自带保护": [("BATN", "GND")], "板上 DW01A": [],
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
    """research/ant-plus.md 4.1: PORTSEL low = async UART, BR3/BR2/BR1 = 1-0-0 = 115200 bps (D52 DS table 14)."""
    d52 = by_key("d52")
    find = conducting("Device:R")
    assert tuple(map(find, (d52["RXD0"], d52["TXD0"], d52["RTS"]))) == tuple(map(find, ("ANT_TXD", "ANT_RXD", "ANT_RTS")))
    assert (d52["PORTSEL"], d52["BR2"], d52["BR1"]) == ("GND", "GND", "GND") and d52["BR3"] == d52["VCC"]


def pulls():
    """{net: {nets it reaches through one fitted resistor}}"""
    out = {}
    for p in gen.PARTS:
        if p["sym"] == "Device:R" and not p["dnp"]:
            a, b = p["nets"]["1"], p["nets"]["2"]
            out.setdefault(a, set()).add(b)
            out.setdefault(b, set()).add(a)
    return out


def test_keys_idle_high_and_press_to_ground():
    """PROTOTYPE 2.7: K2-K5 100k pull-ups, pressed = low (wake pins rely on them in Hibernate); the power key
    reaches PA34 inverted and pulled down, so released = low."""
    pull = pulls()
    for k in (2, 3, 4, 5):
        sw = by_key(f"k{k}")
        assert set(sw.values()) == {f"KEY{k}_SW", "GND"} and pull.get(f"KEY{k}") == {"+3V3", f"KEY{k}_SW"}, k
        tvs = [p for p in gen.PARTS if p["sym"] == "Device:D_TVS" and set(p["nets"].values()) == {f"KEY{k}_SW", "GND"}]
        assert len(tvs) == 1 and not tvs[0]["dnp"], k  # ESD clamp at the switch (emc F18)
    assert set(by_key("k1").values()) == {"PWRKEY_N", "GND"} and "+3V3" in pull.get("PWRKEY_N", ())
    assert pull.get("PWR_KEY") == {"GND"}


def test_hw_id_reads_v02():
    """PROTOTYPE 12.3: HW_ID = 1M over 220k for v0.2 (0.60 V, same ratio as the old 100k/22k); firmware maps it to
    hw-v0.2."""
    rs = {p["val"] for p in gen.PARTS if p["sym"] == "Device:R" and not p["dnp"] and "HW_ID" in p["nets"].values()}
    assert rs == {"1M", "220k"}
    assert pulls()["HW_ID"] == {"+3V3", "GND"}


def test_expander_ports_follow_the_prototype_table():
    """PROTOTYPE §3.2: TCA9535 powers up as inputs, so each enable needs a pull-down and each reset stays
    open-drain (no pull-up, the LC29H one is internal to V_BCKP). It has no internal pull-ups, so every unused
    port is tied to a rail through a resistor (TI SCPS201F table 4-1 note 1)."""
    tca = by_key("tca")
    ports = {gen.TCA_PIN[f"P0{i}"]: n for i, n in enumerate(
        ("GNSS_EN", "GNSS_RST", "ANT_PWR_EN", "ANT_nRST", "ANT_SLEEP", "ANT_nSUSPEND", "AMP_EN", "LED_DRV_EN"))}
    assert {p: tca[str(p)] for p in ports} == ports
    pulls_ = pulls()
    for en in ("GNSS_EN", "ANT_PWR_EN", "AMP_EN", "LED_DRV_EN"):
        assert pulls_.get(en) == {"GND"}, en
    for rst in ("GNSS_RST", "ANT_nRST"):
        assert rst not in pulls_, rst
    for i in range(8):
        spare = tca[str(gen.TCA_PIN[f"P1{i}"])]
        assert pulls_.get(spare) in ({"GND"}, {"+3V3"}), f"P1{i}"
        assert len(gen.nets()[spare]) == (3 if spare == "BB_MODE" else 2), f"P1{i}"
    assert by_key("bb")["2"] == "BB_MODE" and pulls_["BB_MODE"] == {"GND"}  # power-save until firmware asks for PWM


def test_ant_module_only_sees_its_switched_rail():
    """A D52M pin tied to an always-on rail would back-feed the module while its load switch is off."""
    d52 = by_key("d52")
    assert set(d52.values()) & {"+3V3", "VSYS", "VBUS", "BAT"} == set()
    assert conducting("Device:R")(d52["VCC"]) == conducting("Device:R")("+3V3_ANT")
    for p in gen.PARTS:
        if p["sym"] == "Device:R" and set(p["nets"].values()) & {"ANT_SLEEP", "ANT_nSUSPEND"}:
            assert set(p["nets"].values()) & {d52["VCC"], "GND"}, p["ref"]


def test_gnss_logic_pins_reach_the_mcu_only_through_level_shifters():
    """LC29H VOH min 2.1 V < SF32 VIH 2.31 V and its inputs max out at 3.08 V (Quectel HW design V1.3, table 6)."""
    find = conducting("Device:R", "Device:L")
    gnss = by_key("gnss")
    mcu = {find(n) for n in gen.PA.values()}
    for pin in ("3", "20", "21"):  # 1PPS, TXD1, RXD1
        assert find(gnss[pin]) not in mcu, pin
        shifter = [p for p in gen.PARTS if p["val"] == "SN74LVC1T45DBVR" and find(p["nets"]["4"]) == find(gnss[pin])]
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
    on_bus = [p for p in gen.PARTS if "I2C_SDA" in p["nets"].values() and p["sym"] not in ("Device:R", "Connector:TestPoint")
              and p["key"] != "mcu"]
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
    assert outs == [by_key(f"led{n}")[c] for n in range(6) for c in "RGB"]  # OUT 3n+1..3n+3 = lamp n


def test_light_edge_lamps_sit_in_light_md_order():
    """design/light.md section 1: lamp 0-5 run left shoulder bottom to top, top edge left to right, right shoulder
    top to bottom as the rider sees them. Rider's left is +x (PROTOTYPE 12.2 draws the F side)."""
    at = [gen.FIXED[f"led{n}"] for n in range(6)]
    assert all(a[0] > b[0] for a, b in zip(at, at[1:]))
    assert at[0][1] > at[1][1] and at[5][1] > at[4][1] and all(p[3] == "F" for p in at)  # single-sided assembly


def test_board_protection_and_its_bypass_are_never_both_fitted():
    """pi F16: DW01A/FS8205A and the BATN-GND 0R are alternatives; fitting both shorts the protection MOSFETs."""
    prot = [p for p in gen.PARTS if p["val"] in gen.PROTECTION]
    on_board = gen.DEFAULT["电池保护"] == "板上 DW01A"
    assert len(prot) == 2 and all(p["dnp"] != on_board for p in prot)
    assert all(PART[r]["dnp"] == on_board for r in gen.STRAPS["电池保护"]["电池自带保护"])


def test_gauge_senses_through_kelvin_taps():
    """BQ27220 SLUSCB7A p15: SRP/SRN Kelvin to the shunt pads, BAT Kelvin to the pack. Each sense net reaches only
    its gauge ball, a net tie sitting on the named pad, and filter caps; no power current flows in it."""
    nets = gen.nets()
    gauge = by_key("gauge")
    shunt = by_key("shunt")
    want = {"C1": shunt["1"], "C2": shunt["2"], "C3": by_key("bat2")["1"]}
    for ball, power in want.items():
        sense = gauge[ball]
        refs = {r for r, _ in nets[sense]}
        ties = [r for r in refs if PART[r]["fp"] == gen.NETTIE]
        assert len(ties) == 1 and set(PART[ties[0]]["nets"].values()) == {sense, power}, ball
        assert all(PART[r]["sym"] in ("Device:C", "Device:NetTie_2") or PART[r]["key"] == "gauge" for r in refs), ball
        key, pad = gen.TIES[ties[0]]
        assert by_key(key)[pad] == power, ball


def test_every_listed_net_has_a_test_point():
    """dft F9/F12: bring-up and ANT+ debug need these nets on pads."""
    tps = {p["nets"]["1"] for p in gen.PARTS if p["sym"] == "Connector:TestPoint"}
    assert set(gen.TEST_NETS) <= tps and "GND" in tps


def test_placeholder_parts_hang_off_a_0r_cut():
    """dft F10: every part whose pads are only placeholders (未选型) and the 3V3 regulator output reach their supply
    through a fitted 0R or a load switch that is off at power-up, so a wrong pad cannot short a rail before it is checked."""
    zero = {frozenset(p["nets"].values()) for p in gen.PARTS if p["sym"] == "Device:R" and p["val"] == "0R"
            and not p["dnp"]}
    rails = {"+3V3", "VSYS"}
    for p in gen.PARTS:
        if "未选型" in p["val"] and not p["dnp"] and p["fp"].startswith("mainboard:") and "Patch" not in p["fp"]:
            for net in set(p["nets"].values()) - {"GND", None}:
                assert net not in rails, (p["ref"], net)
            supply = [n for n in p["nets"].values() if any(frozenset((n, r)) in zero for r in rails)
                      or n in ("+3V3_SD", "+3V3_GNSS", "+3V3_ANT")]  # load-switch outputs, off at power-up
            assert supply, p["ref"]
    assert frozenset(("BB_OUT", "+3V3")) in zero


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
