"""Fit checks: contents sit inside the cavity without touching the shell or each other, plungers clear
their bores and reach the switches, the seal rings the cavity on shell material with every screw outside it,
the seal cord squeeze and groove fill are in range, the dummies and tall parts sit where the v0.1 PCB has them.
Run: python test_fit.py"""
import math
import os
import re

import cadquery as cq

import enclosure as E
from params import (BATTERY, BOARD_CENTRE, BOARD_PCB, KEY_TRAVEL, KEYS, MOUNT_NECK_D, MOUNT_TAB_SPAN, PATCH_XY,
                    SCREW_HEAD_D, SCREW_PITCH_MAX, SEAL_CORD, SEAL_GROOVE_D, SEAL_GROOVE_W, TALL_PARTS, USB_Y)

EPS = 1e-3  # mm3


def overlap(a, b):
    i = a.intersect(b)
    return i.val().Volume() if i.solids().vals() else 0.0


def shell_solids():
    """Front shell, back cover and the 4 plungers in place."""
    s = {"front_shell": E.front_shell(), "back_cover": E.back_cover()}
    s.update({f"plunger_{k}": E.placed_plunger(k) for k in KEYS})
    return s


def test_contents_clear_enclosure_and_each_other():
    solids = shell_solids()
    c = E.contents()
    lens = c.pop("lens")
    names = list(c)
    for n, s in c.items():
        for m, t in solids.items():
            assert overlap(s, t) < EPS, f"{n} hits {m}"
    for i, n in enumerate(names):
        for m in names[i + 1:]:
            assert overlap(c[n], c[m]) < EPS, f"{n} hits {m}"
    # the lens sits in its recess on the front shell, nothing else
    assert overlap(lens, solids["front_shell"]) < EPS
    shell_parts = list(solids.items())
    for i, (n, s) in enumerate(shell_parts):
        for m, t in shell_parts[i + 1:]:
            assert overlap(s, t) < EPS, f"{n} hits {m}"


def test_contents_inside_cavity():
    cav = cq.Workplane().box(E.CAV_W, E.CAV_H, E.Z_FRONT_IN - E.Z_SEAM, centered=(True, True, False)) \
        .translate((0, 0, E.Z_SEAM))
    for n, s in E.contents().items():
        if n == "lens":
            continue
        v = s.val().Volume()
        assert abs(overlap(s, cav) - v) < EPS, f"{n} sticks out of the cavity"


def test_battery_out_of_antenna_ends():
    b = E.contents()["battery"].val().BoundingBox()
    patch = E.contents()["patch"].val().BoundingBox()
    assert b.ymax < patch.ymin, "battery foil under the GNSS patch"
    assert b.ymin > -E.BOARD_H / 2 + 10, "battery foil over the BLE antenna area (bottom 10 mm)"
    assert abs(b.zlen - BATTERY[2]) < 1e-6


def test_plungers_reach_switches():
    for k in KEYS:
        (px, py, _), a = E.key_frame(k)
        bb = E.placed_plunger(k).val().BoundingBox()
        wall = E.key_wall(k)
        past = {(1, 0, 0): bb.xmax - (px + wall), (-1, 0, 0): (px - wall) - bb.xmin,
                (0, 1, 0): bb.ymax - (py + wall)}[a]
        assert abs(past - KEY_TRAVEL) < 1e-6, f"{k} plunger tip {past:.2f} mm past the wall"


def test_seal_lands_on_shell_and_rings_cavity():
    shell, cover, g = E.front_shell(), E.back_cover(), E.seal_groove()
    groove = g.intersect(cq.Workplane().box(200, 200, SEAL_GROOVE_D, centered=(True, True, False))
                         .translate((0, 0, E.Z_SEAM - SEAL_GROOVE_D)))
    assert overlap(groove, cover) < EPS, "groove not cut into the cover"
    # the cord is pressed by front-shell material along its whole length
    up = groove.translate((0, 0, SEAL_GROOVE_D))
    assert abs(overlap(up, shell) - up.val().Volume()) < 0.01, "seal groove under the cavity or outside the shell"
    # no screw hole leads into the sealed space
    inside = E.seal_inside(E.Z_SEAM - 1, E.Z_SEAM + 1)
    holes = [E.cyl(max(E.INSERT_D, SCREW_HEAD_D), (x, y, E.Z_SEAM - 1), (0, 0, 1), 2) for x, y in E.SCREWS]
    for (x, y), h in zip(E.SCREWS, holes):
        assert overlap(h, inside) < EPS, f"screw ({x:.1f}, {y:.1f}) inside the seal"
    # everything else open to the cavity at the seam lies inside the seal loop (insert holes are blind)
    opening = (cq.Workplane().box(E.CAV_W, E.CAV_H, 0.2, centered=(True, True, False))
               .translate((0, 0, E.Z_SEAM)).cut(shell))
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


def board_parts():
    """{ref: (x, y, side)} of every footprint on the v0.1 board, in the enclosure's front-view frame."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), BOARD_PCB), encoding="utf-8") as f:
        segs = f.read().split("(footprint ")[1:]
    out = {}
    for s in segs:
        x, y = map(float, re.search(r"\(at ([-\d.]+) ([-\d.]+)", s).groups())
        side = re.search(r'\(layer "([FB])\.Cu"\)', s)[1]
        out[re.search(r'\(property "Reference" "([^"]+)"', s)[1]] = (BOARD_CENTRE[0] - x, BOARD_CENTRE[1] - y, side)
    return out


def test_dummies_follow_the_board():
    b = board_parts()
    px, py, side = b["AE2"]  # GNSS patch
    assert side == "B" and math.dist((px, py), PATCH_XY) < 0.01, f"patch at ({px}, {py}), params PATCH_XY {PATCH_XY}"
    ux, uy, _ = b["J3"]      # USB-C
    assert ux > 0 and abs(uy - USB_Y) < 0.01, f"USB-C at y {uy}, params USB_Y {USB_Y}"


def test_tall_board_parts():
    b = board_parts()
    solids = {"battery": E.contents()["battery"], **shell_solids()}
    for ref, (w, h, height, why) in TALL_PARTS.items():
        x, y, side = b[ref]
        assert side == "F", ref
        part = E.box(w, h, E.Z_BOARD_F - height, E.Z_BOARD_F, x, y)
        hits = [n for n, s in solids.items() if overlap(part, s) > EPS]
        if why:
            assert hits, f"{ref} no longer collides: drop its reason in TALL_PARTS"
        else:
            assert not hits, f"{ref} hits {hits}"


def test_mount_tabs_overhang_neck():
    m = E.mount().val().BoundingBox()
    assert abs(m.xlen - MOUNT_TAB_SPAN) < 0.01 and abs(m.ylen - MOUNT_NECK_D) < 0.01


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
