"""Contact sheet of a rendered rope preview: every third frame plus the crack frame, with the time on each tile.
python3 tools/rope_sheet.py <out dir>/<name>_index.json <out dir>/<name>_sheet.png"""
import json, sys
from PIL import Image, ImageDraw

index, dest = sys.argv[1:3]
rows = json.load(open(index))
pick = [r for i, r in enumerate(rows) if i % 3 == 0 or r[2]]
cols, w, h = 4, 320, 180
sheet = Image.new("RGB", (cols * w, ((len(pick) + cols - 1) // cols) * h), "white")
dr = ImageDraw.Draw(sheet)
for k, (path, t, crack) in enumerate(pick):
    x, y = (k % cols) * w, (k // cols) * h
    sheet.paste(Image.open(path).convert("RGB").resize((w, h)), (x, y))
    dr.text((x + 6, y + 4), "t=%.3f s%s" % (t, "  CRACK" if crack else ""), fill=(200, 0, 0) if crack else (0, 0, 0))
sheet.save(dest)
print("sheet", dest)
