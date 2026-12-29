"""Textured materials of the dragon for a look tool's --tex (apply(obj) per imported mesh). Reads the masks' normal
maps from build/ignisdraconis/tex/ and the composed preview of one skin from tex/preview/<skin>/ (tools/blender/id_bake.py).
Environment: ID_SKIN (ember | bronze | ash | midnight, default ember), ID_FIRE=1 shows the throat and chest glowing as when
breathing fire, ID_TEX overrides the texture folder. Raises KeyError for meshes that are not the dragon's (look.py keeps clay)."""
import os
import bpy

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.environ.get("ID_TEX") or os.path.join(W, "build", "ignisdraconis", "tex")
SKIN = os.environ.get("ID_SKIN", "ember")
FIRE = os.environ.get("ID_FIRE") == "1"
SLOTS = {"Scale": "skin", "Horn": "horn", "Membrane": "membrane", "Eye": "eye", "Leather": "saddle", "Bronze": "saddle"}


def _img(path, colour):
    if not os.path.isfile(path): raise KeyError("missing texture " + path)
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return im


def _tex(nt, path, colour):
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(path, colour); t.interpolation = "Cubic"; return t


def build(kind):
    name = "ID_%s_%s%s" % (kind, SKIN, "_fire" if FIRE else "")
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pv = os.path.join(TEX, "preview", SKIN)
    if kind == "saddle":
        col, rm, nrm = os.path.join(TEX, "preview", "saddle_col.png"), os.path.join(TEX, "preview", "saddle_rm.png"), "saddle_n.png"
    elif kind == "eye":
        col, rm, nrm = os.path.join(pv, "eye_col.png"), None, None
    else:
        col, rm, nrm = os.path.join(pv, kind + "_col.png"), os.path.join(pv, kind + "_rm.png"), kind + "_n.png"
    nt.links.new(_tex(nt, col, True).outputs["Color"], bs.inputs["Base Color"])
    if rm:
        sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(_tex(nt, rm, False).outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs[0], bs.inputs["Roughness"]); nt.links.new(sep.outputs[1], bs.inputs["Metallic"])
    else:
        bs.inputs["Roughness"].default_value = 0.12
    if nrm:
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.space = "TANGENT"
        nt.links.new(_tex(nt, os.path.join(TEX, nrm), False).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    if kind == "skin":
        e = _tex(nt, os.path.join(pv, "skin_fire.png" if FIRE else "skin_emit.png"), True)
        nt.links.new(e.outputs["Color"], bs.inputs["Emission Color"]); bs.inputs["Emission Strength"].default_value = 6.0
    if kind == "eye":
        nt.links.new(bs.inputs["Base Color"].links[0].from_socket, bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.6
    shader = bs.outputs[0]
    if kind == "membrane":                      # thin skin: light shines through it
        tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
        nt.links.new(_tex(nt, os.path.join(pv, "membrane_light.png"), True).outputs["Color"], tr.inputs["Color"])
        mix = nt.nodes.new("ShaderNodeMixShader"); mix.inputs[0].default_value = 0.35
        nt.links.new(bs.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2])
        shader = mix.outputs[0]
    nt.links.new(shader, out.inputs["Surface"])
    return m


def apply(obj):
    found = False
    for slot in obj.material_slots:
        base = slot.material.name.split(".")[0] if slot.material else ""
        if base in SLOTS: slot.material = build(SLOTS[base]); found = True
    if not found: raise KeyError("not a dragon mesh: " + obj.name)
