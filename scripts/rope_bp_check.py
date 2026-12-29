"""Run in the Unreal editor (AltUI's edtest.sh) after a build: the cooked-for-real Blueprint WW_Rope against scripts/whip/rope.py.
Calls WW Rope Init and 60 x WW Rope Step (through the test events WW Test Init / WW Test Step) on the class default object (neither needs a world): the hand moves on a circle, the
guided loop pose of a lash pulls during the first 40 steps; rope.py runs the same inputs. Prints the largest difference per
point (float vs double, so a little drift is fine) and EDTEST PASS when the Blueprint follows rope.py within TOL cm."""
import math, os, sys, unreal
W = os.environ["WHIPDAGGER_DEV"]
sys.path.insert(0, W)
from scripts.whip import values as V, rope as R, names as N

TOL = 1.0
STEPS = 60
cls = unreal.EditorAssetLibrary.load_blueprint_class(N.ROOT + "/WW_Rope")
assert cls, "WW_Rope not in the kit (build first)"
bp = unreal.get_default_object(cls)
V3 = lambda p: unreal.Vector(*p)
hand = lambda k: (45.0 + 8.0 * math.cos(k * 0.2), 25.0 + 8.0 * math.sin(k * 0.2), 118.0 + 3.0 * math.sin(k * 0.1))
d = (0.3, 0.0, -1.0)
bp.call_method("WW Test Init", (V3(hand(0)), V3(d)))
py = R.Rope(hand(0), d)
fwd, up = (1.0, 0.0, -0.12), (0.0, 0.0, 1.0)
worst = (0.0, 0, 0)
for k in range(1, STEPS + 1):
    if k <= 40:
        tgt = R.loop_pose(hand(k), R.norm(fwd), up, min(1.0, k / 40.0))
        py.target, py.guide = tgt, V.GUIDE
        bp.set_editor_property("RopeT", [V3(p) for p in tgt]); bp.set_editor_property("RopeGuide", V.GUIDE)
    else:
        py.target, py.guide = None, 0.0
        bp.set_editor_property("RopeGuide", 0.0)
    py.step(V.SUBSTEP, hand(k), None)
    bp.call_method("WW Test Step", (V.SUBSTEP, V3(hand(k))))
    got = list(bp.get_editor_property("RopeP"))
    assert len(got) == V.ROPE_N, len(got)
    for i, (g, p) in enumerate(zip(got, py.p)):
        e = math.sqrt((g.x - p[0]) ** 2 + (g.y - p[1]) ** 2 + (g.z - p[2]) ** 2)
        if e > worst[0]: worst = (e, k, i)
unreal.log_warning("EDTEST rope bp vs rope.py: worst %.4f cm at step %d point %d; tip %s vs %s" % (
    worst[0], worst[1], worst[2], [round(c, 2) for c in (got[-1].x, got[-1].y, got[-1].z)], [round(c, 2) for c in py.p[-1]]))
if worst[0] < TOL:
    unreal.log_warning("EDTEST PASS rope_bp_check")
else:
    unreal.log_warning("EDTEST FAIL rope_bp_check")
