"""Review renders of the assembly: python render.py OUTDIR -> front.png back.png side.png section.png.
Flat-shaded triangles, painter's order, orthographic. Good enough to review shape, not for photos."""
import os
import sys

import cadquery as cq
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import enclosure as E  # noqa: E402
from params import KEYS, MATERIAL  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", "DejaVu Sans"]

COLORS = {"front_shell": (0.33, 0.34, 0.37), "back_cover": (0.26, 0.27, 0.3), "plunger": (0.85, 0.35, 0.1),
          "board": (0.1, 0.5, 0.25), "parts": (0.55, 0.65, 0.55), "battery": (0.72, 0.74, 0.78),
          "patch": (0.88, 0.76, 0.52), "screen": (0.06, 0.06, 0.09), "lens": (0.16, 0.2, 0.26)}


def scene():
    p = E.parts()
    items = [(p["front_shell"], "front_shell"), (p["back_cover"], "back_cover")]
    items += [(E.placed_plunger(k), "plunger") for k in KEYS]
    return items + [(s, n) for n, s in E.contents().items()]


def tris(shape):
    v, t = shape.val().tessellate(0.05, 0.2)
    v = np.array([(p.x, p.y, p.z) for p in v])
    return v[np.array(t)]


def camera(d):
    d = np.asarray(d, float) / np.linalg.norm(d)
    right = np.cross([0, 1, 0], d)
    right /= np.linalg.norm(right)
    return np.array([right, np.cross(d, right), d])


def draw(ax, items, d, cut=None, px_per_mm=8):
    """z-buffer raster: per pixel the nearest triangle wins; outlines where the object changes."""
    R = camera(d)
    light = R.T @ np.array([-0.35, 0.6, 0.75])
    light /= np.linalg.norm(light)
    P, C, ids = [], [], []
    for i, (shape, name) in enumerate(items):
        if cut is not None:
            shape = shape.intersect(cut)
            if not shape.solids().vals():
                continue
        T = tris(shape)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        keep = n @ R[2] > 1e-6
        T, n = T[keep], n[keep]
        P.append(T @ R.T)
        C.append(np.clip(np.array(COLORS[name])[None, :] * (0.45 + 0.75 * np.clip(n @ light, 0, 1))[:, None], 0, 1))
        ids.append(np.full(len(T), i + 1))
    P, C, ids = np.concatenate(P), np.concatenate(C), np.concatenate(ids)
    lo = P[:, :, :2].reshape(-1, 2).min(0) - 4
    hi = P[:, :, :2].reshape(-1, 2).max(0) + 4
    W, H = np.ceil((hi - lo) * px_per_mm).astype(int)
    xy = (P[:, :, :2] - lo) * px_per_mm
    zbuf = np.full((H, W), -np.inf)
    img = np.ones((H, W, 3))
    obj = np.zeros((H, W), int)
    for t in range(len(P)):
        (x0, y0), (x1, y1), (x2, y2) = xy[t]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        cx0, cx1 = int(max(min(x0, x1, x2), 0)), int(min(max(x0, x1, x2) + 1, W))
        cy0, cy1 = int(max(min(y0, y1, y2), 0)), int(min(max(y0, y1, y2) + 1, H))
        gx, gy = np.meshgrid(np.arange(cx0, cx1) + 0.5, np.arange(cy0, cy1) + 0.5)
        l0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
        l1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        z = l0 * P[t, 0, 2] + l1 * P[t, 1, 2] + l2 * P[t, 2, 2]
        zb = zbuf[cy0:cy1, cx0:cx1]
        win = inside & (z > zb)
        zb[win] = z[win]
        img[cy0:cy1, cx0:cx1][win] = C[t]
        obj[cy0:cy1, cx0:cx1][win] = ids[t]
    edge = np.zeros_like(obj, bool)
    edge[1:, :] |= obj[1:, :] != obj[:-1, :]
    edge[:, 1:] |= obj[:, 1:] != obj[:, :-1]
    img[edge] *= 0.25
    ax.imshow(img, origin="lower", interpolation="lanczos")
    ax.axis("off")


def main(out):
    os.makedirs(out, exist_ok=True)
    size = f"{E.OUT_W:.1f} × {E.OUT_H:.1f} × {E.Z_FRONT:.1f} mm（另加安装座 {E.MOUNT_NECK_H + E.MOUNT_TAB_T:.2f} mm），{MATERIAL}"
    views = {
        "front": ("正面：屏、顶部 GNSS 天线窗口、左 K1、右 K2/K3、底 K4", (0.45, 0.3, 1), None),
        "back": (f"背面：Garmin 四分之一转安装座、{len(E.SCREWS)} 颗 M2 螺丝、气压计透气孔", (-0.45, 0.3, -1), None),
        "side": ("右侧：K2、USB-C 开口、K3（左为正面）", (1, 0, 0), None),
        "section": ("x = 0 剖视：屏、GNSS 贴片、主板、器件区、电池、后盖与安装座", (1, 0, 0),
                    cq.Workplane().box(200, 200, 200).translate((-100, 0, 0))),
    }
    items = scene()
    for name, (title, d, cut) in views.items():
        fig, ax = plt.subplots(figsize=(6, 8) if name in ("front", "back") else (8, 6), dpi=150)
        draw(ax, items, d, cut)
        ax.set_title(f"{title}\n{size}", fontsize=9)
        fig.savefig(os.path.join(out, name + ".png"), bbox_inches="tight", facecolor="white")
        plt.close(fig)
        print("wrote", name + ".png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
