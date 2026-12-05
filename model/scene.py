"""Flux.blend from the STLs assemble.py writes, one object per part, grouped like Solder's scene.

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P scene.py

Collections: `Stock` (shown) | `Stock/Off Flux` (hidden, purge arm and the spool holder in its stock pose) |
`Flux` (shown, every fitted mod). Every object black by object colour, viewports set to object colour.
Scene unit mm, scale 0.001, same frame as assemble.py.
"""
from pathlib import Path

import bpy

D = Path(__file__).resolve().parent
BLACK = (0.06, 0.06, 0.07, 1)
GROUPS = [("stock", "Stock", None, False), ("stock-only", "Off Flux", "Stock", True), ("mods", "Flux", None, False)]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system, scene.unit_settings.scale_length, scene.unit_settings.length_unit = "METRIC", 0.001, "MILLIMETERS"
cols = {}
for folder, name, parent, hidden in GROUPS:
    c = bpy.data.collections.new(name)
    (cols[parent] if parent else scene.collection).children.link(c)
    cols[name] = c
    for f in sorted((D / "stl" / folder).glob("*.stl")):
        bpy.ops.wm.stl_import(filepath=str(f))
        o = bpy.context.selected_objects[0]
        o.name = o.data.name = f.stem
        o.color = BLACK
        for u in o.users_collection: u.objects.unlink(o)
        c.objects.link(o)
    c.hide_render = c.hide_viewport = hidden
for area in getattr(bpy.context.screen, "areas", []) or []:
    for sp in area.spaces:
        if sp.type == "VIEW_3D": sp.shading.color_type = "OBJECT"
scene.display.shading.color_type = "OBJECT"
bpy.ops.wm.save_as_mainfile(filepath=str(D / "Flux.blend"))
