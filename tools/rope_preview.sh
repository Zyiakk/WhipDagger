#!/bin/bash
# Preview of the rope simulation (scripts/whip/rope.py) in Blender, for looking only: lash and throw + wrap at 3 m.
# Writes build/rope/<name>_<nnn>.png, wrap_close.png and the sheets lash_sheet.png, wrap_sheet.png.
set -eo pipefail; W="$(cd "$(dirname "$0")/.." && pwd)"; O="$W/build/rope"; mkdir -p "$O"; cd "$W"
python3 tools/rope_frames.py lash > "$O/lash.json"
python3 tools/rope_frames.py wrap 300 > "$O/wrap.json"
for n in lash wrap; do
  "${BLENDER:-blender}" -b --factory-startup --python tools/blender/rope_preview.py -- "$O/$n.json" "$O" 2>&1 | grep -E "ROPE_PREVIEW|Error|Traceback" || true
  python3 tools/rope_sheet.py "$O/${n}_index.json" "$O/${n}_sheet.png"
done
