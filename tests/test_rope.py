import math, unittest
from scripts.whip import values as V, rope as R

DT = V.SUBSTEP
HAND = (45.0, 25.0, 118.0)


def settled(anchor=HAND):
    r = R.Rope(anchor, ground_z=0.0)
    for _ in range(240):
        r.step(DT, anchor, 0.0)
    r.q = list(r.p)
    return r


class Basics(unittest.TestCase):
    def test_hanging_keeps_length_and_rests_on_ground(self):
        r = settled()
        self.assertAlmostEqual(r.total_length(), V.ROPE_LEN, delta=V.ROPE_LEN * 0.01)
        self.assertTrue(all(p[2] >= V.ROPE_RADIUS - 1e-6 for p in r.p))
        self.assertAlmostEqual(r.p[-1][2], V.ROPE_RADIUS, delta=1.0)   # tip lies on the floor

    def test_inverse_mass(self):
        self.assertEqual(R.inv_mass(0), 0.0)
        self.assertAlmostEqual(R.inv_mass(V.ROPE_N - 1), 1.0 + V.TIP_LIGHT)

    def test_loop_pose_keeps_spacing(self):
        for phi in (0.0, 0.5, 1.0):
            pts = R.loop_pose(HAND, (1, 0, 0), (0, 0, 1), phi)
            for a, b in zip(pts, pts[1:]):
                self.assertLessEqual(R.length(R.sub(b, a)), V.ROPE_SEG + 1e-6)
                self.assertGreater(R.length(R.sub(b, a)), V.ROPE_SEG * 0.9)

    def test_loop_pose_ends(self):
        back = R.loop_pose(HAND, (1, 0, 0), (0, 0, 1), 0.0)[-1]
        out = R.loop_pose(HAND, (1, 0, 0), (0, 0, 1), 1.0)[-1]
        self.assertLess(back[0], HAND[0] - 300)        # wound up: tip trails behind
        self.assertGreater(out[0], HAND[0] + 300)      # run out: tip in front


def lash(forward=(1.0, 0.0, -0.12)):
    r = settled()
    L = R.Lash(r, forward)
    peak = (0.0, 0.0)
    while L.t < 1.2:
        L.step(DT, HAND, 0.0)
        if L.t > L.strike_at:            # lifting the cord while winding up is fast too; the strike counts
            peak = max(peak, (r.tip_speed(DT), L.t))
    return r, L, peak


class LashTest(unittest.TestCase):
    def test_cracks_once_in_sweet_zone_at_chest_height(self):
        r, L, peak = lash()
        self.assertTrue(L.crack)
        reach = L.crack_at[0] - HAND[0]
        self.assertGreater(reach, V.SWEET_FROM - 50)    # handle sits ~45 cm in front of Jodi's centre
        self.assertLess(reach, V.SWEET_TO)
        self.assertGreater(L.crack_at[2], 60.0)
        self.assertLess(L.crack_at[2], 170.0)

    def test_tip_fastest_near_end_of_strike(self):
        r, L, (speed, t) = lash()
        self.assertGreaterEqual(speed, V.CRACK_SPEED)
        self.assertAlmostEqual(t, V.WIND_TIME + V.STRIKE_TIME, delta=0.03)

    def test_length_kept_through_lash(self):
        r, L, _ = lash()
        self.assertAlmostEqual(r.total_length(), V.ROPE_LEN, delta=V.ROPE_LEN * 0.02)

    def test_cracks_over_the_whole_pitch_range(self):
        for deg in (V.LASH_PITCH_MIN, 0.0, V.LASH_PITCH_MAX):
            a = math.radians(deg)
            _, L, _ = lash((math.cos(a), 0.0, math.sin(a)))
            self.assertTrue(L.crack, deg)
            self.assertGreater(L.crack_at[2], 5.0, deg)     # low aim still cracks above the floor (crawlers)

    def test_no_crack_when_strike_too_slow(self):
        old = V.STRIKE_TIME
        try:
            V.STRIKE_TIME = 1.0
            _, L, _ = lash()
            self.assertFalse(L.crack)
        finally:
            V.STRIKE_TIME = old

    def test_never_folds(self):
        # a leather cord bends, it does not fold when it is pushed together (preview 2026-12-27). Lifting off the floor
        # (first 0.15 s) turns it round tightly where it leaves the ground, as a real cord does: one corner, measured 0.48
        r = settled(); L = R.Lash(r, (1.0, 0.0, -0.12)); worst = (9.0, 0.0, 0)
        while L.t < 1.2:
            L.step(DT, HAND, 0.0)
            if L.t < 0.15:
                continue
            for i in range(1, V.ROPE_N - 2):
                worst = min(worst, (R.length(R.sub(r.p[i + 2], r.p[i])) / (2 * V.ROPE_SEG), L.t, i))
        self.assertGreater(worst[0], 0.6, "fold at t=%.3f, point %d" % worst[1:])

    def test_no_zigzag_after_lifting_off(self):
        # a zigzag (sawtooth): a run of joints, each bending over 25 degrees the other way than the one before (preview
        # 2026-12-27 showed runs of 17). One S-bend (a run of 1) is a natural shape.
        def angle(a, b, c):
            u, v = R.norm(R.sub(b, a)), R.norm(R.sub(c, b))
            return math.degrees(math.acos(max(-1.0, min(1.0, R.dot(u, v)))))
        r = settled(); L = R.Lash(r, (1.0, 0.0, -0.12)); worst = (0, 0.0)
        while L.t < 1.5:
            L.step(DT, HAND, 0.0)
            if L.t < 0.1:                    # lifting off the floor
                continue
            p, run = r.p, 0
            for i in range(1, V.ROPE_N - 2):
                c1 = R.cross(R.sub(p[i], p[i - 1]), R.sub(p[i + 1], p[i]))
                c2 = R.cross(R.sub(p[i + 1], p[i]), R.sub(p[i + 2], p[i + 1]))
                if angle(p[i - 1], p[i], p[i + 1]) > 25 and angle(p[i], p[i + 1], p[i + 2]) > 25 and R.dot(c1, c2) < 0:
                    run += 1
                    worst = max(worst, (run, L.t))
                else:
                    run = 0
        self.assertLess(worst[0], 3, "zigzag of %d at t=%.3f" % worst)

    def test_hangs_limp(self):
        # let go level from the hand: after 1 s the cord hangs (the filters must not make it a rod)
        r = R.Rope(HAND, direction=(1.0, 0.0, 0.0))
        for _ in range(120):
            r.step(DT, HAND, 0.0)
        self.assertLess(r.p[10][2], 25.0)
        self.assertLess(abs(r.p[5][0] - HAND[0]), 25.0)


