"""Flux as it stands: stock A1 mini plus every fitted mod, one STL per part in the world frame.

    ~/Projects/Assets/draw/.venv/bin/python -I assemble.py

Reads  ref/stock-community/*.stl   stock parts, MakerWorld 2266460 at 2x, from tools/mw3mf.py
       ref/measured/*.stl           1:1 parts from STEP, tools/step2parts.py: toolhead (770920), x beam end cap (452803)
                                    z-top-cap-588771.stl: the whole 588771 STEP compound, export_stl, 0.05 mm
       ../jobs/<name>/...           mod meshes as printed
Writes stl/stock/<part>.stl         stock machine, parts the mods replace left out, pockets cut where Flux's parts seat
       stl/stock-bare/<part>.stl    same parts without the mods' pockets, for the stock renders
       stl/stock-only/<part>.stl    stock parts off Flux: purge arm, x end cap, z column cap, toolhead cover, free cables
       stl/mods/<part>.stl          fitted mods
       parts.json                   part, group, source, kind (official | community | rebuilt), pose note

Frame: mm | +X printer left | +Y front | Z up | z 0 the table | x 0 y 0 the base footprint centre.
Same frame as Solder's model. Every placement below is read off the community mesh and photos, none measured on Flux.
"""
import json
import sys
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from mw3mf import items
from pins import pins
from scipy.optimize import minimize
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from seat import clashes, mesh, outside, seat, solid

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


B = lambda n: parts[n][0].bounds


def add(name, m, group="stock", source="makerworld 2266460 x2", kind="community", note=""):
    parts[name] = (m, group, source, kind, note)
    return m


# base
base_z0 = FOOT_H - FOOT_SINK
base = add("base", put(turn(load("base-core"), ("z", 180)), ("mid", 0), ("mid", 0), ("min", base_z0)))
BASE_TOP = base_z0 + 50.0                # flat top of the base, community mesh
TOWER = np.array([-65.98, -107.5])       # tower socket centre, read off the base mesh: 50.4 square, the tower is 50
SOCKET_FLOOR = base_z0 + 30.0
RAIL_X = 59.0                            # Y rail line on the base
for i, (sx, sy) in enumerate([(85, 137), (-85, 137), (85, -137), (-85, -137)]):
    add(f"foot-{i + 1}", put(load("foot"), ("mid", sx), ("mid", sy), ("min", 0)), note="corner, bottom-plate photo ±3 mm")

# tower
tower = add("z-column", put(load("z-axis"), ("mid", TOWER[0]), ("mid", TOWER[1]), ("min", SOCKET_FLOOR)))
TOWER_TOP = tower.bounds[1, 2]
TOWER_FRONT = tower.bounds[1, 1]
# z top cap, 1:1 STEP: body 50 x 50 on the tower, screw tab and two clips hanging down, tab on the tower front
# over the rail, where the top handle's tab sits. The STEP has it upside down, tab on -X: ZCAP_TURN maps (x, y, z) to (-y, -x, -z).
# Its top kept where the community cap's was, so the printer stays the official 365 tall.
ZCAP_TURN = np.array([[0, -1, 0, 0], [-1, 0, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1.0]])
zc = trimesh.load(MEAS / "z-top-cap-588771.stl"); zc.apply_transform(ZCAP_TURN)
add("z-column-cap", put(zc, ("mid", TOWER[0]), ("min", TOWER[1] - 25), ("max", TOWER_TOP + 6)),
    group="stock-only", source="makerworld 588771, 1:1 STEP", note="off Flux, the top handle's plate takes its place")
add("z-rail", put(turn(load("z-axis-rail"), ("x", 90)), ("mid", TOWER[0]), ("max", TOWER_FRONT + 3), ("max", TOWER_TOP - 12)))

# bed, travel 180 along Y, render pose has its centre under the nozzle tip, checked where the toolhead is placed
BED_Y = 31.0
carriage = add("bed-carriage", put(load("bed-rail"), ("mid", RAIL_X), ("mid", 0), ("min", BASE_TOP - 2)), note="Y rail, fixed to the base")
bed = add("bed", put(turn(load("bed-base"), ("x", 180)), ("mid", RAIL_X), ("mid", BED_Y), ("min", carriage.bounds[1, 2] - 2)))
BED_TOP = bed.bounds[1, 2]
plate = add("plate", put(turn(load("pei-plate"), ("z", 180)), ("mid", RAIL_X), ("min", bed.bounds[0, 1]), ("min", BED_TOP)))
PLATE_TOP = plate.bounds[1, 2]
# the community piece has the cable port at the wrong end: on the printer it is beside the tower, so it is mirrored in X
bed_back = turn(load("bed-back"), ("x", 180)); bed_back.apply_transform(np.diag([-1.0, 1, 1, 1]))
add("bed-rear", put(bed_back, ("mid", RAIL_X), ("min", bed.bounds[0, 1] - 4), ("max", BED_TOP + 2)), note="mirrored, cable port beside the tower")

# x motor box on the tower, gantry height set by the nozzle pose
NOZZLE_GAP = 100.0      # nozzle tip above the plate in the render pose, mid travel so the chains show their run
TH_X = RAIL_X           # toolhead over the plate centre
Z_TRAVEL = 180.0        # official
CORE_BACK = 10.0        # core-back slab, its boss rides the tower groove
cb = turn(load("core-back"), ("x", 90))
core = turn(load("a1-mini-logo-core"), ("x", 90), ("z", 180))
BOX_X = TOWER[0] - 45.0   # motor box hangs outboard of the tower, its inner side near the tower's outer third: sol's top photo,
                          # 41..45 mm | makes the printer the official 347 wide, end cap to box
CYC = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])   # x->y, y->z, z->x


