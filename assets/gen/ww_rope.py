"""WW_Rope, the whip's cord (stage 2, plan Task 6): an Actor of its own that the weapon spawns in its start hook, so the cord
ticks by itself after the animation (TG_PostUpdateWork) and Weapon_Base's ReceiveTick (the thrown weapon's flight) stays the
game's. The Blueprint copy of scripts/whip/rope.py Rope.step, in the same order (every number from values.py):
anchor -> Verlet -> guide (lash) -> held points (wrap) -> ITERATIONS passes (stretch only, then the bend over i .. i + 2) ->
restore pushed-together segments along the cord -> one more stretch pass -> floor.

Drawn with ROPE_N - 1 SplineMeshComponents of SM_WW_Cord (absolute, so start and end are world positions): Catmull-Rom tangents,
on the helix (point and both neighbours held) the arc tangent of rope.arc_tangent around WrapC / WrapAx; radius per point
shape.cord_radius; every piece a dynamic instance of M_WW_Cord with its Repeat (tiles of plait along it, square diamonds) and
UOffset (where the previous piece ended), so the plait runs on; the cracker on the last point along the last segment.
The floor under each point: one ray per point and frame (WW Rope Floor), the step clamps to it as rope.py's ground does."""
import math
from bpdsl import G, blueprint, fn, param, var, K_MATH, E_ACTOR
from ww_bp import B, declared, VEC
from scripts.whip import names as N, shape as S, values as V
import ww_whip as WW

ROPE = N.ROOT + "/WW_Rope"
E_SMC = "/Script/Engine.StaticMeshComponent"
E_SPLINE = "/Script/Engine.SplineMeshComponent"
E_SCENE = "/Script/Engine.SceneComponent"
E_PRIM = "/Script/Engine.PrimitiveComponent"
K_SYS = "/Script/Engine.KismetSystemLibrary"
P_WEAPON = "/Game/Project/Actors/Weapons/Weapon_Base"
P_CB = "/Game/Project/Classes/Character_Base"
NP = V.ROPE_N
LAST = NP - 1
INIT, STEP, FLOOR, DRAW, TAN, TIP, ANCHOR, BUILD = ("WW Rope " + s for s in ("Init", "Step", "Floor", "Draw", "Tangent", "Tip Speed", "Anchor", "Build"))
VARS_ARR_V = ["RopeP", "RopeQ", "RopeT", "RopeFixP"]
VARS_ARR_F = ["RopeW", "RopeWf", "RopeFloor"]


def rope_vars():
    return ([var(n, VEC, container="array") for n in VARS_ARR_V] + [var(n, "float", container="array") for n in VARS_ARR_F]
            + [var("RopeFix", "bool", container="array"), var("RopeMeshes", "object:" + E_SPLINE, container="array")]
            + [var("RopeGuide", "float"), var("RopeAccum", "float"), var("RopeVis", "bool"), var("AnchorLast", VEC),
               var("WrapC", VEC), var("WrapAx", VEC), var("Pick", "object:" + E_SMC), var("Whip", "object:" + P_WEAPON),
               var("Cracker", "object:" + E_SMC)])


def f_init(temps):
    """The cord straight from Anchor along Dir, at rest (q = p), masses as rope.inv_mass, nothing held, no guide."""
    g = G(); b = B(g, "in", temps)
    def body(i):
        p = b.vadd("@entry.Anchor", b.vmul(b.normal("@entry.Dir"), b.mul(b.i2f(i), V.ROPE_SEG)))
        w = b.sel(b.eqi(i, 0), 0.0, b.add(1.0, b.mul(V.TIP_LIGHT, b.div(b.i2f(i), float(LAST)))))
        return [b.s_aset("RopeP", i, p), b.s_aset("RopeQ", i, b.get("RopeP", i)), b.s_aset("RopeT", i, b.get("RopeP", i)),
                b.s_aset("RopeFixP", i, b.get("RopeP", i)), b.s_aset("RopeW", i, w), b.s_aset("RopeWf", i, w),
                b.s_aset("RopeFloor", i, b.lit_f(-1.0e6)), b.s_aset("RopeFix", i, b.lit_b(False))]
    b.body(b.s_for(0, LAST, body), b.s_set("RopeGuide", 0.0), b.s_set("RopeAccum", 0.0), b.s_set("AnchorLast", "@entry.Anchor"))
    return fn(INIT, [param("Anchor", VEC), param("Dir", VEC)], graph=g)


