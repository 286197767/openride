"""Parametric openride enclosure. `OPENRIDE_CASE=28|35 python enclosure.py OUTDIR` writes STEP, STL and GLB.

Inner shell (waterproof): front shell, back cover with a radial seal on its spigot, keys, lens, clear light windows.
Outer parts (not sealed, swappable): light block and mood nameplate, flush with the shell; the mount adapter
(Garmin quarter-turn), whose two screws also hold the back cover.
Numbers come from params.py (one case at a time), board and adapter geometry from their PCBs through board.py.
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
SQ2 = math.sqrt(2)
# ---------------------------------------------------------------- body outline (front frame)
BOARD_PTS = B.outline()
TOP_Y = max(p[1] for p in BOARD_PTS)
TH = max(abs(x) for x, y in BOARD_PTS if abs(y - TOP_Y) < 1e-6)     # half width of the flat top
W = max(max(abs(x) for x, _ in BOARD_PTS), SCREEN[0] / 2)            # long case: as wide as its panel
BOT_Y = BODY_BOT if BODY_BOT is not None else min(p[1] for p in BOARD_PTS)
SHOULDER_Y = TOP_Y - (W - TH)                                         # 45-degree shoulders, as on the board
BODY_PTS = [(-TH, TOP_Y), (TH, TOP_Y), (W, SHOULDER_Y), (W, BOT_Y), (-W, BOT_Y), (-W, SHOULDER_Y)]
SCREEN_Y = TOP_Y - FOREHEAD - SCREEN[1] / 2
ACTIVE_Y = TOP_Y - FOREHEAD - ACTIVE_TOP - ACTIVE[1] / 2   # window and lens follow the active area, not the module
BOARD_T = B.thickness()

# z stack, back to front
Z_SEAM = BACK_T
Z_BAT = Z_SEAM + FOAM
Z_BAT_TOP = Z_BAT + BATTERY[2]
Z_BOARD_F = Z_BAT_TOP + FRONT_PARTS_H
Z_BOARD_B = Z_BOARD_F + BOARD_T
Z_ADP = Z_BOARD_F - ADAPTER_GAP            # adapter part side (faces the board); its back is one board thickness lower
Z_ADP_BACK = Z_ADP - B.adapter_thickness()
B_H = {k: h for k, h, _ in B_HEIGHTS}
Z_FRONT_IN = Z_BOARD_B + B_H["GNSS_Patch"] + FIT  # the patch sets the depth
Z_FRONT = Z_FRONT_IN + FRONT_T             # one front plane: shell, nameplate and light block
Z_NPF = Z_FRONT - NP_T                     # nameplate pocket floor: the sealed forehead wall's outer face
Z_KEY = Z_BOARD_F - KEY_ACT_Z
Z_USB = Z_BOARD_F - USB_H / 2
LED_H = 1.0              # side-view LED height (待核 U23); F side: light leaves level with the parts behind the board
Z_LED = (Z_BOARD_F - LED_H / 2) if B.led(0)["side"] == "F" else (Z_BOARD_B + LED_H / 2)
LE_Z0 = Z_LED - WIN_H / 2 - WIN_LAP - 0.3  # light cavity floor (shell ledge), just below the window strips
Z_CAV1 = Z_FRONT - LE_CT                   # light cavity ceiling: the cover's inner face
Z_SPIGOT = Z_SEAM + SPIGOT_H

# offsets from the body outline (front view)
OUT_D = FIT + WALL                         # side and bottom walls' outer face
D_RW = FIT + WALL_LE                       # recessed forehead wall's outer face (the light cavity's inner wall)
D_OUT = OUT_D + LE_EXTRA                   # forehead outer face: light block's outer side
D_CAV0 = D_RW + LE_GAP                     # light block inner faces
LE_Y0 = SHOULDER_Y                         # light block's lower ends (seam across the side), at the shoulder base
X_RIB = TH                                 # zone ribs at the forehead's top corners
SCREW_X = W + OUT_D - SCREW_SKIN - INSERT_D / 2
SCREWS = [(sx * SCREW_X, SCREW_Y) for sx in (-1, 1)]

AP_W, AP_H = ACTIVE[0] + 2 * APERTURE_MARGIN, ACTIVE[1] + 2 * APERTURE_MARGIN
LENS_W, LENS_H = AP_W + 2 * LENS_MARGIN, AP_H + 2 * LENS_MARGIN
NP_Y0 = ACTIVE_Y + LENS_H / 2 + 0.6 + NP_TONGUE   # nameplate's visible lower edge; its tongue clears the lens recess
ZONES = {"left": (0, 1, 2, 3), "top": (4, 5, 6, 7), "right": (8, 9, 10, 11)}   # light.md section 1 lamp numbers
FITTED = {i for i in range(12) if not B.led(i)["dnp"]}


# ---------------------------------------------------------------- 2D helpers
def wire(d=0.0):
    """Body outline offset by d (rounded corners when d > 0)."""
    w = cq.Wire.makePolygon([V(x, y, 0) for x, y in BODY_PTS], close=True)
    return w.offset2D(d, "arc")[0] if d else w


def outer_wire():
    """Outer face of shell and light block, front view: side and bottom walls at OUT_D, the forehead (shoulders and
    top) at D_OUT so the light block fits flush; corners rounded CORNER_R."""
    xt, yt = TH + D_OUT * (SQ2 - 1), TOP_Y + D_OUT
    xo, ys, yb = W + OUT_D, SHOULDER_Y + D_OUT * SQ2 - OUT_D, BOT_Y - OUT_D
    f = face(cq.Wire.makePolygon([V(*p, 0) for p in [(-xt, yt), (xt, yt), (xo, ys), (xo, yb), (-xo, yb), (-xo, ys)]],
                                 close=True))
    f = f.fillet2D(CORNER_R[0], [v for v in f.Vertices() if v.Y > yb + 1])
    f = f.fillet2D(CORNER_R[1], [v for v in f.Vertices() if v.Y < yb + 0.01])
    return f.outerWire()


def ci_wire(d=0.0):
    """Light block cover's inner face (outer face less LE_CT), offset further by d."""
    return outer_wire().offset2D(-LE_CT + d, "arc")[0]


