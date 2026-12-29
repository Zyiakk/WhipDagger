#!/usr/bin/env python3
"""What VERIFY OK does not see, on the packed WhipDagger.pak (grows with every stage):
stage 0/1: exactly the expected files (no kit stand-in packed), the classes' real parents (Weapon_Machete_C, Item_Machete_C),
every override a function of the game's classes with the game's signature (knowledge/api), Get Player Montage's parent call
bound to Weapon_Machete_C and "SecondTypeAttack" answered with nothing, the start hook setting the handle, the grip pitch and
the hidden dagger, the item rows, the sockets of SM_WW_Handle and the materials on every mesh.
Usage: verify_cooked.py <WhipDagger.pak> (needs ALTUI_DEV, TOOLS_DEV)"""
import os, re, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
ALTUI = Path(os.environ["ALTUI_DEV"]); TOOLS = Path(os.environ["TOOLS_DEV"])
sys.path[:0] = [str(ALTUI / "scripts"), str(REPO), str(REPO / "assets" / "gen")]
from uasset_props import read_summary, dump
from scripts.whip import names as N, shape as S
import gen_whipdagger as G
import ww_rope as WR

BPDUMP = ALTUI / "tools/bpdump/bin/Release/net10.0/bpdump"
base = lambda p: p.rsplit("/", 1)[1]
CLASSES = {base(N.WEAPON): N.MACHETE, base(N.ITEM): N.ITEM_MACHETE}
MESHES = [N.SM_HANDLE, N.SM_CORD, N.SM_CRACKER, N.SM_DAGGER, N.SM_COILED]
MATS = ["Grip", "Leather", "Cord", "Metal", "Slot", "Steel", "Cracker"]
FILES = set(CLASSES) | {"TKA_Mod_Table", "Mod_ExtraItemTable", "Mod_ExtraWeaponTable"} | {base(m) for m in MESHES} \
    | {base(t) for t in (N.T_ICON, N.T_HUD, N.SP_HUD)} | {"T_WW_%s_%s" % (t, x) for t in ("Plait", "Metal") for x in "DNM"} \
    | {base(N.MAT) + m for m in MATS} | {base(WR.ROPE)} \
    | {base(p) for p in (N.SW_HISS, N.SW_CRACK, N.SW_CLICK, N.SA, N.AM_LASH, N.AM_LASH_CROUCH, N.AM_THROW, N.AM_YANK)} \
    | {"WW_" + s for s in ("Lash", "LashCrouch", "Throw", "Yank")} \
    | {base(N.SETTINGS), base(N.SG), "AltUI_Entries", "AltUI_Fields", "TKA_BlueprintLoader"}
FILES |= {base(N.SG_LOG)} if os.environ.get("WHIPDAGGER_LOG") == "1" else set()   # test builds with the log only
STUBS = {"S_AltUIModEntry", "S_AltUIModField", "BPI_AltUIMod", "BlueprintToLoad_Struct", "CritStruct", "SoundClass_SFX", "Zombie_Base", "AI_Controller", "Zombie_Controller", "Voice_Notify", "Weapon_Machete", "Item_Machete", "Weapon_Base", "Weapon_Melee_Base", "PickableActor_Base", "ItemComp_Pickable",
         "Character_Player_Base", "Character_Base", "Female_Skeleton"}
SLOTS = {"SM_WW_Handle": ["Grip", "Leather", "Metal", "Slot"], "SM_WW_Cord": ["Cord"], "SM_WW_Cracker": ["Cracker"],
         "SM_WW_Dagger": ["Steel"], "SM_WW_Coiled": ["Grip", "Leather", "Metal", "Slot", "Cracker"]}


def fail(msg):
    print("VERIFY_COOKED FAIL:", msg); sys.exit(1)


def api_functions(cls):
    out = {}
    for line in (TOOLS / "knowledge/api" / (cls + ".txt")).read_text().splitlines():
        m = re.match(r"  (\S.*?)\s{2,}\((.*?)\)\s+\[", line)
        if m: out[m.group(1)] = [p.split(":")[0].replace("out ", "").replace("ref ", "").replace("const& ", "").strip()
                                 for p in m.group(2).split(",") if p.strip()]
    return out