def stretch(b, i, j, pull_only=True):
    """rope._length for the pair (i, j): pull the two back to ROPE_SEG apart by their weights (only when stretched)."""
    ta, tb = b.tv("Rt_a"), b.tv("Rt_b")
    wi, wj = b.get("RopeWf", i), b.get("RopeWf", j)
    ws = b.add(wi, wj)
    d = b.vlen(b.vsub(b.var(tb), b.var(ta)))
    cond = b.and_(b.gt(d, V.ROPE_SEG) if pull_only else b.gt(b.abs_(b.sub(d, V.ROPE_SEG)), 1e-4), b.gt(ws, 0.0))
    dl = lambda: b.vsub(b.var(tb), b.var(ta))
    k = lambda: b.div(b.sub(b.vlen(dl()), V.ROPE_SEG), b.vlen(dl()))
    pa = b.vadd(b.var(ta), b.vmul(dl(), b.div(b.mul(k(), b.get("RopeWf", i)), b.add(b.get("RopeWf", i), b.get("RopeWf", j)))))
    pb = b.vsub(b.var(tb), b.vmul(dl(), b.div(b.mul(k(), b.get("RopeWf", j)), b.add(b.get("RopeWf", i), b.get("RopeWf", j)))))
    return [b.s_set(ta, b.get("RopeP", i)), b.s_set(tb, b.get("RopeP", j)), b.s_if(cond, [b.s_aset("RopeP", i, pa), b.s_aset("RopeP", j, pb)])]


def bend(b, i, j):
    """rope._bend for (i, j = i + 2): never closer than BEND_MIN of two segments, unless the helix holds one of them."""
    ta, tb = b.tv("Rt_a"), b.tv("Rt_b")
    lim = 2.0 * V.ROPE_SEG * V.BEND_MIN
    dl = lambda: b.vsub(b.var(tb), b.var(ta))
    d = lambda: b.vlen(dl())
    wsum = lambda: b.add(b.get("RopeWf", i), b.get("RopeWf", j))
    free = b.not_(b.or_(b.get("RopeFix", i), b.get("RopeFix", j)))
    cond = b.and_(free, b.lt(d(), lim), b.gt(d(), 1e-4), b.gt(wsum(), 0.0))
    k = lambda: b.div(b.mul(V.BEND_STIFFNESS, b.sub(d(), lim)), d())
    pa = b.vadd(b.var(ta), b.vmul(dl(), b.div(b.mul(k(), b.get("RopeWf", i)), wsum())))
    pb = b.vsub(b.var(tb), b.vmul(dl(), b.div(b.mul(k(), b.get("RopeWf", j)), wsum())))
    return [b.s_set(ta, b.get("RopeP", i)), b.s_set(tb, b.get("RopeP", j)), b.s_if(cond, [b.s_aset("RopeP", i, pa), b.s_aset("RopeP", j, pb)])]


def restore(b, i):
    """rope._restore_along: a pushed-together segment back to length along the cord's direction there."""
    j = b.addi(i, 1)
    ta, tb, tt = b.tv("Rt_a"), b.tv("Rt_b"), b.tv("Rt_t")
    d = lambda: b.vlen(b.vsub(b.var(tb), b.var(ta)))
    wsum = lambda: b.add(b.get("RopeWf", i), b.get("RopeWf", j))
    cond = b.and_(b.lt(d(), V.ROPE_SEG), b.gt(wsum(), 0.0))
    t = b.normal(b.vsub(b.get("RopeP", b.imin(b.addi(i, 2), LAST)), b.get("RopeP", b.imax(b.subi(i, 1), 0))))
    short = lambda: b.mul(b.sub(V.ROPE_SEG, d()), V.RESTORE)
    pa = b.vsub(b.var(ta), b.vmul(b.var(tt), b.div(b.mul(short(), b.get("RopeWf", i)), wsum())))
    pb = b.vadd(b.var(tb), b.vmul(b.var(tt), b.div(b.mul(short(), b.get("RopeWf", j)), wsum())))
    return [b.s_set(ta, b.get("RopeP", i)), b.s_set(tb, b.get("RopeP", j)),
            b.s_if(cond, [b.s_set(tt, t), b.s_aset("RopeP", i, pa), b.s_aset("RopeP", j, pb)])]


