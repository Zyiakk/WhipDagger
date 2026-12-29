#!/usr/bin/env python3
"""WhipDagger's assets for BPGen (plan internal design notes, spec
internal design notes).

Stage 0/1: Weapon_WW_Whip, a child of the game's Weapon_Machete (as KillingEdge: the machete's equip, holster, melee frame
stay the game's), and its pickup Item_WW_Whip (child of Item_Machete), AltUI's extra item and weapon tables. The weapon shows
SM_WW_Handle on its ItemComp_Pickable (row name and mesh set in the start hook "on Begin Play", which InteractiveActor_Base
calls by name), held as the machete is held (shape.grip_location, pitch shape.GRIP_PITCH), the dagger SM_WW_Dagger on the
socket Dagger, hidden until the finisher. Get Player Montage answers nothing for "SecondTypeAttack": the middle mouse button
does not throw the whip (Weapon_Base.Second Type Attack plays only a valid montage; internal design notes)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.environ["ALTUI_DEV"], "assets", "gen"), os.path.join(HERE, "..", "..")]
from bpdsl import (G, blueprint, fn, param, var, datatable, write, struct, E_ACTOR, P_ITEM_S, P_WEAPONTBL_S, P_PICKABLE,
                   P_PICKABLE_ACTOR, P_WEAPON, P_MACHETE, P_ITEM_MACHETE, K_MATH, P_CB, P_CPB, SK_FEMALE, animimport, montage, segment,
                   section, notify)
import hashlib, json
from scripts.whip import names as N, shape as S, values as V
from ww_expr import X, VEC
import ww_rope as WR
import ww_settings as WS
import ww_whip as WW

E_SMC = "/Script/Engine.StaticMeshComponent"
E_SCENE = "/Script/Engine.SceneComponent"
E_PRIM = "/Script/Engine.PrimitiveComponent"
K_SYS = "/Script/Engine.KismetSystemLibrary"
SPRITE = "object:/Script/Paper2D.PaperSprite"
MONTAGE = "object:/Script/Engine.AnimMontage"
MONTAGE_IN, MONTAGE_OUT = [param("montage name", "name")], [param("montage", MONTAGE)]
BEGIN = "on Begin Play"
DAGGER = "WWDagger"               # the dagger's StaticMeshComponent (made once in the start hook)
PICK = "WWPick"                   # the ItemComp_Pickable as a StaticMeshComponent (the handle)
ROPEV = "WWRope"                  # the cord (WW_Rope, spawned once in the start hook)


def base(path): return path.rsplit("/", 1)[1]


# ---- kit stand-ins (editor only, never packed): what the kit's Weapon_Base lacks for our overrides (augment skips what is there)
P_ZB = "/Game/Project/Zombie/Zombie_Base"
P_AIC = "/Game/Project/Classes/Controller/AI_Controller"
P_ZC = "/Game/Project/Classes/Controller/Zombie_Controller"
P_CRIT = "/Game/Project/Classes/Struct/CritStruct"
CRIT = "struct:" + P_CRIT
ATTACK_IN = [param("fire holding", "bool"), param("fire triggered", "bool"), param("aiming hold", "bool")]
ATTACK_OUT = [param("successed", "bool")]
CLASS_OUT = [param("class name", "name")]
# the game's signatures (knowledge/api) of everything the whip calls; augment skips what the kit's stand-ins have already
SIG_WEAPON = [fn("Get Weapon Icon", outputs=[param("WeaponIcon", SPRITE)], pure=True),
              fn("is visible", outputs=[param("visible", "bool")], pure=True),
              fn("Attack", ATTACK_IN, ATTACK_OUT), fn("Heavy Attack"),
              fn("Get Weapon Class Name", outputs=CLASS_OUT, pure=True),
              fn("Get Crit Action", [param("zombie", "object:" + P_CB)], [param("ok", "int"), param("data", CRIT)]),
              fn("Tracing Melee Attack", [param("Start", VEC), param("End", VEC), param("Radius", "float"), param("damage", "float"),
                                          param("fwd", VEC)], [param("hit sth", "bool")]),
              fn("Prepare Melee Attack", [param("heavy", "bool")]), fn("Grab"),
              fn("Hit Zombie Without Check", [param("zombie", "object:" + P_CB), param("damage scale", "float")])]
VARS_WEAPON = [var("Owner Character", "object:" + P_CB), var("Weapon Damage", "float"), var("current weapon damage", "float")]
AIC_OBJ = "object:" + P_AIC
SIG_CB = [fn("Is Crouching", outputs=[param("yes", "bool")], pure=True),
          fn("Get Character Group", outputs=[param("group", "name")], pure=True),
          fn("Get AI Controller", outputs=[param("ai controller", AIC_OBJ)], pure=True),
          fn("Play Montage With Type", [param("montage type", "name"), param("flag", "name")]),
          fn("is Npc ?", outputs=[param("yes", "bool")], pure=True),
          # the game declares it on Character_Base (as AltUI's and DeadInline's stubs): the lash at a figure the melee trace does not take,
          # the big-enemy finisher's stabs
          fn("Got Hurt", [param("damage", "float"), param("murderer", "object:" + P_CB), param("force ragdoll", "bool"), param("headshot", "bool")],
             [param("dead", "bool")])]
# "Play Montage" on Character_Player_Base like AltUI and the other mods (the game declares it on Character_Base and overrides it
# there); a second stub of the same name on Character_Base breaks the kit's Character_Player_Base (AltUI build, 2026-12-27)
SIG_CPB = [fn("Play Montage", [param("AnimMontage", "object:/Script/Engine.AnimMontage"), param("StartSectionName", "name")],
              [param("duration", "float")]),
           fn("Decrease Vitality", [param("name", "name")], [param("ok", "bool")]),
           fn("Start Critical Hit", [param("Zombie", "object:" + P_ZB), param("CritStruct", CRIT, ref=True), param("align face to survivor", "bool")]),
           fn("Reset Weapon Hit List"),
           fn("Has This Item", [param("item name", "name")], [param("yes", "bool")], pure=True),
           fn("set animation rate", [param("rate", "float"), param("duration", "float")])]
# CritStruct (the WeaponTypeTable's actions): the game's internal member names, read from its cooked table
CRIT_MEMBERS = [param("playeranimaiton", "object:/Script/Engine.AnimMontage", internal_name="playeranimaiton_2_3F0FF808447FFEFA5C1FFBA43749C8D2"),
                param("zombieanimation", "object:/Script/Engine.AnimMontage", internal_name="zombieanimation_4_994076114D64C66BBB886B9B0F68BC6F"),
                param("distance", "float", internal_name="distance_8_55B08ED94BC5754189AF75804D9516E9")]


def stubs():
    return [struct(P_CRIT, CRIT_MEMBERS),
            blueprint(P_WEAPON, mode="augment", functions=SIG_WEAPON, variables=VARS_WEAPON),
            # "Is Alive ?" must not be on this stand-in: the kit's Zombie_Base and Jodi stand-ins (other mods) define their own, and
            # the cook fails on the clash (2026-12-27); "Play Montage" lives on Character_Player_Base (above); the remove takes out
            # what earlier builds had added
            blueprint(P_CB, mode="augment", functions=SIG_CB, variables=[var("Health", "float")], remove_functions=["Is Alive ?", "Play Montage"]),
            blueprint(P_CPB, mode="augment", functions=SIG_CPB,
                      variables=[var("in hand weapon", "object:" + P_WEAPON), var("Zombie Biting", "object:" + P_CB),
                                 var("is paralleled animation playing", "bool")]),
            blueprint(P_AIC, mode="augment", functions=[fn("change think time", [param("delay", "float")]), fn("Get Hit Through Bitting")]),
            blueprint(P_ZC, mode="augment", functions=[fn("Start Busy")])]


# ---- shared pieces
def pickable(x):
    """The actor's ItemComp_Pickable as a StaticMeshComponent (pure)."""
    pk = x.call(E_ACTOR, "GetComponentByClass", self=x.me(), ComponentClass=P_PICKABLE)
    c = x.nid("pc"); x.g.cast(c, E_SMC, pk, pure=True)
    return "@%s.AsStatic Mesh Component" % c


