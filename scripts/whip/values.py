"""WhipDagger numbers (spec 2026-12-27): rope, lash, zones, wrap. Plain Python; the generators and tests read it.
Units: cm, s, cm/s; game axes (x forward of Jodi in the tests, z up)."""
# rope (spec §3)
ROPE_N = 32                       # points; point 0 is the handle tip
ROPE_LEN = 350.0                  # cord length
ROPE_SEG = ROPE_LEN / (ROPE_N - 1)
ROPE_RADIUS = 0.6                 # half thickness near the tip: rests this high on the ground
GRAVITY = -980.0
DAMPING = 0.01                    # share of the velocity lost per step
ITERATIONS = 4                    # constraint passes per step (stretch, bending); 3 already pass every test at SUBSTEP
SUBSTEP = 1.0 / 120.0             # fixed step; the Blueprint runs as many per frame as fit (at most MAX_SUBSTEPS)
MAX_SUBSTEPS = 4
TIP_LIGHT = 3.0                   # inverse mass grows from 1 at the handle to 1 + TIP_LIGHT at the tip
RESTORE = 1.0                     # share of a pushed-together segment restored per step, along the cord (once per step)
BEND_MIN = 0.9                    # i and i+2 at least this share of two segments apart (hard): never folds (loop pose: 0.81)
BEND_STIFFNESS = 0.8              # share of the bending error corrected per pass
GROUND_FRICTION = 0.3             # share of the sideways velocity lost per step on the ground

# guided lash (rolling loop): wind up behind, roll the loop forward, crack when it runs out (spec §3 "Schlag")
LOOP_RADIUS = 12.0
WIND_TIME = 0.30                  # blend into the loop pose behind Jodi
STRIKE_TIME = 0.18                # loop runs from the handle to the end
STRIKE_EXP = 2.0                  # loop travel = u ** STRIKE_EXP: speeds up, so the tip is fastest at the end
GUIDE = 0.3                       # pull toward the guided pose per step (0 = free, 1 = rigid)
FOLLOW_TIME = 0.4                 # after the strike the cord is led down to lie forward for this long (pull fading)
FOLLOW_GUIDE = 0.01               # pull of that lead at its start
CRACK_SPEED = 4000.0              # tip speed needed at the end of the strike for a crack (and a hit)
LASH_PITCH_MIN, LASH_PITCH_MAX = -23.0, 20.0   # aim pitch the lash follows (degrees); lower, the tip hits the floor before it cracks
LASH_PITCH_MIN_CROUCH = -10.0     # crouched the handle is low: below this the tip hits the floor (still a crawler's height at the crack)

# zones: horizontal distance from Jodi's centre to the target's (spec §2)
SWEET_FROM = 250.0
SWEET_TO = 380.0
NEAR_DAMAGE = 0.5                 # share of the damage too close (one trace at the chest; ww-test-1: 0.3 showed nothing)
LASH_CONE = 30.0                  # half angle of the hit cone (degrees), about the aim line from Jodi to the aim point
AIM_DIST = 0.5 * (SWEET_FROM + SWEET_TO)   # the lash aims from Jodi at the point under the crosshair this far ahead of her (the
                                  # camera sits over her shoulder: parallel to its ray the tip passed the crosshair by the offset)

# wrap (spec §2, §3)
WRAP_POINTS = 9                   # about two turns, if that much cord is left behind the contact
WRAP_MIN_POINTS = 5               # about one turn: the least that holds (decision 2026-12-27: fewer turns far out)
WRAP_TO = 350.0                   # beyond this no wrap (cord too short), only the lash
WRAP_FROM = 80.0                  # nearer than this at the throw's end no wrap (ww-test-1: the zombie walks in during the throw)
TARGET_TO = 450.0                 # the throw picks a target up to this far at the click (it walks into WRAP_TO while she throws)
WRAP_RADIUS = 7.5                 # cord centre around the neck: bare neck 4.8-6.6 cm, collar 6.5-8.3 (internal design notes)
# thicker necks (95th percentile of the body mesh's vertices about the bone axis half way neck_01 -> head; the crawler Zombie00 at
# its chest, spine_03 -> neck_01; measured from the game's meshes 2026-12-28, internal design notes): the cord
# centre goes WRAP_CLEAR out from there, at least WRAP_RADIUS. Keyed by the body mesh (Character Mesh) name; others: WRAP_RADIUS.
NECK_RADIUS = {"Brute_Body_A": 8.9, "Brute_Body_B": 8.0, "Brute_Body_C": 7.8, "CorpseOld": 7.9, "CorpseYong": 8.2,
               "Muscule_Body": 10.2, "Shatterer": 17.3, "Glutton": 14.9, "Glutton_Boom": 14.9, "Predator": 15.2, "GrimReaper": 20.1,
               "Zombie00": 15.1}