def cyc(m):
    m = m.copy(); c = m.bounds.mean(0); m.apply_translation(-c); m.apply_transform(CYC); m.apply_translation(c); return m


gantry = {}   # built with the x beam centre at z 0, lifted as one below
gantry["x-motor-core-back"] = put(cb, ("mid", TOWER[0]), ("min", TOWER_FRONT - (cb.extents[1] - CORE_BACK)), ("mid", 0))
# the community slab's boss runs into the tower: the carriage gives way to the tower and rail outline over its whole height,
# so it clears them at every Z. The real tower front is flat with the rail let in, sol's photos
ride = (solid(tower) + solid(parts["z-rail"][0])).project().extrude(200).translate([0, 0, -100])
gantry["x-motor-core-back"] = mesh(solid(gantry["x-motor-core-back"]) - ride)
# pocket in its top around the rail, sol's photos: the top handle's tab drops into it at the top of Z travel | depth and width guessed
CARRIAGE_POCKET = (46.0, 9.3, 14.0)   # width, depth off the tower front, down from the top
pw, pd, ph = CARRIAGE_POCKET
gantry["x-motor-core-back"] = mesh(solid(gantry["x-motor-core-back"]) - m3.Manifold.cube([pw, pd + 10, ph + 10]).translate(
    [TOWER[0] - pw / 2, TOWER_FRONT - 10, gantry["x-motor-core-back"].bounds[1, 2] - ph]))
gantry["x-motor-box"] = core = put(core, ("mid", BOX_X), ("min", TOWER_FRONT + CORE_BACK), ("mid", 0))
# z carriage block between the tower slab and the beam, the beam let into its front
gantry["x-motor-side"] = put(turn(load("core-side"), ("z", 90)), ("mid", TOWER[0]), ("min", TOWER_FRONT + CORE_BACK), ("mid", 0))
BEAM_Y = core.bounds.mean(0)[1] - 8          # beam sits a little behind the box mid depth, from photos
beam = gantry["x-beam"] = put(turn(load("x-axis-arm"), ("z", 90)), ("min", core.bounds[1, 0] - 6), ("mid", BEAM_Y), ("mid", 0))
xr = gantry["x-rail"] = put(turn(load("x-axis-rail"), ("z", 90)), ("min", beam.bounds[0, 0] + 14), ("min", beam.bounds[1, 1] - 3), ("mid", 0))
# cutter lever: bar rising 45 deg forward off the box top's inner corner, finger pointing at the toolhead, sol's photos
LEVER_TURN = np.array([[0, 0, 1, 0], [0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.0]])   # mesh: finger +Z, bar rising along +X -Y
lever = load("cutter-pusher"); lever.apply_transform(LEVER_TURN)
lever = put(lever, ("max", core.bounds[1, 0] + 15), ("max", core.bounds[1, 1]), ("min", core.bounds[1, 2] - 1))
lever_foot = lever.vertices[lever.vertices[:, 2] < lever.bounds[0, 2] + 0.5]      # community bar's foot, the bracket is placed by it
# the community bar is 8.5 thick, the bracket's channel takes 12.7 and its peg sits 3 further out in the finger:
# the bar grows across its 45 deg slope, the finger along Y
LEVER_GROW = (-0.35, 2.5)    # Y shift of the two faces, Z shift the opposite | 0.15 short of the channel walls
FINGER_OUT = 3.0
bar = solid(lever); fin = bar.trim_by_plane([0, 1, 0], lever.bounds[1, 1] - 8)
sweep = lambda m, *ds: sum((m.translate([0, *d]) for d in ds[1:]), m.translate([0, *ds[0]]))
steps = np.linspace(*LEVER_GROW, 30)
bar = sweep(bar, *((d, -d) for d in steps)) + sweep(fin, *((d + FINGER_OUT * k, -d) for d in steps for k in (0.5, 1)))
lever = mesh(bar.simplify(0.05))
gantry["x-cutter-lever"] = lever
gantry["x-motor-cable-port"] = put(load("arm-data-cable"), ("mid", core.bounds[1, 0] - 41), ("max", core.bounds[1, 1] - 8), ("min", core.bounds[1, 2] - 4))


def camera_off(m, front=5.5):
    """X motor box without its camera bump: (box, bump). The box profile is read this far behind its front face, forward of the bump; vertices
    outside it drop onto its rounded lower inner corner."""
    seg = trimesh.intersections.mesh_plane(m, [0, 1, 0], [0, m.bounds[1, 1] - front, 0])[:, :, [0, 2]].reshape(-1, 2)
    z0, x1 = seg[:, 1].min(), seg[:, 0].max()
    r = x1 - seg[seg[:, 1] < z0 + 0.01, 0].max()                # corner radius
    v = m.vertices.copy(); out = (v[:, 0] > x1 + 0.05) | (v[:, 2] < z0 - 0.05)
    bump = m.submesh([np.flatnonzero(out[m.faces].any(1))], append=True, repair=False)
    c = np.array([x1 - r, z0 + r]); d = v[out][:, [0, 2]] - c
    d = np.c_[np.maximum(d[:, 0], 0), np.minimum(d[:, 1], 0)]
    v[np.ix_(out, [0, 2])] = c + r * d / np.linalg.norm(d, axis=1)[:, None]
    flat = m.copy(); flat.vertices = v; return flat, bump


gantry["x-motor-box"], camera_bump = camera_off(core)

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
# The community toolhead pieces stay only as datums: their nozzle places it.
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
nozzle_y = th.vertices[th.vertices[:, 2] < th.bounds[0, 2] + 0.3, 1].mean()
assert abs(nozzle_y - BED_Y) < 0.5, f"nozzle tip at Y {nozzle_y:.2f}, set BED_Y to it"
for n, m in gantry.items():
    m = m.copy(); m.apply_translation([0, 0, lift]); add(n, m)
