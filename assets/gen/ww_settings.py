"""WhipDagger stage 6 (plan Task 11): BP_WW_Settings, the page's actor (spawned in every level by the Blueprint Loader's row), its
save SG_WW, and WW_Rope's WW Setting that reads it. Pattern: HellsingJackal's hj_settings.py, without a push: WW_Rope reads the
values when it needs them (damage, zones, stagger, who may be wrapped).
- BeginPlay: Load Settings (SG_WW in slot ui.SLOT, if there is one).
- Get AltUI Value(Key): each setting on the page's scale (toggles 1 / 0, the zone in m); Get AltUI Greyed: ui.GREYED (an Execute toggle while its Wrap toggle is off).
- On AltUI Changed: the setting from the page (toggles > 0.5, numbers clamped), saved; the button Put Item to Bag(WW_Whip, 1);
  Reset to default: every ui.DEFAULTS, saved.
- WW Setting(Key) on WW_Rope: GetActorOfClass(BP_WW_Settings), the value on WW Setting's scale (the zone x 100, cm); without the
  actor (no Blueprint Loader) values.SETTINGS."""
from bpdsl import G, blueprint, fn, param, var, datatable, K_GS, E_ACTOR, P_CPB
from ww_expr import X, num
from scripts.whip import names as N, values as V, ui as UI
import modui as mu

LOAD, SAVE = "Load Settings", "Save Settings"
SETTINGS_PIN, SG_PIN = "AsBP WW Settings", "AsSG WW"


def lit(v):
    return ("true" if v else "false") if isinstance(v, bool) else num(v)


def setting_vars():
    return [var(k, "bool" if isinstance(v, bool) else "float", default=lit(v)) for k, v in UI.DEFAULTS.items()]


def page_value(x, k, obj=None):
    v = x.var(k, N.SETTINGS if obj else None, obj)
    return x.sel(v, 1.0, 0.0) if UI.kind(k) == "Toggle" else v


def by_key(x, key, values):
    out = "0.0"
    for k, v in values.items():
        out = x.sel(x.m("EqualEqual_NameName", A=key, B=k), v, out)
    return out


def f_get_value():
    g = G(); x = X(g, "gv")
    g.chain("entry", x.ret(Value=by_key(x, "@entry.Key", {k: page_value(x, k) for k in UI.DEFAULTS})))
    return fn(mu.GET_VALUE, graph=g)


def f_get_greyed():
    """A field of ui.GREYED while its toggle is off (Execute followers / NPCs without Wrap followers / NPCs)."""
    g = G(); x = X(g, "gg")
    out = "false"
    for k, toggle in UI.GREYED.items():
        out = x.or_(out, x.and_(x.m("EqualEqual_NameName", A="@entry.Key", B=k), x.not_(x.var(toggle))))
    g.chain("entry", x.ret(Greyed=out))
    return fn(mu.GET_GREYED, graph=g)


def f_load():
    g = G(); x = X(g, "ld")
    ex = x.nid("ex"); g.call(ex, K_GS, "DoesSaveGameExist", inp={"SlotName": UI.SLOT, "UserIndex": "0"})
    b = x.br("@%s.ReturnValue" % ex)
    lg = x.nid("lg"); g.call(lg, K_GS, "LoadGameFromSlot", inp={"SlotName": UI.SLOT, "UserIndex": "0"})
    c = x.nid("c"); g.cast(c, N.SG, "@%s.ReturnValue" % lg, pure=False, miss="ignore")
    sets = [x.setv(k, x.var(k, N.SG, "@%s.%s" % (c, SG_PIN))) for k in UI.DEFAULTS]
    g.chain("entry", ex, b); g.chain(b + ":then", lg, c, *sets)
    return fn(LOAD, graph=g)


