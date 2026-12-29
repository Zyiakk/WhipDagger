"""The whip's game logic (stages 3-5, plan Tasks 8-10), on WW_Rope: the cord actor ticks always (also during our montages, when the
game does not call the weapon's Attack), knows the cord and needs of the whip only the game's Weapon_Base functions; the weapon
only hands on the left click (WW Left Click). All rules from the spec and internal design notes:

State 0 idle, 1 lash, 2 throw, 3 wrapped (yank, stagger), 4 finisher.
Lash / throw: the montage (Character_Player_Base.Play Montage) and the guided cord of rope.Lash: wind (loop pose phi 0, guide ramping up
  over WIND_TIME), strike (phi = u ** STRIKE_EXP), free (FOLLOW_TIME of a fading lead to the rest pose). The direction: the camera
  (pitch clamped to LASH_PITCH_MIN..MAX, crouched LASH_PITCH_MIN_CROUCH), the throw at its target's neck from where the handle's tip
  is at the crack (assets/anims/ww_handle_paths.json), taken again when the strike starts.
Crack (first free step, tip faster than CRACK_SPEED): the crack sound at the tip; then (also without the crack) the hits: zombies (all
  of them, a knocked-down ragdoll too, by the pelvis) in the cone (LASH_CONE) by
  horizontal centre distance, SweetFrom..SweetTo full (Weapon Damage x LASH_DAMAGE x Damage %), nearer NEAR_DAMAGE, further none,
  through the game's Weapon_Base.Tracing Melee Attack (damage, blood, sound, reaction as the machete's).
Throw end: a target in SweetFrom..WRAP_TO that may be wrapped (zombies; big ones, AltUI followers, NPCs only by the settings; only
  with a neck_01 bone) gets the helix (rope.Wrap: contact = the point nearest the neck, up to WRAP_POINTS after it, at least
  WRAP_MIN_POINTS, joining over WRAP_TIME, following the bone), then the yank montage and after YANK_DELAY LaunchCharacter in a
  short arc to PULL_STOP in front of Jodi, the stagger (Zombie_Controller.Start Busy, change think time, NoDamageKnock/KnockBack
  without damage) for Stagger time. Else the throw is a lash.
Finisher (left click while it staggers, within FINISH_RANGE): FinisherOn (the weapon then answers "Knife" to Get Weapon Class
  Name), Weapon_Base.Get Crit Action, Character_Player_Base.Start Critical Hit and Decrease Vitality("Crit") as Jodi.Crit does;
  the dagger snaps out of the pommel (DAGGER_OUT) with a click, the handle turned in the fist so the dagger points where the knife's
  blade does; after FINISH_TIME it slides back (DAGGER_IN)."""
import json, math, os
from bpdsl import G, fn, param, var, K_MATH, K_ARR, E_ACTOR
from ww_bp import B, VEC
from scripts.whip import names as N, shape as S, values as V, rope as R

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E_SMC = "/Script/Engine.StaticMeshComponent"
E_SCENE = "/Script/Engine.SceneComponent"
E_CHAR = "/Script/Engine.Character"
E_CAPS = "/Script/Engine.CapsuleComponent"
E_AUDIO = "/Script/Engine.AudioComponent"
K_SYS = "/Script/Engine.KismetSystemLibrary"
K_GS = "/Script/Engine.GameplayStatics"
K_STR = "/Script/Engine.KismetStringLibrary"
P_WEAPON = "/Game/Project/Actors/Weapons/Weapon_Base"
P_CB = "/Game/Project/Classes/Character_Base"
P_CPB = "/Game/Project/Classes/Character_Player_Base"
P_ZB = "/Game/Project/Zombie/Zombie_Base"
P_AIC = "/Game/Project/Classes/Controller/AI_Controller"
P_ZC = "/Game/Project/Classes/Controller/Zombie_Controller"
P_CRIT = "/Game/Project/Classes/Struct/CritStruct"
NP = V.ROPE_N; LAST = NP - 1
# WHIPDAGGER_LOG=1: a test build writes what the lash, the throw and the wrap decide to Saved/SaveGames/WhipDagger_Log.sav
# (a SaveGame, one string per line; `strings` reads it). A Shipping game writes no log and PrintString is compiled out.
LOG = os.environ.get("WHIPDAGGER_LOG") == "1"
FN = {k: "WW " + k for k in ("Log", "Left Click", "Begin", "Aim", "Guide", "Loop Pose", "Rest Pose", "Before Step", "After Step", "Crack",
                              "Hit Zone", "Throw End", "Wrap Step", "Release", "Yank", "Knock", "Finisher", "Counter", "Frame", "Input", "Find Target",
                              "Can Wrap", "Setting", "Neck", "Owner", "View Fwd")}
STATE_IDLE, STATE_LASH, STATE_THROW, STATE_WRAP, STATE_FINISH = range(5)
TOTAL = (NP - 1) * V.ROPE_SEG
LOOP_FLAT = TOTAL - math.pi * V.LOOP_RADIUS
# the handle's tip at the crack, actor space (x forward, y right, z from the floor): the throw aims from there (ww_anims.py)
_P = json.load(open(os.path.join(REPO, "assets", "anims", "ww_handle_paths.json")))["paths"]
HANDLE_THROW = _P["Throw"][int(round((V.WIND_TIME + V.STRIKE_TIME) / V.SUBSTEP))]
# the handle turned in the fist for the finisher: half a turn about its own X, then moved so the dagger's root (handle z -HAND_Z -
# CAP_LEN, after the turn +) sits where the knife's blade starts (about +8 cm up the bone; forschung section 4)
_shift = 8.0 - (S.HAND_Z + S.CAP_LEN)
_p = math.radians(S.GRIP_PITCH)
FINISH_LOC = (round(S.MACHETE_GRIP_POINT[0] - math.sin(_p) * _shift, 3), 0.0, round(S.MACHETE_GRIP_POINT[2] + math.cos(_p) * _shift, 3))


def whip_vars():
    return [var("State", "int"), var("PhaseT", "float"), var("FreeAt", "float"), var("FirstFree", "bool"), var("Struck", "bool"),
            var("Crouched", "bool"), var("Fwd", VEC), var("Up", VEC), var("Target", "object:" + P_CB), var("WrapContact", "int"),
            var("WrapCount", "int"), var("WrapT", "float"), var("WrapToward", VEC), var("Yanked", "bool"), var("YankAt", "float"),
            var("StaggerEnd", "float"), var("WrapR", "float"), var("WrapD", "float"), var("WrapK", "float"),
            var("Knocked", "bool"), var("FinisherOn", "bool"), var("FinT0", "float"), var("RightLast", "bool"), var("RmbAt", "float", default="-10.0"),
            var("LeftLast", "bool"), var("LmbAt", "float", default="-10.0"), var("CounterOn", "bool"), var("CounterKilled", "bool"),
            var("CounterMon", "object:/Script/Engine.AnimMontage"), var("CounterKill", "float"), var("CounterZ", "object:" + P_CB),
            var("CounterT0", "float"), var("CounterOwn", "bool"), var("CounterKnife", "bool"), var("BiteLast", "bool"), var("HeldLast", "bool"),
            var("BiteWhip", "bool"), var("FinBigZ", "object:" + P_CB), var("FinBigStep", "int"),
            var("Dagger", "object:" + E_SMC), var("Hiss", "object:" + E_AUDIO),
            # an FKey literal on a pin cooks empty (seen in another of our weapon mods); a variable default cooks as {KeyName: ...}
            var("RmbKey", "struct:/Script/InputCore.Key", default="RightMouseButton"),
            var("LmbKey", "struct:/Script/InputCore.Key", default="LeftMouseButton")] \
        + ([var("LogSave", "object:" + N.SG_LOG), var("WrapLogAt", "float"), var("FinLogTo", "float"),
                      var("FinTgt", "object:" + P_CB), var("BiteLogAt", "float")] if LOG else [])


def fstr(b, f): return b.call(K_STR, "Conv_FloatToString", InFloat=f)
def bstr(b, v): return b.call(K_STR, "Conv_BoolToString", InBool=v)
def istr(b, i): return b.call(K_STR, "Conv_IntToString", InInt=i)
def ostr(b, o): return b.call(K_SYS, "GetObjectName", Object=o)


def s_log(b, *parts):
    """A WW Log statement (only in a WHIPDAGGER_LOG build; else None, which seq() skips): parts are literal strings or pins."""
    if not LOG: return None
    expr = parts[0]
    for q in parts[1:]: expr = b.call(K_STR, "Concat_StrStr", A=expr, B=q)
    return b.s_self(FN["Log"], text=expr)