GANTRY_TH = "makerworld 770920 A1 STEP, 1:1 measured"

# the 1:1 end cap sizes the community beam and rail at the left end. Probed on x-end-cap.stp: +X up, +Y front, +Z into the beam
CAP_IN_X = (-10.70, 15.32)   # cup inside, bottom and top
CAP_IN_Y = (-13.66, 8.41)    # cup inside, back and front, at the open end where the draft is tightest
CAP_TAB = (15.41, 27.5)      # screw tab: front face in Y, reach along the beam from the cap's end face
END_CAP_OVER = 2.0           # cap end face past the beam end, guess
BEAM_SLIDE = 0.1             # beam depth under the cup's, guess
bb = B("x-beam").copy(); rb = B("x-rail").copy()
# beam depth taken off the back: the front carries the rail and the toolhead
parts["x-beam"][0].vertices[:, 1] = np.interp(parts["x-beam"][0].vertices[:, 1], bb[:, 1], (bb[1, 1] - np.ptp(CAP_IN_Y) + BEAM_SLIDE, bb[1, 1]))
# rail front flush with the tab's, rail end against the tab's end: sol's top photo
rail = parts["x-rail"][0]
rail.vertices[:, 1] = np.interp(rail.vertices[:, 1], rb[:, 1], (rb[0, 1], bb[1, 1] + CAP_TAB[0] - CAP_IN_Y[1]))
rail = mesh(solid(rail).trim_by_plane([-1, 0, 0], -(bb[1, 0] + END_CAP_OVER - CAP_TAB[1])))
parts["x-rail"] = (rail, *parts["x-rail"][1:])


def shells(m):
    """Face index arrays of the mesh's connected shells."""
    e, n = m.face_adjacency, len(m.faces)
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    return [np.flatnonzero(lab == i) for i in range(lab.max() + 1)]


# the STEP's front cover, the clear dome over the extruder dial and the cut-off cable stub come off: the skull takes the
# cover's place and shows the bare dial, the cable is a tube here
USB_PLUG_TOP = 120.4   # plug top above the nozzle tip plus 14, read off the mesh: the stub starts there
sh = shells(th)
off = lambda f, *ext: np.abs(np.ptp(th.triangles[f].reshape(-1, 3), axis=0) - ext).sum()
COVER = min(sh, key=lambda f: off(f, 53.0, 21.5, 74.0))
DOME = np.concatenate([f for f in sh if off(f, 23.0, 5.5, 23.0) < 1.5])     # inner and outer skin
tri = th.triangles_center; plug_z = th.bounds[0, 2] + 14 + USB_PLUG_TOP
stub = (tri[:, 2] > plug_z) & (tri[:, 1] < RAIL_FRONT - 2)
th_all = th
cover = th.submesh([np.r_[COVER, DOME]], append=True, repair=False)
keep = ~stub; keep[COVER] = keep[DOME] = False
th = th.submesh([np.flatnonzero(keep)], append=True, repair=False)
th_cover_b = th_all.triangles[COVER].reshape(-1, 3); th_cover_b = np.array([th_cover_b.min(0), th_cover_b.max(0)])
# an open mesh: what runs into the beam and the rail is cut off here, seat() needs solids
for n in ("x-beam", "x-rail"): th = outside(th, B(n))
add("toolhead", th, source=GANTRY_TH, note="without its front cover, dial dome and cable stub")
add("toolhead-cover", cover, group="stock-only", source=GANTRY_TH, note="off Flux, the skull cover is on")
hub = th.triangles_center[th.triangles_center[:, 2] > th.bounds[1, 2] - 1]
HUB = np.array([*((hub.min(0) + hub.max(0)) / 2)[:2], th.bounds[1, 2]])            # filament hub top centre
usb = th.vertices[(th.vertices[:, 1] < RAIL_FRONT - 2) & (th.vertices[:, 2] > plug_z - 6)]
USB_PORT = np.array([*((usb.min(0) + usb.max(0)) / 2)[:2], usb[:, 2].max()])       # toolhead USB plug top centre
GANTRY_Z = lift

# x beam end cap, 1:1 STEP: open side (STEP +Z) slid over the beam's free end, logo face out
xb = parts["x-beam"][0].bounds
cap_raw = trimesh.load(MEAS / "x-end-cap.stl")
CAP_TURN = R(np.radians(-90), AX["y"], cap_raw.bounds.mean(0))   # shared by both caps: turn() pivots on each one's own bbox
cap = cap_raw.copy(); cap.apply_transform(CAP_TURN)
# seated by the cup's inside, not the bbox: the tab and the purge socket hang off one side each
cap_at = put(cap, ("max", xb[1, 0] + END_CAP_OVER), ("min", xb[1, 1] - CAP_IN_Y[1] + cap_raw.bounds[0, 1]),
             ("min", xb.mean(0)[2] - np.mean(CAP_IN_X) + cap_raw.bounds[0, 0]))
add("x-end-cap", cap_at, group="stock-only", source="makerworld 452803, 1:1 STEP", note="purge arm socket underneath")
# Flux: same cap without the purge arm socket or logo, soft corners, same STEP frame, so it takes the stock cap's move
rnd = trimesh.load(JOBS / "x-end-cap/out/x-end-cap-round.stl"); rnd.apply_transform(CAP_TURN)
rnd.apply_translation(cap_at.bounds[0] - cap.bounds[0])
add("x-end-cap-round", rnd, group="mods", source="jobs/x-end-cap/round.py from makerworld 452803", kind="community",
    note="purge socket and logo removed, soft corners")

