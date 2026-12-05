"""Preview tiles of the assembled model, black on black, lit edges, pale outline.

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P render.py -- <out dir> <tag> <stl dir> [<stl dir> ...] [--views front,left,iso] [--px 900]

Imports every STL under the given folders, already in the world frame from assemble.py, and shoots
<tag>--<view>.png. Style comes from tools/preview.py camera(), never set here.
Views: front, back, left, right, top, iso, iso-rear, plus close-ups named in CLOSE.
"""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from preview import BLACK, SIDES, camera, frame, shoot  # noqa: E402

VIEWS = dict(SIDES) | {"iso-rear": (-0.9, -1.2, 0.8), "iso-left": (1.3, 0.9, 0.6)}
# close-ups: name -> (centre, span, view direction), world mm, written by assemble.py
CLOSE = json.loads((Path(__file__).resolve().parent / "views.json").read_text())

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
        objs.append(o)
mid, span = frame(objs)
for v in views:
    if v in CLOSE:
        c, s, d = CLOSE[v]
        shoot(scene, cam, c, s, [(v, d)], tag, out)
    else:
        shoot(scene, cam, mid, span, [(v, VIEWS[v])], tag, out)
