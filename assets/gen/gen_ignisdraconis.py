"""Generates assets/93_ignisdraconis.json for BPGen. Order: what the kit's stubs of the game's classes lack (augments) -> the
animation assets (id_anim_assets: sequences, blend space, anim blueprint, montages; the dragon's mesh names the ABP) -> the use
component -> the dragon (names the component) -> the defaults of its inherited components (capsule, movement, mesh) -> the save
game -> the caller (names dragon and save game) -> the AltUI tables on AltUI's row structs (rows name the caller) -> loader and
mod tables (a row naming a class not built yet cooks as null)."""
import os, sys

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # id_*.py next to this file (also when loaded by tests)
from bpdsl import datatable, write, blueprint, E_ACTOR
import modui as mu
import id_bp_use, id_bp_dragon, id_bp_caller, id_anim_assets, id_fire, id_bp_combat
from ignisdraconis import names, ui as UI

BPL_STRUCT = "/Game/Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct"
DLC_STRUCT = "/Game/Project/Tables/DLC_Struct"
VERSION = 0.02                    # stage 2


def altui_tables():
    t = lambda name, struct, rows: datatable(names.ROOT + "/" + name, struct, rows=rows)
    return [t(mu.ENTRIES_TABLE, mu.ENTRY_STRUCT, UI.entry_rows(names.CALLER_CLASS)), t(mu.FIELDS_TABLE, mu.FIELD_STRUCT, UI.field_rows()),
            t(mu.VEHICLES_TABLE, mu.VEHICLE_STRUCT, UI.vehicle_rows(names.DRAGON_CLASS))]            # stage 6: followers' dragons


def loader_table():
    return datatable(names.ROOT + "/TKA_BlueprintLoader", BPL_STRUCT, rows={names.MOD: {"Actor Class": names.CALLER_CLASS}})


def mod_table():
    return datatable(names.ROOT + "/TKA_Mod_Table", DLC_STRUCT,
                     rows={names.MOD: {"Caption": "IgnisDraconis", "Desc": "Call your dragon and ride it", "Version": VERSION, "Tables": []}})


def build():
    assets_dir = os.path.join(W, "assets")
    # stage 4: the fire's classes (declared first: they call each other, the dragon calls them) and the ember bar before the dragon
    return (id_bp_use.augments() + id_anim_assets.assets(assets_dir) + id_fire.declared() + id_fire.build() + [id_bp_combat.ember_hud()]
            + [id_bp_use.use_class(), id_bp_dragon.dragon_declared(), blueprint(names.CALLER, E_ACTOR, variables=id_bp_caller.variables()),
               id_bp_dragon.dragon_bp()] + id_bp_dragon.dragon_subobjects()      # stage 6: both declared first (casts to itself and the caller)
            + [id_bp_caller.save_game(), id_bp_caller.caller_bp()] + altui_tables() + [loader_table(), mod_table()])


def main():
    assets_dir = os.path.join(W, "assets")
    write(os.path.join(assets_dir, "93_ignisdraconis.json"), build())
    with open(os.path.join(assets_dir, "ignisdraconis_manifest.txt"), "w") as f: f.write("93_ignisdraconis.json\n")


if __name__ == "__main__":
    main()
