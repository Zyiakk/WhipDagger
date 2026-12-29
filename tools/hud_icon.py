"""The HUD weapon sprite's texture (T_WW_Hud): handle and waving cord from the side (build/HudRaw.png from
tools/blender/preview.py) as a flat white silhouette on transparent, trimmed and fitted into HUD_W x HUD_H like the game's
own weapon sprites. Writes build/T_WW_Hud.png. (After HellsingJackal's.)"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.whip import shape as S


def silhouette(raw, w, h, pad):
    alpha = raw.convert("RGBA").getchannel("A").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    a = np.asarray(alpha)
    ys, xs = np.nonzero(a > 8)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = min((w - 2 * pad) / a.shape[1], (h - 2 * pad) / a.shape[0])
    sw, sh = max(1, round(a.shape[1] * k)), max(1, round(a.shape[0] * k))
    small = Image.fromarray(a).resize((sw, sh), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    white = Image.new("RGBA", (sw, sh), (255, 255, 255, 255)); white.putalpha(small)
    out.paste(white, ((w - sw) // 2, (h - sh) // 2))
    return out


def main(build):
    silhouette(Image.open(Path(build) / "HudRaw.png"), S.HUD_W, S.HUD_H, S.HUD_PAD).save(Path(build) / "T_WW_Hud.png")
    print("HUD ICON OK")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1] / "build"))