class WrapTest(unittest.TestCase):
    def test_helix_spacing_radius_turns(self):
        c, axis = (300.0, 0.0, 150.0), (0.0, 0.0, 1.0)
        pts = R.helix(c, axis, (-1.0, 0.0, 0.0), V.WRAP_POINTS)
        for p in pts:
            radial = R.sub(R.sub(p, c), R.mul(axis, R.dot(R.sub(p, c), axis)))
            self.assertAlmostEqual(R.length(radial), V.WRAP_RADIUS, delta=1e-6)
        for a, b in zip(pts, pts[1:]):
            self.assertAlmostEqual(R.length(R.sub(b, a)), V.ROPE_SEG, delta=V.ROPE_SEG * 0.01)
        self.assertLess(pts[0][0], c[0])                 # first point faces Jodi
        turns = (V.WRAP_POINTS - 1) * R.helix_step(V.ROPE_SEG, V.WRAP_RADIUS, V.WRAP_PITCH) / (2 * math.pi)
        self.assertGreaterEqual(turns, 1.8)               # spec: about two turns

    def test_helix_refuses_too_thin_neck(self):
        with self.assertRaises(ValueError):
            R.helix_step(V.ROPE_SEG, V.ROPE_SEG / 2 - 0.1, 0.0)

    def test_arc_tangent_quarter_circle(self):
        r, th = 10.0, math.pi / 2
        t = R.arc_tangent(th, r)
        p0, p1 = (r, 0.0), (0.0, r)
        t0, t1 = (0.0, t), (-t, 0.0)
        s = 0.5
        h00, h10, h01, h11 = 2*s**3-3*s**2+1, s**3-2*s**2+s, -2*s**3+3*s**2, s**3-s**2
        mid = [h00*p0[k] + h10*t0[k] + h01*p1[k] + h11*t1[k] for k in range(2)]
        self.assertAlmostEqual(math.hypot(*mid), r, delta=r * 0.003)

    def test_fixed_points_hold_and_rest_follows(self):
        r = settled()
        target = R.helix((300.0, 25.0, 150.0), (0, 0, 1), (-1, 0, 0), V.WRAP_POINTS)
        first = V.ROPE_N - V.WRAP_POINTS
        r.fixed = {first + j: target[j] for j in range(V.WRAP_POINTS)}
        for _ in range(240):
            r.step(DT, HAND, 0.0)
        for j in range(V.WRAP_POINTS):
            self.assertEqual(r.p[first + j], target[j])
        self.assertAlmostEqual(r.total_length(), V.ROPE_LEN, delta=V.ROPE_LEN * 0.03)


