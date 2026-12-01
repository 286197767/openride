"""Parametric openride enclosure for the v0.2 board. `python enclosure.py OUTDIR` writes STEP, STL and GLB.

Inner shell (waterproof): front shell, back cover with face seal and Garmin quarter-turn, key plungers, lens,
clear light windows. Outer parts (not sealed, swappable): light edge and mood nameplate.
Numbers come from params.py, board geometry from the PCB through board.py.
"""
import collections
import math
import os
import re
import struct
import sys

import cadquery as cq

import board as B
from params import *  # noqa: F403  (one flat parameter file by design)

V = cq.Vector
# board outline in the front frame
BOARD_PTS = B.outline()
TOP_Y = max(p[1] for p in BOARD_PTS)
BOT_Y = min(p[1] for p in BOARD_PTS)
BOARD_W = max(p[0] for p in BOARD_PTS) - min(p[0] for p in BOARD_PTS)
SCREEN_Y = TOP_Y - FOREHEAD - SCREEN[1] / 2
ACTIVE_Y = TOP_Y - FOREHEAD - ACTIVE_TOP - ACTIVE[1] / 2   # window and lens follow the active area, not the module
BOARD_T = B.thickness()

# z stack, back to front
Z_SEAM = BACK_T
Z_BAT = Z_SEAM + FOAM
Z_BAT_TOP = Z_BAT + BATTERY[2]
Z_BOARD_F = Z_BAT_TOP + FRONT_PARTS_H
Z_BOARD_B = Z_BOARD_F + BOARD_T
B_H = {k: h for k, h, _ in B_HEIGHTS}
Z_FRONT_IN = Z_BOARD_B + B_H["GNSS_Patch"] + FIT  # the patch sets the depth
Z_FRONT = Z_FRONT_IN + FRONT_T
Z_KEY = Z_BOARD_F - KEY_ACT_Z
Z_USB = Z_BOARD_F - USB_H / 2
LED_H = 1.0              # side-view LED height (待核 U23); F side: light leaves level with the parts behind the board
Z_LED = (Z_BOARD_F - LED_H / 2) if B.led(0)["side"] == "F" else (Z_BOARD_B + LED_H / 2)
Z_NP = Z_FRONT + NP_T                    # nameplate and light-edge front face
LE_Z0 = Z_LED - LE_T / 2                 # light edge bottom: LED rays meet its 45-degree reflector half way out

# screws: the seal runs on the wall centre line; inserts sit outside it
SEAL_D = FIT + WALL / 2                                       # board edge to seal centre line
SCREW_D = SEAL_D + SEAL_GROOVE_W / 2 + SEAL_TO_INSERT + INSERT_D / 2   # board edge to end-screw centre
END_WALL = SCREW_D - FIT + SCREW_HEAD_D / 2 + 0.6
END_EXT = END_WALL - WALL                                     # outline stretch at both ends
SIDE_BOSS_X = BATTERY[0] / 2 + FIT
SEAL_SIDE_X = SIDE_BOSS_X + SEAL_GROOVE_W / 2 + 0.45
SIDE_SCREW_X = SEAL_SIDE_X + SEAL_GROOVE_W / 2 + SEAL_TO_INSERT + INSERT_D / 2
SEAL_JOG = INSERT_D / 2 + SEAL_TO_INSERT + SEAL_GROOVE_W / 2
SCREWS = ([(0.0, TOP_Y + SCREW_D)] + [(sx * SCREW_BOTTOM_X, BOT_Y - SCREW_D) for sx in (-1, 1)]
          + [(sx * SIDE_SCREW_X, y) for sx in (-1, 1) for y in SIDE_SCREWS_Y])

AP_W, AP_H = ACTIVE[0] + 2 * APERTURE_MARGIN, ACTIVE[1] + 2 * APERTURE_MARGIN
LENS_W, LENS_H = AP_W + 2 * LENS_MARGIN, AP_H + 2 * LENS_MARGIN
LE_Y0 = NP_Y0            # light-edge arms end level with the nameplate ridge
KEY_SIDE = {k: ("bottom" if abs(B.key(k)["at"][0]) < 1 else "left" if B.key(k)["at"][0] < 0 else "right")
            for k in B.KEY_NETS}
ZONES = {"left": (0, 1), "top": (2, 3), "right": (4, 5)}   # light.md section 1: LED pairs per zone


