"""WhipDagger: all meshes (SM_WW_*), built from scripts/whip/shape.py and exported as FBX to build/.

Usage: blender -b --factory-startup --python tools/blender/whip.py

Authored in the game's axes (cm, Z up); Blender gets (x, -y, z) / 100 with the normals flipped back after the mirror, which
the FBX import turns into Unreal (x, y, z) again (as HellsingJackal's jackal.py).

SM_WW_Handle   along +Z, origin at the hand point (shape.HAND_Z): metal pommel cap with the dagger's slot, turk's head, plaited
               grip (slot Grip), three metal rings, a leather knot tapering into the cord at the top (socket Rope0), the
               dagger's trigger lever on the -Y side just above the thumb. No whistle slits.
SM_WW_Cord     one cord piece for the spline meshes: along +X 0..10, radius 1 (the spline meshes scale it per point to
               shape.cord_radius), u 0..1 along it (the material multiplies by the segment's Repeat and adds its UOffset),
               v 0..1 once around (four plait diamonds).
SM_WW_Cracker  the light cracker on the tip: along +X 0..12, frayed into fibres over the last 3 cm.
SM_WW_Dagger   double-edged hollow-ground blade along +Z 0..15 from its root (socket Dagger turns +Z out of the pommel).
SM_WW_Coiled   the pickup: the handle and the cord in three loops, lying in the mesh's X-Z plane, the loops stacked toward -Y
               (Item_Machete's component turns mesh -Y up). Origin under the coil's middle.
build/hud_pose.fbx  handle + cord in a long wave, only for the HUD silhouette (tools/blender/preview.py)."""
import math, os, sys
from math import sin, cos, pi, radians
import bpy, bmesh
from mathutils import Vector, Matrix

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, ROOT)
from scripts.whip import shape as S, values as V
OUT = ROOT + "/build"
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene

PALETTE = {"Grip": (.07, .04, .025), "Leather": (.02, .02, .022), "Metal": (.35, .33, .3), "Slot": (.005, .005, .005),
           "Steel": (.7, .72, .75), "Cracker": (.72, .64, .5)}
SLOTS = {"SM_WW_Handle": ["Grip", "Leather", "Metal", "Slot"], "SM_WW_Cord": ["Leather"], "SM_WW_Cracker": ["Cracker"],
         "SM_WW_Dagger": ["Steel"], "SM_WW_Coiled": ["Grip", "Leather", "Metal", "Slot", "Cracker"],
         "hud_pose": ["Grip", "Leather", "Metal", "Slot"]}
MAT = {}
for _n, _c in PALETTE.items():
    _m = bpy.data.materials.new(_n); _m.diffuse_color = (*_c, 1); MAT[_n] = _m
TILE_AROUND = 4.0                 # plait diamonds per texture tile across (tools/textures.py PLAIT_AROUND)
GRIP_DIAMONDS = 6                 # diamonds around the grip
CORD_SIDES, CORD_RINGS = 12, 24

PARTS = {}


def mesh(name, verts, faces, mats, uvs=None):
    """A mesh object; mats: one name per face; uvs: per face a list of (u, v) per corner (or None: smart projected later)."""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    names = list(dict.fromkeys(mats))
    for n in names: me.materials.append(MAT[n])
    for p, m in zip(me.polygons, mats): p.material_index = names.index(m)
    lay = me.uv_layers.new(name="UVMap")
    if uvs:
        for p, fu in zip(me.polygons, uvs):
            if fu is None: continue
            for li, uv in zip(p.loop_indices, fu): lay.data[li].uv = uv
    me.validate(); me.update()
    ob = bpy.data.objects.new(name, me); SC.collection.objects.link(ob)
    ob["uv_done"] = [bool(f) for f in (uvs or [None] * len(faces))]
    return ob


def ring_pts(c, r, n, axis="Z", rfun=None, a=0.0):
    out = []
    for j in range(n + 1):                                   # n + 1: the seam doubled, clean u/v
        t = 2 * pi * j / n; rr = rfun(r, t, a) if rfun else r
        if axis == "Z": out.append(Vector((c[0] + rr * cos(t), c[1] + rr * sin(t), c[2])))
        else: out.append(Vector((c[0], c[1] + rr * cos(t), c[2] + rr * sin(t))))
    return out


