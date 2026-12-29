"""Run in the Unreal editor (AltUI's edtest.sh). Imports WhipDagger's meshes (build/SM_WW_*.fbx from tools/build_model.sh), its
textures and pictures into /Game/Mod/WhipDagger and builds the materials:

M_WW_Grip, M_WW_Leather  T_WW_Plait_D x a tint (dark brown, black), _N (DirectX), _M (R AO, G roughness, B metal)
M_WW_Cord                as Leather, the texture coordinate u x Repeat + UOffset (scalar parameters): used with spline meshes; every spline mesh piece
                         of the cord gets a dynamic instance with its own, so the plait runs on across the pieces and its
                         diamonds stay square while the cord tapers (stage 2)
M_WW_Metal               T_WW_Metal_D/N/M
M_WW_Slot, _Steel, _Cracker  constants

Material slots in the order of tools/blender/whip.py SLOTS, the sockets of shape.SOCKETS on SM_WW_Handle, simple collision on
SM_WW_Handle and SM_WW_Coiled (the pickup lies on it), the HUD texture as the PaperSprite SP_WW_Hud. (After HellsingJackal's.)"""
import os, sys, unreal
W = os.environ["WHIPDAGGER_DEV"]
sys.path.insert(0, W)
from scripts.whip import names as N, shape as S
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
P = unreal.MaterialProperty
TS = unreal.TextureCompressionSettings
ST = unreal.MaterialSamplerType

SLOTS = {"SM_WW_Handle": ["Grip", "Leather", "Metal", "Slot"], "SM_WW_Cord": ["Cord"], "SM_WW_Cracker": ["Cracker"],
         "SM_WW_Dagger": ["Steel"], "SM_WW_Coiled": ["Grip", "Leather", "Metal", "Slot", "Cracker"]}
FBX_SLOT = {"Cord": "Leather"}                    # the cord piece's FBX slot is called Leather; it gets M_WW_Cord
COLLIDE = ("SM_WW_Handle", "SM_WW_Coiled")
TINT = {"Grip": (.16, .085, .05), "Leather": (.06, .058, .056), "Cord": (.06, .058, .056)}   # times the plait's grey (linear)
CONST = {"Slot": ((.005, .005, .005), 0.0, .9), "Steel": ((.75, .76, .78), 1.0, .22), "Cracker": ((.72, .64, .5), 0.0, .85)}


def base(path): return path.rsplit("/", 1)[1]
def folder(path): return path.rsplit("/", 1)[0]


def task(fname, dest):
    t = unreal.AssetImportTask()
    for key, value in dict(filename=os.path.join(W, "build", fname), destination_path=folder(dest), destination_name=base(dest),
                           automated=True, save=False, replace_existing=True).items():
        t.set_editor_property(key, value)
    return t


def fbx_task(mesh):
    t = task(base(mesh) + ".fbx", mesh)
    ui = unreal.FbxImportUI()
    for key, value in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False).items():
        ui.set_editor_property(key, value)
    d = ui.static_mesh_import_data
    d.set_editor_property("auto_generate_collision", base(mesh) in COLLIDE)
    d.set_editor_property("generate_lightmap_u_vs", False)
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t.set_editor_property("options", ui)
    return t


def new_material(name):
    path = N.MAT + name
    if EAL.does_asset_exist(path): EAL.delete_asset(path)
    m = AT.create_asset(base(path), folder(path), unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_static_lighting", False)
    return m


def sample(m, tex, sampler, y, uv=None):
    e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -700, y)
    e.set_editor_property("sampler_type", sampler)
    t = EAL.load_asset(tex); assert t, tex
    e.set_editor_property("texture", t)
    if uv is not None: assert MEL.connect_material_expressions(uv, "", e, "UVs")
    return e


