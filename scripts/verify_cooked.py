#!/usr/bin/env python3
"""What VERIFY OK does not see, read from the cooked pak:
- files: exactly the assets of names.pak_assets() at their paths below /Game/Mod/IgnisDraconis, each as .uasset + .uexp (plus an
  optional .ubulk), nothing else; no kit stand-in;
- parents: the cooked class exports' super class (export table SuperIndex): BP_ID_DragonUse_C derives from the game's
  /Game/Project/Classes/Items/ItemComponent.ItemComponent_C, BP_ID_Dragon_C from Character, BP_ID_Caller_C from Actor, SG_ID_C from SaveGame;
- tables: the loader row names BP_ID_Caller_C (a class not built before the table cooks as null without an error), the mod table
  uses the game's DLC_Struct, the AltUI tables use AltUI's row structs, AltUI_Fields has ui.py's row names and the entry row's
  Actor is the caller class (the cell values are compared with ui.py in the kit test, scripts/test_ui_kit.py);
- imports: the caller imports BPI_AltUIMod, the dragon class and the save game; the dragon imports the use component and both meshes;
  the placeholder mesh uses both materials;
- compiled code (AltUI's bpdump, Kismet bytecode per function): every function the generators define (id_bp_*.py) is in the
  cooked class with a body, and each function and the event graph (ExecuteUbergraph_* and its event stubs) holds the calls, the
  variable writes and the string literals of CODE below, in that function (a missing one means BPGen dropped a node);
- nothing named Gamepad or Possess among the compiled calls, the class names or the name tables.
Not proven: the order of the statements and the branch a call sits on (only that it is in the function), values of pin defaults
other than the strings listed. Usage: verify_cooked.py <IgnisDraconis.pak> (needs ALTUI_DEV)"""
import json, os, subprocess, sys, tempfile
S = os.path.join(os.environ["ALTUI_DEV"], "scripts"); sys.path.insert(0, S)
from uasset_props import read_summary, dump, clsname
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen"), os.path.join(os.environ["ALTUI_DEV"], "assets", "gen")]
import modui as MU
import id_bp_use, id_bp_dragon, id_bp_caller
from ignisdraconis import names as N, ui as UI

# per asset (relative to the mod folder): the files UE writes for a cooked asset. .uasset = package summary, names, imports,
# exports; .uexp = the export data (always split off by the cook); .ubulk = bulk data stored apart (large mesh / texture data).
REQUIRED_EXT, OPTIONAL_EXT = (".uasset", ".uexp"), (".ubulk",)
FILES = set(N.pak_assets())
STUBS = {"BlueprintToLoad_Struct", "BlueprintLoader", "DLC_Struct", "ItemComponent", "Jodi", "TKA_Controller", "Character_Player_Base",
         "BPI_AltUIMod", "S_AltUIModEntry", "S_AltUIModField"}
# cooked class -> (package of the parent class, parent class name)
PARENTS = {"BP_ID_DragonUse": ("/Game/Project/Classes/Items/ItemComponent", "ItemComponent_C"), "BP_ID_Dragon": ("/Script/Engine", "Character"),
           "BP_ID_Caller": ("/Script/Engine", "Actor"), "SG_ID": ("/Script/Engine", "SaveGame")}