def f_log(temps):
    """Appends one line ("<game time> <text>") and writes the file at once, so the last line survives a crash. The first line of a
    cord actor (each level, each game start) loads the file and goes on after it (ww-test-2/3: a new level overwrote the log of
    the earlier ones) behind a header with the level's name."""
    g = G(); b = B(g, "lg", temps)
    ex = b.nid("ex"); g.call(ex, K_GS, "DoesSaveGameExist", inp={"SlotName": N.LOG_SLOT, "UserIndex": "0"})
    ld = b.nid("ld"); g.call(ld, K_GS, "LoadGameFromSlot", inp={"SlotName": N.LOG_SLOT, "UserIndex": "0"})
    mk = b.nid("mk"); g.call(mk, K_GS, "CreateSaveGameObject", inp={"SaveGameClass": N.cls(N.SG_LOG)})    # an exec node
    sg, _ = cast(b, N.SG_LOG, "@%s.ReturnValue" % mk, "SG WW Log")
    sl, slok = cast(b, N.SG_LOG, "@%s.ReturnValue" % ld, "SG WW Log")
    line = b.call(K_STR, "Concat_StrStr", A=fstr(b, now(b)), B=b.call(K_STR, "Concat_StrStr", A=" ", B="@entry.text"))
    lv = b.nid("lv"); g.call(lv, K_GS, "GetCurrentLevelName", inp={"bRemovePrefixString": "true"})    # an exec node
    head = b.call(K_STR, "Concat_StrStr", A="=== level ", B="@%s.ReturnValue" % lv)
    lines = lambda: b.var("Lines", cls=N.SG_LOG, obj=b.var("LogSave"))
    b.body(b.s_if(b.not_(b.call(K_SYS, "IsValid", Object=b.var("LogSave"))),
                  [b.s_node(ex), b.s_if("@%s.ReturnValue" % ex, [b.s_node(ld), b.s_if(slok, [b.s_set("LogSave", sl)])]),
                   b.s_if(b.not_(b.call(K_SYS, "IsValid", Object=b.var("LogSave"))), [b.s_node(mk), b.s_set("LogSave", sg)]),
                   b.s_node(lv), b.s_do(K_ARR, "Array_Add", TargetArray=lines(), NewItem=head)]),
           b.s_do(K_ARR, "Array_Add", TargetArray=b.var("Lines", cls=N.SG_LOG, obj=b.var("LogSave")), NewItem=line),
           b.s_do(K_GS, "SaveGameToSlot", SaveGameObject=b.var("LogSave"), SlotName=N.LOG_SLOT, UserIndex="0"))
    return fn(FN["Log"], [param("text", "string")], graph=g)


def now(b): return b.call(K_GS, "GetTimeSeconds")


def owner(b): return b.var("Owner Character", cls=P_WEAPON, obj=b.var("Whip"))


def cast(b, cls, obj, pin):
    i = b.nid("ca"); b.g.cast(i, cls, obj, pure=True); return "@%s.As%s" % (i, pin), "@%s.bSuccess" % i


def setting(b, key): return b.self_fn(FN["Setting"], out="Value", Key=key)


def f_setting(temps):
    """WW Setting(Key) -> the value: the AltUI page (ww_settings.py), else the defaults of values.SETTINGS."""
    import ww_settings
    return ww_settings.f_rope_setting()


def f_view_fwd(temps):
    """Where she aims: for the player's whip the camera's pitch and the yaw from Jodi to the point on the camera's ray AIM_DIST
    ahead of her (the camera sits over her shoulder; parallel to its ray the tip passed the crosshair by that offset, and a target
    close under the crosshair lay outside the hit cone, ww-test-1); the owner's rotation otherwise (a follower's)."""
    g = G(); b = B(g, "vf", temps)
    pc = b.call(K_GS, "GetPlayerPawn", PlayerIndex="0")
    mine = b.m("EqualEqual_ObjectObject", A=pc, B=owner(b))
    cam = b.call(K_GS, "GetPlayerCameraManager", PlayerIndex="0")
    rc = b.call("/Script/Engine.PlayerCameraManager", "GetCameraRotation", self=cam)
    cl = b.call("/Script/Engine.PlayerCameraManager", "GetCameraLocation", self=cam)
    me = b.loc(owner(b))
    aim = b.vadd(cl, b.vmul(b.m("GetForwardVector", InRot=rc), b.add(b.dist2d(cl, me), V.AIM_DIST)))
    i = b.nid("br"); g.call(i, K_MATH, "BreakRotator", inp={"InRot": rc})
    ry = b.m("MakeRotator", Roll="0.0", Pitch="@%s.Pitch" % i, Yaw=b.yaw_of(b.m("FindLookAtRotation", Start=me, Target=aim)))
    ra = b.call(E_ACTOR, "K2_GetActorRotation", self=owner(b))
    g.chain("entry", b.ret(Rot=b.m("SelectRotator", A=ry, B=ra, bPickA=mine)))
    return fn(FN["View Fwd"], outputs=[param("Rot", "struct:/Script/CoreUObject.Rotator")], graph=g, pure=True)


def neck_points(b, tgt):
    """(centre, axis) of the wrap on tgt: half way neck_01 -> head; a crawler (group Crawler): spine_03 -> neck_01."""
    mesh = b.var("Mesh", cls=E_CHAR, obj=tgt)
    crawl = b.m("EqualEqual_NameName", A=b.call(P_CB, "Get Character Group", out="group", self=tgt), B="Crawler")
    a = b.vsel(crawl, b.call(E_SCENE, "GetSocketLocation", self=mesh, InSocketName="spine_03"), b.call(E_SCENE, "GetSocketLocation", self=mesh, InSocketName="neck_01"))
    c = b.vsel(crawl, b.call(E_SCENE, "GetSocketLocation", self=mesh, InSocketName="neck_01"), b.call(E_SCENE, "GetSocketLocation", self=mesh, InSocketName="head"))
    return b.vmul(b.vadd(a, c), 0.5), b.normal(b.vsub(c, a))


def neck_radius(b, tgt):
    """The helix radius on tgt: NECK_RADIUS of its body mesh + WRAP_CLEAR, at least WRAP_RADIUS."""
    mesh = b.var("Mesh", cls=E_CHAR, obj=tgt)
    name = ostr(b, b.var("SkeletalMesh", cls="/Script/Engine.SkinnedMeshComponent", obj=mesh))
    r = repr(V.WRAP_RADIUS)
    for k, v in sorted(V.NECK_RADIUS.items()):
        r = b.sel(b.call(K_STR, "EqualEqual_StriStri", A=name, B=k), max(V.WRAP_RADIUS, v + V.WRAP_CLEAR), r)
    return r


def f_neck(temps):
    g = G(); b = B(g, "nk", temps)
    c, ax = neck_points(b, "@entry.Char")
    g.chain("entry", b.ret(Center=c, Axis=ax, Radius=neck_radius(b, "@entry.Char")))
    return fn(FN["Neck"], [param("Char", "object:" + P_CB)], [param("Center", VEC), param("Axis", VEC), param("Radius", "float")],
              graph=g, pure=True)


def who(b, c):
    """(zombie, AltUI follower, other NPC) of the figure c: followers by the class name (BP_AltUIFollower, no fixed reference to
    AltUI), NPCs by is Npc ?, never Jodi."""
    name = b.call(K_SYS, "GetClassDisplayName", Class=b.call("/Script/Engine.GameplayStatics", "GetObjectClass", Object=c))
    _, is_z = cast(b, P_ZB, c, "Zombie Base")
    fol = b.call(K_STR, "Contains", SearchIn=name, Substring="AltUIFollower", bUseCase="false", bSearchFromEnd="false")
    npc = b.and_(b.not_(fol), b.call(P_CB, "is Npc ?", out="yes", self=c), b.not_(is_z))
    return is_z, fol, npc, name


def may_hit(b, c):
    """A lash hurts zombies always, followers and NPCs when they may be wrapped (owner, ww-test-offen 7: with Wrap on also the
    lash), never Jodi."""
    is_z, fol, npc, _ = who(b, c)
    on = lambda k: b.gt(setting(b, k), 0.5)
    notme = b.m("NotEqual_ObjectObject", A=c, B=owner(b))
    return b.and_(notme, b.or_(is_z, b.and_(fol, on("WrapFollowers")), b.and_(npc, on("WrapNPCs"))))


def f_can_wrap(temps):
    """May this figure be wrapped: a neck bone; zombies (big ones only with WrapBig); AltUI followers with WrapFollowers; other NPCs
    with WrapNPCs; nobody else (Jodi)."""
    g = G(); b = B(g, "cw", temps)
    c = "@entry.Char"
    mesh = b.var("Mesh", cls=E_CHAR, obj=c)
    neck = b.call(E_SCENE, "DoesSocketExist", self=mesh, InSocketName="neck_01")
    is_z, fol, npc, name = who(b, c)
    big = b.or_(*[b.call(K_STR, "Contains", SearchIn=name, Substring=n, bUseCase="false", bSearchFromEnd="false") for n in V.BIG_ENEMIES])
    on = lambda k: b.gt(setting(b, k), 0.5)
    zok = b.and_(is_z, b.or_(b.not_(big), on("WrapBig")))
    fok = b.and_(fol, on("WrapFollowers"))
    nok = b.and_(npc, on("WrapNPCs"))
    alive = b.gt(b.var("Health", cls=P_CB, obj=c), 0.0)
    notme = b.m("NotEqual_ObjectObject", A=c, B=owner(b))
    g.chain("entry", b.ret(Yes=b.and_(neck, alive, notme, b.or_(zok, fok, nok))))
    return fn(FN["Can Wrap"], [param("Char", "object:" + P_CB)], [param("Yes", "bool")], graph=g, pure=True)


