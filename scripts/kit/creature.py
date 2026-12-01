"""Four-legged animals: gait, poses, head and tail for rigged library models (pure Python).

A model with a `rig` (library/builders, e.g. the cat) has moving parts at pivots: four legs,
a head and a tail. Where the animal is comes from its prop track like any prop (a "move" across
the road, a place on a doorstep). This module adds what makes it alive, as a pure function of
time so QC, the shot report and the renderer agree:

- legs swing from the distance travelled, so paws do not skate: a walk (one leg at a time), a
  trot (diagonal pairs) and a gallop (front pair, then hind pair, with the body rocking), chosen
  and blended by speed;
- poses held between moves: stand, sit, lie (a loaf), groom (sitting, licking a raised paw),
  crouch (stalking); each blends in over a moment, and moving stands the animal up;
- the head turns to what it looks at (eyes-lead like a person's), otherwise glances about;
- the tail swishes, rises when it walks and streams out behind when it runs.

Angles are radians in the model's own axes (front is -Y): a leg's +X swings it back, the head's
+X tips it down, +Z turns it to the animal's left; the tail's +X raises it.
"""

import math

from . import mathx as mx

HZ = 48                 # integration rate of the gait phase
GAITS = {               # phase of each leg (fraction of a cycle): fl, fr, bl, br
    "walk": (0.0, 0.5, 0.75, 0.25),
    "trot": (0.0, 0.5, 0.5, 0.0),
    "gallop": (0.0, 0.1, 0.55, 0.65),
}
LEGS = ("leg_fl", "leg_fr", "leg_bl", "leg_br")

# Held poses: body (lift metres, pitch radians: - is nose up), leg angles, head and tail.
POSES = {
    "stand": dict(lift=0.0, pitch=0.0, legs=(0.0, 0.0, 0.0, 0.0), head=(0.0, 0.0), tail=(0.55, 0.0)),
    # head angles are relative to the body: a body sat back nose-up (-0.62) levels its head
    # by tipping it +0.6 down
    "sit": dict(lift=-0.02, pitch=-0.62, legs=(0.62, 0.62, -0.75, -0.75), head=(0.55, 0.0), tail=(-0.3, 0.9)),
    "lie": dict(lift=-0.135, pitch=0.0, legs=(-1.45, -1.45, -1.35, -1.35), head=(0.05, 0.0), tail=(-0.25, 1.0)),
    "crouch": dict(lift=-0.06, pitch=0.12, legs=(-0.45, -0.45, 0.55, 0.55), head=(-0.06, 0.0), tail=(-0.05, 0.0)),
    "groom": dict(lift=-0.02, pitch=-0.62, legs=(-1.25, 0.62, -0.75, -0.75), head=(0.95, 0.32), tail=(-0.3, 0.9)),
}
POSE_BLEND = 0.45       # seconds to settle into a new pose
GAIT_WINDOW = 0.5       # seconds either side whose top speed picks the gait (see _integrate)
GAIT_LEAD = 0.2         # seconds ahead whose speed the legs already stride for
MOVE_EPS = 1e-4         # metres per step below which the animal is standing still
RUN_LOOKAHEAD = 30.0    # seconds a movement is followed to find its top speed
MAX_REACH = 0.8         # sine of the furthest a leg swings from upright while its paw is down
TURN_STEP = 1.0         # radians per second above which a turning animal's paws reposition
DUTY = {"walk": 0.65, "trot": 0.5, "gallop": 0.4}   # fraction of a cycle each paw is on the ground


def _gait_offset(phase, duty, reach):
    """Paw position along the body (metres, + is back) at a point of its gait cycle: on the ground
    (phase < duty) it moves back exactly as far as the body moves forward, so it stays put on the
    ground; in the air it swings forward again."""
    if phase < duty:
        return reach * (phase / duty - 0.5)
    u = (phase - duty) / (1.0 - duty)
    return reach * (0.5 - _smooth(u))


def _smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