# purge arm on the beam's left end, snapped on Flux: stock render only
pw = put(turn(load("purge-wiper-2"), ("z", 90)), ("min", beam.bounds[1, 0] - 12), ("mid", BEAM_Y + 6), ("max", beam.bounds[1, 2] + 8))
pw.apply_translation([0, 0, lift])
add("purge-arm", pw, group="stock-only", note="snapped on Flux, README")

# base fittings
SLOPE = np.array([0, 0.6, 0.8])     # base front pod slope normal, read off the base mesh
SCREEN_TILT = -np.degrees(np.arctan2(SLOPE[1], SLOPE[2]))
screen = load("screen")
SCREEN_AT = np.array([-65.0, 119.85, 29.5]) + SLOPE * screen.extents.min() / 2   # on the pod pocket's floor centre, base mesh
add("screen", put(turn(screen, ("z", 180), ("x", SCREEN_TILT)), *(("mid", v) for v in SCREEN_AT)),
    note="in the base pod pocket")


# ---------------------------------------------------------------- mods
SPOOL_SRC = D / "src" / "makerworld-1769411" / "spool-holder.3mf"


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
    """Link centred and turned so its male pin M (inner plates) sits at -Y, female pin F at +Y, pin axis X: every chain
    starts at a mount with outer lobes and ends at one with inner lobes.
    Pins are the plate end arcs found by tools/pins.py. Returns (mesh, M, F)."""
    l = link.copy(); l.apply_translation(-l.bounds.mean(0))
    a, b = pins(l, "x")[:2]
    f, m = (a, b) if np.ptp(a["span"]) > np.ptp(b["span"]) else (b, a)
    F, M = f["c"], m["c"]
    if F[1] < M[1]:                                   # half turn about Z: X flips, pins stay on the X axis line
        T = R(np.pi, AX["z"]); l.apply_transform(T); F, M = T[:3, :3] @ F, T[:3, :3] @ M
    return l, M, F


def bend_limits(l, A, E, step=2.0):
    """Joint stops, start pin A, end pin E: the next link hung on E, turned about the pin axis (+X) each way until it bites into this one.
    Returns (most negative, most positive) angle in degrees, +θ turns the next link toward +Z."""
    nxt = l.copy(); nxt.apply_translation(E - A)
    base = l.intersection(nxt).volume
    lim = []
    for sgn in (-1, 1):
        th = 0.0
        while th < 90:
            t = nxt.copy(); t.apply_transform(R(np.radians(sgn * (th + step)), AX["x"], E))
            if l.intersection(t).volume > base + BITE: break
            th += step
        lim.append(sgn * th)
    return tuple(lim)


BITE = 0.5   # mm3 of new overlap past the straight pose that counts as a stop


def articulate(n, pitch, p0, t0, p1, t1, nrm, lim, want=0.0):
    """n rigid links pin to pin, pitch one value or one per link, from pin p0 (leaving along t0) to pin p1 (arriving along t1), bending about nrm.
    Joint angles: mount-link, n-1 link-link, link-mount, each within lim (deg). Solved for the smoothest bend that
    lands exactly, or for the smallest smooth change from the joint angles in want (rad). Returns (pins (n+1, 3), headings (n, 3), joint angles deg, end miss mm)."""
    nrm = np.asarray(nrm, float); e1 = np.asarray(t0, float); e1 -= e1.dot(nrm) * nrm; e1 /= np.linalg.norm(e1)
    e2 = np.cross(nrm, e1)
    pitch = np.broadcast_to(np.asarray(pitch, float), (n,))
    d = np.asarray(p1, float) - p0; goal = np.array([d @ e1, d @ e2]); phi1 = np.arctan2(t1 @ e2, t1 @ e1)
    if phi1 < -np.pi / 2: phi1 += 2 * np.pi               # a U turn always goes about +nrm
    def end(th):
        psi = np.cumsum(th[:n]); return np.array([pitch @ np.cos(psi), pitch @ np.sin(psi)])
    cons = [{"type": "eq", "fun": lambda th: end(th) - goal}, {"type": "eq", "fun": lambda th: th.sum() - phi1}]
    bounds = [tuple(np.radians(lim))] * (n + 1)
    best = None
    for k in np.linspace(-1, 1, 9):                       # starts: uniform bend plus a bow either way
        x0 = np.full(n + 1, phi1 / (n + 1)) + k * np.sin(np.linspace(0, 2 * np.pi, n + 1)) * 0.3
        r = minimize(lambda th: np.sum(np.diff(th - want) ** 2), np.clip(want + x0 * (0.2 if np.any(want) else 1), *bounds[0]), method="SLSQP",
                     bounds=bounds, constraints=cons, options={"maxiter": 500, "ftol": 1e-10})
        miss = np.linalg.norm(end(r.x) - goal) + abs(r.x.sum() - phi1) * pitch.mean()
        if best is None or miss < best[1] - 1e-6 or (abs(miss - best[1]) < 1e-6 and r.fun < best[2]):
            best = (r.x, miss, r.fun)
    th = best[0]; psi = np.cumsum(th[:n])
    head = np.cos(psi)[:, None] * e1 + np.sin(psi)[:, None] * e2
    q = np.vstack([p0, p0 + np.cumsum(pitch[:, None] * head, axis=0)])
    return q, head, np.degrees(th), best[1] + abs(d @ nrm)


def chain_mesh(kinds, q, head, nrm):
    """kinds[i] = (link mesh, A, clip mesh): link i placed start pin A on q[i], end pin on q[i+1], X on nrm, its clip with it."""
    out = []
    for (l, A, clip), i, y in zip(kinds, range(len(head)), head):
        T = np.eye(4); T[:3, :3] = np.c_[nrm, y, np.cross(nrm, y)]; T[:3, 3] = q[i] - T[:3, :3] @ A
        m = l.copy(); m.apply_transform(T); out.append(m)
        c = clip.copy(); c.apply_transform(T); out.append(c)
    out = [solid(m) for m in out]
    cut, _ = seat(dict(enumerate(out)), range(len(out)))          # each link and clip gives way to the ones before it
    return trimesh.util.concatenate([mesh(m) for m in cut.values()])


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

