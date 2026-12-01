"""Fit checks for one case (OPENRIDE_CASE=28 or 35; build.sh runs both): every board and adapter part (courtyard x
height), the battery, screen and speaker sit in the cavity without touching the shell, the posts, the bosses or each
other; keys sit proud and stop just short of their switches, side keys in mirrored pairs; LED light reaches the light
block through clear windows and a white cavity, the ribs fill the cavity up to the cover, each zone lights evenly
enough with 12 pads and with the 6 fitted; the light block and nameplate are flush with the shell, the rail locates the
block with the set clearance, the hidden snaps engage the ribs; nothing solid or metal sits over the sensor hub's
antenna; the ambient light sensor and the barometer vent see out; the speaker outlet leaves the front chamber
downward, mirrored with the light sensor window; the radial seal rings the cavity with both screws outside it; the
two screws pass the mount and the cover into their inserts; the mount matches the Garmin quarter-turn.
Run: python test_fit.py"""
import math

import cadquery as cq

import board as B
import enclosure as E
from params import (ANT_CLEAR_BAT, ANT_CLEAR_GNSS, BATTERY, C, FIT, INSERT_L, KEY_GAP, KEY_PROUD, LE_CT,
                    LE_D_MIN, LE_RAIL, LE_RIB_T, LE_SLOT, LE_UNIFORM, LE_UNIFORM_FIT, MOUNT_BASE, MOUNT_NECK_D,
                    MOUNT_NECK_H, MOUNT_TAB_SPAN, MOUNT_TAB_T, MOUNT_TAB_W, NP_T, OUTLET, SCREW_HEAD_H, SCREW_L,
                    SEAL_CS, SEAL_GAP, SEAL_GROOVE_D, SEAL_GROOVE_W, SNAP_D, SNAP_EPS_MAX, SPK_BACK_MIN, VENT)

EPS = 1e-3  # mm3
TOUCH = 0.01     # mm: part against part, courtyards that touch (legal in place.py) may meet this deep after rounding
P = E.parts()
ITEMS = {n: s for n, _, s in E.placed(P)}
KEYS = [f"key_{k}" for k in B.KEY_NETS]
SCREWS = [n for n in ITEMS if n.startswith("screw_")]
SHELL = ("front_shell", "back_cover", *KEYS, *SCREWS)
INSIDE = ("board", "adapter", "battery", "screen", "speaker", "fpc_antenna",
          *[n for n in ITEMS if n.startswith(("part_", "adp_"))])


def overlap(a, b):
    i = a.intersect(b)
    return i.val().Volume() if i.solids().vals() else 0.0


def full(a, b, tol=0.01):
    """a lies entirely inside b."""
    return abs(overlap(a, b) - a.val().Volume()) < tol * max(1.0, a.val().Volume())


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
            if {n, m} & {"adapter"} and (n.startswith("adp_") or m.startswith("adp_")):
                continue
            i = ITEMS[n].intersect(ITEMS[m])
            if i.solids().vals() and i.val().Volume() >= EPS:
                ib = i.val().BoundingBox()
                assert min(ib.xlen, ib.ylen, ib.zlen) < TOUCH, f"{n} hits {m}"


def test_shell_and_outer_parts_do_not_overlap():
    names = [n for n in ITEMS if n not in INSIDE]
    for i, n in enumerate(names):
        for m in names[i + 1:]:
            assert overlap(ITEMS[n], ITEMS[m]) < EPS, f"{n} hits {m}"


def test_inside_parts_in_cavity():
    cav = E.prism(E.face(E.wire(FIT)), E.Z_SEAM, E.Z_FRONT_IN)
    for n in INSIDE:
        assert full(ITEMS[n], cav, 1e-4), f"{n} sticks out of the cavity"


def test_battery_only_behind_the_screen():
    b = ITEMS["battery"].val().BoundingBox()
    s = ITEMS["screen"].val().BoundingBox()
    assert b.ymax <= s.ymax and b.ymin >= s.ymin, "battery foil under the GNSS forehead or the antenna end"
    assert abs(b.zlen - BATTERY[2]) < 1e-6