def set_model(g, row, mesh):
    """Every ItemComp_Pickable of the actor: Item Name = row, static mesh = mesh. Returns the loop's id (as HellsingJackal)."""
    g.self_("me")
    g.call("cs", E_ACTOR, "K2_GetComponentsByClass", inp={"self": "@me.self", "ComponentClass": P_PICKABLE})
    g.foreach("fe", "@cs.ReturnValue")
    g.cast("cp", P_PICKABLE, "@fe.Array Element", pure=False, miss="ignore")
    comp = "@cp.AsItem Comp Pickable"
    g.set("sn", "Item Name", cls=P_PICKABLE, inp={"self": comp, "Item Name": N.ROW})
    g.call("sm", E_SMC, "SetStaticMesh", inp={"self": comp, "NewMesh": N.obj(mesh)})
    g.chain("fe", "cp", "sn", "sm")
    return "fe"


def add_comp(x, store, mesh, parent, socket):
    """Exec steps: a new StaticMeshComponent with `mesh` kept in `store`, no collision, no shadow, snapped onto parent's socket."""
    g = x.g
    al = x.nid("al"); g.call(al, E_ACTOR, "AddComponentByClass", inp={"self": x.me(), "Class": E_SMC, "bManualAttachment": "true",
        "RelativeTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"), "bDeferredFinish": "false"})
    ac = x.nid("ac"); g.cast(ac, E_SMC, "@%s.ReturnValue" % al, pure=True)
    steps = [al, x.setv(store, "@%s.AsStatic Mesh Component" % ac)]
    comp = x.var(store)
    steps += [x.do(E_SMC, "SetStaticMesh", self=comp, NewMesh=N.obj(mesh)),
              x.do(E_PRIM, "SetCollisionProfileName", self=comp, InCollisionProfileName="NoCollision", bUpdateOverlaps="false"),
              x.do(E_PRIM, "SetCastShadow", self=comp, NewCastShadow="false"),
              x.do(E_SCENE, "K2_AttachToComponent", self=comp, Parent=parent, SocketName=socket, LocationRule="SnapToTarget",
                   RotationRule="SnapToTarget", ScaleRule="KeepRelative", bWeldSimulatedBodies="false")]
    return steps


