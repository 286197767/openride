"""Fit checks against the v0.2 PCB: every board part (courtyard x height), the battery, screen and speaker sit in
the cavity without touching the shell, the posts, the bosses or each other; plungers stop just short of their
switches; LED light reaches the light edge through clear windows and turns at its reflector, and dividers keep
the three zones apart; nothing solid or metal sits over the 2.4 GHz antenna keepouts; the ambient light
sensor and the barometer vent see out through shell and nameplate; the speaker outlet leaves the front chamber
downward and the back chamber is sealed and big enough; the seal rings the cavity with every screw outside it;
outer parts clear the shell and lock onto it. Run: python test_fit.py"""
import math

import cadquery as cq

import board as B
import enclosure as E
from params import (BATTERY, FIT, KEY_GAP, LE_T, MOUNT_NECK_D, MOUNT_TAB_SPAN, NP_THIN, OUTLET, SCREW_HEAD_D,
                    SCREW_PITCH_MAX, SEAL_CORD, SEAL_GROOVE_D, SEAL_GROOVE_W, SPK_BACK_MIN, VENT)

EPS = 1e-3  # mm3
P = E.parts()
ITEMS = {n: s for n, _, s in E.placed(P)}
SHELL = ("front_shell", "back_cover", *[f"plunger_{k}" for k in B.KEY_NETS])
INSIDE = ("board", "battery", "screen", "speaker", *[n for n in ITEMS if n.startswith("part_")])


def overlap(a, b):
    i = a.intersect(b)
    return i.val().Volume() if i.solids().vals() else 0.0


def ray(p0, d, length, dia=0.3):
    return E.cyl(dia, p0, d, length)


def test_inside_parts_clear_shell_and_each_other():
    bb = {n: ITEMS[n].val().BoundingBox() for n in INSIDE}
    for n in INSIDE:
        for m in SHELL:
            assert overlap(ITEMS[n], ITEMS[m]) < EPS, f"{n} hits {m}"
    names = list(INSIDE)
    for i, n in enumerate(names):
        for m in names[i + 1:]:
            a, b = bb[n], bb[m]
            if a.xmax < b.xmin or b.xmax < a.xmin or a.ymax < b.ymin or b.ymax < a.ymin or a.zmax < b.zmin or b.zmax < a.zmin:
                continue
            if {n, m} & {"board"} and (n.startswith("part_") or m.startswith("part_")):
                continue  # parts sit on the board by construction
            assert overlap(ITEMS[n], ITEMS[m]) < EPS, f"{n} hits {m}"


def test_shell_and_outer_parts_do_not_overlap():
    names = [n for n in ITEMS if n not in INSIDE]
    for i, n in enumerate(names):
        for m in names[i + 1:]:
            assert overlap(ITEMS[n], ITEMS[m]) < EPS, f"{n} hits {m}"


def test_inside_parts_in_cavity():
    cav = E.prism(E.face(E.wire(FIT)), E.Z_SEAM, E.Z_FRONT_IN)
    for n in INSIDE:
        v = ITEMS[n].val().Volume()
        assert abs(overlap(ITEMS[n], cav) - v) < EPS, f"{n} sticks out of the cavity"


def test_battery_only_behind_the_screen():
    b = ITEMS["battery"].val().BoundingBox()
    s = ITEMS["screen"].val().BoundingBox()
    assert b.ymax <= s.ymax and b.ymin >= s.ymin, "battery foil under the GNSS forehead or the antenna end"
    assert abs(b.zlen - BATTERY[2]) < 1e-6


def test_plungers_stop_short_of_switches():
    for k in B.KEY_NETS:
        (px, py, _), a = E.key_frame(k)
        bb = ITEMS[f"plunger_{k}"].val().BoundingBox()
        tip = {(1, 0, 0): bb.xmax, (-1, 0, 0): -bb.xmin, (0, 1, 0): bb.ymax}[a]
        sw = B.key(k)["courtyard"]
        act = {(1, 0, 0): min(x for x, _ in sw), (-1, 0, 0): -max(x for x, _ in sw), (0, 1, 0): min(y for _, y in sw)}[a]
        assert abs(act - tip - KEY_GAP) < 0.01, f"{k}: tip {tip:.2f}, actuator {act:.2f}"


