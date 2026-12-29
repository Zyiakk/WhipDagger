"""WhipDagger's own animations (plan Task 7): timing, curves and notifies of the four sequences as plain numbers without Blender.
tools/blender/ww_anims.py builds the motion on these times and writes assets/anims/ww_anims.json from build() (animimport + montages
in the generator). The lash's phases are the rope's (values.WIND_TIME, STRIKE_TIME): the weapon starts the guided rope with the montage,
so the arm winds up while the cord rolls into its loop behind her and strikes while the loop rolls out.

The game's attack curves as the axe has them (KillingEdge notes 2026-11-07, section 2), the four on/off curves as steps. No
MeleeAttack_NotifyState: the whip finds and hits its targets itself (internal design notes, section 1).
All times in seconds of the sequence, 30 frames per second.
  python3 ww_anim_data.py [<out.json>]     -> writes the data file (default: assets/anims/ww_anims.json)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)
from scripts.whip import values as V

FPS = 30
SKELETON = "/Game/Project/Character/Jodi/Body/Female_Skeleton"
N_VOICE = "/Game/Project/Classes/Notify/Voice_Notify"
STRIKE = V.WIND_TIME                       # the strike starts (rope: loop rolls out)
CRACK = V.WIND_TIME + V.STRIKE_TIME        # the loop has run out: the crack
# title, length, crouched start/end, when the hand is furthest out (the crack / the throw's end)
SEQ = {
    "Lash": {"title": "overhead lash, crack in front", "length": 0.9, "crouch": False, "strike": STRIKE, "crack": CRACK},
    "LashCrouch": {"title": "the lash crouched", "length": 0.9, "crouch": True, "strike": STRIKE, "crack": CRACK},
    "Throw": {"title": "flat throw at the neck, the arm stays out", "length": 0.8, "crouch": False, "strike": STRIKE, "crack": CRACK},
    "Yank": {"title": "the yank: both hands pull the cord back", "length": 0.6, "crouch": False, "strike": 0.0, "crack": 0.12},
}
ORDER = ("Lash", "LashCrouch", "Throw", "Yank")
# the upper body only, so she walks while she lashes (ww-test-1). Jodi_Anim: "UpperBody" is layered onto the locomotion above
# spine_02/spine_01 (mesh-space rotation, curves UseMaxValue), so the locomotion's MoveData_Speed, which Jodi's Update Max Speed
# reads as her walking speed, stays; the melee slot "MeleeAttack" lies after that blend and replaces the whole body and its curves
# (MoveData_Speed 0: she stands). Notes: internal design notes
SLOT = "UpperBody"
STEP_CURVES = ("No Montage", "Uninterruptible While Attack", "No Dodge", "StopAniWhileMoving")


def asset(sid): return "WW_" + sid
def frames(sid): return int(round(SEQ[sid]["length"] * FPS)) + 1


def _r(keys, interp=None):
    return [[round(t, 3), round(float(v), 3)] + ([interp] if interp else []) for t, v in keys]


def curves(sid):
    """The game's attack curves around this sequence's strike and crack."""
    s = SEQ[sid]; L = s["length"]; c0, c1 = s["strike"], s["crack"]
    c = {
        "No Montage": [(0, 1), (min(L - 0.1, c1 + 0.25), 0)],          # no other montage until the cord is through
        "Uninterruptible While Attack": [(0, 1), (min(L - 0.1, c1 + 0.15), 0)],
        "No Dodge": [(0, 1), (c1 + 0.05, 0)],
        "StopAniWhileMoving": [(0, 0), (min(L - 0.05, c1 + 0.3), 1)],  # after this, walking breaks the animation off
        "Rotation Speed": [(0, 600), (c0 + 0.05, 600), (c1, 0)],     # turns to the target until the strike is under way
        "Aimming Style": [(0, 2), (c1, 2), (c1 + 0.1, 1)],
        "Root Move Forward Speed": [(0, 0), (L, 0)],
        "Face_Fright": [(0, 0.5), (c1 + 0.2, 0.5), (c1 + 0.4, 0.2)],
        "Face_Sufferring01": [(0, 0.5), (c1 + 0.2, 0.5), (c1 + 0.4, 0.1)],
    }
    out = {}
    for k, keys in c.items():
        kk = []
        for t, v in keys:
            t = min(t, L)
            if kk and t <= kk[-1][0] + 1e-9: kk[-1] = (kk[-1][0], v)
            else: kk.append((t, v))
        out[k] = _r(kk, "constant" if k in STEP_CURVES else None)
    return out


def sequence_notifies(sid):
    """A short grunt as the strike goes out (the game's Voice_Notify, as the axe has it)."""
    s = SEQ[sid]
    return [{"time": round(s["strike"] + 0.04, 3), "class": N_VOICE, "values": {"Voice Name": "Grunt"}, "track": 1}]


def build():
    seqs = {sid: {"asset": asset(sid), "fbx": asset(sid) + ".fbx", "title": SEQ[sid]["title"], "length": SEQ[sid]["length"],
                  "frames": frames(sid), "strike": SEQ[sid]["strike"], "crack": SEQ[sid]["crack"], "curves": curves(sid),
                  "sequence_notifies": sequence_notifies(sid)} for sid in ORDER}
    return {"generated_by": "tools/blender/ww_anim_data.py (run by tools/blender/ww_anims.py)", "fps": FPS, "skeleton": SKELETON,
            "slot": SLOT, "sequences": seqs}


DEFAULT_OUT = os.path.join(REPO, "assets", "anims", "ww_anims.json")


def write(path=DEFAULT_OUT):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path, "w").write(json.dumps(build(), indent=1) + "\n"); return path


if __name__ == "__main__":
    print(write(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT))