def pseudo(uasset, tmp):
    js = Path(tmp) / (Path(uasset).stem + ".json")
    subprocess.run([str(BPDUMP), uasset, str(js)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    txt = subprocess.run([sys.executable, str(ALTUI / "scripts/kismet_pp.py"), str(js)], check=True, capture_output=True, text=True).stdout
    fns, cur = {}, None
    for line in txt.splitlines():
        if line.startswith("==== "): cur = line[5:]; fns[cur] = []
        elif cur: fns[cur].append(line)
    return {k: "\n".join(v) for k, v in fns.items()}, txt


def verify(folder, tmp):
    found = {f.stem for f in folder.rglob("*.uasset")}
    if found & STUBS: fail("stand-ins packed %s" % (found & STUBS))
    if found != FILES: fail("files %s" % sorted(found ^ FILES))
    paths = {f.stem: str(f) for f in folder.rglob("*.uasset")}
    for name, parent in CLASSES.items():
        _, names, imports, exports, _ = read_summary(paths[name])
        own = next(e for e in exports if e[0] == name + "_C")
        sup = imports[-own[2] - 1]
        if (sup[3], imports[-sup[2] - 1][3]) != (base(parent) + "_C", parent): fail("%s parent %s" % (name, sup))
    game = {}
    for c in ("Weapon_Base", "Weapon_Melee_Base", "Weapon_Machete"): game.update(api_functions(c))
    _, names, imports, exports, _ = read_summary(paths[base(N.WEAPON)])
    exported = {e[0] for e in exports}
    over = {f["name"]: f for f in G.weapon()["functions"] if f.get("override")}
    if not set(over) <= exported: fail("overrides missing %s" % (set(over) - exported))
    for name, f in over.items():
        if name not in game: fail("override not in the game's classes: " + name)
        want = [p["name"] for p in f.get("inputs", []) + f.get("outputs", [])]
        if want != game[name]: fail("signature %s: ours %s, game %s" % (name, want, game[name]))
    pairs = {(i[3], imports[-i[2] - 1][3]) for i in imports if i[1] == "Function"}
    if ("Get Player Montage", "Weapon_Machete_C") not in pairs:
        fail("Get Player Montage's parent call not bound to Weapon_Machete_C (%s)" % sorted(p for p in pairs if p[0] == "Get Player Montage"))
    fns, txt = pseudo(paths[base(N.WEAPON)], tmp)
    gpm = fns.get("Get Player Montage", "")
    if '"SecondTypeAttack"' not in gpm: fail("Get Player Montage without SecondTypeAttack:\n" + gpm)
    bp = fns.get(G.BEGIN, "")
    for word in ("SM_WW_Handle", "K2_SetRelativeLocationAndRotation", repr(float(S.GRIP_PITCH)), "SM_WW_Dagger", '"Dagger"',
                 "SetVisibility", G.DAGGER, "Item Name"):
        if word not in bp: fail("start hook without %s:\n%s" % (word, bp))
    ib = pseudo(paths[base(N.ITEM)], tmp)[0].get(G.BEGIN, "")
    if "SM_WW_Coiled" not in ib or "Item Name" not in ib: fail("pickup start hook:\n" + ib)
    _, inames, iimports, _, _ = read_summary(paths[base(N.ITEM)])
    if (G.BEGIN, "PickableActor_Base_C") not in {(i[3], iimports[-i[2] - 1][3]) for i in iimports if i[1] == "Function"}:
        fail("pickup's parent call not bound to PickableActor_Base_C")
    rows = dump(paths["Mod_ExtraItemTable"])["Mod_ExtraItemTable"]["rows"]
    if list(rows) != [N.ROW]: fail("item rows %s" % list(rows))
    r = {k.split("_")[0]: v for k, v in rows[N.ROW].items()}
    cap = r["Caption"].get("text") if isinstance(r["Caption"], dict) else r["Caption"]
    if cap != G.CAPTION or "T_WW_Icon" not in str(r["Icon"]) or "Item_WW_Whip_C" not in str(r["ActorClass"]) \
            or "Weapon_WW_Whip_C" not in str(r["InteractiveClass"]):
        fail("item row %s" % r)
    wrow = {k.split("_")[0]: v for k, v in dump(paths["Mod_ExtraWeaponTable"])["Mod_ExtraWeaponTable"]["rows"][N.ROW].items()}
    if "SP_WW_Hud" not in str(wrow["Icon"]): fail("weapon row %s" % wrow)
    for m in MESHES:
        _, mnames, _, _, _ = read_summary(paths[base(m)])
        for slot in SLOTS[base(m)]:
            if base(N.MAT) + slot not in mnames: fail("%s without %s" % (base(m), base(N.MAT) + slot))
    _, hnames, _, _, _ = read_summary(paths[base(N.SM_HANDLE)])
    for sock in S.SOCKETS:
        if sock not in hnames: fail("SM_WW_Handle without socket " + sock)
    _, cnames, _, _, _ = read_summary(paths[base(N.MAT) + "Cord"])
    if not {"Repeat", "UOffset"} <= set(cnames): fail("M_WW_Cord without Repeat/UOffset")
    if "bUsedWithSplineMeshes" not in cnames: fail("M_WW_Cord not used with spline meshes (the game shows the default checker)")
    # stage 2: the cord
    _, rnames, rimports, rexports, _ = read_summary(paths[base(WR.ROPE)])
    own = next(e for e in rexports if e[0] == base(WR.ROPE) + "_C")
    if rimports[-own[2] - 1][3] != "Actor": fail("WW_Rope parent %s" % (rimports[-own[2] - 1],))
    rfns, rtxt = pseudo(paths[base(WR.ROPE)], tmp)
    for f in (WR.INIT, WR.STEP, WR.FLOOR, WR.DRAW, WR.TAN, WR.BUILD, WR.ANCHOR):
        if f not in rfns: fail("WW_Rope without " + f)
    for word in ("SetStartAndEnd", "CreateDynamicMaterialInstance", "LineTraceSingle", "SetTickGroup(5)", "SM_WW_Cord", "SM_WW_Cracker",
                 '"Rope0"', "is visible", ("%.4f" % WR.V.ROPE_SEG)[:6]):
        if word not in rtxt: fail("WW_Rope without %s" % word)
    if "WW_Rope_C" not in bp or "Pick" not in bp: fail("the weapon does not spawn its cord:\n" + bp)
    # stages 3-5: the game logic on WW_Rope, the weapon's overrides
    for word in ("Tracing Melee Attack(", "Prepare Melee Attack(", "Get Crit Action(", "Start Critical Hit(", "Decrease Vitality(",
                 "LaunchCharacter(", "IsInputKeyDown(", "Start Busy(", "change think time(", '"NoDamageKnock"', '"KnockBack"',
                 "SW_WW_Crack", "SW_WW_Click", "SW_WW_Hiss", "AM_WW_Lash", "AM_WW_LashCrouch", "AM_WW_Throw", "AM_WW_Yank",
                 "GetAllActorsOfClass(", '"neck_01"', '"spine_03"', '"Crawler"', '"AltUIFollower"', "Play Montage(",
                 "Got Hurt(", "LoadAsset_Blocking(", "Female_Execute_Dagger_1_Montage", "PlayAnimMontage("):
        if word not in rtxt: fail("WW_Rope without %s" % word)
    if "RightMouseButton" not in rnames: fail("the right mouse button key did not cook (FKey default)")
    at = fns.get("Attack", "")
    if "WW Left Click" not in at or "successed = true" not in at.replace("successed = True", "successed = true"): fail("Attack:\n" + at)
    if '"Knife"' not in fns.get("Get Weapon Class Name", "") or "FinisherOn" not in fns.get("Get Weapon Class Name", ""):
        fail("Get Weapon Class Name:\n" + fns.get("Get Weapon Class Name", ""))
    if "Heavy Attack" not in exported: fail("Heavy Attack not overridden")
    # stage 6: the page
    sfns, stxt = pseudo(paths[base(N.SETTINGS)], tmp)
    for word in ("LoadGameFromSlot(", "SaveGameToSlot(", "Put Item to Bag(", '"' + N.ROW + '"', '"WhipDagger"'):
        if word not in stxt: fail("BP_WW_Settings without %s" % word)
    if "GetActorOfClass(" not in rfns.get("WW Setting", "") or "BP_WW_Settings_C" not in rtxt: fail("WW Setting does not read the page")
    print("VERIFY_COOKED OK %d files" % len(found))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(ALTUI / "scripts/pak11_extract.py"), sys.argv[1], tmp + "/x", "."], check=True,
                       stdout=subprocess.DEVNULL)
        verify(Path(tmp) / "x", tmp)