def test_keys_proud_and_stop_short_of_switches():
    """D3: each cap stands KEY_PROUD out of the wall at rest, its stem ends KEY_GAP short of the switch actuator."""
    for k in B.KEY_NETS:
        (px, py, _), a = E.key_frame(k)
        bb = ITEMS[f"key_{k}"].val().BoundingBox()
        lo = {(1, 0, 0): bb.xmin, (-1, 0, 0): -bb.xmax, (0, 1, 0): bb.ymin}[a]
        hi = {(1, 0, 0): bb.xmax, (-1, 0, 0): -bb.xmin, (0, 1, 0): bb.ymax}[a]
        face = px * a[0] + py * a[1]
        assert abs(face - lo - KEY_PROUD) < 0.01, f"{k}: cap {face - lo:.2f} proud"
        act = E.key_actuator(k)
        assert abs(act - hi - KEY_GAP) < 0.01, f"{k}: tip {hi:.2f}, actuator {act:.2f}"


def test_side_keys_mirrored():
    """D5: every side key has a twin on the other side at the same height (body centre line x = 0)."""
    side = {k: E.key_side(k) for k in B.KEY_NETS}
    left = sorted(B.key(k)["at"][1] for k in side if side[k] == "left")
    right = sorted(B.key(k)["at"][1] for k in side if side[k] == "right")
    assert len(left) == len(right) and all(abs(a - b) < 0.1 for a, b in zip(left, right)), (left, right)


def test_led_light_reaches_light_block():
    blk, shell = ITEMS["light_block"], ITEMS["front_shell"]
    for zone, leds in E.ZONES.items():
        for i in leds:
            p = B.led(i)["at"]
            assert E.zone_of(p[0]) == zone, f"LED{i} is not under its zone"
            f, n, _ = E.edge_frame(p)
            start = (f[0] + n[0] * 0.5, f[1] + n[1] * 0.5, E.Z_LED)
            through = E.D_RW - 0.5 - 0.05
            assert overlap(ray(start, (n[0], n[1], 0), through), shell) < EPS, f"LED{i}: no window in the shell"
            e, _ = E.led_entry(i)
            across = ray((e[0] + n[0] * 0.05, e[1] + n[1] * 0.05, E.Z_LED), (n[0], n[1], 0), E.D_OUT - E.D_RW)
            assert overlap(across, shell) < EPS, f"LED{i}: shell in the light cavity"
            assert overlap(across, blk) > 0, f"LED{i}: light block not in front of the window"
            assert overlap(ITEMS[f"window_{zone}"], ray(start, (n[0], n[1], 0), E.D_RW)) > 0, \
                f"LED{i}: clear strip not over the window"


def test_led_to_cover_distance():
    """light-uniformity.md: LED centre to the cover's outer face at least LE_D_MIN (2 LEDs per zone)."""
    assert E.Z_FRONT - E.Z_LED >= LE_D_MIN, E.Z_FRONT - E.Z_LED


def test_ribs_fill_cavity_up_to_the_cover():
    """light-uniformity F5: each rib fills the cavity's cross-section and touches the cover's inner faces (no gap,
    no interference); the cover has no slit there (C1 pending)."""
    blk, shell = ITEMS["light_block"], ITEMS["front_shell"]
    yi, yo = E.TOP_Y + E.D_RW, E.TOP_Y + E.D_OUT - LE_CT     # recessed wall face, cover side's inner face at x = X_RIB
    for sx in (-1, 1):
        xs = sorted((sx * (E.X_RIB - LE_RIB_T / 2 + SNAP_D + 0.15), sx * (E.X_RIB + LE_RIB_T / 2 - 0.05)))
        x0, x1 = xs                              # the rib beside its snap notch
        core = E.span(x0, x1, yi + 0.05, yo - 0.05, E.LE_Z0 + 0.05, E.Z_CAV1 - 0.05)
        assert full(core, shell), f"rib at x {sx * E.X_RIB:.1f} not solid across the cavity"
        assert overlap(core, blk) < EPS
        for probe in (E.span(x0, x1, yi + 0.05, yo - 0.05, E.Z_CAV1 - 0.02, E.Z_CAV1),      # just under the cover
                      E.span(x0, x1, yo - 0.02, yo, E.LE_Z0 + 0.05, E.Z_CAV1 - 0.05)):      # just inside its side
            assert full(probe, shell), f"gap between rib {sx} and the cover"
        for probe in (E.span(x0, x1, yi + 0.05, yo - 0.05, E.Z_CAV1, E.Z_CAV1 + 0.02),
                      E.span(x0, x1, yo, yo + 0.02, E.LE_Z0 + 0.05, E.Z_CAV1 - 0.05)):
            assert full(probe, blk), f"cover not on rib {sx}"


