"""Flux as it stands: stock A1 mini plus every fitted mod, one STL per part in the world frame.

    ~/Projects/Assets/cad/.venv/bin/python -I assemble.py

Reads  ref/stock-community/*.stl   stock parts, MakerWorld 2266460 at 2x, from tools/mw3mf.py
       ref/measured/*.stl           1:1 parts from STEP, tools/step2parts.py: toolhead (770920), x beam end cap (452803)
                                    z-top-cap-588771.stl: the whole 588771 STEP compound, export_stl, 0.05 mm
       ../jobs/<name>/...           mod meshes as printed
Writes stl/stock/<part>.stl         stock machine, parts the mods replace left out
       stl/stock-only/<part>.stl    stock parts off Flux: purge arm, x end cap
       stl/mods/<part>.stl          fitted mods
       parts.json                   part, group, source, kind (official | community | rebuilt), pose note

Frame: mm | +X printer left | +Y front | Z up | z 0 the table | x 0 y 0 the base footprint centre.
Same frame as Solder's model. Every placement below is read off the community mesh and photos, none measured on Flux.
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from mw3mf import items
from pins import lobe, pins
from scipy.optimize import minimize

D = Path(__file__).resolve().parent
REF = D / "ref" / "stock-community"
MEAS = D / "ref" / "measured"
JOBS = D.parent / "jobs"
OUT = D / "stl"

R = trimesh.transformations.rotation_matrix
AX = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}

FOOT_SINK = 2.0   # feet sit this far up into the base's foot pockets, guess
FOOT_H = 7.0      # foot height, community mesh at 2x


def load(name):
    return trimesh.load(REF / f"{name}.stl")


def turn(m, *steps):
    """steps like ("x", 90): rotate about the part's own bbox centre, in order."""
    m = m.copy()
    for ax, deg in steps:
        m.apply_transform(R(np.radians(deg), AX[ax], m.bounds.mean(0)))
    return m


def put(m, x=None, y=None, z=None):
    """Each arg is (anchor, value): anchor min | mid | max of the bbox on that axis."""
    m = m.copy()
    t = np.zeros(3)
    for i, a in enumerate((x, y, z)):
        if a is None: continue
        k, v = a
        cur = {"min": m.bounds[0, i], "max": m.bounds[1, i], "mid": m.bounds.mean(0)[i]}[k]
        t[i] = v - cur
    m.apply_translation(t)
    return m


EXTRA_VIEWS = {}   # close-ups the mod section adds
parts = {}   # name -> (mesh, group, source, kind, note)


def add(name, m, group="stock", source="makerworld 2266460 x2", kind="community", note=""):
    parts[name] = (m, group, source, kind, note)
    return m


# base
base_z0 = FOOT_H - FOOT_SINK
base = add("base", put(turn(load("base-core"), ("z", 180)), ("mid", 0), ("mid", 0), ("min", base_z0)))
BASE_TOP = base_z0 + 50.0                # flat top of the base, community mesh
TOWER = np.array([-67.0, -99.5])         # tower socket centre, read off the base mesh
SOCKET_FLOOR = base_z0 + 30.0
RAIL_X = 59.0                            # Y rail line on the base
for i, (sx, sy) in enumerate([(85, 137), (-85, 137), (85, -137), (-85, -137)]):
    add(f"foot-{i + 1}", put(load("foot"), ("mid", sx), ("mid", sy), ("min", 0)), note="corner, bottom-plate photo ±3 mm")

# tower
tower = add("z-column", put(load("z-axis"), ("mid", TOWER[0]), ("mid", TOWER[1]), ("min", SOCKET_FLOOR)))
TOWER_TOP = tower.bounds[1, 2]
TOWER_FRONT = tower.bounds[1, 1]
# z top cap, 1:1 STEP: body 50 x 50 on the tower, screw tab and two clips hanging down, tab on the tower back.
# The STEP has it upside down, tab on -X: ZCAP_TURN maps (x, y, z) to (y, x, -z).
# Its top kept where the community cap's was, so the printer stays the official 365 tall.
ZCAP_TURN = np.array([[0, 1, 0, 0], [1, 0, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1.0]])
zc = trimesh.load(MEAS / "z-top-cap-588771.stl"); zc.apply_transform(ZCAP_TURN)
add("z-column-cap", put(zc, ("mid", TOWER[0]), ("max", TOWER[1] + 25), ("max", TOWER_TOP + 6)),
    source="makerworld 588771, 1:1 STEP")
add("z-rail", put(turn(load("z-axis-rail"), ("x", 90)), ("mid", TOWER[0]), ("max", TOWER_FRONT + 3), ("max", TOWER_TOP - 12)))