# ---------------------------------------------------------------- 2D helpers
def stretched(top=0.0, bot=0.0):
    """Board outline with everything above y 0 moved up by `top` and everything below moved down by `bot`."""
    return [(x, y + top if y > 0 else y - bot) for x, y in BOARD_PTS]


def wire(d=0.0, top=0.0, bot=0.0):
    w = cq.Wire.makePolygon([V(x, y, 0) for x, y in stretched(top, bot)], close=True)
    return w.offset2D(d, "arc")[0] if d else w


OUT = dict(d=FIT + WALL, top=END_EXT, bot=END_EXT)   # inner-shell outer outline


def face(w, holes=()):
    return cq.Face.makeFromWires(w, list(holes))


def prism(f, z0, z1):
    return cq.Workplane().add(cq.Solid.extrudeLinear(f, V(0, 0, z1 - z0)).translate(V(0, 0, z0)))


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


def oriented_box(c, t, n, lt, ln, z0, z1):
    """Box centred on 2D point c, lt long along unit tangent t, ln along normal n, from z0 to z1."""
    pl = cq.Plane(origin=(c[0], c[1], z0), xDir=(t[0], t[1], 0), normal=(0, 0, 1))
    return cq.Workplane(pl).rect(lt, ln).extrude(z1 - z0)


def half_plane_y(y0, z0, z1, up=True):
    return box(400, 400, z0, z1, 0, y0 + 200 if up else y0 - 200)