def test_light_uniform_in_each_zone():
    """PROTOTYPE 13.4: every zone meets its floor with all 12 pads and with the 6 fitted (the two outer pads of each
    zone); the top zone gains from its inner pair."""
    assert E.FITTED == {0, 3, 4, 7, 8, 11}, sorted(E.FITTED)
    u12, u6 = E.uniformity(), E.uniformity(E.FITTED)
    assert all(u12[z] >= LE_UNIFORM[z] for z in u12), u12
    assert all(u6[z] >= LE_UNIFORM_FIT[z] for z in u6), u6
    assert u12["top"] >= 1.2 * u6["top"], (u12["top"], u6["top"])


def test_light_block_and_nameplate_flush():
    """D1: the light block's outer side and front continue the shell's (it fills the outer skin over the forehead and
    nothing of it lies outside the body outline); the nameplate's face is the same front plane."""
    blk = ITEMS["light_block"]
    body = E.prism(E.face(E.outer_wire()), 0, E.Z_FRONT)
    assert full(blk, body, 1e-4), "light block sticks out of the body outline"
    skin = E.prism(E.face(E.outer_wire(), [E.outer_wire().offset2D(-0.3, "arc")[0]]), E.LE_Z0 + 0.05, E.Z_FRONT - 1.2) \
        .intersect(E.half_plane_y(E.LE_Y0 + 1.0, 0, 99))
    assert full(skin, blk), "step between light block and outline"
    front = E.prism(E.face(E.wire(E.D_OUT - 1.5), [E.wire(E.D_RW - E.LE_LIP + 0.05)]), E.Z_FRONT - 0.05, E.Z_FRONT) \
        .intersect(E.half_plane_y(E.TOP_Y, 0, 99))
    assert full(front, blk), "light block front not on the front plane"
    for n in ("light_block", "nameplate", "front_shell"):
        assert abs(ITEMS[n].val().BoundingBox().zmax - E.Z_FRONT) < 1e-6, f"{n} front not at z {E.Z_FRONT}"
    np_ = ITEMS["nameplate"].val().BoundingBox()
    assert abs(np_.zlen - NP_T) < 1e-6


def test_rail_locates_block_with_clearance():
    """The floor rail's outer face and the cover's inner face are LE_SLOT apart all round the forehead."""
    blk, shell = ITEMS["light_block"], ITEMS["front_shell"]
    z0, z1 = E.LE_Z0 + 0.05, E.LE_Z0 + LE_RAIL[1] - 0.05
    y_corner = E.SHOULDER_Y + E.D_OUT * math.sqrt(2) - E.OUT_D   # outline's shoulder corner: cavity above it
    keep = E.half_plane_y(y_corner + 2.0, 0, 99).cut(E.box(2 * E.X_RIB + 4, 400, -99, 99))   # away from the ribs

    def ring(a, b):
        return E.prism(E.face(E.ci_wire(b), [E.ci_wire(a)]), z0, z1).intersect(keep)
    assert full(ring(-LE_SLOT - 0.03, -LE_SLOT - 0.005), shell), "rail face not at LE_SLOT inside the cover"
    assert overlap(ring(-LE_SLOT + 0.005, -0.005), shell) < EPS and overlap(ring(-LE_SLOT + 0.005, -0.005), blk) < EPS
    assert full(ring(0.005, 0.03), blk), "cover's inner face not where the rail expects it"