def f_find_target(temps):
    """The nearest figure that may be wrapped, in the cone ahead (horizontal), WRAP_FROM..TARGET_TO from Jodi's centre (it may
    still walk in while she throws; Throw End decides by WRAP_FROM..WRAP_TO)."""
    g = G(); b = B(g, "ft", temps)
    best, bd = b.tv("Wt_best", "object:" + P_CB), b.tv("Wt_bd", "float")
    me = owner(b)
    # all figures, not a pawn overlap: AltUI followers were never found by it (ww-test-offen 7); Ragnarok finds its targets so too
    ov = b.nid("ov"); g.call(ov, K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(P_CB)})
    fe = b.nid("fe"); g.foreach(fe, "@%s.OutActors" % ov)
    c, ok = cast(b, P_CB, "@%s.Array Element" % fe, "Character Base")
    fwd = b.m("GetForwardVector", InRot=b.m("MakeRotator", Roll="0.0", Pitch="0.0", Yaw=b.yaw_of(b.self_fn(FN["View Fwd"], out="Rot"))))
    d = b.dist2d(b.loc(me), b.loc(c))
    dirn = b.normal(b.m("Multiply_VectorVector", A=b.vsub(b.loc(c), b.loc(me)), B=b.vec(1, 1, 0)))
    incone = b.gt(b.dot(dirn, fwd), math.cos(math.radians(V.LASH_CONE)))
    good = b.and_(ok, b.self_fn(FN["Can Wrap"], out="Yes", Char=c), incone, b.ge(d, V.WRAP_FROM), b.le(d, V.TARGET_TO),
                  b.lt(d, b.var(bd)))
    body = b.seq(s_log(b, "find ", ostr(b, c), " d=", fstr(b, d), " dot=", fstr(b, b.dot(dirn, fwd)), " wrap=",
                       bstr(b, b.self_fn(FN["Can Wrap"], out="Yes", Char=c))),
                 b.s_if(good, [b.s_set(best, c), b.s_set(bd, d)]))
    g.chain(fe, body.entry)
    start = b.seq(b.s_set(best, "None"), b.s_set(bd, 1.0e9))
    g.chain("entry", start.entry); g.chain(start.exits[0], ov); g.chain(ov, fe)
    r = b.ret(Target=b.var(best)); g.chain(fe + ":Completed", r)
    return fn(FN["Find Target"], outputs=[param("Target", "object:" + P_CB)], graph=g)


def f_aim(temps):
    """Fwd and Up of the guided cord: the camera's direction, pitch clamped (crouched: LASH_PITCH_MIN_CROUCH); for a throw with a
    target at its neck from where the handle's tip is at the crack."""
    g = G(); b = B(g, "am", temps)
    rot = b.self_fn(FN["View Fwd"], out="Rot")
    i = b.nid("br"); g.call(i, K_MATH, "BreakRotator", inp={"InRot": rot})
    lo = b.sel(b.var("Crouched"), V.LASH_PITCH_MIN_CROUCH, V.LASH_PITCH_MIN)
    pitch = b.m("FClamp", Value="@%s.Pitch" % i, Min=lo, Max=repr(V.LASH_PITCH_MAX))
    look = b.m("GetForwardVector", InRot=b.m("MakeRotator", Roll="0.0", Pitch=pitch, Yaw="@%s.Yaw" % i))
    me = owner(b)
    caps = b.var("CapsuleComponent", cls=E_CHAR, obj=me)
    hh = b.call(E_CAPS, "GetScaledCapsuleHalfHeight", self=caps)
    hx, hy, hz = HANDLE_THROW
    handle = b.m("TransformLocation", T=b.call(E_ACTOR, "GetTransform", self=me), Location=b.vec(hx, hy, b.sub(hz, hh)))
    neck = b.self_fn(FN["Neck"], out="Center", Char=b.var("Target"))
    throw = b.and_(b.eqi(b.var("State"), STATE_THROW), b.call(K_SYS, "IsValid", Object=b.var("Target")))
    f = b.vsel(throw, b.normal(b.vsub(neck, handle)), look)
    fz = b.tv("Wt_f")
    up = b.normal(b.vsub(b.vec(0, 0, 1), b.vmul(b.var(fz), b.dot(b.vec(0, 0, 1), b.var(fz)))))
    b.body(b.s_set(fz, f), b.s_set("Fwd", b.var(fz)), b.s_set("Up", up))
    return fn(FN["Aim"], graph=g)


def f_loop_pose(temps):
    """rope.loop_pose(handle = Anchor, Fwd, Up, Phi) into RopeT."""
    g = G(); b = B(g, "lp", temps)
    r = V.LOOP_RADIUS
    a = lambda: b.mul("@entry.Phi", LOOP_FLAT)
    base = lambda: b.vadd("@entry.Anchor", b.vmul(b.var("Fwd"), a()))
    def body(i):
        s = b.mul(b.i2f(i), V.ROPE_SEG)
        p1 = b.vadd("@entry.Anchor", b.vmul(b.var("Fwd"), s))
        ang = b.div(b.sub(s, a()), r)
        c = b.vadd(base(), b.vmul(b.var("Up"), r))
        p2 = b.vsub(b.vadd(c, b.vmul(b.var("Fwd"), b.mul(r, b.m("Sin", A=ang)))), b.vmul(b.var("Up"), b.mul(r, b.m("Cos", A=ang))))
        p3 = b.vsub(b.vadd(base(), b.vmul(b.var("Up"), 2 * r)), b.vmul(b.var("Fwd"), b.sub(b.sub(s, a()), math.pi * r)))
        p = b.vsel(b.le(s, a()), p1, b.vsel(b.le(s, b.add(a(), math.pi * r)), p2, p3))
        return [b.s_aset("RopeT", i, p)]
    b.body(b.s_for(0, LAST, body))
    return fn(FN["Loop Pose"], [param("Anchor", VEC), param("Phi", "float")], graph=g)


def f_rest_pose(temps):
    """The follow-through's lead (rope.rest_pose): from the handle forward and down to the floor, then lying on along Fwd."""
    g = G(); b = B(g, "rp", temps)
    fx, fy, _ = b.brk(b.var("Fwd"))
    _, _, az = b.brk("@entry.Anchor")
    floor = b.fmax(b.add(b.get("RopeFloor", 1), V.ROPE_RADIUS), b.sub(az, 300.0))
    d = b.normal(b.vec(b.mul(fx, 0.5), b.mul(fy, 0.5), -1.0))
    flat = b.normal(b.vec(fx, fy, 0.0))
    _, _, dz = b.brk(d)
    h = b.div(b.sub(az, floor), b.fmax(b.abs_(dz), 0.05))
    def body(i):
        s = b.mul(b.i2f(i), V.ROPE_SEG)
        p = b.vsel(b.le(s, h), b.vadd("@entry.Anchor", b.vmul(d, s)), b.vadd(b.vadd("@entry.Anchor", b.vmul(d, h)), b.vmul(flat, b.sub(s, h))))
        return [b.s_aset("RopeT", i, p)]
    b.body(b.s_for(0, LAST, body))
    return fn(FN["Rest Pose"], [param("Anchor", VEC)], graph=g)


def f_guide(temps):
    """One step of rope.Lash's timeline: wind, strike, free (follow-through)."""
    g = G(); b = B(g, "gd", temps)
    t = lambda: b.var("PhaseT")
    wind = [b.s_self(FN["Loop Pose"], Anchor="@entry.Anchor", Phi="0.0"),
            b.s_set("RopeGuide", b.mul(V.GUIDE, b.fmin(1.0, b.div(t(), V.WIND_TIME))))]
    u = b.div(b.sub(t(), V.WIND_TIME), V.STRIKE_TIME)
    strike = [b.s_if(b.not_(b.var("Struck")), [b.s_set("Struck", True), b.s_self(FN["Aim"])]),
              b.s_self(FN["Loop Pose"], Anchor="@entry.Anchor", Phi=b.m("MultiplyMultiply_FloatFloat", Base=u, Exp=repr(V.STRIKE_EXP))),
              b.s_set("RopeGuide", V.GUIDE)]
    uf = b.div(b.sub(t(), b.var("FreeAt")), V.FOLLOW_TIME)
    free = [b.s_if(b.lt(b.var("FreeAt"), 0.0), [b.s_set("FreeAt", t()), b.s_set("FirstFree", True)]),
            b.s_if(b.lt(uf, 1.0), [b.s_self(FN["Rest Pose"], Anchor="@entry.Anchor"), b.s_set("RopeGuide", b.mul(V.FOLLOW_GUIDE, b.sub(1.0, uf)))],
                   [b.s_set("RopeGuide", 0.0), b.s_if(b.eqi(b.var("State"), STATE_LASH), [b.s_set("State", STATE_IDLE)])])]
    b.body(b.s_set("PhaseT", b.add(t(), "@entry.Dt")),
           b.s_if(b.lt(t(), V.WIND_TIME), wind, [b.s_if(b.lt(t(), V.WIND_TIME + V.STRIKE_TIME), strike, free)]))
    return fn(FN["Guide"], [param("Dt", "float"), param("Anchor", VEC)], graph=g)


def f_before_step(temps):
    g = G(); b = B(g, "bs", temps)
    st = lambda: b.var("State")
    b.body(b.s_if(b.or_(b.eqi(st(), STATE_LASH), b.eqi(st(), STATE_THROW)), [b.s_self(FN["Guide"], Dt="@entry.Dt", Anchor="@entry.Anchor")]),
           b.s_if(b.eqi(st(), STATE_WRAP), [b.s_self(FN["Wrap Step"], Dt="@entry.Dt")]))
    return fn(FN["Before Step"], [param("Dt", "float"), param("Anchor", VEC)], graph=g)


def f_after_step(temps):
    """The first free step: a lash cracks if the tip is fast enough and hits either way (ww-test-3: a slow lash did nothing); a throw
    decides wrap or lash (rope.Lash / rope.Wrap)."""
    g = G(); b = B(g, "as", temps)
    fast = b.ge(b.self_fn("WW Rope Tip Speed", out="Speed", Dt="@entry.Dt"), V.CRACK_SPEED)
    b.body(b.s_if(b.var("FirstFree"), [b.s_set("FirstFree", False),
           b.s_if(b.eqi(b.var("State"), STATE_THROW), [b.s_self(FN["Throw End"], Fast=fast)],
                  [b.s_if(fast, [b.s_self(FN["Crack"])], [s_log(b, "no crack"), b.s_self(FN["Hit Zone"])])])]))
    return fn(FN["After Step"], [param("Dt", "float")], graph=g)


