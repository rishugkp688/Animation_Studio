"""Props in the hands: pick up, carry, hand over, put down, and use. Pure Python.

A held prop is placed from the holder's *base* pose (walking, sitting, crouching; no gestures),
and the arms then aim at the prop's grips. That order has no loop (the prop never depends on the
arms that reach for it) and keeps the hands on the handles whatever the body does.

R6 arms are rigid: a fist can only be FIST studs from its shoulder. So a two-handed prop goes on
the circle both fists can reach (given its grip width), in the direction a *spot* names: carry
(in front, a little low), chest (hugged level), up (raised overhead), out (offered), low, read,
pour, and for one hand also mouth and ear. One-handed props hang from the fist in the spot's
direction. A spot is a direction, not a place, because the arm's length decides the distance.

Tools (hold = "tool": swords, wands, spoons, torches) instead follow the fist exactly, so they
use the holder's full pose (gestures included); the arm pose comes from a gesture or clip. A
tool points out of the front of the fist ("up"), along the arm ("along"), out of the back
("back"), or straight down whatever the arm does ("down": a spoon in a pot, a lantern on a pole).
A gesture must not aim an arm at a point of the tool that arm holds (that would be a loop).

Every interaction is a timeline on a PropTrack: segments (rest in the world, held by someone at
a spot, tilted) with a blend into each. QC (kit/qc.py) checks the hands stay on the grips and the
prop does not pass through people or furniture, the same as it checks bodies.

Uses are solved from the prop's working end, never tuned by hand: a held state may carry an
exact direction `dir` (out, fwd, up) instead of a named spot, found by `solve_dir` so the cup's
rim reaches the mouth or the spout hangs over the cup; a tool's fist may slide along its handle
(`slide`, within the model's `handle` range) so the spoon's bowl lands in the soup. What each use
must achieve is recorded as a contact (kit/contact.py) and checked on every frame.
"""

import math

from . import mathx as mx

FIST = 1.30          # studs from the shoulder pivot to the centre of the fist
FIST_IN = 0.30       # studs from the arm's axis to the inner face of the fist (two-hand grips)
GRIP_TOL = 0.075     # metres a fist may sit off its grip once the prop is held
ARC = 0.1            # metres a prop rises above the straight line when lifted off or set down
SINK_OK = 0.04       # metres a solved use may press a prop's box into the holder (kit/qc.py allows 0.05)

# Spot directions from the shoulder, in the holder's pelvis frame: (lateral outward, forward, up).
# Forward is -Y in the rig; it is written positive here and flipped when used.
SPOTS_TWO = {
    "carry": (0.0, 2.2, -0.75),
    "chest": (0.0, 2.0, -0.05),
    "out": (0.0, 2.0, 0.35),
    "read": (0.0, 2.0, 0.75),
    "up": (0.0, 0.5, 2.6),
    "low": (0.0, 1.0, -2.0),
    "pour": (0.0, 2.0, 0.2),
}
SPOTS_ONE = {
    "carry": (0.12, 1.0, -0.85),
    "low": (0.3, 0.15, -1.0),
    "out": (0.0, 1.0, 0.05),
    "up": (0.05, 0.45, 1.0),
    "read": (-0.35, 1.0, 0.45),
    "mouth": (-0.55, 0.75, 0.6),
    "ear": (-0.25, 0.1, 1.0),
    "pour": (-0.25, 1.0, 0.0),
}
TOOL_DIRS = {"up": (math.pi / 2, 0.0, 0.0), "along": (math.pi, 0.0, 0.0), "back": (-math.pi / 2, 0.0, 0.0)}   # + "down": world-vertical
SPOT_NAMES = sorted(set(SPOTS_TWO) | set(SPOTS_ONE))
# the screenplay verbs that move a prop (kit/layout.py compiles them, the story gate accepts them)
PROP_ACTIONS = ("pick_up", "put_down", "give", "hold", "drink", "pour", "show", "read", "offer", "call", "hug_prop", "eat", "pull")


def _mat3(m):
    return [[m[i][j] for j in range(3)] for i in range(3)]


