# blender -b --factory-startup --python-exit-code 1 --python tools/blender/ww_anims.py -- [--out <fbx dir>] [--review <dir>]
# WhipDagger's own animations (plan Task 7), entirely procedural on the kit's rig (AltUI animlib.load_jodi) with the pose language of
# ww_rig.py (KillingEdge's viper_rig) and the times of ww_anim_data.py; no animation of the game goes in. Writes per sequence
# build/anims/WW_<id>.fbx, the data file assets/anims/ww_anims.json, the handle paths assets/anims/ww_handle_paths.json (the tip of the
# handle, socket Rope0, at the rope's SUBSTEP in actor space: x forward, y right, z up from the floor) for tests/test_ww_anims.py, and
# with --review a contact sheet per sequence. Prints WW ANIMS OK at the end.
import json, math, os, sys
import bpy
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
ALTUI = os.environ["ALTUI_DEV"]
sys.path[:0] = [os.path.join(ALTUI, "assets", "anim", "blender"), os.path.join(ALTUI, "assets", "anim"), HERE, REPO]
import animlib
import ww_anim_data as D
import ww_rig as VR
from scripts.whip import shape as S, values as V

EXTRACTED = os.environ.get("EXTRACTED") or os.path.join(REPO, "build", "extracted")
GRIP_LOC = S.grip_location()
TOP = (0.0, 0.0, S.HANDLE_LEN - S.HAND_Z)          # socket Rope0 in the handle's frame

# the combat stance with a melee weapon (KillingEdge's IDLE / CROUCH, checked there against the game's machete idle)
IDLE = {"pel_x": 0, "pel_f": -3, "pel_z": 86, "pel_yaw": -28, "pel_pitch": 3, "pel_roll": 0, "ch_yaw": -2, "ch_pitch": 11, "ch_roll": 0,
        "gaze_x": 0, "gaze_df": 300, "gaze_z": 150, "hd_yaw": 0, "hd_pitch": 0, "hd_roll": 0, "clr_e": 0, "clr_p": 0, "cll_e": 0, "cll_p": 0,
        "hr_x": -23, "hr_f": -16, "hr_z": 87, "hl_x": 16, "hl_f": 14, "hl_z": 86, "pr_vx": 0.05, "pr_vf": -1, "pr_vz": 0, "pl_vx": 1, "pl_vf": -0.9, "pl_vz": 0,
        "rr_roll": -35, "rr_flex": -13, "rr_dev": -3, "rl_roll": 0, "rl_flex": -24, "rl_dev": -3, "aim_vx": 0, "aim_vf": 1, "aim_vz": 0, "aim_w": 0,
        "fl_x": 13, "fl_f": 13, "fl_lift": 0, "fl_heel": 0, "fl_yaw": -8, "fr_x": -7, "fr_f": -23, "fr_lift": 0, "fr_heel": 0, "fr_yaw": -48,
        "kl_vx": -0.1, "kl_vf": 1, "kl_vz": 0, "kr_vx": -0.6, "kr_vf": 0.8, "kr_vz": 0, "curl_l": 1,
        "hl_w": 0, "hl_dx": 0.35, "hl_df": -1, "hl_dz": -0.3, "pl_auto": 1, "pl_roll": 0}
CROUCH = dict(IDLE, pel_x=3, pel_f=-11, pel_z=35, pel_yaw=-20, pel_pitch=0, ch_yaw=7, ch_pitch=27, gaze_z=100, hr_x=-24, hr_f=-19, hr_z=36,
              hl_x=27, hl_f=0, hl_z=36, rr_roll=-30, rr_flex=-9, rr_dev=6, rl_roll=-36, rl_flex=-9, rl_dev=-1, fl_x=14, fl_f=3, fr_x=-13, fr_f=-36.6,
              fr_yaw=-17, fr_heel=15, kl_vx=0.0, kl_vf=1, kl_vz=0, kr_vx=-0.3, kr_vf=0.6, kr_vz=-1)


