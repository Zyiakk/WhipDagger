#!/usr/bin/env bash
# Model and pictures of WhipDagger: build/SM_WW_*.fbx, T_WW_Plait_{D,N,M}.png, T_WW_Metal_{D,N,M}.png, T_WW_Icon.png, T_WW_Hud.png.
# Every step must exit 0 and print its OK marker; old outputs are deleted first, so a crash never leaves stale files.
# (After HellsingJackal's.)
set -uo pipefail
cd "$(dirname "$0")/.."
BL=${BLENDER:-blender}
mkdir -p build
rm -f build/SM_WW_*.fbx build/hud_pose.fbx build/winding.ok build/HudRaw.png build/T_WW_*.png

step() {   # step <marker> <filter> <command...>
  local marker=$1 filter=$2; shift 2
  local out rc
  out=$("$@" 2>&1); rc=$?
  grep -E "$filter|Error|Traceback|Assertion" <<<"$out"
  if [[ $rc -ne 0 ]] || ! grep -q "$marker" <<<"$out"; then
    echo "FAILED (exit $rc, marker '$marker' missing): $*"; grep -v '^$' <<<"$out" | tail -20; exit 1
  fi
}

step "TEXTURES OK" "TEXTURE" python3 tools/textures.py
step "WHIP MODEL OK" "PART" "$BL" -b --factory-startup --python-exit-code 1 --python tools/blender/whip.py
for p in Handle Cord Cracker Dagger Coiled; do [[ -s build/SM_WW_$p.fbx ]] || { echo "MISSING build/SM_WW_$p.fbx"; exit 1; }; done
step "WINDING OK" "WINDING" "$BL" -b --factory-startup --python-exit-code 1 --python tools/blender/check_winding.py
[[ -s build/winding.ok ]] || { echo "WINDING FAILED"; exit 1; }
step "WHIP PREVIEW OK" "PREVIEW" "$BL" -b --factory-startup --python-exit-code 1 --python tools/blender/preview.py
step "HUD ICON OK" "HUD" python3 tools/hud_icon.py
step "SOUNDS OK" "SOUND" python3 tools/sound/whip_sounds.py
step "WW ANIMS OK" "WWMEASURE" "$BL" -b --factory-startup --python-exit-code 1 --python tools/blender/ww_anims.py
for f in build/sounds/{hiss,crack,click}.wav build/anims/WW_{Lash,LashCrouch,Throw,Yank}.fbx build/T_WW_Icon.png build/T_WW_Hud.png build/T_WW_Plait_{D,N,M}.png build/T_WW_Metal_{D,N,M}.png; do
  [[ -s $f ]] || { echo "MISSING $f"; exit 1; }
done
echo "MODEL OK"