def textured(name, tex, tint=None, uv_params=False):
    """D (x tint) / N / M (R AO, G roughness, B metal). uv_params: UV = (u x Repeat + UOffset, v)."""
    m = new_material(name)
    uv = None
    if uv_params:
        # the cord is drawn by SplineMeshComponents: without this usage the cooked game has no shader for them and shows the
        # engine's default checker (ww-test-7 screenshots)
        m.set_editor_property("used_with_spline_meshes", True)
        tc = MEL.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -1500, 300)
        mask_u = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1300, 250)
        mask_u.set_editor_property("r", True); mask_u.set_editor_property("g", False)
        mask_v = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1300, 400)
        mask_v.set_editor_property("r", False); mask_v.set_editor_property("g", True)
        rep = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -1300, 100)
        rep.set_editor_property("parameter_name", "Repeat"); rep.set_editor_property("default_value", 2.0)
        off = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -1300, 0)
        off.set_editor_property("parameter_name", "UOffset"); off.set_editor_property("default_value", 0.0)
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -1100, 200)
        add = MEL.create_material_expression(m, unreal.MaterialExpressionAdd, -1000, 200)
        app = MEL.create_material_expression(m, unreal.MaterialExpressionAppendVector, -900, 300)
        for a, ap, b, bp in ((tc, "", mask_u, ""), (tc, "", mask_v, ""), (mask_u, "", mul, "A"), (rep, "", mul, "B"),
                             (mul, "", add, "A"), (off, "", add, "B"), (add, "", app, "A"), (mask_v, "", app, "B")):
            assert MEL.connect_material_expressions(a, ap, b, bp), (a, b)
        uv = app
    d = sample(m, N.TEX + "T_WW_%s_D" % tex, ST.SAMPLERTYPE_COLOR, 0, uv)
    n = sample(m, N.TEX + "T_WW_%s_N" % tex, ST.SAMPLERTYPE_NORMAL, 300, uv)
    o = sample(m, N.TEX + "T_WW_%s_M" % tex, ST.SAMPLERTYPE_MASKS, 600, uv)
    if tint:
        c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -700, -250)
        c.set_editor_property("constant", unreal.LinearColor(*tint, 1))
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, -100)
        assert MEL.connect_material_expressions(d, "RGB", mul, "A") and MEL.connect_material_expressions(c, "", mul, "B")
        assert MEL.connect_material_property(mul, "", P.MP_BASE_COLOR)
    else:
        assert MEL.connect_material_property(d, "RGB", P.MP_BASE_COLOR)
    for node, pin, prop in ((n, "RGB", P.MP_NORMAL), (o, "R", P.MP_AMBIENT_OCCLUSION), (o, "G", P.MP_ROUGHNESS), (o, "B", P.MP_METALLIC)):
        assert MEL.connect_material_property(node, pin, prop), prop
    MEL.recompile_material(m); assert EAL.save_loaded_asset(m)
    return m


def const(name):
    rgb, metal, rough = CONST[name]
    m = new_material(name)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 0)
    c.set_editor_property("constant", unreal.LinearColor(*rgb, 1))
    assert MEL.connect_material_property(c, "", P.MP_BASE_COLOR)
    for y, prop, value in ((200, P.MP_METALLIC, metal), (350, P.MP_ROUGHNESS, rough)):
        node = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -600, y)
        node.set_editor_property("r", value); assert MEL.connect_material_property(node, "", prop)
    MEL.recompile_material(m); assert EAL.save_loaded_asset(m)
    return m


MESHES = [N.SM_HANDLE, N.SM_CORD, N.SM_CRACKER, N.SM_DAGGER, N.SM_COILED]
TEXTURES = [N.TEX + "T_WW_%s_%s" % (t, x) for t in ("Plait", "Metal") for x in "DNM"]
PICTURES = [N.T_ICON, N.T_HUD]
AT.import_asset_tasks([fbx_task(m) for m in MESHES] + [task(base(t) + ".png", t) for t in TEXTURES + PICTURES])
for t in TEXTURES:
    tex = EAL.load_asset(t); assert tex, t
    kind = t[-1]
    tex.set_editor_property("compression_settings", {"D": TS.TC_DEFAULT, "N": TS.TC_NORMALMAP, "M": TS.TC_MASKS}[kind])
    tex.set_editor_property("srgb", kind == "D")
    assert EAL.save_loaded_asset(tex, only_if_is_dirty=False)
for i in PICTURES:
    icon = EAL.load_asset(i); assert icon, i
    icon.set_editor_property("compression_settings", TS.TC_EDITOR_ICON)
    icon.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    icon.set_editor_property("never_stream", True)
    if i == N.T_HUD: icon.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    assert EAL.save_loaded_asset(icon, only_if_is_dirty=False)