def f_step(temps):
    """One step of rope.Rope.step (Dt = SUBSTEP)."""
    g = G(); b = B(g, "st", temps)
    tn = b.tv("Rt_n")
    gz = b.vec(0, 0, b.mul(V.GRAVITY, b.mul("@entry.Dt", "@entry.Dt")))
    def verlet(i):
        nxt = b.vadd(b.vadd(b.get("RopeP", i), b.vmul(b.vsub(b.get("RopeP", i), b.get("RopeQ", i)), 1.0 - V.DAMPING)), gz)
        return [b.s_set(tn, nxt), b.s_aset("RopeQ", i, b.get("RopeP", i)), b.s_aset("RopeP", i, b.var(tn))]
    def guide(i):
        return [b.s_aset("RopeP", i, b.vlerp(b.get("RopeP", i), b.get("RopeT", i), b.var("RopeGuide")))]
    def held(i):
        return [b.s_aset("RopeWf", i, b.sel(b.get("RopeFix", i), 0.0, b.get("RopeW", i))),
                b.s_if(b.get("RopeFix", i), [b.s_aset("RopeP", i, b.get("RopeFixP", i))])]
    def sweep(i):
        return stretch(b, i, b.addi(i, 1)) + [b.s_if(b.lti(i, LAST - 1), bend(b, i, b.addi(i, 2)))]
    def passes(_k):
        return [b.s_for(0, LAST - 1, sweep)]
    def floor(i):
        fl = b.add(b.get("RopeFloor", i), V.ROPE_RADIUS)
        tp, tq = b.tv("Rt_a"), b.tv("Rt_b")
        px, py, pz = b.brk(b.var(tp)); qx, qy, qz = b.brk(b.var(tq))
        f = 1.0 - V.GROUND_FRICTION
        np_ = b.vec(px, py, fl)
        nq = b.vec(b.sub(px, b.mul(b.sub(px, qx), f)), b.sub(py, b.mul(b.sub(py, qy), f)), fl)
        _, _, cz = b.brk(b.get("RopeP", i))
        # a held point (the helix) never: the floor under the neck can be the target itself (ww-test-2: coil pushed onto its head)
        return [b.s_if(b.and_(b.not_(b.get("RopeFix", i)), b.lt(cz, fl)), [b.s_set(tp, b.get("RopeP", i)), b.s_set(tq, b.get("RopeQ", i)),
                                      b.s_aset("RopeP", i, np_), b.s_aset("RopeQ", i, nq)])]
    b.body(b.s_aset("RopeQ", 0, b.get("RopeP", 0)), b.s_aset("RopeP", 0, "@entry.Anchor"),
           b.s_for(1, LAST, verlet),
           b.s_if(b.gt(b.var("RopeGuide"), 0.0), [b.s_for(1, LAST, guide)]),
           b.s_for(0, LAST, held),
           b.s_for(1, V.ITERATIONS, passes),
           b.s_for(0, LAST - 1, lambda i: restore(b, i)),
           b.s_for(0, LAST - 1, lambda i: stretch(b, i, b.addi(i, 1))),
           b.s_for(1, LAST, floor))
    return fn(STEP, [param("Dt", "float"), param("Anchor", VEC)], graph=g)


def f_anchor(temps):
    """The cord's start: the handle's socket Rope0 (world)."""
    g = G(); b = B(g, "an", temps)
    g.chain("entry", b.ret(Anchor=b.call(E_SCENE, "GetSocketLocation", self=b.var("Pick"), InSocketName="Rope0")))
    return fn(ANCHOR, outputs=[param("Anchor", VEC)], graph=g, pure=True)


def f_tip_speed(temps):
    g = G(); b = B(g, "ts", temps)
    g.chain("entry", b.ret(Speed=b.div(b.vlen(b.vsub(b.get("RopeP", LAST), b.get("RopeQ", LAST))), "@entry.Dt")))
    return fn(TIP, [param("Dt", "float")], [param("Speed", "float")], graph=g, pure=True)


