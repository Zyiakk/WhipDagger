"""WhipDagger's page in AltUI's Mods tab (AltUI's MOD_UI.md, spec §5): rows of AltUI_Entries / AltUI_Fields and the keys
BP_WW_Settings answers in BPI_AltUIMod. Labels are one English text each. Each setting: (key = variable in BP_WW_Settings and SG_WW
and the key of WW_Rope's WW Setting, type, label, page min, max, step). Values on the page's scale (toggles as bool, distances in m);
WW Setting answers toggles 1 / 0 and distances in cm (to_setting). Pattern: HellsingJackal's scripts/jackal/ui.py. Plain Python."""
from . import values as V, names as N

ENTRY = "WW_Whip"; CAPTION = "Whip Dagger"
ROW = "WW_"
SLOT = "WhipDagger"     # save slot of SG_WW
RESET = "ResetDefaults"
GIVE_WHIP = "GiveWhip"
BUTTONS = [(GIVE_WHIP, "Get whip")]
M = 100.0                # cm per m
SETTINGS = [
    ("DamagePct", "Number", "Damage (%)", 25.0, 300.0, 5.0),
    ("SweetFrom", "Number", "Tip zone from (m)", 1.5, 3.5, 0.1),
    ("SweetTo", "Number", "Tip zone to (m)", 2.5, 3.8, 0.1),
    ("StaggerTime", "Number", "Stagger time (s)", 0.5, 3.0, 0.1),
    ("WrapBig", "Toggle", "Wrap big enemies", None, None, None),
    ("WrapFollowers", "Toggle", "Wrap followers", None, None, None),
    ("ExecFollowers", "Toggle", "Execute followers", None, None, None),
    ("WrapNPCs", "Toggle", "Wrap NPCs", None, None, None),
    ("ExecNPCs", "Toggle", "Execute NPCs", None, None, None),
]
GREYED = {"ExecFollowers": "WrapFollowers", "ExecNPCs": "WrapNPCs"}   # field -> toggle: greyed while that toggle is off (ww-test-6)
SCALE = {"SweetFrom": M, "SweetTo": M}          # page value x this = what WW Setting answers
DEFAULTS = {k: (V.SETTINGS[k] > 0.5 if t == "Toggle" else V.SETTINGS[k] / SCALE.get(k, 1.0)) for k, t, *_ in SETTINGS}


def kind(key):
    return next(s[1] for s in SETTINGS if s[0] == key)


def to_setting(key, page):
    return float(page) * SCALE.get(key, 1.0)


def entry_rows(cls): return {ENTRY: {"Caption": CAPTION, "Actor": cls, "Order": 0}}


def field_rows():
    """Header, the button, the settings, Reset (not in the quick menu)."""
    rows = {ROW + "Head": {"Entry": ENTRY, "Key": "Head", "Type": "Header", "Label": "Whip", "Order": 0}}
    for i, (k, label) in enumerate(BUTTONS):
        rows[ROW + k] = {"Entry": ENTRY, "Key": k, "Type": "Button", "Label": label, "Order": i + 1}
    n = len(BUTTONS) + 1
    for i, (k, t, label, lo, hi, step) in enumerate(SETTINGS):
        row = {"Entry": ENTRY, "Key": k, "Type": t, "Label": label, "Order": n + i}
        if t == "Number": row.update(Min=lo, Max=hi, Step=step)
        rows[ROW + k] = row
    rows[ROW + RESET] = {"Entry": ENTRY, "Key": RESET, "Type": "Button", "Label": "Reset to default", "Order": n + len(SETTINGS),
                         "NoQuickMenu": True}
    return rows
