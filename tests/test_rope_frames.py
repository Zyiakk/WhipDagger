import json, math, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from scripts.whip import values as V, rope as R
import rope_frames as F


class Frames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lash = F.frames("lash")
        cls.wrap = F.frames("wrap", dist=300.0)

    def test_lash_frames(self):
        self.assertGreaterEqual(len(self.lash), int(1.2 * 30))
        for f in self.lash:
            self.assertEqual(len(f["points"]), V.ROPE_N)
        times = [f["t"] for f in self.lash]   # the crack frame takes the place of a regular one
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertLess(max(gaps), 1.0 / 30.0 + V.SUBSTEP + 1e-3)
        self.assertEqual(sum(1 for f in self.lash if f["crack"]), 1)

    def test_wrap_ends_on_helix(self):
        last = self.wrap[-1]
        neck = last["neck"]
        on = [p for p in last["points"]
              if abs(math.hypot(p[0] - neck[0], p[1] - neck[1]) - V.WRAP_RADIUS) < 1.0]
        self.assertGreaterEqual(len(on), V.WRAP_MIN_POINTS)

    def test_json(self):
        for frames in (self.lash, self.wrap):
            self.assertEqual(json.loads(json.dumps(frames)), frames)
        self.assertIsInstance(self.lash[0]["points"][0][0], float)


if __name__ == "__main__":
    unittest.main()
