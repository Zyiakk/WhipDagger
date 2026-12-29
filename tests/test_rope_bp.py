import json, os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent)); import env   # ALTUI_DEV from config.sh
sys.path[:0] = [str(ROOT / "assets" / "gen"), os.path.join(os.environ["ALTUI_DEV"], "assets", "gen")]
import ww_rope as WR
from scripts.whip import values as V, shape as S


class RopeBP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bp = WR.rope_class()
        cls.fns = {f["name"]: f for f in cls.bp["functions"]}

    def text(self, name): return json.dumps(self.fns[name]["graph"])

    def test_functions(self):
        self.assertTrue({WR.INIT, WR.STEP, WR.ANCHOR, WR.TIP, WR.TAN, WR.FLOOR, WR.DRAW, WR.BUILD} <= set(self.fns))
        self.assertEqual(self.bp["parent"], "/Script/Engine.Actor")

    def test_step_uses_the_values(self):
        t = self.text(WR.STEP)
        for v in (V.ROPE_SEG, 1.0 - V.DAMPING, V.GRAVITY, V.ROPE_RADIUS, 1.0 - V.GROUND_FRICTION, V.BEND_STIFFNESS, V.RESTORE,
                  2.0 * V.ROPE_SEG * V.BEND_MIN):
            self.assertIn(repr(float(v)), t, v)
        self.assertIn('"Last Index": "%d"' % V.ITERATIONS, t)
        self.assertIn('"Last Index": "%d"' % (V.ROPE_N - 1), t)

    def test_step_order_as_rope_py(self):
        nodes = self.fns[WR.STEP]["graph"]["nodes"]
        loops = [n for n in nodes if n.get("kind") == "macro"]
        # verlet 1..N-1, guide 1..N-1, held 0..N-1, passes 1..ITERATIONS (sweep inside), restore, stretch, floor
        firsts = [(n["in"]["First Index"], n["in"]["Last Index"]) for n in loops]
        L = str(V.ROPE_N - 1)
        self.assertEqual(firsts[:4], [("1", L), ("1", L), ("0", L), ("1", str(V.ITERATIONS))])
        self.assertEqual(firsts[-1], ("1", L))

    def test_draw_and_build(self):
        self.assertIn("SetStartAndEnd", self.text(WR.DRAW))
        b = self.text(WR.BUILD)
        self.assertEqual(b.count('"AddComponentByClass"'), V.ROPE_N)       # 31 pieces + the cracker
        self.assertIn(repr(S.cord_radius(0)), b); self.assertIn(repr(S.cord_radius(V.ROPE_N - 1)), b)
        self.assertIn("UOffset", b); self.assertIn("Repeat", b)
        self.assertIn("WrapK", self.text(WR.TAN))     # the arc tangent length is set per target at the wrap

    def test_tick_after_animation(self):
        self.assertIn("TG_PostUpdateWork", json.dumps(self.bp["event_graph"]))


if __name__ == "__main__":
    unittest.main()


