import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from scripts.whip import shape as S

B = Path(__file__).resolve().parents[1] / "build"


@unittest.skipUnless((B / "T_WW_Hud.png").exists(), "run tools/build_model.sh first")
class Icons(unittest.TestCase):
    def test_hud(self):
        im = Image.open(B / "T_WW_Hud.png"); self.assertEqual(im.size, (S.HUD_W, S.HUD_H)); self.assertEqual(im.mode, "RGBA")
        a = np.asarray(im)
        vis = a[..., 3] > 16
        self.assertTrue((a[vis][:, :3] > 240).all())                       # white only
        xs = np.nonzero(vis.any(axis=0))[0]
        self.assertGreater((xs.max() - xs.min()) / S.HUD_W, 0.8)

    def test_inventory_picture(self):
        im = Image.open(B / "T_WW_Icon.png"); self.assertEqual(im.size, (S.ICON_W, S.ICON_H))
        a = np.asarray(im.convert("RGBA"))[..., 3]
        self.assertGreater((a > 16).mean(), 0.05); self.assertEqual(a[0, 0], 0)   # something drawn, transparent corner


if __name__ == "__main__":
    unittest.main()