class Creature:
    """The living layer of one rigged prop. `poses` and `looks` are filled by the layout
    compiler ({"who": "cat", "do": "sit"}, {"who": "cat", "do": "look", "at": "sam"})."""

    def __init__(self, track, rig):
        self.track, self.rig = track, rig
        self.poses = []         # (t, name, blend seconds)
        self.looks = []         # (t, target or None)
        self._acc = None        # [(cycles, speed)] at HZ
        self.seed = int(mx.hash01(track.id) * 997)

    # ------------------------------------------------------------ compile API
    def pose(self, t, name, blend=POSE_BLEND):
        if name not in POSES:
            raise ValueError(f"{self.track.id}: unknown pose '{name}' (valid: {', '.join(POSES)})")
        self.poses.append((t, name, blend))
        self.poses.sort(key=lambda x: x[0])
        self._acc = None

    def look(self, t, target):
        self.looks.append((t, target))
        self.looks.sort(key=lambda x: x[0])

    def reset(self):
        self._acc = None

    # ------------------------------------------------------------ motion from the track
    def _base_pos(self, t):
        x = self.track._xf_base(t)
        return None if x is None else x[1]

    def _raw_to(self, n):
        """Distance moved in each 1/HZ step, up to step n."""
        while len(self._raw) <= n:
            cur = self._base_pos(len(self._raw) / HZ)
            prev = self._last
            d = 0.0
            if cur is not None and prev is not None:
                d = math.hypot(cur[0] - prev[0], cur[1] - prev[1])
                if d > 0.8:            # a cut to a new place, not a run
                    d = 0.0
            self._raw.append(d)
            self._last = cur

    def _run_speed(self, i):
        """Top speed (m/s) of the movement that step i belongs to (0 when it is still)."""
        self._raw_to(i)
        if self._raw[i] <= MOVE_EPS:
            return 0.0
        if i in self._runs:
            return self._runs[i]
        a = i
        while a > 0 and self._raw[a - 1] > MOVE_EPS:
            a -= 1
        b, cap = i, i + int(RUN_LOOKAHEAD * HZ)
        while b < cap:
            self._raw_to(b + 1)
            if self._raw[b + 1] <= MOVE_EPS:
                break
            b += 1
        top = max(self._raw[a:b + 1]) * HZ
        for k in range(a, b + 1):
            self._runs[k] = top
        return top

    def _integrate(self, t):
        """(gait cycles completed, speed m/s, gait speed m/s) at t, integrating distance / stride.
        The gait speed is the top speed of the movement under way (or starting or ending within
        GAIT_WINDOW seconds), so a trot that sets off or pulls up stays a trot with one stride
        length: its paws keep their rhythm and stay put on the ground, instead of sliding through
        walk and gallop patterns as the body speeds up and slows down."""
        if self._acc is None:
            self._acc = [(0.0, 0.0, 0.0)]
            self._raw = [0.0]
            self._runs = {}
            self._last = self._base_pos(0.0)
        n = int(t * HZ)
        win = int(GAIT_WINDOW * HZ)
        lead = int(GAIT_LEAD * HZ)
        while len(self._acc) <= n + 1:
            i = len(self._acc)
            self._raw_to(i + win + 1)
            d = self._raw[i]
            gait_v = max(self._run_speed(j) for j in range(max(0, i - win), i + win + 1))
            c0, v0, _ = self._acc[-1]
            # the speed it is about to reach sets how far the legs are into their stride, so the
            # paws are already striding when the body starts to move (and do not drag behind it)
            # (the nearer the start, the more it counts: the legs ease into the stride)
            ahead = max(self._raw[i + k] * (1.0 - k / (lead + 1)) for k in range(lead + 1)) * HZ
            v1 = v0 + (d * HZ - v0) * 0.35
            self._acc.append((c0 + d / self.stride(gait_v), max(v1, ahead), gait_v))
        a, b = self._acc[n], self._acc[min(n + 1, len(self._acc) - 1)]
        u = t * HZ - n
        return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u

    def _leg_length(self, name):
        """Pivot to paw: the pivot's height in the model, where the rest pose stands."""
        return self.rig["parts"][name]["at"][2] * self.track.scale

    def stance(self, t):
        """{leg: True} for each paw that is down on the ground at t: in the stance part of its
        gait cycle while the animal travels, all four when it stands (QC holds these still)."""
        cycles, v, gv = self._integrate(t)
        moving = _smooth((v - 0.06) / 0.35)
        if 0.01 < moving < 0.99 or self._turn_rate(t) > TURN_STEP:
            # setting off, pulling up or turning: the paws reposition (rigid legs cannot step
            # clear of the ground), so none of them is held to its spot
            return {leg: False for leg in LEGS}
        if moving <= 0.01:
            _, name = self._pose_at(t)
            settled = all(t0 + bl <= t or t0 > t for (t0, _, bl) in self.poses)
            return {leg: settled and name in (None, "stand", "crouch") for leg in LEGS}
        gw = _smooth((gv - 0.7) / 0.5)
        gg = _smooth((gv - 2.4) / 0.8)
        phases = [mx.lerp(mx.lerp(a, b, gw), c, gg) for a, b, c in zip(GAITS["walk"], GAITS["trot"], GAITS["gallop"])]
        duty = mx.lerp(mx.lerp(DUTY["walk"], DUTY["trot"], gw), DUTY["gallop"], gg)
        # (the first and last few percent of a stance are the paw landing and pushing off)
        return {leg: 0.04 < (cycles + ph) % 1.0 < duty - 0.04 for leg, ph in zip(LEGS, phases)}

    def _turn_rate(self, t, h=1.0 / 48):
        """Radians per second the body turns at t."""
        a, b = self.track._xf_base(t - h), self.track._xf_base(t + h)
        if a is None or b is None:
            return 0.0
        ya, yb = math.atan2(a[0][1][0], a[0][0][0]), math.atan2(b[0][1][0], b[0][0][0])
        return abs(mx.wrap(yb - ya)) / (2 * h)

    def stride(self, v):
        """Metres per full gait cycle: longer strides as it speeds up (a gallop covers ground)."""
        k = self.track.scale * self.rig.get("size", 1.0)
        # no longer than the legs can cover while a paw is down (a faster run takes quicker steps)
        legs = min(self._leg_length(n) for n in LEGS)
        return min(max(0.22, 0.22 + 0.11 * v) * k, 2 * MAX_REACH * legs / self._duty(v))

    @staticmethod
    def _duty(v):
        gw, gg = _smooth((v - 0.7) / 0.5), _smooth((v - 2.4) / 0.8)
        return mx.lerp(mx.lerp(DUTY["walk"], DUTY["trot"], gw), DUTY["gallop"], gg)

    # ------------------------------------------------------------ evaluation
    def _pose_at(self, t):
        cur = dict(POSES["stand"])
        for (t0, name, bl) in self.poses:
            if t0 > t:
                break
            tgt = POSES[name]
            u = 1.0 if bl <= 0 else _smooth((t - t0) / bl)
            cur = _mix(cur, tgt, u)
        name = None
        for (t0, nm, _) in self.poses:
            if t0 <= t:
                name = nm
        return cur, name

    def _look_angles(self, t, body_rot, body_pos):
        """(pitch, yaw) of the head towards the current look target, in the body's frame."""
        stage = self.track.stage
        if not self.looks or stage is None:
            return None
        tgt = None
        t_look = None
        for (t0, target) in self.looks:
            if t0 <= t:
                tgt, t_look = target, t0
        if tgt is None:
            return None
        if isinstance(tgt, str):
            p = stage.performers.get(tgt)
            pt = p.anchor("eyes", t) if p is not None else stage.points.get(tgt)
        else:
            pt = tuple(tgt)
        if pt is None:
            return None
        head = mx.v_add(body_pos, _m3vec(body_rot, (0.0, -0.22 * self.track.scale, 0.33 * self.track.scale)))
        d = _m3tvec(body_rot, mx.v_sub(pt, head))
        yaw = math.atan2(d[0], -d[1])            # + is to the animal's left (its -Y is front)
        pitch = math.atan2(-d[2], math.hypot(d[0], d[1]))
        w = _smooth((t - t_look) / 0.3)
        return mx.clamp(pitch, -0.7, 0.6) * w, mx.clamp(yaw, -1.25, 1.25) * w

    def state(self, t, base):
        """Body offset and part angles at t. `base` is the prop's (rotation, origin) without the
        body pose. Returns (pitch, roll, lift, parts {name: (x, y, z) Euler})."""
        cycles, v, gv = self._integrate(t)
        held, pose_name = self._pose_at(t)
        moving = _smooth((v - 0.06) / 0.35)
        P = _mix(held, POSES["stand"], moving)
        # gait: walk below ~0.9 m/s, trot to ~2.6, gallop above, blended by the gait speed
        gw = _smooth((gv - 0.7) / 0.5)
        gg = _smooth((gv - 2.4) / 0.8)
        phases = [mx.lerp(mx.lerp(a, b, gw), c, gg) for a, b, c in zip(GAITS["walk"], GAITS["trot"], GAITS["gallop"])]
        duty = mx.lerp(mx.lerp(DUTY["walk"], DUTY["trot"], gw), DUTY["gallop"], gg)
        reach = duty * self.stride(gv)         # metres a paw travels under the body while it is down
        legs = {}
        for name, ph, base_a in zip(LEGS, phases, P["legs"]):
            L = self._leg_length(name)
            x = _gait_offset((cycles + ph) % 1.0, duty, reach)
            a = math.asin(mx.clamp(x / L, -0.95, 0.95)) * moving
            legs[name] = (base_a + a, 0.0, 0.0)
        # body: a small bob twice per cycle, a rocking pitch in the gallop
        bob = (0.008 + 0.012 * gw) * abs(math.sin(mx.TAU * cycles)) * moving * self.track.scale
        rock = 0.09 * gg * math.sin(mx.TAU * (cycles + 0.3)) * moving
        pitch = P["pitch"] + rock
        lift = P["lift"] * self.track.scale + bob
        # head: looks, or glances about when it is still; level and forward when it runs
        hp, hy = P["head"]
        r0, o0 = base
        body_rot = _m3mul(r0, _rx(pitch))
        look = self._look_angles(t, body_rot, o0)
        idle = (1 - moving)
        grooming = pose_name == "groom" and moving < 0.5
        if look is not None and not grooming:
            hp, hy = look            # solved in the body's own frame: already relative to it
        else:
            hy += 0.35 * mx.noise1(t * 0.35, self.seed) * idle * (0.3 if grooming else 1.0)
            hp += 0.12 * mx.noise1(t * 0.5, self.seed + 4) * idle
        hp -= rock * 0.8                                            # the head stays level in a gallop
        hp += -0.06 * math.sin(mx.TAU * cycles * 2) * moving        # counter the bob
        parts = {name: legs[name] for name in LEGS}
        if grooming:
            lick = math.sin(t * 9.0) * (1 - moving)
            hp += 0.12 * lick
            fl = legs["leg_fl"]
            parts["leg_fl"] = (fl[0] + 0.08 * lick, fl[1], fl[2])
        parts["head"] = (hp, 0.0, hy)
        # tail: up and gently swishing at rest, streaming out at speed
        tx, tz = P["tail"]
        swish = 0.32 * math.sin(t * 1.7 + self.seed) + 0.18 * mx.noise1(t * 0.8, self.seed + 9)
        tx = mx.lerp(tx, mx.lerp(0.35, -0.35, gg), moving)
        tz = tz * (1 - moving) + swish * (1 - 0.6 * moving) + 0.15 * math.sin(mx.TAU * cycles) * moving
        parts["tail"] = (tx, 0.0, tz)
        return pitch, 0.0, lift, parts


