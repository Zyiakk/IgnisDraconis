"""Names shared by the IgnisDraconis build: kit paths, assets, build folders."""
import os

MOD = "IgnisDraconis"
ROOT = "/Game/Mod/" + MOD
DRAGON = ROOT + "/BP_ID_Dragon"
DRAGON_CLASS = DRAGON + ".BP_ID_Dragon_C"
USE = ROOT + "/BP_ID_DragonUse"
CALLER = ROOT + "/BP_ID_Caller"
CALLER_CLASS = CALLER + ".BP_ID_Caller_C"
SG = ROOT + "/SG_ID"
SG_CLASS = SG + ".SG_ID_C"
SAVE_SLOT = "IgnisDraconis"
MESH = ROOT + "/Mesh"
MESH_USE = MESH + "/SM_ID_UseBox"
SK_DRAGON = MESH + "/SK_ID_Dragon"
SKELETON = SK_DRAGON + "_Skeleton"            # made by the FBX import (a new skeleton), named after the mesh
PHYSICS = SK_DRAGON + "_PhysicsAsset"
SK_SADDLE = MESH + "/SK_ID_Saddle"            # imported onto SKELETON
TEX = ROOT + "/Textures"
MATS = ROOT + "/Materials"
# texture asset -> (file in build/ignisdraconis/tex, kind): the masks of tools/blender/id_bake.py (layout in skins.py)
TEXTURES = {"T_ID_SkinA": ("skin_a.png", "mask"), "T_ID_SkinB": ("skin_b.png", "mask"), "T_ID_Skin_N": ("skin_n.png", "normal"),
            "T_ID_HornA": ("horn_a.png", "mask"), "T_ID_Horn_N": ("horn_n.png", "normal"),
            "T_ID_MembraneA": ("membrane_a.png", "mask"), "T_ID_Membrane_N": ("membrane_n.png", "normal"),
            "T_ID_Eye": ("eye.png", "mask"), "T_ID_SaddleA": ("saddle_a.png", "mask"), "T_ID_Saddle_N": ("saddle_n.png", "normal")}
PARTS = ("Skin", "Horn", "Membrane", "Eye")    # per-skin materials; the saddle has one for every skin
MASTER = {p: "%s/M_ID_%s" % (MATS, p) for p in PARTS + ("Saddle",)}
SKIN_IDS = ("ember", "bronze", "ash", "midnight")   # = skins.SKINS order; the AltUI choice index


def mi(part, skin=None):
    return "%s/MI_ID_%s" % (MATS, part) + ("_" + skin.capitalize() if skin else "")


# material slot of the FBX (tools/blender/id_model.py) -> part; slot order of SK_ID_Dragon as imported
DRAGON_SLOTS = {"Scale": "Skin", "Horn": "Horn", "Membrane": "Membrane", "Eye": "Eye"}
SADDLE_SLOTS = ("Leather", "Bronze")
TABLES = ["AltUI_Entries", "AltUI_Fields", "AltUI_Vehicles"]
# stage 2: the dragon's sequences (anims.SEQS), blend space, anim blueprint, montages; Jodi's riding sequences (riding.SEQS) and montages
ANIM = ROOT + "/Anim"
JODI_ANIM = ANIM + "/Jodi"
BLENDSPACE = ANIM + "/BS_ID_Ground"
ABP = ANIM + "/ABP_ID_Dragon"
ABP_CLASS = ABP + ".ABP_ID_Dragon_C"
VAR_SPEED, VAR_OVERLAY = "Speed", "BreatheAlpha"
AIR_BLENDSPACE = ANIM + "/BS_ID_Air"                 # stage 3: the air loops over AirPose, blended in by Air (0 ground .. 1 air)
VAR_AIRPOSE, VAR_AIR = "AirPose", "Air"


def seq(name): return ANIM + "/" + name
def jodi_seq(name): return JODI_ANIM + "/" + name


def obj(path): return "%s.%s" % (path, path.rsplit("/", 1)[1])
def cls(path): return obj(path) + "_C"


# stage 4: the fire, copied from Ragnarok (assets/gen/id_fire.py): its classes, the patch's pool mesh and material, the burn mark
FIRE = ROOT + "/Fire/BP_ID_Fire"
BURN = ROOT + "/Fire/ID_Burn"
PATCH = ROOT + "/Fire/ID_FirePatch"
MESH_POOL = ROOT + "/Fire/SM_ID_Pool"
MAT_POOL = ROOT + "/Fire/M_ID_Pool"
SCORCH_TEX = ROOT + "/Fire/T_ID_Scorch"
SCORCH_MAT = ROOT + "/Fire/M_ID_Scorch"
# stage 7: the own sounds (tools/sound/id_sounds.py), their attenuation, the game's SFX class (the volume slider; by path, never packed)
SOUNDS = ROOT + "/Sounds"
SOUND_NAMES = ("roar", "snort", "step", "flap", "wind", "fire", "snap", "swish")
LOOPING = ("wind", "fire")
def sw(name): return SOUNDS + "/SW_ID_" + name.capitalize()
SA = SOUNDS + "/SA_ID"
SOUND_CLASS_SFX = "/Game/Project/Sounds/SoundClass_SFX"


def build_dir(w): return os.path.join(w, "build", "ignisdraconis")


def pak_assets():
    """Every asset the pak holds, relative to ROOT without extension (build.sh checks the pak list, verify_cooked.py the cooked pak)."""
    rel = lambda p: p[len(ROOT) + 1:]
    from ignisdraconis import anims as A, riding as RD
    mats = list(MASTER.values()) + [mi(p, s) for p in PARTS for s in SKIN_IDS] + [mi("Saddle")]
    anim = ([seq(n) for n in A.SEQS] + [seq(n) for n in A.MONTAGES] + [seq(A.KNEEL_MONTAGE), seq(A.TAKEOFF_MONTAGE), seq(A.LAND_MONTAGE), *[seq(m) for m in A.MELEE_MONTAGES], BLENDSPACE, AIR_BLENDSPACE, ABP, ANIM + "/ABP_ID_Post"]
            + [jodi_seq(n) for n in RD.SEQS] + [jodi_seq(n) for n in RD.MONTAGES])
    fire = [FIRE, BURN, PATCH, MESH_POOL, MAT_POOL, SCORCH_TEX, SCORCH_MAT, ROOT + "/W_ID_Ember", SA] + [sw(n) for n in SOUND_NAMES]
    return ([rel(p) for p in (DRAGON, USE, CALLER, SG, MESH_USE, SK_DRAGON, SKELETON, PHYSICS, SK_SADDLE)] + [rel(p) for p in fire] + [rel(p) for p in anim]
            + [rel(p) for p in mats] + ["Textures/" + t for t in TEXTURES] + TABLES + ["TKA_BlueprintLoader", "TKA_Mod_Table"])