def f_tangent(temps):
    """Hermite tangent at point I: Catmull-Rom (ends one-sided); on the helix the arc tangent around WrapC / WrapAx."""
    g = G(); b = B(g, "tg", temps)
    i = "@entry.I"
    a, c = b.get("RopeP", b.imax(b.subi(i, 1), 0)), b.get("RopeP", b.imin(b.addi(i, 1), LAST))
    end = b.or_(b.eqi(i, 0), b.eqi(i, LAST))
    cr = b.vmul(b.vsub(c, a), b.sel(end, 1.0, 0.5))
    on = b.and_(b.get("RopeFix", i), b.get("RopeFix", b.imax(b.subi(i, 1), 0)), b.get("RopeFix", b.imin(b.addi(i, 1), LAST)))
    around = b.normal(b.cross(b.var("WrapAx"), b.vsub(b.get("RopeP", i), b.var("WrapC"))))
    sign = b.sel(b.gt(b.dot(around, cr), 0.0), 1.0, -1.0)
    arc = b.vmul(around, b.mul(sign, b.var("WrapK")))     # rope.arc_tangent(WrapD, WrapR), set per target at the wrap
    g.chain("entry", b.ret(T=b.vsel(on, arc, cr)))
    return fn(TAN, [param("I", "int")], [param("T", VEC)], graph=g, pure=True)


def f_floor(temps):
    """The floor under each point (one ray per point, from 50 above to 300 below; ignoring the cord, the whip, its owner and the
    wrapped target)."""
    g = G(); b = B(g, "fl", temps)
    def body(i):
        p = b.get("RopeP", i)
        owner = b.var("Owner Character", cls=P_WEAPON, obj=b.var("Whip"))
        tid, hit, res = b.trace(b.up(p, 50.0), b.up(p, -300.0), ignore=[b.var("Whip"), owner, b.var("Target")])
        hb = b.hit(res)
        _, _, iz = b.brk("@%s.ImpactPoint" % hb)
        return [b.s_node(tid), b.s_aset("RopeFloor", i, b.sel(hit, iz, b.lit_f(-1.0e6)))]
    b.body(b.s_for(1, LAST, body))
    return fn(FLOOR, graph=g)


def f_draw(temps):
    """Every piece: SetStartAndEnd(p[i], t[i], p[i + 1], t[i + 1]); the cracker on the last point along the last segment."""
    g = G(); b = B(g, "dr", temps)
    def body(i):
        j = b.addi(i, 1)
        sm = b.get("RopeMeshes", i)
        ti = b.self_fn(TAN, out="T", I=i); tj = b.self_fn(TAN, out="T", I=j)
        return [b.s_do(E_SPLINE, "SetStartAndEnd", self=sm, StartPos=b.get("RopeP", i), StartTangent=ti, EndPos=b.get("RopeP", j),
                       EndTangent=tj, bUpdateMesh="true")]
    last, prev = b.get("RopeP", LAST), b.get("RopeP", LAST - 1)
    crack = b.s_do(E_SCENE, "K2_SetWorldLocationAndRotation", self=b.var("Cracker"), NewLocation=last,
                   NewRotation=b.m("MakeRotFromX", X=b.vsub(last, prev)), bSweep="false", bTeleport="true")
    b.body(b.s_for(0, LAST - 1, body), crack)
    return fn(DRAW, graph=g)