def face(w, holes=()):
    return cq.Face.makeFromWires(w, list(holes))


def prism(f, z0, z1):
    return cq.Workplane().add(cq.Solid.extrudeLinear(f, V(0, 0, z1 - z0)).translate(V(0, 0, z0)))


def band(d_out, d_in, z0, z1):
    """Ring between two body-outline offsets."""
    return prism(face(wire(d_out), [wire(d_in)]), z0, z1)


def rrect(w, h, r, z0, z1, x=0.0, y=0.0):
    b = cq.Workplane("XY").workplane(offset=z0).center(x, y).rect(w, h).extrude(z1 - z0)
    return b.edges("|Z").fillet(r) if r > 0 else b


def box(w, h, z0, z1, x=0.0, y=0.0):
    return rrect(w, h, 0, z0, z1, x, y)


def span(x0, x1, y0, y1, z0, z1):
    return box(abs(x1 - x0), abs(y1 - y0), min(z0, z1), max(z0, z1), (x0 + x1) / 2, (y0 + y1) / 2)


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


def polygon(w, n=400):
    """A closed wire as a list of points (for sampling, not for solids)."""
    return [(p.x, p.y) for p in (w.positionAt(i / n) for i in range(n))]


def wire_pts(pts):
    return cq.Wire.makePolygon([V(x, y, 0) for x, y in pts], close=True)


# ---------------------------------------------------------------- board-derived geometry
def edge_frame(p, pts=BOARD_PTS):
    """(foot on the nearest outline edge, outward unit normal, unit tangent) for a point inside it."""
    best = None
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        t = (dx / L, dy / L)
        s = max(0, min(L, (p[0] - a[0]) * t[0] + (p[1] - a[1]) * t[1]))
        f = (a[0] + t[0] * s, a[1] + t[1] * s)
        d = math.dist(p, f)
        if best is None or d < best[0]:
            best = (d, f, t)
    _, f, t = best
    cx, cy = sum(q[0] for q in pts) / n, sum(q[1] for q in pts) / n
    nrm = (t[1], -t[0])
    if (f[0] - cx) * nrm[0] + (f[1] - cy) * nrm[1] < 0:
        nrm = (-nrm[0], -nrm[1])
    return f, nrm, t


def led_entry(i):
    """Where LED i's light enters the light cavity (outer face of its clear strip), and the outward normal."""
    f, n, _ = edge_frame(B.led(i)["at"])
    d = D_RW - WIN_POCKET + WIN_T
    return (f[0] + n[0] * d, f[1] + n[1] * d, Z_LED), n


def zone_window(zone):
    """(centre on the body edge, outward normal, tangent, length) of the light window for a zone: all four pads."""
    ps = [B.led(i)["at"] for i in ZONES[zone]]
    f0, n, t = edge_frame(ps[0])
    f1, _, _ = edge_frame(ps[-1])
    return ((f0[0] + f1[0]) / 2, (f0[1] + f1[1]) / 2), n, t, math.dist(f0, f1) + WIN_PAD


def key_side(name):
    n = edge_frame(B.key(name)["at"])[1]
    return "bottom" if n[1] < -0.9 else "left" if n[0] < 0 else "right"


def part_height(p, table=None):
    table = table or (F_HEIGHTS if p["side"] == "F" else B_HEIGHTS)
    return next((h for k, h, _ in table if k in p["fp"]), DEFAULT_H)


def board_parts():
    """{ref: solid} of every board part with a height (DNP pads included: they may be fitted), from its courtyard
    hull and the height tables. The GNSS patch footprint takes both sizes: the solid is the case's PATCH square."""
    out = {}
    for p in B.parts():
        h = part_height(p)
        if h <= 0:
            continue
        assert len(p["courtyard"]) >= 3, f"{p['ref']} has no courtyard: the fit test would not see it"
        z0, z1 = (Z_BOARD_F - h, Z_BOARD_F) if p["side"] == "F" else (Z_BOARD_B, Z_BOARD_B + h)
        if "GNSS_Patch" in p["fp"]:
            out[p["ref"]] = box(PATCH, PATCH, z0, z1, *p["at"])
            continue
        w = cq.Wire.makePolygon([V(x, y, 0) for x, y in hull(p["courtyard"])], close=True)
        out[p["ref"]] = prism(face(w), z0, z1)
    return out


def adapter_parts():
    """{ref: solid} of the screen adapter's parts: on its part side, toward the mainboard (+z)."""
    out = {}
    for p in B.adapter_parts():
        h = part_height(p, ADP_HEIGHTS)
        if h <= 0:
            continue
        w = cq.Wire.makePolygon([V(x, y, 0) for x, y in hull(p["courtyard"])], close=True)
        out[p["ref"]] = prism(face(w), Z_ADP, Z_ADP + h)
    return out


def patch_box():
    x, y = B.patch()["at"]
    return x - PATCH / 2, y - PATCH / 2, x + PATCH / 2, y + PATCH / 2


def antenna_columns():
    """[(name, polygon)] that must stay free of plastic and metal: the sensor hub's antenna strip (from its
    footprint) and every keep-out zone named 天线净空 on the board."""
    x0, y0, x1, y1 = B.hub_antenna()
    out = [("E73 天线（封装）", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])]
    return out + [(k, v) for k, v in B.keepouts().items() if "天线净空" in k]


# ---------------------------------------------------------------- seal and screws
def seal_region():
    """Shell inner face in the seal zone: the cavity minus the two screw bosses, corners rounded SEAL_BEND_R so the
    cord bends gently. The spigot's outer face is this offset by -SEAL_GAP."""
    f = face(wire(FIT))
    for x, y in SCREWS:
        f = f.cut(cq.Face.makeFromWires(cq.Wire.makeCircle(INSERT_D / 2 + BOSS_WALL, V(x, y, 0), V(0, 0, 1))))
    w = f.Faces()[0].outerWire()
    return w.offset2D(-SEAL_BEND_R, "arc")[0].offset2D(SEAL_BEND_R, "arc")[0]