# camera covers: the camera module is out. front-cover is the X motor front cover without the camera window
# (same mesh as MakerWorld 385794), clipped onto the box's front face.
# hole-cover fills the camera's recess, flush with the box's lower inner corner, sol's photo.
FC_PROUD = 1.0     # cover face stands this far off the community box front, guess
fc = turn(trimesh.load(JOBS / "camera/out/front-cover.stl"), ("x", 90))   # printed face down: clips now point -Y, into the box
fc = put(fc, ("mid", box.mean(0)[0]), ("max", box[1, 1] + FC_PROUD), ("mid", box.mean(0)[2]))
add("camera-front-cover", fc, group="mods", source="jobs/camera/out/front-cover.stl = makerworld 385794", kind="community",
    note="X motor box front face, centred")
camera_bump.apply_translation([0, 0, GANTRY_Z])
add("stock-camera", camera_bump, group="stock-only", source="makerworld 2266460, bump cut off the x motor box", kind="community",
    note="off Flux")
HC_PROUD = 0.2     # keeps its faces off the box's own
hc = trimesh.load(JOBS / "camera/out/hole-cover.stl")           # printed outside face down, rounded edge at -Y
hc.apply_transform(np.array([[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]]))
hc = put(hc, ("max", box[1, 0] + HC_PROUD), ("mid", camera_bump.bounds.mean(0)[1]), ("min", box[0, 2] - HC_PROUD))
add("camera-hole-cover", hc, group="mods", source="jobs/camera/out/hole-cover.stl", kind="community",
    note="in the camera's recess, flush with the box underside and inner side")

# skull cover, MakerWorld 1637023: in the front cover's place, teeth down, the extruder dial in its right eye.
# Printed teeth up, face +Y: half turn about Y
cb_ = th_cover_b
COVER_SEAT = 15.0   # toolhead body front behind the cover, from the cover's back edge, STEP
sk = turn(mesh_of(JOBS / "skull-cover/src/skull.3mf", "klkl-stl"), ("y", 180))
chip = np.unique(sk.faces[min(shells(sk), key=len)])     # one clip foot hangs 0.006 mm off the skull in the download
sk.vertices[chip] += [0, 0.01, 0]
SKULL_BACK = np.median(sk.triangles_center[sk.face_normals[:, 1] < -0.999, 1])     # flat back, clips stand behind it
sk.apply_translation([cb_.mean(0)[0] - sk.bounds.mean(0)[0], cb_[0, 1] + COVER_SEAT - SKULL_BACK, cb_[1, 2] - sk.bounds[1, 2]])
add("skull-cover", sk, group="mods", source="jobs/skull-cover/src/skull.3mf, makerworld 1637023", kind="community",
    note="toolhead front, flat back on the body front")
# the skull's back corners and its lower ledge sit in the body front: the open toolhead mesh gives way there.
# Boxes off the cover's low corner, Y off the body front
BODY = np.array([cb_[0, 0], cb_[0, 1] + COVER_SEAT, cb_[0, 2]])
for lo, hi in (((10.9, -2.9, 71.8), (15.4, 0.1, 74.1)), ((38.4, -2.9, 71.8), (42.7, 0.1, 74.1)),
               ((12.3, -2.1, 21.8), (17.1, 0.1, 22.2)), ((35.8, -2.1, 21.8), (40.7, 0.1, 22.2))):
    th = outside(th, (BODY + lo, BODY + hi))
parts["toolhead"] = (th, *parts["toolhead"][1:])

# spool holder on the tower's back, arm out to the rear leaning outboard, roller across X | printed lying down:
# root face normal ROOT_N, hub cup opening CUP_N
ROOT_N, CUP_N = np.array([0.75, -0.433, 0.5]), np.array([-0.433, 0.25, 0.866])
HOLDER_Z = 135.0   # root centre, from the two screw holes in the maker's rear photo, 123 and 146
SPOOL = "makerworld 1769411, stand-in for the stock holder"
arm = mesh_of(SPOOL_SRC, "spool-holder-bambu-v2-1-stl"); roller = mesh_of(SPOOL_SRC, "spool-holder-bambu-v2-2-stl")


def oriented(m, x, y):
    """Mesh with its own directions x and y turned onto world X and Y, bbox centred on the origin."""
    x = np.asarray(x, float); x = x / np.linalg.norm(x)
    y = np.asarray(y, float); y = y - y.dot(x) * x; y /= np.linalg.norm(y)
    T = np.eye(4); T[:3, :3] = np.c_[x, y, np.cross(x, y)].T
    m = m.copy(); m.apply_transform(T); m.apply_translation(-m.bounds.mean(0)); return m


a = oriented(arm, -CUP_N, ROOT_N)
root = a.vertices[a.vertices[:, 1] > a.bounds[1, 1] - 0.5]
a.apply_translation([TOWER[0] - (root[:, 0].min() + root[:, 0].max()) / 2, B("z-column")[0, 1] - a.bounds[1, 1],
                     HOLDER_Z - (root[:, 2].min() + root[:, 2].max()) / 2])
rim = a.vertices[a.vertices[:, 0] < a.bounds[0, 0] + 0.3]                          # cup rim, roller end sits in it
r = put(oriented(roller, [0, 0, 1], [1, 0, 0]), ("max", a.bounds[0, 0] + 3),
        ("mid", (rim[:, 1].min() + rim[:, 1].max()) / 2), ("mid", (rim[:, 2].min() + rim[:, 2].max()) / 2))
