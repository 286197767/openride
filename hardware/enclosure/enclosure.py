"""Parametric openride enclosure (v0.1 board). `python enclosure.py OUTDIR` writes STEP and STL files.

All numbers come from params.py. Parts: front shell (screen side, walls), back cover (seal groove,
Garmin quarter-turn mount), key plungers, lens. Contents (board, battery, screen, patch) are dummies
used by test_fit.py and the renders, and go into the assembly STEP only.
"""
import collections
import math
import os
import re
import struct
import sys

import cadquery as cq

from params import *  # noqa: F403  (one flat parameter file by design)

CAV_W, CAV_H = BOARD_W + 2 * FIT, BOARD_H + 2 * FIT
OUT_W, OUT_H = CAV_W + 2 * WALL, CAV_H + 2 * END_WALL
# z stack, back to front
Z_SEAM = BACK_T
Z_BAT = Z_SEAM + FOAM                    # battery back face
Z_BOARD_F = Z_BAT + BATTERY[2] + FRONT_PARTS_H
Z_BOARD_B = Z_BOARD_F + BOARD_T
Z_FRONT_IN = Z_BOARD_B + PATCH[2] + FIT  # the patch sets the depth; the screen sits on the front wall
Z_FRONT = Z_FRONT_IN + FRONT_T
Z_KEY = Z_BOARD_F + KEY_DZ
Z_USB = Z_BOARD_F - 1.65                 # receptacle body 3.3 mm tall on the F side
AP_W, AP_H = ACTIVE[0] + 2 * APERTURE_MARGIN, ACTIVE[1] + 2 * APERTURE_MARGIN
LENS_W, LENS_H = AP_W + 2 * LENS_MARGIN, AP_H + 2 * LENS_MARGIN
SCREW_Y = CAV_H / 2 + END_WALL / 2
# side screw bosses fill the gap between battery and wall up to the F-side parts zone
SIDE_BOSS_X = BATTERY[0] / 2 + FIT       # boss inner face
Z_SIDE_BOSS = Z_BAT + BATTERY[2]
SEAL_SIDE_X = SIDE_BOSS_X + SEAL_GROOVE_W / 2 + 0.45   # seal centre line on the boss face
SIDE_SCREW_X = SEAL_SIDE_X + SEAL_GROOVE_W / 2 + 0.55 + INSERT_D / 2
SEAL_JOG = INSERT_D / 2 + 0.55 + SEAL_GROOVE_W / 2     # seal centre line to screw centre, along y
SCREWS = [(sx * SCREW_X, sy * SCREW_Y) for sx in (-1, 1) for sy in (-1, 1)] +     [(sx * SIDE_SCREW_X, y) for sx in (-1, 1) for y in SIDE_SCREWS_Y]


def rrect(w, h, r, z0, z1, x=0.0, y=0.0):
    b = cq.Workplane("XY").workplane(offset=z0).center(x, y).rect(w, h).extrude(z1 - z0)
    return b.edges("|Z").fillet(r) if r > 0 else b


def box(w, h, z0, z1, x=0.0, y=0.0):
    return rrect(w, h, 0, z0, z1, x, y)


def cyl(d, p0, axis, length):
    """Cylinder of diameter d from point p0 along unit axis vector for length."""
    return cq.Workplane(cq.Plane(origin=p0, xDir=_perp(axis), normal=axis)).circle(d / 2).extrude(length)


def _perp(a):
    return (0, 0, 1) if abs(a[2]) < 0.9 else (1, 0, 0)


def key_frame(name):
    """(point on the outer wall face, inward axis) for a key."""
    side, s = KEYS[name]
    return {"left": ((-OUT_W / 2, s, Z_KEY), (1, 0, 0)),
            "right": ((OUT_W / 2, s, Z_KEY), (-1, 0, 0)),
            "bottom": ((s, -OUT_H / 2, Z_KEY), (0, 1, 0))}[side]


def key_wall(name):
    return END_WALL if KEYS[name][0] == "bottom" else WALL


