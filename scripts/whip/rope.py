"""The whip's rope (spec §3) as plain Python: the reference the Blueprint port (assets/gen/ww_rope.py) follows step by step,
and the bench that tunes values.py offline (tests/test_rope.py, tools/blender/rope_preview.py). Verlet points, distance
passes, ground, a guided pose (rolling loop) for lash and throw, and a helix for the wrap."""
import math
from . import values as V


def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def norm(a): l = length(a); return mul(a, 1.0 / l) if l > 1e-9 else (0.0, 0.0, 0.0)
def lerp(a, b, t): return add(a, mul(sub(b, a), t))


def inv_mass(i, n=V.ROPE_N):
    return 0.0 if i == 0 else 1.0 + V.TIP_LIGHT * i / (n - 1)


def loop_pose(handle, forward, up, phi, n=V.ROPE_N, seg=V.ROPE_SEG, r=V.LOOP_RADIUS):
    """Rolling loop: the lower strand runs `phi` of the way forward from the handle, a half circle of radius r turns up,
    the upper strand runs back to the tip. phi = 0: all of the cord trails back above the handle (wound up)."""
    total = (n - 1) * seg
    a = phi * (total - math.pi * r)
    base = add(handle, mul(forward, a))
    out = []
    for i in range(n):
        s = i * seg
        if s <= a:
            out.append(add(handle, mul(forward, s)))
        elif s <= a + math.pi * r:
            ang = (s - a) / r
            c = add(base, mul(up, r))
            out.append(add(add(c, mul(forward, r * math.sin(ang))), mul(up, -r * math.cos(ang))))
        else:
            out.append(sub(add(base, mul(up, 2 * r)), mul(forward, s - a - math.pi * r)))
    return out


def rest_pose(handle, forward, ground_z, n=V.ROPE_N, seg=V.ROPE_SEG):
    """The cord at rest in front of Jodi: from the handle forward and down to the floor, then lying on along `forward`."""
    f = norm((forward[0], forward[1], 0.0))
    return Rope(handle, (f[0] * 0.5, f[1] * 0.5, -1.0), n, seg, ground_z).p


def helix_step(seg, radius, pitch):
    """Angle between neighbouring points on the helix so that their chord is seg."""
    if seg >= 2 * radius:
        raise ValueError("segment %.1f too long for radius %.1f" % (seg, radius))
    d = 2 * math.asin(seg / (2 * radius))
    for _ in range(6):
        h = pitch * d / (2 * math.pi)
        d = 2 * math.asin(min(1.0, math.sqrt(max(0.0, seg * seg - h * h)) / (2 * radius)))
    return d


def helix(center, axis, toward, count, seg=V.ROPE_SEG, radius=V.WRAP_RADIUS, pitch=V.WRAP_PITCH):
    """count points on a helix around `axis` through `center`, the first one on the side facing `toward`."""
    axis = norm(axis)
    u = norm(sub(toward, mul(axis, dot(toward, axis))))
    v = cross(axis, u)
    d = helix_step(seg, radius, pitch)
    return [add(add(add(center, mul(u, radius * math.cos(j * d))), mul(v, radius * math.sin(j * d))),
                mul(axis, pitch * j * d / (2 * math.pi))) for j in range(count)]


def arc_tangent(theta, radius):
    """Hermite tangent length that bends a spline segment into a circular arc of angle theta."""
    return 4.0 * radius * math.tan(theta / 4.0)