class WhipBP(unittest.TestCase):
    """The whip's logic on WW_Rope (ww_whip.py)."""
    @classmethod
    def setUpClass(cls):
        cls.fns = {f["name"]: f for f in WR.rope_class()["functions"]}

    def text(self, name): return json.dumps(self.fns[name]["graph"])

    def test_each_hit_clears_the_weapons_hit_list(self):
        # ww-test-3: Reset Weapon Hit List leaves hit comp last / hit bones; only Prepare Melee Attack clears them, else a second
        # lash at the same zombie does nothing
        t = self.text("WW Hit Zone")
        self.assertIn("Prepare Melee Attack", t)
        self.assertNotIn("Reset Weapon Hit List", t)

    def test_right_click_is_buffered(self):
        self.assertIn("RmbAt", self.text("WW Input"))

    def test_hits_find_knocked_down_zombies(self):
        # a ragdoll's capsule is NoCollision: no pawn overlap; all zombies by the pelvis
        t = self.text("WW Hit Zone")
        self.assertIn("GetAllActorsOfClass", t); self.assertNotIn("SphereOverlapActors", t); self.assertIn("pelvis", t)

    def test_a_lash_without_crack_still_hits(self):
        self.assertIn("WW Hit Zone", self.text("WW After Step"))

    def test_the_dagger_frees_jodi_from_a_bite(self):
        # the game's counter (Jodi.Try Counter Attack) needs a knife in the bag; without one the whip's dagger does it: the counter
        # section, the biter loses, the blow kills it with the whip, Jodi is let go; ticked even while the whip is holstered
        t = self.text("WW Counter")
        for s in ("Counter", "Get Hit Through Bitting", "Has This Item", "Knife", "Hit Zombie Without Check", "Zombie Biting",
                  "Female_Ft_Zombie_Montage", "LmbAt", "Grab"):
            self.assertIn(s, t)
        self.assertIn("WW Counter", json.dumps(WR.rope_class()))

    def test_the_counter_sees_the_click_and_the_whip_while_holstered(self):
        # ww-test-4: the bite holsters the whip at once (Throw Away Everything In Hands); WW Input only runs while the whip is seen,
        # so the counter reads the button itself and remembers that the whip was held before the bite; it also steps in when the
        # game started the counter (section "Counter") and no knife came into her hand
        t = self.text("WW Counter")
        for s in ("IsInputKeyDown", "BiteWhip", "HeldLast", "Montage_GetCurrentSection", "CounterKnife"):
            self.assertIn(s, t)
        self.assertNotIn("LmbAt", self.text("WW Input"))

    def test_no_exec_exit_leads_two_ways(self):
        # ww-test-5: a statement block reused in three sequences kept only its last exit: the counter's end looped back into
        # itself within one frame and the game hung
        bp = WR.rope_class()
        for f in bp["functions"] + [{"name": "EventGraph", "graph": bp["event_graph"]}]:
            to = {}
            for e in f["graph"].get("exec", []):
                self.assertEqual(to.setdefault(e[0], e[1]), e[1], "%s: %s" % (f["name"], e[0]))

    def test_the_finisher_keeps_its_zombie_across_release(self):
        # ww-test-4: Start Critical Hit got a pure cast of Target read after Release (Target none): Jodi ran to the world origin
        nodes = self.fns["WW Finisher"]["graph"]["nodes"]
        sc = [n for n in nodes if n.get("function") == "Start Critical Hit"]
        self.assertEqual(len(sc), 1)
        self.assertTrue(sc[0]["in"]["Zombie"].endswith(".Wt_fz"))

    def test_followers_and_npcs_are_found_and_hit_when_they_may_be_wrapped(self):
        # ww-test-offen 7: followers were never wrapped (a pawn overlap did not find them) and took no damage (the lash looked at
        # zombies only); now all figures, the lash hurts followers / NPCs with their wrap switch on, Got Hurt where no trace takes them
        ft, hz = self.text("WW Find Target"), self.text("WW Hit Zone")
        self.assertNotIn("SphereOverlapActors", ft)
        self.assertIn("Character_Base.Character_Base_C", ft)
        self.assertIn("Character_Base.Character_Base_C", hz)
        for s in ("WrapFollowers", "WrapNPCs", "AltUIFollower", "Got Hurt"):
            self.assertIn(s, hz)

    def test_big_enemies_get_a_finisher_without_a_game_execution(self):
        # ww-test-offen 6: big enemies were wrapped but no execution of the game exists for them; Jodi's dagger execution alone,
        # the stabs in WW Frame, the second kills
        fi, fr = self.text("WW Finisher"), self.text("WW Frame")
        self.assertIn("LoadAsset_Blocking", fi); self.assertIn(V.BIG_FINISH_MONTAGE, fi); self.assertIn("PlayAnimMontage", fi)
        self.assertIn("FinBigZ", fi); self.assertIn("Crawler", fi)
        self.assertEqual(fr.count('"Got Hurt"'), 2)
        for t in V.BIG_FINISH_STABS: self.assertIn(repr(t), fr)

    def test_the_handle_turns_smoothly_for_the_dagger(self):
        # owner 2026-12-29 (video): the handle jumped 180 degrees in one frame at the finisher; WW Frame turns it over FLIP_TIME
        fr = self.text("WW Frame")
        self.assertIn("VLerp", fr); self.assertIn(repr(V.FLIP_TIME), fr)
        for f in ("WW Finisher", "WW Counter"):
            self.assertNotIn('"Roll": "180.0"', self.text(f), f)

    def test_followers_and_npcs_get_the_finisher_behind_their_own_toggles(self):
        # ww-test-6: followers and NPCs were wrapped and yanked but could not be executed; Execute followers / NPCs, the same
        # execution alone (montage twice in WW Finisher: big enemies and allies)
        fi = self.text("WW Finisher")
        for s in ("ExecFollowers", "ExecNPCs", "WrapFollowers", "WrapNPCs", "AltUIFollower"): self.assertIn(s, fi)
        self.assertEqual(fi.count("PlayAnimMontage"), 2)