def _mat4(r, t):
    return [[r[0][0], r[0][1], r[0][2], t[0]], [r[1][0], r[1][1], r[1][2], t[1]], [r[2][0], r[2][1], r[2][2], t[2]], [0.0, 0.0, 0.0, 1.0]]


def _m3mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _m3vec(a, v):
    return tuple(a[i][0] * v[0] + a[i][1] * v[1] + a[i][2] * v[2] for i in range(3))


def _rz(a):
    return mx.euler_matrix(0.0, 0.0, a)


def _rx(a):
    return mx.euler_matrix(a, 0.0, 0.0)


def mat_to_euler(r):
    """Blender XYZ Euler of a 3x3 rotation (R = Rz Ry Rx)."""
    sy = -r[2][0]
    sy = max(-1.0, min(1.0, sy))
    ry = math.asin(sy)
    if abs(sy) < 0.9999:
        rx = math.atan2(r[2][1], r[2][2])
        rz = math.atan2(r[1][0], r[0][0])
    else:
        rx = math.atan2(-r[1][2], r[1][1])
        rz = 0.0
    return (rx, ry, rz)


def _slerp_rot(a, b, u):
    """Blend two rotations by their Euler angles (shortest way round each)."""
    ea, eb = mat_to_euler(a), mat_to_euler(b)
    e = tuple(x + mx.wrap(y - x) * u for x, y in zip(ea, eb))
    return mx.euler_matrix(*e)


def grips_of(meta):
    g = meta.get("grip") or {}
    if "two" in g:
        return "two", [tuple(p) for p in g["two"]]
    if "one" in g:
        return "one", [tuple(g["one"])]
    return None, []