def lash(T, crouch):
    """Overhead lash: the arm winds up over the right shoulder while the trunk turns away (the cord rolls into its loop behind her),
    then the hips lead, the arm comes over and forward and stops at chest height with the handle pointing ahead (the loop runs out:
    the crack), follow-through down, back to the stance."""
    base = CROUCH if crouch else IDLE; dz = -48 if crouch else 0
    w, c = D.STRIKE, D.CRACK
    T.add(0.4 * w, pel_yaw=base["pel_yaw"] - 6, ch_yaw=-16, hr_x=-28, hr_f=-6, hr_z=132 + dz, pr_vx=-1, pr_vf=-0.2, pr_vz=0.3,
          aim_vx=-0.1, aim_vf=0.2, aim_vz=1, aim_w=0.8, rr_flex=-10, hl_x=22, hl_f=24, hl_z=108 + dz, curl_l=0.8)
    T.add(w, pel_yaw=base["pel_yaw"] - 12, ch_yaw=-24, ch_pitch=base["ch_pitch"] - 8, pel_pitch=base["pel_pitch"] - 4,
          hr_x=-26, hr_f=-22, hr_z=166 + dz, pr_vx=-0.7, pr_vf=-0.4, pr_vz=0.8, aim_vx=-0.05, aim_vf=-0.7, aim_vz=0.9, aim_w=0.9,
          rr_flex=-22, hl_x=26, hl_f=34, hl_z=118 + dz, gaze_z=130 + dz)
    T.add(w + 0.5 * (c - w), pel_yaw=base["pel_yaw"] + 20, ch_yaw=2, hr_x=-20, hr_f=16, hr_z=158 + dz, aim_vx=0, aim_vf=0.6, aim_vz=1,
          aim_w=1, rr_flex=0, pr_vx=-0.8, pr_vf=0, pr_vz=-0.3)
    T.add(c, pel_yaw=base["pel_yaw"] + 44, ch_yaw=12, ch_pitch=base["ch_pitch"] + 4, pel_pitch=base["pel_pitch"] + 6,
          hr_x=-12, hr_f=52, hr_z=128 + dz, aim_vx=0, aim_vf=1, aim_vz=-0.25, aim_w=1, rr_flex=14, pr_vx=-0.5, pr_vf=0, pr_vz=-1,
          clr_p=12, hl_x=30, hl_f=0, hl_z=98 + dz, curl_l=1.1)
    T.add(c + 0.14, pel_yaw=base["pel_yaw"] + 40, ch_yaw=8, hr_x=-18, hr_f=42, hr_z=108 + dz, aim_vx=0, aim_vf=1, aim_vz=-0.7, aim_w=0.9,
          clr_p=6, gaze_z=base["gaze_z"])
    T.add(D.SEQ["LashCrouch" if crouch else "Lash"]["length"], base)


def throw(T):
    """Flat throw at the neck: the arm swings out and back at shoulder height, then forward flat; the arm stays out (the cord holds)."""
    w, c = D.STRIKE, D.CRACK
    T.add(0.5 * w, pel_yaw=-35, ch_yaw=-20, hr_x=-42, hr_f=-12, hr_z=126, aim_vx=-0.6, aim_vf=-0.6, aim_vz=0.4, aim_w=0.85,
          pr_vx=-0.6, pr_vf=-0.6, pr_vz=-0.5, hl_x=24, hl_f=26, hl_z=112, curl_l=0.8)
    T.add(w, pel_yaw=-45, ch_yaw=-26, hr_x=-50, hr_f=-24, hr_z=134, aim_vx=-0.7, aim_vf=-0.6, aim_vz=0.3, aim_w=0.9, rr_flex=-15)
    T.add(w + 0.5 * (c - w), pel_yaw=-12, ch_yaw=-4, hr_x=-38, hr_f=20, hr_z=138, aim_vx=-0.4, aim_vf=0.9, aim_vz=0.2, aim_w=1, rr_flex=0)
    T.add(c, pel_yaw=14, ch_yaw=10, pel_pitch=7, hr_x=-15, hr_f=56, hr_z=134, aim_vx=0, aim_vf=1, aim_vz=0.05, aim_w=1, clr_p=12,
          pr_vx=-0.5, pr_vf=0, pr_vz=-1, hl_x=30, hl_f=2, hl_z=100)
    T.add(D.SEQ["Throw"]["length"], pel_yaw=10, ch_yaw=8, pel_pitch=5, hr_x=-16, hr_f=52, hr_z=130, aim_vz=0.0, clr_p=10)