def f_crack(temps):
    """The crack at the tip: sound, then the hits."""
    g = G(); b = B(g, "cr", temps)
    b.body(b.s_do(K_GS, "PlaySoundAtLocation", Sound=N.obj(N.SW_CRACK), Location=b.get("RopeP", LAST), Rotation=b.m("MakeRotator", Roll="0.0", Pitch="0.0", Yaw="0.0"),
                  VolumeMultiplier="1.0", PitchMultiplier=b.m("RandomFloatInRange", Min="0.93", Max="1.07"), StartTime="0.0"),
           b.s_self(FN["Hit Zone"]))
    return fn(FN["Crack"], graph=g)


def f_hit_zone(temps):
    """The lash's hits: zombies in the cone about the aim line (Fwd, horizontal), by horizontal centre distance to Jodi. In the tip
    zone a trace through each of LASH_BONES (a machete swing hits several bones too), nearer one weak trace at the chest, further
    none; after a hit Jodi's hit stop as the game's Trace Melee Attack does it."""
    g = G(); b = B(g, "hz", temps)
    me = owner(b)
    hitany = b.tv("Wt_hitany", "bool")
    got = b.tv("Wt_hitgot", "bool")
    # all zombies, not a pawn overlap: a knocked-down zombie is a ragdoll with its capsule on NoCollision (Character_Base.Enable
    # Ragdoll Ex) and no overlap finds it (ww-test-3); its place is the pelvis, which lies where the body lies
    # followers and NPCs too when they may be wrapped (ww-test-offen 7: they took no damage)
    ov = b.nid("ov"); g.call(ov, K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(P_CB)})
    fe = b.nid("fe"); g.foreach(fe, "@%s.OutActors" % ov)
    z, ok = cast(b, P_CB, "@%s.Array Element" % fe, "Character Base")
    fx, fy, _ = b.brk(b.var("Fwd")); fh = b.normal(b.vec(fx, fy, 0.0))
    zp = b.call(E_SCENE, "GetSocketLocation", self=b.var("Mesh", cls=E_CHAR, obj=z), InSocketName="pelvis")
    rel = b.m("Multiply_VectorVector", A=b.vsub(zp, b.loc(me)), B=b.vec(1, 1, 0))
    d = b.vlen(rel); dirn = b.normal(rel)
    incone = b.gt(b.dot(dirn, fh), math.cos(math.radians(V.LASH_CONE)))
    near = b.lt(d, setting(b, "SweetFrom"))
    factor = b.sel(near, V.NEAR_DAMAGE, b.sel(b.le(d, setting(b, "SweetTo")), 1.0, 0.0))
    alive = b.gt(b.var("Health", cls=P_CB, obj=z), 0.0)
    mesh = lambda: b.var("Mesh", cls=E_CHAR, obj=z)
    dmg = lambda: b.mul(b.mul(b.var("Weapon Damage", cls=P_WEAPON, obj=b.var("Whip")), V.LASH_DAMAGE), b.mul(factor, b.div(setting(b, "DamagePct"), 100.0)))
    cp, cpok = cast(b, P_CPB, me, "Character Player Base")
    def trace(bone):
        at = b.call(E_SCENE, "GetSocketLocation", self=mesh(), InSocketName=bone)
        t = b.s_do(P_WEAPON, "Tracing Melee Attack", self=b.var("Whip"), Start=b.vsub(at, b.vmul(dirn, 25.0)), End=b.vadd(at, b.vmul(dirn, 10.0)),
                   Radius=repr(V.HIT_RADIUS), damage=dmg(), fwd=dirn)
        return b.seq(t, b.s_if("@%s.hit sth" % t.entry, [b.s_set(got, True)]),
                     s_log(b, "  trace ", bone, " hit=", bstr(b, "@%s.hit sth" % t.entry), " health=", fstr(b, b.var("Health", cls=P_CB, obj=z))))
    # the weapon's hit list (hit comp last, hit bones: each bone of a mesh once, the head once) is cleared only by Prepare Melee
    # Attack, which the game calls at each swing; Reset Weapon Hit List does not clear it (ww-test-3: a second lash at the same
    # zombie did nothing until another one was hit)
    # a figure the melee trace does not take (its mesh may not answer the trace channel): hurt as Ragnarok's fire does (Got Hurt)
    _, is_z = cast(b, P_ZB, z, "Zombie Base")
    hurt = b.s_do(P_CB, "Got Hurt", self=z, damage=dmg(), murderer=me, **{"force ragdoll": "false", "headshot": "false"})
    hit = [b.s_do(P_WEAPON, "Prepare Melee Attack", self=b.var("Whip"), heavy="false"), b.s_set(hitany, True), b.s_set(got, False),
           trace(V.LASH_BONES[0]), b.s_if(b.not_(near), [trace(bone) for bone in V.LASH_BONES[1:]]),
           b.s_if(b.and_(b.not_(is_z), b.not_(b.var(got))), [s_log(b, "  got hurt ", ostr(b, z)), hurt])]
    lg = s_log(b, "hit ", ostr(b, z), " d=", fstr(b, d), " dot=", fstr(b, b.dot(dirn, fh)), " alive=", bstr(b, alive),
               " factor=", fstr(b, factor), " dmg=", fstr(b, dmg()), " ragdoll=",
               bstr(b, b.call("/Script/Engine.PrimitiveComponent", "IsSimulatingPhysics", self=b.var("Mesh", cls=E_CHAR, obj=z), BoneName="None")))
    body = b.seq(b.s_if(b.le(d, b.add(setting(b, "SweetTo"), 60.0)), [lg]) if lg else None,
                 b.s_if(b.and_(ok, alive, incone, b.gt(factor, 0.0), may_hit(b, z)), hit))
    g.chain(fe, body.entry)
    st = b.seq(b.s_set(hitany, False), s_log(b, "crack fwd=", b.call(K_STR, "Conv_VectorToString", InVec=b.var("Fwd"))))
    g.chain("entry", st.entry)
    for x in st.exits: g.chain(x, ov)
    g.chain(ov, fe)
    stop = b.seq(b.s_if(b.and_(b.var(hitany), cpok), [b.s_do(P_CPB, "set animation rate", self=cp, rate=repr(V.HIT_STOP[0]), duration=repr(V.HIT_STOP[1]))]))
    g.chain(fe + ":Completed", stop.entry)
    return fn(FN["Hit Zone"], graph=g)


def f_throw_end(temps):
    """The throw's end: wrap the target if it is in reach and may be wrapped and enough cord is left behind the contact; else the
    throw goes on as a lash (it cracks and hits if fast)."""
    g = G(); b = B(g, "te", temps)
    tgt = lambda: b.var("Target")
    best, bd = b.tv("Wt_ci", "int"), b.tv("Wt_cd", "float")
    center = lambda: b.self_fn(FN["Neck"], out="Center", Char=tgt())
    d = b.dist2d(b.loc(owner(b)), b.loc(tgt()))
    valid = b.call(K_SYS, "IsValid", Object=tgt())
    reach = b.and_(valid, b.ge(d, V.WRAP_FROM), b.le(d, repr(V.WRAP_TO)), b.self_fn(FN["Can Wrap"], out="Yes", Char=tgt()))
    def near(i):
        di = b.vlen(b.vsub(b.get("RopeP", i), center()))
        return [b.s_if(b.lt(di, b.var(bd)), [b.s_set(best, i), b.s_set(bd, di)])]
    count = b.m("Min", A=str(V.WRAP_POINTS), B=b.subi(NP, b.var(best)))
    ocp, _ = cast(b, P_CPB, owner(b), "Character Player Base")
    am = b.nid("am"); g.call(am, P_CPB, "Play Montage", inp={"self": ocp, "AnimMontage": N.obj(N.AM_YANK), "StartSectionName": "None"})
    rad = b.self_fn(FN["Neck"], out="Radius", Char=tgt())
    step = b.mul(2.0, b.m("Asin", A=b.fmin(1.0, b.div(V.ROPE_SEG, b.mul(2.0, b.var("WrapR"))))))   # rope.helix_step without pitch
    wrap = [b.s_set("WrapR", rad), b.s_set("WrapD", step), b.s_set("WrapK", b.mul(b.mul(4.0, b.var("WrapR")), b.m("Tan", A=b.div(b.var("WrapD"), 4.0)))),
            s_log(b, "wrap centre=", b.call(K_STR, "Conv_VectorToString", InVec=center()), " actor=", b.call(K_STR, "Conv_VectorToString", InVec=b.loc(tgt()))),
            s_log(b, "wrap radius=", fstr(b, b.var("WrapR")), " mesh=", ostr(b, b.var("SkeletalMesh", cls="/Script/Engine.SkinnedMeshComponent", obj=b.var("Mesh", cls=E_CHAR, obj=tgt())))),
            b.s_set("State", STATE_WRAP), b.s_set("WrapT", 0.0), b.s_set("Knocked", False), b.s_set("WrapContact", b.var(best)), b.s_set("WrapCount", count),
            b.s_set("WrapToward", b.vsub(b.get("RopeP", 0), center())), b.s_set("RopeGuide", 0.0), b.s_set("Yanked", False),
            b.s_set("YankAt", b.add(now(b), V.YANK_DELAY)), b.s_set("StaggerEnd", 1.0e9), b.s_node(am)]
    lash = lambda: [b.s_set("State", STATE_LASH), b.s_if("@entry.Fast", [b.s_self(FN["Crack"])], [b.s_self(FN["Hit Zone"])])]    # fresh nodes per use
    pick = [b.s_set(best, 1), b.s_set(bd, 1.0e9), b.s_for(1, LAST, near),
            s_log(b, "wrap contact=", istr(b, b.var(best)), " dist=", fstr(b, b.var(bd))),
            b.s_if(b.gei(b.m("Min", A=str(V.WRAP_POINTS), B=b.subi(NP, b.var(best))), V.WRAP_MIN_POINTS), wrap, lash())]
    b.body(s_log(b, "throw end target=", ostr(b, tgt()), " d=", fstr(b, d), " fast=", bstr(b, "@entry.Fast"), " can=",
                 bstr(b, b.self_fn(FN["Can Wrap"], out="Yes", Char=tgt()))),
           b.s_if(valid, [b.s_if(reach, pick, lash())], lash()))
    return fn(FN["Throw End"], [param("Fast", "bool")], graph=g)