class PropTrack:
    """Where one prop is at every moment of the film."""

    def __init__(self, pid, mid, meta, scale=1.0, variant=None):
        self.id, self.model, self.meta, self.scale = pid, mid, meta, scale
        self.variant = variant or {}
        self.mode, self.grips = grips_of(meta)
        self.hold = meta.get("hold")
        self.segs = []          # (t, blend, state); state kind: off | world | held
        self.tilts = []         # (t, degrees, blend)
        self.slides = []        # (t, metres up the handle, blend): where a tool's fist holds it
        self.stage = None
        self._cache = {}

    # ------------------------------------------------------------ timeline
    def add(self, t, state, blend=0.0):
        self.segs.append((t, blend, state))
        self.segs.sort(key=lambda x: x[0])
        self._cache.clear()

    def tilt(self, t, deg, blend=0.4):
        self.tilts.append((t, deg, blend))
        self.tilts.sort(key=lambda x: x[0])
        self._cache.clear()

    def slide(self, t, metres, blend=0.3):
        """From t (over `blend`), the fist holds a tool `metres` further up its handle (+Z)."""
        self.slides.append((t, metres, blend))
        self.slides.sort(key=lambda x: x[0])
        self._cache.clear()

    def slide_at(self, t):
        val = 0.0
        for (t0, m, bl) in self.slides:
            if t < t0:
                break
            u = 1.0 if bl <= 0 else mx.clamp((t - t0) / bl)
            val = val + (m - val) * mx.smooth(u)
        return val

    def handle_range(self):
        """(lo, hi) metres along +Z the fist may slide from the grip (0, 0 when the model has no handle)."""
        h = self.meta.get("handle")
        if not h or not self.grips:
            return (0.0, 0.0)
        g = self.grips[0][2]
        return (h[0] - g, h[1] - g)

    def state_at(self, t):
        cur = None
        for (t0, _, st) in self.segs:
            if t0 <= t:
                cur = st
        return cur

    def holder(self, t):
        st = self.state_at(t)
        return st["who"] if st and st["kind"] == "held" else None

    # ------------------------------------------------------------ evaluation
    def _tilt_at(self, t):
        val = 0.0
        for (t0, deg, bl) in self.tilts:
            if t < t0:
                break
            u = 1.0 if bl <= 0 else mx.clamp((t - t0) / bl)
            val = val + (deg - val) * mx.smooth(u)
        return math.radians(val)

    def _held(self, st, t):
        """(rotation, origin) of a held prop from the holder's base pose at t."""
        p = self.stage.performers[st["who"]]
        bp = p.base_pose(t)
        if bp is None:
            return None
        b = p.body
        s = b.s
        pm = bp["mats"]["pelvis"]
        prot = _mat3(pm)
        tilt = self._tilt_at(t)
        hands = st.get("hands") or ("two" if self.mode == "two" else "r")
        if self.hold == "tool":
            side = hands if hands in ("r", "l") else "r"
            return self.tool_xf(p.pose(t)["mats"]["arm_" + side], bp["yaw"], st.get("point", "up"), s, t)
        # tipped about the body's own sideways axis whatever way the prop is turned in the hand
        # (a mug turned round so its handle points out still tips towards the mouth)
        rel = _m3mul(_rx(tilt), _rz(math.radians(st.get("yaw", 0.0))))
        rot = _m3mul(prot, rel)
        spot = st.get("spot", "carry")
        sh_z = 1.55 * s
        lat = 1.52 * s * b.build
        if hands == "two" and self.mode == "two":
            gr, gl = [tuple(c * self.scale for c in g) for g in self.grips]
            gw = abs(gl[0] - gr[0])
            gm = tuple((a + c) / 2 for a, c in zip(gr, gl))
            dx = lat - gw / 2 - FIST_IN * s
            rho = math.sqrt(max((FIST * s) ** 2 - dx * dx, (0.25 * FIST * s) ** 2))
            _, fwd, up = st.get("dir") or SPOTS_TWO.get(spot, SPOTS_TWO["carry"])
            n = math.hypot(fwd, up) or 1.0
            centre = (0.0, -rho * fwd / n, sh_z + rho * up / n)
            # the grips' midpoint goes to the centre: origin = centre - rel . gm (pelvis frame)
            o_local = mx.v_sub(centre, _m3vec(rel, gm))
        else:
            side = hands if hands in ("r", "l") else "r"
            sg = -1.0 if side == "r" else 1.0
            out, fwd, up = st.get("dir") or SPOTS_ONE.get(spot, SPOTS_ONE["carry"])
            d = (sg * out, -fwd, up)
            n = mx.v_len(d) or 1.0
            fist = (sg * lat + FIST * s * d[0] / n, FIST * s * d[1] / n, sh_z + FIST * s * d[2] / n)
            g = tuple(c * self.scale for c in self.grips[0]) if self.grips else (0.0, 0.0, 0.0)
            o_local = mx.v_sub(fist, _m3vec(rel, g))
        return rot, mx.transform(pm, o_local)

    def tool_xf(self, am, yaw, point, s, t):
        """(rotation, origin) of this tool in a fist at the end of the arm matrix `am` (the strike
        solver tries candidate arms with it, so it never needs the holder's pose)."""
        fist = mx.transform(am, (0.0, 0.0, -FIST * s))
        if point == "down":
            # straight down whatever the arm does (a spoon in a pot, a bucket rope, a lantern pole)
            r = _m3mul(_rz(yaw), mx.euler_matrix(math.pi, 0.0, 0.0))
        else:
            r = _m3mul(_mat3(am), mx.euler_matrix(*TOOL_DIRS[point]))
        g0 = self.grips[0] if self.grips else (0.0, 0.0, 0.0)
        g = (g0[0] * self.scale, g0[1] * self.scale, (g0[2] + self.slide_at(t)) * self.scale)
        return r, mx.v_sub(fist, _m3vec(r, g))

    def _flight(self, st, t):
        """Where a struck prop is `t - t0` after the hit: thrown with v0, falling, bouncing on the
        floor (losing `bounce` of its speed each time) and rolling to a stop. Integrated once
        at 240 Hz and kept, so every frame (and QC) reads the same path."""
        key = id(st)
        traj = self._cache.get(("flight", key))
        if traj is None:
            dt = 1.0 / 240
            pos, vel = list(st["p0"]), list(st["v0"])
            floor, r = st["floor"], st.get("r", 0.1)
            dist, out, bounces = 0.0, [], []
            for i in range(int(st.get("span", 8.0) / dt) + 1):
                out.append((tuple(pos), dist))
                on_floor = pos[2] <= floor + 1e-6 and abs(vel[2]) < 1e-6
                if not on_floor:
                    vel[2] -= 9.81 * dt
                else:
                    sp = math.hypot(vel[0], vel[1])
                    k = max(0.0, sp - st.get("roll", 2.0) * dt) / sp if sp > 1e-9 else 0.0
                    vel[0] *= k
                    vel[1] *= k
                step = [v * dt for v in vel]
                nxt = [a + b for a, b in zip(pos, step)]
                hit = _wall_hit(st.get("walls", ()), nxt, r)
                if hit is not None:
                    # off a fence or a wall: the speed into it reverses, losing half, and it stays out
                    n = hit
                    vn = vel[0] * n[0] + vel[1] * n[1] + vel[2] * n[2]
                    if vn < 0:
                        vel = [v - (1 + 0.5) * vn * c for v, c in zip(vel, n)]
                        if abs(vn) > 0.8:
                            bounces.append(round(st["t0"] + (i + 1) * dt, 4))
                    step = [v * dt for v in vel]
                    nxt = [a + b for a, b in zip(pos, step)]
                    if _wall_hit(st.get("walls", ()), nxt, r) is not None:
                        nxt = list(pos)
                pos = nxt
                dist += math.hypot(step[0], step[1])
                if pos[2] < floor:
                    pos[2] = floor
                    if vel[2] < 0:
                        vz = -vel[2] * st.get("bounce", 0.45)
                        if abs(vel[2]) > 0.8:
                            bounces.append(round(st["t0"] + (i + 1) * dt, 4))
                        vel[2] = vz if vz > 0.6 else 0.0
                        vel[0] *= 0.82
                        vel[1] *= 0.82
            traj = (out, dt, bounces)
            self._cache[("flight", key)] = traj
        out, dt, _ = traj
        i = min(len(out) - 1, max(0, int((t - st["t0"]) / dt)))
        pos, dist = out[i]
        # rolling: turn about the horizontal axis across the throw, one radian per radius travelled
        v0 = st["v0"]
        h = math.hypot(v0[0], v0[1]) or 1.0
        spin = dist / max(0.02, st.get("r", 0.1))
        rot = _m3mul(_rz(math.atan2(v0[1], v0[0]) - math.pi / 2), _rx(-spin))
        # the model's origin is the bottom of the ball: spin about its centre
        c = (0.0, 0.0, st.get("r", 0.1))
        return rot, mx.v_sub(mx.v_add(tuple(pos), c), _m3vec(rot, c))

    def bounces(self):
        """Times a struck prop hits the floor hard enough to be heard (for foley)."""
        out = []
        for (_, _, st) in self.segs:
            if st["kind"] == "flight":
                self._flight(st, st["t0"])
                out += self._cache[("flight", id(st))][2]
        return out

    def _state_xf(self, st, t):
        if st is None or st["kind"] == "off":
            return None
        if st["kind"] == "flight":
            return self._flight(st, t)
        if st["kind"] == "world":
            yaw = math.radians(st.get("yaw", 0.0))
            r = _m3mul(_rz(yaw), _rx(self._tilt_at(t) + math.radians(st.get("lie", 0.0))))
            return r, tuple(st["pos"])
        return self._held(st, t)

    def xf(self, t):
        """(3x3 rotation, origin) in world space at t, or None when the prop is not on stage."""
        key = round(t, 4)
        if key in self._cache:
            return self._cache[key]
        idx = None
        for i, (t0, _, _) in enumerate(self.segs):
            if t0 <= t:
                idx = i
        out = None
        if idx is not None:
            t0, blend, st = self.segs[idx]
            cur = self._state_xf(st, t)
            if idx > 0 and blend > 0 and t < t0 + blend and cur is not None:
                pst = self.segs[idx - 1][2]
                prev = self._state_xf(pst, t)
                if prev is not None:
                    u = mx.smooth((t - t0) / blend)
                    pos = mx.v_lerp(prev[1], cur[1], u)
                    if "world" in (pst["kind"], st["kind"]) and self.hold != "tool":
                        # lifted off (or lowered onto) a surface in an arc, never dragged through its edge
                        travel = math.hypot(cur[1][0] - prev[1][0], cur[1][1] - prev[1][1])
                        pos = (pos[0], pos[1], pos[2] + min(ARC, 0.4 * travel) * math.sin(math.pi * u))
                    cur = (_slerp_rot(prev[0], cur[0], u), pos)
            out = cur
        if len(self._cache) > 30000:
            self._cache.clear()
        self._cache[key] = out
        return out

    def matrix(self, t):
        x = self.xf(t)
        if x is None:
            return None
        r, o = x
        k = self.scale
        return [[r[0][0] * k, r[0][1] * k, r[0][2] * k, o[0]], [r[1][0] * k, r[1][1] * k, r[1][2] * k, o[1]],
                [r[2][0] * k, r[2][1] * k, r[2][2] * k, o[2]], [0, 0, 0, 1.0]]

    def point(self, name, t, xf=None):
        """World position of a named model point ("top", "steam", "spout"...) or the centre
        (at t, or for a given (rotation, origin) `xf`, as the solvers try candidate holds)."""
        x = xf or self.xf(t)
        if x is None:
            return None
        r, o = x
        return mx.v_add(o, _m3vec(r, self.local_point(name)))

    def grip_world(self, t):
        x = self.xf(t)
        if x is None:
            return []
        r, o = x
        return [mx.v_add(o, _m3vec(r, tuple(c * self.scale for c in g))) for g in self.grips]

    def obb(self, t, shrink=0.01, xf=None):
        from .rig import OBB
        x = xf or self.xf(t)
        if x is None:
            return None
        r, o = x
        lo, hi = self.meta["bbox"]
        c_local = tuple((a + b) / 2 * self.scale for a, b in zip(lo, hi))
        half = tuple(max(0.002, (b - a) / 2 * self.scale - shrink) for a, b in zip(lo, hi))
        ax = [(r[0][i], r[1][i], r[2][i]) for i in range(3)]
        return OBB(f"prop:{self.id}", mx.v_add(o, _m3vec(r, c_local)), ax, half)

    def obbs(self, t, shrink=0.01):
        """Collision boxes at t: the model's own `collide` boxes when it has them (a dummy is a
        post and a padded body, not the box round its wide base), else its bounding box."""
        boxes = self.meta.get("collide")
        if not boxes:
            b = self.obb(t, shrink)
            return [] if b is None else [b]
        from .rig import OBB
        x = self.xf(t)
        if x is None:
            return []
        r, o = x
        k = self.scale
        ax = [(r[0][i], r[1][i], r[2][i]) for i in range(3)]
        return [OBB(f"prop:{self.id}", mx.v_add(o, _m3vec(r, (cx * k, cy * k, cz * k))), ax,
                    tuple(max(0.002, v * k / 2 - shrink) for v in (w, d, h))) for (cx, cy, cz, w, d, h) in boxes]

    def where(self, t):
        st = self.state_at(t)
        if st is None or st["kind"] == "off":
            return None
        if st["kind"] in ("world", "flight"):
            return st.get("set")
        p = self.stage.performers[st["who"]]
        return p.where(t)

    def settled(self, t):
        """True when no blend is running (QC checks grips only on a settled hold)."""
        for (t0, blend, _) in self.segs:
            if t0 <= t < t0 + blend:
                return False
        for (t0, _, bl) in self.tilts + self.slides:
            if t0 <= t < t0 + bl:
                return False
        return True

    def local_point(self, name):
        """A named model point (or "centre") in the model's own frame, scaled."""
        if name in (None, "", "centre", "center"):
            lo, hi = self.meta["bbox"]
            return tuple((a + b) / 2 * self.scale for a, b in zip(lo, hi))
        pts = self.meta.get("points", {})
        if name not in pts:
            raise KeyError(f"prop {self.id} ({self.model}) has no point '{name}'; it has {sorted(pts)}")
        return tuple(c * self.scale for c in pts[name])