# bed, plate at the front stop of its travel is y +90, render pose has it centred
BED_Y = 0.0
carriage = add("bed-carriage", put(load("bed-rail"), ("mid", RAIL_X), ("mid", BED_Y), ("min", BASE_TOP - 2)))
bed = add("bed", put(turn(load("bed-base"), ("x", 180)), ("mid", RAIL_X), ("mid", BED_Y), ("min", carriage.bounds[1, 2] - 2)))
BED_TOP = bed.bounds[1, 2]
plate = add("plate", put(turn(load("pei-plate"), ("z", 180)), ("mid", RAIL_X), ("min", bed.bounds[0, 1]), ("min", BED_TOP)))
PLATE_TOP = plate.bounds[1, 2]
add("bed-rear", put(turn(load("bed-back"), ("x", 180)), ("mid", RAIL_X), ("min", bed.bounds[0, 1] - 4), ("max", BED_TOP + 2)))

# x motor box on the tower, gantry height set by the nozzle pose
NOZZLE_GAP = 100.0      # nozzle tip above the plate in the render pose, mid travel so the chains show their run
TH_X = RAIL_X           # toolhead over the plate centre
CORE_BACK = 10.0        # core-back slab, its boss rides the tower groove
cb = turn(load("core-back"), ("x", 90))
core = turn(load("a1-mini-logo-core"), ("x", 90), ("z", 180))
CYC = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])   # x->y, y->z, z->x


def cyc(m):
    m = m.copy(); c = m.bounds.mean(0); m.apply_translation(-c); m.apply_transform(CYC); m.apply_translation(c); return m


gantry = {}   # built with the x beam centre at z 0, lifted as one below
gantry["x-motor-core-back"] = put(cb, ("mid", TOWER[0]), ("min", TOWER_FRONT - (cb.extents[1] - CORE_BACK)), ("mid", 0))
gantry["x-motor-box"] = core = put(core, ("mid", TOWER[0]), ("min", TOWER_FRONT + CORE_BACK), ("mid", 0))
side = turn(load("core-side"), ("z", 90))
gantry["x-motor-side"] = put(side, ("min", core.bounds[1, 0]), ("mid", core.bounds.mean(0)[1]), ("mid", 0))
BEAM_Y = core.bounds.mean(0)[1] - 8          # beam sits a little behind the box mid depth, from photos
beam = gantry["x-beam"] = put(turn(load("x-axis-arm"), ("z", 90)), ("min", core.bounds[1, 0] - 6), ("mid", BEAM_Y), ("mid", 0))
xr = gantry["x-rail"] = put(turn(load("x-axis-rail"), ("z", 90)), ("min", beam.bounds[0, 0] + 14), ("min", beam.bounds[1, 1] - 3), ("mid", 0))
gantry["x-cutter-lever"] = put(turn(load("cutter-pusher"), ("z", -90)), ("max", core.bounds[1, 0] + 12), ("mid", core.bounds.mean(0)[1] - 10), ("min", core.bounds[1, 2] - 2))
gantry["x-motor-cable-port"] = put(load("arm-data-cable"), ("mid", core.bounds.mean(0)[0]), ("mid", core.bounds.mean(0)[1] - 15), ("min", core.bounds[1, 2] - 4))

# toolhead on the x rail
RAIL_FRONT = xr.bounds[1, 1]
thf = put(turn(load("th-front"), ("z", 180)), ("mid", TH_X), ("min", RAIL_FRONT), ("mid", 8))
gantry["th-front"] = thf
FLANGE_TOP = thf.bounds[0, 2] + 12.0
gantry["th-back"] = thb = put(cyc(load("th-back")), ("max", thf.bounds[0, 0] + 22), ("min", RAIL_FRONT), ("min", FLANGE_TOP))
gantry["th-cable-port"] = put(load("th-data-cable"), ("mid", thb.bounds.mean(0)[0]), ("mid", thb.bounds.mean(0)[1]), ("min", thb.bounds[1, 2] - 2))
gantry["th-coupler"] = put(load("th-buffer"), ("mid", thf.bounds.mean(0)[0] + 3), ("mid", thf.bounds[1, 1] - 14), ("min", thf.bounds[1, 2] - 8))
gantry["th-fan"] = put(turn(load("spinner"), ("x", 90)), ("mid", TH_X - 1), ("min", thf.bounds[1, 1] - 2), ("mid", thf.bounds[0, 2] + 36))
duct = gantry["th-duct"] = put(turn(load("th-cooling"), ("z", 90)), ("mid", TH_X), ("mid", thf.bounds.mean(0)[1] + 4), ("max", thf.bounds[0, 2] + 4))
noz = gantry["hotend"] = put(load("nozzle"), ("mid", TH_X), ("mid", thf.bounds.mean(0)[1] + 4), ("max", thf.bounds[0, 2] + 18))
lift = PLATE_TOP + NOZZLE_GAP - noz.bounds[0, 2]

