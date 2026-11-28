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
"""

import math

from . import mathx as mx

FIST = 1.30          # studs from the shoulder pivot to the centre of the fist
FIST_IN = 0.30       # studs from the arm's axis to the inner face of the fist (two-hand grips)
GRIP_TOL = 0.075     # metres a fist may sit off its grip once the prop is held
ARC = 0.1            # metres a prop rises above the straight line when lifted off or set down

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
PROP_ACTIONS = ("pick_up", "put_down", "give", "hold", "drink", "pour", "show", "read", "offer", "call", "hug_prop", "eat")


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
            am = p.pose(t)["mats"]["arm_" + side]
            fist = mx.transform(am, (0.0, 0.0, -FIST * s))
            if st.get("point", "up") == "down":
                # straight down whatever the arm does (a spoon in a pot, a bucket rope, a lantern pole)
                r = _m3mul(_rz(bp["yaw"]), mx.euler_matrix(math.pi, 0.0, 0.0))
            else:
                r = _m3mul(_mat3(am), mx.euler_matrix(*TOOL_DIRS[st.get("point", "up")]))
            g = tuple(c * self.scale for c in self.grips[0]) if self.grips else (0.0, 0.0, 0.0)
            return r, mx.v_sub(fist, _m3vec(r, g))
        rel = _m3mul(_rz(math.radians(st.get("yaw", 0.0))), _rx(tilt))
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
            _, fwd, up = SPOTS_TWO.get(spot, SPOTS_TWO["carry"])
            n = math.hypot(fwd, up) or 1.0
            centre = (0.0, -rho * fwd / n, sh_z + rho * up / n)
            # the grips' midpoint goes to the centre: origin = centre - rel . gm (pelvis frame)
            o_local = mx.v_sub(centre, _m3vec(rel, gm))
        else:
            side = hands if hands in ("r", "l") else "r"
            sg = -1.0 if side == "r" else 1.0
            out, fwd, up = SPOTS_ONE.get(spot, SPOTS_ONE["carry"])
            d = (sg * out, -fwd, up)
            n = mx.v_len(d) or 1.0
            fist = (sg * lat + FIST * s * d[0] / n, FIST * s * d[1] / n, sh_z + FIST * s * d[2] / n)
            g = tuple(c * self.scale for c in self.grips[0]) if self.grips else (0.0, 0.0, 0.0)
            o_local = mx.v_sub(fist, _m3vec(rel, g))
        return rot, mx.transform(pm, o_local)

    def _state_xf(self, st, t):
        if st is None or st["kind"] == "off":
            return None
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

    def point(self, name, t):
        """World position of a named model point ("top", "steam", "spout"...) or the centre."""
        x = self.xf(t)
        if x is None:
            return None
        r, o = x
        if name in (None, "", "centre", "center"):
            lo, hi = self.meta["bbox"]
            local = tuple((a + b) / 2 * self.scale for a, b in zip(lo, hi))
        else:
            pts = self.meta.get("points", {})
            if name not in pts:
                raise KeyError(f"prop {self.id} ({self.model}) has no point '{name}'; it has {sorted(pts)}")
            local = tuple(c * self.scale for c in pts[name])
        return mx.v_add(o, _m3vec(r, local))

    def grip_world(self, t):
        x = self.xf(t)
        if x is None:
            return []
        r, o = x
        return [mx.v_add(o, _m3vec(r, tuple(c * self.scale for c in g))) for g in self.grips]

    def obb(self, t, shrink=0.01):
        from .rig import OBB
        x = self.xf(t)
        if x is None:
            return None
        r, o = x
        lo, hi = self.meta["bbox"]
        c_local = tuple((a + b) / 2 * self.scale for a, b in zip(lo, hi))
        half = tuple(max(0.002, (b - a) / 2 * self.scale - shrink) for a, b in zip(lo, hi))
        ax = [(r[0][i], r[1][i], r[2][i]) for i in range(3)]
        return OBB(f"prop:{self.id}", mx.v_add(o, _m3vec(r, c_local)), ax, half)

    def where(self, t):
        st = self.state_at(t)
        if st is None or st["kind"] == "off":
            return None
        if st["kind"] == "world":
            return st.get("set")
        p = self.stage.performers[st["who"]]
        return p.where(t)

    def settled(self, t):
        """True when no blend is running (QC checks grips only on a settled hold)."""
        for (t0, blend, _) in self.segs:
            if t0 <= t < t0 + blend:
                return False
        for (t0, _, bl) in self.tilts:
            if t0 <= t < t0 + bl:
                return False
        return True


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
    """The hand circles over a point (stirring a pot with the spoon in that hand)."""
    side = p.get("hand", "r")
    c = ctx.target(p["at"])
    r = p.get("radius", 0.05)
    w = mx.TAU * p.get("hz", 0.9) * lt
    tgt = (c[0] + r * math.cos(w), c[1] + r * math.sin(w), c[2] + p.get("lift", 0.0))
    return {"arm_" + side: ctx.aim("arm_" + side, tgt)}


def handle_contacts(p):
    out = [("arm_*", "set", 0.05)]
    if p.get("with"):
        out += [("arm_*", p["with"] + ":arm_*", 0.15)]
    return out


def register(gestures, Gesture):
    gestures["handle"] = Gesture(g_handle, 0.45, 0.4, contacts=handle_contacts)
    gestures["stir"] = Gesture(g_stir, 0.35, 0.35, contacts=lambda p: [("arm_" + p.get("hand", "r"), "set", 0.05)])
    gestures["handle"].dir_blend = gestures["stir"].dir_blend = True
    return gestures