def yank(T):
    """The yank: from the throw's end the left hand takes the cord in front of the right, both pull back hard, the body leans back;
    back to the stance."""
    T.add(0.06, hl_x=-4, hl_f=48, hl_z=128, hl_w=0, curl_l=1.6, pl_vx=1, pl_vf=0, pl_vz=-1)
    T.add(D.SEQ["Yank"]["crack"], pel_yaw=-22, ch_yaw=-14, pel_pitch=-6, pel_f=-8, ch_pitch=4, hr_x=-30, hr_f=-4, hr_z=110,
          aim_vx=-0.2, aim_vf=0.8, aim_vz=0.3, aim_w=0.9, hl_x=-10, hl_f=14, hl_z=116, pr_vx=-1, pr_vf=-0.3, pr_vz=-0.2, clr_p=0)
    T.add(0.3, pel_yaw=-25, pel_pitch=-2, pel_f=-5, hl_x=18, hl_f=16, hl_z=96, curl_l=1)
    T.add(D.SEQ["Yank"]["length"], IDLE)


def tracks(sid, cache):
    if sid in cache: return cache[sid]
    if sid == "Yank":
        start = tracks("Throw", cache).pose(D.SEQ["Throw"]["length"])
    else:
        start = CROUCH if sid == "LashCrouch" else IDLE
    T = VR.Tracks(start)
    {"Lash": lambda: lash(T, False), "LashCrouch": lambda: lash(T, True), "Throw": lambda: throw(T), "Yank": lambda: yank(T)}[sid]()
    T.add(D.SEQ[sid]["length"], T.pose(D.SEQ[sid]["length"]))
    cache[sid] = T; return T


def top_point(rig, P):
    """The handle's tip (socket Rope0) for pose P, in actor space: x forward, y right, z up (armature: -Y forward, +X left)."""
    res = rig.solve(P)
    p = rig.matrix(res, "Prop_R_Melee") @ VR.sai_point_local(TOP, GRIP_LOC, S.GRIP_PITCH)
    return [round(-p.y, 3), round(-p.x, 3), round(p.z, 3)]


def build(rig, sid, cache):
    n = D.frames(sid); act = bpy.data.actions.new(D.asset(sid)); rig.arm.animation_data_create(); rig.arm.animation_data.action = act
    T = tracks(sid, cache); worst = {"hand_r": 0.0, "foot": 0.0}
    for f in range(n):
        rig.key(T.pose(f / D.FPS), f)
        worst["hand_r"] = max(worst["hand_r"], rig.miss["hand_r"]); worst["foot"] = max(worst["foot"], rig.miss["foot_l"], rig.miss["foot_r"])
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, n - 1; sc.render.fps, sc.render.fps_base = D.FPS, 1.0
    path = [top_point(rig, T.pose(min(k * V.SUBSTEP, D.SEQ[sid]["length"]))) for k in range(int(D.SEQ[sid]["length"] / V.SUBSTEP) + 1)]
    return act, n, worst, path


def use_action(arm, act, n):
    arm.animation_data.action = act
    if getattr(act, "slots", None) and len(act.slots): arm.animation_data.action_slot = act.slots[0]
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, n - 1


def load_mesh(path):
    """An exported SM_WW_* (Blender axes, metres) back in the component's axes (UE's Y), metres: as KillingEdge's load_mesh."""
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]; ob = next(o for o in new if o.type == "MESH")
    mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
    for o in new:
        if o is not ob: bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for v in ob.data.vertices: v.co.y = -v.co.y
    ob.data.flip_normals()
    return ob


def weapon_matrix(arm, loc, pitch):
    """Mesh in metres (component axes) -> world, on the bone Prop_R_Melee as the game attaches it (KillingEdge's weapon_matrix)."""
    Sy = Matrix.Diagonal((1, -1, 1, 1)); P = math.radians(pitch)
    C = Sy @ Matrix.Translation(Vector(loc)) @ Matrix.Rotation(-P, 4, "Y") @ Matrix.Diagonal((100, 100, 100, 1))
    return arm.matrix_world @ arm.pose.bones["Prop_R_Melee"].matrix @ C


def mat(name, rgb):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); return m