MATS = {"Grip": textured("Grip", "Plait", TINT["Grip"]), "Leather": textured("Leather", "Plait", TINT["Leather"]),
        "Cord": textured("Cord", "Plait", TINT["Cord"], uv_params=True), "Metal": textured("Metal", "Metal")}
MATS.update({k: const(k) for k in CONST})

# HUD weapon sprite (Get Weapon Icon, WeaponTable Icon): the whole T_WW_Hud as one PaperSprite (as HellsingJackal)
sprite = AT.create_asset(base(N.SP_HUD), folder(N.SP_HUD), unreal.PaperSprite, unreal.PaperSpriteFactory())
assert sprite, "PaperSprite not created"
sprite.set_editor_property("source_texture", EAL.load_asset(N.T_HUD))
sprite.set_editor_property("source_uv", unreal.Vector2D(0, 0))
sprite.set_editor_property("source_dimension", unreal.Vector2D(S.HUD_W, S.HUD_H))
sprite.set_editor_property("pixels_per_unreal_unit", 1.0)
assert EAL.save_loaded_asset(sprite, only_if_is_dirty=False)

for path in MESHES:
    mesh = EAL.load_asset(path); assert mesh, path
    names = [str(m.material_slot_name) for m in mesh.static_materials]
    want = [FBX_SLOT.get(s, s) for s in SLOTS[base(path)]]
    assert names == want, (path, names, want)
    for i, name in enumerate(SLOTS[base(path)]):
        mesh.set_material(i, MATS[name])
    if path == N.SM_HANDLE:
        for name, (loc, (pitch, yaw, roll)) in S.SOCKETS.items():
            socket = unreal.StaticMeshSocket(mesh)
            socket.set_editor_property("socket_name", name)
            socket.set_editor_property("relative_location", unreal.Vector(*loc))
            socket.set_editor_property("relative_rotation", unreal.Rotator(roll, pitch, yaw))
            mesh.add_socket(socket)
    box = mesh.get_bounding_box()
    unreal.log_warning("EDTEST mesh %s slots %s verts %d box (%.1f %.1f %.1f)..(%.1f %.1f %.1f)" % (
        base(path), names, unreal.EditorStaticMeshLibrary.get_number_verts(mesh, 0), box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z))
    assert EAL.save_loaded_asset(mesh)
# sounds (tools/sound/whip_sounds.py): the game's SFX class, our attenuation; the hiss loops
if not EAL.does_asset_exist(N.SOUND_CLASS_SFX):
    EAL.save_loaded_asset(AT.create_asset(base(N.SOUND_CLASS_SFX), folder(N.SOUND_CLASS_SFX), unreal.SoundClass, unreal.SoundClassFactory()))
sfx = unreal.load_asset(N.SOUND_CLASS_SFX)
att = AT.create_asset(base(N.SA), folder(N.SA), unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
st = att.get_editor_property("attenuation")
st.set_editor_property("attenuate", True); st.set_editor_property("spatialize", True)
st.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
st.set_editor_property("attenuation_shape_extents", unreal.Vector(300.0, 0.0, 0.0))
st.set_editor_property("falloff_distance", 3500.0)
st.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
att.set_editor_property("attenuation", st); assert EAL.save_loaded_asset(att)
SOUNDS = {N.SW_HISS: ("hiss", True), N.SW_CRACK: ("crack", False), N.SW_CLICK: ("click", False)}
AT.import_asset_tasks([task(os.path.join("sounds", f + ".wav"), path) for path, (f, _) in SOUNDS.items()])
for path, (f, loop) in SOUNDS.items():
    w = EAL.load_asset(path); assert isinstance(w, unreal.SoundWave), (path, w)
    w.set_editor_property("sound_class_object", sfx); w.set_editor_property("looping", loop)
    w.set_editor_property("attenuation_settings", att); assert EAL.save_loaded_asset(w)
    unreal.log_warning("EDTEST sound %s %.2f s loop %s" % (base(path), w.get_editor_property("duration"), loop))
unreal.log_warning("EDTEST PASS WhipDagger")