def front_shell():
    s = rrect(OUT_W, OUT_H, CORNER_R, Z_SEAM, Z_FRONT).faces(">Z").edges().fillet(EDGE_R)
    s = s.cut(rrect(CAV_W, CAV_H, 0.5, Z_SEAM - 1, Z_FRONT_IN))
    # board rests on ribs at both ends, beside the patch and below the screen
    for y0, y1 in ((SCREEN_Y + SCREEN[1] / 2 + FIT + 0.5, CAV_H / 2), (-CAV_H / 2, SCREEN_Y - SCREEN[1] / 2 - FIT - 0.5)):
        for sx in (-1, 1):
            s = s.union(box(3.0, y1 - y0, Z_BOARD_B, Z_FRONT_IN + 0.01, sx * (CAV_W / 2 - 1.5), (y0 + y1) / 2))
    # screen window: aperture through, lens recess, GNSS label recess
    s = s.cut(box(AP_W, AP_H, Z_FRONT_IN - 1, Z_FRONT + 1, 0, SCREEN_Y))
    s = s.cut(rrect(LENS_W, LENS_H, LENS_R, Z_FRONT - LENS_T - 0.2, Z_FRONT + 1, 0, SCREEN_Y))
    gw, gh, gd = GNSS_WINDOW
    s = s.cut(rrect(gw, gh, 3.0, Z_FRONT - gd, Z_FRONT + 1, *PATCH_XY))
    # side screw bosses, then heat-set insert holes, all outside the seal line
    bw = CAV_W / 2 - SIDE_BOSS_X + 0.01
    for sx in (-1, 1):
        for y in SIDE_SCREWS_Y:
            s = s.union(box(bw, SIDE_BOSS_L, Z_SEAM, Z_SIDE_BOSS, sx * (SIDE_BOSS_X + bw / 2), y))
    for x, y in SCREWS:
        s = s.cut(cyl(INSERT_D, (x, y, Z_SEAM - 0.1), (0, 0, 1), INSERT_L + 0.1))
    # USB-C opening, right wall
    uy, uz, ur = USB_OPEN
    s = s.cut(cq.Workplane("YZ").workplane(offset=OUT_W / 2 - WALL - 1).center(USB_Y, Z_USB)
              .rect(uy, uz).extrude(WALL + 2).edges("|X").fillet(ur))
    # key bosses and bores
    for k in KEYS:
        p, a = key_frame(k)
        out = tuple(p[i] - a[i] * KEY_BOSS_H for i in range(3))
        s = s.union(cyl(KEY_BOSS_D, out, a, KEY_BOSS_H + 0.5))
        s = s.cut(cyl(KEY_BORE, out, a, KEY_BOSS_H + key_wall(k) + 1).translate(tuple(-a[i] * 0.5 for i in range(3))))
        s = s.cut(cyl(KEY_CAP_D + 0.4, out, a, KEY_CAP_DEPTH + KEY_PRESS + 0.01).translate(tuple(-a[i] * 0.01 for i in range(3))))
    return s


def back_cover():
    c = rrect(OUT_W, OUT_H, CORNER_R, 0, Z_SEAM).faces("<Z").edges().fillet(EDGE_R)
    c = c.cut(seal_groove())
    for x, y in SCREWS:
        c = c.cut(cyl(SCREW_CLEAR, (x, y, -1), (0, 0, 1), Z_SEAM + 2))
        c = c.cut(cyl(SCREW_HEAD_D, (x, y, -1), (0, 0, 1), 1 + SCREW_HEAD_H))
    # corner posts hold the board against the front ribs
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = c.union(box(POST, POST, Z_SEAM - 0.01, Z_BOARD_F,
                            sx * (BOARD_W / 2 - POST / 2 - 0.25), sy * (BOARD_H / 2 - POST / 2 - 0.25)))
    vx, vy, vd, vp = VENT
    c = c.cut(cyl(vd, (vx, vy, -1), (0, 0, 1), Z_SEAM + 2))
    c = c.cut(cyl(vp, (vx, vy, Z_SEAM - 0.3), (0, 0, 1), 1))
    return c.union(mount())


def seal_line():
    """Seal centre line: the side-wall centre line, jogging inward round each side screw boss."""
    sk = cq.Sketch().rect(CAV_W + WALL, CAV_H + WALL).vertices().fillet(0.5 + WALL / 2).reset()
    pts = [(sx * (SEAL_SIDE_X + 5), y) for sx in (-1, 1) for y in SIDE_SCREWS_Y]
    face = sk.push(pts).rect(10, 2 * SEAL_JOG, mode="s").reset().clean()._faces.Faces()[0]
    return face.outerWire()