def f_wrap_step(temps):
    """rope.Wrap.step: the helix around the neck (or a crawler's chest), contact first, joining over WRAP_TIME, following the bone."""
    g = G(); b = B(g, "ws", temps)
    tgt = lambda: b.var("Target")
    ok = b.and_(b.call(K_SYS, "IsValid", Object=tgt()), b.gt(b.var("Health", cls=P_CB, obj=tgt()), 0.0))
    nk = b.nid("nk"); g.n(nk, "call_self", function=FN["Neck"], inp={"Char": tgt()})
    c, ax = "@%s.Center" % nk, "@%s.Axis" % nk
    tc, ta, tu, tv_ = b.tv("Wt_c"), b.tv("Wt_ax"), b.tv("Wt_u"), b.tv("Wt_v")
    cnt = lambda: b.var("WrapCount")
    joined = b.m("Min", A=cnt(), B=b.addi(1, b.m("FTrunc", A=b.div(b.mul(b.i2f(cnt()), b.var("WrapT")), V.WRAP_TIME))))
    tw = b.var("WrapToward")
    u = b.normal(b.vsub(tw, b.vmul(b.var(ta), b.dot(tw, b.var(ta)))))
    def body(j):
        jd = b.mul(b.i2f(j), b.var("WrapD"))
        p = b.vadd(b.vadd(b.vadd(b.var(tc), b.vmul(b.var(tu), b.mul(b.var("WrapR"), b.m("Cos", A=jd)))),
                          b.vmul(b.var(tv_), b.mul(b.var("WrapR"), b.m("Sin", A=jd)))), b.vmul(b.var(ta), b.mul(V.WRAP_PITCH / (2 * math.pi), jd)))
        i = b.addi(b.var("WrapContact"), j)
        return [b.s_aset("RopeFixP", i, p), b.s_aset("RopeFix", i, b.lti(j, joined))]
    run = [b.s_set("WrapT", b.add(b.var("WrapT"), "@entry.Dt")), b.s_set(tc, c), b.s_set(ta, ax),
           b.s_set(tu, u), b.s_set(tv_, b.cross(b.var(ta), b.var(tu))), b.s_set("WrapC", b.var(tc)), b.s_set("WrapAx", b.var(ta)),
           b.s_for(0, b.subi(cnt(), 1), body)]
    b.body(b.s_if(ok, run, [s_log(b, "release target gone or dead"), b.s_self(FN["Release"])]))
    return fn(FN["Wrap Step"], [param("Dt", "float")], graph=g)


def f_release(temps):
    g = G(); b = B(g, "rl", temps)
    b.body(b.s_for(0, LAST, lambda i: [b.s_aset("RopeFix", i, b.lit_b(False))]), b.s_set("State", STATE_IDLE), b.s_set("Target", "None"))
    return fn(FN["Release"], graph=g)


def f_yank(temps):
    """The yank: a short arc to PULL_STOP in front of Jodi (LaunchCharacter as the game's jump attack), then the stagger."""
    g = G(); b = B(g, "yk", temps)
    tgt = lambda: b.var("Target")
    me = owner(b)
    rel = b.m("Multiply_VectorVector", A=b.vsub(b.loc(me), b.loc(tgt())), B=b.vec(1, 1, 0))
    go = b.fmax(0.0, b.sub(b.vlen(rel), V.PULL_STOP + V.YANK_SLIDE))
    vel = b.vadd(b.vmul(b.normal(rel), b.div(go, V.YANK_FLIGHT)), b.vec(0, 0, 0.5 * 980.0 * V.YANK_FLIGHT))
    ch, chok = cast(b, E_CHAR, tgt(), "Character")
    aic = b.call(P_CB, "Get AI Controller", out="ai controller", self=tgt())
    zc, zcok = cast(b, P_ZC, aic, "Zombie Controller")
    stag = setting(b, "StaggerTime")
    b.body(b.s_set("Yanked", True),
           b.s_if(zcok, [b.s_do(P_ZC, "Start Busy", self=zc)]),
           b.s_if(b.call(K_SYS, "IsValid", Object=aic), [b.s_do(P_AIC, "change think time", self=aic, delay=stag)]),
           b.s_if(chok, [b.s_do(E_CHAR, "LaunchCharacter", self=ch, LaunchVelocity=vel, bXYOverride="true", bZOverride="true")]),
           s_log(b, "yank d=", fstr(b, b.vlen(rel)), " go=", fstr(b, go), " vel=", b.call(K_STR, "Conv_VectorToString", InVec=vel)),
           b.s_set("StaggerEnd", b.add(now(b), stag)))
    return fn(FN["Yank"], graph=g)


def f_knock(temps):
    """The target's reaction after the flight (WW Frame, YANK_FLIGHT after the yank): its montage's root motion ate the launch when
    it started together with it (ww-test-2: the zombie hopped only a little toward Jodi)."""
    g = G(); b = B(g, "kn", temps)
    tgt = lambda: b.var("Target")
    crawl = b.m("EqualEqual_NameName", A=b.call(P_CB, "Get Character Group", out="group", self=tgt()), B="Crawler")
    _, isz = cast(b, P_ZB, tgt(), "Zombie Base")
    knock = b.or_(crawl, b.not_(isz))
    b.body(b.s_set("Knocked", True),
           s_log(b, "knock d=", fstr(b, b.dist2d(b.loc(owner(b)), b.loc(tgt())))),
           b.s_if(knock, [b.s_do(P_CB, "Play Montage With Type", self=tgt(), **{"montage type": "KnockBack", "flag": "Back"})],
                  [b.s_do(P_CB, "Play Montage With Type", self=tgt(), **{"montage type": "NoDamageKnock", "flag": "back"})]))
    return fn(FN["Knock"], graph=g)


def dagger_out(b):
    """The dagger snaps out of the pommel (WW Frame runs its timeline in State FINISH and slides it back after FINISH_TIME), the
    click. The handle turns in the fist so the dagger points where the knife's blade does: WW Frame turns it over FLIP_TIME (it
    jumped in one frame before, owner 2026-12-29)."""
    return [b.s_set("State", STATE_FINISH), b.s_set("FinT0", now(b)),
            b.s_do(E_SCENE, "SetRelativeScale3D", self=b.var("Dagger"), NewScale3D=b.vec(1, 1, 0.05)),
            b.s_do(E_SCENE, "SetVisibility", self=b.var("Dagger"), bNewVisibility="true", bPropagateToChildren="false"),
            b.s_do(K_GS, "PlaySoundAtLocation", Sound=N.obj(N.SW_CLICK), Location=b.call(E_SCENE, "K2_GetComponentLocation", self=b.var("Pick")),
                   Rotation=b.m("MakeRotator", Roll="0.0", Pitch="0.0", Yaw="0.0"), VolumeMultiplier="1.0", PitchMultiplier="1.0", StartTime="0.0")]