# ---------------------------------------------------------------------- solving a use
def solve_dir(tr, st, t, aim, target, two=False, solids=()):
    """The hold direction (out, fwd, up) that brings `aim(xf)` (a world point of the prop for a
    candidate (rotation, origin)) closest to `target` at t, without pushing the prop into the
    holder's own head or chest, or the prop or the holding arm into furniture (`solids`: world
    OBBs). With `target` None, `aim(xf)` returns the residual vector itself (to reach a region,
    such as the column above a cup, rather than a point). Two-handed props only swing in the
    body's own vertical plane. Returns (dir, residual vector, metres)."""
    from .geom import overlap_depth
    from .rig import OBB, part_boxes
    holder = tr.stage.performers[st["who"]]
    pose = holder.pose(t, gestures=False)
    body = part_boxes(holder.body, pose["mats"], shrink=0.004) if pose else {}
    body = [body[k] for k in ("head", "torso") if k in body]
    s = holder.body.s
    hands = st.get("hands") or "r"
    sides = ("r", "l") if hands == "two" else (hands,)
    pivots = {sd: pose["mats"]["arm_" + sd] for sd in sides} if pose else {}

    def arm_box(sd, fist):
        m = pivots[sd]
        piv = (m[0][3], m[1][3], m[2][3])
        d = mx.v_norm(mx.v_sub(fist, piv))
        side = mx.v_cross(d, (0.0, 0.0, 1.0))
        side = mx.v_norm(side) if mx.v_len(side) > 1e-6 else (1.0, 0.0, 0.0)
        up = mx.v_cross(side, d)
        return OBB("arm", mx.v_add(piv, mx.v_scale(d, 0.55 * s)), (side, up, d), (0.45 * s, 0.46 * s, 0.98 * s))

    def cost(az, el):
        d = (math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el))
        x = tr._held(dict(st, dir=d), t)
        if x is None:
            return (1e9, (0.0, 0.0, 0.0), d)
        v = aim(x) if target is None else mx.v_sub(target, aim(x))
        box = tr.obb(t, xf=x)
        sink = max([overlap_depth(box, b) for b in body] or [0.0])
        pen = 4.0 * max(0.0, sink - SINK_OK)
        if solids:
            r, o = x
            boxes = [box]
            for sd, g in zip(sides, tr.grips if len(sides) == 2 else tr.grips[:1]):
                if sd in pivots:
                    boxes.append(arm_box(sd, mx.v_add(o, _m3vec(r, tuple(c * tr.scale for c in g)))))
            hit = max(overlap_depth(b, sb) for b in boxes for sb in solids)
            pen += 4.0 * max(0.0, hit - 0.015)
        return (mx.v_len(v) + pen, v, d)
    azs = [0.0] if two else [math.radians(a) for a in range(-70, 91, 5)]
    els = [math.radians(e) for e in range(-85, 86, 5)]
    best, ba, be = None, 0.0, 0.0
    for a in azs:
        for e in els:
            c = cost(a, e)
            if best is None or c[0] < best[0]:
                best, ba, be = c, a, e
    step = math.radians(2.5)
    while step > 2e-4:
        for da, de in ((step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step)):
            if two and da:
                continue
            c = cost(ba + da, be + de)
            if c[0] < best[0] - 1e-9:
                best, ba, be = c, ba + da, be + de
                break
        else:
            step /= 2
    return best[2], best[1], mx.v_len(best[1])