def _mix(a, b, u):
    out = {}
    for k in ("lift", "pitch"):
        out[k] = mx.lerp(a[k], b[k], u)
    out["legs"] = tuple(mx.lerp(x, y, u) for x, y in zip(a["legs"], b["legs"]))
    out["head"] = tuple(mx.lerp(x, y, u) for x, y in zip(a["head"], b["head"]))
    out["tail"] = tuple(mx.lerp(x, y, u) for x, y in zip(a["tail"], b["tail"]))
    return out


def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return ((1, 0, 0), (0, c, -s), (0, s, c))


def _m3mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _m3vec(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def _m3tvec(m, v):
    return tuple(m[0][i] * v[0] + m[1][i] * v[1] + m[2][i] * v[2] for i in range(3))


def paws(track, t):
    """World position of each paw at t ({leg name: (x, y, z)}), from the body pose and the leg
    angles: a leg hangs from its pivot to the ground (its length is the pivot's height in the
    model, where the rest pose stands). Empty for a prop that is not rigged or not on stage."""
    cr = track.creature
    x = track.xf(t)
    if cr is None or x is None:
        return {}
    r, o = x
    k = track.scale
    out = {}
    for name, spec in (cr.rig.get("parts") or {}).items():
        if not name.startswith("leg"):
            continue
        a = (track.part_euler(name, t) or (0.0, 0.0, 0.0))[0]
        px, py, pz = (c * k for c in spec["at"])
        local = (px, py + pz * math.sin(a), pz - pz * math.cos(a))
        out[name] = mx.v_add(o, _m3vec(r, local))
    return out