def f_counter(temps):
    """Freeing Jodi from a bite with the dagger, as the game's knife does it (Jodi.Try Counter Attack in the QTE window of her bite
    montage: her montage jumps to "Counter", the biter's AI to "Lose"), when she held the whip as the bite began.
    The bite (Zombie Bite Player Begin -> Throw Away Everything In Hands -> Holster Weapon) holsters the whip at once, so WW Input
    (only ticked while the whip is seen) never saw the click and "is visible" was false (ww-test-4): this function reads the left
    button itself and remembers whether the whip was in the fist the tick before the bite began (BiteWhip).
    Two ways in: without a knife in the bag the whip starts the counter itself (section "Counter", the biter's AI "Lose"); with one
    the game starts it (Try Counter Attack) and the whip only steps in when no knife came into her hand (ww-test-4: the counter played
    with an empty hand and the biter lived). The counter's GrabWeapon notify takes Weapons["Knife"] into the hand (none without a
    knife); "in hand weapon" stays empty then, so the game's MeleeAttack notifies (which would stab the whip into the head and take it
    from the bag) do nothing; at the blow's moment (BITE_COUNTER) the whip kills the biter (Hit Zombie Without Check) and lets Jodi go
    as Set Zombie Biting(none) does; at the end the whip is back in the fist as her weapon in hand."""
    g = G(); b = B(g, "co", temps)
    me = owner(b)
    cp, cpok = cast(b, P_CPB, me, "Character Player Base")
    ch, _ = cast(b, E_CHAR, me, "Character")
    pc = b.call(K_GS, "GetPlayerController", PlayerIndex="0")
    mine = b.m("EqualEqual_ObjectObject", A=b.call(K_GS, "GetPlayerPawn", PlayerIndex="0"), B=me)
    biter = lambda: b.var("Zombie Biting", cls=P_CPB, obj=cp)
    hand = lambda: b.var("in hand weapon", cls=P_CPB, obj=cp)
    whip_vis = lambda: b.call(P_WEAPON, "is visible", out="visible", self=b.var("Whip"))
    held = b.and_(whip_vis(), b.m("EqualEqual_ObjectObject", A=hand(), B=b.var("Whip")))
    biting = b.call(K_SYS, "IsValid", Object=biter())
    mon = b.call(E_CHAR, "GetCurrentMontage", self=me)
    ai = lambda: b.call("/Script/Engine.SkeletalMeshComponent", "GetAnimInstance", self=b.var("Mesh", cls=E_CHAR, obj=me))
    pos = b.call("/Script/Engine.AnimInstance", "Montage_GetPosition", self=ai(), Montage=mon)
    sec = b.call("/Script/Engine.AnimInstance", "Montage_GetCurrentSection", self=ai(), Montage=mon)
    in_counter = b.m("EqualEqual_NameName", A=sec, B="Counter")
    nm = ostr(b, mon)
    lo, hi, kill, known = "0.0", "-1.0", "0.0", "false"
    for name, (a, z, k) in V.BITE_COUNTER.items():
        eq = b.call(K_STR, "EqualEqual_StrStr", A=nm, B=name)
        lo, hi, kill = b.sel(eq, a, lo), b.sel(eq, z, hi), b.sel(eq, k, kill)
        known = b.or_(eq, known)
    knife = b.call(P_CPB, "Has This Item", out="yes", self=cp, **{"item name": "Knife"})
    pressed = b.lt(b.sub(now(b), b.var("LmbAt")), V.COUNTER_BUFFER)
    ld = b.tv("Wt_cldown", "bool")
    lmb = [b.s_set(ld, b.and_(mine, b.call("/Script/Engine.PlayerController", "IsInputKeyDown", self=pc, Key=b.var("LmbKey")))),
           b.s_if(b.and_(b.var(ld), b.not_(b.var("LeftLast"))), [b.s_set("LmbAt", now(b))]), b.s_set("LeftLast", b.var(ld))]
    edge = [b.s_if(b.and_(biting, b.not_(b.var("BiteLast"))), [b.s_set("BiteWhip", b.var("HeldLast"))]),
            b.s_set("BiteLast", biting), b.s_set("HeldLast", held)]
    can = b.and_(b.and_(b.and_(mine, cpok), b.var("BiteWhip")), b.and_(b.not_(b.var("CounterOn")), biting, known))
    win = b.and_(pressed, b.and_(b.ge(pos, lo), b.le(pos, hi)), b.not_(knife))
    aic = b.call(P_CB, "Get AI Controller", out="ai controller", self=biter())
    pm = b.nid("pm"); g.call(pm, E_CHAR, "PlayAnimMontage", inp={"self": ch, "AnimMontage": mon, "InPlayRate": "1.0", "StartSectionName": "Counter"})
    take = lambda own: [s_log(b, "counter own=", bstr(b, own), " ", nm, " pos=", fstr(b, pos), " biter=", ostr(b, biter()), " knife=", bstr(b, knife)),
                        b.s_set("LmbAt", -10.0), b.s_self(FN["Release"]),
                        b.s_set("CounterOn", True), b.s_set("CounterOwn", own), b.s_set("CounterKilled", False), b.s_set("CounterKnife", False),
                        b.s_set("CounterMon", mon), b.s_set("CounterKill", kill), b.s_set("CounterZ", biter()), b.s_set("CounterT0", now(b))]
    start = take("true") + [b.s_node(pm), b.s_if(b.call(K_SYS, "IsValid", Object=aic), [b.s_do(P_AIC, "Get Hit Through Bitting", self=aic)])] + dagger_out(b)
    join = take("false")          # the game started it (a knife in the bag): the dagger only if no knife comes into her hand
    cpos = b.call("/Script/Engine.AnimInstance", "Montage_GetPosition", self=ai(), Montage=b.var("CounterMon"))
    same = b.m("EqualEqual_ObjectObject", A=mon, B=b.var("CounterMon"))
    knife_in = b.and_(b.call(K_SYS, "IsValid", Object=hand()), b.not_(b.m("EqualEqual_ObjectObject", A=hand(), B=b.var("Whip"))))
    # fresh blocks at each use: one block joined into two sequences gets one exit, the later one (ww-test-5: an endless loop)
    grab = lambda: [b.s_if(b.not_(whip_vis()), [b.s_do(P_WEAPON, "Grab", self=b.var("Whip"))])]
    blow = [s_log(b, "counter blow pos=", fstr(b, cpos), " knife=", bstr(b, b.var("CounterKnife")), " cwd=", fstr(b, b.var("current weapon damage", cls=P_WEAPON, obj=b.var("Whip")))),
            b.s_set("CounterKilled", True),
            b.s_if(b.not_(b.var("CounterKnife")), [
                b.s_if(b.not_(b.var("CounterOwn")), dagger_out(b)),
                b.s_if(b.not_(b.call(K_SYS, "IsValid", Object=hand())), grab()),
                b.s_if(b.call(K_SYS, "IsValid", Object=b.var("CounterZ")),
                       [b.s_do(P_WEAPON, "Hit Zombie Without Check", self=b.var("Whip"), zombie=b.var("CounterZ"), **{"damage scale": "100.0"})]),
                b.s_set("Zombie Biting", "None", cls=P_CPB, obj=cp), b.s_set("is paralleled animation playing", False, cls=P_CPB, obj=cp)])]
    end = [s_log(b, "counter end killed=", bstr(b, b.var("CounterKilled")), " knife=", bstr(b, b.var("CounterKnife")), " hand=", ostr(b, hand())),
           b.s_set("CounterOn", False),
           b.s_if(b.not_(b.call(K_SYS, "IsValid", Object=hand())), grab() + [b.s_set("in hand weapon", b.var("Whip"), cls=P_CPB, obj=cp)])]
    run = [b.s_if(knife_in, [b.s_set("CounterKnife", True)]),
           # her own counter: the whip back into the fist at once (no knife can come); the game's: not before the blow, a knife may come
           b.s_if(b.and_(b.var("CounterOwn"), b.call(K_SYS, "IsValid", Object=b.var("Whip")), b.not_(b.call(K_SYS, "IsValid", Object=hand()))), grab()),
           b.s_if(b.and_(b.not_(b.var("CounterKilled")), b.and_(same, b.ge(cpos, b.var("CounterKill")))), blow),
           b.s_if(b.or_(b.not_(same), b.gt(b.sub(now(b), b.var("CounterT0")), V.COUNTER_MAX)), end)]
    idle = [b.s_if(can, [b.s_if(in_counter, join, [b.s_if(win, start)])])]
    lg = None
    if LOG:     # ww-test-4: no counter line at all; every 0.1 s while bitten: what the counter sees
        lg = b.s_if(b.and_(biting, b.not_(b.var("CounterOn")), b.ge(now(b), b.add(b.var("BiteLogAt"), 0.1))), [
            b.s_set("BiteLogAt", now(b)),
            s_log(b, "bite ", nm, " sec=", b.call(K_STR, "Conv_NameToString", InName=sec), " pos=", fstr(b, pos), " known=", bstr(b, known),
                  " whip=", bstr(b, b.var("BiteWhip")), " lmb=", fstr(b, b.sub(now(b), b.var("LmbAt"))), " knife=", bstr(b, knife),
                  " hand=", ostr(b, hand()), " biter=", ostr(b, biter()))])
    b.body(*(lmb + edge), lg, b.s_if(b.var("CounterOn"), [b.s_if(cpok, run)], idle))
    return fn(FN["Counter"], graph=g)