def tool_offset(tr, yaw, t, point):
    """World vector from the fist to a tool's named point, for a tool held pointing down."""
    r = _m3mul(_rz(yaw), mx.euler_matrix(math.pi, 0.0, 0.0))
    g0 = tr.grips[0] if tr.grips else (0.0, 0.0, 0.0)
    g = (g0[0] * tr.scale, g0[1] * tr.scale, (g0[2] + tr.slide_at(t)) * tr.scale)
    return _m3vec(r, mx.v_sub(tr.local_point(point), g))


def move_hint(p, v, set_offset=(0.0, 0.0, 0.0), t=None):
    """How to move a performer by the world vector v, in the screenplay's words."""
    yaw = p.base(t)["yaw"] if t is not None and p.base(t) else p.state["yaw"]
    f = (math.sin(yaw), -math.cos(yaw))
    left = (math.cos(yaw), math.sin(yaw))
    fwd = v[0] * f[0] + v[1] * f[1]
    lat = v[0] * left[0] + v[1] * left[1]
    parts = []
    if abs(fwd) >= 0.01:
        parts.append(f"{abs(fwd):.2f} m {'forward' if fwd > 0 else 'back'}")
    if abs(lat) >= 0.01:
        parts.append(f"{abs(lat):.2f} m to {'the left' if lat > 0 else 'the right'}")
    out = ""
    if parts:
        root = p.base(t)["root"] if t is not None and p.base(t) else p.state["pos"]
        x, y = root[0] + v[0] - set_offset[0], root[1] + v[1] - set_offset[1]
        out = f"move {p.id} {' and '.join(parts)} (to about [{x:.2f}, {y:.2f}])"
    if abs(v[2]) >= 0.015:
        out += ("; " if out else "") + (f"it is still {abs(v[2]):.2f} m too {'low' if v[2] > 0 else 'high'}, which moving cannot fix: "
                                        "another spot, a crouch, or a higher or lower surface")
    return out