def _slab(face, z0, z1):
    return cq.Workplane().add(cq.Solid.extrudeLinear(face, cq.Vector(0, 0, z1 - z0)).translate((0, 0, z0)))


def seal_groove():
    w = seal_line()
    face = cq.Face.makeFromWires(w.offset2D(SEAL_GROOVE_W / 2, "arc")[0], [w.offset2D(-SEAL_GROOVE_W / 2, "arc")[0]])
    return _slab(face, Z_SEAM - SEAL_GROOVE_D, Z_SEAM + 1)


def seal_inside(z0, z1):
    """Region enclosed by the groove's inner edge, as a slab between z0 and z1."""
    return _slab(cq.Face.makeFromWires(seal_line().offset2D(-SEAL_GROOVE_W / 2, "arc")[0]), z0, z1)


def mount():
    """Garmin quarter-turn male: neck, then a cap with two tabs along x."""
    neck = cyl(MOUNT_NECK_D, (0, MOUNT_Y, 0.01), (0, 0, -1), MOUNT_NECK_H + 0.01)
    z0 = -MOUNT_NECK_H
    cap = cyl(MOUNT_NECK_D, (0, MOUNT_Y, z0), (0, 0, -1), MOUNT_TAB_T)
    half = math.radians(MOUNT_TAB_DEG / 2)
    r = MOUNT_TAB_SPAN / 2
    for sgn in (1, -1):
        pts = [(0, MOUNT_Y)] + [(sgn * r * 1.2 * math.cos(t), MOUNT_Y + r * 1.2 * math.sin(t)) for t in (-half, half)]
        wedge = cq.Workplane("XY").workplane(offset=z0 - MOUNT_TAB_T).polyline(pts).close().extrude(MOUNT_TAB_T)
        cap = cap.union(wedge.intersect(cyl(MOUNT_TAB_SPAN, (0, MOUNT_Y, z0), (0, 0, -1), MOUNT_TAB_T)))
    return neck.union(cap.edges(">Z or <Z").chamfer(0.3))


def plunger(name):
    """Key plunger: cap in the counterbore, shaft through the wall with one 2 x 1 O-ring groove."""
    bore_len = KEY_BOSS_H + key_wall(name) - KEY_CAP_DEPTH
    shaft = KEY_CAP_DEPTH + bore_len + KEY_TRAVEL
    p = cyl(KEY_CAP_D, (0, 0, 0), (0, 0, 1), KEY_CAP_DEPTH).union(cyl(PLUNGER_SHAFT, (0, 0, 0), (0, 0, 1), shaft))
    gz = KEY_CAP_DEPTH + bore_len / 2 - PLUNGER_GROOVE_W / 2
    ring = cyl(PLUNGER_SHAFT + 1, (0, 0, gz), (0, 0, 1), PLUNGER_GROOVE_W) \
        .cut(cyl(PLUNGER_GROOVE_D, (0, 0, gz - 1), (0, 0, 1), PLUNGER_GROOVE_W + 2))
    return p.cut(ring)


def placed_plunger(name):
    """Plunger in its bore (cap face flush with the boss), for the assembly and fit checks."""
    (px, py, pz), a = key_frame(name)
    out = (px - a[0] * KEY_BOSS_H, py - a[1] * KEY_BOSS_H, pz - a[2] * KEY_BOSS_H)
    rot = {(1, 0, 0): ((0, 1, 0), 90), (-1, 0, 0): ((0, 1, 0), -90), (0, 1, 0): ((1, 0, 0), -90)}[a]
    return plunger(name).rotate((0, 0, 0), rot[0], rot[1]).translate(out)


def lens():
    return rrect(LENS_W - 0.2, LENS_H - 0.2, LENS_R - 0.1, 0, LENS_T)