# ---- the weapon
def f_weapon_name():
    """The row name, even before the start hook ran (Pale Dragon / KillingEdge name_fn)."""
    g = G(); g.lit_name("nm", N.ROW); g.link("nm.ReturnValue", "return.name"); g.chain("entry", "return")
    return fn("Get Weapon Name", outputs=[param("name", "name")], pure=True, graph=g, override=True)


def f_weapon_icon():
    """HUD bottom right and the weapon wheel: our white silhouette instead of the machete's."""
    g = G(); g.n("r", "return", inp={"WeaponIcon": N.obj(N.SP_HUD)}); g.chain("entry", "r")
    return fn("Get Weapon Icon", outputs=[param("WeaponIcon", SPRITE)], pure=True, graph=g, override=True)


def begin_steps(x):
    """The weapon's start (after the row name and mesh): the handle where the machete's grip sits under the bone (relative
    location and pitch of shape; the rotator is wired, a "(Pitch=..)" literal cooks as zero), kept in WWPick; the dagger on the
    socket Dagger, hidden (stage 5 shows it for the finisher)."""
    pk = pickable(x)
    gx, gy, gz = S.grip_location()
    rot = x.m("MakeRotator", Roll="0.0", Pitch=repr(float(S.GRIP_PITCH)), Yaw="0.0")
    steps = [x.setv(PICK, pk),
             x.do(E_SCENE, "K2_SetRelativeLocationAndRotation", self=x.var(PICK), NewLocation="(X=%s,Y=%s,Z=%s)" % (gx, gy, gz),
                  NewRotation=rot, bSweep="false", bTeleport="true")]
    have = x.br(x.call(K_SYS, "IsValid", Object=x.var(DAGGER)))
    make = add_comp(x, DAGGER, N.SM_DAGGER, x.var(PICK), "Dagger")
    hide = x.do(E_SCENE, "SetVisibility", self=x.var(DAGGER), bNewVisibility="false", bPropagateToChildren="false")
    x.g.chain(have + ":else", *make, hide)
    x.hide_id = hide
    # the cord: spawned once, told its handle and whip; it starts hanging from the handle on its first visible tick
    rv = x.br(x.call(K_SYS, "IsValid", Object=x.var(ROPEV)))
    sp = x.nid("sp")
    x.g.n(sp, "spawn", cls=N.cls(WR.ROPE), inp={"SpawnTransform": x.call(E_ACTOR, "GetTransform", self=x.me())})
    ropes = [sp, x.setv(ROPEV, "@%s.ReturnValue" % sp), x.setv("Pick", x.var(PICK), cls=WR.ROPE, obj=x.var(ROPEV)),
             x.setv("Whip", x.me(), cls=WR.ROPE, obj=x.var(ROPEV)), x.setv("Dagger", x.var(DAGGER), cls=WR.ROPE, obj=x.var(ROPEV))]
    x.g.chain(rv + ":else", *ropes)
    return steps + [have], rv


