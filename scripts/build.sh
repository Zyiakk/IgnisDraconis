#!/usr/bin/env bash
# Builds build/IgnisDraconis.pak (/Game/Mod/IgnisDraconis) and installs it to the game's Mods/. Usage: scripts/build.sh [--no-deploy]
# Steps: model, mesh check and bake in Blender when their sources changed (id_model.py, id_check.py, id_bake.py), skeletal FBX (id_export.py),
# use box (id_usebox.py), the dragon's sequences (id_anims.py), Jodi's riding sequences (id_jodi.py) -> unit tests -> kit import (scripts/import_dragon.py: textures, materials, skeletal meshes, read-back) -> BPGen (stub augments, BP_ID_DragonUse, BP_ID_Dragon, its inherited components' defaults, SG_ID,
# BP_ID_Caller, AltUI tables, loader and mod tables) -> kit test (scripts/test_ui_kit.py) -> Wine cook -> pak -> verify_modpak.py +
# scripts/verify_cooked.py + AltUI's mod_ui_check.py -> Mods/ of the test instance ($GAME). The game must be closed (ue.sh and wincook.sh refuse otherwise).
# Needs AltUI's interface and structs in the kit (/Game/Mod/AltUI/...) and Mods/AltUI.pak in the game.
# Needs in the kit: /Game/Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct and /Game/Project/Tables/DLC_Struct (stand-ins, never
# packed); in the game: Content/Paks/~mods/TKA_BlueprintLoader.pak.
# Deploy: the game's file is removed before the `cp`, so a hardlink to the file elsewhere is never written through.
set -eo pipefail
source "$(dirname "$0")/../config.sh"
MOD=IgnisDraconis; H="$BUILD/ignisdraconis"; mkdir -p "$H"
T0=$(date +%s)
fail() { echo "$1 failed: $2"; tail -8 "$2" 2>/dev/null; exit 1; }

for f in Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct Project/Tables/DLC_Struct Mod/AltUI/BPI_AltUIMod Mod/AltUI/S_AltUIModEntry \
         Mod/AltUI/S_AltUIModField; do
  [ -f "$KIT/Content/$f.uasset" ] || { echo "kit lacks /Game/$f (stand-in of the Blueprint Loader / game struct, or AltUI's mod interface: build AltUI first)"; exit 1; }; done
[ -f "$GAME/Mods/AltUI.pak" ] || { echo "AltUI.pak missing: $GAME/Mods/AltUI.pak (the page and the interface come from it; the import check needs its file list)"; exit 1; }
[ -f "$GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak" ] || { echo "Blueprint Loader pak missing: $GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak"; exit 1; }

# model and bake only when their sources changed (the bake takes about 16 min); the stamp holds the sources' hashes
STAMP="$H/model.stamp"
SRC_HASH=$(cd "$W" && sha256sum scripts/ignisdraconis/rig.py scripts/ignisdraconis/skins.py tools/blender/id_model.py tools/blender/id_saddle.py \
           tools/blender/id_bake.py | sha256sum | cut -d' ' -f1)
if [ "$(cat "$STAMP" 2>/dev/null)" != "$SRC_HASH" ] || [ ! -f "$H/tex/stats.json" ]; then
  rm -f "$STAMP"
  blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/id_model.py" -- "$H/model" > "$H/model.log" 2>&1 || fail model "$H/model.log"
  grep -q "^MODEL OK" "$H/model.log" || fail model "$H/model.log"
  blender -b "$H/model/dragon.blend" --python-exit-code 1 --python "$W/tools/blender/id_check.py" > "$H/check.log" 2>&1 || fail "mesh check" "$H/check.log"
  grep -q "^CHECK OK" "$H/check.log" || fail "mesh check" "$H/check.log"
  blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/id_bake.py" -- "$H" > "$H/bake.log" 2>&1 || fail bake "$H/bake.log"
  grep -q "^BAKE OK" "$H/bake.log" || fail bake "$H/bake.log"
  echo "$SRC_HASH" > "$STAMP"
else
  echo "model and bake unchanged (stamp $STAMP)"
fi
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/id_export.py" -- "$H" > "$H/export.log" 2>&1 || fail export "$H/export.log"
grep -q "^EXPORT OK" "$H/export.log" || fail export "$H/export.log"
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/id_usebox.py" -- "$H" > "$H/usebox.log" 2>&1 || fail usebox "$H/usebox.log"
python3 "$W/tools/sound/id_sounds.py" "$H/sounds" > "$H/sounds.log" 2>&1 || fail sounds "$H/sounds.log"       # stage 7
# stage 4: the fire patch's pool and the burn mark (copied from Ragnarok)
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/id_pool.py" -- "$H/fire" > "$H/pool.log" 2>&1 || fail pool "$H/pool.log"
python3 "$W/tools/id_scorch.py" "$H/fire/T_ID_Scorch.png" > "$H/scorch.log" 2>&1 || fail scorch "$H/scorch.log"
grep -q "^USEBOX OK" "$H/usebox.log" || fail usebox "$H/usebox.log"
# stage 2: the dragon's sequences on its armature, Jodi's riding sequences on her kit skeleton (against the kneeling dragon)
blender -b "$H/model/dragon.blend" --python-exit-code 1 --python "$W/tools/blender/id_anims.py" -- "$H" > "$H/anims.log" 2>&1 || fail anims "$H/anims.log"
grep -q "^ANIMS OK" "$H/anims.log" || fail anims "$H/anims.log"
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/id_jodi.py" -- "$H" > "$H/jodi.log" 2>&1 || fail jodi "$H/jodi.log"
grep -q "^JODI OK" "$H/jodi.log" || fail jodi "$H/jodi.log"
(cd "$W" && python3 -m unittest tests.test_dragon tests.test_rig tests.test_skins tests.test_ui tests.test_gen tests.test_anims tests.test_flight tests.test_combat)