add("spool-holder-arm", a, source=SPOOL, kind="community", note="root on the tower's back, height from photos")
add("spool-holder-roller", r, source=SPOOL, kind="community", note="in the arm's cup")

# top handle, MakerWorld 2051485: its plate replaces the z column cap, tab down the tower front over the rail's top end,
# loop rising off the tower front, long side to the printer's left. Printed face down: x stays, y is up, z is back.
HANDLE_TURN = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
TONGUE = 9.0          # the tower mesh ends in a centre tongue, its rim this far lower, the plate sits on the rim
HANDLE_TAB = 8.0      # tab below the plate's underside, read off the mesh
h = trimesh.load(JOBS / "handle/handle.stl"); h.apply_transform(HANDLE_TURN)
h = put(h, ("min", TOWER[0] - 25), ("min", TOWER[1] - 25), ("min", TOWER_TOP - TONGUE - HANDLE_TAB))
add("top-handle", h, group="mods", source="jobs/handle/handle.stl, " + MW.format(2051485), kind="community",
    note="plate on the tower top in the z cap's place")

# bed handle, Grove3D, MakerWorld 1127187 line: two shells clamp the plate's front tab,
# the top shell's threaded posts down into the bottom shell's holes
PB = B("plate")
SHELL = 3.2        # top shell without its posts, read off the mesh
HANDLE_SKEW = 0.82   # deg, the shells lie this far off square on the maker's plate
EARS = 8.0         # the ears reach this far over the plate, its edge then stops at the posts
for n, dz in (("handle-r2-stl", -1), ("handle-2-r2-stl", 1)):
    m = mesh_of(JOBS / "bed-handle/bed-handle.3mf", n)
    m = turn(m, ("z", -90), *([("y", 180)] if dz > 0 else []), ("z", HANDLE_SKEW))     # long side across X, top shell printed posts up
    z = ("max", PB[1, 2] + SHELL) if dz > 0 else ("max", PB[0, 2])
    add(f"bed-handle-{'top' if dz > 0 else 'bottom'}", put(m, ("min", PB[0, 0]), ("min", PB[1, 1] - EARS), z),
        group="mods", source="jobs/bed-handle/bed-handle.3mf (Grove3D)", kind="community", note="ears clamped on the plate's front tab, flush with the plate's tower side, photos")


# cable chains: mount pin to mount pin, rigid links hinged on their pins, solved for the smoothest bend that lands.
# Pins are found on the meshes (tools/pins.py), so pitch and pin places are the printed parts', not guesses.
BEND_MAX = 40.0    # deg per joint, cap on the mesh stops: the links stop the floor side near 54, the open side never, guess


def mount(job, name, x, y, axis, at, pin=None):
    """Mount turned so its print-frame directions x, y face world X, Y, then put() at `at`. axis: world axis of its hinge pin.
    Returns (name, mesh, pin centre). pin: centre off the bbox centre, for a mount whose lobes pins() cannot see."""
    m = oriented(mesh_of(JOBS / f"cable-chain/{job}.3mf", name), x, y)
    c = np.asarray(pin if pin is not None else pins(m, axis)[0]["c"], float)
    p = put(m, *at); return name, p, c + p.bounds.mean(0)


def clip_on(l, clip):
    """Cover clip laid across the link's open top (+Z), long side along the link, plate face up, top flush."""
    c = clip.copy(); c.apply_transform(R(np.pi / 2, AX["x"])); c.apply_translation(-c.bounds.mean(0))
    half = trimesh.creation.box(c.extents * [2, 2, 1], trimesh.transformations.translation_matrix([0, 0, c.extents[2] / 2]))
    if c.intersection(half).volume < c.volume / 2: c.apply_transform(R(np.pi, AX["y"]))
    c.apply_translation([0, 0, l.bounds[1, 2] - c.bounds[1, 2]]); return c


CHAINS = {}   # tag -> (pins, pin axis): the cables follow them


def chain_job(job, link_name, clip_name, tag, nrm, start, end, t0, t1, count, short=None, want=0.0):
    """start, end: mount() results. t0, t1: directions the chain runs along at each. nrm: bend plane normal, turned about
    Z so both pins lie in the plane. count: links on Flux, counted by sol. short: (link, clip), one shorter link at the start.
    want: joint angles to stay close to, articulate()."""
    src = JOBS / f"cable-chain/{job}.3mf"
    l, A, E = link_pins(mesh_of(src, link_name)); pitch = np.linalg.norm(E - A)
    kinds = [(l, A, clip_on(l, mesh_of(src, clip_name)))] * count
    pitches = [pitch] * count
    if short:
        ls, As, Es = link_pins(mesh_of(src, short[0]))
        kinds.insert(0, (ls, As, clip_on(ls, mesh_of(src, short[1])))); pitches.insert(0, np.linalg.norm(Es - As))
    p0, p1 = start[2], end[2]; t0, t1 = np.asarray(t0, float), np.asarray(t1, float)
    d = (p1 - p0) * [1, 1, 0]; side = np.cross([0, 0, 1], d); side /= np.linalg.norm(side)
    nrm = side * np.sign(side.dot(nrm))
    twist = np.degrees(np.arccos(np.clip(np.abs(nrm).max(), 0, 1)))                # links turn this much on the end pins
    lo, hi = bend_limits(l, A, E)
    lim = (max(lo, -BEND_MAX), min(hi, BEND_MAX))
    q, head, th, miss = articulate(len(kinds), pitches, p0, t0, p1, t1, nrm, lim, want)
    links = chain_mesh(kinds, q, head, nrm)
    count = f"{count}" + (" + 1 short" if short else "")
    add(f"{tag}-links", links, group="mods", source=f"jobs/cable-chain/{job}.3mf", kind="community",
        note=f"{count} links + clips, pitch {pitch:.1f} off the pins, joints {th.min():.0f}..{th.max():.0f} deg, miss {miss:.1f} mm")
    for n, m, _ in (start, end):
        add(f"{tag}-{n.replace('-stl', '')}", m, group="mods", source=f"jobs/cable-chain/{job}.3mf",
            kind="community", note="pose from sol's photos and the maker's step shots, seat approximate")
    CHAINS[tag] = (q, nrm)
    print(f"{tag}: {count} links pitch {pitch:.2f} | joints {th.min():.1f}..{th.max():.1f} deg | twist {twist:.1f} deg | miss {miss:.2f} mm")


