"""Character performance: locomotion, posture, gestures, gaze, face and lip-sync.

Pure Python. A Performer holds absolute-time timelines that the layout compiler
fills from the screenplay. `pose(t)` returns the full rig pose plus face channels
for one instant; the Blender builder bakes it and QC measures it, so what is
checked is exactly what renders.

Locomotion is solved from world-space footprints: a stance foot is a fixed world
point and the rigid R6 leg is aimed at it, with the hip height derived from the
leg length (an inverted pendulum). Stance feet therefore cannot slide.
"""

import bisect
import math

from . import mathx as mx
from .choreo import Clock, warped
from .rig import Body, joint_matrices, points, aim_euler, limb_dir

FPS = 24

# Face atlases (index -> name). Faces are drawn in kit/faces.py in the same order. A face is
# layered: eye shape, brows, mouth, two overlays (tears, blush, sweat...), and a pupil style and
# size, so a few dozen pieces mix into hundreds of faces. Brows are their own layer: the old eye
# cells carried their brows, BROW_OF keeps each old eye's own brow so old faces look the same.
EYES = ["open", "happy", "closed", "closed_happy", "closed_sad", "sad", "sad_wet", "wide",
        "worried", "angry", "determined", "soft", "half", "grumpy", "shut_tight", "look_up",
        "squint", "wide_wet", "wince", "tired", "glare"]
BROWS = ["none", "neutral", "happy", "low", "low_happy", "sad", "sad_soft", "raised", "worried",
         "angry", "determined", "soft", "flat", "grumpy", "pained", "skeptical"]
MOUTHS = ["flat", "smile", "grin", "frown", "wobble", "o_small", "o_big", "talk_a",
          "talk_e", "talk_o", "smirk", "grit", "soft_smile", "flat_small", "frown_small", "shout",
          "bawl", "gasp", "teeth_smile", "wavy", "pout", "smile_open", "grimace", "tongue"]
EXTRAS = ["none", "tears", "tear_drop", "blush", "ugly_tears", "sweat", "anger_vein", "gloom",
          "blush_big", "dark_circles", "sniffle", "sparkle"]
PUPILS = ["normal", "sparkle", "dot", "heart"]
BROW_OF = {"open": "neutral", "happy": "happy", "closed": "low", "closed_happy": "low_happy",
           "closed_sad": "sad", "sad": "sad", "sad_wet": "sad", "wide": "raised", "worried": "worried",
           "angry": "angry", "determined": "determined", "soft": "soft", "half": "flat", "grumpy": "grumpy",
           "shut_tight": "pained", "look_up": "sad_soft", "squint": "happy", "wide_wet": "worried",
           "wince": "pained", "tired": "flat", "glare": "angry"}
CLOSED_OF = {"sad": "closed_sad", "sad_wet": "closed_sad", "worried": "closed_sad", "wide": "closed",
             "happy": "closed_happy", "soft": "closed", "look_up": "closed", "wide_wet": "closed_sad",
             "squint": "closed_happy", "tired": "closed", "glare": "closed"}
NO_BLINK = ("closed", "closed_happy", "closed_sad", "shut_tight", "wince")


def _x(eyes, mouth, extra="none", brows=None, pupil="normal", size=1.0):
    return dict(eyes=eyes, brows=brows or BROW_OF[eyes], mouth=mouth, extra=extra, pupil=pupil, size=size)


EXPRESSIONS = {
    "neutral": _x("open", "flat"),
    "calm": _x("soft", "flat_small"),
    "happy": _x("happy", "smile"),
    "joy": _x("closed_happy", "grin"),
    "tender": _x("soft", "soft_smile", size=1.1),
    "sad": _x("sad", "frown_small"),
    "hurt": _x("sad_wet", "wobble", size=1.1),
    "teary": _x("sad_wet", "wobble", "tear_drop", size=1.12),
    "cry": _x("closed_sad", "wobble", "tears"),
    "sob": _x("shut_tight", "shout", "tears"),
    "cry_smile": _x("closed_happy", "soft_smile", "tears"),
    "teary_smile": _x("sad_wet", "soft_smile", "tear_drop", size=1.1),
    "shock": _x("wide", "o_big", size=0.7),
    "surprise": _x("wide", "o_small", size=0.85),
    "worried": _x("worried", "flat_small"),
    "scared": _x("wide", "grit", size=0.72),
    "angry": _x("angry", "grit", size=0.9),
    "grumpy": _x("grumpy", "frown_small"),
    "determined": _x("determined", "flat"),
    "sleepy": _x("half", "flat_small"),
    "smirk": _x("half", "smirk"),
    "shy": _x("soft", "soft_smile", "blush"),
    "hopeful": _x("look_up", "soft_smile", size=1.1),
    "eyes_closed": _x("closed", "flat_small"),
    "peaceful": _x("closed", "soft_smile"),
    # layered faces (2026-12): brows, pupils and overlays mixed
    "ugly_cry": _x("shut_tight", "bawl", "ugly_tears+blush_big", brows="pained"),
    "bawl": _x("wince", "bawl", "ugly_tears+sniffle", brows="pained"),
    "gasp": _x("wide", "gasp", brows="worried", size=0.7),
    "horror": _x("wide", "grimace", "gloom+sweat", brows="worried", pupil="dot", size=0.6),
    "realise": _x("wide_wet", "o_small", "gloom", brows="worried", size=0.75),
    "nervous": _x("open", "wavy", "sweat", brows="worried", size=0.9),
    "embarrassed": _x("squint", "wavy", "blush_big+sweat", brows="worried"),
    "furious": _x("glare", "shout", "anger_vein", brows="angry", size=0.75),
    "annoyed": _x("half", "flat", "anger_vein", brows="grumpy"),
    "suspicious": _x("half", "smirk", brows="skeptical"),
    "confused": _x("open", "pout", brows="skeptical"),
    "pout": _x("soft", "pout", "blush", brows="sad_soft"),
    "excited": _x("open", "smile_open", "sparkle", brows="raised", pupil="sparkle", size=1.2),
    "in_love": _x("soft", "soft_smile", "blush_big", pupil="heart", size=1.15),
    "proud": _x("closed_happy", "teeth_smile", brows="raised"),
    "laugh": _x("squint", "smile_open", brows="happy"),
    "exhausted": _x("tired", "o_small", "dark_circles+sweat", brows="sad_soft", size=0.95),
    "pained": _x("wince", "grimace", "sweat", brows="pained"),
    "relieved": _x("closed_happy", "smile", "sweat", brows="sad_soft"),
    "silly": _x("squint", "tongue", brows="happy"),
    "dazed": _x("half", "o_small", brows="flat", pupil="dot", size=0.8),
    "heartbroken": _x("sad_wet", "frown", "tear_drop+gloom", brows="pained", size=1.12),
    "touched": _x("wide_wet", "soft_smile", "tear_drop+blush", brows="sad_soft", size=1.15),
}
FACE_KEYS = ("eyes", "brows", "mouth", "extra", "pupil", "size")
TABLES = {"eyes": EYES, "brows": BROWS, "mouth": MOUTHS, "pupil": PUPILS}
# the face vocabulary other modules may use (the style seam): every layer and its pieces
FACE_LAYERS = dict(TABLES, extra=EXTRAS)


def face_spec(expr):
    """The layers of an expression: a name from EXPRESSIONS, or a mix such as {"base": "sad",
    "brows": "angry", "extra": "tears+blush", "size": 0.8} (any layer over a named face)."""
    if isinstance(expr, str):
        if expr not in EXPRESSIONS:
            raise ValueError(f"unknown expression '{expr}'. Use one of {sorted(EXPRESSIONS)}, or a mix "
                             f"{{\"base\": \"sad\", \"brows\": \"angry\"}} of layers {', '.join(FACE_KEYS)}")
        return dict(EXPRESSIONS[expr])
    if not isinstance(expr, dict):
        raise ValueError(f"an expression is a name or a mix of layers, not {expr!r}")
    bad = set(expr) - set(FACE_KEYS) - {"base"}
    if bad:
        raise ValueError(f"unknown face layer(s) {sorted(bad)}: use base, {', '.join(FACE_KEYS)}")
    spec = face_spec(expr.get("base", "neutral"))
    if "eyes" in expr and "brows" not in expr:
        spec["brows"] = BROW_OF.get(expr["eyes"], spec["brows"])
    spec.update({k: v for k, v in expr.items() if k != "base"})
    for k, table in TABLES.items():
        if spec[k] not in table:
            raise ValueError(f"unknown {k} '{spec[k]}' (valid: {', '.join(table)})")
    for x in str(spec["extra"]).split("+"):
        if x not in EXTRAS:
            raise ValueError(f"unknown face extra '{x}' (valid: {', '.join(EXTRAS)}; join two with '+')")
    if len(str(spec["extra"]).split("+")) > 2:
        raise ValueError("a face takes at most two extras ('tears+blush')")
    if not 0.4 <= float(spec["size"]) <= 1.6:
        raise ValueError(f"pupil size {spec['size']} is out of 0.4..1.6")
    return spec


def expr_name(expr):
    """A label for an expression: its name, or the base of a mix plus what it changes."""
    if isinstance(expr, str):
        return expr
    return expr.get("base", "neutral") + "+" + "+".join(f"{k}:{expr[k]}" for k in FACE_KEYS if k in expr)


def face_code(expr):
    """Atlas indices (eyes, brows, mouth, extra, extra2, pupil) and pupil size of an expression."""
    f = face_spec(expr)
    xs = (str(f["extra"]).split("+") + ["none"])[:2]
    return (EYES.index(f["eyes"]), BROWS.index(f["brows"]), MOUTHS.index(f["mouth"]),
            EXTRAS.index(xs[0]), EXTRAS.index(xs[1]), PUPILS.index(f["pupil"]), float(f["size"]))


class Segment:
    __slots__ = ("kind", "t0", "t1", "data")

    def __init__(self, kind, t0, t1, **data):
        self.kind, self.t0, self.t1, self.data = kind, t0, t1, data


def _path_build(pts):
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return cum


def _path_at(pts, cum, s):
    s = mx.clamp(s, 0.0, cum[-1])
    i = max(0, min(len(pts) - 2, bisect.bisect_right(cum, s) - 1))
    seg = cum[i + 1] - cum[i] or 1e-9
    u = (s - cum[i]) / seg
    a, b = pts[i], pts[i + 1]
    pos = (mx.lerp(a[0], b[0], u), mx.lerp(a[1], b[1], u))
    d = (b[0] - a[0], b[1] - a[1])
    n = math.hypot(*d) or 1.0
    return pos, (d[0] / n, d[1] / n)


def _heading_at(pts, cum, s, look=0.35):
    """Smoothed path heading (yaw) using a short look-ahead/behind window."""
    a, _ = _path_at(pts, cum, s - look)
    b, _ = _path_at(pts, cum, s + look)
    if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
        _, d = _path_at(pts, cum, s)
        return math.atan2(d[0], -d[1])
    return math.atan2(b[0] - a[0], -(b[1] - a[1]))


RUN_FAST_STRIDE = 0.9  # a run faster than normal needs a stride no longer than this fraction
RIDE_RAMP = 0.3     # fraction of a ride spent speeding up (and slowing down) at an eased end
RIDE_LEAN = 0.32    # radians a rider leans forward over the handlebars
CROUCH_STEP = 0.25    # extra radians the freed leg swings per unit of crouch change per second...
CROUCH_STEP_MAX = 0.45  # ...at most: it lifts its foot and steps instead of skating
CROUCH_STEP_LEAD = 0.12  # seconds either side the crouch change is measured over
RIDE_SURGE = 0.06   # extra lean (radians) per m/s^2 of braking: the lurch that makes a hard stop read
PEDAL_METRES_PER_TURN = 2.2   # one turn of the cranks moves the bike this far (scaled by bike size)
SEAT_POSTURE = {"bed": "bed", "ride": "ride"}