class Rope:
    def __init__(self, anchor, direction=(0.3, 0.0, -1.0), n=V.ROPE_N, seg=V.ROPE_SEG, ground_z=None):
        # not straight down: points pushed onto the floor at one spot would never separate again. With ground_z the cord
        # runs along `direction` down to the floor and lies on along its level part from there (the resting pose).
        self.n, self.seg = n, seg
        d = norm(direction)
        self.p = [add(anchor, mul(d, seg * i)) for i in range(n)]
        if ground_z is not None:
            floor, flat = ground_z + V.ROPE_RADIUS, norm((d[0], d[1], 0.0))
            for i in range(1, n):
                a = self.p[i - 1]
                h = (a[2] - floor) / max(-d[2], 1e-6)      # way along `direction` down to the floor
                if h >= seg:
                    self.p[i] = add(a, mul(d, seg))
                else:                                    # reaches the floor in this step (or lies already): on along it
                    reach = add(a, mul(d, max(h, 0.0)))
                    goal = add((reach[0], reach[1], floor), mul(flat, seg - max(h, 0.0)))
                    self.p[i] = add(a, mul(norm(sub(goal, a)), seg))
        self.q = list(self.p)
        self.w = [inv_mass(i, n) for i in range(n)]
        self.target, self.guide = None, 0.0      # guided pose (list of points) and its pull
        self.fixed = {}                          # index -> position held (wrap)

    def step(self, dt, anchor, ground_z=None):
        self.q[0], self.p[0] = self.p[0], anchor
        g = V.GRAVITY * dt * dt
        for i in range(1, self.n):
            v = mul(sub(self.p[i], self.q[i]), 1.0 - V.DAMPING)
            self.q[i] = self.p[i]
            self.p[i] = add(add(self.p[i], v), (0.0, 0.0, g))
        if self.target is not None:
            for i in range(1, self.n):
                self.p[i] = lerp(self.p[i], self.target[i], self.guide)
        for i, pos in self.fixed.items():
            self.p[i] = pos
        w = [0.0 if i in self.fixed else self.w[i] for i in range(self.n)]
        bend = 2.0 * self.seg * V.BEND_MIN
        for _ in range(V.ITERATIONS):                # one sweep per pass: segment i (stretch only: a cord pulls, it does not
            for i in range(self.n - 1):              # push; pushing buckles it into a zigzag), then the bend over i .. i + 2
                self._length(w, i, pull_only=True)
                if i < self.n - 2: self._bend(w, i, bend)
        self._restore_along(w)                       # pushed-together segments back to length, along the cord
        self._lengths(w, pull_only=True)             # once more, so the bending pass leaves no stretch behind
        if ground_z is not None:
            floor = ground_z + V.ROPE_RADIUS
            for i in range(1, self.n):
                p, q = self.p[i], self.q[i]
                if p[2] < floor and i not in self.fixed:   # a held point stays where it is held (the floor may be the target)
                    f = 1.0 - V.GROUND_FRICTION
                    self.p[i] = (p[0], p[1], floor)
                    self.q[i] = (p[0] - (p[0] - q[0]) * f, p[1] - (p[1] - q[1]) * f, floor)

    def _length(self, w, i, pull_only=False):
        a, b = self.p[i], self.p[i + 1]
        dl = sub(b, a); d = length(dl)
        ws = w[i] + w[i + 1]
        if d < 1e-6 or ws == 0.0 or (pull_only and d < self.seg):
            return
        k = (d - self.seg) / d
        self.p[i] = add(a, mul(dl, k * w[i] / ws))
        self.p[i + 1] = sub(b, mul(dl, k * w[i + 1] / ws))

    def _bend(self, w, i, bend):
        """i and i + 2 never closer than BEND_MIN of two segments (hard), except where the helix holds one of them."""
        a, b = self.p[i], self.p[i + 2]
        dl = sub(b, a); d = length(dl)
        ws = w[i] + w[i + 2]
        if d >= bend or ws == 0.0 or i in self.fixed or i + 2 in self.fixed:
            return
        if d < 1e-6:                                 # on top of each other: part along the cord's own direction
            dl, d = sub(self.p[i + 1], a), 1e-6
            dl = mul(norm(dl) if length(dl) > 1e-9 else (1.0, 0.0, 0.0), 1e-6)
        k = V.BEND_STIFFNESS * (d - bend) / d
        self.p[i] = add(a, mul(dl, k * w[i] / ws))
        self.p[i + 2] = sub(b, mul(dl, k * w[i + 2] / ws))

    def _restore_along(self, w):
        p = self.p
        for i in range(self.n - 1):
            d = length(sub(p[i + 1], p[i]))
            ws = w[i] + w[i + 1]
            if d >= self.seg or ws == 0.0:
                continue
            j0, j1 = max(i - 1, 0), min(i + 2, self.n - 1)
            t = norm(sub(p[j1], p[j0]))                     # the cord's direction here
            short = (self.seg - d) * V.RESTORE
            p[i] = sub(p[i], mul(t, short * w[i] / ws))
            p[i + 1] = add(p[i + 1], mul(t, short * w[i + 1] / ws))

    def _lengths(self, w, pull_only=False):
        for i in range(self.n - 1):
            self._length(w, i, pull_only)

    def tip_speed(self, dt):
        return length(sub(self.p[-1], self.q[-1])) / dt

    def total_length(self):
        return sum(length(sub(self.p[i + 1], self.p[i])) for i in range(self.n - 1))