def seal_off(d):
    return seal_region().offset2D(d, "arc")[0]


def seal_groove():
    z0 = Z_SEAM + (SPIGOT_H - SEAL_GROOVE_W) / 2
    return prism(face(seal_off(1.0), [seal_off(-SEAL_GAP - SEAL_GROOVE_D)]), z0, z0 + SEAL_GROOVE_W)


def seal_cord():
    """The squeezed cord as it sits in the groove (for the assembly view): fills the groove depth plus the gap."""
    z0 = Z_SEAM + (SPIGOT_H - SEAL_CS) / 2
    return prism(face(seal_off(0), [seal_off(-SEAL_GAP - SEAL_GROOVE_D)]), z0, z0 + SEAL_CS * 0.8)


def seal_numbers():
    """Radial seal: squeeze and groove fill at nominal and +-0.1 mm gap (print tolerance), and why a face seal with
    two central screws would not work: the cover's ends as cantilevers under the cord's line load."""
    sq = {g: 1 - (SEAL_GROOVE_D + g) / SEAL_CS for g in (SEAL_GAP - 0.1, SEAL_GAP, SEAL_GAP + 0.1)}
    fill = math.pi / 4 * SEAL_CS ** 2 / (SEAL_GROOVE_W * SEAL_GROOVE_D)
    w_cover = 2 * (W + OUT_D)
    L = Y_TOP_OUT - SCREW_Y                      # longest end beyond the screw line
    q = 0.8                                      # N/mm: 1 mm silicone cord at 25 % squeeze, 50 Shore A (推测)
    F = q * (w_cover + 2 * L)                    # cord across the end and along both sides of it
    E_ASA = 2000.0
    lift = {}
    for t in (BACK_T, 5.0):
        I = w_cover * t ** 3 / 12
        lift[t] = F * L ** 3 / (8 * E_ASA * I)   # cantilever under a uniform load (spread along the end): w L^3 / 8EI
    return {"squeeze": sq, "fill": fill, "face_lift": lift, "face_load": F, "cord_len": seal_off(-SEAL_GAP - SEAL_GROOVE_D / 2).Length()}


Y_TOP_OUT = TOP_Y + D_OUT
Y_BOT_OUT = BOT_Y - OUT_D


# ---------------------------------------------------------------- inner shell
def front_shell():
    s = prism(face(outer_wire()), Z_SEAM, Z_FRONT).faces(">Z").edges().fillet(EDGE_R)
    s = s.cut(prism(face(wire(FIT)), Z_SEAM - 1, Z_FRONT_IN))
    # light block rebate over the forehead: everything outside the recessed wall from the cavity floor up
    s = s.cut(prism(face(wire(D_OUT + 2), [wire(D_RW)]), LE_Z0, Z_FRONT + 1).intersect(half_plane_y(LE_Y0, 0, 99)))
    # nameplate pocket, its lower edge under a lip of the shell
    s = s.cut(nameplate_pocket())
    # board B face rests on ribs in the forehead and, in the short case, on the speaker box at the bottom
    for x, y in RIBS:
        s = s.union(box(RIB, RIB, Z_BOARD_B, Z_FRONT_IN + 0.01, x, y))
    s = s.union(speaker_box())
    # screen window: aperture through, lens recess
    s = s.cut(box(AP_W, AP_H, Z_FRONT_IN - 1, Z_FRONT + 1, 0, ACTIVE_Y))
    s = s.cut(rrect(LENS_W, LENS_H, LENS_R, Z_FRONT - LENS_T - 0.2, Z_FRONT + 1, 0, ACTIVE_Y))
    # panel FPC: pocket where it wraps round the board edge (short case)
    s = s.cut(fpc_wrap(0.3))
    # light cavity: ribs (zone walls, touching the cover), floor rail that locates the cover, snap notches in the ribs
    for r in ribs():
        s = s.union(r)
    s = s.union(rail())
    for sx in (-1, 1):
        s = s.cut(snap_notch(sx))
    # screw bosses (outside the seal path) with heat-set insert holes
    s = s.union(prism(face(wire(FIT + 0.05)), Z_SEAM, Z_SEAM + BOSS_H).cut(prism(face(seal_region()), 0, 99)))
    for x, y in SCREWS:
        s = s.cut(cyl(INSERT_D, (x, y, Z_SEAM - 0.1), (0, 0, 1), INSERT_L + 0.1))
    # USB-C opening
    ux, uy = B.usb()["at"]
    side = -1 if ux < 0 else 1
    oy, oz, orr = USB_OPEN
    s = s.cut(cq.Workplane("YZ").workplane(offset=side * W - 5).center(uy, Z_USB)
              .rect(oy, oz).extrude(10).edges("|X").fillet(orr))
    # keys: pocket for cap and membrane, bore for the stem; a guide web halfway along a long free stem
    for k in B.KEY_NETS:
        s = s.cut(key_pocket(k))
        p, a = key_frame(k)
        s = s.cut(cyl(KEY_BORE, p, a, key_wall(k) + 1))
        if key_reach(k) - key_wall(k) > KEY_GUIDE[2]:
            s = s.union(key_guide(k))
    # light windows: slot through the recessed wall, locating pocket for the clear strip on its outer face
    for z in ZONES:
        c, n, t, L = zone_window(z)
        f = (c[0] + n[0] * FIT, c[1] + n[1] * FIT)       # on the cavity face
        s = s.cut(oriented_box((f[0] + n[0] * 5, f[1] + n[1] * 5), t, n, L, 10.2, Z_LED - WIN_H / 2, Z_LED + WIN_H / 2))
        g = (c[0] + n[0] * (D_RW + 0.5 - WIN_POCKET), c[1] + n[1] * (D_RW + 0.5 - WIN_POCKET))
        s = s.cut(oriented_box(g, t, n, L + 2 * WIN_LAP + 0.2, 1.0, Z_LED - WIN_H / 2 - WIN_LAP - 0.1,
                               Z_LED + WIN_H / 2 + WIN_LAP + 0.1))
    # ambient light: hole, clear disc pocket, light-shield tube down to the board (short) or the adapter (long)
    ax, ay = B.als()["at"]
    z0 = als_base()
    s = s.union(cyl(ALS_TUBE[1], (ax, ay, z0 + RIM_FOAM), (0, 0, 1), Z_FRONT_IN - z0 - RIM_FOAM + 0.01)
                .cut(cyl(ALS_TUBE[0], (ax, ay, z0), (0, 0, 1), Z_FRONT_IN)))
    s = s.cut(cyl(ALS_HOLE, (ax, ay, Z_FRONT_IN - 1), (0, 0, 1), FRONT_T + 2))
    s = s.cut(cyl(ALS_WIN_D + 0.2, (ax, ay, Z_FRONT_IN - 1), (0, 0, 1), 1 + ALS_WIN_T))
    # barometer vent: hole through the sealed forehead wall, membrane pocket on its outside, groove to the cavity
    s = s.cut(cyl(VENT[2], (*vent_xy(), Z_FRONT_IN - 1), (0, 0, 1), FRONT_T + 2))
    s = s.cut(vent_path())
    # speaker: membrane pocket and tilted outlet slots
    mx, my, md = MEMBRANE_POCKET
    s = s.cut(box(mx, my, Z_FRONT_IN - 1, Z_FRONT_IN + md, *SPEAKER_XY))
    for o in outlets():
        s = s.cut(o)
    return s