def hull(pts):
    pts = sorted(set((round(x, 4), round(y, 4)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def half(ps):
        h = []
        for p in ps:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(pts[::-1])


# ---------------------------------------------------------------- board-derived geometry
def edge_frame(p):
    """(foot on the nearest board edge, outward unit normal, unit tangent) for a point inside the board."""
    best = None
    n = len(BOARD_PTS)
    for i in range(n):
        a, b = BOARD_PTS[i], BOARD_PTS[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        t = (dx / L, dy / L)
        s = max(0, min(L, (p[0] - a[0]) * t[0] + (p[1] - a[1]) * t[1]))
        f = (a[0] + t[0] * s, a[1] + t[1] * s)
        d = math.dist(p, f)
        if best is None or d < best[0]:
            best = (d, f, t)
    _, f, t = best
    cx, cy = sum(q[0] for q in BOARD_PTS) / n, sum(q[1] for q in BOARD_PTS) / n
    nrm = (t[1], -t[0])
    if (f[0] - cx) * nrm[0] + (f[1] - cy) * nrm[1] < 0:
        nrm = (-nrm[0], -nrm[1])
    return f, nrm, t


def zone_window(zone):
    """(centre on the board edge, outward normal, tangent, length) of the light window for a zone."""
    ps = [B.led(i)["at"] for i in ZONES[zone]]
    f0, n, t = edge_frame(ps[0])
    f1, _, _ = edge_frame(ps[1])
    return ((f0[0] + f1[0]) / 2, (f0[1] + f1[1]) / 2), n, t, math.dist(f0, f1) + WIN_PAD


def part_height(p):
    return next((h for k, h, _ in (F_HEIGHTS if p["side"] == "F" else B_HEIGHTS) if k in p["fp"]), DEFAULT_H)


def board_parts():
    """{ref: solid} of every part with a height, from its courtyard hull and the height tables."""
    out = {}
    for p in B.parts():
        h = part_height(p)
        if h <= 0:
            continue
        assert len(p["courtyard"]) >= 3, f"{p['ref']} has no courtyard: the fit test would not see it"
        pts = hull(p["courtyard"])
        w = cq.Wire.makePolygon([V(x, y, 0) for x, y in pts], close=True)
        z0, z1 = (Z_BOARD_F - h, Z_BOARD_F) if p["side"] == "F" else (Z_BOARD_B, Z_BOARD_B + h)
        out[p["ref"]] = prism(face(w), z0, z1)
    return out


# ---------------------------------------------------------------- inner shell
def front_shell():
    s = prism(face(wire(**OUT)), Z_SEAM, Z_FRONT).faces(">Z").edges().fillet(EDGE_R)
    s = s.cut(prism(face(wire(FIT)), Z_SEAM - 1, Z_FRONT_IN))
    # board B face rests on ribs in the forehead and on the speaker box at the bottom
    for x, y in RIBS:
        s = s.union(box(RIB, RIB, Z_BOARD_B, Z_FRONT_IN + 0.01, x, y))
    s = s.union(speaker_box())
    # screen window: aperture through, lens recess
    s = s.cut(box(AP_W, AP_H, Z_FRONT_IN - 1, Z_FRONT + 1, 0, ACTIVE_Y))
    s = s.cut(rrect(LENS_W, LENS_H, LENS_R, Z_FRONT - LENS_T - 0.2, Z_FRONT + 1, 0, ACTIVE_Y))
    # screen FPC wraps round the board edge into J8: pocket in the wall beside it (2 x bend radius + FPC)
    s = s.cut(fpc_wrap(0.3))
    # nameplate ridge with an undercut slot for the nameplate tongue
    half_w = (BOARD_W / 2 + FIT + WALL) - LE_FLANGE - 0.3
    ridge = box(2 * half_w, 2.0, Z_FRONT - 0.01, Z_NP, 0, NP_Y0 + 1.0)
    s = s.union(ridge.cut(box(2 * half_w + 1, 1.0, Z_FRONT - 1, Z_FRONT + NP_TONGUE_T + 0.1, 0, NP_Y0 + 1.5)))
    # side screw bosses beside the battery, then heat-set insert holes, all outside the seal line
    bw = BOARD_W / 2 + FIT - SIDE_BOSS_X + 0.01
    for sx in (-1, 1):
        for y in SIDE_SCREWS_Y:
            s = s.union(box(bw, SIDE_BOSS_L, Z_SEAM, Z_BAT_TOP, sx * (SIDE_BOSS_X + bw / 2), y))
    for x, y in SCREWS:
        s = s.cut(cyl(INSERT_D, (x, y, Z_SEAM - 0.1), (0, 0, 1), INSERT_L + 0.1))
    # USB-C opening
    ux, uy = B.usb()["at"]
    side = -1 if ux < 0 else 1
    oy, oz, orr = USB_OPEN
    s = s.cut(cq.Workplane("YZ").workplane(offset=side * (BOARD_W / 2) - 5).center(uy, Z_USB)
              .rect(oy, oz).extrude(10).edges("|X").fillet(orr))
    # keys
    for k in B.KEY_NETS:
        p, a = key_frame(k)
        out = tuple(p[i] - a[i] * KEY_BOSS_H for i in range(3))
        s = s.union(cyl(KEY_BOSS_D, out, a, KEY_BOSS_H + 0.5))
        s = s.cut(cyl(KEY_BORE, out, a, KEY_BOSS_H + key_wall(k) + 1).translate(tuple(-a[i] * 0.5 for i in range(3))))
        s = s.cut(cyl(KEY_CAP_D + 0.4, out, a, KEY_CAP_DEPTH + KEY_PRESS + 0.01).translate(tuple(-a[i] * 0.01 for i in range(3))))
    # light windows: slot through the wall, pocket for the clear strip on the inside
    for z in ZONES:
        c, n, t, L = zone_window(z)
        f = (c[0] + n[0] * FIT, c[1] + n[1] * FIT)       # on the cavity face
        s = s.cut(oriented_box((f[0] + n[0] * 10, f[1] + n[1] * 10), t, n, L, 20, Z_LED - WIN_H / 2, Z_LED + WIN_H / 2))
        lap = WIN_LAP + 0.1
        s = s.cut(oriented_box((f[0] + n[0] * (WIN_T / 2 - 0.5), f[1] + n[1] * (WIN_T / 2 - 0.5)), t, n,
                               L + 2 * lap, WIN_T + 1, Z_LED - WIN_H / 2 - lap, Z_LED + WIN_H / 2 + lap))
    # ambient light: hole, clear disc pocket, light-shield tube down to the board
    ax, ay = B.als()["at"]
    s = s.union(cyl(ALS_TUBE[1], (ax, ay, Z_BOARD_B + RIM_FOAM), (0, 0, 1), Z_FRONT_IN - Z_BOARD_B - RIM_FOAM + 0.01)
                .cut(cyl(ALS_TUBE[0], (ax, ay, Z_BOARD_B), (0, 0, 1), Z_FRONT_IN)))
    s = s.cut(cyl(ALS_HOLE, (ax, ay, Z_FRONT_IN - 1), (0, 0, 1), FRONT_T + 2))
    s = s.cut(cyl(ALS_WIN_D + 0.2, (ax, ay, Z_FRONT_IN - 1), (0, 0, 1), 1 + ALS_WIN_T))
    # barometer vent: hole and membrane pocket, under the nameplate, away from the speaker chambers
    vx, vy, vd, vp = VENT
    s = s.cut(cyl(vd, (vx, vy, Z_FRONT_IN - 1), (0, 0, 1), FRONT_T + 2))
    s = s.cut(cyl(vp, (vx, vy, Z_FRONT_IN - 1), (0, 0, 1), 1.3))
    # speaker: membrane pocket and tilted outlet slots
    mx, my, md = MEMBRANE_POCKET
    s = s.cut(box(mx, my, Z_FRONT_IN - 1, Z_FRONT_IN + md, *SPEAKER_XY))
    for o in outlets():
        s = s.cut(o)
    # light-edge snap notches
    for sx in (-1, 1):
        s = s.cut(notch(sx))
    return s


def speaker_box():
    """Back-chamber rim (closes on the board through foam) and the frame that holds the speaker."""
    x0, x1, ytop, w = SPK_RIM
    ybot = BOT_Y - FIT
    z0 = Z_BOARD_B + RIM_FOAM
    outer = box(x1 - x0, ytop - ybot + 1, z0, Z_FRONT_IN + 0.01, (x0 + x1) / 2, (ytop + ybot - 1) / 2)
    inner = box(x1 - x0 - 2 * w, ytop - w - ybot + 2, z0 - 1, Z_FRONT_IN + 1, (x0 + x1) / 2, (ytop - w + ybot - 2) / 2)
    rim = outer.cut(inner).intersect(prism(face(wire(FIT)), z0, Z_FRONT_IN + 0.02))
    sx, sy, _ = SPEAKER
    fz0 = Z_FRONT_IN - SPK_GASKET - 1.0
    frame = box(sx + 0.4 + 2 * SPK_FRAME, sy + 0.4 + 2 * SPK_FRAME, fz0, Z_FRONT_IN + 0.01, *SPEAKER_XY) \
        .cut(box(sx + 0.4, sy + 0.4, fz0 - 1, Z_FRONT_IN + 1, *SPEAKER_XY))
    return rim.union(frame)


def outlets():
    """Outlet slots from the front chamber out through the front wall, sloping down toward the rider."""
    L, w, offs, deg = OUTLET
    a = math.radians(deg)
    axis = (0, -math.sin(a), math.cos(a))
    out = []
    for dy in offs:
        p0 = (SPEAKER_XY[0], SPEAKER_XY[1] + dy, Z_FRONT_IN - 0.5)
        pl = cq.Plane(origin=p0, xDir=(1, 0, 0), normal=axis)
        out.append(cq.Workplane(pl).rect(L, w).extrude((FRONT_T + 2) / math.cos(a)))
    return out


def speaker_back_chamber():
    """Sealed air behind the speaker: inside the rim, between board and front wall, minus frame and speaker."""
    x0, x1, ytop, w = SPK_RIM
    ybot = BOT_Y - FIT
    air = box(x1 - x0 - 2 * w, ytop - w - ybot, Z_BOARD_B, Z_FRONT_IN, (x0 + x1) / 2, (ytop - w + ybot) / 2)
    air = air.intersect(prism(face(wire(FIT)), Z_BOARD_B, Z_FRONT_IN))
    sx, sy, _ = SPEAKER
    front = box(sx + 0.4 + 2 * SPK_FRAME, sy + 0.4 + 2 * SPK_FRAME, Z_FRONT_IN - SPK_GASKET - 1.0, Z_FRONT_IN, *SPEAKER_XY)
    return air.cut(front).cut(speaker())


def speaker():
    sx, sy, sz = SPEAKER
    z1 = Z_FRONT_IN - SPK_GASKET
    return box(sx, sy, z1 - sz, z1, *SPEAKER_XY)


def notch(sx):
    """Snap notch in the shell outer wall for the light-edge hook on side sx."""
    d, L, h = HOOK
    x = sx * (BOARD_W / 2 + FIT + WALL)
    zc = (LE_Z0 + Z_NP) / 2
    return box(2 * (d + 0.2), L + 0.4, zc - h / 2 - 0.2, zc + h / 2 + 0.2, x, LE_Y0 + L / 2)


def seal_line():
    """Seal centre line: the wall centre line, jogging inward round each side screw boss."""
    f = face(wire(SEAL_D))
    for sx in (-1, 1):
        for y in SIDE_SCREWS_Y:
            f = f.cut(cq.Face.makeFromWires(cq.Wire.makePolygon(
                [V(sx * SEAL_SIDE_X, y - SEAL_JOG, 0), V(sx * (SEAL_SIDE_X + 10), y - SEAL_JOG, 0),
                 V(sx * (SEAL_SIDE_X + 10), y + SEAL_JOG, 0), V(sx * SEAL_SIDE_X, y + SEAL_JOG, 0)], close=True)))
    return f.Faces()[0].outerWire()


def seal_groove():
    w = seal_line()
    f = face(w.offset2D(SEAL_GROOVE_W / 2, "arc")[0], [w.offset2D(-SEAL_GROOVE_W / 2, "arc")[0]])
    return prism(f, Z_SEAM - SEAL_GROOVE_D, Z_SEAM + 1)


def seal_inside(z0, z1):
    """Region enclosed by the groove's inner edge, as a slab between z0 and z1."""
    return prism(face(seal_line().offset2D(-SEAL_GROOVE_W / 2, "arc")[0]), z0, z1)


def back_cover():
    c = prism(face(wire(**OUT)), 0, Z_SEAM).faces("<Z").edges().fillet(EDGE_R)
    c = c.cut(seal_groove())
    for x, y in SCREWS:
        c = c.cut(cyl(SCREW_CLEAR, (x, y, -1), (0, 0, 1), Z_SEAM + 2))
        c = c.cut(cyl(SCREW_HEAD_D, (x, y, -1), (0, 0, 1), 1 + SCREW_HEAD_H))
    for i, (x, y) in enumerate(POSTS):
        c = c.union(box(POST, POST, Z_SEAM - 0.01, Z_BOARD_F, x, y))
        if i in POST_PIN[1]:  # locating pin into the board's NPTH hole, stops short of the B face
            c = c.union(cyl(POST_PIN[0], (x, y, Z_BOARD_F - 0.01), (0, 0, 1), BOARD_T - 0.2))
    c = c.union(mount())
    return c.edges(cq.selectors.BoxSelector((-MOUNT_NECK_D / 2 - 0.1, MOUNT_Y - MOUNT_NECK_D / 2 - 0.1, -0.05),
                                            (MOUNT_NECK_D / 2 + 0.1, MOUNT_Y + MOUNT_NECK_D / 2 + 0.1, 0.05))) \
        .fillet(MOUNT_ROOT_R)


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
    return neck.union(cap.edges("<Z").chamfer(0.3))


def key_frame(name):
    """(point on the outer wall face, inward axis) for a key."""
    x, y = B.key(name)["at"]
    xo = BOARD_W / 2 + FIT + WALL
    return {"left": ((-xo, y, Z_KEY), (1, 0, 0)), "right": ((xo, y, Z_KEY), (-1, 0, 0)),
            "bottom": ((x, BOT_Y - FIT - END_WALL, Z_KEY), (0, 1, 0))}[KEY_SIDE[name]]


def key_wall(name):
    return END_WALL if KEY_SIDE[name] == "bottom" else WALL


def plunger(name):
    """Key plunger: cap in the counterbore, shaft through the wall with one 2 x 1 O-ring groove."""
    bore_len = KEY_BOSS_H + key_wall(name) - KEY_CAP_DEPTH
    shaft = KEY_CAP_DEPTH + bore_len - KEY_GAP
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


def window_strip(zone):
    return box(zone_window(zone)[3] + 2 * WIN_LAP, WIN_H + 2 * WIN_LAP, 0, WIN_T)


def placed_window(zone):
    c, n, t, L = zone_window(zone)
    f = (c[0] + n[0] * (FIT + WIN_T / 2), c[1] + n[1] * (FIT + WIN_T / 2))
    pl = cq.Plane(origin=(f[0], f[1], Z_LED), xDir=(t[0], t[1], 0), normal=(n[0], n[1], 0))
    return cq.Workplane(pl).rect(L + 2 * WIN_LAP, WIN_H + 2 * WIN_LAP).extrude(WIN_T / 2, both=True)


def als_window():
    return cyl(ALS_WIN_D, (0, 0, 0), (0, 0, 1), ALS_WIN_T)


# ---------------------------------------------------------------- outer parts
def light_edge():
    """Smoked translucent ring round the forehead. Light from each window crosses it, turns at the 45-degree
    outer-bottom face (total internal reflection) and leaves through the front face toward the rider."""
    keep_y = half_plane_y(LE_Y0, LE_Z0 - 5, Z_NP + 5)
    shell_face = face(wire(**OUT))
    ring = prism(face(wire(OUT["d"] + LE_T, OUT["top"], OUT["bot"]), [wire(**OUT)]), LE_Z0, Z_NP)
    # 45-degree reflector: keep only what lies inside a 45-degree draft grown from the shell outline at LE_Z0
    draft = cq.Workplane().add(cq.Solid.extrudeLinear(shell_face, V(0, 0, LE_T + 0.01), taper=-45)).translate((0, 0, LE_Z0))
    ring = ring.intersect(draft.union(prism(face(wire(OUT["d"] + LE_T + 1, OUT["top"], OUT["bot"])), LE_Z0 + LE_T, Z_NP)))
    flange = prism(face(wire(**OUT), [wire(OUT["d"] - LE_FLANGE, OUT["top"], OUT["bot"])]), Z_NP - LE_FLANGE_T, Z_NP)
    lw, lh = LE_LIP
    lip = prism(face(wire(OUT["d"] + LE_T, OUT["top"], OUT["bot"]), [wire(OUT["d"] + LE_T - lw, OUT["top"], OUT["bot"])]),
                Z_NP - 0.01, Z_NP + lh)
    le = ring.union(flange).union(lip).intersect(keep_y)
    for c, n in zone_corners():
        t = (-n[1], n[0])
        le = le.cut(oriented_box((c[0] + n[0] * (LE_T - LE_DIVIDER) / 2, c[1] + n[1] * (LE_T - LE_DIVIDER) / 2), n, t,
                                 LE_T - LE_DIVIDER + 0.02, LE_DIVIDER, LE_Z0 - 1, Z_NP - LE_FLANGE_T))
    for sx in (-1, 1):
        le = le.union(hook(sx))
    return le


def zone_corners():
    """(point on the shell outer outline, outward normal) where the top zone meets each shoulder zone."""
    out = []
    for x, y in stretched(OUT["top"], OUT["bot"]):
        if y == max(p[1] for p in stretched(OUT["top"], OUT["bot"])):
            sx = 1 if x > 0 else -1
            n = (sx * math.sin(math.pi / 8), math.cos(math.pi / 8))   # bisector of the top and 45-degree shoulder
            out.append(((x + n[0] * OUT["d"] / math.cos(math.pi / 8), y + n[1] * OUT["d"] / math.cos(math.pi / 8)), n))
    return out


def hook(sx):
    d, L, h = HOOK
    x = sx * (BOARD_W / 2 + FIT + WALL)
    zc = (LE_Z0 + Z_NP) / 2
    return box(d + 0.01, L, zc - h / 2, zc + h / 2, x - sx * (d / 2 - 0.005), LE_Y0 + L / 2 + 0.2)


def nameplate():
    """Mood nameplate: decorative, non-conductive, no magnets. Thin over the GNSS patch, holes over the ambient
    light sensor and the barometer vent, tongue under the shell ridge; the light-edge flange holds the rest."""
    o = OUT["d"] - 0.2
    body = prism(face(wire(o, OUT["top"], OUT["bot"])), Z_FRONT, Z_NP).intersect(half_plane_y(NP_Y0 + 3.1, 0, 99))
    tongue = prism(face(wire(o, OUT["top"], OUT["bot"])), Z_FRONT, Z_FRONT + NP_TONGUE_T) \
        .intersect(half_plane_y(NP_Y0 + 2.1, 0, 99)).intersect(half_plane_y(NP_Y0 + 3.2, 0, 99, up=False))
    half_w = (BOARD_W / 2 + FIT + WALL) - LE_FLANGE - 0.3 - 0.2
    np_ = body.union(tongue.intersect(box(2 * half_w, 10, 0, 99, 0, NP_Y0 + 2)))
    # edge under the light-edge flange
    np_ = np_.cut(prism(face(wire(o + 1, OUT["top"], OUT["bot"]), [wire(OUT["d"] - LE_FLANGE - 0.3, OUT["top"], OUT["bot"])]),
                        Z_NP - LE_FLANGE_T - 0.1, Z_NP + 1))
    # thin over the patch (from the back)
    xs, ys = zip(*B.patch()["courtyard"])
    np_ = np_.cut(box(max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, Z_FRONT - 1, Z_NP - NP_THIN,
                      (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2))
    ax, ay = B.als()["at"]
    np_ = np_.cut(cyl(NP_HOLE_ALS, (ax, ay, Z_FRONT - 1), (0, 0, 1), NP_T + 2))
    np_ = np_.cut(cyl(NP_HOLE_VENT, (VENT[0], VENT[1], Z_FRONT - 1), (0, 0, 1), NP_T + 2))
    if NP_TEXT:
        txt = cq.Workplane("XY").workplane(offset=Z_NP - (0 if NP_RELIEF > 0 else -NP_RELIEF)).center(0, NP_TEXT_Y) \
            .text(NP_TEXT, NP_TEXT_SIZE, abs(NP_RELIEF), kind="bold", halign="center", valign="center")
        np_ = np_.union(txt) if NP_RELIEF > 0 else np_.cut(txt)
    return np_


def fpc_wrap(grow=0.0):
    """Envelope of the screen FPC from the panel's back round the board edge onto the F side up to J8."""
    x0, y0, x1, y1 = B.fpc()
    edge = min(p[0] for p in BOARD_PTS) if x0 < 0 else max(p[0] for p in BOARD_PTS)
    sgn = -1 if x0 < 0 else 1
    z0, z1 = Z_BOARD_F - 0.3 - grow, Z_FRONT_IN - SCREEN[2] + 0.3 + grow
    wrap = box(1.8 + grow, y1 - y0 + 2 * grow, z0, z1, edge + sgn * (1.8 + grow) / 2, (y0 + y1) / 2)
    flat = box(x1 - x0, y1 - y0, z0, Z_BOARD_F, (x0 + x1) / 2, (y0 + y1) / 2)
    return wrap.union(flat)


# ---------------------------------------------------------------- contents and assembly
def contents():
    bx, by, bz = BATTERY
    brd = prism(face(wire()), Z_BOARD_F, Z_BOARD_B)
    for p in B.parts():  # locating holes for the back-cover pins
        if "NPTH" in p["fp"]:
            brd = brd.cut(cyl(1.6, (*p["at"], Z_BOARD_F - 1), (0, 0, 1), BOARD_T + 2))
    return {
        "board": brd,
        "battery": box(bx, by, Z_BAT, Z_BAT + bz, 0, BATTERY_Y),
        "screen": box(SCREEN[0], SCREEN[1], Z_FRONT_IN - SCREEN[2], Z_FRONT_IN, 0, SCREEN_Y),
        "speaker": speaker(),
    }


def parts():
    return {"front_shell": front_shell(), "back_cover": back_cover(), "lens": lens(),
            "plunger_side": plunger("K1"), "plunger_bottom": plunger("K4"),
            "led_window_top": window_strip("top"), "led_window_shoulder": window_strip("left"),
            "als_window": als_window(), "light_edge": light_edge(), "nameplate": nameplate()}


COLORS = {"front_shell": (0.25, 0.25, 0.27), "back_cover": (0.18, 0.18, 0.2), "plunger": (0.85, 0.35, 0.1),
          "window": (0.75, 0.88, 0.95), "lens": (0.16, 0.2, 0.26), "light_edge": (0.3, 0.22, 0.18),
          "nameplate": (0.9, 0.5, 0.15), "board": (0.1, 0.45, 0.2), "parts": (0.55, 0.6, 0.55),
          "battery": (0.7, 0.72, 0.75), "screen": (0.05, 0.05, 0.08), "speaker": (0.6, 0.55, 0.5)}


def placed(p):
    """[(name, color key, solid in place)] for the whole device."""
    items = [("front_shell", "front_shell", p["front_shell"]), ("back_cover", "back_cover", p["back_cover"]),
             ("lens", "lens", p["lens"].translate((0, ACTIVE_Y, Z_FRONT - LENS_T))),
             ("light_edge", "light_edge", p["light_edge"]), ("nameplate", "nameplate", p["nameplate"])]
    items += [(f"plunger_{k}", "plunger", placed_plunger(k)) for k in B.KEY_NETS]
    items += [(f"window_{z}", "window", placed_window(z)) for z in ZONES]
    ax, ay = B.als()["at"]
    items.append(("als_window", "window", p["als_window"].translate((ax, ay, Z_FRONT_IN))))
    items += [(n, n, s) for n, s in contents().items()]
    items += [(f"part_{r}", "parts", s) for r, s in board_parts().items()]
    return items


def assembly(items):
    a = cq.Assembly(name="openride")
    for name, ck, s in items:
        a.add(s, name=name, color=cq.Color(*COLORS[ck]))
    return a


def explode_dz(name):
    """z offset per mm of explode, by layer: back cover down, contents in place, front shell up, outer parts higher."""
    if name == "back_cover":
        return -1.0
    if name == "battery":
        return -0.4
    if name in ("front_shell", "lens", "als_window") or name.startswith(("window_", "plunger_")):
        return 1.0
    if name == "nameplate":
        return 1.6
    if name == "light_edge":
        return 2.2
    return 0.0


def check_export(shape, stem):
    """STEP reads back as one valid solid of the same volume; STL is closed (every edge on two triangles)."""
    assert shape.val().isValid() and len(shape.solids().vals()) == 1, stem
    back = cq.importers.importStep(stem + ".step").val()
    assert back.isValid() and abs(back.Volume() - shape.val().Volume()) < 1e-3 * shape.val().Volume(), stem
    with open(stem + ".stl", "rb") as f:
        data = f.read()
    n = struct.unpack("<I", data[80:84])[0]  # OCCT writes binary STL
    tris = [struct.unpack("<12f", data[84 + 50 * i:84 + 50 * i + 48])[3:] for i in range(n)]
    edges = collections.Counter()
    for t in tris:
        t = (t[0:3], t[3:6], t[6:9])
        for i in range(3):
            edges[tuple(sorted((t[i], t[(i + 1) % 3])))] += 1
    bad = sum(1 for c in edges.values() if c != 2)
    assert tris and bad == 0, f"{stem}.stl: {bad} open edges"
    print(f"ok {os.path.basename(stem)}: volume {shape.val().Volume():.0f} mm3, {len(tris)} triangles")


def write_glb(items, path):
    """One mesh per part, metres, glTF axes (x right, y up, z toward the viewer: same as ours) for three.js."""
    import numpy as np
    import trimesh
    sc = trimesh.Scene()
    for name, ck, s in items:
        v, t = s.val().tessellate(0.05, 0.2)
        m = trimesh.Trimesh(np.array([(p.x, p.y, p.z) for p in v]) / 1000, np.array(t), process=True)
        mat = trimesh.visual.material.PBRMaterial(name=ck, baseColorFactor=[*COLORS[ck], 1.0], metallicFactor=0.0,
                                                  roughnessFactor=0.7)
        m.visual = trimesh.visual.TextureVisuals(material=mat)
        sc.add_geometry(m, node_name=name, geom_name=name)
    sc.export(path)
    back = trimesh.load(path)
    assert sorted(back.geometry) == sorted(n for n, _, _ in items), "GLB parts differ"
    open_meshes = [n for n, g in back.geometry.items() if not g.is_watertight]
    assert not open_meshes, f"GLB meshes not closed: {open_meshes}"
    print(f"ok assembly.glb: {len(back.geometry)} meshes, {os.path.getsize(path) // 1024} KB, "
          f"bounds {np.round(back.bounds * 1000, 1).tolist()} mm")


def fixed_stamp(path):
    """OCCT writes the export time into the STEP header; pin it so a rebuild only diffs on geometry."""
    with open(path, encoding="utf-8") as f:
        t = f.read()
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(re.sub(r"'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d'", "'2026-01-01T00:00:00'", t, count=1))


def main(out):
    os.makedirs(out, exist_ok=True)
    p = parts()
    items = placed(p)
    write_glb(items, os.path.join(out, "assembly.glb"))  # before the STL export meshes the same shapes finer
    for n, s in p.items():
        cq.exporters.export(s, os.path.join(out, n + ".step"))
        fixed_stamp(os.path.join(out, n + ".step"))
        cq.exporters.export(s, os.path.join(out, n + ".stl"), tolerance=0.02, angularTolerance=0.1)
    assembly(items).export(os.path.join(out, "assembly.step"))
    fixed_stamp(os.path.join(out, "assembly.step"))
    for n, s in p.items():
        check_export(s, os.path.join(out, n))
    print(f"inner shell {BOARD_W + 2 * (FIT + WALL):.1f} x {TOP_Y - BOT_Y + 2 * (FIT + END_WALL):.1f} x {Z_FRONT:.1f} mm, "
          f"with light edge +{LE_T:.1f} round the top, nameplate +{NP_T:.1f}, mount +{MOUNT_NECK_H + MOUNT_TAB_T:.2f}; "
          f"board F z {Z_BOARD_F:.2f}, {len(SCREWS)} screws, seal cord {seal_line().Length():.0f} mm, "
          f"speaker back chamber {speaker_back_chamber().val().Volume() / 1000:.2f} cm3")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
