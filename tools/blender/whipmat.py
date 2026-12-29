"""Preview materials for look.py --tex: the slots of the WhipDagger meshes with build/T_WW_* (tools/textures.py), roughly as
scripts/import_mesh.py builds them in the game (plait tinted per slot, DirectX normals). Blender is not the game."""
import os
import bpy

B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "build")
TINT = {"Grip": (.16, .085, .05), "Leather": (.06, .058, .056)}          # times the plait's grey D (about 0.55): the final colours
CONST = {"Slot": ((.005, .005, .005), 0.0, .9), "Steel": ((.75, .76, .78), 1.0, .22), "Cracker": ((.72, .64, .5), 0.0, .85)}


def image(name, colour="Non-Color"):
    im = bpy.data.images.load(os.path.join(B, name), check_existing=True); im.colorspace_settings.name = colour
    return im


def textured(name, tex, tint=None):
    m = bpy.data.materials.new("WW_" + name); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    d = nt.nodes.new("ShaderNodeTexImage"); d.image = image("T_WW_%s_D.png" % tex, "sRGB")
    if tint:
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 1.0
        nt.links.new(d.outputs[0], mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1); nt.links.new(mix.outputs[2], p.inputs["Base Color"])
    else:
        nt.links.new(d.outputs[0], p.inputs["Base Color"])
    mm = nt.nodes.new("ShaderNodeTexImage"); mm.image = image("T_WW_%s_M.png" % tex); sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mm.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[1], p.inputs["Roughness"]); nt.links.new(sep.outputs[2], p.inputs["Metallic"])
    n = nt.nodes.new("ShaderNodeTexImage"); n.image = image("T_WW_%s_N.png" % tex); nm = nt.nodes.new("ShaderNodeNormalMap")
    flip = nt.nodes.new("ShaderNodeRGBCurve"); flip.mapping.curves[1].points[0].location = (0, 1); flip.mapping.curves[1].points[1].location = (1, 0); flip.mapping.update()
    nt.links.new(n.outputs[0], flip.inputs["Color"]); nt.links.new(flip.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], p.inputs["Normal"])
    return m


def const(name):
    rgb, metal, rough = CONST[name]
    m = bpy.data.materials.new("WW_" + name); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*rgb, 1); p.inputs["Metallic"].default_value = metal; p.inputs["Roughness"].default_value = rough
    return m


def material(name):
    m = bpy.data.materials.get("WW_" + name)
    if m: return m
    if name in TINT: return textured(name, "Plait", TINT[name])
    if name == "Metal": return textured(name, "Metal")
    return const(name)


def apply(obj):
    names = [s.material.name.split(".")[0] for s in obj.material_slots if s.material]
    if not names or not all(n in TINT or n in CONST or n == "Metal" for n in names): raise KeyError(obj.name)
    for slot in obj.material_slots: slot.material = material(slot.material.name.split(".")[0])