def slab(z0, z1):
    return box(400, 400, z0, z1)


def nameplate_pocket(grow=0.0, tongue_top=Z_FRONT - LE_LIP_T):
    """Nameplate area, from Z_NPF up: inside the recessed wall over the forehead, inside the side edges below it,
    down to NP_Y0; below that a tongue slot NP_TONGUE long under the shell's front skin (up to `tongue_top`)."""
    inner = prism(face(wire(D_RW + grow)), Z_NPF, Z_FRONT + 1)
    hw = W - 0.5 + grow
    area = half_plane_y(LE_Y0, 0, 99).union(box(2 * hw, 400, 0, 99, 0, NP_Y0 - grow + 200))
    tongue = inner.intersect(span(-hw, hw, NP_Y0 - NP_TONGUE - grow, NP_Y0 - grow + 0.01, Z_NPF - 1, tongue_top))
    return inner.intersect(area).union(tongue)


def als_base():
    """z the light-shield tube closes on: the board B face over the mainboard's light window, else the adapter."""
    return Z_BOARD_B if B.als_hole() else Z_ADP


def speaker_box():
    """Back-chamber rim (closes on the board or the adapter through foam) and the frame that holds the speaker."""
    x0, x1, ytop, w = SPK_RIM
    ybot = BOT_Y - FIT
    z0 = (Z_BOARD_B if SPK_BASE == "board" else Z_ADP) + RIM_FOAM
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
        p0 = (OUTLET_X, SPEAKER_XY[1] + dy, Z_FRONT_IN - 0.5)
        pl = cq.Plane(origin=p0, xDir=(1, 0, 0), normal=axis)
        out.append(cq.Workplane(pl).rect(L, w).extrude((FRONT_T + 2) / math.cos(a)))
    return out


def outlet_exit():
    """(x, y) of the outlet's centre where it leaves the front face."""
    a = math.radians(OUTLET[3])
    return OUTLET_X, SPEAKER_XY[1] - (FRONT_T + 0.5) * math.tan(a)


def speaker_back_chamber():
    """Sealed air behind the speaker: inside the rim, between its base and the front wall, minus frame and speaker."""
    x0, x1, ytop, w = SPK_RIM
    ybot = BOT_Y - FIT
    z0 = Z_BOARD_B if SPK_BASE == "board" else Z_ADP
    air = box(x1 - x0 - 2 * w, ytop - w - ybot, z0, Z_FRONT_IN, (x0 + x1) / 2, (ytop - w + ybot) / 2)
    air = air.intersect(prism(face(wire(FIT)), z0, Z_FRONT_IN))
    sx, sy, _ = SPEAKER
    front = box(sx + 0.4 + 2 * SPK_FRAME, sy + 0.4 + 2 * SPK_FRAME, Z_FRONT_IN - SPK_GASKET - 1.0, Z_FRONT_IN, *SPEAKER_XY)
    air = air.cut(front).cut(speaker())
    for n, s in adapter_parts().items():
        air = air.cut(s)
    return air


def speaker():
    sx, sy, sz = SPEAKER
    z1 = Z_FRONT_IN - SPK_GASKET
    return box(sx, sy, z1 - sz, z1, *SPEAKER_XY)


def vent_xy():
    return VENT[0], TOP_Y - VENT[1]


def vent_path():
    """Membrane pocket on the sealed wall's outer face and the groove from it up to the light cavity (under the
    nameplate and the block's lip). Air reaches the cavity, then the outside through the block's seams."""
    x, y = vent_xy()
    gw, gd = VENT_GROOVE
    pocket = cyl(VENT[3] + 0.2, (x, y, Z_NPF - VENT[4]), (0, 0, 1), VENT[4] + 0.01)
    groove = span(x - gw / 2, x + gw / 2, y, TOP_Y + D_CAV0 + 0.3, Z_NPF - gd, Z_NPF + 0.01)
    return pocket.union(groove)


def ribs():
    """Zone walls: in the planes x = +-X_RIB across the light cavity, from its floor to the cover's inner faces."""
    cav = prism(face(ci_wire(), [wire(D_RW)]), LE_Z0 - 0.01, Z_CAV1)
    return [span(sx * X_RIB - LE_RIB_T / 2, sx * X_RIB + LE_RIB_T / 2, TOP_Y - 5, TOP_Y + D_OUT, LE_Z0 - 0.01, Z_CAV1)
            .intersect(cav) for sx in (-1, 1)]


def rail():
    """Rail on the cavity floor just inside the cover's side wall: locates the block, LE_SLOT clear."""
    rw, rh = LE_RAIL
    r = prism(face(ci_wire(-LE_SLOT), [ci_wire(-LE_SLOT - rw)]), LE_Z0 - 0.01, LE_Z0 + rh)
    return r.intersect(prism(face(wire(D_OUT + 1), [wire(D_RW + 0.5)]), 0, 99))   # only where the cavity is