def test_snaps_hidden_and_engage_ribs():
    """Each tab's hook sits in its rib notch when fitted and would overlap the uncut rib by SNAP_D (the tab's
    deflection while pressing on); the tab is inside the cavity (not visible); bending strain under the limit."""
    shell = ITEMS["front_shell"]
    for sx, rib in zip((-1, 1), E.ribs()):
        t = E.snap_tab(sx)
        assert overlap(t, shell) < EPS, "hook hits the shell"
        inter = t.intersect(rib).val().BoundingBox()
        assert abs(inter.xlen - SNAP_D) < 0.02, f"hook interference {inter.xlen:.2f}, want {SNAP_D}"
        cav = E.prism(E.face(E.ci_wire(), [E.wire(E.D_RW)]), E.LE_Z0, E.Z_CAV1 + 0.02)
        assert full(t.intersect(E.slab(-99, E.Z_CAV1 - 0.01)), cav), "snap tab outside the cavity"
    eps, _, _ = E.snap_numbers()
    assert eps <= SNAP_EPS_MAX, f"snap strain {eps:.4f}"


def test_antenna_clear_of_plastic_and_metal():
    """No shell structure, screw, speaker or battery in the column over the sensor hub's antenna (from the E73
    footprint, and any 天线净空 zone on the board); the module's FPC antenna keeps its distances (PROTOTYPE 2.7)."""
    for k, pts in E.antenna_columns():
        col = E.prism(E.face(cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in pts], close=True)), E.Z_SEAM, E.Z_FRONT_IN)
        for n in ("front_shell", "back_cover", "speaker", "battery", *SCREWS):
            hit = col.intersect(ITEMS[n])
            if n == "back_cover" and hit.solids().vals():
                # exception: the seal spigot runs round the whole cavity edge, so it passes under the strip's outer
                # end, 7 mm below the module and inside the side wall's own reach; a gap in it would be a leak
                hit = hit.cut(E.prism(E.face(E.seal_off(0), [E.seal_off(-E.SEAL_GAP - E.SPIGOT_T - 0.01)]), 0, E.Z_SPIGOT))
            assert not hit.solids().vals() or hit.val().Volume() < EPS, f"{n} in {k}"
    a, bat = ITEMS["fpc_antenna"].val().BoundingBox(), ITEMS["battery"].val().BoundingBox()
    assert bat.ymin - a.ymax >= ANT_CLEAR_BAT, f"FPC antenna {bat.ymin - a.ymax:.1f} mm from the battery"
    assert B.patch()["at"][1] - E.PATCH / 2 - a.ymax >= ANT_CLEAR_GNSS, "FPC antenna too close to the GNSS patch"


def test_hub_antenna_found_from_footprint():
    """The antenna strip is the top 5.2 mm of the E73 body and runs to the board edge on the module's side."""
    x0, y0, x1, y1 = B.hub_antenna()
    hub = next(p for p in B.parts() if "E73" in p["fp"])
    xs, ys = zip(*hub["courtyard"])
    assert abs(y1 - (max(ys) - 0.25)) < 1e-6 and abs(y1 - y0 - 5.2) < 1e-6
    edge = [x for x, _ in B.outline()]
    assert min(edge) in (x0,) or max(edge) in (x1,), "strip does not reach the board edge"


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


def test_screen_fpc_wraps_clear_of_shell_and_parts():
    """The panel FPC reaches the adapter's connector (short case round the board edge, long case straight down past
    the board): nothing solid in its path (bend radius ~1.5 mm, length 待核 with the datasheet)."""
    env = E.fpc_wrap()
    for n in (*SHELL, "battery"):
        assert overlap(env, ITEMS[n]) < EPS, f"FPC path hits {n}"
    for n in ITEMS:
        if n.startswith("part_"):
            assert overlap(env, ITEMS[n]) < EPS, f"FPC path hits {n}"


def test_window_follows_active_area():
    """Outline drawing: active area below the module top by ACTIVE_TOP, centred left-right. The aperture shows it."""
    ap = E.box(E.AP_W - 0.01, E.AP_H - 0.01, E.Z_FRONT_IN, E.Z_FRONT, 0, E.ACTIVE_Y)
    active = E.box(E.ACTIVE[0], E.ACTIVE[1], E.Z_FRONT_IN, E.Z_FRONT, 0, E.SCREEN_Y + E.SCREEN[1] / 2 - E.ACTIVE_TOP - E.ACTIVE[1] / 2)
    assert abs(overlap(active, ITEMS["front_shell"])) < EPS, "front wall covers part of the active area"
    assert overlap(ap, ITEMS["front_shell"]) < EPS