def lathe(profile, mats, n=32, uvmode=None, rfun=None):
    """Open profile [(z, r), ...] from the axis (r = 0) up and back to the axis, revolved around Z (mesh z). mats: one per
    segment. uvmode(seg, z, r, t) -> (u, v) for that segment's corners, or None (smart project)."""
    verts, faces, fm, fu = [], [], [], []
    for z, r in profile: verts.extend(ring_pts((0, 0, z), r, n, rfun=rfun, a=z))
    for i in range(len(profile) - 1):
        for j in range(n):
            a, b = i * (n + 1) + j, i * (n + 1) + j + 1
            faces.append((a, b, b + n + 1, a + n + 1)); fm.append(mats[i])
            if uvmode:
                corners = []
                for (ii, jj) in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)):
                    z, r = profile[ii]; corners.append(uvmode(i, z, r, jj / n))
                fu.append(corners)
            else: fu.append(None)
    return verts, faces, fm, fu


def plait_uv(radius, diamonds=None):
    """Cylindrical plait mapping: v around (diamonds / TILE_AROUND tiles), u along z with square diamonds."""
    k = diamonds or GRIP_DIAMONDS
    d = 2 * pi * radius / k                                 # diamond size
    return lambda seg, z, r, t: (z / (d * TILE_AROUND), t * k / TILE_AROUND)