def snap_y():
    """Radial span of the snap tab on the top band: clear of the window strip and the rail."""
    y0 = TOP_Y + D_RW - WIN_POCKET + WIN_T + 0.3
    return y0, y0 + SNAP_W


def snap_x(sx):
    """x of the rib face the hook catches (top-zone side)."""
    return sx * (X_RIB - LE_RIB_T / 2)


def snap_z():
    """(tab tip z, hook top z)."""
    z0 = LE_Z0 + LE_RAIL[1] + 0.4
    return z0, z0 + SNAP_HOOK


def snap_notch(sx):
    y0, y1 = snap_y()
    z0, z1 = snap_z()
    x = snap_x(sx)
    return span(x - sx * 0.01, x + sx * (SNAP_D + 0.1), y0 - 0.2, y1 + 0.2, z0 - 0.1, z1 + 0.1)


def snap_tab(sx):
    """Tab hanging from the cover's front inside the top zone beside rib sx, hook toward the rib: SNAP_RAMP lead-in
    below, SNAP_RETURN return above (the block pulls off by hand). One profile, so the tab and hook share no seam."""
    y0, y1 = snap_y()
    z0, z1 = snap_z()
    x = snap_x(sx) - sx * LE_SLOT
    d = SNAP_D + LE_SLOT                        # reaches SNAP_D past the rib face
    r, q = d / math.tan(math.radians(SNAP_RAMP)), d / math.tan(math.radians(SNAP_RETURN))
    top = Z_CAV1 + LE_CT / 2                    # rooted inside the cover
    pts = [(x - sx * SNAP_T, top), (x - sx * SNAP_T, z0), (x, z0), (x + sx * d, z0 + r), (x + sx * d, z1 - q),
           (x, z1), (x, top)]
    return cq.Workplane("XZ", origin=(0, y0, 0)).polyline(pts).close().extrude(-(y1 - y0))


def snap_numbers():
    """(bending strain, fitting force N, pull-off force N for both snaps): eps = 1.5 t d / L^2, P = E w t^2 eps / 6L,
    W = P (mu + tan a) / (1 - mu tan a) (Bayer snap-fit guide, rectangular cantilever)."""
    L = Z_CAV1 - (snap_z()[0] + SNAP_HOOK / 2)
    eps = 1.5 * SNAP_T * SNAP_D / L ** 2
    P = E_BLOCK * SNAP_W * SNAP_T ** 2 * eps / (6 * L)

    def force(deg):
        ta = math.tan(math.radians(deg))
        return 2 * P * (MU + ta) / (1 - MU * ta)
    return eps, force(SNAP_RAMP), force(SNAP_RETURN)


def back_cover():
    """Flat plate (no boss outside), spigot with the cord groove, posts that press the board, two screw holes."""
    c = prism(face(outer_wire()), 0, Z_SEAM).faces("<Z").edges().fillet(EDGE_R)
    for i, (x, y) in enumerate(POSTS):
        c = c.union(box(POST, POST, Z_SEAM - 0.01, Z_BOARD_F, x, y))
        if i in POST_PIN[1]:  # locating pin into the board's NPTH hole, stops short of the B face
            c = c.union(cyl(POST_PIN[0], (x, y, Z_BOARD_F - 0.01), (0, 0, 1), BOARD_T - 0.2))
    c = c.union(prism(face(seal_off(-SEAL_GAP), [seal_off(-SEAL_GAP - SPIGOT_T)]), Z_SEAM - 0.01, Z_SPIGOT))
    c = c.cut(seal_groove())
    for x, y in SCREWS:
        c = c.cut(cyl(SCREW_CLEAR, (x, y, -1), (0, 0, 1), Z_SEAM + 2))
    return c


def screw(x, y):
    """M2 pan head screw as placed: head sunk in the mount, shank through the cover into the insert."""
    z = -MOUNT_T
    return cyl(SCREW_HEAD_D, (x, y, z), (0, 0, 1), SCREW_HEAD_H).union(
        cyl(2.0, (x, y, z + SCREW_HEAD_H - 0.01), (0, 0, 1), SCREW_L + 0.01))


def mount():
    """Mount adapter (D6): bar across the back carrying the two screws, round platform, neck, cap with two tabs along
    x, detent groove on the outer face. Hollowed from the device side."""
    zb = -MOUNT_T
    bw = 2 * (W + OUT_D) - 0.4                  # 0.2 inside the body outline at each end
    m = rrect(bw, MOUNT_BAR_H, MOUNT_BAR_H / 2 - 0.01, zb, 0, 0, SCREW_Y)
    m = m.union(cyl(MOUNT_BASE[0], (0, MOUNT_Y, 0), (0, 0, -1), MOUNT_T + MOUNT_BASE[1]))
    zn = zb - MOUNT_BASE[1]                     # platform face
    neck = cyl(MOUNT_NECK_D, (0, MOUNT_Y, zn + 0.01), (0, 0, -1), MOUNT_NECK_H + 0.01)
    zc = zn - MOUNT_NECK_H                      # tab underside
    cap = cyl(MOUNT_NECK_D, (0, MOUNT_Y, zc), (0, 0, -1), MOUNT_TAB_T)
    tabs = box(MOUNT_TAB_SPAN, MOUNT_TAB_W, zc - MOUNT_TAB_T, zc, 0, MOUNT_Y) \
        .intersect(cyl(MOUNT_TAB_SPAN, (0, MOUNT_Y, zc), (0, 0, -1), MOUNT_TAB_T))
    cap = cap.union(tabs).edges("<Z").chamfer(0.3)
    m = m.union(neck).union(cap)
    m = m.edges(cq.selectors.BoxSelector((-MOUNT_NECK_D / 2 - 0.1, MOUNT_Y - MOUNT_NECK_D / 2 - 0.1, zn - 0.05),
                                         (MOUNT_NECK_D / 2 + 0.1, MOUNT_Y + MOUNT_NECK_D / 2 + 0.1, zn + 0.05))) \
        .fillet(MOUNT_ROOT_R)
    r0, r1, w0, w1, dd = MOUNT_DETENT
    zo = zc - MOUNT_TAB_T                       # outer face
    for sx in (-1, 1):
        pts = [(sx * r0, MOUNT_Y - w0 / 2), (sx * r1, MOUNT_Y - w1 / 2), (sx * r1, MOUNT_Y + w1 / 2),
               (sx * r0, MOUNT_Y + w0 / 2)]
        m = m.cut(cq.Workplane("XY").workplane(offset=zo - 1).polyline(pts).close().extrude(1 + dd))
    for x, y in SCREWS:
        m = m.cut(cyl(SCREW_CLEAR, (x, y, zb - 1), (0, 0, 1), MOUNT_T + 2))
        m = m.cut(cyl(SCREW_HEAD_D + 0.2, (x, y, zb - 1), (0, 0, 1), 1 + SCREW_HEAD_H + 0.1))
    depth, rib = MOUNT_HOLLOW
    for sx in (-1, 1):                          # pockets between the platform and the screw bosses
        xa, xb = MOUNT_BASE[0] / 2 + rib, SCREW_X - SCREW_HEAD_D / 2 - 0.2 - rib
        m = m.cut(span(sx * xa, sx * xb, SCREW_Y - MOUNT_BAR_H / 2 + rib, SCREW_Y + MOUNT_BAR_H / 2 - rib, -depth, 1))
    m = m.cut(cyl(MOUNT_NECK_D - 2 * rib, (0, MOUNT_Y, 1), (0, 0, -1), 1 + depth))
    return m


