import unittest
from scripts.whip import ui as UI, values as V


class Page(unittest.TestCase):
    def test_defaults_inside_their_ranges(self):
        for k, t, _, lo, hi, _ in UI.SETTINGS:
            if t == "Number":
                self.assertTrue(lo <= UI.DEFAULTS[k] <= hi, k)
                self.assertAlmostEqual(UI.to_setting(k, UI.DEFAULTS[k]), V.SETTINGS[k])

    def test_every_setting_is_a_rope_setting(self):
        self.assertEqual({k for k, *_ in UI.SETTINGS}, set(V.SETTINGS))

    def test_rows(self):
        rows = UI.field_rows()
        self.assertEqual(rows["WW_GiveWhip"]["Label"], "Get whip")
        self.assertTrue(rows["WW_ResetDefaults"]["NoQuickMenu"])
        orders = [r["Order"] for r in rows.values()]
        self.assertEqual(len(orders), len(set(orders)))

    def test_execute_toggles_greyed_by_their_wrap_toggle(self):
        # ww-test-6: Execute followers / NPCs only while Wrap followers / NPCs is on
        self.assertEqual(UI.GREYED, {"ExecFollowers": "WrapFollowers", "ExecNPCs": "WrapNPCs"})
        for k, toggle in UI.GREYED.items():
            self.assertEqual(UI.kind(k), "Toggle"); self.assertEqual(UI.kind(toggle), "Toggle"); self.assertFalse(UI.DEFAULTS[k])


if __name__ == "__main__":
    unittest.main()