def reach_hint(p, side, target, t, set_offset=(0.0, 0.0, 0.0)):
    """Where to stand so a rigid arm reaches `target`: an R6 arm aims, so what matters is the
    target's distance from the shoulder, not from where the fist is now. "" when it is in reach."""
    am = p.pose(t)["mats"]["arm_" + side]
    piv = (am[0][3], am[1][3], am[2][3])
    R = FIST * p.body.s * 0.95
    d = mx.v_sub(target, piv)
    if mx.v_len(d) <= R / 0.95 * 0.98:
        return ""
    hd = math.hypot(d[0], d[1])
    if abs(d[2]) >= R:
        # straight above or below is still too far: stand under it and say what is left
        u = (d[0] / hd, d[1] / hd) if hd > 1e-6 else (0.0, 0.0)
        out = move_hint(p, (u[0] * hd, u[1] * hd, 0.0), set_offset, t)
        gap = abs(d[2]) - R
        return (out + "; " if out else "") + (f"even then it is {gap:.2f} m too {'high' if d[2] > 0 else 'low'} for the arm: "
                                              f"{'a crouch, a lower spot' if d[2] < 0 else 'a step up, a higher spot'} or a bigger actor")
    need = hd - math.sqrt(R * R - d[2] * d[2])
    return move_hint(p, (d[0] / hd * need, d[1] / hd * need, 0.0), set_offset, t)