class Lash:
    """Timeline of one lash on a rope (the Blueprint drives the same phases from montage notifies): wind (blend into the
    wound-up loop pose), strike (loop runs out, accelerating), free. crack is set once, at the end of the strike, if the tip
    is fast enough; crack_at is the tip position then."""
    def __init__(self, rope, forward, up=(0.0, 0.0, 1.0), strike_at=V.WIND_TIME):
        self.rope, self.strike_at = rope, strike_at
        self.f = norm(forward)
        self.u = norm(sub(up, mul(self.f, dot(up, self.f))))
        self.t, self.crack, self.crack_at, self.free_at = 0.0, False, None, None

    def phase(self):
        if self.t < self.strike_at: return "wind"
        if self.t < self.strike_at + V.STRIKE_TIME: return "strike"
        return "free"

    def step(self, dt, handle, ground_z=None):
        ph, r = self.phase(), self.rope
        if ph == "wind":
            r.target = loop_pose(handle, self.f, self.u, 0.0)
            r.guide = V.GUIDE * min(1.0, self.t / V.WIND_TIME)
        elif ph == "strike":
            u = (self.t - self.strike_at) / V.STRIKE_TIME
            r.target, r.guide = loop_pose(handle, self.f, self.u, u ** V.STRIKE_EXP), V.GUIDE
        else:
            was_guided = self.free_at is None
            if was_guided:
                self.free_at = self.t
            u = (self.t - self.free_at) / V.FOLLOW_TIME if V.FOLLOW_TIME > 0.0 else 1.0
            if u < 1.0 and ground_z is not None:     # follow-through: the cord is led down to lie forward, pull fading
                r.target = rest_pose(handle, self.f, ground_z, r.n, r.seg)
                r.guide = V.FOLLOW_GUIDE * (1.0 - u)
            else:
                r.target, r.guide = None, 0.0
        r.step(dt, handle, ground_z)
        if ph == "free" and was_guided and r.tip_speed(dt) >= V.CRACK_SPEED:
            self.crack, self.crack_at = True, r.p[-1]
        self.t += dt


class Wrap:
    """The cord coils around a bone: the point nearest to it (contact) and up to WRAP_POINTS - 1 after it join a helix one
    after the other within WRAP_TIME, contact first; the helix moves with the bone every step. release() frees them."""
    def __init__(self, rope, center, axis):
        self.rope, self.t = rope, 0.0
        n = rope.n
        self.contact = min(range(1, n), key=lambda i: length(sub(rope.p[i], center)))
        self.count = min(V.WRAP_POINTS, n - self.contact)
        self.toward = sub(rope.p[0], center)          # helix starts on the side facing the handle; kept from now on
        rope.target, rope.guide = None, 0.0           # the throw's guided pose lets go: only the helix holds from now on

    def targets(self, center, axis):
        return helix(center, axis, self.toward, self.count)

    def step(self, dt, handle, center, axis, ground_z=None):
        self.t += dt
        joined = min(self.count, 1 + int(self.count * self.t / V.WRAP_TIME))
        tg = self.targets(center, axis)
        self.rope.fixed = {self.contact + j: tg[j] for j in range(joined)}
        self.rope.step(dt, handle, ground_z)

    def holds(self):
        """Enough cord behind the contact for at least WRAP_MIN_POINTS (about one turn)."""
        return self.count >= V.WRAP_MIN_POINTS

    def done(self):
        return len(self.rope.fixed) == self.count

    def release(self):
        self.rope.fixed = {}
