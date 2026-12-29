"""WhipDagger pictures from the exported meshes (run tools/blender/whip.py and tools/textures.py first): build/T_WW_Icon.png
(inventory picture: the coiled whip from above, as it lies) and build/HudRaw.png (handle and a waving cord from the side,
for tools/hud_icon.py). Cycles with the preview materials of whipmat.py, transparent background.
Usage: blender -b --factory-startup --python tools/blender/preview.py"""
import os, sys
from math import radians
import bpy
from mathutils import Vector, Matrix

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path[:0] = [ROOT, os.path.dirname(__file__)]
from scripts.whip import shape as S
import whipmat
OUT = ROOT + "/build"
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene


def load(name):
    bpy.ops.import_scene.fbx(filepath=OUT + "/" + name + ".fbx")
    ob = bpy.context.selected_objects[0]; whipmat.apply(ob); return ob


coiled, hud = load("SM_WW_Coiled"), load("hud_pose")
SC.render.engine = "CYCLES"; SC.cycles.samples = 48; SC.cycles.device = "CPU"
SC.render.film_transparent = True; SC.view_settings.view_transform = "Standard"
SC.render.image_settings.file_format = "PNG"; SC.render.image_settings.color_mode = "RGBA"
SC.world = bpy.data.worlds.new("W"); SC.world.use_nodes = True
SC.world.node_tree.nodes["Background"].inputs[0].default_value = (.8, .8, .8, 1); SC.world.node_tree.nodes["Background"].inputs[1].default_value = 1.2
for loc, e in (((2, -2, 3), 600), ((-3, 1, 2), 250)):
    l = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); l.data.energy = e; l.data.size = 2; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); SC.collection.objects.link(l)
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); SC.collection.objects.link(cam); SC.camera = cam; cam.data.type = "ORTHO"


def shot(path, ob, view_dir, up, w, h, margin=1.06):
    for o in (coiled, hud): o.hide_render = o is not ob
    d = Vector(view_dir).normalized()
    q = (-d).to_track_quat("-Z", up)
    right, upv = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    us, vs = [p.dot(right) for p in pts], [p.dot(upv) for p in pts]
    c = right * (min(us) + max(us)) / 2 + upv * (min(vs) + max(vs)) / 2 + d * 2
    cam.location = c; cam.rotation_euler = q.to_euler()
    cam.data.ortho_scale = max(max(us) - min(us), (max(vs) - min(vs)) * w / h) * margin
    SC.render.resolution_x, SC.render.resolution_y = w, h; SC.render.filepath = path
    bpy.ops.render.render(write_still=True)


# Blender axes: game (x, y, z) -> (x, -y, z) / 100. The coil lies in the mesh X-Z plane, its top toward mesh -Y = Blender +Y
shot(OUT + "/T_WW_Icon.png", coiled, (0.15, 1, 0.25), "Z", S.ICON_W, S.ICON_H)
shot(OUT + "/HudRaw.png", hud, (0, 1, 0), "Z", 4 * S.HUD_W, 4 * S.HUD_H, 1.02)
print("WHIP PREVIEW OK")
