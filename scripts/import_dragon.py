"""Editor script (AltUI edtest.sh), stage 1c: the dragon's textures, its five master materials and their instances (one per skin and part,
one for the saddle), the skeletal mesh SK_ID_Dragon with a NEW skeleton and physics asset, the saddle SK_ID_Saddle on that skeleton,
and the invisible use box. Reads everything back from the saved assets. Prints EDTEST PASS.

The masters compute what scripts/ignisdraconis/skins.compose_* compute for the preview (HLSL in custom nodes): colours mix in sRGB as
given by the skin and the result is turned linear; the alpha of a mask is decoded (skins.ALPHA_FLOOR). Normal maps come from Blender
(OpenGL) and get their green flipped. Reruns in place: meshes (with skeleton and physics) are deleted first, the masters emptied and
rebuilt (deleting a material something still uses crashes the commandlet), the instances recreated (VelvetPaws' import_cat.py)."""
import os, sys, unreal

W = os.environ["IGNISDRACONIS_DEV"]; sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import names, dragon as S, skins as SK, rig as R

AT = unreal.AssetToolsHelpers.get_asset_tools(); MEL = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary
OUT = names.build_dir(W)
MP = unreal.MaterialProperty
BONES = len(R.BONES)             # scripts/ignisdraconis/rig.py (stage 2: with the membrane helpers)
F1, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
SMASK, SNORM = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL


def fail(msg):
    unreal.log_error("EDTEST FAIL " + msg); raise SystemExit(1)


def task(path, dest, name, opts=None):
    t = unreal.AssetImportTask()
    for k, v in (("filename", path), ("destination_path", dest), ("destination_name", name), ("automated", True), ("save", False),
                 ("replace_existing", True)):
        t.set_editor_property(k, v)
    if opts: t.set_editor_property("options", opts)
    return t


# ---------------------------------------------------------------------------------------------------------------- textures
def import_textures():
    for n in names.TEXTURES:                # deleted first: a failed import must not silently keep an old texture
        p = "%s/%s" % (names.TEX, n)
        if EAL.does_asset_exist(p) and not EAL.delete_asset(p): fail("cannot delete " + p)
    AT.import_asset_tasks([task(os.path.join(OUT, "tex", f), names.TEX, n) for n, (f, _) in names.TEXTURES.items()])
    TC = unreal.TextureCompressionSettings
    for n, (_, kind) in names.TEXTURES.items():
        t = unreal.load_asset("%s/%s" % (names.TEX, n))
        if not t: fail("texture not imported: " + n)
        comp, flip = {"normal": (TC.TC_NORMALMAP, True), "mask": (TC.TC_MASKS, False)}[kind]
        t.set_editor_property("compression_settings", comp); t.set_editor_property("srgb", False)
        t.set_editor_property("flip_green_channel", flip)
        if t.get_editor_property("compression_settings") != comp or t.get_editor_property("srgb") \
                or bool(t.get_editor_property("flip_green_channel")) != flip:
            fail("texture settings not applied: " + n)
        EAL.save_loaded_asset(t)


def tex(n): return unreal.load_asset("%s/%s" % (names.TEX, n))


# ---------------------------------------------------------------------------------------------------------------- materials
def new_material(path):
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path); MEL.delete_all_material_expressions(m); return m
    d, n = path.rsplit("/", 1); return AT.create_asset(n, d, unreal.Material, unreal.MaterialFactoryNew())


def expr(m, cls, x, y): return MEL.create_material_expression(m, cls, x, y)


def link(a, out, b, pin):
    if not MEL.connect_material_expressions(a, out, b, pin): fail("connect %s.%s -> %s.%s" % (a.get_name(), out, b.get_name(), pin))


def to(a, out, prop):
    if not MEL.connect_material_property(a, out, prop): fail("connect %s.%s -> %s" % (a.get_name(), out, prop))