# ---------------------------------------------------------------------- the holding gesture
def fist_world(perf, mats, side):
    return mx.transform(mats["arm_" + side], (0.0, 0.0, -FIST * perf.body.s))


def g_handle(ctx, lt, dur, p):
    """Arms reach for and hold a prop's grips (upright props), or keep a tool ready."""
    tr = ctx.p.stage.props[p["prop"]]
    hands = p.get("hands", "two")
    if tr.hold == "tool":
        side = hands if hands in ("r", "l") else "r"
        if p.get("aim") is not None:
            return {"arm_" + side: ctx.aim("arm_" + side, ctx.target(p["aim"]))}
        sg = 1 if side == "r" else -1
        return {"arm_" + side: tuple(p.get("ready", (-0.12, -0.08 * sg, 0.0)))}
    grips = tr.grip_world(ctx.t)
    if not grips:
        return {}
    pm = ctx.mats["pelvis"]
    lateral = (pm[0][0], pm[1][0], pm[2][0])        # pelvis +X: the character's left
    s = ctx.p.body.s
    out = {}
    if hands == "two" and len(grips) == 2:
        # the prop may face either way: give each hand the grip on its own side
        gr, gl = grips
        if mx.v_dot(mx.v_sub(gr, gl), lateral) > 0:
            gr, gl = gl, gr
        out["arm_r"] = ctx.aim("arm_r", mx.v_sub(gr, mx.v_scale(lateral, FIST_IN * s)))
        out["arm_l"] = ctx.aim("arm_l", mx.v_add(gl, mx.v_scale(lateral, FIST_IN * s)))
    else:
        side = hands if hands in ("r", "l") else "r"
        out["arm_" + side] = ctx.aim("arm_" + side, grips[0])
    return out


def g_stir(ctx, lt, dur, p):
    """The tool's working end circles inside the pot (kit/layout.py solves where, from the pot's
    hollow and the tool's length); the arm aims the fist where that end needs it. Without a tool
    (an old screenplay) the hand itself circles over the point, raised by `lift`."""
    side = p.get("hand", "r")
    c = ctx.target(p["at"])
    r = p.get("radius", 0.05)
    w = mx.TAU * p.get("hz", 0.9) * lt
    tgt = (c[0] + r * math.cos(w), c[1] + r * math.sin(w), c[2] + p.get("lift", 0.0))
    if p.get("tool"):
        tr = ctx.p.stage.props[p["tool"]]
        bp = ctx.p.base_pose(ctx.t)
        off = tool_offset(tr, bp["yaw"] if bp else 0.0, ctx.t, p["work"])
        tgt = mx.v_sub(tgt, off)
    return {"arm_" + side: ctx.aim("arm_" + side, tgt)}


