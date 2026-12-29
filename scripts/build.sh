#!/bin/bash
# Builds build/WhipDagger.pak and copies it into the test instance's Mods/ (--no-deploy: not). Close the game first.
# Chain (as HellsingJackal): model (tools/build_model.sh) -> unit tests -> generator -> kit folder Mod/WhipDagger aside ->
# import in the editor -> BPGen -> Wine cook -> pak (only Mod/WhipDagger) -> verify_modpak.py, verify_cooked.py and
# mod_ui_check.py -> copy to $GAME/Mods/.
# Needs AltUI's stubs in the kit (assets/10_stubs.json, AltUI 3.0.0 or later): Weapon_Machete with its own Get Player Montage,
# Item_Machete with its parent PickableActor_Base (internal design notes).
set -euo pipefail
source "$(dirname "$0")/../config.sh"
cd "$W"
MOD=WhipDagger
GEN=95_whipdagger.json
DEPLOY=1; [[ "${1:-}" == --no-deploy ]] && DEPLOY=0
if pgrep -f '[S]hipping\.exe' >/dev/null || pgrep -x TheKillingAntid >/dev/null; then
    echo "Close the game before running the editor." >&2; exit 1
fi
# the kit and the cook project are shared with the other mods' sessions: never run two editors or cooks at once
busy() {   # a real process (not a shell whose command line only mentions the word) matching $1
    local p c; for p in $(pgrep -f "$1"); do c=$(cat /proc/$p/comm 2>/dev/null || true)
        case $c in zsh|bash|sh|grep|pgrep|"") ;; *) echo "$p $c"; return 0;; esac; done; return 1; }
if busy 'UE4Editor' >&2 || busy 'wincook' >&2; then
    echo "Another editor or cook is running (another session?): wait for it." >&2; exit 1
fi
STUB_ITEM="$KIT/Content/Project/Actors/Items/Item_Machete.uasset"
[[ -f "$KIT/Content/Project/Actors/Weapons/Weapon_Machete.uasset" && -f "$STUB_ITEM" ]] || { echo "kit lacks the machete stubs: apply AltUI's assets/10_stubs.json"; exit 1; }
grep -aq PickableActor_Base "$STUB_ITEM" || { echo "stale stub $STUB_ITEM: delete it once and apply AltUI's assets/10_stubs.json again"; exit 1; }
grep -aq "Get Player Montage" "$KIT/Content/Project/Actors/Weapons/Weapon_Machete.uasset" || { echo "kit's Weapon_Machete lacks Get Player Montage: apply AltUI's assets/10_stubs.json"; exit 1; }
start=$(date +%s)
mkdir -p "$BUILD"
tools/build_model.sh >build/model.log 2>&1 || { tail -20 build/model.log; exit 1; }
grep -q '^MODEL OK' build/model.log || { tail -20 build/model.log; exit 1; }
python3 -m unittest discover -s tests -t . >build/unit.log 2>&1 || { tail -30 build/unit.log; exit 1; }
python3 assets/gen/gen_whipdagger.py
printf '%s\n' "$GEN" >assets/whipdagger_manifest.txt
# only this mod's generated kit and cook outputs; the stand-ins outside Mod/WhipDagger stay
for dir in "${KIT:?}/Content/Mod/$MOD" "${COOKED_WIN:?}/Mod/$MOD"; do
    if [[ -d "$dir" ]]; then mv "$dir" "$(mktemp -d "$BUILD/prior.XXXXXXXX")/$MOD"; fi
done
rm -rf "$BUILD"/prior.*/ 2>/dev/null || true
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/import_mesh.py" >build/import.log 2>&1 || { tail -20 build/import.log; exit 1; }
grep -q 'EDTEST PASS WhipDagger' build/import.log || { grep -iE 'error|Traceback' build/import.log | head -20; exit 1; }
grep 'EDTEST mesh' build/import.log | sed 's/.*EDTEST //'
"$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$W/assets/whipdagger_manifest.txt" \
  -fastexit -unattended -nullrhi -nosplash -stdout >build/bpgen.log 2>&1 || true
grep -q "BPGEN manifest ok .*$GEN" build/bpgen.log || { grep -iE 'error|BPGEN.*fail' build/bpgen.log | head -30; exit 1; }
# a node without exec wire compiles "fine" and reads as default (Pale Dragon 2026-12-23): never let one through
if grep -q 'was pruned' build/bpgen.log; then grep 'was pruned' build/bpgen.log | head -5; exit 1; fi
! grep -q "BPGEN FAILED" build/bpgen.log || { grep "BPGEN FAILED" build/bpgen.log | head -5; exit 1; }
# the cord Blueprint against scripts/whip/rope.py (editor, class default object)
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/rope_bp_check.py" >build/rope_bp.log 2>&1 || { grep -E 'EDTEST|Error' build/rope_bp.log | tail -5; exit 1; }
grep -m1 'EDTEST rope bp' build/rope_bp.log | sed 's/.*EDTEST //'
"$ALTUI_DEV/scripts/wincook.sh" -cookdir=Mod/$MOD | tee build/cook.log
(cd "$COOKED_WIN" && find "Mod/$MOD" -type f | sort) | while read -r f; do
    echo "\"$COOKED_WIN/$f\" \"../../../TheKillingAntidote/Content/$f\""
done >build/pak.rsp
rm -f "$BUILD/$MOD.pak"
"$UNREALPAK" "$BUILD/$MOD.pak" -create="$BUILD/pak.rsp" >build/pak.log 2>&1
# AltUI's row structs come from AltUI.pak (never from ours): its files join the game's list for the import check
FL="$BUILD/game_filelist_with_loader.txt"; cp "$GAME_PAK_FILELIST" "$FL"
for P in "$GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak" "$GAME/Mods/AltUI.pak"; do
python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from pak11_extract import Pak; p = Pak(sys.argv[2])
print("\n".join((p.mount + f).replace("../../../", "").replace("//", "/") for f in p.files))' "$ALTUI_DEV/scripts" "$P" >> "$FL"; done
GAME_PAK_FILELIST="$FL" python3 "$TOOLS_DEV/scripts/verify_modpak.py" "$BUILD/$MOD.pak" >build/verify.log 2>&1 || { tail -20 build/verify.log; exit 1; }
grep 'VERIFY OK' build/verify.log
python3 scripts/verify_cooked.py "$BUILD/$MOD.pak"
python3 "$ALTUI_DEV/scripts/mod_ui_check.py" "$BUILD/$MOD.pak"
if [[ $DEPLOY == 1 ]]; then
    rm -f "$GAME/Mods/$MOD.pak"; cp "$BUILD/$MOD.pak" "$GAME/Mods/$MOD.pak"
    echo "deployed $GAME/Mods/$MOD.pak"
fi
echo "WhipDagger OK $(( $(date +%s) - start )) s"
