"""Fit checks: contents sit inside the cavity without touching the shell or each other, plungers clear
their bores and reach the switches, and the seal groove stays under the wall. Run: python test_fit.py"""
import math

import cadquery as cq

import enclosure as E
from params import BATTERY, KEY_TRAVEL, KEYS, MOUNT_NECK_D, MOUNT_TAB_SPAN, VENT

EPS = 1e-3  # mm3


def overlap(a, b):
    return a.intersect(b).val().Volume() if a.intersect(b).solids().vals() else 0.0


def test_contents_clear_enclosure_and_each_other():
    p = E.parts()
    solids = {"front_shell": p["front_shell"], "back_cover": p["back_cover"]}
    solids.update({f"plunger_{k}": E.placed_plunger(k) for k in KEYS})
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
    assert overlap(lens, p["front_shell"]) < EPS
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


def test_seal_groove_under_wall():
    # a 0.2 mm slab at the seam face: the groove removes material only between cavity and outer edge
    cover = E.back_cover()

    def slab(w, h):
        return cq.Workplane().box(w, h, 0.2, centered=(True, True, False)).translate((0, 0, E.Z_SEAM - 0.2))
    inside = slab(E.CAV_W, E.CAV_H)
    vent = math.pi * (VENT[3] / 2) ** 2 * 0.2
    assert abs(overlap(inside, cover) - (inside.val().Volume() - vent)) < 0.01, "groove opens into the cavity"
    ring = slab(E.CAV_W + 2 * E.WALL, E.CAV_H + 2 * E.WALL).cut(inside)
    assert overlap(ring, cover) < ring.val().Volume() - 1, "no seal groove under the wall"


def test_mount_tabs_overhang_neck():
    m = E.mount().val().BoundingBox()
    assert abs(m.xlen - MOUNT_TAB_SPAN) < 0.01 and abs(m.ylen - MOUNT_NECK_D) < 0.01


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
