#!/bin/bash
# Makes versions/<V>/ (pak, zip, README, CHANGELOG, SHA256SUMS). Run only for a release, after the checklists passed.
set -euo pipefail
source "$(dirname "$0")/../config.sh"
cd "$W"
python3 -m unittest discover -s tests
python3 scripts/verify_cooked.py build/WhipDagger.pak
grep -q 'VERIFY OK' build/verify.log
V=${1:-0.1.0}
out=versions/$V
mkdir -p "$out"
sed -e "1s/\$/ $V/" -e "s#versions/$V/##g" -e "/^## Build/,\$d" README.md >"$out/README.md"
sed -i -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$out/README.md"
# the Unreleased entry becomes the release entry
sed -e "s|^## Unreleased / $V|# WhipDagger $V|" -e '1{/^# Changelog$/d}' CHANGELOG.md | sed '/./,$!d' >"$out/CHANGELOG.md"
cp build/WhipDagger.pak "$out/"
cd "$out"
files="WhipDagger.pak README.md CHANGELOG.md"
if [ -f ../../build/Preview.png ]; then
  # Blender writes the .blend path into the PNG text chunks: copy the pixels only
  python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).save(sys.argv[2])' ../../build/Preview.png Preview.png
  files="$files Preview.png"
fi
zip -q WhipDagger-$V.zip $files
sha256sum WhipDagger.pak WhipDagger-$V.zip >SHA256SUMS
sha256sum -c SHA256SUMS
unzip -tq WhipDagger-$V.zip