def ride_ease(u, ease="both", r=RIDE_RAMP):
    """Distance fraction at time fraction u for a ride that starts from rest ("in"), stops
    ("out"), does both, or cruises ("none"); speed is constant between the ramps."""
    a = r if ease in ("both", "in") else 0.0
    b = r if ease in ("both", "out") else 0.0
    v = 1.0 / (1.0 - a / 2 - b / 2)
    if a and u < a:
        return v * u * u / (2 * a)
    if b and u > 1 - b:
        w = 1 - u
        return 1 - v * w * w / (2 * b)
    return v * (u - a / 2)


# Walk styles: how a person moves says who they are and how they feel before they speak.
# speed and stride scale the walk, lift the foot clearance; lean (radians forward), neck (head
# pitch, + is down), swing (arm swing), arm_fwd/arm_out (arms carried forward or away from the
# body), roll (side sway of the hips), limp (0..0.7: one step hurried, the other dragged).
# They live in kit/attitude.py with the moods: every mood walks its own way, and every old walk
# style is a preset there (one table, no duplicates).
from . import attitude as _att  # noqa: E402
WALK_STYLES = {n: _att.gait(n) for n in _att.names()}
STYLE_DEFAULTS = dict(_att.GAIT)


def walk_style(name):
    if name is None:
        name = "normal"
    try:
        return _att.gait_of(name)
    except ValueError as e:
        raise ValueError(f"unknown walk style '{name}' (valid: {', '.join(WALK_STYLES)})") from e


class Walk:
    """Footprint plan for one walk/run segment along a path."""

    def __init__(self, body, pts, t0, t1, start_feet, start_yaw, run=False, end_yaw=None, backward=False, style=None):
        self.body, self.pts, self.t0, self.t1, self.run = body, pts, t0, t1, run
        self.backward = backward
        self.style = style or walk_style(None)
        self.cum = _path_build(pts)
        self.L = self.cum[-1]
        self.start_yaw = start_yaw
        self.end_yaw = end_yaw
        T = max(t1 - t0, 1e-3)
        self.ramp = min(0.28 if run else 0.38, T / 3)
        self.vmax = self.L / max(T - self.ramp, 1e-3)
        # a run's stride is already at the rigid leg's limit (longer ones sink a foot corner or
        # slide the planted foot): a style may shorten it, never lengthen it
        k_stride = min(self.style["stride"], 1.0) if run else self.style["stride"]
        stride = body.leg * (1.15 if run else 0.72) * k_stride
        self.n = max(1, round(self.L / stride)) if self.L > 0.05 else 0
        self.D = self.L / self.n if self.n else 0.0
        lat = body.lateral
        # Footprints: index -> (side, world xy, s_value). Side alternates starting with right.
        prints = []
        self.start_feet = start_feet
        for j in range(1, self.n + 2):
            side = "r" if j % 2 else "l"
            sj = min(j * self.D, self.L)
            pos, d = _path_at(pts, self.cum, sj)
            yaw = _heading_at(pts, self.cum, sj) + (math.pi if backward else 0.0) if j <= self.n else (end_yaw if end_yaw is not None else _heading_at(pts, self.cum, sj) + (math.pi if backward else 0.0))
            nx, ny = math.cos(yaw), math.sin(yaw)  # local +X (character's left) in world
            off = lat if side == "l" else -lat
            prints.append((side, (pos[0] + nx * off, pos[1] + ny * off), sj))
        self.prints = prints

    def speed_frac(self, t):
        """Current speed as a fraction of cruise speed (0 at rest, 1 when cruising)."""
        u = t - self.t0
        T = self.t1 - self.t0
        r = self.ramp
        if u <= 0 or u >= T:
            return 0.0
        if u < r:
            return u / r
        if u > T - r:
            return (T - u) / r
        return 1.0

    def s_at(self, t):
        s = self._s_even(t)
        a = self.style["limp"]
        if a and self.D > 0:
            # a limp: over each pair of steps the body hurries off the hurt leg and drags onto
            # it (distance warped, never backwards: the slope stays above 1 - a)
            P = 2 * self.D
            s = s - a * P / mx.TAU * math.sin(mx.TAU * s / P)
        return s

    def _s_even(self, t):
        u = t - self.t0
        T = self.t1 - self.t0
        r, v = self.ramp, self.vmax
        if u <= 0:
            return 0.0
        if u >= T:
            return self.L
        if u < r:
            return 0.5 * v / r * u * u
        if u > T - r:
            w = T - u
            return self.L - 0.5 * v / r * w * w
        return 0.5 * v * r + v * (u - r)

    def feet_at(self, t, floor):
        """World foot targets and which feet are planted."""
        s = self.s_at(t)
        D = self.D or 1.0
        feet, planted = {}, {}
        prev = {"r": self.start_feet["r"], "l": self.start_feet["l"]}
        for j, (side, pos, sj) in enumerate(self.prints, start=1):
            lift_s = max(0.0, (j - 1.5) * D)
            land_s = min(self.L, (j - 0.5) * D) if j <= self.n else self.L
            if j > self.n:
                lift_s = max(0.0, (self.n - 0.5) * D)
            if s < lift_s:
                break
            if s >= land_s - 1e-9:
                prev[side] = (pos[0], pos[1], floor)
                continue
            p = mx.smooth((s - lift_s) / max(land_s - lift_s, 1e-6))
            a = prev[side]
            lift = (0.07 if self.run else 0.035) * self.style["lift"] * self.body.k * math.sin(math.pi * p)
            feet[side] = (mx.lerp(a[0], pos[0], p), mx.lerp(a[1], pos[1], p), floor + lift)
            planted[side] = False
        for side in ("r", "l"):
            if side not in feet:
                feet[side] = prev[side]
                planted[side] = True
        return s, feet, planted

    def yaw_at(self, t):
        s = self.s_at(t)
        if self.L < 0.05:
            return self.start_yaw
        h = _heading_at(self.pts, self.cum, s) + (math.pi if self.backward else 0.0)
        # The opening turn takes longer the further it has to go (a 180 used to take 0.35 s).
        h0 = _heading_at(self.pts, self.cum, 0.0) + (math.pi if self.backward else 0.0)
        turn = 0.35 + 0.3 * abs(mx.wrap(h0 - self.start_yaw)) / math.pi
        u = mx.smooth((t - self.t0) / turn)
        yaw = mx.angle_lerp(self.start_yaw, h, u)
        if self.end_yaw is not None:
            w = mx.smooth((t - (self.t1 - 0.35)) / 0.35)
            yaw = mx.angle_lerp(yaw, self.end_yaw, w)
        return yaw


# Secondary motion: what the body does because it has mass. A damped spring driven by the body's
# own acceleration: arms swing on after a stop and settle, the head nods, a turn leaves the head
# behind for a beat. Gains are radians per (m/s^2 / (rad/s)^2) of spring displacement.
SECONDARY_DT = 1.0 / 48
SECONDARY_HZ = 1.7         # how fast the overlap swings (arms ~ a pendulum)
SECONDARY_DAMP = 0.32      # how fast it settles (a couple of visible swings)
SECONDARY_WINDOW = 1.2     # seconds of history the spring remembers
SECONDARY_JUMP = 12.0      # m/s: faster than anyone moves is a cut or a placement, not motion
SECONDARY_ARM = 3.2        # a walk stop (about 3 m/s^2) swings the arms ~0.18 rad forward
SECONDARY_ARM_SIDE = 1.2
SECONDARY_NOD = 1.1
SECONDARY_HEAD_YAW = 0.35  # a quick quarter turn leaves the head ~0.1 rad behind

# Layer masks: which parts of the body a gesture or clip may move. A layer stack resolves by
# priority ("priority": n, higher wins where layers overlap) and weight ("intensity"), so a walk,
# a carry, a wave, a look and a line combine without a dedicated clip.
PARTS = ("legs", "hips", "spine", "arm_r", "arm_l", "head", "face")
MASKS = {"full": frozenset(PARTS), "upper": frozenset(("spine", "arm_r", "arm_l", "head", "face")),
         "lower": frozenset(("legs", "hips")), "arms": frozenset(("arm_r", "arm_l")), "head": frozenset(("head", "face")),
         **{p: frozenset((p,)) for p in PARTS}}
MASK_OF = {"arm_r": "arm_r", "arm_l": "arm_l", "neck": "head", "neck_set": "head", "gaze": "head", "leg_r": "legs",
           "leg_l": "legs", "lift": "hips", "body": "hips"}     # "body" tilts the whole body about the feet


def layer_mask(spec, name=""):
    """A mask spec ("upper", "arm_r", ["arms", "head"]) as a set of parts; None: the layer's own channels."""
    if spec in (None, "full"):
        return None
    out = set()
    for x in ([spec] if isinstance(spec, str) else spec):
        if x not in MASKS:
            raise ValueError(f"{name}: unknown mask '{x}' (valid: {', '.join(MASKS)})")
        out |= MASKS[x]
    return frozenset(out)