# toolhead: one 1:1 body from the A1 STEP (makerworld 770920, measured, A1 and A1 mini share the module).
# The community toolhead pieces stay only as datums: their nozzle places it, the head chain mount reads th-back.
TH_COMMUNITY = ("th-front", "th-back", "th-cable-port", "th-coupler", "th-fan", "th-duct", "hotend")
th_ref = {n: gantry.pop(n).bounds + [[0, 0, lift]] for n in TH_COMMUNITY}
A1_TO_FLUX = np.array([[-1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])   # A1 STEP: +X right, Y up, +Z front
TIP_A1 = np.array([-2.2, 157.7, 8.2])   # nozzle tip in the A1 STEP frame, its lowest vertices
th = trimesh.load(MEAS / "toolhead-a1.stl"); th.apply_transform(A1_TO_FLUX)
tip = A1_TO_FLUX[:3, :3] @ TIP_A1
th.apply_translation(np.array([TH_X, th_ref["hotend"].mean(0)[1], th_ref["hotend"][0, 2]]) - tip)
# Y: the carriage wraps the rail, its back face seated on the beam front at rail height
rz = xr.bounds[:, 2] + lift; v = th.vertices
th.apply_translation([0, beam.bounds[1, 1] - v[(v[:, 2] > rz[0]) & (v[:, 2] < rz[1]), 1].min(), 0])
for n, m in gantry.items():
    m = m.copy(); m.apply_translation([0, 0, lift]); add(n, m)
add("toolhead", th, source="makerworld 770920 A1 STEP, 1:1 measured")
GANTRY_Z = lift

# x beam end cap, 1:1 STEP: open side (STEP +Z) slid over the beam's free end, logo face out
END_CAP_OVER = 2.0   # cap end face past the beam end, guess
xb = parts["x-beam"][0].bounds
cap_raw = trimesh.load(MEAS / "x-end-cap.stl")
CAP_TURN = R(np.radians(-90), AX["y"], cap_raw.bounds.mean(0))   # shared by both caps: turn() pivots on each one's own bbox
cap = cap_raw.copy(); cap.apply_transform(CAP_TURN)
cap_at = put(cap, ("max", xb[1, 0] + END_CAP_OVER), ("mid", xb.mean(0)[1]), ("mid", xb.mean(0)[2]))
add("x-end-cap", cap_at, group="stock-only", source="makerworld 452803, 1:1 STEP", note="purge arm socket underneath")
# Flux: same cap without the purge arm socket or logo, same STEP frame, so it takes the stock cap's move
clean = trimesh.load(JOBS / "x-end-cap/out/x-end-cap-clean.stl"); clean.apply_transform(CAP_TURN)
clean.apply_translation(cap_at.bounds[0] - cap.bounds[0])
add("x-end-cap-clean", clean, group="mods", source="jobs/x-end-cap/build.py from makerworld 452803", kind="community",
    note="purge socket and logo removed")

# purge arm on the beam's left end, snapped on Flux: stock render only
pw = put(turn(load("purge-wiper-2"), ("z", 90)), ("min", beam.bounds[1, 0] - 12), ("mid", BEAM_Y + 6), ("max", beam.bounds[1, 2] + 8))
pw.apply_translation([0, 0, lift])
add("purge-arm", pw, group="stock-only", note="snapped on Flux, README")

# base fittings
SCREEN_TILT = -38.0   # base front pod slope, read off the base mesh: z 55 at y 98 down to z 16 at y 148
SCREEN_Y, SCREEN_Z = 123.0, 38.0   # pod slope mid point plus half the screen thickness
add("screen", put(turn(load("screen"), ("z", 180), ("x", SCREEN_TILT)), ("mid", -67), ("mid", SCREEN_Y), ("mid", SCREEN_Z)),
    note="laid on the base pod slope")


# ---------------------------------------------------------------- mods
SPOOL_SRC = D / "src" / "makerworld-1769411" / "spool-holder.3mf"
B = lambda n: parts[n][0].bounds


def mesh_of(src, name):
    return dict(items(src))[name]


def obb(m):
    """Mesh turned onto its oriented bounding box, longest side on Z."""
    m = m.copy(); m.apply_transform(np.linalg.inv(m.bounding_box_oriented.primitive.transform)); return m


def bezier(p0, t0, p1, t1, k0, k1, n=400):
    """Cubic from p0 leaving along t0 to p1 arriving along t1, handle lengths k0 k1."""
    p0, p1, t0, t1 = map(np.asarray, (p0, p1, t0, t1))
    c = [p0, p0 + k0 * t0 / np.linalg.norm(t0), p1 - k1 * t1 / np.linalg.norm(t1), p1]
    u = np.linspace(0, 1, n)[:, None]
    return (1 - u) ** 3 * c[0] + 3 * (1 - u) ** 2 * u * c[1] + 3 * (1 - u) * u ** 2 * c[2] + u ** 3 * c[3]


def link_pins(link):
    """Link centred and turned so its female pin F (outer plates) sits at -Y, male pin M at +Y, pin axis X.
    Pins are the plate end arcs found by tools/pins.py. Returns (mesh, F, M)."""
    l = link.copy(); l.apply_translation(-l.bounds.mean(0))
    a, b = pins(l, "x")[:2]
    f, m = (a, b) if np.ptp(a["span"]) > np.ptp(b["span"]) else (b, a)
    F, M = f["c"], m["c"]
    if M[1] < F[1]:                                   # half turn about Z: X flips, pins stay on the X axis line
        T = R(np.pi, AX["z"]); l.apply_transform(T); F, M = T[:3, :3] @ F, T[:3, :3] @ M
    return l, F, M


def bend_limits(l, F, M, step=2.0):
    """Joint stops: the next link hung on M, turned about the pin axis (+X) each way until it bites into this one.
    Returns (most negative, most positive) angle in degrees, +θ turns the next link toward +Z."""
    nxt = l.copy(); nxt.apply_translation(M - F)
    base = l.intersection(nxt).volume
    lim = []
    for sgn in (-1, 1):
        th = 0.0
        while th < 90:
            t = nxt.copy(); t.apply_transform(R(np.radians(sgn * (th + step)), AX["x"], M))
            if l.intersection(t).volume > base + BITE: break
            th += step
        lim.append(sgn * th)
    return tuple(lim)


BITE = 0.5   # mm3 of new overlap past the straight pose that counts as a stop


def articulate(n, pitch, p0, t0, p1, t1, nrm, lim):
    """n rigid links pin to pin, pitch one value or one per link, from pin p0 (leaving along t0) to pin p1 (arriving along t1), bending about nrm.
    Joint angles: mount-link, n-1 link-link, link-mount, each within lim (deg). Solved for the smoothest bend that
    lands exactly. Returns (pins (n+1, 3), headings (n, 3), joint angles deg, end miss mm)."""
    nrm = np.asarray(nrm, float); e1 = np.asarray(t0, float); e1 -= e1.dot(nrm) * nrm; e1 /= np.linalg.norm(e1)
    e2 = np.cross(nrm, e1)
    pitch = np.broadcast_to(np.asarray(pitch, float), (n,))
    d = np.asarray(p1, float) - p0; goal = np.array([d @ e1, d @ e2]); phi1 = np.arctan2(t1 @ e2, t1 @ e1)
    def end(th):
        psi = np.cumsum(th[:n]); return np.array([pitch @ np.cos(psi), pitch @ np.sin(psi)])
    cons = [{"type": "eq", "fun": lambda th: end(th) - goal}, {"type": "eq", "fun": lambda th: th.sum() - phi1}]
    bounds = [tuple(np.radians(lim))] * (n + 1)
    best = None
    for k in np.linspace(-1, 1, 9):                       # starts: uniform bend plus a bow either way
        x0 = np.full(n + 1, phi1 / (n + 1)) + k * np.sin(np.linspace(0, 2 * np.pi, n + 1)) * 0.3
        r = minimize(lambda th: np.sum(np.diff(th) ** 2), np.clip(x0, *bounds[0]), method="SLSQP",
                     bounds=bounds, constraints=cons, options={"maxiter": 500, "ftol": 1e-10})
        miss = np.linalg.norm(end(r.x) - goal) + abs(r.x.sum() - phi1) * pitch.mean()
        if best is None or miss < best[1] - 1e-6 or (abs(miss - best[1]) < 1e-6 and r.fun < best[2]):
            best = (r.x, miss, r.fun)
    th = best[0]; psi = np.cumsum(th[:n])
    head = np.cos(psi)[:, None] * e1 + np.sin(psi)[:, None] * e2
    q = np.vstack([p0, p0 + np.cumsum(pitch[:, None] * head, axis=0)])
    return q, head, np.degrees(th), best[1] + abs(d @ nrm)


def chain_mesh(kinds, q, head, nrm):
    """kinds[i] = (link mesh, F, clip mesh): link i placed F on q[i], M on q[i+1], X on nrm, its clip with it."""
    out = []
    for (l, F, clip), i, y in zip(kinds, range(len(head)), head):
        T = np.eye(4); T[:3, :3] = np.c_[nrm, y, np.cross(nrm, y)]; T[:3, 3] = q[i] - T[:3, :3] @ F
        m = l.copy(); m.apply_transform(T); out.append(m)
        c = clip.copy(); c.apply_transform(T); out.append(c)
    return trimesh.util.concatenate(out)


def tube(path, r, sides=12):
    """Closed round tube of radius r along a polyline, parallel-transported rings."""
    path = np.asarray(path, float)
    path = path[np.r_[True, np.linalg.norm(np.diff(path, axis=0), axis=1) > 1e-6]]
    t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
    u = np.cross(t[0], [0, 0, 1] if abs(t[0][2]) < 0.9 else [1, 0, 0]); u /= np.linalg.norm(u)
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    rings = []
    for i in range(len(path)):
        if i: u = u - u.dot(t[i]) * t[i]; u /= np.linalg.norm(u)
        v = np.cross(t[i], u)
        rings.append(path[i] + r * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v))
    V = np.vstack(rings + [path[:1], path[-1:]]); N = len(path); a0, a1 = N * sides, N * sides + 1
    F = []
    for i in range(N - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            F += [[a, b, b + sides], [a, b + sides, a + sides]]
    for j in range(sides):
        F += [[a0, (j + 1) % sides, j], [a1, (N - 1) * sides + j, (N - 1) * sides + (j + 1) % sides]]
    m = trimesh.Trimesh(V, F, process=True); m.fix_normals(); return m


def route(*legs, n=60):
    """Polyline through legs: each leg a point array, joined end to start by beziers along their end tangents."""
    out = [np.asarray(legs[0], float)]
    for leg in legs[1:]:
        a, b = out[-1], np.asarray(leg, float)
        ta, tb = a[-1] - a[-2], b[1] - b[0]
        k = np.linalg.norm(b[0] - a[-1]) / 3
        out += [bezier(a[-1], ta, b[0], tb, k, k, n)[1:-1], b]
    return np.vstack(out)


MW = "makerworld {} | sol's job file"
box, side, beamb = B("x-motor-box"), B("x-motor-side"), B("x-beam")
thb_b = th_ref["th-back"]

# camera covers: the camera module is out. front-cover is the X motor front cover without the camera window
# (same mesh as MakerWorld 385794), clipped onto the box's front face. The job's hole-cover is not fitted on Flux.
FC_PROUD = 1.0     # cover face stands this far off the community box front, guess
fc = turn(trimesh.load(JOBS / "camera/out/front-cover.stl"), ("x", 90))   # printed face down: clips now point -Y, into the box
fc = put(fc, ("mid", box.mean(0)[0]), ("max", box[1, 1] + FC_PROUD), ("mid", box.mean(0)[2]))
add("camera-front-cover", fc, group="mods", source="jobs/camera/out/front-cover.stl = makerworld 385794", kind="community",
    note="X motor box front face, centred")

CAP_TOP = B("z-column-cap")[1, 2]
arm = obb(mesh_of(SPOOL_SRC, "spool-holder-bambu-v2-1-stl"))
arm = turn(arm, ("y", 90))                     # long side along X
roller = obb(mesh_of(SPOOL_SRC, "spool-holder-bambu-v2-2-stl"))
roller = turn(roller, ("x", 90))               # roller axis along Y


SPOOL_TILT = 42.0   # arm falls toward the bed side, 2051485 front photo: root 40 mm under the loop top, hub 60 mm lower


def holder(x0, y0, z0):
    """Arm's top, tower-side end at x0 z0, mid depth y0; hub end down toward +X, roller on the hub."""
    a = arm.copy(); lo, hi = a.bounds
    hub = np.array([hi[0] - 15, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2])
    r = put(roller, ("mid", hub[0]), ("min", hi[1] - 10), ("mid", hub[2]))
    T = R(np.radians(SPOOL_TILT), AX["y"], hub)
    a.apply_transform(T); r.apply_transform(T)
    d = np.array([x0 - a.bounds[0, 0], y0 - a.bounds.mean(0)[1], z0 - a.bounds[1, 2]])
    a.apply_translation(d); r.apply_translation(d)
    return a, r


HOLDER_BACK = 15.0   # holder root behind the tower centre, clear of the top handle foot on the cap front, guessed
SPOOL = "makerworld 1769411, stand-in for the stock holder"
a, r = holder(TOWER[0] - 10, TOWER[1] - HOLDER_BACK, CAP_TOP + 15)
add("spool-holder-arm", a, source=SPOOL, kind="community", note="stock pose on the tower top, on Flux too")
add("spool-holder-roller", r, source=SPOOL, kind="community", note="stock pose")

# top handle, MakerWorld 2051485: tab plate on the tower top, loop rising over the tower front edge and out to the
# printer's left. Foot bolted on the z column cap's front with the cap's screws (sol), spool holder root behind it,
# HOLDER_BACK. XY guessed, not measured.
HANDLE_TURN = np.array([[-1, 0, 0, 0], [0, 0, -1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]])  # x->-x, y->-z, z->-y
h = trimesh.load(JOBS / "handle/handle.stl"); c = h.bounds.mean(0)
h.apply_translation(-c); h.apply_transform(HANDLE_TURN)
h = put(h, ("min", TOWER[0] - 22), ("max", TOWER[1] + 30), ("min", CAP_TOP))
add("top-handle", h, group="mods", source="jobs/handle/handle.stl, " + MW.format(2051485), kind="community",
    note="plate on the z column cap, cap screws, XY guessed")

# bed handle, Grove3D, MakerWorld 1127187 line: two shells clamp the plate's front tab
PB = B("plate")
for n, dz in (("handle-r2-stl", -1), ("handle-2-r2-stl", 1)):
    m = mesh_of(JOBS / "bed-handle/bed-handle.3mf", n)
    m = turn(m, ("z", 90))                     # long side across X
    z = ("min", PB[1, 2]) if dz > 0 else ("max", PB[0, 2])
    add(f"bed-handle-{'top' if dz > 0 else 'bottom'}", put(m, ("mid", RAIL_X), ("max", PB[1, 1] + 22), z),
        group="mods", source="jobs/bed-handle/bed-handle.3mf (Grove3D)", kind="community", note="clamped on the plate front")


# cable chains: mount pin to mount pin, rigid links hinged on their pins, solved for the smoothest bend that lands.
# Pins are found on the meshes (tools/pins.py), so pitch and pin places are the printed parts', not guesses.
BEND_MAX = 40.0    # deg per joint, cap on the mesh stops: the links stop the floor side near 54, the open side never, guess


def mount_pose(m, r, deg, leave, nrm, pin_at, flip=False):
    """Mount turned so its lobe pin axis lies on nrm and the chain leaves its pin along `leave`, pin moved to pin_at.
    r, deg: lobe radius and print-frame axis angle range for tools/pins.py lobe(). flip: pin axis onto -nrm."""
    a, c, _, _ = lobe(m, r, deg, 0.5)
    lv = c - m.centroid; lv -= lv.dot(a) * a; lv /= np.linalg.norm(lv)
    n_w = -np.asarray(nrm, float) if flip else np.asarray(nrm, float)
    t = np.asarray(leave, float); t -= t.dot(n_w) * n_w; t /= np.linalg.norm(t)
    L = np.c_[a, lv, np.cross(a, lv)]; W = np.c_[n_w, t, np.cross(n_w, t)]
    T = np.eye(4); T[:3, :3] = W @ L.T; T[:3, 3] = np.asarray(pin_at, float) - T[:3, :3] @ c
    m = m.copy(); m.apply_transform(T); return m


def clip_on(l, clip):
    """Cover clip laid across the link's open top (+Z), long side along the link, plate face up, top flush."""
    c = clip.copy(); c.apply_transform(R(np.pi / 2, AX["x"])); c.apply_translation(-c.bounds.mean(0))
    half = trimesh.creation.box(c.extents * [2, 2, 1], trimesh.transformations.translation_matrix([0, 0, c.extents[2] / 2]))
    if c.intersection(half).volume < c.volume / 2: c.apply_transform(R(np.pi, AX["y"]))
    c.apply_translation([0, 0, l.bounds[1, 2] - c.bounds[1, 2]]); return c


CHAINS = {}   # tag -> (pins, pin axis): the cables follow them


def chain_job(job, link_name, clip_name, tag, nrm, start, end, count, short=None):
    """start, end: (mount name, lobe r, lobe deg range, pin point, tangent the chain runs along there, flip).
    count: links on Flux, counted by sol. short: (link name, clip name), one shorter link first, at the start mount."""
    src = JOBS / f"cable-chain/{job}.3mf"
    l, F, M = link_pins(mesh_of(src, link_name)); pitch = np.linalg.norm(M - F)
    kinds = [(l, F, clip_on(l, mesh_of(src, clip_name)))] * count
    pitches = [pitch] * count
    if short:
        ls, Fs, Ms = link_pins(mesh_of(src, short[0]))
        kinds.insert(0, (ls, Fs, clip_on(ls, mesh_of(src, short[1])))); pitches.insert(0, np.linalg.norm(Ms - Fs))
    nrm = np.asarray(nrm, float)
    p0, t0, p1, t1 = np.asarray(start[3], float), np.asarray(start[4], float), np.asarray(end[3], float), np.asarray(end[4], float)
    p1 = p1 - (p1 - p0).dot(nrm) * nrm                     # both pins in one bend plane
    lo, hi = bend_limits(l, F, M)
    lim = (max(lo, -BEND_MAX), min(hi, BEND_MAX))
    q, head, th, miss = articulate(len(kinds), pitches, p0, t0, p1, t1, nrm, lim)
    links = chain_mesh(kinds, q, head, nrm)
    count = f"{count}" + (" + 1 short" if short else "")
    add(f"{tag}-links", links, group="mods", source=f"jobs/cable-chain/{job}.3mf", kind="community",
        note=f"{count} links + clips, pitch {pitch:.1f} off the pins, joints {th.min():.0f}..{th.max():.0f} deg, miss {miss:.1f} mm")
    for (n, r, deg, at, tan, flip), leave in ((start, t0), (end, -t1)):
        m = mount_pose(mesh_of(src, n), r, deg, leave, nrm, p0 if at is start[3] else p1, flip)
        add(f"{tag}-{n.replace('-stl', '')}", m, group="mods", source=f"jobs/cable-chain/{job}.3mf",
            kind="community", note="pin on the chain's end pin, seat on the printer approximate")
    CHAINS[tag] = (q, nrm)
    print(f"{tag}: {count} links pitch {pitch:.2f} | joints {th.min():.1f}..{th.max():.1f} deg | miss {miss:.2f} mm")


# side chain: base right side under the tower up to the x motor box underside, bend in the XZ plane
x_out = box[0, 0] - 14
p0 = [x_out, TOWER[1] + 10, BASE_TOP - 5]
p1 = [x_out + 8, TOWER[1] + 10, box[0, 2] - 18]
chain_job("side-chain", "a1-chain-stl", "a1-chain-clip-stl", "side-chain", [0, 1, 0],
          ("rv03-bottom-mount-v03-3-stl", 5.8, (30, 60), p0, [0, 0, 1], False),
          ("rv03-top-mount-v05-1-stl", 6.0, (-10, 10), p1, [0, 0, 1], False), 12)

# head chain: L seen from the front, IMG_3952: up out of the open x motor box top, bent over to run flat at the
# toolhead top's height into the toolhead mount. 16 links + 1 short, sol's count | the short one is the shortest, 3-3, first at the box.
q0 = [box.mean(0)[0], box.mean(0)[1] - 5, box[1, 2] - 10]
q1 = [thb_b.mean(0)[0], box.mean(0)[1] - 5, thb_b[1, 2] + 15]
chain_job("head-chain", "chain-v2-test-3-3-8-stl", "chain-v2-clip-test-3-3-8-stl", "head-chain", [0, 1, 0],
          ("top-test-fit-mount-8-p1-stl", 3.9, (0, 40), q0, [0, 0, 1], False),
          ("print-head-test-6-stl", 3.9, (120, 150), q1, [1, 0, 0], False), 16,
          short=("chain-v2-test-3-3-stl", "chain-v2-clip-test-3-3-stl"))

# bed chain: bed rear underside back, then a U loop down to the base rear, bend in the YZ plane
BB = B("bed")
r0 = [RAIL_X + 30, BB[0, 1] + 10, BB[0, 2] - 6]
r1 = [RAIL_X + 30, B("base")[0, 1] + 20, base_z0 + 18]
chain_job("bed-chain-17", "chain-test-1-stl", "chain-clip-test-3-stl", "bed-chain", [1, 0, 0],
          ("bed-mount-tet-4-stl", 6.0, (-10, 10), r0, [0, -1, 0], False),
          ("base-mount-test-1-stl", 6.0, (-10, 10), r1, [0, 1, 0], False), 17)

# cables: round tubes through the chains on the pin line, out to their ports | diameters and port spots guessed
SIDE_CABLE_R = 5.0   # braided sleeve over the gantry loom, side chain photo
USB_R = 2.5          # toolhead USB cable
PTFE_R = 2.0         # 4 mm OD tube, x motor side inlet to the toolhead
BED_CABLE_R = 3.0    # bed cable
LANE = 3.5           # head chain carries USB and PTFE side by side, this far either side of the chain middle


def smooth(q, k=3):
    """Chaikin corner cutting, ends kept: the cable rounds the link-to-link kinks."""
    q = np.asarray(q, float)
    for _ in range(k):
        a, b = q[:-1], q[1:]
        q = np.vstack([q[:1], np.c_[0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b].reshape(-1, 3), q[-1:]])
    return q


def through(tag, lane=0.0):
    q, nrm = CHAINS[tag]; return smooth(q + lane * nrm)


def top_of(b): return np.array([b.mean(0)[0], b.mean(0)[1], b[1, 2]])


def cable(name, path, r, note):
    add(name, tube(path, r), group="mods", source="assemble.py tube", kind="rebuilt", note=note)


Z = np.array([0, 0, 1.0])
q, _ = CHAINS["side-chain"]
cable("side-chain-cable", np.vstack([q[0] - 25 * Z, through("side-chain"), q[-1] + 20 * Z]), SIDE_CABLE_R,
      "gantry loom, base to x motor box, through the side chain")

hp = top_of(B("x-motor-cable-port")); tp = top_of(th_ref["th-cable-port"])
qh, _ = CHAINS["head-chain"]
leg = lambda a, d: np.array([a, a + d])
cable("head-usb", route(leg(hp, 12 * Z), through("head-chain", LANE), leg(tp + 12 * Z, -12 * Z)), USB_R,
      "x motor box port to toolhead port, through the head chain")
pi, pc = top_of(B("x-motor-side")), top_of(th_ref["th-coupler"])
cable("head-ptfe", route(leg(pi, 12 * Z), through("head-chain", -LANE), leg(pc + 12 * Z, -12 * Z)), PTFE_R,
      "x motor side inlet to toolhead coupler, through the head chain, inlet spot guessed")

qb, _ = CHAINS["bed-chain"]
Y = np.array([0, 1.0, 0])
cable("bed-cable", np.vstack([qb[0] + 20 * Y, through("bed-chain"), qb[-1] + 20 * Y]), BED_CABLE_R,
      "bed to base rear, through the bed chain")


# stock cables: same ports, hung free, off Flux | shapes read off the 2051485 front photos, sag and rise guessed
def free(name, a, ta, b, tb, k, r, note):
    """Cable from a leaving along ta into b arriving along tb, bezier handles k mm."""
    ta, tb = np.asarray(ta, float), np.asarray(tb, float)
    add(name, tube(bezier(a, ta / np.linalg.norm(ta), b, tb / np.linalg.norm(tb), k, k, 200), r),
        group="stock-only", source="assemble.py tube", kind="rebuilt", note=note)


X = np.array([1.0, 0, 0])
free("stock-head-usb", tp, Z, hp, -Z, 140, USB_R, "toolhead port arching up and over into the x motor box top")
free("stock-head-ptfe", pc, Z, pi, -Z, 170, PTFE_R, "toolhead coupler arching over to the x motor side inlet")
free("stock-side-cable", q[-1] + 20 * Z, -Z - X, q[0] - 25 * Z, -Z, 120, SIDE_CABLE_R,
     "x motor box down to the base, hanging out past the tower")
free("stock-bed-cable", qb[0] + 20 * Y, -Y, qb[-1] + 20 * Y, Y, 90, BED_CABLE_R, "bed to base rear, free U loop")

# filament: spool on the holder roller (spool not modelled) down to the x motor side inlet, 1.75 mm
FIL_R = 0.875
hub = B("spool-holder-roller").mean(0)
add("stock-filament", tube(bezier(hub, -X, pi + 12 * Z, -Z, 60, 60, 120), FIL_R, 8), group="stock-only",
    source="assemble.py tube", kind="rebuilt", note="roller hub to the inlet, spool not modelled, path guessed")

# riser: sol's printed MakerWorld 617618, whole, built by jobs/drybox/tools/riser.py (writes ref/riser/), z 0 table there
# Flux feet stand on the platform deck, so the riser hangs below this frame's z 0 by RISER_DECK
RISER_DECK = 129.0   # platform deck under the feet, read off platform.stl | rim 133, corner lips 135.4, dowel pockets 124
for n in ("platform", "cross", "legs"):
    add(f"riser-{n}", trimesh.load(D / "ref" / "riser" / f"{n}.stl").apply_translation([0, 0, -RISER_DECK]),
        group="mods", source="jobs/drybox/src = makerworld 617618, sol's print", kind="community",
        note="stock 617618 riser, floor arms left out")

if __name__ == "__main__":
    import shutil
    shutil.rmtree(OUT, ignore_errors=True)
    index = []
    for n, (m, g, s, k, note) in parts.items():
        (OUT / g).mkdir(parents=True, exist_ok=True)
        m.export(OUT / g / f"{n}.stl")
        index.append({"part": n, "group": g, "source": s, "kind": k, "note": note,
                      "bounds": np.round(m.bounds, 1).tolist()})
    (D / "parts.json").write_text(json.dumps(index, indent=1))
    # close-up framings for render.py: name -> centre, span, view direction
    box = lambda *ns: np.array([parts[n][0].bounds for n in ns]).transpose(1, 0, 2)
    def around(*ns, pad=1.4):
        b = box(*ns); lo, hi = b[0].min(0), b[1].max(0)
        return ((lo + hi) / 2).round(1).tolist(), float(np.linalg.norm(hi - lo) * pad)
    views = {"head": (*around("toolhead"), (0.9, 1.2, 0.6)),
             "xmotor": (*around("x-motor-box", "x-motor-side", "x-cutter-lever"), (-0.6, 1.4, 0.7)),
             "base": (*around("base"), (-1.0, 1.0, 0.45)),
             "xend": (*around("x-end-cap-clean", pad=3.0), (1.0, 1.2, 0.5)),
             "spool": (*around("z-column-cap", "top-handle", "spool-holder-arm", "spool-holder-roller"),
                     (0.5, 1.4, 0.5)),
             "covers": (*around("x-motor-box", "camera-front-cover"), (1.2, 1.0, 0.9)),
             "side-chain": (*around("side-chain-links", "side-chain-rv03-bottom-mount-v03-3", "side-chain-rv03-top-mount-v05-1", pad=1.2),
                            (-1.0, 1.2, 0.4)),
             "head-chain": (*around("head-chain-links", "head-chain-top-test-fit-mount-8-p1", "head-chain-print-head-test-6", pad=1.2),
                            (0.4, 1.4, 0.5)),
             "bed-chain": (*around("bed-chain-links", "bed-chain-bed-mount-tet-4", "bed-chain-base-mount-test-1", pad=1.3),
                           (1.2, -1.0, 0.6))}
    views.update(EXTRA_VIEWS)
    (D / "views.json").write_text(json.dumps(views, indent=1))
    allm = trimesh.util.concatenate([p[0] for p in parts.values() if p[1] != "stock-only"])
    print("parts", len(parts), "| extents", np.round(allm.extents, 1).tolist(), "| bounds", np.round(allm.bounds, 1).tolist())
