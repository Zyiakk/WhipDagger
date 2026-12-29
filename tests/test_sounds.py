import sys, tempfile, unittest, wave
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "sound"))
import whip_sounds as W


def read(p):
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32767, w.getframerate()


class Sounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); W.main(cls.d)

    def test_hiss_loops_seamlessly(self):
        x, r = read(Path(self.d) / "hiss.wav")
        self.assertEqual(r, W.RATE); self.assertAlmostEqual(len(x) / r, 1.0, places=2)
        self.assertLess(abs(x[0] - x[-1]), 0.1)                 # no click at the loop point

    def test_crack_is_sharp_and_short(self):
        x, r = read(Path(self.d) / "crack.wav")
        self.assertLess(len(x) / r, 0.6)
        i = int(np.argmax(np.abs(x)))
        self.assertLess(i / r, 0.02)                            # the peak at once
        self.assertLess(np.abs(x[int(0.3 * r):]).max(), 0.1)    # and soon gone

    def test_click(self):
        x, r = read(Path(self.d) / "click.wav")
        self.assertLess(len(x) / r, 0.2); self.assertGreater(np.abs(x).max(), 0.5)


if __name__ == "__main__":
    unittest.main()