def f_save():
    g = G(); x = X(g, "sv")
    mk = x.nid("mk"); g.call(mk, K_GS, "CreateSaveGameObject", inp={"SaveGameClass": N.cls(N.SG)})
    c = x.nid("c"); g.cast(c, N.SG, "@%s.ReturnValue" % mk, pure=True)
    sets = [x.setv(k, x.var(k), cls=N.SG, obj="@%s.%s" % (c, SG_PIN)) for k in UI.DEFAULTS]
    sv = x.do(K_GS, "SaveGameToSlot", SaveGameObject="@%s.ReturnValue" % mk, SlotName=UI.SLOT, UserIndex="0")
    g.chain("entry", mk, *sets, sv)
    return fn(SAVE, graph=g)


def page_value_in(x, t, lo, hi):
    if t == "Toggle": return x.gt("@oc.Value", 0.5)
    return x.m("FClamp", Value="@oc.Value", Min=num(lo), Max=num(hi))


def events():
    g = G(); x = X(g, "oc")
    g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    g.chain("bp", x.do_self(LOAD))
    g.event("oc", mu.INTERFACE_CLASS, mu.ON_CHANGED)
    prev = "oc"
    save = x.do_self(SAVE)
    for k, t, _, lo, hi, _ in UI.SETTINGS:
        b = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=k))
        g.chain(prev, b); g.chain(b + ":then", x.setv(k, page_value_in(x, t, lo, hi)), save)
        prev = b + ":else"
    pc = x.call(K_GS, "GetPlayerCharacter", WorldContextObject=x.me(), PlayerIndex="0")
    c = x.nid("pc"); g.cast(c, P_CPB, pc, pure=True)
    bg = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=UI.GIVE_WHIP))
    give = x.do(P_CPB, "Put Item to Bag", self="@%s.AsCharacter Player Base" % c, **{"item name": N.ROW, "num": "1", "is clothing": "false", "fx": "true"})
    g.chain(prev, bg); g.chain(bg + ":then", give)
    reset = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=UI.RESET))
    g.chain(bg + ":else", reset)
    g.chain(reset + ":then", *[x.setv(k, lit(v)) for k, v in UI.DEFAULTS.items()], save)
    return g


def save_game():
    return blueprint(N.SG, "/Script/Engine.SaveGame", variables=setting_vars())


def settings_bp():
    return blueprint(N.SETTINGS, E_ACTOR, interfaces=[mu.INTERFACE], variables=setting_vars(),
                     functions=[f_get_value(), f_get_greyed(), f_load(), f_save()], event_graph=events())


def page_tables():
    return [datatable(N.ROOT + "/" + mu.ENTRIES_TABLE, mu.ENTRY_STRUCT, rows=UI.entry_rows(N.cls(N.SETTINGS))),
            datatable(N.ROOT + "/" + mu.FIELDS_TABLE, mu.FIELD_STRUCT, rows=UI.field_rows()),
            datatable(N.ROOT + "/TKA_BlueprintLoader", N.BPL_STRUCT, rows={N.MOD: {"Actor Class": N.cls(N.SETTINGS)}})]


def f_rope_setting():
    """WW Setting(Key) on WW_Rope -> Value: from the level's BP_WW_Settings (zone x 100: cm); without one values.SETTINGS."""
    g = G(); x = X(g, "rs")
    ga = x.nid("ga"); g.call(ga, K_GS, "GetActorOfClass", inp={"ActorClass": N.cls(N.SETTINGS)})
    cs = x.nid("cs"); g.cast(cs, N.SETTINGS, "@%s.ReturnValue" % ga, pure=True)
    act = "@%s.%s" % (cs, SETTINGS_PIN)
    have = x.br(x.call("/Script/Engine.KismetSystemLibrary", "IsValid", Object=act))
    live = {k: (x.mul(page_value(x, k, act), UI.SCALE[k]) if k in UI.SCALE else page_value(x, k, act)) for k in UI.DEFAULTS}
    r = x.ret(Value=by_key(x, "@entry.Key", live))
    r2 = x.ret(Value=by_key(x, "@entry.Key", {k: float(v) for k, v in V.SETTINGS.items()}))
    g.chain("entry", ga, have); g.chain(have + ":then", r); g.chain(have + ":else", r2)
    return fn("WW Setting", [param("Key", "name")], [param("Value", "float")], pure=True, graph=g)
