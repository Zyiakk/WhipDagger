import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from whip import names as n

import os; sys.path.insert(0, str(Path(__file__).resolve().parent)); import env   # GAME_PAK_FILELIST from config.sh
FILELIST = Path(os.environ["GAME_PAK_FILELIST"])


class Names(unittest.TestCase):
    def test_game_paths_exist(self):
        files = set(FILELIST.read_text(encoding="utf-8").split())
        for p in (n.MACHETE, n.ITEM_MACHETE, n.KNIFE, n.SND_SWING):
            self.assertIn("TheKillingAntidote/Content" + p[len("/Game"):] + ".uasset", files, p)

    def test_own_paths_under_root(self):
        own = [n.WEAPON, n.ITEM, n.SETTINGS, n.SG, n.SM_HANDLE, n.SM_CORD, n.SM_CRACKER, n.SM_DAGGER, n.SM_COILED,
               n.T_ICON, n.SP_HUD, n.SW_HISS, n.SW_CRACK, n.SW_CLICK, n.AM_LASH, n.AM_LASH_CROUCH, n.AM_THROW, n.AM_YANK]
        for p in own:
            self.assertTrue(p.startswith(n.ROOT + "/"), p)
        self.assertEqual(len(set(own)), len(own))

    def test_class_path(self):
        self.assertEqual(n.cls(n.WEAPON), "/Game/Mod/WhipDagger/Weapon_WW_Whip.Weapon_WW_Whip_C")


if __name__ == "__main__":
    unittest.main()
