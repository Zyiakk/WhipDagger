"""Measures of the WhipDagger model (cm). Plain Python: the Blender script, the import, the generator and the tests read it.

The handle is authored along +Z from its butt end (z = 0, the cap's top face) to the top (z = HANDLE_LEN) where the cord
starts; the mesh origin is the hand point HAND_Z (mesh z = handle z - HAND_Z), so that point lands on the bone Prop_R_Melee.
Under the bone (Task 1 measure, internal design notes and the hold pose of the machete): the fist spans about
z -3..+2.5 around the grip axis, the fingers close round it on the bone's -Y side, the thumb tip lies there at z +4.3."""
import math
from . import values as V

HANDLE_LEN = 25.0
R_GRIP = 1.3                     # plaited grip: the fist closes around about 2.4 cm (KillingEdge measure), leather on top
HAND_Z = 11.0                    # where the fist sits on the handle (from the butt end)
FIST_DOWN, FIST_UP = 3.0, 2.5    # the fist's extent along the grip around HAND_Z
THUMB_TIP_Z = 4.3                # above HAND_Z, on the -Y side

# from the butt up: cap (metal, below z 0), butt knot, plaited grip, ferrule rings, transition knot into the cord
CAP_LEN = 1.6                    # pommel cap below z = 0, with the dagger's slot
R_CAP = 1.7
Z_KNOT_TOP = 3.2                 # turk's head at the butt: 0 .. Z_KNOT_TOP, radius R_KNOT
R_KNOT = 1.75
Z_FERRULE = 19.0                 # three metal rings from here
RINGS = [(19.0, 0.55), (20.2, 0.55), (21.4, 0.55)]   # (z start, width)
R_RING = 1.55
Z_TRANSITION = 22.2              # leather knot tapering into the cord up to HANDLE_LEN
R_CORD_HANDLE = 0.8              # cord radius where it leaves the handle
R_CORD_TIP = 0.3                 # at the last point (the fall), before the cracker

LEVER = (HAND_Z + 6.2, -1)       # (handle z, side of Y): the trigger of the dagger, just above the thumb tip
LEVER_LEN, LEVER_W, LEVER_UP = 2.0, 0.7, 0.45

DAGGER_LEN = 15.0                # blade out of the pommel
DAGGER_W = 2.2                   # widest, at the root
DAGGER_T = 0.5                   # thickness at the spine
SLOT_W, SLOT_T = DAGGER_W + 0.2, DAGGER_T + 0.2

CRACKER_LEN = 12.0
R_CRACKER = 0.18

# coiled whip (pickup): three loops around the handle lying on the ground
COIL_R = 14.0
COIL_TURNS = 3

# sockets on SM_WW_Handle (mesh frame: origin at HAND_Z): (location, (pitch, yaw, roll)) as UE writes them
SOCKETS = {
    "Rope0": ((0.0, 0.0, HANDLE_LEN - HAND_Z), (0.0, 0.0, 0.0)),        # rope point 0
    "Dagger": ((0.0, 0.0, -HAND_Z - CAP_LEN), (180.0, 0.0, 0.0)),       # dagger root; its +Z points out of the pommel
    "Blade": ((0.0, 0.0, HANDLE_LEN - HAND_Z), (0.0, 0.0, 0.0)),        # the game's melee trace reads it (not used for hits)
}

# the machete's hold (KillingEdge sai_shape: the game's offset puts the machete's grip middle on this point under the bone)
MACHETE_GRIP_POINT = (0.17, 0.0, 0.15)
GRIP_PITCH = -12.0


def mesh_z(z):
    """Handle z (from the butt end) to mesh z (origin at the hand point)."""
    return z - HAND_Z


def cord_radius(i):
    """Radius of the cord at rope point i: linear from R_CORD_HANDLE to R_CORD_TIP (the spline meshes scale SM_WW_Cord,
    which is authored with radius 1)."""
    return R_CORD_HANDLE + (R_CORD_TIP - R_CORD_HANDLE) * i / (V.ROPE_N - 1)


def grip_location():
    """The handle component's relative location under the bone: the mesh origin (the hand point) on the machete's grip point."""
    return MACHETE_GRIP_POINT

# pictures
HUD_W, HUD_H, HUD_PAD = 266, 80, 2     # HUD weapon sprite as the game's (icon_hk416: white, 266 x 80)
ICON_W, ICON_H = 320, 224              # inventory picture as the game's weapon icons