def test_als_sees_out():
    ax, ay = B.als()["at"]
    z0 = E.als_base() + 0.8
    r = ray((ax, ay, z0), (0, 0, 1), E.Z_FRONT + 3 - z0, 1.0)
    for n in ("front_shell", "nameplate", "light_block"):
        assert overlap(r, ITEMS[n]) < EPS, "ALS blocked"
    # the light-shield tube rings the sensor all the way from board to front wall
    tube = E.cyl(10, (ax, ay, E.Z_FRONT_IN - 0.6), (0, 0, 1), 0.5)
    ring = tube.intersect(ITEMS["front_shell"])
    assert ring.solids().vals() and len(ring.faces("%CYLINDER").vals()) >= 2, "no light shield round the ALS"


def test_vent_hidden_and_open():
    """D5: the vent hole goes through the sealed wall into the membrane pocket; the membrane covers it; the nameplate
    hides it; air reaches the light cavity along the groove with nothing in the way."""
    x, y = E.vent_xy()
    shell, np_ = ITEMS["front_shell"], ITEMS["nameplate"]
    hole = ray((x, y, E.Z_FRONT_IN - 0.2), (0, 0, 1), E.Z_NPF - E.Z_FRONT_IN + 0.1, VENT[2] - 0.2)
    assert overlap(hole, shell) < EPS, "vent hole blocked"
    assert full(E.cyl(VENT[2] + 0.4, (x, y, E.Z_NPF - VENT[4]), (0, 0, 1), VENT[4] - 0.01), ITEMS["vent_membrane"]), \
        "membrane does not cover the hole"
    assert overlap(ray((x, y, E.Z_NPF), (0, 0, 1), 3, 1.0), np_) > 0, "vent visible: not under the nameplate"
    gw, gd = 1.5 - 0.2, 0.3 - 0.05
    path = E.span(x - gw / 2, x + gw / 2, y + VENT[3] / 2, E.TOP_Y + E.D_RW + 0.1, E.Z_NPF - gd, E.Z_NPF - 0.01)
    down = E.span(x - gw / 2, x + gw / 2, E.TOP_Y + E.D_RW + 0.03, E.TOP_Y + E.D_CAV0 - 0.03, E.Z_CAV1 - 0.3, E.Z_NPF - 0.01)
    for n in ("front_shell", "nameplate", "light_block"):
        assert overlap(path, ITEMS[n]) < EPS and overlap(down, ITEMS[n]) < EPS, f"vent air path blocked by {n}"
    x0, x1, ytop, _ = E.SPK_RIM
    assert not (x0 <= x <= x1 and y <= ytop), "vent in a speaker chamber"


