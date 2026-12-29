"""Draws frames of the rope simulation (tools/rope_frames.py) for looking only: the rope as a tapering tube drawn through
Hermite segments as the game's spline meshes do (arc tangents on the helix, else Catmull-Rom), a capsule for
Jodi, the zone marks on the ground (2.5 m and 3.8 m), for the wrap a capsule for the zombie and a cylinder for its neck.
Side view, orthographic. Writes <out>/<name>_<nnn>.png per frame, for the wrap also <name>_close.png (the last frame
close to the neck), and <out>/<name>_index.json (path, time, crack per frame) for tools/rope_sheet.py.

  blender -b --factory-startup --python tools/blender/rope_preview.py -- <frames.json> <out dir>"""
import json, math, os, sys
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from scripts.whip import values as V

src, out = sys.argv[sys.argv.index("--") + 1:][:2]
name = os.path.splitext(os.path.basename(src))[0]
frames = json.load(open(src))
os.makedirs(out, exist_ok=True)
CM = 0.01

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "MATERIAL"
sc.render.resolution_x, sc.render.resolution_y = 640, 360
sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.92, 0.92, 0.9)


def mat(name, rgb):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1.0); return m


def capsule(name, x, y, height, radius, m):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=height - 2 * radius, location=(x, y, height / 2))
    ob = bpy.context.object; ob.name = name; ob.data.materials.append(m)
    for z in (radius, height - radius):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(x, y, z))
        bpy.context.object.data.materials.append(m)


capsule("jodi", 0.0, 0.0, 1.7, 0.25, mat("jodi", (0.55, 0.6, 0.7)))
for x in (V.SWEET_FROM, V.SWEET_TO):                       # zone marks on the ground
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x * CM, 0.6, 0.15)); ob = bpy.context.object   # a post behind the cord
    ob.scale = (0.015, 0.015, 0.3); ob.data.materials.append(mat("mark", (0.2, 0.6, 0.2)))
bpy.ops.mesh.primitive_plane_add(size=20, location=(2, 0, 0)); bpy.context.object.data.materials.append(mat("floor", (0.8, 0.8, 0.78)))

neck = frames[0].get("neck")
if neck:
    zm = mat("zombie", (0.55, 0.65, 0.5))                   # trunk up to below the neck, the neck, a head above it
    capsule("zombie", neck[0] * CM, neck[1] * CM, (neck[2] - 7.0) * CM, 0.2, zm)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(neck[0] * CM, neck[1] * CM, (neck[2] + 17.0) * CM))
    bpy.context.object.data.materials.append(zm)
    bpy.ops.mesh.primitive_cylinder_add(radius=(V.WRAP_RADIUS - 0.8) * CM, depth=0.14, location=[c * CM for c in neck])
    bpy.context.object.data.materials.append(mat("neck", (0.75, 0.6, 0.5)))

cu = bpy.data.curves.new("rope", type="CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.8 * CM; cu.bevel_resolution = 3
cu.resolution_u = 8
sp = cu.splines.new("BEZIER"); sp.bezier_points.add(V.ROPE_N - 1)   # as the game draws it: Hermite segments (spline meshes)
rope = bpy.data.objects.new("rope", cu); sc.collection.objects.link(rope); cu.materials.append(mat("leather", (0.05, 0.05, 0.05)))
for i, p in enumerate(sp.bezier_points):
    p.radius = 1.0 - (1.0 - 0.3 / 0.8) * i / (V.ROPE_N - 1)
    p.handle_left_type = p.handle_right_type = "FREE"
THETA = 2.0 * math.asin(V.ROPE_SEG / (2.0 * V.WRAP_RADIUS))           # angle per segment on the helix
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(0, 0, -5)); flash = bpy.context.object
flash.data.materials.append(mat("crack", (0.9, 0.1, 0.1)))

cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"; cam_d.ortho_scale = 5.2
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (1.8, -6.0, 1.1); cam.rotation_euler = (math.radians(90), 0, 0)


def tangents(pts, fixed, neck):
    """Hermite tangent per point: on the helix (point and both neighbours held) the arc tangent of rope.arc_tangent around the
    neck axis (z), so a segment draws the circle and not its chord; elsewhere Catmull-Rom."""
    n, out = len(pts), []
    for i in range(n):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        cr = [(b[k] - a[k]) / (2.0 if 0 < i < n - 1 else 1.0) for k in range(3)]
        if neck and i in fixed and i - 1 in fixed and i + 1 in fixed:
            rx, ry = pts[i][0] - neck[0], pts[i][1] - neck[1]
            t = [-ry, rx, 0.0]
            if t[0] * cr[0] + t[1] * cr[1] < 0.0:
                t = [ry, -rx, 0.0]
            l = math.hypot(t[0], t[1]) or 1.0
            k = 4.0 * V.WRAP_RADIUS * math.tan(THETA / 4.0)
            cr = [t[0] / l * k, t[1] / l * k, cr[2]]
        out.append(cr)
    return out


def pose(f):
    pts = f["points"]
    for p, q, t in zip(sp.bezier_points, pts, tangents(pts, set(f.get("fixed", [])), f.get("neck"))):
        p.co = (q[0] * CM, q[1] * CM, q[2] * CM)
        p.handle_right = ((q[0] + t[0] / 3.0) * CM, (q[1] + t[1] / 3.0) * CM, (q[2] + t[2] / 3.0) * CM)
        p.handle_left = ((q[0] - t[0] / 3.0) * CM, (q[1] - t[1] / 3.0) * CM, (q[2] - t[2] / 3.0) * CM)
    flash.location = [c * CM for c in f["points"][-1]] if f["crack"] else (0, 0, -5)


paths = []
for i, f in enumerate(frames):
    pose(f)
    sc.render.filepath = os.path.join(out, "%s_%03d.png" % (name, i)); bpy.ops.render.render(write_still=True)
    paths.append((sc.render.filepath, f))

if neck:                                                    # the windings up close, from the front and from above at an angle
    pose(frames[-1])
    cam_d.ortho_scale = 0.5
    cam.location = (neck[0] * CM - 1.0, neck[1] * CM - 1.0, neck[2] * CM + 0.6)
    d = (neck[0] * CM - cam.location.x, neck[1] * CM - cam.location.y, neck[2] * CM - cam.location.z)
    cam.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0, math.atan2(d[1], d[0]) - math.pi / 2)
    sc.render.filepath = os.path.join(out, "%s_close.png" % name); bpy.ops.render.render(write_still=True)

json.dump([[p, f["t"], f["crack"]] for p, f in paths], open(os.path.join(out, "%s_index.json" % name), "w"))
print("ROPE_PREVIEW OK", out)