def key_frame(name):
    """(point on the outer wall face, inward axis) for a key."""
    x, y = B.key(name)["at"]
    xo = W + OUT_D
    return {"left": ((-xo, y, Z_KEY), (1, 0, 0)), "right": ((xo, y, Z_KEY), (-1, 0, 0)),
            "bottom": ((x, Y_BOT_OUT, Z_KEY), (0, 1, 0))}[key_side(name)]


def key_wall(name):
    return WALL


def key_pocket_depth():
    return KEY_CAP[2] - KEY_PROUD + KEY_MEMBRANE


def key_actuator(name):
    """Actuator face along the push axis: the switch courtyard edge facing the wall."""
    _, a = key_frame(name)
    return min(px * a[0] + py * a[1] for px, py in B.key(name)["courtyard"])


def key_reach(name):
    """Outer wall face to the switch actuator, along the push axis."""
    p, a = key_frame(name)
    return key_actuator(name) - (p[0] * a[0] + p[1] * a[1])


def key_plane(name, depth):
    """Workplane on the wall face at `depth` along the push axis, x along the wall, y along z."""
    p, a = key_frame(name)
    o = (p[0] + a[0] * depth, p[1] + a[1] * depth, p[2])
    t = (0, 1, 0) if a[0] else (1, 0, 0)
    return cq.Workplane(cq.Plane(origin=o, xDir=t, normal=a))


def key_pocket(name):
    L, H, _ = KEY_CAP
    c = KEY_CLEAR
    return key_plane(name, -0.5).rect(L + 2 * c, H + 2 * c).extrude(key_pocket_depth() + 0.5) \
        .edges(key_sel(name)).fillet(KEY_R + c)


def key_sel(name):
    return "|X" if key_frame(name)[1][0] else "|Y"


def key(name):
    """TPU key as placed: cap (proud KEY_PROUD), membrane on the pocket floor, stem to KEY_GAP short of the switch."""
    L, H, T = KEY_CAP
    c = KEY_CLEAR
    cap = key_plane(name, -KEY_PROUD).rect(L, H).extrude(T).edges(key_sel(name)).fillet(KEY_R)
    mem = key_plane(name, T - KEY_PROUD).rect(L + 2 * c - 0.1, H + 2 * c - 0.1).extrude(KEY_MEMBRANE) \
        .edges(key_sel(name)).fillet(KEY_R + c - 0.05)
    p, a = key_frame(name)
    d0 = key_pocket_depth()
    stem = cyl(KEY_STEM, (p[0] + a[0] * (d0 - 0.01), p[1] + a[1] * (d0 - 0.01), p[2]), a, key_reach(name) - KEY_GAP - d0 + 0.01)
    return cap.union(mem).union(stem)


def key_guide(name):
    """Web from the front wall that holds a long stem halfway along its free length."""
    p, a = key_frame(name)
    d = key_wall(name) + (key_reach(name) - key_wall(name)) / 2
    c = (p[0] + a[0] * d, p[1] + a[1] * d)
    gw, gt, _ = KEY_GUIDE
    z0 = Z_KEY - KEY_BORE / 2 - 1.2
    web = box(gw if a[0] == 0 else gt, gt if a[0] == 0 else gw, z0, Z_FRONT_IN + 0.01, *c)
    return web.cut(cyl(KEY_BORE, (c[0] - a[0] * 5, c[1] - a[1] * 5, Z_KEY), a, 10))


def lens():
    return rrect(LENS_W - 0.2, LENS_H - 0.2, LENS_R - 0.1, 0, LENS_T)


def window_strip(zone):
    return box(zone_window(zone)[3] + 2 * WIN_LAP, WIN_H + 2 * WIN_LAP, 0, WIN_T)


def placed_window(zone):
    c, n, t, L = zone_window(zone)
    d = D_RW - WIN_POCKET + WIN_T / 2
    f = (c[0] + n[0] * d, c[1] + n[1] * d)
    pl = cq.Plane(origin=(f[0], f[1], Z_LED), xDir=(t[0], t[1], 0), normal=(n[0], n[1], 0))
    return cq.Workplane(pl).rect(L + 2 * WIN_LAP, WIN_H + 2 * WIN_LAP).extrude(WIN_T / 2, both=True)


def als_window():
    return cyl(ALS_WIN_D, (0, 0, 0), (0, 0, 1), ALS_WIN_T)


def vent_membrane():
    return cyl(VENT[3], (0, 0, 0), (0, 0, 1), VENT[4])


