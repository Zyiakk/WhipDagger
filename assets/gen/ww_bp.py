"""Statement builder for the WhipDagger Blueprint graphs (on top of ww_expr.X): straight-line code with branches and loops,
written in the order rope.py runs it. Each statement is a block (entry id, exits); seq() joins blocks, so a branch's two
ends and a loop's "Completed" all lead on to the next statement. Temporaries are actor variables (declared by the
generator through B.declared()), as py2bp does it: one statement = one exec node, so a later statement sees the earlier
values, and a pure Array_Get read after an Array_Set reads the new value (cache in a temporary where it must not)."""
from bpdsl import K_MATH, K_ARR, var
from ww_expr import X, VEC, num

VEC_T = VEC


class Blk:
    def __init__(self, entry, exits):
        self.entry, self.exits = entry, exits


class B(X):
    def __init__(self, g, prefix, temps):
        super().__init__(g, prefix)
        self.temps = temps                       # shared {name: type} across graphs: the generator declares them

    # ---- values
    def tv(self, name, t=VEC_T):
        """A temporary actor variable (declared once) -> its name."""
        self.temps.setdefault(name, t); return name

    def get(self, arr, idx):
        """arr[idx] (pure Array_Get; idx an int pin or a literal)."""
        i = self.nid("ag"); self.g.call(i, K_ARR, "Array_Get", inp={"TargetArray": self.var(arr), "Index": idx if isinstance(idx, str) else str(int(idx))})
        return "@%s.Item" % i

    def lit_vec(self, x, y, z): return self.vec(x, y, z)

    def lit_f(self, v):
        """A float literal as a node output (wildcard pins drop literal defaults)."""
        i = self.nid("lf"); self.g.lit_float(i, float(v)); return "@%s.ReturnValue" % i

    def lit_b(self, v):
        i = self.nid("lb"); self.g.lit_bool(i, bool(v)); return "@%s.ReturnValue" % i

    def i_add(self, a, b): return self.addi(a, b)
    def vlen(self, v): return self.m("VSize", A=v)
    def vlerp(self, a, b, t): return self.m("VLerp", A=a, B=b, Alpha=num(t))
    def cross(self, a, b): return self.m("Cross_VectorVector", A=a, B=b)
    def imin(self, a, b): return self.m("Min", A=a if isinstance(a, str) else str(int(a)), B=b if isinstance(b, str) else str(int(b)))
    def imax(self, a, b): return self.m("Max", A=a if isinstance(a, str) else str(int(a)), B=b if isinstance(b, str) else str(int(b)))

    # ---- statements (each returns a Blk)
    def s_set(self, name, val, cls=None, obj=None):
        i = self.setv(name, val, cls=cls, obj=obj); return Blk(i, [i])

    def s_aset(self, arr, idx, val):
        """arr[idx] = val (Array_Set; val must come from a node: a literal on the wildcard Item would be dropped)."""
        i = self.nid("as")
        self.g.call(i, K_ARR, "Array_Set", inp={"TargetArray": self.var(arr), "Index": idx if isinstance(idx, str) else str(int(idx)),
                                                "Item": val, "bSizeToFit": "true"})
        return Blk(i, [i])

    def s_do(this, cls, fn, **inp):            # "this": the pins carry a "self" key (the target)
        i = this.do(cls, fn, **inp); return Blk(i, [i])

    def s_self(this, fn, **inp):
        i = this.do_self(fn, **inp); return Blk(i, [i])

    def s_node(self, i):
        return Blk(i, [i])

    def s_if(self, cond, then=(), other=()):
        b = self.br(cond)
        t = self.seq(*then) if then else None; o = self.seq(*other) if other else None
        if t: self.g.chain(b + ":then", t.entry)
        if o: self.g.chain(b + ":else", o.entry)
        return Blk(b, (t.exits if t else [b + ":then"]) + (o.exits if o else [b + ":else"]))

    def s_for(self, first, last, body):
        """for idx in first..last (inclusive, ForLoop macro); body(idx_pin) -> list of Blk."""
        i = self.nid("fl")
        self.g.n(i, "macro", name="ForLoop", inp={"First Index": first if isinstance(first, str) else str(int(first)),
                                                  "Last Index": last if isinstance(last, str) else str(int(last))})
        blk = self.seq(*body("@%s.Index" % i))
        if blk: self.g.chain(i, blk.entry)                        # Loop Body; the body's end just ends (the macro loops on)
        return Blk(i, [i + ":Completed"])

    def seq(self, *blks):
        """Join blocks in order: every exit of one leads into the next's entry."""
        blks = [b for b in blks if b is not None]
        if not blks: return None
        for a, b in zip(blks, blks[1:]):
            for e in a.exits: self.g.chain(e, b.entry)
        return Blk(blks[0].entry, blks[-1].exits)

    def body(self, *blks):
        """The function's statements from its entry."""
        s = self.seq(*blks)
        if s: self.g.chain("entry", s.entry)
        return s


def declared(temps):
    return [var(k, t) for k, t in sorted(temps.items())]