UBER = "ExecuteUbergraph_"
# what each compiled function must hold: c = calls (engine functions and own functions), w = variables written (own, on another
# object, or an output), s = string literals. Every function a generator defines needs an entry (checked); the event stubs call
# the event graph.
STUB = {"c": {"<uber>"}}
CODE = {
    "BP_ID_DragonUse": {"Use Item": {"w": {"Requested", "Who"}}},
    "BP_ID_Dragon": {
        "Board": {"c": {"StopMovementImmediately", "DisableMovement", "SetIgnoreMoveInput", "SetActorEnableCollision", "K2_AttachToComponent",
                        "K2_SetActorRelativeTransform", "InvertTransform", "SetControlRotation", "SetViewTargetWithBlend", "Montage_Play",
                        "GetAnimInstance", "Fit Rider", "DisableInput"},
                  "w": {"Driver", "SavedYaw", "bUseControllerRotationYaw", "Mounted", "Grace", "ExitHeld", "Phase", "PhaseT"}, "s": {"spine_03"}},
        "Fit Rider": {"c": {"IsValid", "FClamp", "SetRelativeScale3D"}, "w": {"Fit"}, "r": {"RelativeScale3D"}},
        "Start TakeOff": {"c": {"StopMovementImmediately", "Montage_Play"}, "w": {"WantTurn", "Fly", "FlyT", "Moved", "FSpeed"}},
        "Start Land": {"c": {"Montage_Play"}, "w": {"Fly", "FlyT", "Moved", "FPitchT", "BankT"}},
        "Go Far": {"c": {"StopMovementImmediately", "DisableMovement", "SetActorHiddenInGame", "SetActorEnableCollision",
                         "K2_SetRelativeLocationAndRotation", "K2_DestroyActor"}, "w": {"Parked", "Fly", "Auto", "AirA", "FSpeed"}},
        "Flight Tick": {"c": {"LineTraceSingle", "GetControlRotation", "IsInputKeyDown", "FInterpTo_Constant", "K2_SetActorRotation",
                              "SetMovementMode", "DegAtan2", "GetForwardVector", "Go Far", "Start Land"},
                        "w": {"FlyT", "FSpeed", "FPitchT", "BankT", "AirPoseT", "Velocity", "Fly", "Moved", "Auto"}, "r": {"FlyCam"}},
        "Flight Look": {"c": {"FInterpTo", "GetAnimInstance", "K2_SetRelativeLocationAndRotation", "GreaterGreater_VectorRotator",
                              "SetVolumeMultiplier", "SetPitchMultiplier"},
                        "w": {"AirA", "AirPoseV", "FPitch", "Bank", N.VAR_AIR, N.VAR_AIRPOSE}},
        "Fly In": {"c": {"LineTraceSingle", "K2_SetActorLocationAndRotation", "SetActorHiddenInGame", "SetMovementMode", "SpawnSoundAttached"},
                   "w": {"Parked", "Fly", "FSpeed", "Auto", "AutoLoc"}},
        "Seat Escort": {"c": {"Fit Rider", "DisableMovement", "K2_AttachToComponent", "K2_SetActorRelativeTransform", "Montage_Play"},
                        "w": {"Pilot", "PilotIn", "EscState", "EscStage"}, "s": {"spine_03"}},
        "Unseat Escort": {"c": {"K2_DetachFromActor", "K2_SetActorLocationAndRotation", "SetMovementMode", "Montage_Stop"}, "w": {"PilotIn"}},
        "Escort Step": {"c": {"GreaterGreater_VectorRotator", "FInterpTo", "Start TakeOff", "Seat Escort", "Unseat Escort"},
                        "w": {"FollowTV", "FollowLast", "FollowYaw", "FollowGoal", "TargetDown", "FollowSpeed", "Auto", "EscState"}},
        "AltUI Vehicle Summon": {"c": {"GetActorOfClass", "SetCollisionEnabled", "Fit Rider", "Fly In"},
                                 "w": {"Escort", "Pilot", "DamageOn", "LookSkin", "CmdLoc", "EscStage", "EscState"}},
        "AltUI Vehicle State": {"r": {"EscState"}},
        "Life Tick": {"c": {"GetAllActorsOfClass", "GetSocketLocation", "Get Wounded"}, "w": {"Biters", "Life", "SinceHurt"}},
        "Get Wounded": {"c": {"Leave Seat", "Start TakeOff", "Flames Off", "SpawnSoundAttached"}, "w": {"WoundLeft", "Life", "Auto", "Melee"}},
        "Guard Tick": {"c": {"GetAllActorsOfClass", "NormalizeAxis", "K2_SetActorRotation", "GetSocketLocation"},
                       "w": {"GBest", "GTarget", "GuardMelee", "GuardFire", "GuardAim", "WantTurn"}},
        "Fire Manager": {"c": {"IsValid", "GetActorOfClass"}, "w": {"FireActor"}},
        "In Cone": {"c": {"Dot_VectorVector", "Sqrt"}},
        "Breathe Fire": {"c": {"GetSocketLocation", "GetControlRotation", "K2_SetWorldLocationAndRotation", "GetAllActorsOfClass", "LineTraceSingle",
                         "Got Hurt", "Ignite", "Place Patch", "Flames On", "Flames Off", "In Cone", "Fire Manager"},
                   "w": {"BeamFrom", "BeamDir", "BeamEnd", "BeamFire", "Blocked"}, "s": {"jaw"}},
        "Flames On": {"c": {"SpawnSystemAttached", "SpawnSoundAttached", "LoadAsset_Blocking", "Activate", "Deactivate", "SetVisibility",
                            "SetAllowScalability"}, "r": {"BeamRange"}},
        "Flames Off": {"c": {"Deactivate", "FadeOut", "SetVisibility"}, "w": {"Breathing"}},
        "Melee Start": {"c": {"GetAllActorsOfClass", "NormalizeAxis", "Montage_Play", "StopMovementImmediately"},
                        "w": {"Best", "Choice", "Melee", "MeleeT", "MeleeHit"}},
        "Strike": {"c": {"GetAllActorsOfClass", "GetSocketLocation", "Got Hurt", "LaunchCharacter"}},
        "Combat Tick": {"c": {"IsInputKeyDown", "Breathe Fire", "Flames Off", "Melee Start", "Strike", "Show Ember", "FInterpTo"},
                        "w": {"Breathing", "Ember", "EmberIdle", "BreathAcc", "FireLook", "RmbHeld", "MeleeT", "MeleeHit", "Melee"}},
        "Show Ember": {"c": {"Create", "AddToViewport", "RemoveFromParent", "Set Ember"}, "w": {"EmberHud", "HudShown"}},
        "Leave Seat": {"c": {"IsValid", "K2_GetComponentToWorld", "K2_DetachFromActor", "K2_SetActorLocationAndRotation", "SetActorEnableCollision", "SetMovementMode",
                             "SetIgnoreMoveInput", "SetViewTargetWithBlend", "Montage_Stop", "Montage_JumpToSection"},
                       "w": {"bUseControllerRotationYaw", "Mounted", "Grace", "Phase"}, "s": {"Up"}},
        "Helm": {"c": {"AddControllerYawInput", "AddControllerPitchInput", "GetControlRotation", "ClampAngle", "SetControlRotation",
                       "K2_SetWorldRotation", "FInterpTo", "GetViewTarget", "SetViewTargetWithBlend"},
                 "w": {"TargetArmLength"}, "r": {"Input Look Values", "View Sensitivity", "CamScale"}},
        "Do Command": {"c": {"K2_SetActorLocationAndRotation", "SetActorHiddenInGame", "SetActorEnableCollision", "StopMovementImmediately",
                             "SetMovementMode", "Fit Rider", "Fly In", "Start TakeOff", "Go Far"},
                       "w": {"Cmd", "Parked", "Fly", "Auto"},
                       "r": {"CmdLoc", "CmdYaw"}},
        "Apply Look": {"c": {"SetMaterialByName", "SetVisibility", "EqualEqual_IntInt"}, "w": {"AppliedSkin", "AppliedSaddle"},
                       "r": {"LookSkin", "LookSaddle"}},
        "Ride Input": {"c": {"IsInputKeyDown", "GetControlRotation", "DegAtan2", "NormalizeAxis", "K2_SetActorRotation", "LineTraceSingle",
                             "TransformLocation", "AddMovementInput", "DegCos", "GetVelocity"},
                       "w": {"MaxWalkSpeed", "WantTurn"}},
        "Anim Tick": {"c": {"GetAnimInstance", "GetVelocity", "Montage_Play", "Montage_Stop"}, "w": {N.VAR_SPEED, "TurnDir"}},
        "Phase Tick": {"c": {"Montage_JumpToSection", "Montage_Play", "Leave Seat"}, "w": {"PhaseT", "Phase"}, "s": {"Up"}},
        "Start Dismount": {"c": {"Montage_Play"}, "w": {"WantTurn", "Phase", "PhaseT"}},
        "Body Tick": {"c": {"GetSocketLocation", "GetSocketRotation", "LineTraceSingle", "FInterpTo", "GetPostProcessInstance",
                            "LessLess_VectorRotator", "ClampAngle"},
                      "w": {"PostDrop", "PostNeck", "PostTail", "Pelvis", "NeckRot", "HeadRot", "TailRot", "EffHL", "EffHR", "EffFL", "EffFR"}},
        UBER: {"c": {"SetCollisionProfileName", "DisableMovement", "SetActorHiddenInGame", "SetActorEnableCollision", "FMax", "Do Command", "Board", "Helm",
                     "Leave Seat", "IsInputKeyDown", "SetMasterPoseComponent", "Apply Look", "NotEqual_IntInt", "Phase Tick", "Ride Input",
                     "Anim Tick", "Start Dismount", "Body Tick", "Flight Tick", "Flight Look", "Start TakeOff", "Combat Tick",
                     "Life Tick", "Guard Tick", "Escort Step", "Unseat Escort", "Seat Escort"},
               "w": {"Grace", "Requested", "ExitHeld", "WantTurn"}, "s": {"OverlapItem"}},
        "ReceiveBeginPlay": STUB, "ReceiveTick": STUB, "ReceiveEndPlay": STUB,
    },
    "BP_ID_Caller": {
        "Load Settings": {"c": {"DoesSaveGameExist", "LoadGameFromSlot", "FClamp"}, "w": {"CallKey", "CamDist", "Skin", "Saddle"}, "s": {N.SAVE_SLOT}},
        "Save Settings": {"c": {"CreateSaveGameObject", "SaveGameToSlot"}, "w": {"CallKey", "CamDist", "Skin", "Saddle"}, "s": {N.SAVE_SLOT}},
        "Save Soon": {"c": {"K2_SetTimer"}, "w": {"SaveDue"}, "s": {"Save Now"}},
        "Show Hint": {"c": {"GetTimeSeconds"}, "w": {"Hint", "HintUntil"}},
        "Ensure Dragon": {"c": {"IsValid", "BeginDeferredActorSpawnFromClass", "FinishSpawningActor"}, "w": {"Dragon"}},
        "Find Spot": {"c": {"GetControlRotation", "GetForwardVector", "LineTraceSingle", "BreakHitResult"}, "w": {"Hit", "Loc", "Yaw"}},
        "Call Dragon": {"c": {"Ensure Dragon", "Find Spot", "Show Hint"}, "w": {"CmdLoc", "CmdYaw", "Cmd"}, "s": {UI.HINT_ABOARD, UI.HINT_NO_SPOT}},
        "Send Away": {"c": {"IsValid", "Show Hint"}, "w": {"Cmd"}, "s": {UI.HINT_LAND_FIRST}},
        "Poll Key": {"c": {"IsInputKeyDown", "Key_IsValid", "Call Dragon", "Send Away"}, "w": {"KeyHeld", "KeyFired"}},
        "Mirror": {"c": {"IsValid", "Vector_Distance"}, "w": {"DragonParked", "DragonMounted", "CamScale", "LookSkin", "LookSaddle", "DragonDist",
                                                               "WoundWait", "FlyCam"}, "r": {"Parked", "Mounted", "WoundSec"}},
        "Cam Zoom": {"c": {"GetInputAnalogKeyState", "MultiplyMultiply_FloatFloat", "FClamp", "Save Soon"}, "w": {"CamDist"},
                     "r": {"bShowMouseCursor", "Mounted"}},
        "Status Text": {"c": {"Conv_IntToString", "Concat_StrStr", "SelectString", "GetTimeSeconds"}, "w": {"Out"}},
        MU.GET_VALUE: {"c": {"EqualEqual_NameName", "SelectFloat"}, "w": {"Value"}},
        MU.GET_COLOR: {"w": {"Color"}},
        MU.GET_TEXT: {"c": {"Status Text"}, "w": {"Text"}},
        MU.GET_KEY: {"w": {"Pressed"}},
        MU.GET_GREYED: {"w": {"Greyed"}},
        UBER: {"c": {"Load Settings", "Poll Key", "Cam Zoom", "Mirror", "Save Settings", "Save Soon", "Call Dragon", "Send Away", "FClamp", "EqualEqual_NameName",
                     "Round"},
               "w": {"SaveDue", "WoundSec", "CallKey", "KeyHeld", "KeyFired", "Skin", "Saddle", "FlyCam"}},
        "ReceiveBeginPlay": STUB, "ReceiveTick": STUB, "ReceiveEndPlay": STUB, "Save Now": STUB, MU.ON_CHANGED: STUB, MU.ON_KEY: STUB,
    },
}
GENERATED = {"BP_ID_DragonUse": id_bp_use.use_class(), "BP_ID_Dragon": id_bp_dragon.dragon_bp(), "BP_ID_Caller": id_bp_caller.caller_bp()}
TRIVIAL = {"Return", "EndOfScript", "Jump", "Nothing"}
FORBIDDEN = ("Gamepad", "Possess")
ALLOWED_NAMES = {"AutoPossessAI", "AutoPossessPlayer", "EAutoPossessAI", "EAutoPossessAI::Disabled", "EAutoReceiveInput",
                 "EAutoReceiveInput::Disabled"}