def fpc_antenna():
    """Module 2.4 GHz FPC antenna on the inside of the bottom end wall, above the seal spigot."""
    L, h, t = FPC_ANT
    y = BOT_Y - FIT
    return span(-L / 2, L / 2, y, y + t, Z_SPIGOT + 0.3, Z_SPIGOT + 0.3 + h)


# ---------------------------------------------------------------- outer parts
def light_block():
    """Smoked frosted cover over the forehead's light cavity: outer side and front, flush with the shell (same outline,
    same front plane, same edge fillet), a lip over the nameplate's edge, a snap tab beside each rib."""
    blk = prism(face(outer_wire()), LE_Z0, Z_FRONT).faces(">Z").edges().fillet(EDGE_R)
    blk = blk.intersect(half_plane_y(LE_Y0 + LE_GAP, 0, 99))
    blk = blk.cut(prism(face(ci_wire()), LE_Z0 - 1, Z_CAV1))
    blk = blk.cut(prism(face(wire(D_CAV0)), LE_Z0 - 1, Z_FRONT - LE_LIP_T))
    blk = blk.cut(prism(face(wire(D_RW - LE_LIP)), 0, 99))
    for sx in (-1, 1):
        blk = blk.union(snap_tab(sx))
    for z in ZONES:                             # the clear strips reach past the cavity at the shoulders' lower ends
        c, n, t, L = zone_window(z)
        d = D_RW - WIN_POCKET + WIN_T / 2
        pl = cq.Plane(origin=(c[0] + n[0] * d, c[1] + n[1] * d, Z_LED), xDir=(t[0], t[1], 0), normal=(n[0], n[1], 0))
        blk = blk.cut(cq.Workplane(pl).rect(L + 2 * WIN_LAP + 2 * LE_GAP, WIN_H + 2 * WIN_LAP + 2 * LE_GAP)
                      .extrude(WIN_T / 2 + LE_GAP, both=True))
    return blk


def nameplate():
    """Mood nameplate: decorative, non-conductive, no magnets. Fills its pocket flush with the front; edges stepped
    under the block's lip (top and shoulders) and the shell's lip (bottom tongue)."""
    np_ = nameplate_pocket(-LE_GAP, Z_FRONT - LE_LIP_T - 0.05).intersect(slab(Z_NPF, Z_FRONT))
    np_ = np_.cut(band(D_RW + 1, D_RW - LE_LIP - LE_GAP, Z_FRONT - LE_LIP_T - 0.05, Z_FRONT + 1)
                  .intersect(half_plane_y(LE_Y0, 0, 99)))
    if NP_TEXT:
        txt = cq.Workplane("XY").workplane(offset=Z_FRONT + NP_RELIEF).center(0, NP_TEXT_Y) \
            .text(NP_TEXT, NP_TEXT_SIZE, -NP_RELIEF + 0.01, kind="bold", halign="center", valign="center")
        np_ = np_.cut(txt)
    return np_


def zone_of(x):
    return "left" if x < -X_RIB else "right" if x > X_RIB else "top"


def uniformity(leds=None, end=2.0):
    """{zone: min / max} of front-face luminance along the visible band's centre line (params: light-uniformity
    model), each zone lit by its own LEDs only (the ribs are opaque), all at the same drive; `end` mm next to the
    ribs and the block's lower ends left out. `leds`: the pad numbers lit (default all 12)."""
    mid = polygon(wire((D_RW - LE_LIP + D_OUT) / 2), 2000)
    out = {}
    for z, ids in ZONES.items():
        src = [led_entry(i)[0] for i in ids if leds is None or i in leds]
        if not src:
            continue
        e = []
        for x, y in mid:
            if y < LE_Y0 + end or abs(abs(x) - X_RIB) < end + LE_RIB_T / 2 or zone_of(x) != z:
                continue
            e.append(sum((Z_FRONT - sz) / d * math.exp(-d / LE_MFP) / d ** 2 for sx, sy, sz in src
                         for d in [math.dist((x, y, Z_FRONT), (sx, sy, sz))]))
        out[z] = min(e) / max(e)
    return out


def fpc_wrap(grow=0.0):
    """Envelope of the panel FPC. Short case: from the panel's back round the board edge onto the F side into the
    adapter's connector. Long case: straight down from the panel's bottom edge, past the board, into the adapter tail."""
    if C["fpc"] == "side":
        x0, y0, x1, y1 = B.fpc()
        edge = min(p[0] for p in BOARD_PTS) if x0 < 0 else max(p[0] for p in BOARD_PTS)
        sgn = -1 if x0 < 0 else 1
        z0, z1 = Z_ADP - 0.3 - grow, Z_FRONT_IN - SCREEN[2] + 0.3 + grow
        wrap = box(1.8 + grow, y1 - y0 + 2 * grow, z0, z1, edge + sgn * (1.8 + grow) / 2, (y0 + y1) / 2)
        flat = box(x1 - x0, y1 - y0, Z_ADP, Z_BOARD_F - 0.2, (x0 + x1) / 2, (y0 + y1) / 2)
        return wrap.union(flat)
    ref = next(p for p in B.adapter_parts() if "FFC" in p["fp"])
    xs, ys = zip(*ref["courtyard"])
    yb = SCREEN_Y - SCREEN[1] / 2
    return span(min(xs) + 1 - grow, max(xs) - 1 + grow, yb + grow, yb - 4.0 - grow,
                Z_ADP + part_height(ref, ADP_HEIGHTS), Z_FRONT_IN - SCREEN[2] + 0.3 + grow)


# ---------------------------------------------------------------- contents and assembly
def contents():
    bx, by, bz = BATTERY
    brd = prism(face(wire_pts(BOARD_PTS)), Z_BOARD_F, Z_BOARD_B)
    for p in B.parts():  # locating holes and the light window
        m = re.search(r"NPTH_([\d.]+)mm", p["fp"])
        if m:
            brd = brd.cut(cyl(float(m[1]), (*p["at"], Z_BOARD_F - 1), (0, 0, 1), BOARD_T + 2))
    adp = prism(face(wire_pts(B.adapter_outline())), Z_ADP_BACK, Z_ADP)
    return {
        "board": brd,
        "adapter": adp,
        "battery": box(bx, by, Z_BAT, Z_BAT + bz, 0, BATTERY_Y),
        "screen": box(SCREEN[0], SCREEN[1], Z_FRONT_IN - SCREEN[2], Z_FRONT_IN, 0, SCREEN_Y),
        "speaker": speaker(),
        "fpc_antenna": fpc_antenna(),
    }