class Performer:
    def __init__(self, cid, scale=1.0, build=1.0, seed=0):
        self.id = cid
        self.body = Body(scale, build)
        self.seed = seed or int(mx.hash01(cid) * 1000)
        self.segments = []      # locomotion and posture, chronological
        self.gestures = []      # (t0, t1, name, params)
        self.looks = []         # (t, target)
        self.faces = []         # (t, expr)
        self.talks = []         # (t0, t1, envelope, env_fps)
        self.badges = []        # (t, text)
        self.allow = []         # allowed contacts for QC: (t0, t1, my_part_glob, other_glob, max_depth)
        self.stage = None
        self.events = []        # foley events: (t, kind, data)
        self.outfits = []       # (t, outfit name)
        self.moods = []         # (t, mood spec): body attitude (kit/attitude.py), timed like faces
        self.secondary = True   # overlap and settle after stops and turns (SECONDARY_*)
        self._walks = {}
        self.state = None       # running end state while compiling
        self.clock = Clock()    # world time per film time (kit/choreo.py: rewinds)

    # ------------------------------------------------------------ compile API
    def place(self, t, pos, yaw, floor=0.0, posture="stand", seat=None, where=None):
        lat = self.body.lateral
        nx, ny = math.cos(yaw), math.sin(yaw)
        feet = {"r": (pos[0] - nx * lat, pos[1] - ny * lat, floor), "l": (pos[0] + nx * lat, pos[1] + ny * lat, floor)}
        self.state = dict(pos=tuple(pos[:2]), yaw=yaw, floor=floor, posture=posture, seat=seat, feet=feet, where=where)
        self.segments.append(Segment("place", t, t, state=dict(self.state)))

    def walk(self, t0, path, speed=1.15, run=False, end_yaw=None, duration=None, backward=False, style=None):
        st = self.state
        pts = [st["pos"]] + [tuple(p[:2]) for p in path]
        L = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        k = self.body.k
        sty = walk_style(style)
        if duration is None:
            # a run's stride is at the rigid leg's limit: only a shortened stride may also be quicker
            # (a full-length fast run slid the planted foot mid-stride: found by `studio.py lab grid`)
            run_k = min(sty["speed"], 1.15) if min(sty["stride"], 1.0) <= RUN_FAST_STRIDE else min(sty["speed"], 1.0)
            v = speed * (2.6 if run else 1.0) * (0.82 + 0.18 * k) * (run_k if run else sty["speed"])
            duration = L / v + (0.28 if run else 0.38)
        t1 = t0 + max(duration, 0.4)
        if backward:
            duration = duration or (L / (0.6 * speed) + 0.3)
            t1 = t0 + max(duration, 0.4)
        w = Walk(self.body, pts, t0, t1, st["feet"], st["yaw"], run, end_yaw, backward, style=sty)
        seg = Segment("walk", t0, t1, walk=w, run=run)
        self.segments.append(seg)
        final_yaw = w.yaw_at(t1)
        _, feet, _ = w.feet_at(t1 + 1e-4, st["floor"])
        self.state = dict(st, pos=pts[-1], yaw=final_yaw, feet=feet)
        for j, (side, pos, sj) in enumerate(w.prints, start=1):
            land_s = min(w.L, (j - 0.5) * w.D) if j <= w.n else w.L
            # time when s reaches land_s
            tt = self._time_for_s(w, land_s)
            self.events.append((tt, "run_step" if run else "step", {"side": side, "style": sty["name"]}))
        return t1

    @staticmethod
    def _time_for_s(w, s):
        lo, hi = w.t0, w.t1
        for _ in range(40):
            mid = (lo + hi) / 2
            if w.s_at(mid) < s:
                lo = mid
            else:
                hi = mid
        return hi

    def turn(self, t0, yaw, duration=0.55):
        st = self.state
        t1 = t0 + duration
        self.segments.append(Segment("turn", t0, t1, a=st["yaw"], b=yaw, pos=st["pos"], feet=st["feet"], floor=st["floor"]))
        lat = self.body.lateral
        nx, ny = math.cos(yaw), math.sin(yaw)
        p = st["pos"]
        feet = {"r": (p[0] - nx * lat, p[1] - ny * lat, st["floor"]), "l": (p[0] + nx * lat, p[1] + ny * lat, st["floor"])}
        self.events.append((t0 + duration * 0.45, "shuffle", {}))
        self.state = dict(st, yaw=yaw, feet=feet)
        return t1

    def sit(self, t0, seat, duration=0.7):
        """seat: dict(x, y, z (seat top), yaw, kind='chair'|'bed')"""
        st = self.state
        t1 = t0 + duration
        self.segments.append(Segment("sit", t0, t1, a=dict(st), seat=seat))
        self.events.append((t0 + duration * 0.8, "sit", {}))
        self.state = dict(st, posture=SEAT_POSTURE.get(seat.get("kind"), "sit"), seat=seat, yaw=seat["yaw"])
        return t1

    def ride(self, t0, path, duration, ease="both", skid=False):
        """Ride a bicycle (posture "ride", mounted with sit() on a seat of kind "ride") along
        `path` (points after the current position) in `duration` seconds. `ease`: "both" starts
        and stops, "in" starts and keeps going, "out" arrives and brakes, "none" cruises (chain
        rides across cuts with in / none / out so the speed never jumps)."""
        st = self.state
        if st.get("posture") != "ride":
            raise ValueError(f"{self.id}: ride needs a mounted bicycle first (\"do\": \"mount\")")
        pts = [st["pos"]] + [tuple(p[:2]) for p in path]
        cum = _path_build(pts)
        t1 = t0 + max(duration, 0.3)
        seat0 = st["seat"]
        seg = Segment("ride", t0, t1, pts=pts, cum=cum, ease=ease, seat=seat0, s0=seat0.get("s", 0.0), skid=skid)
        self.segments.append(seg)
        end_pos, _ = _path_at(pts, cum, cum[-1])
        yaw = _heading_at(pts, cum, cum[-1]) if cum[-1] > 0.05 else st["yaw"]
        seat = dict(seat0, x=end_pos[0], y=end_pos[1], yaw=yaw, s=seat0.get("s", 0.0) + cum[-1])
        self.state = dict(st, pos=end_pos, yaw=yaw, seat=seat)
        self.events.append((t0, "ride", {"dur": t1 - t0, "dist": cum[-1]}))
        return t1

    @staticmethod
    def _ride_u(seg, t):
        """Fraction of the ride's distance covered at t: constant speed with acceleration ramps
        (RIDE_RAMP of the time) at the ends the segment's `ease` names."""
        u = mx.clamp((t - seg.t0) / max(seg.t1 - seg.t0, 1e-6))
        return ride_ease(u, seg.data["ease"])

    def stand_up(self, t0, to=None, duration=0.7):
        st = self.state
        seat = st["seat"]
        yaw = seat["yaw"]
        fx, fy = math.sin(yaw), -math.cos(yaw)
        dest = to or (seat["x"] + fx * 0.42 * self.body.k, seat["y"] + fy * 0.42 * self.body.k)
        t1 = t0 + duration
        self.segments.append(Segment("stand_up", t0, t1, seat=seat, dest=dest, floor=st["floor"]))
        lat = self.body.lateral
        nx, ny = math.cos(yaw), math.sin(yaw)
        feet = {"r": (dest[0] - nx * lat, dest[1] - ny * lat, st["floor"]), "l": (dest[0] + nx * lat, dest[1] + ny * lat, st["floor"])}
        self.state = dict(st, posture="stand", seat=None, pos=dest, feet=feet)
        return t1

    def crouch(self, t0, down=True, duration=0.45):
        self.segments.append(Segment("crouch" if down else "uncrouch", t0, t0 + duration))
        self.state = dict(self.state, posture="crouch" if down else "stand")
        return t0 + duration

    def gesture(self, t0, t1, name, **params):
        if name in ("hug", "ruffle", "hold_hand", "hold_shoulders") and "who" not in params:
            raise ValueError(f"{self.id}: '{name}' needs a partner, e.g. \"with\": \"mom\"")
        self.gestures.append((t0, t1, name, params))
        g = GESTURES.get(name)
        if g and g.contacts:
            for part, other, depth in g.contacts(params):
                self.allow.append((t0, t1, part, other, depth))

    def look(self, t, target):
        self.looks.append((t, target))
        self.looks.sort(key=lambda x: x[0])

    def face(self, t, expr):
        try:
            face_spec(expr)
        except ValueError as e:
            raise ValueError(f"{self.id}: {e}")
        self.faces.append((t, expr))
        self.faces.sort(key=lambda x: x[0])

    def mood(self, t, spec):
        """From t the whole body carries this mood (posture, gait of later walks, gesture energy, idle)."""
        try:
            _att.posture(spec)
        except ValueError as e:
            raise ValueError(f"{self.id}: {e}")
        self.moods.append((t, spec))
        self.moods.sort(key=lambda x: x[0])

    @warped(0)
    def outfit_at(self, t):
        """The outfit worn at t (scene wardrobe, then any "wear" action; a rewind undoes a change)."""
        cur = "default"
        for (t0, nm) in sorted(self.outfits, key=lambda x: x[0]):
            if t0 <= t + 1e-9:
                cur = nm
        return cur

    @warped(0)
    def mood_at(self, t):
        """The mood spec in force at t (None: neutral)."""
        cur = None
        for (t0, spec) in self.moods:
            if t0 > t + 1e-9:
                break
            cur = spec
        return cur

    def talk(self, t0, envelope, env_fps):
        self.talks.append((t0, t0 + len(envelope) / env_fps, envelope, env_fps))

    def badge(self, t, text):
        self.badges.append((t, str(text)))
        self.badges.sort(key=lambda x: x[0])

    # ------------------------------------------------------------ evaluation
    def _segment_at(self, t):
        cur = None
        for seg in self.segments:
            if seg.t0 <= t + 1e-9:
                cur = seg
            else:
                break
        return cur

    def _state_before(self, seg):
        """End state of everything before `seg`; reconstructed by replaying."""
        return seg.data.get("a")

    @warped(0)
    def where(self, t):
        st = None
        for seg in self.segments:
            if seg.kind == "place" and seg.t0 <= t + 1e-9:
                st = seg.data["state"].get("where")
        return st

    @warped(0)
    def base(self, t):
        """Locomotion/posture layer: root, pelvis and leg targets. No gestures."""
        b = self.body
        # Replay segments to find the active one and the state it starts from.
        state = None
        active = None
        # A placement (scene start) overwrites everything before it, including a walk still in
        # progress from the previous scene: replay from the latest placement at or before t.
        start = 0
        for i, seg in enumerate(self.segments):
            if seg.t0 > t + 1e-9:
                break
            if seg.kind == "place":
                start = i
        for seg in self.segments[start:]:
            if seg.t0 > t + 1e-9:
                break
            if seg.kind == "place":
                state = dict(seg.data["state"])
                active = None
                continue
            if t < seg.t1:
                active = seg
                break
            state = self._apply_end(state, seg)
            active = None
        if state is None:
            return None
        out = dict(root=(state["pos"][0], state["pos"][1], state["floor"]), yaw=state["yaw"], floor=state["floor"],
                   posture=state["posture"], feet=dict(state["feet"]), planted={"r": True, "l": True},
                   sit=0.0, crouch=0.0, seat=state.get("seat"), moving=0.0, run=False, swing=0.0, where=state.get("where"))
        if state["posture"] in ("sit", "bed", "ride"):
            out["sit"] = 1.0
        if state["posture"] == "crouch":
            out["crouch"] = 1.0
        if active is None:
            return out
        u = (t - active.t0) / max(active.t1 - active.t0, 1e-6)
        k = active.kind
        if k == "walk":
            w = active.data["walk"]
            s, feet, planted = w.feet_at(t, state["floor"])
            pos, _ = _path_at(w.pts, w.cum, s)
            out.update(root=(pos[0], pos[1], state["floor"]), yaw=w.yaw_at(t), feet=feet, planted=planted,
                       moving=1.0, run=active.data["run"], speed=w.speed_frac(t), style=w.style, step=s / (w.D or 1.0))
        elif k == "turn":
            d = active.data
            yaw = mx.angle_lerp(d["a"], d["b"], mx.smooth(u))
            lat = b.lateral
            p = d["pos"]

            def foot(side, y):
                nx, ny = math.cos(y), math.sin(y)
                o = lat if side == "l" else -lat
                return (p[0] + nx * o, p[1] + ny * o, d["floor"])
            feet, planted = {}, {}
            # Two quick steps: right foot moves in the first half, left in the second.
            for side, (lo, hi) in (("r", (0.0, 0.55)), ("l", (0.45, 1.0))):
                if u <= lo:
                    feet[side], planted[side] = d["feet"][side], True
                elif u >= hi:
                    feet[side], planted[side] = foot(side, d["b"]), True
                else:
                    q = mx.smooth((u - lo) / (hi - lo))
                    a, c = d["feet"][side], foot(side, d["b"])
                    feet[side] = (mx.lerp(a[0], c[0], q), mx.lerp(a[1], c[1], q), d["floor"] + 0.03 * b.k * math.sin(math.pi * q))
                    planted[side] = False
            out.update(yaw=yaw, feet=feet, planted=planted, moving=0.3)
        elif k == "sit":
            seat = active.data["seat"]
            a = active.data["a"]
            # The hips travel back over the seat only as fast as the knees bend: moving the
            # root first (as before) swept straight legs through the seat.
            sw = mx.smooth((u - 0.15) / 0.85)
            q = sw ** 2
            out.update(root=(mx.lerp(a["pos"][0], seat["x"], q), mx.lerp(a["pos"][1], seat["y"], q), state["floor"]),
                       yaw=mx.angle_lerp(a["yaw"], seat["yaw"], mx.smooth(u * 1.6)), sit=sw, seat=seat)
        elif k == "stand_up":
            seat, dest = active.data["seat"], active.data["dest"]
            q = mx.ease_out(min(u / 0.6, 1.0))
            y = seat["yaw"]
            lat = b.lateral
            nx, ny = math.cos(y), math.sin(y)
            feet = {"r": (dest[0] - nx * lat, dest[1] - ny * lat, state["floor"]), "l": (dest[0] + nx * lat, dest[1] + ny * lat, state["floor"])}
            out.update(root=(mx.lerp(seat["x"], dest[0], q), mx.lerp(seat["y"], dest[1], q), state["floor"]),
                       yaw=y, sit=1 - mx.smooth((u - 0.35) / 0.65), seat=seat, feet=feet)
        elif k == "ride":
            d = active.data
            L = d["cum"][-1]
            sd = ride_ease(u, d["ease"]) * L
            pos, _ = _path_at(d["pts"], d["cum"], sd)
            head = _heading_at(d["pts"], d["cum"], sd) if L > 0.05 else d["seat"]["yaw"]
            # turn onto the path over the first metre instead of snapping to its heading
            yaw = mx.angle_lerp(d["seat"]["yaw"], head, mx.smooth(min(1.0, sd / 1.0))) if L > 0.05 else head
            dt = 1.0 / 48
            T = max(active.t1 - active.t0, 1e-6)

            def vel(uu):
                return (ride_ease(min(1.0, uu + dt / T), d["ease"]) - ride_ease(min(1.0, uu), d["ease"])) * L / dt
            v = vel(u)
            # braking (acc < 0) dips the bike's nose and throws the rider forward (kit/handling, pose)
            acc = (vel(u + dt / T) - v) / dt if u < 1.0 else 0.0
            seat = dict(d["seat"], x=pos[0], y=pos[1], yaw=yaw, s=d["s0"] + sd, v=v, acc=acc,
                        skid=bool(d.get("skid")) and acc < -0.8 and v > 0.05)
            out.update(root=(pos[0], pos[1], state["floor"]), yaw=yaw, sit=1.0, seat=seat)
        elif k == "crouch":
            out["crouch"] = mx.smooth(u)
        elif k == "uncrouch":
            out["crouch"] = 1 - mx.smooth(u)
        return out

    def _apply_end(self, state, seg):
        k = seg.kind
        st = dict(state)
        if k == "walk":
            w = seg.data["walk"]
            _, feet, _ = w.feet_at(seg.t1 + 1e-4, st["floor"])
            st.update(pos=w.pts[-1], yaw=w.yaw_at(seg.t1), feet=feet)
        elif k == "turn":
            lat = self.body.lateral
            y = seg.data["b"]
            p = seg.data["pos"]
            nx, ny = math.cos(y), math.sin(y)
            st.update(yaw=y, feet={"r": (p[0] - nx * lat, p[1] - ny * lat, st["floor"]),
                                   "l": (p[0] + nx * lat, p[1] + ny * lat, st["floor"])})
        elif k == "sit":
            seat = seg.data["seat"]
            st.update(posture=SEAT_POSTURE.get(seat.get("kind"), "sit"), seat=seat, yaw=seat["yaw"], pos=(seat["x"], seat["y"]))
        elif k == "ride":
            d = seg.data
            end, _ = _path_at(d["pts"], d["cum"], d["cum"][-1])
            yaw = _heading_at(d["pts"], d["cum"], d["cum"][-1]) if d["cum"][-1] > 0.05 else st["yaw"]
            st.update(pos=end, yaw=yaw, seat=dict(d["seat"], x=end[0], y=end[1], yaw=yaw, s=d["s0"] + d["cum"][-1]))
        elif k == "stand_up":
            d = seg.data["dest"]
            y = seg.data["seat"]["yaw"]
            lat = self.body.lateral
            nx, ny = math.cos(y), math.sin(y)
            st.update(posture="stand", seat=None, pos=d, yaw=y,
                      feet={"r": (d[0] - nx * lat, d[1] - ny * lat, st["floor"]), "l": (d[0] + nx * lat, d[1] + ny * lat, st["floor"])})
        elif k == "crouch":
            st["posture"] = "crouch"
        elif k == "uncrouch":
            st["posture"] = "stand"
        return st

    @warped(0)
    def base_pose(self, t):
        """The pose of the base layer only (no gestures or gaze), cached: what other actors and
        held props are allowed to depend on without recursion."""
        key = round(t, 4)
        cache = self.__dict__.setdefault("_anchor_cache", {})
        if key not in cache:
            if len(cache) > 20000:
                cache.clear()
            p = self.pose(t, gestures=False, look=False)
            cache[key] = None if p is None else {"points": p["points"], "mats": p["mats"], "yaw": p["yaw"]}
        return cache[key]

    @warped(1)
    def anchor(self, name, t):
        """A world point from the base layer only (no gestures or gaze), safe for other actors to target."""
        bp = self.base_pose(t)
        return None if bp is None else bp["points"][name]

    def _crouch_extra(self, t):
        """How far the playing gestures crouch the body at t (0..1)."""
        c = 0.0
        for (g0, g1, name, params) in self.gestures:
            if not (g0 <= t <= g1 + 0.5):
                continue
            g = GESTURES[name]
            if not g.crouch or not self._legs_free(g, name, params, t):
                continue
            c = max(c, g.crouch(t - g0, g1 - g0, params) * mx.clamp(self._gesture_weight(g, t, g0, g1, params)))
        return c

    @staticmethod
    def _gesture_weight(g, t, g0, g1, params):
        bi, bo = params.get("blend_in", g.blend_in), params.get("blend_out", g.blend_out)
        if getattr(g, "acting", False) and not params.get("snap") and "blend_in" not in params:
            return acting_envelope(t, g0, g1, bi, bo, params.get("overshoot", ACT_OVERSHOOT))
        return envelope(t, g0, g1, bi, bo)

    def _step_lift(self, t):
        """(radians, feet): how far a foot that a crouching clip leaves free swings off the floor at
        t, from how fast the crouch changes (measured a beat either side, so the foot lifts before
        it travels and lands after)."""
        h = CROUCH_STEP_LEAD
        free, wmax = set(), 0.0
        for (g0, g1, name, params) in self.gestures:
            g = GESTURES[name]
            if not (getattr(g, "plant", None) and g.crouch) or not (g0 <= t <= g1 + 0.5) or not self._legs_free(g, name, params, t):
                continue
            w = mx.clamp(self._gesture_weight(g, t, g0, g1, params))
            if w <= 0.01:
                continue
            free |= {"r", "l"} - set(g.plant(min(t - g0, g1 - g0), g1 - g0, params))
            # (fading in and out with the clip's first and last quarter of weight: the swing grows
            # from nothing, and the foot keeps stepping until it is nearly home)
            wmax = max(wmax, min(1.0, 4.0 * w))
        if not free or len(free) == 2:
            return 0.0, set()
        rate = abs(self._crouch_extra(t + h) - self._crouch_extra(t - h)) / (2 * h)
        return min(CROUCH_STEP_MAX, CROUCH_STEP * rate) * wmax, free

    @staticmethod
    def _mask(g, name, params, travelling):
        """The parts a layer may move: its "mask", or the upper body for a whole-body clip played
        while walking, running or riding (the legs belong to the locomotion)."""
        mask = layer_mask(params.get("mask"), name)
        if mask is None and travelling and getattr(g, "whole_body", False):
            mask = MASKS["upper"]
        return mask

    def _legs_free(self, g, name, params, t):
        """May this layer move the legs at t (crouch, plant, step)?"""
        if params.get("mask") is None and not getattr(g, "whole_body", False):
            return True
        bs = self.base(t)
        travelling = bool(bs) and (bs["moving"] > 0.5 or bool(bs["seat"] and bs["seat"].get("kind") == "ride" and bs["sit"] > 0))
        m = self._mask(g, name, params, travelling)
        return m is None or "legs" in m

    def _kin(self, i):
        """(x, y, yaw, where) of the base layer at grid step i (SECONDARY_DT), cached."""
        cache = self.__dict__.setdefault("_kin_cache", {})
        if i not in cache:
            if len(cache) > 60000:
                cache.clear()
            b = self.base(i * SECONDARY_DT)
            cache[i] = None if b is None else (b["root"][0], b["root"][1], b["yaw"], b.get("where"), b["sit"] > 0)
        return cache[i]

    def _secondary(self, t):
        """(arm swing, arm spread, head pitch, head yaw) offsets in radians: the body's own
        acceleration (forward and sideways, in the body's frame) and turning, run through a damped
        spring (SECONDARY_HZ, SECONDARY_DAMP). Pure: sampled from the base layer on a fixed grid,
        never across a cut or a placement (a jump ends the history)."""
        dt = SECONDARY_DT
        i0 = int(math.floor(t / dt))
        cur = self._kin(i0)
        if cur is None or cur[4]:
            return None
        w = mx.TAU * SECONDARY_HZ
        z = SECONDARY_DAMP
        wd = w * math.sqrt(1 - z * z)
        c, sn = math.cos(cur[2]), math.sin(cur[2])
        yf, yl, yy = 0.0, 0.0, 0.0
        n = int(SECONDARY_WINDOW / dt)
        prev = self._kin(i0 + 1)
        for k in range(n):
            a, b, e = self._kin(i0 - k - 1), self._kin(i0 - k), prev
            if a is None or b is None or e is None or a[3] != b[3] or b[3] != e[3] or a[4] or b[4] \
                    or math.hypot(e[0] - b[0], e[1] - b[1]) > SECONDARY_JUMP * dt or math.hypot(b[0] - a[0], b[1] - a[1]) > SECONDARY_JUMP * dt:
                break
            ax = (e[0] - 2 * b[0] + a[0]) / (dt * dt)
            ay = (e[1] - 2 * b[1] + a[1]) / (dt * dt)
            ayaw = mx.wrap(mx.wrap(e[2] - b[2]) - mx.wrap(b[2] - a[2])) / (dt * dt)
            # body frame: forward is (sin yaw, -cos yaw), left is (cos yaw, sin yaw)
            af = ax * sn - ay * c
            al = ax * c + ay * sn
            s_ = (k + 0.5) * dt
            h = math.exp(-z * w * s_) * math.sin(wd * s_) / wd * dt
            yf += af * h
            yl += al * h
            yy += ayaw * h
            prev = b
        if abs(yf) + abs(yl) + abs(yy) < 1e-6:
            return None
        return (SECONDARY_ARM * yf, SECONDARY_ARM_SIDE * yl, -SECONDARY_NOD * yf, -SECONDARY_HEAD_YAW * yy)

    @warped(0)
    def pose(self, t, gestures=True, look=True):
        bs = self.base(t)
        if bs is None:
            return None
        b = self.body
        s = b.s
        x, y, z = bs["root"]
        yaw = bs["yaw"]
        fx, fy = math.sin(yaw), -math.cos(yaw)   # forward
        nx, ny = math.cos(yaw), math.sin(yaw)    # character's left
        ph = self.seed * 0.37
        breath = math.sin(mx.TAU * t / 3.4 + ph)
        sway = mx.noise1(t * 0.35, self.seed) * (1 - bs["moving"])

        # ---- gesture weights and lean
        A = _att.blend(self.moods, t) if self.moods else None
        if A is not None:
            breath *= A["idle"]
            sway *= A["idle"]
        active = []
        if gestures:
            travelling = bs["moving"] > 0.5 or bool(bs["seat"] and bs["seat"].get("kind") == "ride" and bs["sit"] > 0)
            for (g0, g1, name, params) in self.gestures:
                if g0 <= t <= g1 + 0.5:
                    g = GESTURES[name]
                    bi, bo = params.get("blend_in", g.blend_in), params.get("blend_out", g.blend_out)
                    # acted unless the screenplay times the blend itself or asks for a snap
                    if getattr(g, "acting", False) and not params.get("snap") and "blend_in" not in params:
                        w = acting_envelope(t, g0, g1, bi, bo, params.get("overshoot", ACT_OVERSHOOT))
                    else:
                        w = envelope(t, g0, g1, bi, bo)
                    if w != 0:
                        mask = self._mask(g, name, params, travelling)
                        lt = (t - g0) * params.get("tempo", 1.0)
                        # how far the layer goes: its "intensity", and a mood's energy on free gestures
                        # (applied to the layer's effect in direction space, not to its weight: a
                        # held weight below 1 flipped arms aimed near straight ahead)
                        amp = params.get("intensity", 1.0)
                        if A is not None and getattr(g, "acting", False):
                            amp *= 1.0 + 0.5 * (A["energy"] - 1.0)
                        active.append((g, w, lt, g1 - g0, dict(params, _amp=amp) if amp != 1.0 else params, mask))
            # priority: higher layers are applied later and win where they overlap (stable order)
            active.sort(key=lambda x: x[4].get("priority", 0))
        lean = [0.0, 0.0]
        crouch_extra = 0.0
        plant = None        # feet a playing clip keeps on their spots (None: no clip says)
        for g, w, lt, dur, params, mask in active:
            wc = mx.clamp(w) * params.get("_amp", 1.0)
            if g.lean and (mask is None or "spine" in mask):
                lx, ly = g.lean(lt, dur, params)
                lean[0] += lx * wc
                lean[1] += ly * wc
            if g.crouch and (mask is None or "legs" in mask):
                crouch_extra = max(crouch_extra, min(1.0, g.crouch(lt, dur, params) * wc))
            if getattr(g, "plant", None) and wc > 0.01 and (mask is None or "legs" in mask):
                sides = set(g.plant(lt, dur, params))
                plant = sides if plant is None else plant & sides
        # a foot a crouching clip frees steps while the crouch changes instead of skating along the floor
        step_lift, step_free = self._step_lift(t) if gestures else (0.0, set())

        # ---- pelvis placement
        stand_h = b.hip_height
        posture = bs["posture"]
        pelvis_rot = [lean[0], lean[1], 0.0]
        # Stance-derived hip height for standing/walking.
        def hip_world(side, h):
            o = b.lateral if side == "l" else -b.lateral
            return (x + nx * o, y + ny * o, z + h)
        h_stand = stand_h
        for side in ("r", "l"):
            if bs["planted"].get(side):
                f = bs["feet"][side]
                hp = hip_world(side, 0)
                d2 = (f[0] - hp[0]) ** 2 + (f[1] - hp[1]) ** 2
                h_stand = min(h_stand, math.sqrt(max(b.leg ** 2 - d2, (0.5 * b.leg) ** 2)) + (f[2] - z))
        h_stand += 0.0025 * b.k * breath * (1 - bs["moving"])
        if bs["run"]:
            h_stand += 0.0
        crouch = max(bs["crouch"], crouch_extra)
        h_crouch = b.leg * 0.58
        h = mx.lerp(h_stand, h_crouch, crouch)
        root = (x, y, z)
        pelvis = (sway * 0.012 * b.k, 0.0, h)
        sitw = bs["sit"]
        if sitw > 0 and bs["seat"]:
            seat = bs["seat"]
            seat_h = seat["z"] + 0.5 * s + 0.004 - z
            if seat.get("kind") == "bed":
                pelvis_rot[0] += -0.30 * sitw
            pelvis = (pelvis[0] * (1 - sitw), mx.lerp(0.0, 0.10 * s, sitw) * 0, mx.lerp(h, seat_h, mx.smooth(sitw)))
            if seat.get("kind") == "ride":
                # braking throws the rider forward over the bars, speeding up sits them back
                surge = mx.clamp(-seat.get("acc", 0.0) * RIDE_SURGE, -0.08, 0.22)
                pelvis_rot[0] += (RIDE_LEAN + surge) * mx.smooth(sitw)
        spd = bs.get("speed", 0.0)
        sty = bs.get("style") or STYLE_DEFAULTS
        if bs["run"]:
            pelvis_rot[0] += 0.16 * spd
        elif bs["moving"] > 0.5:
            pelvis_rot[0] += 0.04 * spd
        pelvis_rot[0] += sty["lean"] * spd * (0.45 if bs["run"] else 1.0)   # a run already leans
        pelvis_rot[2] += 0.05 * math.sin(self._swing_phase(bs, t)) * bs["moving"]
        if sty["roll"] and bs["moving"] > 0.5 and not bs["run"]:   # (a run tips a foot corner into the floor)
            # hips sway from side to side, one way per step (harder onto a limping leg)
            side = math.sin(math.pi * bs.get("step", 0.0))
            pelvis_rot[1] += sty["roll"] * spd * side * (1.6 if sty["limp"] and side > 0 else 1.0)
        # body attitude (kit/attitude.py): the mood's posture while still; walking, the gait carries it
        riding = bool(bs["seat"] and bs["seat"].get("kind") == "ride" and sitw > 0)
        k_still = 1.0 - (spd if bs["moving"] > 0.5 else 0.0)
        k_body = 0.0 if (A is None or riding) else (0.6 if sitw > 0 else 1.0) * k_still
        if k_body:
            pelvis_rot[0] += (A["spine"] - 0.6 * A["chest"]) * k_body

        pose = dict(root=root, yaw=yaw, lean=(0.0, 0.0), pelvis=pelvis, pelvis_rot=tuple(pelvis_rot))
        mats = joint_matrices(b, pose)
        pm = mats["pelvis"]

        # ---- legs
        def leg_toward(side, world_target):
            pivot = mats["leg_" + side]
            piv = (pivot[0][3], pivot[1][3], pivot[2][3])
            local_dir = to_local_dir(pm, mx.v_sub(world_target, piv))
            return aim_euler(local_dir)

        def leg_dir(side, world_target):
            pivot = mats["leg_" + side]
            piv = (pivot[0][3], pivot[1][3], pivot[2][3])
            return mx.v_norm(to_local_dir(pm, mx.v_sub(world_target, piv)))

        legs = {}
        for side in ("r", "l"):
            stand_rot = leg_toward(side, bs["feet"][side])
            if crouch > 0:
                sign = -1 if side == "r" else 1
                cr = (sign * 0.95 - lean[0], 0.0, 0.0)
                stand_rot = tuple(mx.lerp(a, c, crouch) for a, c in zip(stand_rot, cr))
            if step_lift and side in step_free and sitw == 0:
                # the freed foot swings further the way the crouch takes it, off the floor
                stand_rot = (stand_rot[0] + (-1 if side == "r" else 1) * step_lift,) + tuple(stand_rot[1:])
            if sitw > 0:
                seat = bs["seat"]
                down = 0.0
                splay = 0.06 if side == "l" else -0.06
                sit_dir = (fx * math.cos(down) + nx * splay, fy * math.cos(down) + ny * splay, -math.sin(down))
                # Blend the leg *direction*, then aim once: the seated leg points straight ahead,
                # where the Euler aim is degenerate, so blending angles flipped the leg mid-sit.
                # Legs come level a little ahead of the hips, so the shins clear the seat edge.
                w = mx.smooth(min(1.0, sitw / 0.75))
                if w >= 1.0 or crouch > 0:
                    sit_rot = aim_euler(to_local_dir(pm, sit_dir))
                    stand_rot = tuple(mx.lerp(a, c, w) for a, c in zip(stand_rot, sit_rot))
                else:
                    d0 = leg_dir(side, bs["feet"][side])
                    d1 = mx.v_norm(to_local_dir(pm, sit_dir))
                    stand_rot = aim_euler(mx.v_norm(tuple(mx.lerp(a, c, w) for a, c in zip(d0, d1))))
            legs[side] = stand_rot
        ride = bs["seat"] if (sitw > 0 and bs["seat"] and bs["seat"].get("kind") == "ride") else None
        if ride:
            bike = self._bike_points(ride, z, t)
            w = mx.smooth(sitw)
            for side in ("r", "l"):
                aim = leg_toward(side, bike["pedal_" + side])
                legs[side] = tuple(mx.lerp(a, c, w) for a, c in zip(legs[side], aim))
        pose["leg_r"], pose["leg_l"] = legs["r"], legs["l"]
        if sitw == 0:
            # Rigid block feet pivot on their corners: lift the hips by any corner that dips under the floor.
            # (Not while sitting down or standing up: it re-aimed the legs as standing and threw away
            # the sit blend, so the legs jumped when the sit weight crossed the old 0.5 limit.)
            # (One pass only: more rounds stop the sinking on a long stride, but lift the hips
            # off the planted foot's target, and the foot then slides; see WALK_STYLES.)
            from .rig import part_boxes as _boxes
            for _ in range(1):
                bx = _boxes(b, joint_matrices(b, pose))
                low = min(bx["leg_r"].lowest(), bx["leg_l"].lowest())
                if low >= z - 0.002:
                    break
                px, py, pz = pose["pelvis"]
                pose["pelvis"] = (px, py, pz + (z - low))
                mats = joint_matrices(b, pose)
                pm = mats["pelvis"]
                legs = {sd: (leg_toward(sd, bs["feet"][sd]) if crouch == 0 and not (step_lift and sd in step_free) else legs[sd])
                        for sd in ("r", "l")}
                pose["leg_r"], pose["leg_l"] = legs["r"], legs["l"]

        # ---- arms: rest + walk swing
        swing = 0.0
        if bs["moving"] > 0.5:
            swing = legs["l"][0] - legs["r"][0]
        amp = (1.25 if bs["run"] else 0.85) * sty["swing"]
        rest_out = 0.07 + 0.012 * breath + sty["arm_out"] * spd
        arm_r = [-(swing * 0.5 * amp) if bs["moving"] > 0.5 else 0.0, -rest_out, 0.0]
        arm_l = [(swing * 0.5 * amp) if bs["moving"] > 0.5 else 0.0, rest_out, 0.0]
        arm_r[0] += sty["arm_fwd"] * spd
        arm_l[0] += sty["arm_fwd"] * spd
        if bs["run"]:
            arm_r[0] -= 0.25 * spd
            arm_l[0] -= 0.25 * spd
        if sitw > 0:
            arm_r = [mx.lerp(arm_r[0], -0.62, sitw), mx.lerp(arm_r[1], -0.10, sitw), 0.0]
            arm_l = [mx.lerp(arm_l[0], -0.62, sitw), mx.lerp(arm_l[1], 0.10, sitw), 0.0]
        if crouch > 0:
            arm_r[0] = mx.lerp(arm_r[0], -0.75, crouch)
            arm_l[0] = mx.lerp(arm_l[0], -0.75, crouch)
        if k_body:
            # arms held forward with tension, out or tucked in, pulled in by raised shoulders
            fwd = -0.22 * A["arm_tension"] * k_body
            out = (A["arm_spread"] - 0.04 * A["shoulders"]) * k_body
            arm_r[0] += fwd
            arm_l[0] += fwd
            arm_r[1] -= out
            arm_l[1] += out
        sec = self._secondary(t) if (self.secondary and sitw == 0 and crouch == 0) else None
        if sec:
            # overlap: after a stop the arms swing on and settle; a turn leaves them behind
            arm_r[0] += sec[0]
            arm_l[0] += sec[0]
            arm_r[1] -= sec[1]
            arm_l[1] -= sec[1]
        # Counter the pelvis lean so hanging arms stay roughly vertical.
        arm_r[0] -= pelvis_rot[0] * 0.8
        arm_l[0] -= pelvis_rot[0] * 0.8
        if ride:
            # hands on the handlebar grips
            w = mx.smooth(sitw)
            for side, arm in (("r", arm_r), ("l", arm_l)):
                pv = mats["arm_" + side]
                piv = (pv[0][3], pv[1][3], pv[2][3])
                aim = aim_euler(to_local_dir(pm, mx.v_sub(bike["bar_" + side], piv)))
                arm[:] = [mx.lerp(a, c, w) for a, c in zip(arm, aim)]

        # ---- neck from look-at
        neck = [0.0, 0.0, 0.0]
        gaze = [0.0, 0.0]
        angles = self._look_angles(t, mats) if look else None
        if angles:
            neck[0], neck[2], gaze[0], gaze[1] = angles
        # idle head life
        neck[2] += 0.035 * mx.noise1(t * 0.5, self.seed + 3)
        neck[0] += 0.02 * mx.noise1(t * 0.4, self.seed + 5) + 0.01 * breath
        if A is not None and not riding:
            # head carriage, measured from the world: a hunched spine does not also bury the head
            kh = k_still
            neck[0] += (A["head"] + 0.08 * A["shoulders"] - 0.5 * (A["spine"] - 0.6 * A["chest"]) * (0.6 if sitw > 0 else 1.0)) * kh
        if sec:
            neck[0] += sec[2]
            neck[2] += sec[3]
        talk_amt = self._talk_level(t)
        neck[0] += 0.05 * talk_amt * math.sin(t * 9.0 + ph)
        neck[1] += 0.025 * talk_amt * math.sin(t * 5.3 + ph)
        if bs["moving"] > 0.5:
            neck[0] -= pelvis_rot[0] * 0.6
            neck[0] += sty["neck"] * spd

        pose["arm_r"], pose["arm_l"], pose["neck"] = tuple(arm_r), tuple(arm_l), tuple(neck)

        # ---- gestures override arms / add neck (and, for whole-body clips, legs, hips and body)
        whole_body = False
        if active:
            ctx = GestureContext(self, t, mats, pose)
            lift, tilt = 0.0, [0.0, 0.0]
            for g, w, lt, dur, params, mask in active:
                out = g.fn(ctx, lt, dur, params)
                if mask is not None:
                    out = {k: v for k, v in out.items() if MASK_OF.get(k) in mask}
                amp = params.get("_amp", 1.0)
                wc = mx.clamp(w) * amp
                # new gestures (props, library clips) blend arms by direction; the hand-tuned ones
                # (hugs above all) keep the Euler blend they were tuned with. A wind-up or an
                # overshoot (w outside 0..1) carries the arm a little past either end.
                by_dir = getattr(g, "dir_blend", False) or params.get("dir_blend", False)
                for j in ("arm_r", "arm_l"):
                    if j in out:
                        pre = pose[j]
                        pose[j] = blend_limb_ex(pose[j], out[j], w) if by_dir else tuple(mx.lerp(a, c, w) for a, c in zip(pose[j], out[j]))
                        if amp != 1.0:
                            pose[j] = scale_limb(pre, pose[j], amp)
                for j in ("leg_r", "leg_l"):
                    if j in out:
                        # legs are offsets from where the feet put them: a kick back, a tuck, a stride
                        pose[j] = tuple(a + c * wc for a, c in zip(pose[j], out[j]))
                        whole_body = whole_body or max(abs(c) for c in out[j]) * wc > 0.02
                if "lift" in out:
                    lift += out["lift"] * wc
                if "body" in out:
                    tilt[0] += out["body"][0] * wc
                    tilt[1] += out["body"][1] * wc
                if "neck" in out:
                    pose["neck"] = tuple(a + c * w * amp for a, c in zip(pose["neck"], out["neck"]))
                if "neck_set" in out:
                    pose["neck"] = tuple(mx.lerp(a, c, wc) for a, c in zip(pose["neck"], out["neck_set"]))
                if "gaze" in out:
                    gaze = [mx.lerp(gaze[0], out["gaze"][0], wc), mx.lerp(gaze[1], out["gaze"][1], wc)]
            if abs(lift) > 1e-4:
                px, py, pz = pose["pelvis"]
                pose["pelvis"] = (px, py, pz + lift * b.k)
                whole_body = whole_body or lift > 0.01
            if abs(tilt[0]) + abs(tilt[1]) > 1e-4:
                pose["lean"] = (tilt[0], tilt[1])
                whole_body = True
            if whole_body:
                # a fall, a sit on the ground or a landing: never through the floor
                from .rig import part_boxes as _boxes
                low = min(bx.lowest() for bx in _boxes(b, joint_matrices(b, pose)).values())
                if low < z:
                    pose["root"] = (x, y, z + (z - low))
        pinned = set()
        if plant is not None and sitw == 0:
            # the feet the clip plants stay on their spots: the body moves over them (a tilt, a
            # kick or a crouch would otherwise drag them), so QC can hold the clip to its word
            pinned = {sd for sd in plant if bs["planted"].get(sd)}
            if pinned:
                fp = points(b, joint_matrices(b, pose))
                dx = sum(bs["feet"][sd][0] - fp["foot_" + sd][0] for sd in pinned) / len(pinned)
                dy = sum(bs["feet"][sd][1] - fp["foot_" + sd][1] for sd in pinned) / len(pinned)
                rx_, ry_, rz_ = pose["root"]
                pose["root"] = (rx_ + dx, ry_ + dy, rz_)

        mats = joint_matrices(b, pose)
        pose["mats"] = mats
        pose["points"] = points(b, mats)
        pose["face"] = self._face(t, gaze, talk_amt)
        pose["badge"] = self._badge(t)
        if plant is not None and sitw == 0:
            pose["feet_planted"] = {sd: sd in pinned for sd in ("r", "l")}
        elif 0.0 < bs["crouch"] < 1.0 and sitw == 0:
            # going down into (or up from) the crouch posture the legs split, one knee forward and one
            # back: both feet step to their new places (rigid legs cannot hold them), not planted
            pose["feet_planted"] = {"r": False, "l": False}
        else:
            pose["feet_planted"] = bs["planted"] if posture != "sit" and sitw == 0 and not whole_body else {"r": False, "l": False}
        pose["posture"] = posture
        pose["moving"] = bs["moving"]
        pose["where"] = bs.get("where")
        pose["sit"] = sitw
        return pose

    def _bike_points(self, seat, floor, t):
        """World points of the bicycle under a rider: pedals (turning with the distance ridden)
        and handlebar grips. The seat dict holds the saddle position, heading and bike scale."""
        B = _handling.BIKE
        k = seat.get("k", 1.0)
        yaw = seat["yaw"]
        f = (math.sin(yaw), -math.cos(yaw), 0.0)          # rider's forward = the bike's front
        n = (math.cos(yaw), math.sin(yaw), 0.0)           # rider's left
        sx, sy = seat["x"], seat["y"]

        def at(fwd, left, up):
            return (sx + f[0] * fwd + n[0] * left, sy + f[1] * fwd + n[1] * left, floor + up)
        cf = (B["crank"][1] - B["saddle"][1]) * k
        cz = B["crank"][2] * k
        R = B["pedal"] * k
        lat = B["pedal_lat"] * k
        phi = seat.get("s", 0.0) / (PEDAL_METRES_PER_TURN * max(k, 0.3)) * mx.TAU
        out = {}
        for side, sg, ph in (("r", -1, 0.0), ("l", 1, math.pi)):
            a = phi + ph
            out["pedal_" + side] = at(cf + R * math.cos(a), sg * lat, cz + R * math.sin(a))
        bf = (B["bar"][1] - B["saddle"][1]) * k
        for side, sg in (("r", -1), ("l", 1)):
            out["bar_" + side] = at(bf, sg * B["bar"][0] * k, B["bar"][2] * k)
        return out

    def _swing_phase(self, bs, t):
        return t * (9.0 if bs["run"] else 6.0)

    # ------------------------------------------------------------ look and face
    def _target_point(self, target, t):
        if target is None:
            return None
        if isinstance(target, (tuple, list)):
            return tuple(target)
        if isinstance(target, str) and self.stage:
            other = self.stage.performers.get(target)
            if other is not None:
                return other.anchor("eyes", t)
            pt = self.stage.points.get(target)
            if pt is not None:
                return pt
        return None

    def _look_angles(self, t, mats):
        if not self.looks:
            return None
        idx = bisect.bisect_right([l[0] for l in self.looks], t) - 1
        if idx < 0:
            return None
        # A scene placement resets the gaze: a look from the previous scene does not carry over.
        t_place = max((sg.t0 for sg in self.segments if sg.kind == "place" and sg.t0 <= t + 1e-9), default=-1.0)
        if self.looks[idx][0] < t_place - 1e-6:
            return None

        def angles(target):
            p = self._target_point(target, t)
            if p is None:
                return (0.0, 0.0, 1.0)
            neck = mats["neck"]
            piv = (neck[0][3], neck[1][3], neck[2][3] + 0.66 * self.body.s)
            d = to_local_dir(mats["pelvis"], mx.v_sub(p, piv))
            hd = math.hypot(d[0], d[1])
            yaw = math.atan2(d[0], -d[1])
            pitch = math.atan2(-d[2], hd)
            # how far off vertical: a target almost straight below (or above) has no meaningful
            # left or right, and walking over a spot on the floor flips it from front to behind
            # in one frame (which snapped the head). soft() keeps its pitch and drops its turn.
            k = mx.smooth(min(1.0, hd / (0.5 * abs(d[2]) + 1e-6)))
            return (pitch, yaw, k)

        def soft(a):
            """Clamp to what a neck can do; a target behind fades the head back to centre
            instead of flipping from one shoulder to the other as it crosses straight behind."""
            pitch, yaw, k = a
            w = 1.0 - mx.smooth((abs(yaw) - 1.5) / 0.9)
            return mx.clamp(pitch, -0.55, 0.6) * max(w, 1.0 - k), mx.clamp(yaw, -1.15, 1.15) * w * k

        def head(i, depth=0):
            """Head angles at t for the look that started at looks[i], blended from where the head
            actually was (the previous look, itself possibly still turning)."""
            t_i, tgt = self.looks[i]
            new = soft(angles(tgt))
            if i == 0 or self.looks[i - 1][0] < t_place - 1e-6:
                old = (0.0, 0.0)
            elif depth >= 3:
                old = soft(angles(self.looks[i - 1][1]))
            else:
                old = head(i - 1, depth + 1)
            turn = 0.3 + 0.16 * abs(new[1] - old[1]) + 0.1 * abs(new[0] - old[0])
            u = mx.smooth((t - t_i) / turn)
            if u >= 1.0:
                return new
            return mx.lerp(old[0], new[0], u), mx.lerp(old[1], new[1], u)

        raw = angles(self.looks[idx][1])
        raw = (raw[0], raw[1] * raw[2])
        cp, cy = head(idx)
        # Eyes lead: they reach the new target immediately; the head catches up.
        gx = mx.clamp((raw[1] - cy) / 0.55, -1, 1) * (1.0 - mx.smooth((abs(raw[1]) - 1.6) / 0.8))
        gy = mx.clamp(-(raw[0] - cp) / 0.45, -1, 1)
        return cp, cy, gx * 0.9, gy * 0.6

    def _talk_level(self, t):
        for t0, t1, env, efps in self.talks:
            if t0 <= t < t1:
                i = int((t - t0) * efps)
                return env[min(i, len(env) - 1)]
        return 0.0

    # nervous faces dart their eyes often; calm ones rest on a point for a second or two
    DART_FAST = {"worried", "scared", "nervous", "embarrassed", "horror", "suspicious", "shock", "gasp"}

    def _darts(self, t, expr):
        """Small saccades: the eyes jump to a nearby point and rest there, as living eyes do."""
        fast = expr_name(expr).split("+")[0] in self.DART_FAST
        period = 0.45 if fast else 1.5
        k = int((t + self.seed * 0.71) / period)
        if mx.hash01(self.seed, k, 7) < (0.25 if fast else 0.45):
            return (0.0, 0.0)          # back on the target
        amp = 0.34 if fast else 0.18
        return (amp * (2 * mx.hash01(self.seed, k, 1) - 1), 0.5 * amp * (2 * mx.hash01(self.seed, k, 2) - 1))

    def _face(self, t, gaze, talk):
        expr, prev = "neutral", "neutral"
        t_expr = -1e9
        nxt = None
        for tt, e in self.faces:
            if tt <= t + 1e-9:
                prev, expr, t_expr = expr, e, tt
            elif nxt is None:
                nxt = tt
        eyes, brows, mouth, extra, extra2, pupil, size = face_code(expr)
        eye_name = EYES[eyes]
        # Blinks: periodic, at big look changes, and around every change of expression so the
        # switch happens with the eyes shut (the blink starts a frame before it).
        blink = False
        if eye_name not in NO_BLINK:
            if t_expr > 0 and -0.05 <= t - t_expr < 0.1:
                blink = True
            if nxt is not None and 0.0 <= nxt - t < 0.05:
                blink = True
            period = 2.6 + 1.9 * mx.hash01(self.seed, int(t / 3.1))
            phase = (t + self.seed * 0.13) % period
            if phase < 0.13:
                blink = True
            for tt, _ in self.looks:
                if 0.02 <= t - tt < 0.13:
                    blink = True
        if blink:
            eyes = EYES.index(CLOSED_OF.get(eye_name, "closed"))
        # pupils ease to their new size (shock shrinks them, tenderness opens them)
        if t_expr > 0:
            old_size = face_code(prev)[6]
            size = mx.lerp(old_size, size, mx.smooth((t - t_expr) / 0.25))
        # brows lift on stressed syllables when the face leaves them free
        if talk > 0.55 and BROWS[brows] in ("neutral", "soft", "happy") and mx.hash01(self.seed, int(t / 0.35), 3) > 0.45:
            brows = BROWS.index("raised" if BROWS[brows] == "neutral" else "happy")
        if talk > 0.04:
            m_name = MOUTHS[mouth]
            frame = int(t * FPS)
            if talk > 0.42:
                mouth = MOUTHS.index("talk_a" if (frame // 3) % 3 else "talk_o")
            elif talk > 0.16:
                mouth = MOUTHS.index("talk_e")
            else:
                mouth = MOUTHS.index("flat_small" if m_name not in ("smile", "soft_smile", "smile_open", "teeth_smile") else "soft_smile")
        dx, dy = self._darts(t, expr) if talk < 0.3 else (0.0, 0.0)
        gx = mx.clamp(gaze[0] + dx, -1.0, 1.0)
        gy = mx.clamp(gaze[1] + dy, -1.0, 1.0)
        return dict(eyes=eyes, brows=brows, mouth=mouth, extra=extra, extra2=extra2, pupil=pupil, size=size,
                    gaze=(gx, gy), expr=expr_name(expr))

    def _badge(self, t):
        if not self.badges:
            return None
        text, t0 = None, None
        for tt, v in self.badges:
            if tt <= t + 1e-9:
                text, t0 = v, tt
        if text is None:
            return None
        pop = 1.0 + 0.35 * math.exp(-max(0.0, t - t0) * 9) * (1 if t0 > self.badges[0][0] else 0)
        return dict(text=text, pop=pop)


def blend_limb(e0, e1, w):
    """Blend two limb rotations. Usually by their Euler angles (every hand-tuned gesture and hug
    was tuned that way); but an arm aimed above horizontal can come out of aim_euler with its Y
    angle near 180 degrees, and lerping the angles between that and a hand-keyed pose takes the long
    way round, sweeping the arm through the body or the furniture. Then blend the directions."""
    if w <= 0.0:
        return tuple(e0)
    if w >= 1.0:
        return tuple(e1)
    if abs(mx.wrap(e1[1] - e0[1])) < math.pi / 2 and abs(e1[0] - e0[0]) < 2.2:
        # close on the circle: blend the angles the short way round
        return (mx.lerp(e0[0], e1[0], w), e0[1] + mx.wrap(e1[1] - e0[1]) * w, mx.lerp(e0[2], e1[2], w))
    d0, d1 = limb_dir(e0), limb_dir(e1)
    d = tuple(a + (c - a) * w for a, c in zip(d0, d1))
    if mx.v_len(d) < 0.2:          # nearly opposite: fall back to the angles
        return tuple(mx.lerp(a, c, w) for a, c in zip(e0, e1))
    a, b, _ = aim_euler(d)
    return (a, b, mx.lerp(e0[2], e1[2], w))


def to_local_dir(m, d):
    return (
        m[0][0] * d[0] + m[1][0] * d[1] + m[2][0] * d[2],
        m[0][1] * d[0] + m[1][1] * d[1] + m[2][1] * d[2],
        m[0][2] * d[0] + m[1][2] * d[1] + m[2][2] * d[2],
    )


SMOOTH_KERNEL = (1, 4, 6, 4, 1)   # binomial, ~0.1 s at 24 fps: removes single-frame kinks, keeps intent


def smooth_track(values, breaks=()):
    """Low-pass a baked channel (list of equal-length tuples), never across a break index
    (a cut, an actor appearing): each run between breaks is filtered on its own, edges clamped.
    Used on arms, neck, torso rotation and gaze; legs and root stay exact so planted feet stay planted."""
    if not values:
        return values
    cuts = sorted({0, len(values), *[b for b in breaks if 0 < b < len(values)]})
    half = len(SMOOTH_KERNEL) // 2
    wsum = float(sum(SMOOTH_KERNEL))
    out = list(values)
    for a, z in zip(cuts, cuts[1:]):
        for i in range(a, z):
            acc = [0.0] * len(values[i])
            for k, w in enumerate(SMOOTH_KERNEL):
                j = min(max(i + k - half, a), z - 1)
                for c, v in enumerate(values[j]):
                    acc[c] += w * v
            out[i] = tuple(v / wsum for v in acc)
    return out


def envelope(t, t0, t1, a, d):
    """Gesture weight: ramps up from its cue t0 over `a`, holds, then eases out after t1 over `d`."""
    if t < t0 or t > t1 + d:
        return 0.0
    if t > t1:
        return 1 - mx.smooth((t - t1) / d) if d > 0 else 0.0
    if a > 0 and t < t0 + a:
        return mx.smooth((t - t0) / a)
    return 1.0


ACT_OVERSHOOT = 0.08   # how far past the pose an acted gesture swings before it settles


def acting_envelope(t, t0, t1, a, d, over=ACT_OVERSHOOT):
    """The weight of an acted gesture: a small wind-up the other way, the move, an overshoot
    past the pose and a settle into it, the hold, then the release (the animator's basics:
    anticipation, follow-through, hold). Values run a little outside 0..1 on purpose."""
    if t < t0 or t > t1 + d:
        return 0.0
    if t > t1:
        return 1 - mx.smooth((t - t1) / d) if d > 0 else 0.0
    wind = 0.12                      # three frames: long enough to survive the bake's smoothing
    move = max(a, 0.22)
    lt = t - t0
    if lt < wind:
        return -0.6 * over * math.sin(math.pi * lt / wind)
    if lt < wind + move:
        q = (lt - wind) / move
        # ease-out-back: passes 1 + over late in the move and settles onto 1 with zero speed
        c = 1.0 + 9.0 * over
        return 1 + (c + 1) * (q - 1) ** 3 + c * (q - 1) ** 2
    return 1.0


def scale_limb(e0, e1, k):
    """The limb turned k times as far from e0 as e1 is, measured on its direction (k < 1 a smaller
    gesture, k > 1 a bigger one): continuous wherever the Euler angles are not (straight ahead)."""
    d0, d1 = limb_dir(e0), limb_dir(e1)
    cos = mx.clamp(mx.v_dot(d0, d1), -1.0, 1.0)
    th = math.acos(cos)
    if th < 1e-6:
        return tuple(e1)
    u = mx.v_sub(d1, mx.v_scale(d0, cos))
    if mx.v_len(u) < 1e-3:
        # straight up from straight down: the arm swings through the front (the limb's own -Y plane)
        u = mx.v_sub((0.0, -1.0, 0.0), mx.v_scale(d0, d0[1] * -1.0))
    u = mx.v_norm(u)
    d = mx.v_add(mx.v_scale(d0, math.cos(k * th)), mx.v_scale(u, math.sin(k * th)))     # along the great circle
    a, b, _ = aim_euler(d)
    return (a, b, mx.lerp(e0[2], e1[2], k))


def blend_limb_ex(e0, e1, w):
    """blend_limb that may run past either end (a wind-up or an overshoot), by angle when the
    two poses are close on the circle; far apart it stays within the ends."""
    if 0.0 <= w <= 1.0:
        return blend_limb(e0, e1, w)
    if abs(mx.wrap(e1[1] - e0[1])) < math.pi / 2 and abs(e1[0] - e0[0]) < 2.2:
        return (mx.lerp(e0[0], e1[0], w), e0[1] + mx.wrap(e1[1] - e0[1]) * w, mx.lerp(e0[2], e1[2], w))
    return blend_limb(e0, e1, mx.clamp(w))


# ===================================================================== gestures
class GestureContext:
    def __init__(self, performer, t, mats, pose):
        self.p, self.t, self.mats, self.pose = performer, t, mats, pose

    def target(self, spec):
        """Resolve a target: performer id with optional anchor 'kai.head', point name, or xyz."""
        if isinstance(spec, (tuple, list)):
            return tuple(spec)
        stage = self.p.stage
        if "." in spec:
            cid, anchor = spec.split(".", 1)
        else:
            cid, anchor = spec, "chest"
        if stage and cid in stage.performers:
            return stage.performers[cid].anchor(anchor, self.t)
        if stage and spec in stage.points:
            return stage.points[spec]
        raise KeyError(f"Unknown gesture target {spec}")

    def aim(self, arm, world_point, roll=0.0):
        piv = self.mats[arm]
        o = (piv[0][3], piv[1][3], piv[2][3])
        d = to_local_dir(self.mats["pelvis"], mx.v_sub(world_point, o))
        a, b, _ = aim_euler(d)
        return (a, b, roll)

    def self_point(self, local):
        """Point in the character's own pelvis space (studs)."""
        from .mathx import transform
        s = self.p.body.s
        return transform(self.mats["pelvis"], (local[0] * s, local[1] * s, local[2] * s))


class Gesture:
    def __init__(self, fn, blend_in=0.25, blend_out=0.3, lean=None, contacts=None, crouch=None, plant=None):
        self.fn, self.blend_in, self.blend_out = fn, blend_in, blend_out
        self.lean, self.contacts, self.crouch = lean, contacts, crouch
        # plant(lt, dur, params) -> the feet ("r", "l") this gesture keeps on their spots while it
        # plays (a whole-body clip's "plant" channel); None: the gesture says nothing about feet
        self.plant = plant


def _osc(lt, hz, amp, phase=0.0):
    return amp * math.sin(mx.TAU * hz * lt + phase)


def g_wave(ctx, lt, dur, p):
    side = p.get("hand", "r")
    sign = 1 if side == "r" else -1
    arm = (-2.75, sign * -0.35 + _osc(lt, 1.8, 0.28) * sign, 0.0)
    return {"arm_" + side: arm}


def g_reach(ctx, lt, dur, p):
    side = p.get("hand", "r")
    tgt = ctx.target(p["to"])
    return {"arm_" + side: ctx.aim("arm_" + side, tgt)}


def g_point(ctx, lt, dur, p):
    side = p.get("hand", "r")
    tgt = ctx.target(p["at"])
    return {"arm_" + side: ctx.aim("arm_" + side, tgt), "neck": (0.05, 0, 0)}


def g_offer(ctx, lt, dur, p):
    side = p.get("hand", "r")
    a = (-1.35, 0.12 if side == "r" else -0.12, 0.0)
    out = {"arm_" + side: a}
    if p.get("both"):
        out["arm_l" if side == "r" else "arm_r"] = (-1.35, -0.12 if side == "r" else 0.12, 0.0)
    return out


def g_open_arms(ctx, lt, dur, p):
    spread = p.get("spread", 0.55)
    raise_ = p.get("raise", 1.25)
    return {"arm_r": (-raise_, 0.0, -spread), "arm_l": (-raise_, 0.0, spread)}


def g_hug(ctx, lt, dur, p):
    """Arms wrap the partner: the taller actor holds high (shoulders), the shorter one low (waist).

    Arms stay near-parallel so rigid R6 blocks do not cross the partner's arms or the
    actor's own torso; the hands aim just past the partner's flanks and behind their back.
    """
    at = p.get("at", "chest")
    tgt = ctx.target(p["who"] + "." + at)
    out = {}
    s = ctx.p.body.s
    yaw = ctx.pose["yaw"]
    nx, ny = math.cos(yaw), math.sin(yaw)
    fx, fy = math.sin(yaw), -math.cos(yaw)
    partner = ctx.p.stage.performers[p["who"]].body
    partner_half = partner.head_radius if at in ("head", "top", "eyes", "face") else 1.0 * partner.s * partner.build
    arm_half = 0.47 * s
    shoulder = 1.52 * s * ctx.p.body.build
    width = max(partner_half + arm_half + 0.035, shoulder * 0.95) + p.get("extra_width", 0.0)
    back = p.get("depth", 0.6) * s
    squeeze = 0.035 * math.sin(min(lt / 0.5, 1) * math.pi * 0.5)
    for side, sign in (("r", -1), ("l", 1)):
        pt = (tgt[0] + nx * sign * width + fx * back, tgt[1] + ny * sign * width + fy * back, tgt[2] + p.get("lift", 0.0))
        a, b, _ = ctx.aim("arm_" + side, pt)
        out["arm_" + side] = (a, b - sign * squeeze, 0.0)
    breathe = 0.02 * math.sin(lt * 2.1)
    out["neck_set"] = (p.get("head_pitch", 0.1) + breathe, 0.0, p.get("head_turn", 0.0))
    out["gaze"] = (0.0, -0.2)
    return out


def hug_contacts(p):
    return [("arm_*", p["who"] + ":arm_*", p.get("depth_ok", 0.13)), ("arm_*", p["who"] + ":*", 0.08),
            ("torso", p["who"] + ":*", 0.05), ("head", p["who"] + ":*", 0.07),
            ("arm_*", "self:torso", 0.07), ("arm_*", "self:head", 0.05)]


def hug_lean(lt, dur, p):
    return (p.get("lean", 0.08), 0.0)


def g_hands_face(ctx, lt, dur, p):
    face = ctx.p.anchor("face", ctx.t)
    out = {}
    yaw = ctx.pose["yaw"]
    s = ctx.p.body.s
    fx, fy = math.sin(yaw), -math.cos(yaw)
    nx, ny = math.cos(yaw), math.sin(yaw)
    for side, sign in (("r", -1), ("l", 1)):
        pt = (face[0] + fx * 0.75 * s + nx * sign * 0.25 * s, face[1] + fy * 0.75 * s + ny * sign * 0.25 * s, face[2] - 0.35 * s)
        out["arm_" + side] = ctx.aim("arm_" + side, pt)
    out["neck"] = (0.28 + _osc(lt, 3.2, 0.04) * p.get("shake", 1), 0.0, 0.0)
    return out


def g_sob(ctx, lt, dur, p):
    return {"neck": (0.22 + _osc(lt, 3.6, 0.07), 0.0, 0.0)}


def sob_lean(lt, dur, p):
    return (0.10 + abs(_osc(lt, 3.6, 0.04)), 0.0)


def g_head_down(ctx, lt, dur, p):
    return {"neck": (p.get("amount", 0.42), 0.0, 0.0), "arm_r": (0.04, -0.03, 0.0), "arm_l": (0.04, 0.03, 0.0), "gaze": (0.0, -0.4)}


def slump_lean(lt, dur, p):
    return (p.get("lean", 0.1), 0.0)


def g_nod(ctx, lt, dur, p):
    return {"neck": (abs(_osc(lt, 2.2, 0.22)), 0.0, 0.0)}


def g_shake_head(ctx, lt, dur, p):
    return {"neck": (0.06, 0.0, _osc(lt, 2.6, 0.32))}


def g_shrug(ctx, lt, dur, p):
    up = math.sin(min(1.0, lt / 0.3) * math.pi * 0.5)
    return {"arm_r": (-0.45 * up, 0.0, -0.45 * up), "arm_l": (-0.45 * up, 0.0, 0.45 * up), "neck": (0, 0.12 * up, 0)}


def g_ruffle(ctx, lt, dur, p):
    side = p.get("hand", "r")
    top = ctx.target(p["who"] + ".top")
    s = ctx.p.body.s
    yaw = ctx.pose["yaw"]
    nx, ny = math.cos(yaw), math.sin(yaw)
    fx, fy = math.sin(yaw), -math.cos(yaw)
    wob = _osc(lt, 2.5, 0.10 * s)
    pt = (top[0] - fx * 0.3 * s + nx * wob, top[1] - fy * 0.3 * s + ny * wob, top[2] + 0.35 * s + abs(_osc(lt, 2.5, 0.05 * s)))
    return {"arm_" + side: ctx.aim("arm_" + side, pt), "neck": (0.25, 0, 0)}


def ruffle_contacts(p):
    h = "arm_" + p.get("hand", "r")
    return [(h, p["who"] + ":head", 0.12), (h, p["who"] + ":arm_*", 0.1), (h, "self:head", 0.08)]


def g_hand_chest(ctx, lt, dur, p):
    side = p.get("hand", "r")
    pt = ctx.self_point((0.25 if side == "l" else -0.25, -1.6, 1.5))
    return {"arm_" + side: ctx.aim("arm_" + side, pt), "neck": (0.15, 0, 0)}


def self_contacts_arm(side):
    return lambda p: [("arm_" + p.get("hand", side), "self:torso", 0.08)]


def g_blocked(ctx, lt, dur, p):
    """Reach for a hug and get stopped by an invisible wall, then recoil."""
    stop = p.get("stop", 0.55)
    if lt < stop:
        r = mx.ease_out(lt / stop)
        arms = -1.35 * r
        spread = 0.5 * r
    else:
        q = mx.smooth((lt - stop) / 0.25)
        arms = mx.lerp(-1.35, -1.2, q) + 0.05 * math.sin((lt - stop) * 40) * math.exp(-(lt - stop) * 8)
        spread = 0.5 - 0.08 * q
    return {"arm_r": (arms, 0.0, -spread), "arm_l": (arms, 0.0, spread)}


def blocked_lean(lt, dur, p):
    stop = p.get("stop", 0.55)
    if lt < stop:
        return (0.14 * mx.ease_out(lt / stop), 0.0)
    return (0.14 - 0.12 * mx.smooth((lt - stop) / 0.3), 0.0)


def g_flinch(ctx, lt, dur, p):
    q = math.exp(-lt * 5)
    return {"arm_r": (-0.6 * q, 0, -0.2 * q), "arm_l": (-0.6 * q, 0, 0.2 * q), "neck": (-0.15 * q, 0, 0)}


def flinch_lean(lt, dur, p):
    return (-0.12 * math.exp(-lt * 5), 0.0)


def g_look_around(ctx, lt, dur, p):
    return {"neck": (0.0, 0.0, 0.55 * math.sin(mx.TAU * lt / max(dur, 0.5)))}


def g_hold_hand(ctx, lt, dur, p):
    side = p.get("hand", "r")
    tgt = ctx.target(p["who"] + ".hand_" + p.get("their", "l"))
    return {"arm_" + side: ctx.aim("arm_" + side, tgt)}


def g_hold_shoulders(ctx, lt, dur, p):
    """Hands resting on the partner's shoulders (arms reach forward, slightly down)."""
    out = {}
    for side, theirs in (("r", "l"), ("l", "r")):
        tgt = ctx.target(p["who"] + ".shoulder_" + theirs)
        tgt = (tgt[0], tgt[1], tgt[2] + p.get("lift", 0.12))
        out["arm_" + side] = ctx.aim("arm_" + side, tgt)
    out["neck_set"] = (p.get("head_pitch", 0.3), 0.0, 0.0)
    return out


def g_lean_forward(ctx, lt, dur, p):
    return {}


def lean_fwd(lt, dur, p):
    return (p.get("amount", 0.25), 0.0)


def g_hands_behind(ctx, lt, dur, p):
    return {"arm_r": (0.35, 0.0, 0.25), "arm_l": (0.35, 0.0, -0.25)}


def g_think(ctx, lt, dur, p):
    face = ctx.p.anchor("face", ctx.t)
    s = ctx.p.body.s
    yaw = ctx.pose["yaw"]
    fx, fy = math.sin(yaw), -math.cos(yaw)
    pt = (face[0] + fx * 0.7 * s, face[1] + fy * 0.7 * s, face[2] - 0.6 * s)
    return {"arm_r": ctx.aim("arm_r", pt), "neck": (0.05, 0, 0.12)}


def g_crouch_gesture(ctx, lt, dur, p):
    return {}


GESTURES = {
    "wave": Gesture(g_wave, 0.2, 0.3),
    "reach": Gesture(g_reach, 0.35, 0.35, contacts=lambda p: [("arm_" + p.get("hand", "r"), "*", p.get("depth_ok", 0.05))]),
    "point": Gesture(g_point, 0.25, 0.3),
    "offer": Gesture(g_offer, 0.3, 0.3),
    "open_arms": Gesture(g_open_arms, 0.35, 0.35, contacts=lambda p: [("arm_*", "*", 0.08)]),
    "hug": Gesture(g_hug, 0.45, 0.45, lean=hug_lean, contacts=hug_contacts),
    "hands_face": Gesture(g_hands_face, 0.35, 0.4, contacts=lambda p: [("arm_*", "self:head", 0.12), ("arm_*", "self:torso", 0.1), ("arm_r", "self:arm_l", 0.08)]),
    "sob": Gesture(g_sob, 0.3, 0.4, lean=sob_lean),
    "head_down": Gesture(g_head_down, 0.45, 0.45, lean=slump_lean),
    "nod": Gesture(g_nod, 0.1, 0.15),
    "shake_head": Gesture(g_shake_head, 0.1, 0.15),
    "shrug": Gesture(g_shrug, 0.15, 0.3),
    "ruffle": Gesture(g_ruffle, 0.3, 0.3, contacts=ruffle_contacts),
    "hand_chest": Gesture(g_hand_chest, 0.3, 0.35, contacts=self_contacts_arm("r")),
    "blocked_hug": Gesture(g_blocked, 0.2, 0.4, lean=blocked_lean),
    "flinch": Gesture(g_flinch, 0.05, 0.4, lean=flinch_lean),
    "look_around": Gesture(g_look_around, 0.2, 0.2),
    # Two clasped hands overlap by about a hand's depth (0.08 rejected every real clasp).
    "hold_hand": Gesture(g_hold_hand, 0.3, 0.3, contacts=lambda p: [("arm_" + p.get("hand", "r"), p["who"] + ":arm_*", 0.15)]),
    "lean_forward": Gesture(g_lean_forward, 0.4, 0.4, lean=lean_fwd),
    "hold_shoulders": Gesture(g_hold_shoulders, 0.4, 0.4, lean=lambda lt, dur, p: (p.get("lean", 0.06), 0.0),
                              contacts=lambda p: [("arm_*", p["who"] + ":arm_*", 0.15), ("arm_*", p["who"] + ":*", 0.1)]),
    "hands_behind": Gesture(g_hands_behind, 0.3, 0.3),
    "think": Gesture(g_think, 0.3, 0.3, contacts=lambda p: [("arm_r", "self:head", 0.08)]),
    "crouch": Gesture(g_crouch_gesture, 0.35, 0.35, crouch=lambda lt, dur, p: 1.0),
}


# The library's motion clips and the prop-handling gestures join the table (kit/library.py,
# kit/handling.py), so every stage that compiles a plan sees the same verbs.
from . import handling as _handling  # noqa: E402
from . import library as _library  # noqa: E402
_handling.register(GESTURES, Gesture)
_library.register_clips(GESTURES, Gesture)
# Free gestures that land on a pose get the wind-up, overshoot and settle; the ones that must
# arrive exactly (hugs, reaches, holds, props in hands) do not.
for _name in ("wave", "point", "shrug", "open_arms", "offer", "nod", "shake_head", "flinch", "look_around", "think"):
    GESTURES[_name].acting = True


class Stage:
    """All performers of an episode plus named world points (props, marks)."""

    def __init__(self):
        self.performers = {}
        self.points = {}
        self.props = {}         # id -> kit.handling.PropTrack

    def add(self, performer):
        performer.stage = self
        self.performers[performer.id] = performer
        return performer