def test_led_light_reaches_light_edge_and_turns():
    le, shell = ITEMS["light_edge"], ITEMS["front_shell"]
    for zone, leds in E.ZONES.items():
        for i in leds:
            p = B.led(i)["at"]
            f, n, _ = E.edge_frame(p)
            wall_out = FIT + E.WALL + E.END_EXT * max(n[1], 0)   # board edge to shell outer face
            start = (f[0] + n[0] * 0.5, f[1] + n[1] * 0.5, E.Z_LED)
            path = ray(start, (n[0], n[1], 0), wall_out - 0.6)
            assert overlap(path, shell) < EPS, f"LED{i}: no window in the shell"
            into = ray((f[0] + n[0] * (wall_out + 0.1), f[1] + n[1] * (wall_out + 0.1), E.Z_LED), (n[0], n[1], 0), LE_T * 0.4)
            assert abs(overlap(into, le) - into.val().Volume()) < 0.01, f"LED{i}: light edge not in front of the window"
            past = ray((f[0] + n[0] * (wall_out + LE_T * 0.6), f[1] + n[1] * (wall_out + LE_T * 0.6), E.Z_LED),
                       (n[0], n[1], 0), LE_T * 0.3)
            assert overlap(past, le) < EPS, f"LED{i}: reflector face not where the light meets it"
            assert overlap(ITEMS[f"window_{zone}"], path.union(ray(start, (n[0], n[1], 0), 1.5, 0.3))) > 0, \
                f"LED{i}: clear strip not over the window"


def test_dividers_separate_zones():
    """light.md 1: the three zones are light-tight. Each divider slot lies between the neighbouring zones' LEDs
    and is empty at LED height."""
    corners = sorted(E.zone_corners(), key=lambda cn: cn[0][0])   # left shoulder / top, then top / right shoulder
    for (c, n), (a, b) in zip(corners, (("left", "top"), ("top", "right"))):
        t = (-n[1], n[0])
        side = {z: {math.copysign(1, (B.led(i)["at"][0] - c[0]) * t[0] + (B.led(i)["at"][1] - c[1]) * t[1])
                    for i in E.ZONES[z]} for z in (a, b)}
        assert len(side[a]) == len(side[b]) == 1 and side[a] != side[b], f"divider not between {a} and {b}"
        m = (c[0] + n[0] * (LE_T - E.LE_DIVIDER) / 2, c[1] + n[1] * (LE_T - E.LE_DIVIDER) / 2)
        gap = E.oriented_box(m, n, t, LE_T - E.LE_DIVIDER - 0.2, E.LE_DIVIDER - 0.2, E.Z_LED - 0.5, E.Z_LED + 0.5)
        assert overlap(gap, ITEMS["light_edge"]) < EPS, f"no divider slot between {a} and {b}"


def test_antenna_clearance_free_of_plastic_and_metal():
    """No shell structure, speaker or battery in the column over the 2.4 GHz antenna keepouts (BLE and D52M)."""
    zones = {k: v for k, v in B.keepouts().items() if "天线净空" in k}
    assert len(zones) == 2, sorted(zones)
    for k, pts in zones.items():
        col = E.prism(E.face(cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in pts], close=True)), E.Z_SEAM, E.Z_FRONT_IN)
        for n in ("front_shell", "back_cover", "speaker", "battery"):
            assert overlap(col, ITEMS[n]) < EPS, f"{n} in {k}"


def test_part_without_courtyard_is_refused():
    real = B.parts
    B.parts = lambda: [{"fp": "Package_X", "ref": "U99", "side": "F", "courtyard": []}]
    try:
        E.board_parts()
    except AssertionError as e:
        assert "U99" in str(e)
    else:
        raise AssertionError("a part with a height and no courtyard was skipped")
    finally:
        B.parts = real


def test_light_edge_hooks_engage_notches():
    for sx in (-1, 1):
        h = E.hook(sx)
        assert overlap(h, E.notch(sx)) > 0.5 * h.val().Volume(), "hook not in its notch"


def test_screen_fpc_wraps_clear_of_shell_and_parts():
    """The panel FPC folds round the board edge onto the F side into J8: nothing solid in its path (envelope from
    the panel back, round the edge, to the connector face; bend radius ~1.5 mm, length 待核 with the datasheet)."""
    env = E.fpc_wrap()
    for n in (*SHELL, "battery"):
        assert overlap(env, ITEMS[n]) < EPS, f"FPC path hits {n}"
    for n in ITEMS:
        if n.startswith("part_"):
            assert overlap(env, ITEMS[n]) < EPS, f"FPC path hits {n}"


def test_window_follows_active_area():
    """Outline drawing: active area 3.31 mm below the module top, centred left-right. The aperture shows all of it."""
    ap = E.box(E.AP_W - 0.01, E.AP_H - 0.01, E.Z_FRONT_IN, E.Z_FRONT, 0, E.ACTIVE_Y)
    active = E.box(E.ACTIVE[0], E.ACTIVE[1], E.Z_FRONT_IN, E.Z_FRONT, 0, E.SCREEN_Y + E.SCREEN[1] / 2 - E.ACTIVE_TOP - E.ACTIVE[1] / 2)
    assert abs(overlap(active, ITEMS["front_shell"])) < EPS, "front wall covers part of the active area"
    assert overlap(ap, ITEMS["front_shell"]) < EPS