if __name__ == "__main__":
    unittest.main()


class ThrowWrapTest(unittest.TestCase):
    def throw(self, dist=280.0):
        neck = (dist, HAND[1], 150.0)       # dist: from Jodi's centre (x = 0) to the neck
        r = settled()
        L = R.Lash(r, R.sub(neck, HAND))
        while L.phase() != "free":
            L.step(DT, HAND, 0.0)
        return r, neck

    def test_wraps_about_two_turns_around_the_neck(self):
        r, neck = self.throw()
        w = R.Wrap(r, neck, (0, 0, 1))
        for _ in range(int(0.3 / DT)):
            w.step(DT, HAND, neck, (0, 0, 1), 0.0)
        self.assertTrue(w.done())
        self.assertEqual(w.count, V.WRAP_POINTS)
        for i, p in r.fixed.items():
            self.assertAlmostEqual(math.hypot(p[0] - neck[0], p[1] - neck[1]), V.WRAP_RADIUS, delta=1e-6)

    def test_held_points_ignore_the_floor(self):
        # the floor under the neck can be the target itself (its capsule or head): ww-test-2 showed the coil pushed onto its head
        r, neck = self.throw()
        w = R.Wrap(r, neck, (0, 0, 1))
        for _ in range(int(0.3 / DT)):
            w.step(DT, HAND, neck, (0, 0, 1), neck[2] + 30.0)
        for i, p in r.fixed.items():
            self.assertAlmostEqual(R.length(R.sub(r.p[i], p)), 0.0, delta=1e-6)

    def test_turns_by_distance(self):
        for dist, least in ((V.SWEET_FROM, V.WRAP_POINTS), (290.0, V.WRAP_POINTS), (V.WRAP_TO, V.WRAP_MIN_POINTS)):
            r, neck = self.throw(dist)
            w = R.Wrap(r, neck, (0, 0, 1))
            self.assertTrue(w.holds(), dist)
            self.assertGreaterEqual(w.count, least, dist)
            self.assertLess(R.length(R.sub(r.p[w.contact], neck)), 25.0, dist)   # the cord really reaches the neck

    def test_one_turn_at_least(self):
        d = R.helix_step(V.ROPE_SEG, V.WRAP_RADIUS, V.WRAP_PITCH)
        self.assertGreaterEqual((V.WRAP_MIN_POINTS - 1) * d / (2 * math.pi), 1.0)

    def test_contact_first_then_the_rest(self):
        r, neck = self.throw()
        w = R.Wrap(r, neck, (0, 0, 1))
        w.step(DT, HAND, neck, (0, 0, 1), 0.0)
        self.assertEqual(sorted(r.fixed), [w.contact])

    def test_helix_follows_the_moving_bone(self):
        r, neck = self.throw()
        w = R.Wrap(r, neck, (0, 0, 1))
        moved = neck
        for k in range(int(0.5 / DT)):
            moved = (neck[0] - 300.0 * k * DT, neck[1], neck[2])       # yanked toward Jodi at 3 m/s
            w.step(DT, HAND, moved, (0, 0, 1), 0.0)
        for p in r.fixed.values():
            self.assertAlmostEqual(math.hypot(p[0] - moved[0], p[1] - moved[1]), V.WRAP_RADIUS, delta=1e-6)

    def test_rest_of_the_cord_is_free_after_the_wrap(self):
        # the throw's guided pose must not hold the cord once it wraps (preview 2026-12-27: the loose end stood still in
        # the air, the whole cord stood frozen)
        r, neck = self.throw()
        w = R.Wrap(r, neck, (0, 0, 1))
        self.assertIsNone(r.target)
        mid_before = r.p[w.contact // 2][2]
        for _ in range(240):
            w.step(DT, HAND, neck, (0, 0, 1), 0.0)
        tip, last = r.p[-1], r.p[w.contact + w.count - 1]
        if w.contact + w.count < V.ROPE_N:              # a loose end beyond the helix hangs down from it
            self.assertLess(tip[2], last[2])
        self.assertLess(r.p[w.contact // 2][2], mid_before - 1.0)   # the cord to the hand (taut at the throw) gives a little

    def test_release_lets_go(self):
        r, neck = self.throw()
        w = R.Wrap(r, neck, (0, 0, 1))
        for _ in range(30):
            w.step(DT, HAND, neck, (0, 0, 1), 0.0)
        w.release()
        self.assertEqual(r.fixed, {})