def handle_parts(where=Matrix.Identity(4)):
    """The handle's pieces as (verts, faces, mats, uvs) in mesh cm (origin at the hand point), transformed by `where`."""
    mz = S.mesh_z
    out = []
    # pommel cap (metal), with the slot below
    cap = [(mz(-S.CAP_LEN), 0.0), (mz(-S.CAP_LEN), S.R_CAP - .35), (mz(-S.CAP_LEN + .12), S.R_CAP - .12), (mz(-S.CAP_LEN + .45), S.R_CAP),
           (mz(-.25), S.R_CAP), (mz(-.05), S.R_CAP - .2), (mz(0.0), S.R_KNOT - .2)]
    out.append(lathe(cap + [(mz(0.0), 0.0)], ["Metal"] * len(cap), n=36))
    # turk's head at the butt: bumps woven around
    knot = [(mz(0.0), S.R_KNOT - .25)] + [(mz(z), S.R_KNOT) for z in (0.3, 1.0, 1.6, 2.2, 2.9)] + [(mz(S.Z_KNOT_TOP), S.R_GRIP + .1)]
    bump = lambda r, t, a: r + .14 * abs(sin(5 * t + 2.2 * a)) * (1 if r > S.R_GRIP + .2 else 0)
    out.append(lathe(knot, ["Leather"] * (len(knot) - 1), n=40, uvmode=plait_uv(S.R_KNOT, 8), rfun=bump))
    # plaited grip with a slight swell where the fist sits
    zs = [S.Z_KNOT_TOP + i * (S.Z_FERRULE - S.Z_KNOT_TOP) / 16 for i in range(17)]
    grip = [(mz(z), S.R_GRIP * (1.0 + .035 * sin(pi * (z - S.Z_KNOT_TOP) / (S.Z_FERRULE - S.Z_KNOT_TOP)))) for z in zs]
    out.append(lathe(grip, ["Grip"] * (len(grip) - 1), n=36, uvmode=plait_uv(S.R_GRIP)))
    # three rings with plaited leather between, then the knot tapering into the cord
    z0 = S.Z_FERRULE
    for k, (zr, w) in enumerate(S.RINGS):
        ring = [(mz(zr), S.R_GRIP), (mz(zr), S.R_RING - .1), (mz(zr + .08), S.R_RING), (mz(zr + w - .08), S.R_RING), (mz(zr + w), S.R_RING - .1),
                (mz(zr + w), S.R_GRIP + .05)]
        out.append(lathe(ring, ["Metal"] * 5, n=36))
        if k + 1 < len(S.RINGS):
            gap = [(mz(zr + w), S.R_GRIP + .05), (mz(S.RINGS[k + 1][0]), S.R_GRIP + .05)]
            out.append(lathe(gap, ["Leather"], n=36, uvmode=plait_uv(S.R_GRIP)))
    zt = S.RINGS[-1][0] + S.RINGS[-1][1]
    taper = [(zt, S.R_GRIP + .05), (S.Z_TRANSITION, 1.45), (23.0, 1.35), (23.8, 1.12), (24.5, .92), (S.HANDLE_LEN, S.R_CORD_HANDLE)]
    out.append(lathe([(mz(z), r) for z, r in taper] + [(mz(S.HANDLE_LEN), 0.0)], ["Leather"] * len(taper), n=36,
                     uvmode=plait_uv(1.2, 6)))
    # the dagger's slot in the cap's bottom face (dark, a hair below it)
    zb = mz(-S.CAP_LEN) - .01
    hx, hy = S.SLOT_T / 2, S.SLOT_W / 2
    sv = [(-hx, -hy, zb), (hx, -hy, zb), (hx, hy, zb), (-hx, hy, zb), (-hx, -hy, zb + .3), (hx, -hy, zb + .3), (hx, hy, zb + .3), (-hx, hy, zb + .3)]
    sf = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    out.append((sv, sf, ["Slot"] * 6, [None] * 6))
    # the dagger's trigger above the thumb: a metal band round the grip and a flat tongue on the -Y side running down from it
    # toward the thumb, lying on the grip and lifting a little at its free end (the thumb presses it in)
    lz, side = S.LEVER
    zb0, zb1 = mz(lz), mz(lz) + .55
    band = [(zb0, S.R_GRIP + .02), (zb0, S.R_GRIP + .17), (zb0 + .06, S.R_GRIP + .22), (zb1 - .06, S.R_GRIP + .22), (zb1, S.R_GRIP + .17),
            (zb1, S.R_GRIP + .02)]
    out.append(lathe(band, ["Metal"] * 5, n=36))
    nseg = 8; lv, lf = [], []
    for i in range(nseg + 1):
        t = i / nseg; z = zb0 + .1 - t * S.LEVER_LEN
        lift = S.LEVER_UP * t ** 2                          # free end lifts
        w = S.LEVER_W / 2 * (1 - .25 * t)
        r0 = S.R_GRIP + .08 + lift; r1 = r0 + .14
        for x in (-w, w):
            ang0 = math.atan2(x, r0)
            lv += [(r0 * sin(ang0) * 0 + x, side * math.sqrt(max(r0 * r0 - x * x, .01)), z),
                   (x, side * math.sqrt(max(r1 * r1 - x * x, .01)), z)]
    for i in range(nseg):
        a = i * 4
        lf += [(a, a + 4, a + 5, a + 1), (a + 2, a + 3, a + 7, a + 6), (a + 1, a + 5, a + 7, a + 3), (a, a + 2, a + 6, a + 4)]
    m = nseg * 4
    lf += [(0, 1, 3, 2), (m, m + 2, m + 3, m + 1)]
    if side > 0: lf = [f[::-1] for f in lf]                  # the faces above wind outward on the -Y side
    out.append((lv, lf, ["Metal"] * len(lf), [None] * len(lf)))
    res = []
    for v, f, m, u in out:
        res.append(([where @ Vector(p) for p in v], f, m, u))
    return res


def join(name, parts):
    verts, faces, mats, uvs = [], [], [], []
    for v, f, m, u in parts:
        o = len(verts); verts += list(v); faces += [tuple(i + o for i in fa) for fa in f]; mats += m; uvs += u
    return mesh(name, verts, faces, mats, uvs)


def sweep(path, radius, mats="Leather", sides=10, u_start=0.0):
    """Tube along a polyline `path` (cm), radius(s) by arc length; plait uv: u in tiles along (square diamonds for the local
    radius), v once around. Returns (verts, faces, mats, uvs, u_end)."""
    L = [0.0]
    for a, b in zip(path, path[1:]): L.append(L[-1] + (b - a).length)
    verts, faces, fm, fu = [], [], [], []
    up = Vector((0, 0, 1))
    us = [u_start]
    for i in range(1, len(path)):
        r = radius(L[i]); us.append(us[-1] + (L[i] - L[i - 1]) / (2 * pi * r))
    prev_n = None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        n0 = prev_n if prev_n is not None else (up - t * up.dot(t)).normalized()
        if n0.length < .5: n0 = Vector((1, 0, 0))
        n0 = (n0 - t * n0.dot(t)).normalized(); prev_n = n0                # parallel transport: no twist
        b = t.cross(n0); r = radius(L[i])
        for j in range(sides + 1):
            a = 2 * pi * j / sides
            verts.append(p + (n0 * cos(a) + b * sin(a)) * r)
    for i in range(len(path) - 1):
        for j in range(sides):
            a, b2 = i * (sides + 1) + j, i * (sides + 1) + j + 1
            faces.append((a, b2, b2 + sides + 1, a + sides + 1)); fm.append(mats)
            fu.append([(us[i], j / sides), (us[i], (j + 1) / sides), (us[i + 1], (j + 1) / sides), (us[i + 1], j / sides)])
    return verts, faces, fm, fu, us[-1]


