"""pins.py <stl> [axis x|y|z ...]: pin holes and pin bosses of a chain link or mount, by a Hough vote on face normals.

Faces whose normal is square to the axis vote for circle centres at radius R_MIN..R_MAX along and against their normal,
weighted by area. Peaks are pin centres in the plane square to the axis: (u, v), radius, span along the axis, votes.
"""
import sys

import numpy as np
import trimesh

R_MIN, R_MAX, R_STEP = 1.0, 6.0, 0.1   # pin and hole radii on these chains sit at 1.5..4 mm
CELL = 0.5                              # vote grid, mm | centre then refined to the voters' weighted mean
SQUARE = 0.05                           # |normal . axis| under this counts as a side face


def pins(m, axis, top=6, min_arc=0.35, radii=None):
    """Peaks for one axis (x | y | z or a vector), best first. Plane axes: u = axis x Z, v = axis x u. min_arc: fraction of a full circle the voting faces must cover."""
    a, u_ax, v_ax = axis_frame(axis)
    n, c, w = m.face_normals, m.triangles_center, m.area_faces
    k = np.abs(n @ a) < SQUARE
    n2 = np.c_[n[k] @ u_ax, n[k] @ v_ax]; n2 /= np.linalg.norm(n2, axis=1)[:, None]
    c2 = np.c_[c[k] @ u_ax, c[k] @ v_ax]; ca = c[k] @ a; w = w[k]
    out = []
    for r in (np.arange(R_MIN, R_MAX + 1e-9, R_STEP) if radii is None else radii):
        for s in (1, -1):                       # hole: normal points at the centre | boss: away from it
            p = c2 + s * r * n2
            key = np.round(p / CELL).astype(int)
            _, inv = np.unique(key, axis=0, return_inverse=True)
            votes = np.bincount(inv.ravel(), weights=w)
            for i in np.argsort(votes)[::-1][:top]:
                sel = inv.ravel() == i
                ang = np.arctan2(n2[sel, 1], n2[sel, 0])
                cover = len(np.unique(np.round(ang / (np.pi / 18)))) / 36   # 10 deg bins
                if cover < min_arc: continue
                uv = np.average(p[sel], axis=0, weights=w[sel])
                out.append({"uv": uv, "c": u_ax * uv[0] + v_ax * uv[1] + a * (ca[sel].min() + ca[sel].max()) / 2,
                            "r": round(r, 1), "kind": "hole" if s > 0 else "boss",
                            "span": (round(ca[sel].min(), 2), round(ca[sel].max(), 2)), "votes": round(votes[i], 1),
                            "cover": round(cover, 2)})
    out.sort(key=lambda d: -d["votes"])
    best = []
    for d in out:                               # one peak per centre and kind
        if all(np.linalg.norm(d["uv"] - b["uv"]) > 1.0 or d["kind"] != b["kind"] for b in best): best.append(d)
    return best[:top]


def axis_frame(axis):
    a = np.eye(3)["xyz".index(axis)] if isinstance(axis, str) else np.asarray(axis, float) / np.linalg.norm(axis)
    u = np.cross(a, [0, 0, 1]) if abs(a[2]) < 0.9 else np.cross(a, [1, 0, 0]); u /= np.linalg.norm(u)
    return a, u, np.cross(a, u)


def lobe(m, r, deg=(0, 180), step=1.0, kind="boss", tol=0.3):
    """Best horizontal pin axis for lobes of radius r, axis angle about Z searched over deg.
    Returns (axis, centre 3D at mid span, span length, votes) or None. Mounts print turned about Z."""
    best = None
    for d in np.arange(*deg, step):
        ax = [np.cos(np.radians(d)), np.sin(np.radians(d)), 0]
        for p in pins(m, ax, top=10, min_arc=0.15, radii=np.arange(r - tol, r + tol + 1e-9, R_STEP)):
            if p["kind"] != kind or abs(p["r"] - r) > tol: continue
            if best is None or p["votes"] > best[3]:
                best = (axis_frame(ax)[0], p["c"], p["span"][1] - p["span"][0], p["votes"])
            break
    return best


if __name__ == "__main__":
    m = trimesh.load(sys.argv[1])
    for ax in (sys.argv[2:] or ["x", "y", "z"]):
        for d in pins(m, ax):
            print(ax, d["kind"], "uv", np.round(d["uv"], 2).tolist(), "r", d["r"], "span", d["span"], "votes", d["votes"], "cover", d["cover"])