rm -rf "$KIT/Content/Mod/$MOD"
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/import_dragon.py" > "$H/import.log" 2>&1 || fail import "$H/import.log"
grep -q "EDTEST PASS" "$H/import.log" && ! grep -q "EDTEST FAIL" "$H/import.log" || fail import "$H/import.log"
python3 "$W/assets/gen/gen_ignisdraconis.py"
"$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$W/assets/ignisdraconis_manifest.txt" \
  -fastexit -unattended -nullrhi -nosplash -stdout > "$H/bpgen_raw.log" 2>&1 || true
grep -q "BPGEN manifest ok .*93_ignisdraconis.json" "$H/bpgen_raw.log" || { grep -iE "error|BPGEN.*fail" "$H/bpgen_raw.log" | head; echo "bpgen failed: $H/bpgen_raw.log"; exit 1; }
! grep -E "BPGEN FAILED|BPGEN compiled .*(warnings|errors)=[1-9]" "$H/bpgen_raw.log" || { echo "BPGEN: compile warnings/errors present ($H/bpgen_raw.log)"; exit 1; }
! grep -q "LogBlueprint: Error" "$H/bpgen_raw.log" || { echo "BPGEN: blueprint errors on load"; grep "LogBlueprint: Error" "$H/bpgen_raw.log" | sort -u | head -5; exit 1; }
# every blueprint of the manifest (our classes and the augmented stand-ins) reported compiled clean: a skipped one fails here
python3 - "$W/assets/93_ignisdraconis.json" "$H/bpgen_raw.log" <<'EOF' || exit 1
import json, re, sys
bps = [a["path"] for a in json.load(open(sys.argv[1]))["assets"] if a["type"] == "blueprint"]
done = set(re.findall(r"BPGEN compiled (\S+) errors=0 warnings=0", open(sys.argv[2], errors="replace").read()))
miss = [p for p in bps if p not in done]
if miss: print("BPGEN: not reported compiled: %s" % miss); sys.exit(1)
print("BPGEN compiled %d blueprints" % len(bps))
EOF
# stage 2: ABP_ID_Post as the mesh's post-process anim blueprint (BPGen builds the class, the mesh is the import's)
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/link_post.py" > "$H/link_post.log" 2>&1 || fail "post process link" "$H/link_post.log"
grep -q "EDTEST PASS post process ABP set" "$H/link_post.log" && ! grep -q "EDTEST FAIL" "$H/link_post.log" || fail "post process link" "$H/link_post.log"
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/test_ui_kit.py" > "$H/kit_ui.log" 2>&1 || fail "kit ui test" "$H/kit_ui.log"
grep -q "EDTEST PASS" "$H/kit_ui.log" && ! grep -q "EDTEST FAIL" "$H/kit_ui.log" || fail "kit ui test" "$H/kit_ui.log"

rm -rf "$COOKED_WIN/Mod/$MOD"
"$ALTUI_DEV/scripts/wincook.sh" -cookdir=Mod/$MOD | tee "$H/cook.log"
RSP="$H/pak.rsp"; : > "$RSP"
(cd "$COOKED_WIN" && find "Mod/$MOD" -type f | sort) | while read -r f; do
  echo "\"$COOKED_WIN/$f\" \"../../../TheKillingAntidote/Content/$f\"" >> "$RSP"; done
PAK_ASSETS=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/scripts")
from ignisdraconis import names; print(" ".join(names.pak_assets()))' "$W")
for a in $PAK_ASSETS; do
  grep -q "Mod/$MOD/$a.uasset" "$RSP" || { echo "missing in pak: $a"; exit 1; }; done
rm -f "$BUILD/$MOD.pak"
"$UNREALPAK" "$BUILD/$MOD.pak" -create="$RSP" 2>&1 | { grep -E "Added [0-9]+ files|Error|error" || true; } | tail -2 || true
[ -s "$BUILD/$MOD.pak" ] || { echo "UnrealPak failed: $BUILD/$MOD.pak missing or empty"; exit 1; }
# the loader row's struct comes from the Blueprint Loader's own pak, BPI_AltUIMod and the row structs from AltUI.pak: add their files
FL="$H/game_filelist_with_loader.txt"; cp "$GAME_PAK_FILELIST" "$FL"
for P in "$GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak" "$GAME/Mods/AltUI.pak"; do
  python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from pak11_extract import Pak; p = Pak(sys.argv[2])
print("\n".join((p.mount + f).replace("../../../", "").replace("//", "/") for f in p.files))' "$ALTUI_DEV/scripts" "$P" >> "$FL"; done
GAME_PAK_FILELIST="$FL" python3 "$TOOLS_DEV/scripts/verify_modpak.py" "$BUILD/$MOD.pak" > "$H/verify.log" 2>&1 || true
grep -q "VERIFY OK" "$H/verify.log" || fail verify "$H/verify.log"
python3 "$W/scripts/verify_cooked.py" "$BUILD/$MOD.pak"
python3 "$ALTUI_DEV/scripts/mod_ui_check.py" "$BUILD/$MOD.pak"
if [[ " $* " != *" --no-deploy "* ]]; then rm -f "$GAME/Mods/$MOD.pak"; cp -v "$BUILD/$MOD.pak" "$GAME/Mods/"; echo "deployed $GAME/Mods/$MOD.pak"; fi
echo "IGNISDRACONIS OK $(( $(date +%s) - T0 )) s"
