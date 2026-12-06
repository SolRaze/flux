import glob
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent / "model/tools"))
from preview import camera, shoot

src, out, tag = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for f in sorted(glob.glob(src + "/*.obj")):
    bpy.ops.wm.obj_import(filepath=f, forward_axis="Y", up_axis="Z")
for o in sc.objects: o.color = (0.06, 0.06, 0.07, 1)
cam = camera(sc, 1400)
shoot(sc, cam, (90, 90, 0), 180, [("top", (0, 0.001, 1))], tag, out)