class Builder:
    """parameters placed in a column, custom nodes to the right"""
    def __init__(self, m): self.m = m; self.y = 0

    def _next(self): self.y += 130; return self.y

    def tparam(self, name, texture, sampler):
        e = expr(self.m, unreal.MaterialExpressionTextureSampleParameter2D, -1400, self._next())
        e.set_editor_property("parameter_name", name); e.set_editor_property("texture", texture); e.set_editor_property("sampler_type", sampler)
        return e

    def vparam(self, name, value):
        e = expr(self.m, unreal.MaterialExpressionVectorParameter, -1400, self._next())
        e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", unreal.LinearColor(value[0], value[1], value[2], 1.0))
        return e

    def sparam(self, name, value):
        e = expr(self.m, unreal.MaterialExpressionScalarParameter, -1400, self._next())
        e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", float(value)); return e

    def custom(self, code, ins, out_type, desc, x=-500):
        cu = expr(self.m, unreal.MaterialExpressionCustom, x, self._next())
        cu.set_editor_property("code", code); cu.set_editor_property("output_type", out_type); cu.set_editor_property("description", desc)
        inputs = []
        for name, _, _ in ins:
            ci = unreal.CustomInput(); ci.set_editor_property("input_name", name); inputs.append(ci)
        cu.set_editor_property("inputs", inputs)
        for name, e, out in ins: link(e, out, cu, name)
        return cu

    def linear(self, e, out=""):
        """sRGB -> linear, exact (as Blender reads an sRGB texture)"""
        return self.custom("return lerp(C / 12.92, pow((max(C, 0) + 0.055) / 1.055, 2.4), step(0.04045, C));", [("C", e, out)], F3,
                           "ToLinear", x=-200)


def setup(m, model=unreal.MaterialShadingModel.MSM_DEFAULT_LIT):
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE); m.set_editor_property("two_sided", False)
    m.set_editor_property("shading_model", model)
    m.set_editor_property("used_with_skeletal_mesh", True); m.set_editor_property("used_with_static_lighting", False)


DECODE = "float%s = saturate((%s.a - %r) / %r);\n"      # the mask's alpha decoded (skins.decode_alpha)


def dec(var, tex_in): return DECODE % (" " + var, tex_in, SK.ALPHA_FLOOR, 1 - SK.ALPHA_FLOOR)


SKIN_COL = dec("scar", "A") + dec("gz", "B") + """float cav = A.r, tone = A.g, edge = A.b, belly = B.r, rim = B.g, crack = B.b;
float3 c = lerp(Scale, Tone, tone);
c = lerp(c, Belly, belly);
c = lerp(c, Rim, rim * RimAmount * 0.55);
c = lerp(c, Edge, edge * 0.85);
float3 gr = lerp(Groove, Rim, saturate(rim + GrooveRim) * RimAmount);
c = lerp(c, gr, cav * 0.85);
c = lerp(c, Scar, scar * 0.8);
c = lerp(c, Crack, crack * CrackAmount);
return saturate(c);"""
SKIN_ROUGH = dec("scar", "A") + """return clamp(RoughScale + (RoughBelly - RoughScale) * B.r - 0.12 * A.b + 0.15 * scar + 0.1 * A.r, 0.05, 1.0);"""
SKIN_METAL = "return saturate(EdgeMetal * A.b * (1.0 - A.r));"
SKIN_EMIT = dec("gz", "B") + """float3 g = Glow * (GlowLevel * gz * (0.25 + 0.75 * A.r));
float3 k = CrackGlow * (B.b * CrackAmount * (0.35 + 0.65 * GlowLevel));
return g + k;"""