BPDUMP = os.path.join(os.environ["ALTUI_DEV"], "tools", "bpdump", "bin", "Release", "net10.0", "bpdump")
errs = []


def imp_names(path): return {i[3] for i in read_summary(path)[2]}


def walk(o):
    """Every dict inside a bpdump statement list (expressions nest)."""
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)


def facts(stmts):
    """(calls, writes, reads, strings) of one compiled function."""
    calls, writes, reads, strs = set(), set(), set(), set()
    for d in walk(stmts):
        for k in ("Function", "FunctionName"):
            if isinstance(d.get(k), str): calls.add(d[k])
        if isinstance(d.get("Variable Name"), str): reads.add(d["Variable Name"])
        if isinstance(d.get("RValuePropertyName"), str): reads.add(d["RValuePropertyName"])
        if d.get("Inst") in ("StringConst", "NameConst") and isinstance(d.get("Value"), str): strs.add(d["Value"])
        if str(d.get("Inst", "")).startswith("Let") and isinstance(d.get("Variable"), dict):
            v = d["Variable"]
            writes.add(v.get("RValuePropertyName") if v.get("Inst") == "Context" else v.get("Variable Name"))
    return calls, writes, reads, strs


def check_code(asset, path, tmp):
    out = os.path.join(tmp, asset + ".json")
    subprocess.run([BPDUMP, path, out], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(out) as fh: code = json.load(fh)
    uber = UBER + asset
    table = {(uber if k == UBER else k): v for k, v in CODE[asset].items()}
    for f in {f["name"] for f in GENERATED[asset]["functions"]} - set(table):
        errs.append("%s: generated function %s has no entry in CODE" % (asset, f))
    for f, want in sorted(table.items()):
        if f not in code: errs.append("%s lacks the compiled function %s" % (asset, f)); continue
        if not [s for s in code[f] if s.get("Inst") not in TRIVIAL]: errs.append("%s.%s has an empty body" % (asset, f)); continue
        calls, writes, reads, strs = facts(code[f])
        for kind, have in (("c", calls), ("w", writes), ("r", reads), ("s", strs)):
            miss = {uber if x == "<uber>" else x for x in want.get(kind, ())} - have
            if miss: errs.append("%s.%s lacks %s %s" % (asset, f, {"c": "calls", "w": "writes of", "r": "reads of", "s": "strings"}[kind], sorted(miss)))
    allcalls = set().union(*(facts(v)[0] for v in code.values())) | set(code)
    bad = sorted(n for n in allcalls if any(x.lower() in n.lower() for x in FORBIDDEN))
    if bad: errs.append("%s compiles %s" % (asset, bad))


with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable, os.path.join(S, "pak11_extract.py"), sys.argv[1], d, "."], check=True, stdout=subprocess.DEVNULL)
    byasset = {}
    for r, _, fs in os.walk(d):
        for f in fs:
            rel, ext = os.path.splitext(os.path.relpath(os.path.join(r, f), d))
            byasset.setdefault(rel.replace(os.sep, "/"), set()).add(ext)
    found = set(byasset)
    if found != FILES: errs.append("pak holds %s" % sorted(found ^ FILES))
    for a, exts in sorted(byasset.items()):
        if not set(REQUIRED_EXT) <= exts or exts - set(REQUIRED_EXT + OPTIONAL_EXT): errs.append("%s has the files %s" % (a, sorted(exts)))
    stub = {a for a in found if a.rsplit("/", 1)[-1] in STUBS}
    if stub: errs.append("kit stand-ins in the pak: %s" % sorted(stub))
    paths = {a: os.path.join(d, a + ".uasset") for a in found}
    p = lambda n: paths[n]
    if not errs:
        for a, (pkg, parent) in PARENTS.items():
            _, _, imps, exps, _ = read_summary(p(a))
            cls = [e for e in exps if e[0] == a + "_C"]
            if len(cls) != 1: errs.append("%s: no single class export %s_C" % (a, a)); continue
            sup = cls[0][2]                     # SuperIndex: an import (class_package, class_name, outer, object_name)
            imp = imps[-sup - 1] if sup < 0 else None
            got = (imps[-imp[2] - 1][3], imp[3]) if imp and imp[2] < 0 else (None, clsname(sup, imps, exps))
            if got != (pkg, parent): errs.append("%s_C derives from %s, want %s" % (a, got, (pkg, parent)))
        rows = dump(p("TKA_BlueprintLoader"))["TKA_BlueprintLoader"]
        if rows["props"].get("RowStruct") != "import:BlueprintToLoad_Struct (UserDefinedStruct)": errs.append("loader table struct %s" % rows["props"])
        row = rows.get("rows", {}).get(N.MOD) or {}
        cls = [v for k, v in row.items() if k.startswith("Actor_Class")]
        if cls != ["import:BP_ID_Caller_C (BlueprintGeneratedClass)"]: errs.append("loader row Actor Class is %s (row %s)" % (cls, row))
        if N.CALLER not in imp_names(p("TKA_BlueprintLoader")): errs.append("loader table does not import " + N.CALLER)
        mt = dump(p("TKA_Mod_Table"))["TKA_Mod_Table"]
        if "/Game/Project/Tables/DLC_Struct" not in imp_names(p("TKA_Mod_Table")) or N.MOD not in mt.get("rows", {}): errs.append("mod table %s" % mt)
        for t, s in ((MU.ENTRIES_TABLE, MU.ENTRY_STRUCT), (MU.FIELDS_TABLE, MU.FIELD_STRUCT)):
            if s not in imp_names(p(t)): errs.append("%s is not on %s" % (t, s))
        got = set(dump(p(MU.FIELDS_TABLE))[MU.FIELDS_TABLE].get("rows", {}))
        if got != set(UI.field_rows()): errs.append("AltUI_Fields rows %s" % sorted(got ^ set(UI.field_rows())))
        # the Actor column is a soft class (S_AltUIModEntry): a soft path in the row, not an import of the package
        er = dump(p(MU.ENTRIES_TABLE))[MU.ENTRIES_TABLE].get("rows", {}).get(UI.ENTRY) or {}
        act = [v for k, v in er.items() if k.startswith("Actor_")]
        if act != [N.CALLER_CLASS]: errs.append("AltUI_Entries row %s Actor is %s, want %s" % (UI.ENTRY, act, N.CALLER_CLASS))
        ci, si = imp_names(p("BP_ID_Caller")), imp_names(p("BP_ID_Dragon"))
        for want, have, who in ((MU.INTERFACE, ci, "caller"), (N.DRAGON, ci, "caller"), (N.SG, ci, "caller"), (N.USE, si, "dragon"),
                                (N.SK_DRAGON, si, "dragon"), (N.SK_SADDLE, si, "dragon"), (N.MESH_USE, si, "dragon")):
            if want not in have: errs.append("%s does not import %s" % (who, want))
        # every skin's instances are named by the dragon (Apply Look); the meshes use the default skin and the saddle's instance;
        # an instance imports its master, a master its textures
        for part in N.PARTS:
            for sid in N.SKIN_IDS:
                if N.mi(part, sid) not in si: errs.append("dragon does not import " + N.mi(part, sid))
        rel = lambda q: os.path.relpath(q, N.ROOT)
        for mesh, mats in ((N.SK_DRAGON, [N.mi(pt, N.SKIN_IDS[0]) for pt in N.PARTS]), (N.SK_SADDLE, [N.mi("Saddle")])):
            for m in mats:
                if m not in imp_names(p(rel(mesh))): errs.append("%s does not use %s" % (mesh, m))
        for part in N.PARTS + ("Saddle",):
            inst = N.mi(part, N.SKIN_IDS[0]) if part != "Saddle" else N.mi("Saddle")
            if N.MASTER[part] not in imp_names(p(rel(inst))): errs.append("%s is not an instance of %s" % (inst, N.MASTER[part]))
        for part, texs in (("Skin", ("T_ID_SkinA", "T_ID_SkinB", "T_ID_Skin_N")), ("Membrane", ("T_ID_MembraneA", "T_ID_Membrane_N"))):
            for t in texs:
                if "%s/%s" % (N.TEX, t) not in imp_names(p(rel(N.MASTER[part]))): errs.append("%s does not use %s" % (N.MASTER[part], t))
        for a in found:
            # the Character's class default AutoPossessAI = Disabled (it rules a possess out) puts these names in the table
            bad = [n for n in read_summary(p(a))[1] if any(x.lower() in n.lower() for x in FORBIDDEN) and n not in ALLOWED_NAMES]
            if bad: errs.append("%s names %s" % (a, bad))
        if not os.path.exists(BPDUMP): errs.append("bpdump missing (%s): cd $ALTUI_DEV/tools/bpdump && dotnet build -c Release" % BPDUMP)
        else:
            for a in CODE: check_code(a, p(a), d)

if errs:
    print("VERIFY COOKED FAILED"); [print("  " + e) for e in errs]; sys.exit(1)
print("VERIFY COOKED OK %d assets, %d functions" % (len(FILES), sum(len(v) for v in CODE.values())))
