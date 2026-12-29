"""Editor test (AltUI edtest.sh, after BPGen): BP_ID_Caller implements BPI_AltUIMod and answers AltUI with its defaults (Get AltUI
Value / Text / Key / Greyed on the class default object against ui.py and settings.SETTINGS), the status line of a caller without
a dragon; the save game's class defaults against settings.SETTINGS; the two AltUI tables on AltUI's row structs (modui) with
exactly ui.py's rows and, cell by cell, every column ui.entry_rows() / ui.field_rows() set (read as the editor exports a column:
text cells by their source string, numbers as numbers, names and the soft class as their string); BP_ID_Dragon's parent class, capsule and movement, its defaults towards
the caller (Parked, Mounted, Cmd = CMD_NONE, CamScale) against the generator's variable defaults."""
import os, re, sys
import unreal
W = os.environ.get("IGNISDRACONIS_DEV") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen"), os.path.join(os.environ["ALTUI_DEV"], "tests", "editor"),
                os.path.join(os.environ["ALTUI_DEV"], "assets", "gen")]
from ignisdraconis import names, settings as ST, ui as UI, dragon as DS
from edtest_lib import report, expect, run
from kit_call import call_pure
import modui as MU
import id_bp_dragon as SH

# (table, row struct, rows as gen_ignisdraconis.py builds them)
TABLES = [(MU.ENTRIES_TABLE, MU.ENTRY_STRUCT, UI.entry_rows(names.CALLER_CLASS)), (MU.FIELDS_TABLE, MU.FIELD_STRUCT, UI.field_rows()),
          (MU.VEHICLES_TABLE, MU.VEHICLE_STRUCT, UI.vehicle_rows(names.DRAGON_CLASS))]          # stage 6
LOC = re.compile(r'^(?:NSLOCTEXT|LOCTEXT)\(.*"((?:[^"\\]|\\.)*)"\)$|^INVTEXT\("((?:[^"\\]|\\.)*)"\)$')


def one(v): return v[0] if isinstance(v, tuple) and len(v) == 1 else v


def prop(o, n):
    snake = "".join("_" + c.lower() if c.isupper() and i else c.lower() for i, c in enumerate(n))
    for pn in (n, snake):
        try: return o.get_editor_property(pn)
        except Exception: pass
    raise KeyError(n)


def setting(n): return next(d for k, _, d in ST.SETTINGS if k == n)


def cell(raw, want):
    """An exported cell in the type of the expected value."""
    s = str(raw)
    if isinstance(want, bool): return s.lower() == "true"
    if isinstance(want, int): return int(s)
    if isinstance(want, float): return round(float(s), 4)
    if isinstance(want, list):  # exported array: (NSLOCTEXT(...),NSLOCTEXT(...))
        return [cell(t, "") for t in re.findall(r'(?:NSLOCTEXT|LOCTEXT|INVTEXT)\((?:[^"()]|"(?:[^"\\]|\\.)*")*\)', s)]
    m = LOC.match(s)
    if m: return m.group(1) if m.group(1) is not None else m.group(2)
    return s[1:-1] if len(s) > 1 and s[0] == s[-1] == '"' else s