UP, BASE = np.array([0, 0, 1.0]), B("base")
# side chain, outboard of the base, bend in the YZ plane: screwed to the base underside behind the ports, up to a plug
# through the x motor box floor beside its outer wall
FLANGE = 9.5      # bottom mount's screw strip, under the base edge
# on Flux the strip touches the riser platform's outer rim | here it sits 1.4 into the rim, the build cuts a pocket
bot = mount("side-chain", "rv03-bottom-mount-v03-3-stl", [-1, -1, 0], [1, -1, 0], "x",
            (("max", BASE[0, 0] + FLANGE), ("mid", -85), ("min", base_z0)), pin=(-13.3, -4.7, 11.2))
TOP_FRONT = 28.5  # top mount's middle behind the box front, sol's photos
PLUG = 15.2       # top mount's plug above its body, the body stays under the box floor
top = mount("side-chain", "rv03-top-mount-v05-1-stl", [1, 0, 0], [0, 0, 1], "x",
            (("mid", bot[2][0]), ("mid", box[1, 1] - TOP_FRONT), ("max", box[0, 2] + PLUG)))
chain_job("side-chain", "a1-chain-stl", "a1-chain-clip-stl", "side-chain", [-1, 0, 0], bot, top, UP, UP, 12)

# head chain: bracket round the cutter lever, up, over in an arch and down onto the hood on the toolhead's filament hub.
# 16 links + 1 short, sol's count | the short one is the shortest, 3-3, first at the bracket
LN, LB = np.array([-0.62, -0.22, 0.75]), np.array([-0.27, -0.84, -0.46])   # bracket print frame: channel plate, channel walls
LB_MID, LN_IN = -153.8, -105.2     # mid of the channel walls along LB, plate's lever side along LN, read off the mesh
raw = mesh_of(JOBS / "cable-chain/head-chain.3mf", "top-test-fit-mount-8-p1-stl")
LN /= np.linalg.norm(LN); LB -= LB.dot(LN) * LN; LB /= np.linalg.norm(LB); LE = np.cross(LN, LB)
foot = lever_foot
W = np.c_[LN, LB + LE, LE - LB] @ np.diag([1, 2 ** -0.5, 2 ** -0.5])              # columns: print directions of world X Y Z
lo_w = (raw.vertices @ W).min(0); mid_w = (raw.bounds[0] * 0 + (lo_w + (raw.vertices @ W).max(0)) / 2)
# walls' mid plane in world: (y - z) / sqrt2 = LB_MID | lever bar's mid plane: the foot's middle at the box top
foot_y = (foot[:, 1].min() + foot[:, 1].max()) / 2
br_z = box[1, 2]
br_y = foot_y - (lo_w[2] + LB_MID * 2 ** 0.5 - mid_w[1])
bracket = mount("head-chain", "top-test-fit-mount-8-p1-stl", LN, LB + LE, "y",
                (("mid", foot[:, 0].min() - (LN_IN - mid_w[0])), ("mid", br_y), ("min", br_z)))
# the arch as it hangs on Flux: its 18 pins in sol's front photo, bracket to hood, photo px, y down
ARCH = np.array([(1525, 1480), (1530, 1380), (1555, 1225), (1585, 1065), (1600, 885), (1595, 700), (1545, 520), (1460, 345),
                 (1320, 205), (1115, 130), (890, 125), (655, 185), (445, 310), (265, 485), (155, 690), (95, 905), (82, 1110), (80, 1310)])
d = np.diff(ARCH, axis=0); d = np.unwrap(np.arctan2(-d[:, 0], -d[:, 1]))          # link headings: 0 up, 180 down at the hood
ARCH_BEND = np.diff(np.r_[0, d, np.pi])
HOOD_OVER = 12.0  # hood pushed this far down over the hub, its straight bore
hood = mount("head-chain", "print-head-test-6-stl", [1, 1, 0], [-1, 1, 0], "y",
             (("mid", HUB[0]), ("mid", HUB[1]), ("min", HUB[2] - HOOD_OVER)))
chain_job("head-chain", "chain-v2-test-3-3-8-stl", "chain-v2-clip-test-3-3-8-stl", "head-chain", [0, 1, 0],
          bracket, hood, UP, -UP, 16, short=("chain-v2-test-3-3-stl", "chain-v2-clip-test-3-3-stl"), want=ARCH_BEND)

# bed chain, beside the tower: bed cable port back, then a U loop down to the base's rear notch, bend in the YZ plane
TILT = np.array([0, -0.97, 0.25])  # bed mount prints tipped 14.5 deg, its screw tabs lie flat under the port
BR = parts["bed-rear"][0]
port = BR.vertices[BR.vertices[:, 1] < BR.bounds[0, 1] + 0.5]; PORT_X = (port[:, 0].min() + port[:, 0].max()) / 2
PORT_BACK, PORT_UNDER = BR.bounds[0, 1] + 10.1, BR.bounds[0, 2] + 2.0   # port box's rear face and underside, read off the mesh
NOTCH_Y = -133.0                   # base rear notch floor, read off the base mesh
bm = mount("bed-chain-17", "bed-mount-tet-4-stl", [-1, 0, 0], TILT, "x",
           (("mid", PORT_X), ("mid", PORT_BACK - 2.1), ("mid", PORT_UNDER + 5.8)))     # shoulder and tabs off its bbox centre