def f_finisher(temps):
    """The dagger finisher as Jodi.Crit does it, with the weapon answering "Knife" (FinisherOn) to Get Weapon Class Name."""
    g = G(); b = B(g, "fi", temps)
    tgt = lambda: b.var("Target")
    gc = b.nid("gc"); g.call(gc, P_WEAPON, "Get Crit Action", inp={"self": b.var("Whip"), "zombie": tgt()})
    zb, zbok = cast(b, P_ZB, tgt(), "Zombie Base")
    cp, cpok = cast(b, P_CPB, owner(b), "Character Player Base")
    okv = "@%s.ok" % gc
    can = b.and_(b.nei(okv, 0), zbok, cpok)
    dv = b.nid("dv"); g.call(dv, P_CPB, "Decrease Vitality", inp={"self": cp, "name": "Crit"})
    # ww-test-4: the zombie for Start Critical Hit is a pure cast of Target, read again after Release had set Target to none: the
    # execution ran on no zombie (Align to Location toward the world origin: the long run "the wrong way"; nobody killed). Kept first.
    keep = b.tv("Wt_fz", "object:" + P_ZB)
    sc = b.nid("sc"); g.call(sc, P_CPB, "Start Critical Hit", inp={"self": cp, "Zombie": b.var(keep), "CritStruct": "@%s.data" % gc, "align face to survivor": b.gti(okv, 0)})
    go = [b.s_set(keep, zb), b.s_self(FN["Release"]), b.s_set("Target", b.var(keep)), b.s_node(sc), b.s_node(dv)] + dagger_out(b)
    fail = [b.s_set("FinisherOn", False), b.s_self(FN["Release"]), b.s_self(FN["Begin"], Kind=str(STATE_LASH))]
    me = owner(b)
    # no dagger execution of the game for this one (big enemies: no group of theirs in any WeaponTypeTable row; ww-test-offen 6): Jodi
    # faces it and plays her front dagger execution alone, WW Frame stabs at its MeleeAttack notifies (BIG_FINISH_STABS); not a
    # crawler (lying, that execution stabs above it: a lash as before)
    ch, _ = cast(b, E_CHAR, me, "Character")
    crawler = b.m("EqualEqual_NameName", A=b.call(P_CB, "Get Character Group", out="group", self=tgt()), B="Crawler")
    big = b.and_(b.eqi(okv, 0), zbok, cpok, b.not_(crawler))
    def alone(k, src, think):
        """Jodi faces k (a temp, set from src first: Release clears Target) and plays the execution; WW Frame stabs. Fresh nodes per
        call (a node in two sequences gets its exit chained twice)."""
        ld = b.nid("ld"); g.call(ld, K_SYS, "LoadAsset_Blocking", inp={"Asset": b.call(K_SYS, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=b.call(K_SYS, "MakeSoftObjectPath", PathString=N.obj(V.BIG_FINISH_MONTAGE)))})
        am, amok = cast(b, "/Script/Engine.AnimMontage", "@%s.ReturnValue" % ld, "Anim Montage")
        pm = b.nid("pm"); g.call(pm, E_CHAR, "PlayAnimMontage", inp={"self": ch, "AnimMontage": am, "InPlayRate": "1.0", "StartSectionName": "None"})
        look = b.m("FindLookAtRotation", Start=b.loc(me), Target=b.loc(b.var(k)))
        seq = [b.s_set(k, src), b.s_self(FN["Release"]), b.s_set("Target", b.var(k)), b.s_set("FinBigZ", b.var(k)), b.s_set("FinBigStep", 0),
               s_log(b, "finisher alone ", ostr(b, b.var(k)), " health=", fstr(b, b.var("Health", cls=P_CB, obj=b.var(k)))),
               b.s_do(E_ACTOR, "K2_SetActorRotation", self=me, NewRotation=b.m("MakeRotator", Roll="0.0", Pitch="0.0", Yaw=b.yaw_of(look)), bTeleportPhysics="false"),
               b.s_node(ld), b.s_if(amok, [b.s_node(pm)])]
        if think:   # zombies only: their AI controller pauses as in the game's execution
            aic = b.call(P_CB, "Get AI Controller", out="ai controller", self=b.var(k))
            seq.append(b.s_if(b.call(K_SYS, "IsValid", Object=aic), [b.s_do(P_AIC, "change think time", self=aic, delay=repr(V.FINISH_TIME))]))
        return seq + [b.s_do(P_CPB, "Decrease Vitality", self=cp, name="Crit")] + dagger_out(b)     # a fresh node: dv leads on in `go`
    # followers and NPCs (ww-test-6: wrapped and yanked, but no finisher): the same execution alone, each behind its own toggle
    # (Execute followers / NPCs, only with Wrap followers / NPCs)
    _, fol, npc, _ = who(b, tgt())
    on = lambda k: b.gt(setting(b, k), 0.5)
    ally = b.and_(b.eqi(okv, 0), b.not_(zbok), cpok, b.or_(b.and_(fol, on("WrapFollowers"), on("ExecFollowers")),
                                                       b.and_(npc, on("WrapNPCs"), on("ExecNPCs"))))
    keepa = b.tv("Wt_fa", "object:" + P_CB)
    fail = [b.s_if(ally, alone(keepa, tgt(), False), fail)]
    fail = [b.s_if(big, alone(keep, zb, True), fail)]
    # ww-test-3: after the click Jodi ran far off, about 180 degrees wrong, and the Brute lived: which execution, where she starts
    lg = s_log(b, "finisher ok=", istr(b, okv), " dot=", fstr(b, b.dot(b.call(E_ACTOR, "GetActorForwardVector", self=tgt()), b.call(E_ACTOR, "GetActorForwardVector", self=me))),
               " d=", fstr(b, b.dist2d(b.loc(me), b.loc(tgt()))),
               " tgt=", ostr(b, tgt()), " jodi=", b.call(K_STR, "Conv_VectorToString", InVec=b.loc(me)), " yaw=", fstr(b, b.yaw_of(b.call(E_ACTOR, "K2_GetActorRotation", self=me))),
               " zombie=", b.call(K_STR, "Conv_VectorToString", InVec=b.loc(tgt())),
               " cwd=", fstr(b, b.var("current weapon damage", cls=P_WEAPON, obj=b.var("Whip"))), " health=", fstr(b, b.var("Health", cls=P_CB, obj=tgt())))
    b.body(b.s_set("FinisherOn", True), b.s_node(gc), lg, b.s_if(can, go + ([b.s_set("FinLogTo", b.add(now(b), V.FINISH_TIME + 3.0)), b.s_set("FinTgt", tgt())] if LOG else []), fail))
    return fn(FN["Finisher"], graph=g)


def f_begin(temps):
    """A lash (Kind 1) or a throw (Kind 2): the montage, the timeline from the start, the target (throw), the direction."""
    g = G(); b = B(g, "bg", temps)
    me = owner(b)
    crouch = b.call(P_CB, "Is Crouching", out="yes", self=me)
    thr = b.eqi("@entry.Kind", STATE_THROW)
    mon = b.m("SelectObject", A=N.obj(N.AM_THROW), B=b.m("SelectObject", A=N.obj(N.AM_LASH_CROUCH), B=N.obj(N.AM_LASH), bSelectA=b.var("Crouched")), bSelectA=thr)
    monc, _ = cast(b, "/Script/Engine.AnimMontage", mon, "Anim Montage")
    mecp, _ = cast(b, P_CPB, me, "Character Player Base")
    pm = b.nid("pm"); g.call(pm, P_CPB, "Play Montage", inp={"self": mecp, "AnimMontage": monc, "StartSectionName": "None"})
    ft = b.nid("ft"); g.n(ft, "call_self", function=FN["Find Target"])
    b.body(s_log(b, "begin kind=", istr(b, "@entry.Kind"), " crouch=", bstr(b, crouch)),
           b.s_set("Crouched", b.and_(crouch, b.not_(thr))), b.s_node(pm),
           b.s_set("State", "@entry.Kind"), b.s_set("PhaseT", 0.0), b.s_set("FreeAt", -1.0), b.s_set("FirstFree", False), b.s_set("Struck", False),
           b.s_set("Target", "None"), b.s_if(thr, [b.s_node(ft), b.s_set("Target", "@%s.Target" % ft)]),
           b.s_for(0, LAST, lambda i: [b.s_aset("RopeFix", i, b.lit_b(False))]),
           b.s_self(FN["Aim"]))
    return fn(FN["Begin"], [param("Kind", "int")], graph=g)


def f_left_click(temps):
    """From the weapon's Attack: the finisher while the wrapped target staggers close enough, a lash when idle."""
    g = G(); b = B(g, "lc", temps)
    tgt = b.var("Target")
    close = b.le(b.dist2d(b.loc(owner(b)), b.loc(tgt)), V.FINISH_RANGE)
    stag = b.and_(b.eqi(b.var("State"), STATE_WRAP), b.var("Yanked"), b.lt(now(b), b.var("StaggerEnd")), b.call(K_SYS, "IsValid", Object=tgt), close)
    lg = s_log(b, "lmb wrapped stagger=", bstr(b, stag), " d=", fstr(b, b.dist2d(b.loc(owner(b)), b.loc(tgt))))
    b.body(b.s_if(b.eqi(b.var("State"), STATE_WRAP), [lg]) if lg else None,
           b.s_if(stag, [b.s_self(FN["Finisher"])], [b.s_if(b.eqi(b.var("State"), STATE_IDLE), [b.s_self(FN["Begin"], Kind=str(STATE_LASH))])]))
    return fn(FN["Left Click"], graph=g)


def f_input(temps):
    """The right mouse button (the player's whip only), as an edge: a throw when idle, or as soon as it is idle within RMB_BUFFER
    (a press during a lash was lost before; forschung section 2: the game's Aim does nothing a melee weapon needs, Heavy Attack and
    Crit are off through Attack)."""
    g = G(); b = B(g, "in", temps)
    pc = b.call(K_GS, "GetPlayerController", PlayerIndex="0")
    mine = b.m("EqualEqual_ObjectObject", A=b.call(K_GS, "GetPlayerPawn", PlayerIndex="0"), B=owner(b))
    down = b.call("/Script/Engine.PlayerController", "IsInputKeyDown", self=pc, Key=b.var("RmbKey"))
    kd = b.tv("Wt_down", "bool")
    idle = lambda: b.eqi(b.var("State"), STATE_IDLE)
    b.body(b.s_set(kd, b.and_(mine, down)),
           b.s_if(b.and_(b.var(kd), b.not_(b.var("RightLast"))),
                  [s_log(b, "rmb state=", istr(b, b.var("State"))), b.s_set("RmbAt", now(b))]),
           b.s_if(b.and_(idle(), b.lt(b.sub(now(b), b.var("RmbAt")), V.RMB_BUFFER)),
                  [b.s_set("RmbAt", -10.0), b.s_self(FN["Begin"], Kind=str(STATE_THROW))]),
           b.s_set("RightLast", b.var(kd)))
    return fn(FN["Input"], graph=g)