def parts():
    return {"front_shell": front_shell(), "back_cover": back_cover(), "lens": lens(),
            **{f"key_{k}": key(k) for k in B.KEY_NETS},
            "led_window_top": window_strip("top"), "led_window_shoulder": window_strip("left"),
            "als_window": als_window(), "vent_membrane": vent_membrane(), "seal_cord": seal_cord(),
            "light_block": light_block(), "nameplate": nameplate(), "mount": mount()}


COLORS = {"front_shell": (0.25, 0.25, 0.27), "back_cover": (0.18, 0.18, 0.2), "mount": (0.12, 0.12, 0.14),
          "key": (0.85, 0.35, 0.1), "window": (0.75, 0.88, 0.95), "lens": (0.16, 0.2, 0.26),
          "light_block": (0.42, 0.3, 0.24), "nameplate": (0.9, 0.5, 0.15), "board": (0.1, 0.45, 0.2),
          "adapter": (0.1, 0.4, 0.3), "parts": (0.55, 0.6, 0.55), "battery": (0.7, 0.72, 0.75),
          "screen": (0.05, 0.05, 0.08), "speaker": (0.6, 0.55, 0.5), "fpc_antenna": (0.8, 0.6, 0.2),
          "seal": (0.9, 0.2, 0.2), "screw": (0.6, 0.6, 0.65), "membrane": (0.95, 0.95, 0.95)}


def placed(p):
    """[(name, color key, solid in place)] for the whole device."""
    items = [("front_shell", "front_shell", p["front_shell"]), ("back_cover", "back_cover", p["back_cover"]),
             ("lens", "lens", p["lens"].translate((0, ACTIVE_Y, Z_FRONT - LENS_T))),
             ("light_block", "light_block", p["light_block"]), ("nameplate", "nameplate", p["nameplate"]),
             ("mount", "mount", p["mount"]), ("seal_cord", "seal", p["seal_cord"])]
    items += [(f"key_{k}", "key", p[f"key_{k}"]) for k in B.KEY_NETS]
    items += [(f"window_{z}", "window", placed_window(z)) for z in ZONES]
    items += [(f"screw_{i}", "screw", screw(x, y)) for i, (x, y) in enumerate(SCREWS)]
    ax, ay = B.als()["at"]
    items.append(("als_window", "window", p["als_window"].translate((ax, ay, Z_FRONT_IN))))
    items.append(("vent_membrane", "membrane", p["vent_membrane"].translate((*vent_xy(), Z_NPF - VENT[4]))))
    items += [(n, n, s) for n, s in contents().items()]
    items += [(f"part_{r}", "parts", s) for r, s in board_parts().items()]
    items += [(f"adp_{r}", "parts", s) for r, s in adapter_parts().items()]
    return items


def assembly(items):
    a = cq.Assembly(name=f"openride-{CASE}")
    for name, ck, s in items:
        a.add(s, name=name, color=cq.Color(*COLORS[ck]))
    return a


def explode_dz(name):
    """z offset per mm of explode, by layer: back cover down, contents in place, front shell up, outer parts higher."""
    if name in ("back_cover", "seal_cord"):
        return -1.0
    if name == "mount" or name.startswith("screw_"):
        return -1.8
    if name in ("battery", "fpc_antenna"):
        return -0.4
    if name in ("front_shell", "lens", "als_window", "vent_membrane") or name.startswith(("window_", "key_")):
        return 1.0
    if name == "nameplate":
        return 1.6
    if name == "light_block":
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


def size():
    """Body width, height, thickness (back face to front face; the mount adapter not included)."""
    return 2 * (W + OUT_D), Y_TOP_OUT - Y_BOT_OUT, Z_FRONT


def chin():
    """Active area bottom edge to the body's bottom face."""
    return ACTIVE_Y - ACTIVE[1] / 2 - Y_BOT_OUT


def mount_height():
    return MOUNT_T + MOUNT_BASE[1] + MOUNT_NECK_H + MOUNT_TAB_T


def report():
    eps, fit_f, pull_f = snap_numbers()
    sn = seal_numbers()
    w, h, t = size()
    u12, u6 = uniformity(), uniformity(FITTED)
    return (f"{C['name']}: body {w:.1f} x {h:.1f} x {t:.1f} mm (light block and nameplate flush), mount adapter "
            f"+{mount_height():.2f} ({mount().val().Volume() * 1.07e-3:.1f} g ASA); chin {chin():.2f}, forehead "
            f"{Y_TOP_OUT - (ACTIVE_Y + ACTIVE[1] / 2):.2f}; board F z {Z_BOARD_F:.2f}, LED to front {Z_FRONT - Z_LED:.2f}; "
            f"{len(SCREWS)} screws at x +-{SCREW_X:.2f}; radial seal squeeze "
            + "/".join(f"{v * 100:.0f}" for v in sn["squeeze"].values())
            + f" % (gap -0.1/0/+0.1), fill {sn['fill'] * 100:.0f} %, cord {sn['cord_len']:.0f} mm; face seal with "
            f"these screws would lift {sn['face_lift'][BACK_T]:.1f} mm ({BACK_T} mm cover) / {sn['face_lift'][5.0]:.1f} mm "
            f"(5 mm) at the ends under {sn['face_load']:.0f} N; speaker back chamber "
            f"{speaker_back_chamber().val().Volume() / 1000:.2f} cm3; snap strain {eps * 100:.2f} %, on {fit_f:.1f} N, "
            f"off {pull_f:.1f} N; light uniformity 12 pads " + ", ".join(f"{z} {v:.2f}" for z, v in u12.items())
            + f"; {len(FITTED)} fitted " + ", ".join(f"{z} {v:.2f}" for z, v in u6.items()))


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
    print(report())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("out", CASE))