def review(arm, body, sid, n, out, paths):
    """Contact sheet: eight frames from her right side and from the front-right above (the game camera's side), the handle on the
    bone and the path of the handle's tip (the rope's anchor) drawn in red."""
    from PIL import Image, ImageDraw
    sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    sc.render.resolution_x, sc.render.resolution_y = 360, 420
    if not sc.world: sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.16, 0.16, 0.18)
    if not body.data.materials or body.data.materials[0].name != "clay":
        body.data.materials.clear(); body.data.materials.append(mat("clay", (0.78, 0.62, 0.52)))
    cam = bpy.data.objects.get("rv_cam")
    if not cam:
        cam = bpy.data.objects.new("rv_cam", bpy.data.cameras.new("rv_cam")); sc.collection.objects.link(cam)
        hm = load_mesh(os.path.join(REPO, "build", "SM_WW_Handle.fbx")); hm.name = "rv_handle"
        hm.data.materials.clear(); hm.data.materials.append(mat("leather", (0.25, 0.15, 0.1)))
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.8; hm = bpy.data.objects["rv_handle"]
    old = bpy.data.objects.get("rv_path")
    if old: bpy.data.objects.remove(old, do_unlink=True)
    cu = bpy.data.curves.new("rv_path", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.008
    pts = paths[sid]; spl = cu.splines.new("POLY"); spl.points.add(len(pts) - 1)
    for k, (x, y, z) in enumerate(pts): spl.points[k].co = (-y * 0.01, -x * 0.01, z * 0.01, 1)   # actor (fwd, right, up) -> armature space
    po = bpy.data.objects.new("rv_path", cu); sc.collection.objects.link(po); cu.materials.append(mat("path", (0.9, 0.1, 0.1)))
    frames = [round(i * (n - 1) / 7) for i in range(8)]
    centre = Vector((0, -0.3, 1.0)); tiles = []
    for view in ("side", "persp"):
        row = []
        for f in frames:
            sc.frame_set(f); bpy.context.view_layer.update()
            hm.matrix_world = weapon_matrix(arm, GRIP_LOC, S.GRIP_PITCH)
            if view == "side":
                cam.location = centre + Vector((-6, 0, 0)); cam.rotation_euler = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_euler()
            else:
                d = Vector((-0.75, -0.6, 0.3)).normalized(); cam.location = centre + d * 7; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(out, "_%s_%s_%d.png" % (sid, view, f)); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
            row.append((p, "%s f%d t=%.2f" % (view, f, f / D.FPS)))
        tiles.append(row)
    W, H = 360, 420
    sheet = Image.new("RGB", (W * 8, H * 2), "white"); d = ImageDraw.Draw(sheet)
    for r, row in enumerate(tiles):
        for c, (p, lab) in enumerate(row):
            sheet.paste(Image.open(p).convert("RGB"), (c * W, r * H)); d.text((c * W + 6, r * H + 6), lab, fill=(255, 255, 255)); os.remove(p)
    dest = os.path.join(out, "WW_%s.png" % sid); sheet.save(dest); return dest


def arg(args, k, default=None):
    return args[args.index(k) + 1] if k in args else default


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = arg(args, "--out", os.path.join(REPO, "build", "anims")); rv = arg(args, "--review")
    os.makedirs(out, exist_ok=True)
    arm, body = animlib.load_jodi(os.path.join(EXTRACTED, "kit", "female.fbx"))
    rig = VR.Rig(arm, S.GRIP_PITCH); rig.natural_ref(IDLE); cache = {}; acts = {}; paths = {}
    for sid in D.ORDER:
        act, n, worst, path = build(rig, sid, cache); acts[sid] = (act, n); paths[sid] = path
        print("WWMEASURE %s frames=%d hand_miss=%.2f foot_miss=%.2f handle_top_at_crack=%s" % (
            sid, n, worst["hand_r"], worst["foot"], path[min(len(path) - 1, int(round(D.SEQ[sid]["crack"] / V.SUBSTEP)))]))
    sc = bpy.context.scene; par, mw = arm.parent, arm.matrix_world.copy()
    for sid in D.ORDER:                               # export_fbx takes the armature out of its 0.01 parent: put back afterwards
        act, n = acts[sid]; use_action(arm, act, n); sc.frame_set(0)
        animlib.export_fbx(arm, os.path.join(out, D.asset(sid) + ".fbx"))
    arm.parent = par; arm.matrix_world = mw; bpy.context.view_layer.update()
    print("WW DATA", D.write())
    hp = os.path.join(REPO, "assets", "anims", "ww_handle_paths.json")
    json.dump({"step": V.SUBSTEP, "paths": paths}, open(hp, "w"), indent=0)
    if rv:
        os.makedirs(rv, exist_ok=True)
        for sid in D.ORDER:
            act, n = acts[sid]; use_action(arm, act, n); print("WW REVIEW", review(arm, body, sid, n, rv, paths))
    print("WW ANIMS OK", len(D.ORDER))


if __name__ == "__main__":
    main()