def test_nameplate_thin_over_patch():
    xs, ys = zip(*B.patch()["courtyard"])
    col = E.box(max(xs) - min(xs), max(ys) - min(ys), 0, 99, (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
    area = (max(xs) - min(xs)) * (max(ys) - min(ys))
    assert overlap(col, ITEMS["nameplate"]) / area <= 0.8 + 0.01


def test_speaker_outlet_and_chambers():
    L, w, offs, deg = OUTLET
    a = math.radians(deg)
    assert 10 <= deg <= 45, "outlet must slope down toward the rider (rain runs out)"
    axis = (0, -math.sin(a), math.cos(a))
    for dy in offs:
        for dx in (-L / 2 + 0.3, L / 2 - 0.3):
            p0 = (E.OUTLET_X + dx, E.SPEAKER_XY[1] + dy, E.Z_FRONT_IN - 0.1)
            assert overlap(ray(p0, axis, (E.FRONT_T + 1) / math.cos(a)), ITEMS["front_shell"]) < EPS, "outlet blocked"
    sx, sy, _ = E.SPEAKER
    assert abs(E.OUTLET_X - E.SPEAKER_XY[0]) + L / 2 <= sx / 2, "outlet not over the speaker's front chamber"
    lens = ITEMS["lens"].val().BoundingBox()
    exit_y = E.SPEAKER_XY[1] + max(offs) - E.FRONT_T * math.tan(a) + w
    assert exit_y < lens.ymin, "outlet under the lens"
    v = E.speaker_back_chamber().val().Volume() / 1000
    assert v >= SPK_BACK_MIN, f"back chamber {v:.2f} cm3"
    # the speaker sits over its spring contacts (SPEAKER_XY is typed in params, the pads come from the PCB)
    cx, cy = B.speaker_contacts()["at"]
    assert abs(cx - E.SPEAKER_XY[0]) < sx / 2 - 1 and abs(cy - E.SPEAKER_XY[1]) < sy / 2 - 1, "speaker off its contacts"


def test_function_band_mirrored():
    """D5: the chin's two openings (speaker outlet, light sensor window) mirror each other about x = 0 at one
    height. The long case is a recorded exception (params band_symmetric, PROTOTYPE 13.3 E16)."""
    ox, oy = E.outlet_exit()
    ax, ay = B.als()["at"]
    if C["band_symmetric"]:
        assert abs(ox + ax) < 0.5 and abs(oy - ay) < 1.0, (ox, oy, ax, ay)
    else:
        assert abs(ox + ax) >= 0.5, "long case is mirrored now: set band_symmetric and drop E16"


def test_radial_seal_rings_cavity():
    """D7: the shell's inner face sits SEAL_GAP outside the spigot all round the seal zone, the cord groove is cut in
    the spigot, squeeze stays in 10-35 % over +-0.1 mm of gap (20 % nominal), fill under 90 %."""
    shell, cover = ITEMS["front_shell"], ITEMS["back_cover"]
    z0, z1 = E.Z_SEAM + 0.1, E.Z_SPIGOT - 0.1
    face_ring = E.prism(E.face(E.seal_off(0.03), [E.seal_off(0)]), z0, z1)
    assert full(face_ring, shell), "shell's inner face not continuous round the seal"
    gap = E.prism(E.face(E.seal_off(-0.01), [E.seal_off(-SEAL_GAP + 0.01)]), z0, z1)
    assert overlap(gap, shell) < EPS and overlap(gap, cover) < EPS, "spigot gap not clear"
    spig = E.prism(E.face(E.seal_off(-SEAL_GAP - 0.01), [E.seal_off(-SEAL_GAP - 0.04)]), z0, z1).cut(E.seal_groove())
    assert full(spig, cover), "spigot face missing"
    assert overlap(E.seal_groove(), cover) < EPS, "groove not cut into the spigot"
    n = E.seal_numbers()
    assert 0.15 <= n["squeeze"][SEAL_GAP] <= 0.30 and all(0.10 <= v <= 0.35 for v in n["squeeze"].values()), n
    assert n["fill"] < 0.9
    assert SEAL_GROOVE_W >= SEAL_CS * 1.2 and SEAL_GROOVE_D < SEAL_CS


def test_screws_outside_seal_and_cover_closed_inside():
    """D6/D7: both screws outside the sealed region, the cover plate has no hole inside it, the screws mirror each
    other about x = 0."""
    inside = E.prism(E.face(E.seal_off(-SEAL_GAP - SEAL_GROOVE_D)), -1, 1)
    for n in SCREWS:
        assert overlap(ITEMS[n], inside) < EPS, f"{n} inside the seal"
    plate = E.prism(E.face(E.seal_off(-SEAL_GAP - SEAL_GROOVE_D)), 0.01, E.Z_SEAM - 0.01)
    assert full(plate, ITEMS["back_cover"], 1e-5), "hole in the cover inside the seal"
    (xa, ya), (xb, yb) = E.SCREWS
    assert abs(xa + xb) < 1e-6 and abs(ya - yb) < 1e-6 and len(E.SCREWS) == 2


def test_screws_reach_their_inserts():
    """Each screw head sinks into the mount, its shank passes the cover's hole and ends inside the insert hole."""
    for (x, y), n in zip(E.SCREWS, SCREWS):
        tip = -E.MOUNT_T + SCREW_HEAD_H + SCREW_L
        assert E.Z_SEAM + 1.5 <= tip <= E.Z_SEAM + INSERT_L - 0.2, f"{n} tip at {tip:.2f}"
        assert ITEMS[n].val().BoundingBox().zmin >= -E.MOUNT_T - 1e-6, "screw head proud of the mount"
        probe = E.cyl(1.0, (x, y, E.Z_SEAM - 0.5), (0, 0, 1), 0.4)
        assert full(probe, ITEMS[n]), f"{n} does not pass the cover"


def test_mount_inside_body_outline():
    """The mount adapter does not overhang the body seen from the back, and keeps 0.3 mm round each screw head."""
    m = ITEMS["mount"]
    assert full(m, E.prism(E.face(E.outer_wire()), -20, 0.1), 1e-5), "mount overhangs the body"
    for x, y in E.SCREWS:
        ring = E.cyl(E.SCREW_HEAD_D + 0.2 + 0.6, (x, y, -E.MOUNT_T + 0.05), (0, 0, 1), SCREW_HEAD_H - 0.1)             .cut(E.cyl(E.SCREW_HEAD_D + 0.2, (x, y, -E.MOUNT_T), (0, 0, 1), 9))
        assert full(ring, m), f"less than 0.3 mm of mount round the screw head at x {x:.1f}"


def test_back_flat():
    """D6: the back cover's outside is one plane at z 0 (nothing below it but the mount)."""
    bb = ITEMS["back_cover"].val().BoundingBox()
    assert abs(bb.zmin) < 1e-6, f"back cover reaches z {bb.zmin:.2f}"
    sl = ITEMS["back_cover"].intersect(E.slab(0, 0.02)).val().Volume() / 0.02
    w = E.face(E.outer_wire().offset2D(-E.EDGE_R, "arc")[0]).Area() - len(E.SCREWS) * math.pi / 4 * E.SCREW_CLEAR ** 2
    assert sl > w - 1, f"back face {sl:.0f} of {w:.0f} mm2"


def test_usb_opening_faces_the_receptacle():
    ux, uy = B.usb()["at"]
    side = -1 if ux < 0 else 1
    r = ray((side * (E.W - 1), uy, E.Z_USB), (side, 0, 0), 10, 3.0)
    assert overlap(r, ITEMS["front_shell"]) < EPS


def test_mount_matches_garmin_quarter_turn():
    """Tab span, tab width, neck diameter and the gap under the tabs as measured on genuine cradles (params)."""
    m = E.mount()
    zn = -E.MOUNT_T - MOUNT_BASE[1]
    zc = zn - MOUNT_NECK_H
    tabs = m.intersect(E.slab(zc - MOUNT_TAB_T + 0.4, zc - 0.05)).val().BoundingBox()
    assert abs(tabs.xlen - MOUNT_TAB_SPAN) < 0.01 and abs(tabs.ylen - MOUNT_NECK_D) < 0.01, (tabs.xlen, tabs.ylen)
    neck = m.intersect(E.slab(zc + 0.05, zn - E.MOUNT_ROOT_R - 0.05)).val().BoundingBox()
    assert abs(neck.xlen - MOUNT_NECK_D) < 0.01, f"something besides the neck under the tabs: {neck.xlen:.2f}"
    w = m.intersect(E.slab(zc - 0.5, zc - 0.3)).intersect(E.box(2, 99, -99, 99, MOUNT_TAB_SPAN / 2 - 1)).val().BoundingBox()
    assert abs(w.ylen - MOUNT_TAB_W) < 0.01, f"tab width {w.ylen:.2f}"
    assert abs(m.val().BoundingBox().zmin - (zc - MOUNT_TAB_T)) < 1e-6, "mount height off the Garmin stack"
    r0, r1, _, _, dd = E.MOUNT_DETENT
    groove = E.cyl(0.6, ((r0 + r1) / 2, E.MOUNT_Y, zc - MOUNT_TAB_T - 0.1), (0, 0, 1), dd)
    assert overlap(groove, m) < EPS, "no detent groove on the outer face"


if __name__ == "__main__":
    bad = []
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try:
                f()
                print("ok", n)
            except Exception as e:  # noqa: BLE001  (report every failing check, then fail)
                bad.append(n)
                print("FAIL", n, e)
    print(f"case {E.CASE}: {len(bad)} failed")
    raise SystemExit(1 if bad else 0)
