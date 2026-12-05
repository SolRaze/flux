"""Preview style shared by model/render.py and plate-render.py: black parts on a black ground, lit edges, pale outline,
headless Blender workbench, orthographic. camera() sets the look, shoot() writes <tag>--<view>.png, frame() fits objects."""
import bpy
from mathutils import Vector

BLACK = (0.06, 0.06, 0.07, 1)
SIDES = [("front", (0, 1, 0)), ("back", (0, -1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("top", (0, 0.001, 1)), ("iso", (0.8, 1.3, 0.7))]


def camera(scene, px):
    cam = bpy.data.objects.new("preview", bpy.data.cameras.new("preview"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_start, cam.data.clip_end = 1, 20000
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.color_type, shading.light = "OBJECT", "STUDIO"
    shading.show_cavity = shading.show_object_outline = True
    # black parts on a black ground read by their lit edges and pale outline alone
    shading.cavity_type, shading.cavity_ridge_factor, shading.curvature_ridge_factor = "BOTH", 2.5, 2.0
    shading.show_specular_highlight, shading.object_outline_color = True, (0.7, 0.7, 0.72)
    shading.background_type, shading.background_color = "VIEWPORT", (0, 0, 0)
    scene.view_settings.view_transform, scene.view_settings.look = "Standard", "Medium High Contrast"
    scene.render.resolution_x = scene.render.resolution_y = px
    return cam


def shoot(scene, cam, mid, span, views, tag, out):
    for name, d in views:
        d = Vector(d).normalized()
        cam.data.ortho_scale = span
        cam.location = Vector(mid) + d * 5000
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = f"{out}/{tag}--{name}.png"
        bpy.ops.render.render(write_still=True)


def frame(objs):
    ps = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector([min(p[k] for p in ps) for k in range(3)])
    hi = Vector([max(p[k] for p in ps) for k in range(3)])
    return (lo + hi) / 2, (hi - lo).length * 1.05


