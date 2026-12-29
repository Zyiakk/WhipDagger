import json, math, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "blender"))
import ww_anim_data as D
from scripts.whip import values as V, rope as R

PATHS = ROOT / "assets" / "anims" / "ww_handle_paths.json"


class AnimData(unittest.TestCase):
    def test_times_follow_the_rope(self):
        for sid in ("Lash", "LashCrouch", "Throw"):
            self.assertAlmostEqual(D.SEQ[sid]["strike"], V.WIND_TIME)
            self.assertAlmostEqual(D.SEQ[sid]["crack"], V.WIND_TIME + V.STRIKE_TIME)
            self.assertGreaterEqual(D.SEQ[sid]["length"], V.WIND_TIME + V.STRIKE_TIME + 0.2)

    def test_step_curves_constant(self):
        for sid in D.ORDER:
            c = D.curves(sid)
            for k in D.STEP_CURVES:
                self.assertTrue(all(len(key) == 3 and key[2] == "constant" for key in c[k]), (sid, k))


def lash_on_path(path, pitch, ground=0.0):
    p0 = tuple(path[0])
    r = R.Rope(p0, ground_z=ground)
    for _ in range(240): r.step(V.SUBSTEP, p0, ground)
    r.q = list(r.p)
    f = (math.cos(math.radians(pitch)), 0.0, math.sin(math.radians(pitch)))
    L = R.Lash(r, f)
    for k in range(1, len(path)):
        L.step(V.SUBSTEP, tuple(path[k]), ground)
        if L.crack: break
    return L


@unittest.skipUnless(PATHS.exists(), "run tools/blender/ww_anims.py first")
class OnTheRealHandle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = json.loads(PATHS.read_text())["paths"]

    def test_lash_cracks_at_the_end_of_the_sweet_zone(self):
        # the crack is where the tip is furthest out: it sweeps the whole zone up to SWEET_TO and cracks just there
        for pitch in (-7.0, 0.0, V.LASH_PITCH_MIN, V.LASH_PITCH_MAX):
            L = lash_on_path(self.paths["Lash"], pitch)
            self.assertTrue(L.crack, pitch)
            x, y, z = L.crack_at
            d = math.hypot(x, y)                                  # from Jodi's centre (actor origin)
            self.assertTrue(V.SWEET_TO - 30 <= d <= V.SWEET_TO + 15, (pitch, round(d), round(z)))

    def test_crouched_lash_cracks_over_its_pitch_range(self):
        for pitch in (V.LASH_PITCH_MIN_CROUCH, 0.0, V.LASH_PITCH_MAX):
            L = lash_on_path(self.paths["LashCrouch"], pitch)
            self.assertTrue(L.crack, pitch)

    def test_throw_reaches_a_neck_at_three_metres(self):
        path = self.paths["Throw"]
        neck = (300.0, 0.0, 150.0)
        p0 = tuple(path[0]); r = R.Rope(p0, ground_z=0.0)
        for _ in range(240): r.step(V.SUBSTEP, p0, 0.0)
        r.q = list(r.p)
        L = R.Lash(r, R.sub(neck, path[int(round((V.WIND_TIME + V.STRIKE_TIME) / V.SUBSTEP))]))   # from where the handle is at the end
        best = 1e9
        for k in range(1, len(path)):
            L.step(V.SUBSTEP, tuple(path[k]), 0.0)
            if L.phase() == "free":
                best = min(best, min(R.length(R.sub(p, neck)) for p in r.p)); break
        self.assertLess(best, 25.0)


if __name__ == "__main__":
    unittest.main()