def test_als_and_vent_see_out():
    stack = [ITEMS[n] for n in ("front_shell", "nameplate", "light_edge")]
    ax, ay = B.als()["at"]
    for name, (x, y), z0 in (("ALS", (ax, ay), E.Z_BOARD_B + 0.8), ("vent", VENT[:2], E.Z_FRONT_IN - 0.2)):
        r = ray((x, y, z0), (0, 0, 1), E.Z_NP + 3 - z0, 1.0)
        for s in stack:
            assert overlap(r, s) < EPS, f"{name} blocked"
    # the light-shield tube rings the sensor all the way from board to front wall
    tube = E.cyl(10, (ax, ay, E.Z_BOARD_B + 0.5), (0, 0, 1), 0.5)
    ring = tube.intersect(ITEMS["front_shell"])
    assert ring.solids().vals() and len(ring.faces("%CYLINDER").vals()) >= 2, "no light shield round the ALS"


def test_nameplate_thin_over_patch():
    xs, ys = zip(*B.patch()["courtyard"])
    col = E.box(max(xs) - min(xs), max(ys) - min(ys), 0, 99, (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
    area = (max(xs) - min(xs)) * (max(ys) - min(ys))
    assert overlap(col, ITEMS["nameplate"]) / area <= NP_THIN + 0.01


def test_speaker_outlet_and_chambers():
    L, w, offs, deg = OUTLET
    a = math.radians(deg)
    assert 10 <= deg <= 45, "outlet must slope down toward the rider (rain runs out)"
    axis = (0, -math.sin(a), math.cos(a))
    for dy in offs:
        p0 = (E.SPEAKER_XY[0], E.SPEAKER_XY[1] + dy, E.Z_FRONT_IN - 0.1)
        assert overlap(ray(p0, axis, (E.FRONT_T + 1) / math.cos(a)), ITEMS["front_shell"]) < EPS, "outlet blocked"
    lens = ITEMS["lens"].val().BoundingBox()
    exit_y = E.SPEAKER_XY[1] + max(offs) - E.FRONT_T * math.tan(a) + w
    assert exit_y < lens.ymin, "outlet under the lens"
    v = E.speaker_back_chamber().val().Volume() / 1000
    assert v >= SPK_BACK_MIN, f"back chamber {v:.2f} cm3"
    # the vent is outside both speaker chambers
    x0, x1, ytop, _ = E.SPK_RIM
    assert not (x0 <= VENT[0] <= x1 and VENT[1] <= ytop)


def test_seal_lands_on_shell_and_rings_cavity():
    shell, cover, g = ITEMS["front_shell"], ITEMS["back_cover"], E.seal_groove()
    groove = g.intersect(cq.Workplane().box(300, 300, SEAL_GROOVE_D, centered=(True, True, False))
                         .translate((0, 0, E.Z_SEAM - SEAL_GROOVE_D)))
    assert overlap(groove, cover) < EPS, "groove not cut into the cover"
    up = groove.translate((0, 0, SEAL_GROOVE_D))
    assert abs(overlap(up, shell) - up.val().Volume()) < 0.01, "seal groove under the cavity or outside the shell"
    inside = E.seal_inside(E.Z_SEAM - 1, E.Z_SEAM + 1)
    holes = [E.cyl(max(E.INSERT_D, SCREW_HEAD_D), (x, y, E.Z_SEAM - 1), (0, 0, 1), 2) for x, y in E.SCREWS]
    for (x, y), h in zip(E.SCREWS, holes):
        assert overlap(h, inside) < EPS, f"screw ({x:.1f}, {y:.1f}) inside the seal"
    opening = E.prism(E.face(E.wire(FIT + 0.5)), E.Z_SEAM, E.Z_SEAM + 0.2).cut(shell)
    for h in holes:
        opening = opening.cut(h)
    assert abs(overlap(opening, inside) - opening.val().Volume()) < 0.01, "cavity leaks past the seal"


def test_seal_squeeze_and_fill():
    """Face-seal cord: 15-35 % squeeze, and the squeezed cord fills under 90 % of the groove."""
    assert 0.15 <= 1 - SEAL_GROOVE_D / SEAL_CORD <= 0.35
    assert math.pi / 4 * SEAL_CORD ** 2 < 0.9 * SEAL_GROOVE_W * SEAL_GROOVE_D


def test_screws_clamp_seal_all_round():
    pts = sorted(E.SCREWS, key=lambda p: math.atan2(p[1], p[0]))
    gaps = [math.dist(pts[i], pts[i - 1]) for i in range(len(pts))]
    assert max(gaps) <= SCREW_PITCH_MAX, f"{max(gaps):.1f} mm of seal between two screws"


def test_usb_opening_faces_the_receptacle():
    ux, uy = B.usb()["at"]
    side = -1 if ux < 0 else 1
    r = ray((side * (E.BOARD_W / 2 - 1), uy, E.Z_USB), (side, 0, 0), 10, 3.0)
    assert overlap(r, ITEMS["front_shell"]) < EPS


def test_mount_tabs_overhang_neck():
    m = E.mount().val().BoundingBox()
    assert abs(m.xlen - MOUNT_TAB_SPAN) < 0.01 and abs(m.ylen - MOUNT_NECK_D) < 0.01


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