WRAP_CLEAR = 1.0                  # cord radius at the tip (0.6) and a little air
WRAP_PITCH = 2.5                  # rise per turn along the bone
WRAP_TIME = 0.2
RMB_BUFFER = 0.5                  # a right click while the lash still runs starts the throw when it is over, if that is this soon
# Freeing Jodi from a bite with the whip's dagger, as the game's knife does (Jodi.Try Counter Attack, called each tick of the
# QTE_NotifyState of her bite montage: left click and a knife in the bag): per bite montage the QTE window and the moment the
# counter's blow lands (its MeleeAttack notify with Release or damage, else the last one), montage seconds, read from the game's
# montages (internal design notes). Without a knife in the bag the whip does it; with one the game does.
BITE_COUNTER = {
    "Female_Ft_Zombie_Montage": (0.357, 1.413, 5.033),
    "Female_Ft_Crawler_Montage": (0.513, 1.012, 6.364),
    "Female_Ft_CrawlPounce_Montage": (0.688, 1.541, 4.774),
    "Female_Ft_Corpse_Montage": (0.576, 2.025, 6.802),
    "Female_Ft_Predator_Montage": (0.700, 1.900, 4.767),
    "Female_Ft_Bloodworm_Back": (0.851, 2.422, 9.159),
    "Female_Ft_BloodWorm_Climb": (2.100, 3.633, 10.667),
    "Female_Ft_BloodWorm_Front": (0.993, 2.025, 9.258),
}
COUNTER_BUFFER = 0.3              # a left click this long before the window still counts (the game's Fire Time buffer)
COUNTER_MAX = 6.0                 # safety: the counter ends at the latest this long after it began
PULL_STOP = 100.0                 # the target ends this far in front of Jodi
STAGGER_TIME = 1.5

# game logic (stage 3-5): damage, yank, finisher
LASH_DAMAGE = 1.2                 # times the machete's Weapon Damage per bone the tip hits (a full hit: LASH_BONES)
LASH_BONES = ("spine_03", "neck_01", "head")   # a full hit traces each, as a machete swing hits several bones (ww-test-1)
HIT_STOP = (0.2, 0.15)            # Jodi's animation rate and time after a hit, as the game's Trace Melee Attack does
HIT_RADIUS = 15.0                 # sphere of the game's melee trace at the target
YANK_DELAY = 0.12                 # after the wrap, when the yank montage pulls (ww_anim_data Yank "crack")
YANK_FLIGHT = 0.3                 # LaunchCharacter: flight time of the short arc to Jodi
YANK_SLIDE = 30.0                 # the zombie still slides this far after landing (braking 512, ground friction)
FINISH_RANGE = 200.0              # the finisher works up to this horizontal distance (the game's Crit: 180 for its own target)
FINISH_TIME = 3.0                 # the dagger stays out this long (the game's dagger executions last 1.9-2.7 s)
DAGGER_OUT, DAGGER_IN = 0.1, 0.15 # snapping out, sliding back in (spec)
FLIP_TIME = 0.15                  # the handle turns in the fist for the dagger, and back at the end (no jump, owner 2026-12-29)
# the finisher where the game has no dagger execution (big enemies: no group of theirs in any WeaponTypeTable row; ww-test-offen 6):
# Jodi's own front dagger execution of the game without a partner montage, a stab at each of its two MeleeAttack notifies (read
# from the cooked montage, 1.867 s); the first hurts as the game's (Damage Scale 2.5), the second kills
BIG_FINISH_MONTAGE = "/Game/Project/Character/Jodi/Montages/Weapon_Dagger/Female_Execute_Dagger_1_Montage"
BIG_FINISH_STABS = (0.708, 1.512)
BIG_ENEMIES = ("Weeper", "Nurse", "Glutton", "GrimReaper", "Predator", "Devourer", "Slayer")   # class names (forschung section 5)
# settings defaults (the AltUI page, stage 6)
SETTINGS = {"DamagePct": 100.0, "SweetFrom": SWEET_FROM, "SweetTo": SWEET_TO, "StaggerTime": STAGGER_TIME, "WrapBig": 0.0,
            "WrapFollowers": 0.0, "WrapNPCs": 0.0,
            "ExecFollowers": 0.0, "ExecNPCs": 0.0}
