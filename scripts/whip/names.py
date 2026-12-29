"""Names and paths of WhipDagger (spec 2026-12-27). Plain Python; generators, import and tests read it."""
MOD = "WhipDagger"
ROOT = "/Game/Mod/WhipDagger"
ROW = "WW_Whip"


def obj(path): return "%s.%s" % (path, path.rsplit("/", 1)[1])


def cls(path): return obj(path) + "_C"


WEAPON = ROOT + "/Weapon_WW_Whip"
ITEM = ROOT + "/Item_WW_Whip"
SETTINGS = ROOT + "/BP_WW_Settings"
SG = ROOT + "/SG_WW"
SG_LOG = ROOT + "/SG_WW_Log"                                         # test builds only (WHIPDAGGER_LOG=1)
LOG_SLOT = "WhipDagger_Log"                                         # Saved/SaveGames/WhipDagger_Log.sav
SM_HANDLE, SM_CORD, SM_CRACKER, SM_DAGGER, SM_COILED = (ROOT + "/Meshes/" + n for n in
    ("SM_WW_Handle", "SM_WW_Cord", "SM_WW_Cracker", "SM_WW_Dagger", "SM_WW_Coiled"))
T_ICON, T_HUD, SP_HUD = ROOT + "/UI/T_WW_Icon", ROOT + "/UI/T_WW_Hud", ROOT + "/UI/SP_WW_Hud"
TEX = ROOT + "/Textures/"                                            # T_WW_Plait_{D,N,M}, T_WW_Metal_{D,N,M}
MAT = ROOT + "/Materials/M_WW_"                                      # + slot name (Grip, Leather, Cord, Metal, Slot, Steel, Cracker)
SW_HISS, SW_CRACK, SW_CLICK = (ROOT + "/Sounds/" + n for n in ("SW_WW_Hiss", "SW_WW_Crack", "SW_WW_Click"))
SA = ROOT + "/Sounds/SA_WW"                                          # their attenuation (3D, falls off)
SOUND_CLASS_SFX = "/Game/Project/Sounds/SoundClass_SFX"              # the game's (the SFX volume slider), by path as WakeTheDead
AM_LASH, AM_LASH_CROUCH, AM_THROW, AM_YANK = (ROOT + "/Anims/" + n for n in
    ("AM_WW_Lash", "AM_WW_LashCrouch", "AM_WW_Throw", "AM_WW_Yank"))

# game
MACHETE = "/Game/Project/Actors/Weapons/Weapon_Machete"
ITEM_MACHETE = "/Game/Project/Actors/Items/Item_Machete"
KNIFE = "/Game/Project/Actors/Weapons/Weapon_Knife"
SND_SWING = "/Game/Project/Sounds/Weapons/Weapon_Whip"      # swing sound of all melee weapons, not a crack
BONE_HAND = "Prop_R_Melee"
BPL_STRUCT = "/Game/Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct"   # the Blueprint Loader's row structure (kit stand-in)