def build_skin():
    m = new_material(names.MASTER["Skin"]); setup(m); b = Builder(m)
    A = b.tparam("MaskA", tex("T_ID_SkinA"), SMASK); B = b.tparam("MaskB", tex("T_ID_SkinB"), SMASK)
    N = b.tparam("Normal", tex("T_ID_Skin_N"), SNORM)
    d = SK.skin(SK.DEFAULT); P = {}
    for pn, key in SK.PARAMS["Skin"].items():
        P[pn] = b.vparam(pn, d[key]) if isinstance(d[key], tuple) else b.sparam(pn, d[key])
    P["GlowLevel"] = b.sparam("GlowLevel", 0.0); P["EmissiveScale"] = b.sparam("EmissiveScale", SK.EMISSIVE_SCALE)
    ins = lambda keys: [("A", A, "RGBA"), ("B", B, "RGBA")] + [(k, P[k], "") for k in keys]
    col = b.custom(SKIN_COL, ins(["Scale", "Tone", "Edge", "Groove", "Rim", "Belly", "Scar", "Crack", "RimAmount", "GrooveRim", "CrackAmount"]),
                   F3, "DragonSkin")
    rough = b.custom(SKIN_ROUGH, ins(["RoughScale", "RoughBelly"]), F1, "DragonSkinRough")
    metal = b.custom(SKIN_METAL, ins(["EdgeMetal"]), F1, "DragonSkinMetal")
    # emission: the glow colours are sRGB like the preview's emission texture; linear, then scaled
    glow_l = b.linear(P["Glow"]); crack_l = b.linear(P["CrackGlow"])
    emit = b.custom(SKIN_EMIT, [("A", A, "RGBA"), ("B", B, "RGBA"), ("Glow", glow_l, ""), ("CrackGlow", crack_l, ""),
                                ("GlowLevel", P["GlowLevel"], ""), ("CrackAmount", P["CrackAmount"], "")], F3, "DragonSkinGlow")
    es = expr(m, unreal.MaterialExpressionMultiply, -50, 900); link(emit, "", es, "A"); link(P["EmissiveScale"], "", es, "B")
    to(b.linear(col), "", MP.MP_BASE_COLOR); to(rough, "", MP.MP_ROUGHNESS); to(metal, "", MP.MP_METALLIC)
    to(N, "RGB", MP.MP_NORMAL); to(es, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)


HORN_COL = dec("ao", "A") + """float3 c = lerp(HornBase, HornTip, pow(saturate(A.r), 0.8));
c *= 1.0 - 0.35 * A.g;
c = lerp(c, saturate(HornTip * 1.1), A.b * 0.5);
c *= 0.45 + 0.55 * ao;
return saturate(c);"""
HORN_ROUGH = "return clamp(0.55 - 0.25 * A.r + 0.15 * A.g, 0.05, 1.0);"


def build_horn():
    m = new_material(names.MASTER["Horn"]); setup(m); b = Builder(m)
    A = b.tparam("MaskA", tex("T_ID_HornA"), SMASK); N = b.tparam("Normal", tex("T_ID_Horn_N"), SNORM)
    d = SK.skin(SK.DEFAULT); P = {pn: b.vparam(pn, d[k]) for pn, k in SK.PARAMS["Horn"].items()}
    col = b.custom(HORN_COL, [("A", A, "RGBA"), ("HornBase", P["HornBase"], ""), ("HornTip", P["HornTip"], "")], F3, "DragonHorn")
    to(b.linear(col), "", MP.MP_BASE_COLOR); to(b.custom(HORN_ROUGH, [("A", A, "RGBA")], F1, "DragonHornRough"), "", MP.MP_ROUGHNESS)
    to(N, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)


MEM_COL = dec("mottle", "A") + """float3 c = lerp(Membrane, Vein, A.r) * (0.8 + 0.4 * mottle);
c = lerp(c, Scar, A.b * 0.6);
return saturate(c);"""
MEM_LIGHT = "return saturate(Light * (A.g * (1.0 - 0.7 * A.r) * (1.0 - 0.5 * A.b)));"
MEM_ROUGH = "return clamp(0.6 - 0.1 * A.r + 0.1 * A.b, 0.05, 1.0);"


