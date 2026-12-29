import os, re, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent)); import env   # ALTUI_DEV / TOOLS_DEV from config.sh
ALTUI = Path(os.environ["ALTUI_DEV"]); API = Path(os.environ["TOOLS_DEV"]) / "knowledge" / "api"
sys.path.insert(0, str(ROOT / "assets" / "gen"))
import gen_whipdagger as GW
from scripts.whip import names as N


def api(cls):
    out = {}
    for line in (API / (cls + ".txt")).read_text().splitlines():
        m = re.match(r"  (\S.*?)\s{2,}\((.*?)\)\s+\[", line)
        if m: out[m.group(1)] = [p.strip() for p in m.group(2).split(",") if p.strip()]
    return out


class Gen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = GW.build()
        cls.by = {a["path"]: a for a in cls.assets}

    def test_parents(self):
        self.assertEqual(self.by[N.WEAPON]["parent"], N.MACHETE)
        self.assertEqual(self.by[N.ITEM]["parent"], N.ITEM_MACHETE)

    def test_order_stubs_classes_tables(self):
        # sequences, then montages (they name the sequences), stand-ins (struct, augments), classes, tables
        order = ["animimport", "montage", "stub", "blueprint", "datatable"]
        kinds = [("stub" if a.get("mode") == "augment" or a["type"] == "struct" else a["type"]) for a in self.assets]
        self.assertEqual(kinds, sorted(kinds, key=order.index))

    def test_rows(self):
        items = self.by[N.ROOT + "/Mod_ExtraItemTable"]["rows"][N.ROW]
        self.assertEqual(items["Caption"], "Whip Dagger"); self.assertEqual(items["Icon"], N.obj(N.T_ICON))
        self.assertEqual(items["ActorClass"], N.cls(N.ITEM)); self.assertEqual(items["InteractiveClass"], N.cls(N.WEAPON))
        self.assertEqual(self.by[N.ROOT + "/Mod_ExtraWeaponTable"]["rows"][N.ROW]["Icon"], N.obj(N.SP_HUD))

    def test_overrides_have_the_games_signature(self):
        game = {}
        for c in ("Weapon_Base", "Weapon_Melee_Base", "Weapon_Machete"): game.update(api(c))
        for f in self.by[N.WEAPON]["functions"]:
            if not f.get("override"): continue
            self.assertIn(f["name"], game, f["name"])
            want = [p.split(":")[0].replace("out ", "").replace("ref ", "").replace("const& ", "").strip() for p in game[f["name"]]]
            have = [p["name"] for p in f.get("inputs", [])] + [p["name"] for p in f.get("outputs", [])]
            self.assertEqual(have, want, f["name"])

    def test_no_throw(self):
        f = next(f for f in self.by[N.WEAPON]["functions"] if f["name"] == "Get Player Montage")
        self.assertIn("SecondTypeAttack", str(f["graph"]))


if __name__ == "__main__":
    unittest.main()
