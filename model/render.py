"""Preview tiles of the assembled model, black on black, lit edges, pale outline.

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P render.py -- <out dir> <tag> <stl dir> [<stl dir> ...] [--views front,left,iso] [--px 900]

Imports every STL under the given folders, already in the world frame from assemble.py, and shoots
<tag>--<view>.png. Style comes from tools/preview.py camera(), never set here.
Views: front, back, left, right, top, iso, iso-rear, plus close-ups named in CLOSE.
`--views zones` shoots ZONES instead: each zone alone, framed tight, tiles <letter><n>-<zone>--<view>.png,
so a fault can be named by its code.
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from preview import BLACK, SIDES, camera, frame, shoot

VIEWS = dict(SIDES) | {"iso-rear": (-0.9, -1.2, 0.8), "iso-left": (1.3, 0.9, 0.6)}
# close-ups: name -> (centre, span, view direction), world mm, written by assemble.py
CLOSE = json.loads((Path(__file__).resolve().parent / "views.json").read_text())
ZONE_SIDES = {**dict(SIDES), "iso-rear": VIEWS["iso-rear"], "under": (0.5, 0.8, -1)}
# zone -> STL name prefixes shown, everything else hidden
ZONES = {
    "whole": ("",),
    "riser": ("riser", "foot"),
    "base": ("base", "foot", "screen", "bed-carriage"),
    "bed": ("bed", "plate"),
    "tower": ("z-", "top-handle", "spool", "x-motor-core"),
    "gantry": ("x-", "camera", "z-rail"),
    "toolhead": ("toolhead", "skull", "head-chain-print-head"),
    "xmotor": ("x-motor", "x-cutter", "camera", "head-chain-top"),
    "side-chain": ("side-chain", "z-column", "base", "x-motor"),
    "head-chain": ("head-", "toolhead", "skull", "x-motor", "x-cutter", "top-handle", "z-column", "spool"),
    "bed-chain": ("bed-c", "bed-rear", "bed", "base"),
}


def tight(objs, d):
    """Centre and ortho span of the objects as seen along d, 6 % margin."""
    q = (-Vector(d).normalized()).to_track_quat("-Z", "Y")
    ps = [q.inverted() @ (o.matrix_world @ v.co) for o in objs for v in o.data.vertices]
    lo = Vector([min(p[k] for p in ps) for k in range(3)])
    hi = Vector([max(p[k] for p in ps) for k in range(3)])
    return q @ ((lo + hi) / 2), max(hi.x - lo.x, hi.y - lo.y) * 1.06


args = sys.argv[sys.argv.index("--") + 1:]
opts = {}
while len(args) > 2 and args[-2].startswith("--"):
    opts[args[-2][2:]] = args[-1]; args = args[:-2]
out, tag, *dirs = args
views = opts.get("views", "front,back,left,right,top,iso").split(",")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
cam = camera(scene, int(opts.get("px", 900)))
objs = []
for d in dirs:
    for f in sorted(Path(d).rglob("*.stl")):
        bpy.ops.wm.stl_import(filepath=str(f))
        o = bpy.context.selected_objects[0]
        o.color = BLACK
        o.name = f.stem
        objs.append(o)
if views == ["zones"]:
    for letter, (zone, pre) in zip("ABCDEFGHIJKLMNOP", ZONES.items()):
        shown = [o for o in objs if o.name.startswith(pre)]
        for o in objs:
            o.hide_render = o not in shown
        for i, (v, d) in enumerate(ZONE_SIDES.items(), 1):
            shoot(scene, cam, *tight(shown, d), [(v, d)], f"{letter}{i}-{zone}", out)
    sys.exit()
mid, span = frame(objs)
for v in views:
    if v in CLOSE:
        c, s, d = CLOSE[v]
        shoot(scene, cam, c, s, [(v, d)], tag, out)
    else:
        shoot(scene, cam, mid, span, [(v, VIEWS[v])], tag, out)