def build_membrane():
    """two-sided foliage: the light that shines through comes in as subsurface colour"""
    m = new_material(names.MASTER["Membrane"]); setup(m, unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); b = Builder(m)
    A = b.tparam("MaskA", tex("T_ID_MembraneA"), SMASK); N = b.tparam("Normal", tex("T_ID_Membrane_N"), SNORM)
    d = SK.skin(SK.DEFAULT); P = {pn: b.vparam(pn, d[k]) for pn, k in SK.PARAMS["Membrane"].items()}
    col = b.custom(MEM_COL, [("A", A, "RGBA"), ("Membrane", P["Membrane"], ""), ("Vein", P["Vein"], ""), ("Scar", P["Scar"], "")], F3,
                   "DragonMembrane")
    light = b.custom(MEM_LIGHT, [("A", A, "RGBA"), ("Light", P["Light"], "")], F3, "DragonMembraneLight")
    to(b.linear(col), "", MP.MP_BASE_COLOR); to(b.linear(light), "", MP.MP_SUBSURFACE_COLOR)
    to(b.custom(MEM_ROUGH, [("A", A, "RGBA")], F1, "DragonMembraneRough"), "", MP.MP_ROUGHNESS); to(N, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)


EYE_COL = """float3 c = Eye * (0.55 + 0.6 * E.r) * (1.0 - %r * E.b);
return saturate(lerp(c, float3(%r, %r, %r), E.g));""" % ((SK.SCLERA_DARK,) + SK.PUPIL)


def build_eye():
    m = new_material(names.MASTER["Eye"]); setup(m); b = Builder(m)
    E = b.tparam("Eye", tex("T_ID_Eye"), SMASK)
    eye = b.vparam("EyeColor", SK.skin(SK.DEFAULT)["eye"])
    col = b.linear(b.custom(EYE_COL, [("E", E, "RGBA"), ("Eye", eye, "")], F3, "DragonEye"))
    glow = expr(m, unreal.MaterialExpressionMultiply, -50, 400); link(col, "", glow, "A"); glow.set_editor_property("const_b", SK.EYE_GLOW)
    to(col, "", MP.MP_BASE_COLOR); to(glow, "", MP.MP_EMISSIVE_COLOR)
    to(b.sparam("Roughness", 0.12), "", MP.MP_ROUGHNESS)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)


def _f3(c): return "float3(%r, %r, %r)" % tuple(c)


SADDLE_PARTS = "float pad = saturate(1 - abs(part * 3 - 0)), seat = saturate(1 - abs(part * 3 - 1)), strap = saturate(1 - abs(part * 3 - 2)), metal = saturate(1 - abs(part * 3 - 3));\n"
SADDLE_COL = dec("part", "A") + SADDLE_PARTS + """float wear = A.r, ao = A.g, grain = A.b;
float3 base = %(pad)s * pad + %(leather)s * seat + %(strap)s * strap;
float3 lea = lerp(base, %(worn)s, wear * 0.8) * (0.85 + 0.3 * grain);
float3 bz = lerp(%(bronze)s, %(patina)s, (1 - ao) * 0.9 + 0.1 * grain);
bz = lerp(bz, %(bronze)s * 1.3, wear * 0.6);
return saturate(lerp(lea, bz, metal) * (0.5 + 0.5 * ao));""" % {k: _f3(v) for k, v in SK.SADDLE.items()}
SADDLE_ROUGH = dec("part", "A") + SADDLE_PARTS + """return clamp((0.62 - 0.25 * A.r) * (1 - metal) + (0.38 - 0.2 * A.r + 0.3 * (1 - A.g)) * metal, 0.05, 1.0);"""
SADDLE_METAL = dec("part", "A") + SADDLE_PARTS + "return saturate(metal * (1 - 0.7 * (1 - A.g)));"