def contents():
    bx, by, bz = BATTERY
    return {
        "board": box(BOARD_W, BOARD_H, Z_BOARD_F, Z_BOARD_B),
        # F-side parts envelope, minus the corner keepouts the posts press on
        "parts": box(BOARD_W, BOARD_H, Z_BOARD_F - FRONT_PARTS_H, Z_BOARD_F).cut(
            cq.Workplane().pushPoints([(sx * BOARD_W / 2, sy * BOARD_H / 2) for sx in (-1, 1) for sy in (-1, 1)])
            .rect(2 * (POST + 0.5), 2 * (POST + 0.5)).extrude(Z_BOARD_F + 1)),
        "battery": box(bx, by, Z_BAT, Z_BAT + bz, 0, BATTERY_Y),
        "patch": box(PATCH[0], PATCH[1], Z_BOARD_B, Z_BOARD_B + PATCH[2], *PATCH_XY),
        "screen": box(SCREEN[0], SCREEN[1], Z_FRONT_IN - SCREEN[2], Z_FRONT_IN, 0, SCREEN_Y),
        "lens": lens().translate((0, SCREEN_Y, Z_FRONT - LENS_T)),
    }


def parts():
    p = {"front_shell": front_shell(), "back_cover": back_cover(), "lens": lens()}
    p["plunger_side"] = plunger("K1")
    p["plunger_bottom"] = plunger("K4")
    return p


def assembly(p):
    a = cq.Assembly(name="openride_enclosure")
    a.add(p["front_shell"], name="front_shell", color=cq.Color(0.25, 0.25, 0.27))
    a.add(p["back_cover"], name="back_cover", color=cq.Color(0.18, 0.18, 0.2))
    for k in KEYS:
        a.add(placed_plunger(k), name=f"plunger_{k}", color=cq.Color(0.8, 0.3, 0.1))
    colors = {"board": (0.1, 0.45, 0.2), "parts": (0.5, 0.6, 0.5), "battery": (0.7, 0.72, 0.75),
              "patch": (0.85, 0.75, 0.55), "screen": (0.05, 0.05, 0.08), "lens": (0.7, 0.85, 0.95)}
    for n, s in contents().items():
        a.add(s, name=n, color=cq.Color(*colors[n]))
    return a


def check_export(shape, stem):
    """STEP reads back as one valid solid of the same volume; STL is closed (every edge on two triangles)."""
    assert shape.val().isValid() and len(shape.solids().vals()) == 1, stem
    back = cq.importers.importStep(stem + ".step").val()
    assert back.isValid() and abs(back.Volume() - shape.val().Volume()) < 1e-3 * shape.val().Volume(), stem
    with open(stem + ".stl", "rb") as f:
        data = f.read()
    tris = []
    if data[:5] == b"solid":
        v = [tuple(map(float, m.split())) for m in re.findall(rb"vertex\s+([^\n]+)", data)]
        tris = [v[i:i + 3] for i in range(0, len(v), 3)]
    else:
        n = struct.unpack("<I", data[80:84])[0]
        for i in range(n):
            f = struct.unpack("<12f", data[84 + 50 * i:84 + 50 * i + 48])
            tris.append([f[3:6], f[6:9], f[9:12]])
    edges = collections.Counter()
    for t in tris:
        for i in range(3):
            edges[tuple(sorted((t[i], t[(i + 1) % 3])))] += 1
    bad = sum(1 for c in edges.values() if c != 2)
    assert tris and bad == 0, f"{stem}.stl: {bad} open edges"
    print(f"ok {os.path.basename(stem)}: volume {shape.val().Volume():.0f} mm3, {len(tris)} triangles")


def fixed_stamp(path):
    """OCCT writes the export time into the STEP header; pin it so a rebuild only diffs on geometry."""
    with open(path, encoding="utf-8") as f:
        t = f.read()
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(re.sub(r"'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d'", "'2026-01-01T00:00:00'", t, count=1))


def main(out):
    os.makedirs(out, exist_ok=True)
    p = parts()
    for n, s in p.items():
        cq.exporters.export(s, os.path.join(out, n + ".step"))
        fixed_stamp(os.path.join(out, n + ".step"))
        cq.exporters.export(s, os.path.join(out, n + ".stl"), tolerance=0.02, angularTolerance=0.1)
    assembly(p).export(os.path.join(out, "assembly.step"))
    fixed_stamp(os.path.join(out, "assembly.step"))
    for n, s in p.items():
        check_export(s, os.path.join(out, n))
    print(f"outer {OUT_W:.1f} x {OUT_H:.1f} x {Z_FRONT:.1f} mm (+{MOUNT_NECK_H + MOUNT_TAB_T:.2f} mount), "
          f"board F z {Z_BOARD_F:.2f}, front inner z {Z_FRONT_IN:.2f}, "
          f"{len(SCREWS)} screws, seal cord {seal_line().Length():.0f} mm")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
