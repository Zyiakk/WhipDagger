import math, unittest
from scripts.whip import shape as S, values as V


class Shape(unittest.TestCase):
    def test_handle(self):
        self.assertAlmostEqual(S.HANDLE_LEN, 25.0)
        self.assertAlmostEqual(S.R_GRIP * 2, 2.6, delta=0.05)          # the fist closes around about 2.4 cm (KillingEdge measure)
        self.assertAlmostEqual(S.R_CAP * 2, 3.4, delta=0.05)
        self.assertTrue(S.Z_KNOT_TOP < S.HAND_Z - S.FIST_DOWN and S.HAND_Z + S.FIST_UP < S.Z_FERRULE)   # fist on the plaited grip

    def test_lever_above_the_thumb(self):
        z, side = S.LEVER
        self.assertEqual(side, -1)                                      # the thumb lies on the bone's -Y side
        self.assertGreater(z - S.HAND_Z, S.THUMB_TIP_Z)
        self.assertLess(z, S.Z_FERRULE)

    def test_cord_radius_tapers(self):
        self.assertAlmostEqual(S.cord_radius(0), S.R_CORD_HANDLE)
        self.assertAlmostEqual(S.cord_radius(V.ROPE_N - 1), S.R_CORD_TIP)
        self.assertTrue(all(S.cord_radius(i) > S.cord_radius(i + 1) for i in range(V.ROPE_N - 1)))
        self.assertAlmostEqual(S.cord_radius(V.ROPE_N - 1), V.ROPE_RADIUS * 0.5, delta=0.05)

    def test_dagger(self):
        self.assertAlmostEqual(S.DAGGER_LEN, 15.0)
        self.assertLess(S.DAGGER_W / 2, S.R_CAP)                       # fits the slot in the cap

    def test_sockets(self):
        top, bottom = S.SOCKETS["Rope0"][0][2], S.SOCKETS["Dagger"][0][2]
        self.assertAlmostEqual(top, S.HANDLE_LEN - S.HAND_Z, delta=1.5)
        self.assertAlmostEqual(bottom, -S.HAND_Z - S.CAP_LEN, delta=0.01)
        self.assertEqual(S.SOCKETS["Dagger"][1], (180.0, 0.0, 0.0))     # dagger mesh +Z out of the pommel (-Z of the handle)

    def test_grip_like_the_machete(self):
        x, y, z = S.grip_location()
        p = math.radians(S.GRIP_PITCH)
        # the hand point (mesh origin) lands on the machete's grip point under the bone
        self.assertAlmostEqual(x, S.MACHETE_GRIP_POINT[0]); self.assertAlmostEqual(z, S.MACHETE_GRIP_POINT[2])


if __name__ == "__main__":
    unittest.main()