def build_saddle():
    m = new_material(names.MASTER["Saddle"]); setup(m); b = Builder(m)
    A = b.tparam("MaskA", tex("T_ID_SaddleA"), SMASK); N = b.tparam("Normal", tex("T_ID_Saddle_N"), SNORM)
    to(b.linear(b.custom(SADDLE_COL, [("A", A, "RGBA")], F3, "DragonSaddle")), "", MP.MP_BASE_COLOR)
    to(b.custom(SADDLE_ROUGH, [("A", A, "RGBA")], F1, "DragonSaddleRough"), "", MP.MP_ROUGHNESS)
    to(b.custom(SADDLE_METAL, [("A", A, "RGBA")], F1, "DragonSaddleMetal"), "", MP.MP_METALLIC)
    to(N, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)


def build_instances():
    """MI_ID_<Part>_<Skin> with every parameter of skins.PARAMS set from that skin; MI_ID_Saddle without overrides"""
    made = [(names.mi(p, s["id"]), p, s) for p in names.PARTS for s in SK.SKINS] + [(names.mi("Saddle"), "Saddle", None)]
    for path, part, s in made:
        if EAL.does_asset_exist(path) and not EAL.delete_asset(path): fail("cannot delete " + path)
        d, n = path.rsplit("/", 1)
        inst = AT.create_asset(n, d, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(inst, unreal.load_asset(names.MASTER[part]))
        for pn, key in (SK.PARAMS.get(part, {}).items() if s else []):
            v = s[key]
            if part == "Eye": pn = "EyeColor"
            if isinstance(v, tuple):
                MEL.set_material_instance_vector_parameter_value(inst, pn, unreal.LinearColor(v[0], v[1], v[2], 1.0))
            else:
                MEL.set_material_instance_scalar_parameter_value(inst, pn, float(v))
        EAL.save_loaded_asset(inst)


# ---------------------------------------------------------------------------------------------------------------- meshes
def delete_meshes():
    for p in (names.SK_SADDLE, names.SK_DRAGON, names.PHYSICS, names.SKELETON, names.MESH_USE):
        if EAL.does_asset_exist(p) and not EAL.delete_asset(p): fail("cannot delete " + p)


def skeletal_ui(skeleton):
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_as_skeletal", True), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH),
                 ("skeleton", skeleton), ("create_physics_asset", skeleton is None), ("import_animations", False), ("import_materials", False),
                 ("import_textures", False), ("automated_import_should_detect_type", False)):
        ui.set_editor_property(k, v)
    sd = ui.skeletal_mesh_import_data
    sd.set_editor_property("import_morph_targets", False)
    sd.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return ui


def map_slots(mesh, mapping):
    mats = mesh.get_editor_property("materials"); seen = []
    for i in range(len(mats)):
        sm = mats[i]                       # a copy of the struct: written back below
        slot = str(sm.get_editor_property("material_slot_name")); seen.append(slot)
        if slot not in mapping: fail("unexpected slot %s (have %s)" % (slot, list(mapping)))
        sm.set_editor_property("material_interface", unreal.load_asset(mapping[slot])); mats[i] = sm
    mesh.set_editor_property("materials", mats)
    if sorted(seen) != sorted(mapping): fail("slots %s, want %s" % (seen, list(mapping)))


def import_meshes():
    d, n = names.SK_DRAGON.rsplit("/", 1)
    AT.import_asset_tasks([task(os.path.join(OUT, "dragon.fbx"), d, n, skeletal_ui(None))])
    mesh = unreal.load_asset(names.SK_DRAGON)
    if not mesh: fail("dragon mesh not imported")
    for p in (names.SKELETON, names.PHYSICS):
        if not EAL.does_asset_exist(p): fail("missing " + p)
    map_slots(mesh, {slot: names.mi(part, SK.DEFAULT) for slot, part in names.DRAGON_SLOTS.items()})
    EAL.save_loaded_asset(mesh); EAL.save_loaded_asset(unreal.load_asset(names.SKELETON)); EAL.save_loaded_asset(unreal.load_asset(names.PHYSICS))
    d, n = names.SK_SADDLE.rsplit("/", 1)
    AT.import_asset_tasks([task(os.path.join(OUT, "saddle.fbx"), d, n, skeletal_ui(unreal.load_asset(names.SKELETON)))])
    saddle = unreal.load_asset(names.SK_SADDLE)
    if not saddle: fail("saddle not imported")
    map_slots(saddle, {s: names.mi("Saddle") for s in names.SADDLE_SLOTS})
    saddle.set_editor_property("physics_asset", None); EAL.save_loaded_asset(saddle)