bb = mount("bed-chain-17", "base-mount-test-1-stl", [1, 0, 0], [0, 1, 0], "x",
           (("mid", PORT_X), ("max", NOTCH_Y + 8), ("min", base_z0 + 1)))
chain_job("bed-chain-17", "chain-test-1-stl", "chain-clip-test-3-stl", "bed-chain", [1, 0, 0], bm, bb, [0, -0.97, 0.25], [0, 1, 0], 17)

# cables: round tubes through the chains on the pin line, out to their ports | diameters and port spots guessed
SIDE_CABLE_R = 5.0   # braided sleeve over the gantry loom, side chain photo
USB_R = 2.5          # toolhead USB cable
PTFE_R = 2.0         # 4 mm OD tube, x motor side inlet to the toolhead
BED_CABLE_R = 3.0    # bed cable
USB_LANE, PTFE_LANE = PTFE_R, -USB_R   # side by side in the head chain, centred: the channel is 9.2 wide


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
SIDE_END = [np.array([BASE[0, 0] + 8, q[0][1], base_z0 + 8]), q[0] - 14 * Z]          # in under the base edge, up the mount
cable("side-chain-cable", np.vstack([*SIDE_END, through("side-chain"), q[-1] + 25 * Z]), SIDE_CABLE_R,
      "gantry loom, base to x motor box, through the side chain")

hp = top_of(B("x-motor-cable-port")); tp = USB_PORT
qh, _ = CHAINS["head-chain"]
leg = lambda a, d: np.array([a, a + d])
# leaves the hood through its open outer side, bows round its edge and drops into the plug
slot = np.array([HUB[0] + 11, HUB[1] - 3, HUB[2] + 8])
cable("head-usb", route(leg(hp, 12 * Z), through("head-chain", USB_LANE), leg(slot, [3, -4, -3]), leg(tp + 10 * Z, -10 * Z)), USB_R,
      "x motor box port to toolhead port, through the head chain")
pi, pc = np.array([box[0, 0] + 4, box[1, 1] - 30, box[1, 2] - 2]), HUB   # inlet on the box's outer side, top
cable("head-ptfe", route(leg(pi, 12 * Z), through("head-chain", PTFE_LANE), leg(pc + 2 * Z, -2 * Z)), PTFE_R,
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
free("stock-side-cable", q[-1] + 20 * Z, -Z - X, SIDE_END[0], X, 120, SIDE_CABLE_R,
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

# a part loses the volume of every part before it: printed mods stay whole, then the stock parts that sit in others,
# then the ones they sit in, cables last
CABLES = [n for n, p in parts.items() if p[3] == "rebuilt"]
MODS = sorted((n for n, p in parts.items() if p[1] == "mods" and n not in CABLES), key=lambda n: (n.endswith("-links"), n == "riser-cross"))
ORDER = ["foot-1", "foot-2", "foot-3", "foot-4", "z-rail", "x-rail", "x-motor-core-back", "z-column", "base", "bed-carriage", "plate",
         "bed", "bed-rear", "x-beam", "x-motor-side", "x-cutter-lever", "x-motor-cable-port", "x-motor-box",
         "spool-holder-roller", "spool-holder-arm", "screen"]
assert {n for n, p in parts.items() if p[1] == "stock"} == {*ORDER, "toolhead"}
SOLID = {n: solid(parts[n][0]) for n in MODS + ORDER + CABLES if parts[n][1] != "stock-only"}
# Flux's pockets stay out of the stock renders: stl/stock-bare holds the stock parts without them
bare, _ = seat(SOLID, ORDER)
fitted, CUTS = seat(SOLID, MODS + ORDER + [n for n in CABLES if n in SOLID])
# a tube cut by its mount leaves loose lens-shaped bits beside the run
for n in CABLES:
    if n in fitted: fitted[n] = max(fitted[n].decompose(), key=lambda m: m.volume())
for n, m in fitted.items(): parts[n] = (mesh(m), *parts[n][1:])

if __name__ == "__main__":
    import shutil
    shutil.rmtree(OUT, ignore_errors=True)
    index = []
    for n, (m, g, s, k, note) in parts.items():
        (OUT / g).mkdir(parents=True, exist_ok=True)
        m.export(OUT / g / f"{n}.stl")
        if g == "stock":
            (OUT / "stock-bare").mkdir(exist_ok=True); (mesh(bare[n]) if n in bare else m).export(OUT / "stock-bare" / f"{n}.stl")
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
             "xend": (*around("x-end-cap-round", pad=3.0), (1.0, 1.2, 0.5)),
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
    for (a, b), v in CUTS.items():
        if a in MODS: print(f"mod cut by mod: {a} by {b}, {v:.1f} mm3")
    hit, open_ = clashes({p.stem: trimesh.load(p) for g in ("stock", "mods") for p in (OUT / g).glob("*.stl")})
    print("clashes", len(hit), [(round(v, 2), a, b) for v, a, b in hit], "| open mesh inside a solid, spots:", open_)
    # top of Z travel: the carriage raised there must clear the handle
    top = (solid(parts["x-motor-core-back"][0]).translate([0, 0, Z_TRAVEL - NOZZLE_GAP]) ^ solid(parts["top-handle"][0])).volume()
    print(f"carriage into the top handle at full Z: {top:.1f} mm3")
    sys.exit(bool(hit or open_ or top > 0.1))