def cord_radius_at(s):
    return S.R_CORD_HANDLE + (S.R_CORD_TIP - S.R_CORD_HANDLE) * min(1.0, s / V.ROPE_LEN)


def cracker_parts(start, direction, side):
    """The cracker: a thin light tube for 9 cm, then six fibres fanning out over the last 3 cm."""
    d = direction.normalized(); out = []
    core = [start + d * (S.CRACKER_LEN - 3.0) * i / 8 for i in range(9)]
    v, f, m, u, _ = sweep(core, lambda s: S.R_CRACKER * (1 - .25 * s / 9.0), "Cracker", sides=6)
    out.append((v, f, m, u))
    n = side.normalized(); b = d.cross(n)
    for k in range(6):
        a = 2 * pi * k / 6
        spread = (n * cos(a) + b * sin(a)) * .45
        fib = [core[-1] + (d * 3.0 * i / 4) + spread * (i / 4) ** 1.4 for i in range(5)]
        v, f, m, u, _ = sweep(fib, lambda s: .055, "Cracker", sides=4)
        out.append((v, f, m, u))
    return out


# ---- SM_WW_Handle
handle = join("SM_WW_Handle", handle_parts())

# ---- SM_WW_Cord: 0..10 along +X, radius 1
cv, cf, cu = [], [], []
for i in range(CORD_RINGS + 1):
    x = 10.0 * i / CORD_RINGS
    for j in range(CORD_SIDES + 1):
        a = 2 * pi * j / CORD_SIDES
        cv.append((x, cos(a), sin(a)))
for i in range(CORD_RINGS):
    for j in range(CORD_SIDES):
        a, b = i * (CORD_SIDES + 1) + j, i * (CORD_SIDES + 1) + j + 1
        cf.append((a, b, b + CORD_SIDES + 1, a + CORD_SIDES + 1))
        cu.append([(i / CORD_RINGS, j / CORD_SIDES), (i / CORD_RINGS, (j + 1) / CORD_SIDES), ((i + 1) / CORD_RINGS, (j + 1) / CORD_SIDES),
                   ((i + 1) / CORD_RINGS, j / CORD_SIDES)])
cord = mesh("SM_WW_Cord", cv, cf, ["Leather"] * len(cf), cu)

# ---- SM_WW_Cracker
cracker = join("SM_WW_Cracker", cracker_parts(Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))))

# ---- SM_WW_Dagger: hollow-ground double edge, root collar
dv, df = [], []
NS = 30
for i in range(NS + 1):
    z = S.DAGGER_LEN * i / NS
    t = z / S.DAGGER_LEN
    tip = 1.0 if t < .62 else max(0.0, 1 - (t - .62) / .38) ** .85        # straight edges, then a sharp point
    w = S.DAGGER_W / 2 * (1.0 - .22 * min(t, .62)) * tip
    th = S.DAGGER_T / 2 * (1.0 - .45 * min(t, .62)) * (tip ** .6 if t < 1 else 0.0)
    if i == NS: w, th = 0.0, 0.0
    if i == 0: w, th = S.DAGGER_W / 2 + .15, S.DAGGER_T / 2 + .08                       # collar edge
    sec = [(w, 0), (w * .55, th * .45), (0, th), (-w * .55, th * .45), (-w, 0), (-w * .55, -th * .45), (0, -th), (w * .55, -th * .45)]
    dv += [(x, y, z) for x, y in sec]
k8 = 8
for i in range(NS):
    for j in range(k8):
        a, b = i * k8 + j, i * k8 + (j + 1) % k8
        df.append((a, b, b + k8, a + k8))