def f_frame(temps):
    """Once per frame: the yank and the end of the stagger, the dagger's timeline, the hiss (volume and pitch by the tip's speed)."""
    g = G(); b = B(g, "fr", temps)
    t = b.sub(now(b), b.var("FinT0"))
    out = b.fmax(0.05, b.fmin(1.0, b.div(t, V.DAGGER_OUT)))
    back = b.fmax(0.05, b.fmin(1.0, b.div(b.sub(V.FINISH_TIME, t), V.DAGGER_IN)))
    base_rot = b.m("MakeRotator", Roll="0.0", Pitch=repr(float(S.GRIP_PITCH)), Yaw="0.0")
    gx, gy, gz = S.grip_location()
    # the turn of the handle in the fist: 0 -> 1 over FLIP_TIME at the start, 1 -> 0 over FLIP_TIME before FINISH_TIME (smoothstep)
    u = b.fmax(0.0, b.fmin(1.0, b.fmin(b.div(t, V.FLIP_TIME), b.div(b.sub(V.FINISH_TIME, t), V.FLIP_TIME))))
    k = b.mul(b.mul(u, u), b.sub(3.0, b.mul(2.0, u)))
    turn_rot = b.m("ComposeRotators", A=b.m("MakeRotator", Roll=b.mul(180.0, k), Pitch="0.0", Yaw="0.0"), B=base_rot)
    turn_loc = b.m("VLerp", A=b.vec(gx, gy, gz), B=b.vec(*FINISH_LOC), Alpha=k)
    end = [b.s_set("FinisherOn", False), b.s_set("State", STATE_IDLE), b.s_set("Target", "None"), b.s_set("FinBigZ", "None"),
           b.s_do(E_SCENE, "SetVisibility", self=b.var("Dagger"), bNewVisibility="false", bPropagateToChildren="false"),
           b.s_do(E_SCENE, "K2_SetRelativeLocationAndRotation", self=b.var("Pick"), NewLocation=b.vec(gx, gy, gz), NewRotation=base_rot, bSweep="false", bTeleport="true")]
    # the finisher without a game execution (WW Finisher "alone"): the first stab hurts as the game's MeleeAttack notify (Damage Scale
    # 2.5 x current weapon damage), the second kills whatever its health (a Devourer has 300)
    bz = lambda: b.var("FinBigZ")
    me = owner(b)
    s1, s2 = V.BIG_FINISH_STABS
    stab1 = [b.s_set("FinBigStep", 1), s_log(b, "finisher stab 1 health=", fstr(b, b.var("Health", cls=P_CB, obj=bz()))),
             b.s_do(P_CB, "Got Hurt", self=bz(), damage=b.mul(2.5, b.var("current weapon damage", cls=P_WEAPON, obj=b.var("Whip"))), murderer=me,
                    **{"force ragdoll": "false", "headshot": "false"})]
    stab2 = [b.s_set("FinBigStep", 2), s_log(b, "finisher stab 2 health=", fstr(b, b.var("Health", cls=P_CB, obj=bz()))),
             b.s_do(P_CB, "Got Hurt", self=bz(), damage=b.add(b.var("Health", cls=P_CB, obj=bz()), 100.0), murderer=me,
                    **{"force ragdoll": "true", "headshot": "false"}), b.s_set("FinBigZ", "None")]
    fin = [b.s_do(E_SCENE, "SetRelativeScale3D", self=b.var("Dagger"), NewScale3D=b.vec(1, 1, b.fmin(out, back))),
           b.s_do(E_SCENE, "K2_SetRelativeLocationAndRotation", self=b.var("Pick"), NewLocation=turn_loc, NewRotation=turn_rot, bSweep="false", bTeleport="true"),
           b.s_if(b.call(K_SYS, "IsValid", Object=bz()), [
               b.s_if(b.and_(b.eqi(b.var("FinBigStep"), 0), b.ge(t, s1)), stab1),
               b.s_if(b.and_(b.eqi(b.var("FinBigStep"), 1), b.ge(t, s2)), stab2)]),
           b.s_if(b.ge(t, V.FINISH_TIME), end)]
    wrap = [b.s_if(b.and_(b.not_(b.var("Yanked")), b.ge(now(b), b.var("YankAt"))), [b.s_self(FN["Yank"])]),
            b.s_if(b.and_(b.var("Yanked"), b.not_(b.var("Knocked")), b.ge(now(b), b.add(b.var("YankAt"), V.YANK_FLIGHT)),
                          b.call(K_SYS, "IsValid", Object=b.var("Target"))), [b.s_self(FN["Knock"])]),
            b.s_if(b.and_(b.var("Yanked"), b.ge(now(b), b.var("StaggerEnd"))), [s_log(b, "release stagger over"), b.s_self(FN["Release"])])]
    if LOG:     # every WRAP_LOG_EVERY while wrapped: where the target, the neck and the held cord are (ww-test-3: nothing to be seen)
        tg = b.var("Target")
        ce = lambda: b.self_fn(FN["Neck"], out="Center", Char=tg)
        last = b.subi(b.addi(b.var("WrapContact"), b.var("WrapCount")), 1)
        wrap.append(b.s_if(b.and_(b.call(K_SYS, "IsValid", Object=tg), b.ge(now(b), b.add(b.var("WrapLogAt"), 0.1))), [
            b.s_set("WrapLogAt", now(b)),
            s_log(b, "wrapped t=", fstr(b, b.var("WrapT")), " yanked=", bstr(b, b.var("Yanked")), " d=", fstr(b, b.dist2d(b.loc(owner(b)), b.loc(tg))),
                  " actor=", b.call(K_STR, "Conv_VectorToString", InVec=b.loc(tg)), " centre=", b.call(K_STR, "Conv_VectorToString", InVec=ce()),
                  " first=", fstr(b, b.vlen(b.vsub(b.get("RopeP", b.var("WrapContact")), ce()))),
                  " last=", fstr(b, b.vlen(b.vsub(b.get("RopeP", last), ce()))),
                  " fix=", bstr(b, b.get("RopeFix", last)), " tip=", fstr(b, b.vlen(b.vsub(b.get("RopeP", LAST), ce()))),
                  " vel=", b.call(K_STR, "Conv_VectorToString", InVec=b.call(E_ACTOR, "GetVelocity", self=tg)))]))
    finlog = None
    if LOG:     # every 0.1 s from the finisher to 3 s after its end: where Jodi is and faces, her montage, whom she holds (ww-test-3)
        me = owner(b)
        cp, _ = cast(b, P_CPB, me, "Character Player Base")
        ft = b.var("FinTgt")
        mon = lambda c: b.call(E_CHAR, "GetCurrentMontage", self=c)
        ai = b.call("/Script/Engine.SkeletalMeshComponent", "GetAnimInstance", self=b.var("Mesh", cls=E_CHAR, obj=me))
        finlog = b.s_if(b.and_(b.lt(now(b), b.var("FinLogTo")), b.ge(now(b), b.add(b.var("WrapLogAt"), 0.1))), [
            b.s_set("WrapLogAt", now(b)),
            s_log(b, "fin t=", fstr(b, t), " state=", istr(b, b.var("State")), " jodi=", b.call(K_STR, "Conv_VectorToString", InVec=b.loc(me)),
                  " yaw=", fstr(b, b.yaw_of(b.call(E_ACTOR, "K2_GetActorRotation", self=me))), " vel=", b.call(K_STR, "Conv_VectorToString", InVec=b.call(E_ACTOR, "GetVelocity", self=me)),
                  " mont=", ostr(b, mon(me)), " pos=", fstr(b, b.call("/Script/Engine.AnimInstance", "Montage_GetPosition", self=ai, Montage=mon(me))),
                  " biting=", ostr(b, b.var("Zombie Biting", cls=P_CPB, obj=cp)), " inhand=", ostr(b, b.var("in hand weapon", cls=P_CPB, obj=cp)),
                  " tgt=", ostr(b, ft), " tloc=", b.call(K_STR, "Conv_VectorToString", InVec=b.loc(ft)), " tmont=", ostr(b, mon(ft)),
                  " health=", fstr(b, b.var("Health", cls=P_CB, obj=ft)))])
    spd = b.fmin(1.0, b.div(b.self_fn("WW Rope Tip Speed", out="Speed", Dt=repr(V.SUBSTEP)), V.CRACK_SPEED))
    hiss = [b.s_do(E_AUDIO, "SetVolumeMultiplier", self=b.var("Hiss"), NewVolumeMultiplier=b.mul(spd, spd)),
            b.s_do(E_AUDIO, "SetPitchMultiplier", self=b.var("Hiss"), NewPitchMultiplier=b.add(0.6, b.mul(1.4, spd)))]
    b.body(b.s_if(b.eqi(b.var("State"), STATE_FINISH), fin),
           b.s_if(b.eqi(b.var("State"), STATE_WRAP), wrap), finlog,
           b.s_if(b.call(K_SYS, "IsValid", Object=b.var("Hiss")), hiss))
    return fn(FN["Frame"], graph=g)


def functions(temps):
    return [f_setting(temps), f_view_fwd(temps), f_neck(temps), f_can_wrap(temps), f_find_target(temps), f_aim(temps), f_loop_pose(temps),
            f_rest_pose(temps), f_guide(temps), f_before_step(temps), f_after_step(temps), f_crack(temps), f_hit_zone(temps),
            f_throw_end(temps), f_wrap_step(temps), f_release(temps), f_yank(temps), f_knock(temps), f_finisher(temps), f_counter(temps), f_begin(temps),
            f_left_click(temps), f_input(temps), f_frame(temps)] + ([f_log(temps)] if LOG else [])