def f_build(temps):
    """The pieces (once, from BeginPlay): SplineMeshComponents of SM_WW_Cord, absolute at the world origin (start/end are world
    positions), movable, no collision, the radius of shape.cord_radius at both ends, a dynamic M_WW_Cord with its Repeat and
    UOffset; the cracker (StaticMeshComponent, absolute)."""
    g = G(); b = B(g, "bu", temps)
    off = 0.0; reps = []
    for i in range(LAST):
        r = (S.cord_radius(i) + S.cord_radius(i + 1)) / 2
        rep = V.ROPE_SEG / (2 * math.pi * r)
        reps.append((round(rep, 4), round(off % 1.0, 4))); off += rep
    blks = []
    for i, (rep, uo) in enumerate(reps):                    # unrolled: each piece its own literal radius, Repeat, UOffset
        add = b.nid("ad")
        g.call(add, E_ACTOR, "AddComponentByClass", inp={"self": b.me(), "Class": E_SPLINE, "bManualAttachment": "true",
               "RelativeTransform": b.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"), "bDeferredFinish": "false"})
        c = b.nid("cs"); g.cast(c, E_SPLINE, "@%s.ReturnValue" % add, pure=True)
        sm = "@%s.AsSpline Mesh Component" % c
        tmp = b.tv("Rt_sm", "object:" + E_SPLINE)
        mid = b.nid("mi"); g.call(mid, E_PRIM, "CreateDynamicMaterialInstance", inp={"self": b.var(tmp), "ElementIndex": "0",
                                    "SourceMaterial": N.obj(N.MAT + "Cord")})
        r0, r1 = S.cord_radius(i), S.cord_radius(i + 1)
        blks += [b.s_node(add), b.s_set(tmp, sm),
                 b.s_do(E_SCENE, "SetAbsolute", self=b.var(tmp), bNewAbsoluteLocation="true", bNewAbsoluteRotation="true", bNewAbsoluteScale="true"),
                 b.s_do(E_SCENE, "SetMobility", self=b.var(tmp), NewMobility="Movable"),
                 b.s_do(E_SMC, "SetStaticMesh", self=b.var(tmp), NewMesh=N.obj(N.SM_CORD)),
                 b.s_do(E_PRIM, "SetCollisionEnabled", self=b.var(tmp), NewType="NoCollision"),
                 b.s_do(E_SPLINE, "SetStartScale", self=b.var(tmp), StartScale=b.m("MakeVector2D", X=repr(r0), Y=repr(r0)), bUpdateMesh="false"),
                 b.s_do(E_SPLINE, "SetEndScale", self=b.var(tmp), EndScale=b.m("MakeVector2D", X=repr(r1), Y=repr(r1)), bUpdateMesh="false"),
                 b.s_node(mid),
                 b.s_do("/Script/Engine.MaterialInstanceDynamic", "SetScalarParameterValue", self="@%s.ReturnValue" % mid, ParameterName="Repeat", Value=repr(rep)),
                 b.s_do("/Script/Engine.MaterialInstanceDynamic", "SetScalarParameterValue", self="@%s.ReturnValue" % mid, ParameterName="UOffset", Value=repr(uo)),
                 b.s_do("/Script/Engine.KismetArrayLibrary", "Array_Add", TargetArray=b.var("RopeMeshes"), NewItem=b.var(tmp))]
    add = b.nid("ad")
    g.call(add, E_ACTOR, "AddComponentByClass", inp={"self": b.me(), "Class": E_SMC, "bManualAttachment": "true",
           "RelativeTransform": b.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"), "bDeferredFinish": "false"})
    c = b.nid("cs"); g.cast(c, E_SMC, "@%s.ReturnValue" % add, pure=True)
    blks += [b.s_node(add), b.s_set("Cracker", "@%s.AsStatic Mesh Component" % c),
             b.s_do(E_SCENE, "SetAbsolute", self=b.var("Cracker"), bNewAbsoluteLocation="true", bNewAbsoluteRotation="true", bNewAbsoluteScale="true"),
             b.s_do(E_SCENE, "SetMobility", self=b.var("Cracker"), NewMobility="Movable"),
             b.s_do(E_SMC, "SetStaticMesh", self=b.var("Cracker"), NewMesh=N.obj(N.SM_CRACKER)),
             b.s_do(E_PRIM, "SetCollisionEnabled", self=b.var("Cracker"), NewType="NoCollision")]
    b.body(*blks)
    return fn(BUILD, graph=g)


def event_graph(temps):
    """BeginPlay: tick after the animation, the pieces. Tick: no whip -> gone; whip holstered -> hidden; shown again -> the cord
    starts anew hanging from the handle; then as many SUBSTEP steps as the frame holds (at most MAX_SUBSTEPS, the anchor moved
    along between last frame's and this frame's), the floor, the drawing."""
    g = G(); b = B(g, "ev", temps)
    g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    hs = b.nid("hs"); g.call(hs, "/Script/Engine.GameplayStatics", "SpawnSoundAttached", inp={
        "Sound": N.obj(N.SW_HISS), "AttachToComponent": b.var("Cracker"), "AttachPointName": "None", "Location": b.vec(0, 0, 0),
        "Rotation": b.m("MakeRotator", Roll="0.0", Pitch="0.0", Yaw="0.0"), "LocationType": "KeepRelativeOffset", "bStopWhenAttachedToDestroyed": "true",
        "VolumeMultiplier": "0.0", "PitchMultiplier": "1.0", "StartTime": "0.0", "bAutoDestroy": "false"})
    g.chain("bp", b.do(E_ACTOR, "SetTickGroup", self=b.me(), NewTickGroup="TG_PostUpdateWork"), b.do_self(BUILD), hs,
            b.setv("Hiss", "@%s.ReturnValue" % hs))
    g.event("tk", E_ACTOR, "ReceiveTick")
    dt = "@tk.DeltaSeconds"
    anchor = lambda: b.self_fn(ANCHOR, out="Anchor")
    gone = b.s_do(E_ACTOR, "K2_DestroyActor", self=b.me())
    vis = b.call(P_WEAPON, "is visible", out="visible", self=b.var("Whip"))
    # the bite counter holsters the whip for a moment (its GrabWeapon notify) and WW Counter takes it back: no release then
    hide = [b.s_do(E_ACTOR, "SetActorHiddenInGame", self=b.me(), bNewHidden="true"), b.s_set("RopeVis", False),
            b.s_if(b.not_(b.var("CounterOn")), [b.s_self(WW.FN["Release"]), b.s_set("FinisherOn", False)])]
    fwd = b.call(E_ACTOR, "GetActorForwardVector", self=b.var("Whip"))
    show = [b.s_self(INIT, Anchor=anchor(), Dir=b.vadd(b.vmul(fwd, 0.3), b.vec(0, 0, -1))),
            b.s_do(E_ACTOR, "SetActorHiddenInGame", self=b.me(), bNewHidden="false"), b.s_set("RopeVis", True)]
    n = b.tv("Rt_steps", "int"); ra = b.tv("Rt_anchor")
    steps = b.m("FTrunc", A=b.div(b.var("RopeAccum"), V.SUBSTEP))
    def one(k):
        a = b.vlerp(b.var("AnchorLast"), b.var(ra), b.div(b.i2f(k), b.i2f(b.var(n))))
        ta = b.tv("Rt_sub")
        return [b.s_set(ta, a), b.s_self(WW.FN["Before Step"], Dt=repr(V.SUBSTEP), Anchor=b.var(ta)),
                b.s_self(STEP, Dt=repr(V.SUBSTEP), Anchor=b.var(ta)), b.s_self(WW.FN["After Step"], Dt=repr(V.SUBSTEP))]
    run = [b.s_set("Rt_anchor", anchor()),
           b.s_set("RopeAccum", b.fmin(b.add(b.var("RopeAccum"), dt), V.SUBSTEP * V.MAX_SUBSTEPS)),
           b.s_set(n, steps),
           b.s_self(FLOOR),
           b.s_self(WW.FN["Input"]),
           b.s_for(1, b.var(n), one),
           b.s_set("RopeAccum", b.sub(b.var("RopeAccum"), b.mul(b.i2f(b.var(n)), V.SUBSTEP))),
           b.s_set("AnchorLast", b.var("Rt_anchor")),
           b.s_self(DRAW),
           b.s_self(WW.FN["Frame"])]
    seen = b.s_if(vis, [b.s_if(b.var("RopeVis"), run, show + run)], [b.s_if(b.var("RopeVis"), hide)])
    tick = b.s_if(b.and_(b.call(K_SYS, "IsValid", Object=b.var("Pick")), b.call(K_SYS, "IsValid", Object=b.var("Whip"))),
                  [b.s_self(WW.FN["Counter"]), seen], [gone])
    g.chain("tk", tick.entry)
    # test hooks for scripts/rope_bp_check.py (the editor's Python cannot call a Blueprint function with locals; events it can)
    g.custom("ti", "WW Test Init", [param("Anchor", VEC), param("Dir", VEC)])
    g.chain("ti", b.do_self(INIT, Anchor="@ti.Anchor", Dir="@ti.Dir"))
    g.custom("ts", "WW Test Step", [param("Dt", "float"), param("Anchor", VEC)])
    g.chain("ts", b.do_self(STEP, Dt="@ts.Dt", Anchor="@ts.Anchor"))
    return g


def rope_class():
    """First pass: the class with its variables and function signatures (the weapon spawns it and names its functions)."""
    temps = {}
    fns = [f_init(temps), f_step(temps), f_anchor(temps), f_tip_speed(temps), f_tangent(temps), f_floor(temps), f_draw(temps), f_build(temps)]
    fns += WW.functions(temps)
    ev = event_graph(temps)
    return blueprint(ROPE, E_ACTOR, variables=rope_vars() + WW.whip_vars() + declared(temps), functions=fns, event_graph=ev)