df.append(tuple(range(k8))[::-1]); df.append(tuple(NS * k8 + j for j in range(k8)))
dagger = mesh("SM_WW_Dagger", dv, df, ["Steel"] * len(df))


# ---- SM_WW_Coiled (pickup) and the HUD pose
def coil_path():
    """From the handle's top three loops (the whole cord), stacked toward -Y; the last half turn runs out a little wider."""
    R = V.ROPE_LEN / (S.COIL_TURNS * 2 * pi) * .97
    pts, steps = [], 240
    for i in range(steps + 1):
        f = i / steps; a = 2 * pi * S.COIL_TURNS * f
        out = max(0.0, (f - .85) / .15) ** 2 * 5.0
        r = R * (1.0 + .04 * sin(3.1 * a)) + out
        y = -(S.R_CORD_HANDLE + 1.3 * a / (2 * pi))                   # loops stacked toward -Y (up once lying)
        pts.append(Vector((r * cos(a), y, r * sin(a))))
    return pts, R


path, R = coil_path()
# the handle lies across the coil, its top touching where the cord starts
start = path[0]
out_dir = Vector((start.x, 0.0, start.z)).normalized()               # the handle lies across the coil: top at the cord's start,
H = (Matrix.Translation(start + out_dir * 0.3) @ Vector((0, 0, 1)).rotation_difference(out_dir).to_matrix().to_4x4()   # pointing out
     @ Matrix.Translation((0, 0, -(S.HANDLE_LEN - S.HAND_Z))))
cv2, cf2, cm2, cu2, uend = sweep(path, cord_radius_at, sides=10)
coiled_parts = handle_parts(H) + [(cv2, cf2, cm2, cu2)] + cracker_parts(path[-1], path[-1] - path[-2], Vector((0, -1, 0)))
coiled = join("SM_WW_Coiled", coiled_parts)

# HUD pose: the handle lying along -X (its top to the left), the cord waving on to the left (the game's sprites point left)
HR = Matrix.Rotation(radians(-90), 4, "Y")                          # handle +Z -> -X
top = HR @ Vector((0, 0, S.HANDLE_LEN - S.HAND_Z))
hud_path = [top + Vector((-70.0 * f, 0, 9.0 * sin(f * 2.4 * pi) * (0.4 + f))) for f in (k / 79 for k in range(80))]
hv, hf, hm, hu, _ = sweep(hud_path, lambda s: cord_radius_at(s * 4.5), sides=8)
hud = join("hud_pose", handle_parts(HR) + [(hv, hf, hm, hu)])


# ---- finish: smart projected uv where none was set, hard edges split, to Blender space, export
def finish(ob):
    name = ob.name; me = ob.data
    order = SLOTS[name]; names = [m.name for m in me.materials]
    idx = [order.index(names[p.material_index]) for p in me.polygons]
    me.materials.clear()
    for n in order: me.materials.append(MAT[n])
    for p, i in zip(me.polygons, idx): p.material_index = i
    done = list(ob["uv_done"])
    if not all(done):
        bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(me)
        for f in bm.faces:
            f.select_set(not done[f.index]); f.uv_select_set(f.select)
        bmesh.update_edit_mesh(me)
        bpy.ops.uv.smart_project(angle_limit=radians(60), island_margin=.004, area_weight=0.0, correct_aspect=True)
        bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > radians(40)]
    bmesh.ops.split_edges(bm, edges=sharp)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.transform(Matrix.Diagonal((.01, -.01, .01, 1))); me.flip_normals(); me.update()
    return ob


def export(ob, path):
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, bake_space_transform=True, bake_anim=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False)


for ob in (handle, cord, cracker, dagger, coiled, hud):
    finish(ob)
    export(ob, OUT + "/" + ob.name + ".fbx")
    xs = [v.co for v in ob.data.vertices]
    print("PART %-14s %6d verts %6d faces  x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f" % (
        ob.name, len(ob.data.vertices), len(ob.data.polygons), min(c.x for c in xs) * 100, max(c.x for c in xs) * 100,
        min(-c.y for c in xs) * 100, max(-c.y for c in xs) * 100, min(c.z for c in xs) * 100, max(c.z for c in xs) * 100))
print("WHIP MODEL OK")