def _wall_hit(walls, origin, r):
    """Outward unit normal of the first solid box a ball (origin at its bottom, radius r) is in."""
    c = (origin[0], origin[1], origin[2] + r)
    for b in walls:
        d = mx.v_sub(c, b.centre)
        best = None
        for i, ax in enumerate(b.axes):
            q = mx.v_dot(d, ax)
            pen = b.half[i] + r - abs(q)
            if pen <= 0:
                break
            if best is None or pen < best[0]:
                best = (pen, ax if q > 0 else mx.v_scale(ax, -1.0))
        else:
            return best[1]
    return None


def _slerp_dir(a, b, u):
    """Unit direction from a to b by angle, u in [0, 1]."""
    a, b = mx.v_norm(a), mx.v_norm(b)
    c = max(-1.0, min(1.0, mx.v_dot(a, b)))
    th = math.acos(c)
    if th < 1e-6:
        return a
    if th > math.pi - 1e-3:            # opposite: go round through a perpendicular
        perp = mx.v_norm(mx.v_cross(a, (0.0, 0.0, 1.0))) if abs(a[2]) < 0.9 else (1.0, 0.0, 0.0)
        return _slerp_dir(a, perp, u * 2) if u < 0.5 else _slerp_dir(perp, b, u * 2 - 1)
    sa = math.sin(th)
    return mx.v_add(mx.v_scale(a, math.sin((1 - u) * th) / sa), mx.v_scale(b, math.sin(u * th) / sa))


def strike_dir(p, lt):
    """The striking arm's direction (pelvis frame) at local time lt: held at the wind-up, then
    accelerating into the impact (1 - cos easing: still at the start, fastest at the hit), then
    decelerating through the follow-through at the same angular speed it hit with (sin easing),
    so the swing has no kink at the impact frame."""
    t_ready, t_hit, t_end = p["t_ready"], p["t_hit"], p["t_end"]
    if lt <= t_ready:
        return p["d_wind"]
    if lt <= t_hit:
        u = (lt - t_ready) / max(1e-6, t_hit - t_ready)
        return _slerp_dir(p["d_wind"], p["d_hit"], 1 - math.cos(u * math.pi / 2))
    u = min(1.0, (lt - t_hit) / max(1e-6, t_end - t_hit))
    return _slerp_dir(p["d_hit"], p["d_follow"], math.sin(u * math.pi / 2))


def g_strike(ctx, lt, dur, p):
    """A swing or a punch solved in kit/layout.py: the arm passes the solved impact direction
    exactly at the impact frame."""
    arm = "arm_" + p["hand"]
    piv = ctx.mats[arm]
    o = (piv[0][3], piv[1][3], piv[2][3])
    d = mx.rotate(ctx.mats["pelvis"], strike_dir(p, lt))
    return {arm: ctx.aim(arm, mx.v_add(o, d), p.get("roll", 0.0))}


def handle_contacts(p):
    out = [("arm_*", "set", 0.05)]
    if p.get("with"):
        out += [("arm_*", p["with"] + ":arm_*", 0.15)]
    return out


def register(gestures, Gesture):
    gestures["handle"] = Gesture(g_handle, 0.45, 0.4, contacts=handle_contacts)
    gestures["stir"] = Gesture(g_stir, 0.35, 0.35, contacts=lambda p: [("arm_" + p.get("hand", "r"), "set", 0.05)],
                               lean=lambda lt, dur, p: (p.get("lean", 0.0), 0.0))
    gestures["strike"] = Gesture(g_strike, 0.3, 0.35, lean=lambda lt, dur, p: (p.get("lean", 0.0), 0.0))
    gestures["handle"].dir_blend = gestures["stir"].dir_blend = gestures["strike"].dir_blend = True
    return gestures