def f_begin_play():
    g = G(); x = X(g, "bp")
    fe = set_model(g, N.ROW, N.SM_HANDLE)
    steps, rv = begin_steps(x)
    g.chain("entry", fe)
    g.chain("fe:Completed", *steps)
    g.chain(steps[-1] + ":then", rv)                   # dagger there already: on to the cord
    g.chain(x.hide_id, rv)                              # dagger just made: on to the cord too
    return fn(BEGIN, graph=g)


def f_player_montage():
    """SecondTypeAttack (middle mouse: throw the weapon) -> nothing, so Weapon_Base.Second Type Attack does nothing; every other
    name the machete's own (the parent call binds to Weapon_Machete_C:Get Player Montage: AltUI's stub declares the override,
    KillingEdge's finding)."""
    g = G()
    g.call("eq", K_MATH, "EqualEqual_NameName", inp={"A": "@entry.montage name", "B": "SecondTypeAttack"}); g.branch("b", "@eq.ReturnValue")
    g.n("none", "return")
    g.n("sup", "call_parent", function="Get Player Montage", cls=P_MACHETE, inp={"montage name": "@entry.montage name"})
    g.n("rp", "return_new"); g.link("sup.montage", "rp.montage")
    g.chain("entry", "b", "none"); g.chain("b:else", "sup", "rp")
    return fn("Get Player Montage", MONTAGE_IN, MONTAGE_OUT, graph=g, override=True)


def f_attack():
    """Always "struck": with false Jodi.Update Action would try Crit and then Heavy Attack (forschung section 2). A left click goes to
    the cord (lash, or the finisher while a wrapped target staggers)."""
    g = G(); x = X(g, "at")
    ok = x.br(x.and_("@entry.fire triggered", x.call(K_SYS, "IsValid", Object=x.var(ROPEV))))
    call = x.nid("lc"); g.call(call, WR.ROPE, "WW Left Click", inp={"self": x.var(ROPEV)})
    r = x.ret(successed="true")
    g.chain("entry", ok); g.chain(ok + ":then", call, r); g.chain(ok + ":else", r)
    return fn("Attack", ATTACK_IN, ATTACK_OUT, graph=g, override=True)


def f_heavy():
    """Nothing: the right button throws the cord (WW_Rope reads it)."""
    return fn("Heavy Attack", graph=G(), override=True)


def f_class_name():
    """WeaponTypeTable row for the executions: "Knife" during the finisher (the game's dagger executions), else the machete's."""
    g = G(); x = X(g, "cn")
    on = x.and_(x.call(K_SYS, "IsValid", Object=x.var(ROPEV)), x.var("FinisherOn", WR.ROPE, x.var(ROPEV)))
    k = x.nid("lk"); g.lit_name(k, "Knife"); h = x.nid("lh"); g.lit_name(h, "Hatchet")
    b0 = x.br(on)
    g.chain("entry", b0)
    g.chain(b0 + ":then", x.ret(**{"class name": "@%s.ReturnValue" % k}))
    g.chain(b0 + ":else", x.ret(**{"class name": "@%s.ReturnValue" % h}))
    return fn("Get Weapon Class Name", outputs=CLASS_OUT, graph=g, pure=True, override=True)


def weapon_vars():
    return [var(DAGGER, "object:" + E_SMC), var(PICK, "object:" + E_SMC), var(ROPEV, "object:" + WR.ROPE)]


def weapon_functions():
    return [f_weapon_name(), f_weapon_icon(), f_begin_play(), f_player_montage(), f_attack(), f_heavy(), f_class_name()]


def weapon():
    return blueprint(N.WEAPON, P_MACHETE, variables=weapon_vars(), functions=weapon_functions())