def import_use_box():
    """the invisible box at the left shoulder the game's use key finds (unchanged since stage 0)"""
    d, name = names.MESH_USE.rsplit("/", 1)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_materials", False); o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False)
    sd = o.static_mesh_import_data
    sd.set_editor_property("combine_meshes", True); sd.set_editor_property("auto_generate_collision", False)
    sd.set_editor_property("generate_lightmap_u_vs", False)
    AT.import_asset_tasks([task(os.path.join(OUT, name + ".fbx"), d, name, o)])
    use = unreal.load_asset(names.MESH_USE)
    if not use: fail("use box not imported")
    use.set_material(0, unreal.load_asset(names.mi("Saddle")))
    ESM = unreal.EditorStaticMeshLibrary
    ESM.remove_collisions(use); ESM.add_simple_collisions(use, unreal.ScriptingCollisionShapeType.BOX)
    bs = use.get_editor_property("body_setup"); bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    use.set_editor_property("body_setup", bs); EAL.save_loaded_asset(use)
    ub = use.get_bounding_box()
    got = ((ub.min.x, ub.max.x), (ub.min.y, ub.max.y), (ub.min.z, ub.max.z))
    want = tuple(((c - z / 2.0) * 100.0, (c + z / 2.0) * 100.0) for c, z in zip(*S.USE_BOX))
    for axis, g, w in zip("xyz", got, want):
        if abs(g[0] - w[0]) > 1.0 or abs(g[1] - w[1]) > 1.0: fail("use box bounds %s %s, want %s" % (axis, g, w))
    if ESM.get_simple_collision_count(use) != 1: fail("use box collision shapes")


# ---------------------------------------------------------------------------------------------------------------- fire (stage 4)
def import_fire():
    """Copied from Ragnarok (scripts/import_mesh.py, 2026-12-28): the fire patch's pool (additive, unlit, scripts/pool.hlsl draws the
    flames) and the burn mark (T_ID_Scorch on a deferred decal). Sources: tools/blender/id_pool.py, tools/id_scorch.py."""
    P = unreal.MaterialProperty; d = names.MESH_POOL.rsplit("/", 1)[0]; src = os.path.join(OUT, "fire")
    o = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False).items(): o.set_editor_property(k, v)
    sd = o.static_mesh_import_data
    sd.set_editor_property("auto_generate_collision", False); sd.set_editor_property("generate_lightmap_u_vs", False)
    sd.set_editor_property("combine_meshes", True); sd.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS)
    pool_name = names.MESH_POOL.rsplit("/", 1)[1]; scorch = names.SCORCH_TEX.rsplit("/", 1)[1]
    AT.import_asset_tasks([task(os.path.join(src, pool_name + ".fbx"), d, pool_name, o), task(os.path.join(src, scorch + ".png"), d, scorch)])
    pool = unreal.load_asset(names.MESH_POOL)
    if not pool: fail("pool not imported")
    b = pool.get_bounding_box()
    if not (b.max.z < 70 and b.min.x <= -79 and b.max.x >= 79): fail("pool bounds %s" % b)
    m = AT.create_asset(names.MAT_POOL.rsplit("/", 1)[1], d, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    shader = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -300, 0)
    with open(os.path.join(W, "scripts", "pool.hlsl")) as f: shader.set_editor_property("code", f.read())
    pins = []
    for name in ("UV", "ClockSec", "EyeDir"):
        pin = unreal.CustomInput(); pin.set_editor_property("input_name", name); pins.append(pin)
    shader.set_editor_property("inputs", pins)
    shader.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for name, cls in (("UV", unreal.MaterialExpressionTextureCoordinate), ("ClockSec", unreal.MaterialExpressionTime),
                      ("EyeDir", unreal.MaterialExpressionCameraVectorWS)):
        node = MEL.create_material_expression(m, cls, -600, 0)
        if not MEL.connect_material_expressions(node, "", shader, name): fail("pool material " + name)
    if not MEL.connect_material_property(shader, "", P.MP_EMISSIVE_COLOR): fail("pool emissive")
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    pool.set_material(0, m); EAL.save_loaded_asset(pool)
    tex = unreal.load_asset(names.SCORCH_TEX)
    if not tex: fail("scorch texture not imported")
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD); EAL.save_loaded_asset(tex, only_if_is_dirty=False)
    m = AT.create_asset(names.SCORCH_MAT.rsplit("/", 1)[1], d, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("decal_blend_mode", unreal.DecalBlendMode.DBM_TRANSLUCENT)
    smp = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
    smp.set_editor_property("texture", tex)
    if not (MEL.connect_material_property(smp, "RGB", P.MP_BASE_COLOR) and MEL.connect_material_property(smp, "A", P.MP_OPACITY)): fail("scorch material")
    rough = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 300); rough.set_editor_property("r", 0.95)
    MEL.connect_material_property(rough, "", P.MP_ROUGHNESS)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)