def main():
    cdo = unreal.get_default_object(unreal.load_class(None, names.CALLER_CLASS))
    report("implements BPI_AltUIMod", unreal.SystemLibrary.does_implement_interface(cdo, unreal.load_class(None, MU.INTERFACE_CLASS)))
    for k in UI.VALUES:
        expect("Get AltUI Value " + k, round(one(call_pure(cdo, MU.GET_VALUE, (unreal.Name(k),))), 3), round(UI.to_ui(k, UI.default(k)), 3))
    expect("status line without a dragon", one(call_pure(cdo, MU.GET_TEXT, (unreal.Name(UI.INFO),))), UI.status("", False, False, 0.0))
    key = one(call_pure(cdo, MU.GET_KEY, (unreal.Name(UI.KEYS[0]),)))
    report("call key valid", unreal.InputLibrary.key_is_valid(key))
    expect("Get AltUI Key " + UI.KEYS[0], str(unreal.InputLibrary.key_get_display_name(key)), setting(UI.KEYS[0]))
    expect("Get AltUI Greyed", bool(one(call_pure(cdo, MU.GET_GREYED, (unreal.Name(list(UI.VALUES)[0]),)))), False)
    # a missing save loads nothing; an old save without a variable loads SG_ID's class default, which must be the same
    sg = unreal.get_default_object(unreal.load_class(None, names.SG_CLASS))
    sk = prop(sg, "CallKey")
    report("save game CallKey valid", unreal.InputLibrary.key_is_valid(sk))
    expect("save game CallKey", str(unreal.InputLibrary.key_get_display_name(sk)), setting("CallKey"))
    expect("save game CamDist", round(prop(sg, "CamDist"), 3), round(float(setting("CamDist")), 3))
    report("tables are names.TABLES", sorted(t for t, _, _ in TABLES) == sorted(names.TABLES))
    lib = unreal.DataTableFunctionLibrary
    for t, struct, want in TABLES:
        dt = unreal.load_asset(names.ROOT + "/" + t)
        expect(t + " row struct", dt.get_editor_property("row_struct").get_path_name(), names.obj(struct))
        rows = [str(n) for n in lib.get_data_table_row_names(dt)]
        expect(t + " rows", sorted(rows), sorted(want))
        for col in sorted({c for r in want.values() for c in r}):
            vals = dict(zip(rows, lib.get_data_table_column_as_string(dt, col)))
            for r, cols in sorted(want.items()):
                if col not in cols: continue
                v = cols[col]
                expect("%s %s.%s" % (t, r, col), cell(vals.get(r), v), round(v, 4) if isinstance(v, float) else v)
    dragon = unreal.get_default_object(unreal.load_class(None, names.DRAGON_CLASS))
    sv = {v["name"]: v.get("default") for v in SH.dragon_bp()["variables"]}
    expect("dragon starts far", (bool(prop(dragon, "Parked")), bool(prop(dragon, "Mounted")), int(prop(dragon, "Cmd"))), (False, False, SH.CMD_NONE))
    expect("dragon Cmd default is the generator's", str(int(prop(dragon, "Cmd"))), sv["Cmd"])
    expect("dragon CamScale", round(prop(dragon, "CamScale"), 3), round(float(sv["CamScale"]), 3))
    report("dragon is a Character", isinstance(dragon, unreal.Character))
    cap = dragon.get_editor_property("capsule_component")
    expect("dragon capsule radius", round(cap.get_unscaled_capsule_radius(), 1), round(DS.CAPSULE_R * 100.0, 1))
    expect("dragon capsule half height", round(cap.get_unscaled_capsule_half_height(), 1), round(DS.CAPSULE_HH * 100.0, 1))
    cmc = dragon.get_editor_property("character_movement")
    report("dragon moves without a controller", bool(cmc.get_editor_property("run_physics_with_no_controller")))
    # stage 1c: the model on the inherited Mesh, the saddle beside it, the look from the caller
    mesh = dragon.get_editor_property("mesh")
    sm = mesh.get_editor_property("skeletal_mesh")
    expect("dragon mesh", sm.get_path_name().split(".")[0] if sm else None, names.SK_DRAGON)
    ac = mesh.get_editor_property("anim_class")
    expect("dragon anim blueprint (stage 2)", ac.get_path_name() if ac else None, names.ABP_CLASS)
    expect("dragon mesh under the capsule's middle", round(mesh.get_editor_property("relative_location").z, 1), round(-DS.CAPSULE_HH * 100.0, 1))
    expect("dragon look defaults", (int(prop(dragon, "LookSkin")), bool(prop(dragon, "LookSaddle")), int(prop(dragon, "AppliedSkin"))), (0, True, -1))
    for k in ("Skin", "Saddle"):
        expect("save game " + k, round(prop(sg, k), 3), round(float(setting(k)), 3))


run(main)