# ---- the pickup
def f_item_begin_play():
    """The game's first (physics, pick component), then our row name and the coiled whip on the ItemComp_Pickable."""
    g = G()
    g.n("sup", "call_parent", function=BEGIN, cls=P_PICKABLE_ACTOR)
    fe = set_model(g, N.ROW, N.SM_COILED)
    g.chain("entry", "sup", fe)
    return fn(BEGIN, graph=g, override=True)


def item():
    return blueprint(N.ITEM, P_ITEM_MACHETE, functions=[f_item_begin_play()])


# ---- tables
CAPTION = "Whip Dagger"
DESCRIPTION = ("A black braided bullwhip, 3.5 m. Only the tip strikes hard: keep your distance. Right click wraps an enemy's "
               "neck and yanks it to you; while it staggers, a left click finishes it with the dagger in the pommel.")


def tables():
    whip_item = dict(Caption=CAPTION, Description=DESCRIPTION, Weight=60, IsConsumable=True, NumberOfPick=1, ItemClass="NewEnumerator3",
                     Flag=0, Icon=N.obj(N.T_ICON), HyperBoxGroup="Weapon", Tag="MeleeWeapon", ActorClass=N.cls(N.ITEM),
                     InteractiveClass=N.cls(N.WEAPON), UnequipWeapon=True, DefaultShortcutGroup=0, Price=110, Level=1)
    # Icon: the score screen (StatisticRow_Weapon) takes the weapon picture from this WeaponTable row
    whip = dict(Ammo="None", DefaultMagSize=0, Flag=0, AmmoBoxSize=0, Icon=N.obj(N.SP_HUD))
    return [
        datatable(N.ROOT + "/TKA_Mod_Table", "/Game/Project/Tables/DLC_Struct",
                  rows={N.MOD: dict(Caption=CAPTION, Desc="A bullwhip with a dagger in the pommel", Version=.1, Tables=[])}),
        datatable(N.ROOT + "/Mod_ExtraItemTable", P_ITEM_S, rows={N.ROW: whip_item}),
        datatable(N.ROOT + "/Mod_ExtraWeaponTable", P_WEAPONTBL_S, rows={N.ROW: whip}),
    ]


ANIMDATA = os.path.join(HERE, "..", "anims", "ww_anims.json")
FBX_DIR = "../build/anims"          # relative to assets/ (BPGen's base dir); written by tools/blender/ww_anims.py
ANIMS = N.ROOT + "/Anims"
MONTAGES = {"Lash": N.AM_LASH, "LashCrouch": N.AM_LASH_CROUCH, "Throw": N.AM_THROW, "Yank": N.AM_YANK}


def fbx_sha1(name):
    p = os.path.join(HERE, "..", FBX_DIR, name)
    if not os.path.exists(p): return None
    with open(p, "rb") as stream: return hashlib.sha1(stream.read()).hexdigest()


def animations():
    """The four sequences (FBX, curves, the grunt) and a montage each (one segment, section Default, the game's melee slot)."""
    data = json.load(open(ANIMDATA)); out = []
    for sid, q in data["sequences"].items():
        notes = [notify(n["time"], n.get("class"), duration=n.get("duration"), values=n.get("values"), track=n.get("track")) for n in q["sequence_notifies"]]
        seq = ANIMS + "/" + q["asset"]
        out.append(animimport(seq, SK_FEMALE, FBX_DIR + "/" + q["fbx"], fbx_sha1=fbx_sha1(q["fbx"]), curves=q["curves"], notifies=notes))
    for sid, q in data["sequences"].items():
        out.append(montage(MONTAGES[sid], SK_FEMALE, data["slot"], [segment(ANIMS + "/" + q["asset"], 0.0, q["length"])],
                           sections=[section("Default", 0)], blend_in=0.15, blend_out=0.25))
    return out


def build():
    """Stand-ins first, then the classes, then the tables (a class a table names must exist when the table is written, or it
    is cooked as null - KillingEdge)."""
    log = [blueprint(N.SG_LOG, "/Script/Engine.SaveGame", variables=[var("Lines", "string", container="array")])] if WW.LOG else []
    return animations() + stubs() + [WS.save_game(), WS.settings_bp()] + log + [WR.rope_class(), weapon(), item()] + tables() + WS.page_tables()


GEN = "95_whipdagger.json"

if __name__ == "__main__":
    write(os.path.join(HERE, "..", GEN), build())