# ---------------------------------------------------------------------------------------------------------------- sounds (stage 7)
def import_sounds():
    """tools/sound/id_sounds.py's waves as SoundWaves (wind and fire loop), the game's SFX class (kit stand-in made when missing, as
    WhistleWhip does; never packed), our attenuation (3D, a large creature: heard far)"""
    d = names.SOUNDS
    if not EAL.does_asset_exist(names.SOUND_CLASS_SFX):
        sp, sn = names.SOUND_CLASS_SFX.rsplit("/", 1)
        EAL.save_loaded_asset(AT.create_asset(sn, sp, unreal.SoundClass, unreal.SoundClassFactory()))
    sfx = unreal.load_asset(names.SOUND_CLASS_SFX)
    an = names.SA.rsplit("/", 1)[1]
    att = unreal.load_asset(names.SA) if EAL.does_asset_exist(names.SA) else AT.create_asset(an, d, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    st = att.get_editor_property("attenuation")
    st.set_editor_property("attenuate", True); st.set_editor_property("spatialize", True)
    st.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
    st.set_editor_property("attenuation_shape_extents", unreal.Vector(800.0, 0.0, 0.0))
    st.set_editor_property("falloff_distance", 9000.0)
    st.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
    att.set_editor_property("attenuation", st); EAL.save_loaded_asset(att)
    src = os.path.join(OUT, "sounds")
    AT.import_asset_tasks([task(os.path.join(src, n + ".wav"), d, names.sw(n).rsplit("/", 1)[1]) for n in names.SOUND_NAMES])
    for n in names.SOUND_NAMES:
        w = unreal.load_asset(names.sw(n))
        if not isinstance(w, unreal.SoundWave): fail("sound %s not imported" % n)
        w.set_editor_property("sound_class_object", sfx); w.set_editor_property("looping", n in names.LOOPING)
        w.set_editor_property("attenuation_settings", att); EAL.save_loaded_asset(w)
        unreal.log_warning("EDTEST sound %s %.2f s" % (n, w.get_editor_property("duration")))


# ---------------------------------------------------------------------------------------------------------------- read back
def bones_of(mesh):
    comp = unreal.SkeletalMeshComponent(); comp.set_skeletal_mesh(mesh)
    return comp, [str(comp.get_bone_name(i)) for i in range(comp.get_num_bones())]


def read_back():
    mesh = unreal.load_asset(names.SK_DRAGON); saddle = unreal.load_asset(names.SK_SADDLE); sk = unreal.load_asset(names.SKELETON)
    if mesh.get_editor_property("skeleton") != sk or saddle.get_editor_property("skeleton") != sk: fail("meshes not on " + names.SKELETON)
    comp, bones = bones_of(mesh)
    if len(bones) != BONES or bones[0] != "root" or bones.count("root") != 1: fail("bones %d, first %s" % (len(bones), bones[:2]))
    pa = unreal.load_asset(names.PHYSICS)
    if mesh.get_editor_property("physics_asset") != pa: fail("mesh does not use " + names.PHYSICS)
    tags = unreal.AssetRegistryHelpers.get_asset_registry().get_asset_by_object_path(pa.get_path_name())
    bodies = int(tags.get_tag_value("Bodies") or 0)
    if bodies < 5: fail("physics asset has %d bodies (it blocks Jodi)" % bodies)
    # size in cm against the rig: length head tip to tail tip (plus horns), span of the spread wings, standing on the ground
    bb = mesh.get_bounds(); o, e = bb.origin, bb.box_extent; length, span, _ = S.size()
    lx, ly, z0 = 2 * e.x / 100.0, 2 * e.y / 100.0, (o.z - e.z) / 100.0
    unreal.log_warning("EDTEST dragon bounds x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f cm" % (o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
    if not (length - 0.2 <= lx <= length + 1.0): fail("length %.2f m, rig %.2f" % (lx, length))
    if abs(ly - span) > 0.6: fail("span %.2f m, rig %.2f" % (ly, span))
    if abs(z0) > 0.08: fail("lowest point %.2f m (feet on the ground)" % z0)
    for m_, slots in ((mesh, {s: names.mi(p, SK.DEFAULT) for s, p in names.DRAGON_SLOTS.items()}), (saddle, {s: names.mi("Saddle") for s in names.SADDLE_SLOTS})):
        got = {str(s.get_editor_property("material_slot_name")): s.get_editor_property("material_interface").get_path_name().split(".")[0]
               for s in m_.get_editor_property("materials")}
        if got != slots: fail("slots %s, want %s" % (got, slots))
    for p in names.PARTS:
        for s in SK.SKINS:
            inst = unreal.load_asset(names.mi(p, s["id"]))
            if not inst: fail("missing " + names.mi(p, s["id"]))
            for pn, key in SK.PARAMS[p].items():
                v = s[key]; pn_ = "EyeColor" if p == "Eye" else pn
                if isinstance(v, tuple):
                    c = MEL.get_material_instance_vector_parameter_value(inst, pn_)
                    if max(abs(c.r - v[0]), abs(c.g - v[1]), abs(c.b - v[2])) > 1e-4: fail("%s %s = %s, want %s" % (names.mi(p, s["id"]), pn_, c, v))
                elif abs(MEL.get_material_instance_scalar_parameter_value(inst, pn_) - v) > 1e-4:
                    fail("%s %s" % (names.mi(p, s["id"]), pn_))
    for part, tparams in (("Skin", ("MaskA", "MaskB", "Normal")), ("Horn", ("MaskA", "Normal")), ("Membrane", ("MaskA", "Normal")),
                          ("Eye", ("Eye",))):
        inst = unreal.load_asset(names.mi(part, SK.DEFAULT))
        for t in tparams:
            if not MEL.get_material_instance_texture_parameter_value(inst, t): fail("%s texture %s" % (part, t))
    mm = unreal.load_asset(names.MASTER["Membrane"])
    if mm.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE: fail("membrane shading model")
    unreal.log_warning("EDTEST read-back ok: %d bones, %d bodies, %.2f x %.2f m, %d instances" % (len(bones), bodies, lx, ly, len(names.PARTS) * len(SK.SKINS) + 1))


delete_meshes()
import_textures(); build_skin(); build_horn(); build_membrane(); build_eye(); build_saddle(); build_instances()
import_meshes(); import_use_box(); import_fire(); import_sounds(); read_back()
unreal.log_warning("EDTEST PASS")
