"""Every STRAPS choice wires the panel as intended and shorts nothing else.

Run with KiCad's python (build.sh does): python test_straps.py
"""
import itertools
import gen

# What each option must connect, by net. Anything else merged through 0R is a short.
EXPECT = {
    "8080 8 位": [("P_WRX", "DK_WRX"), ("P_DCX", "DK_DCX"), ("P_RDX", "DK_RDX"), ("P_SDA", "GND"), ("IM12", "GND")],
    "SPI 4 线 8 位": [("P_DCX", "DK_WRX"), ("P_WRX", "DK_DCX"), ("P_SDA", "DK_RDX"), ("P_RDX", "+3V3"), ("IM12", "+3V3")],
    "转接板 TPS61169": [("LED_A", "BL_OUT"), ("LED_K", "BL_FB")],
    "开发板 AW9962": [("LED_A", "DK_LEDA"), ("LED_K", "DK_LEDK")],
    "J3 接 PA01": [],
    "常亮": [("BL_CTRL", "+3V3")],
}
ZERO = {ref: nets for ref, _, val, _, _, nets, _, _ in gen.PARTS if val == "0R"}
NETS = {n for nets in ZERO.values() for n in nets.values()}


def partition(pairs):
    root = {n: n for n in NETS}

    def find(n):
        while root[n] != n:
            n = root[n]
        return n
    for a, b in pairs:
        root[find(a)] = find(b)
    return {frozenset(m for m in NETS if find(m) == find(n)) for n in NETS}


def wired(refs):
    return partition((ZERO[r]["1"], ZERO[r]["2"]) for r in refs)


def intended(choice):
    return partition(p for o in choice.values() for p in EXPECT[o])


def choices():
    groups = list(gen.STRAPS)
    for opts in itertools.product(*(gen.STRAPS[g] for g in groups)):
        yield dict(zip(groups, opts))


def test_every_choice_wires_as_intended():
    for c in choices():
        assert wired(gen.fitted(c)) == intended(c), c


def test_every_zero_ohm_is_a_strap():
    assert set(ZERO) == gen.STRAP_REFS


def test_default_is_a_choice_and_sets_dnp():
    assert gen.DEFAULT in list(choices())
    assert gen.DNP == gen.STRAP_REFS - gen.fitted(gen.DEFAULT)
    assert gen.DNP.isdisjoint(gen.fitted(gen.DEFAULT))


def test_mixing_two_options_of_a_group_is_caught():
    for g, opts in gen.STRAPS.items():
        a, b = list(opts)
        both = gen.fitted(gen.DEFAULT) | opts[a] | opts[b]
        if opts[a] and opts[b]:
            assert wired(both) not in (intended({**gen.DEFAULT, g: a}), intended({**gen.DEFAULT, g: b})), g


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
