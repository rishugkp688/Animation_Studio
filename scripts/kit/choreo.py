"""Choreography: named events (cues) shared by actors, props, camera, sound and effects. Pure Python.

One timeline per scene. Every action that compiles leaves *moments* behind (when it starts and
ends, and what happens inside it: a brake, a hand closing on a prop, a hit, a landing, a catch).
A screenplay names the moments it wants to hang other things on:

    {"who": "sam", "do": "ride", ..., "skid": true, "cue": "skid"}         # @skid, @skid.brake, @skid.end
    {"who": "parcel", "do": "move", ..., "cue": {"parcel_lands": "land"}}  # @parcel_lands
    {"who": "parcel", "t": "@skid.brake-0.05", "do": "move", ...}          # launched by the brake
    "cam": {"shake": {"at": "@parcel_lands", "amp": "auto"}}                # the shake follows the landing
    {"who": "sam", "t": "@parcel_lands+0.2", "expr": "gasp"}

A time "@name+0.1" is the cue's time plus an offset, in seconds, anywhere a "t" is accepted
(and camera shake "at", a prop move's "sfx_at"). Retiming the action that emits a cue moves
everything timed from it. Within a shot, an action timed to a cue that a later action emits
waits for it (the actions are compiled in dependency order); a cue must be emitted in the same
scene before it is used.

Moments an action can have (`MOMENTS`): start, end, arrive (a walk), brake (a skid), contact (a
hand closes on a prop), release (a throw or a hand-over), land (a prop comes to rest or onto
another), impact (a strike's hit frame, a body knocking a prop), catch, bounce.

Reactions (`react`) and knocked props (`knock`) read the same events: an actor reacts to a cue or
to the closest pass of something moving past (a near miss), sized by distance and force; a
prop knocked by a moving body topples, slides or bounces from the first frame the body touches it.

Every moment of every action is kept on `plan.moments` (named or not), so automatic effects
(`kit/vfx.py`), foley and camera shakes read one event list.
"""

import math
import re

MOMENTS = ("start", "end", "arrive", "brake", "contact", "release", "land", "impact", "catch", "bounce")
# performer/prop event kinds (kit/acting, kit/layout) -> the moment they mark
EVENT_MOMENT = {"brake": "brake", "pickup": "contact", "putdown": "land", "handover": "release", "hit_crack": "impact",
                "hit_thud": "impact", "bounce": "bounce", "release": "release", "catch": "catch", "knock": "impact"}
# the moment an action is "about", in order of preference (what a reaction answers, "react" on an action)
STRONGEST = ("impact", "land", "catch", "brake", "release", "contact", "arrive", "end", "start")

REF = re.compile(r"@([A-Za-z_][\w.-]*?)(?:([+-])([\d.]+))?$")

REACTIONS = ("look", "flinch", "startle", "stumble", "cower")
REACT_DELAY = {"look": 0.2, "flinch": 0.08, "startle": 0.1, "stumble": 0.06, "cower": 0.12}
REACT_DUR = {"flinch": 0.6, "startle": 1.0, "stumble": 1.2, "cower": 1.6}
NEAR_WINDOW = 6.0       # seconds searched for the closest pass of a moving thing (a near miss)


class CueError(ValueError):
    pass


def is_ref(spec):
    return isinstance(spec, str) and spec.startswith("@")


def parse(spec):
    """'@name+0.2' -> ('name', 0.2); raises on a malformed reference."""
    m = REF.fullmatch(spec.strip())
    if not m:
        raise CueError(f"bad cue reference '{spec}' (write \"@name\", \"@name+0.2\" or \"@name.land-0.1\")")
    name, sign, off = m.groups()
    off = float(off or 0.0) * (-1.0 if sign == "-" else 1.0)
    return name, off


class Cues:
    """The named moments of one scene, plus every moment of every action in the film."""

    def __init__(self):
        self.scene = None
        self.named = {}         # name -> moment dict, this scene
        self.all = []           # every moment of the film (plan.moments)
        self.cues = []          # every named cue of the film (for reports and tests)

    def start_scene(self, scene_id):
        self.scene = scene_id
        self.named = {}

    def has(self, name):
        return name in self.named

    def get(self, name):
        return self.named.get(name)

    def time(self, spec, where=""):
        name, off = parse(spec)
        m = self.named.get(name)
        if m is None:
            known = ", ".join(sorted(self.named)) or "none yet"
            raise CueError(f"{where}cue '@{name}' is not emitted in scene {self.scene} before it is used "
                           f"(cues so far: {known}). Give the action it names \"cue\": \"{name.split('.')[0]}\"")
        return m["t"] + off

    def add_moment(self, m):
        self.all.append(m)

    def name(self, name, m, where=""):
        if name in self.named and abs(self.named[name]["t"] - m["t"]) > 1e-9:
            raise CueError(f"{where}cue '{name}' is emitted twice in scene {self.scene}")
        self.named[name] = m
        self.cues.append(dict(m, name=name))


def refs(a):
    """Cue names an action needs before it can compile (its time, a react target)."""
    out = set()
    for key in ("t", "to", "sfx_at"):
        v = a.get(key)
        if is_ref(v):
            out.add(parse(v)[0])
    return out


def order(acts, cues, emits_of):
    """Actions of one shot in an order where every cue is emitted before it is used. Actions that
    need no unknown cue keep their written order. `emits_of(a)` lists the cue names an action
    declares. Raises CueError when a cue is never emitted (or two actions wait on each other)."""
    pending = list(enumerate(acts))
    known = set(cues.named)
    out = []
    while pending:
        progressed = False
        rest = []
        for i, a in pending:
            need = {n for n in refs(a) if n not in known and _base(n) not in known}
            # a knock or a near miss reads where the mover goes: after every action of the mover
            movers = waits_for(a)
            if movers and any(j != i and _whos(b) & movers for j, b in rest + [x for x in pending if x[0] > i]):
                need.add("~motion")
            if need:
                rest.append((i, a))
                continue
            out.append(a)
            known |= emits_of(a)
            progressed = True
        if not progressed:
            missing = sorted({n for _, a in rest for n in refs(a) if n not in known})
            if not missing:
                raise CueError("a knock or a near-miss reaction waits for its mover, which waits for it in turn")
            raise CueError(f"cue(s) {', '.join('@' + n for n in missing)} never emitted before use in this scene "
                           f"(an action needs \"cue\": \"name\"; cues known: {', '.join(sorted(known)) or 'none'})")
        pending = rest
    return out


def _whos(a):
    w = a.get("who")
    return set(w) if isinstance(w, list) else {w}


def waits_for(a):
    """Who must have moved before this action can be solved: the body that knocks a prop, the
    thing whose closest pass a reaction answers."""
    if a.get("do") == "knock" and a.get("by"):
        return {a["by"]}
    if a.get("do") == "react" and isinstance(a.get("to"), str) and not is_ref(a["to"]):
        return {a["to"]}
    return set()


def _base(n):
    return n.split(".", 1)[0]


def declared(a):
    """The names an action's "cue" field makes known (the bare name and name.<moment>)."""
    c = a.get("cue")
    if c is None:
        return set()
    if isinstance(c, str):
        return {c} | {f"{c}.{k}" for k in MOMENTS}
    if isinstance(c, dict):
        return set(c)
    raise CueError(f"\"cue\" must be a name or {{name: moment}} (got {c!r})")


# ------------------------------------------------------------------ recording an action's moments
def snapshot(plan):
    """What exists before an action compiles, to find what it added."""
    return dict(ev={cid: len(p.events) for cid, p in plan.stage.performers.items()}, pe=len(plan.prop_events),
                im=len(plan.impacts), kn=len(getattr(plan, "knocks", ())), ca=len(getattr(plan, "catches", ())),
                re=len(getattr(plan, "reactions", ())))


def moments_of(plan, a, who, t0, t1, snap):
    """{moment: (t, at, force)} for an action that ran from t0 to t1. `at` is a world point or None."""
    m = {"start": (t0, None, None), "end": (t1, None, None)}
    do = a.get("do")
    if do in ("walk", "run", "approach", "ride", "sit"):
        m["arrive"] = (t1, None, None)
    if who in plan.stage.props and do == "move":
        m["land"] = (t1, None, None)
    for cid, p in plan.stage.performers.items():
        for (t, kind, data) in p.events[snap["ev"].get(cid, 0):]:
            k = EVENT_MOMENT.get(kind)
            if k and k not in m or (k and k not in ("start", "end") and m[k][0] > t):
                at = None
                if kind.startswith("hit") and data.get("target"):
                    at = data["target"]
                m[k] = (t, at, None)
    for im in plan.impacts[snap["im"]:]:
        m["impact"] = (im["t"], im["target"], None)
    for kn in getattr(plan, "knocks", ())[snap["kn"]:]:
        m.setdefault("impact", (kn["t"], kn["prop"], kn["speed"]))
        if kn.get("t_land") is not None:
            m["land"] = (kn["t_land"], kn["prop"], kn["speed"])
    if do == "knock" and "impact" in m:
        m["start"] = m["impact"]            # a knock begins when the body reaches the prop
    if do == "react" and len(getattr(plan, "reactions", ())) > snap.get("re", 0):
        r = plan.reactions[-1]
        m["start"] = (r["t"], None, None)   # a reaction begins when the actor reacts
    for c in getattr(plan, "catches", ())[snap["ca"]:]:
        m["release"] = (c["t_release"], c["prop"], c["speed"])
        if c.get("catcher"):
            m["catch"] = (c["t"], c["prop"], c["speed"])
        else:
            m["land"] = (c["t"], c["prop"], c["speed"])
    return m


def record(plan, set_, shot, a, who, t0, t1, snap):
    """Keep every moment of the action on plan.moments and give the named ones their cue names."""
    cues = plan.cues
    ms = moments_of(plan, a, who, t0, t1, snap)
    where = f"{shot['id']}: "
    made = {}
    for k, (t, at, force) in ms.items():
        mo = dict(t=round(t, 6), moment=k, who=who, do=a.get("do"), at=at, force=force, shot=shot["id"],
                  scene=shot["scene"], set=set_.id)
        cues.add_moment(mo)
        made[k] = mo
    c = a.get("cue")
    if c is None:
        pass
    elif isinstance(c, str):
        cues.name(c, made["start"], where)
        for k, mo in made.items():
            cues.name(f"{c}.{k}", mo, where)
    elif isinstance(c, dict):
        for name, k in c.items():
            if k not in made:
                raise CueError(f"{where}{who} {a.get('do') or 'action'} has no moment '{k}' for cue '{name}' "
                               f"(it has: {', '.join(sorted(made))})")
            cues.name(name, made[k], where)
    else:
        raise CueError(f"{where}\"cue\" must be a name or {{name: moment}}")
    return made


def strongest(made):
    for k in STRONGEST:
        if k in made:
            return made[k]
    return None


# ------------------------------------------------------------------ where and how hard
def point_of(plan, mo, t=None):
    """World point of a moment: its `at` (a world point, prop id or 'who.anchor'), else its doer."""
    t = mo["t"] if t is None else t
    ref = mo.get("at") or mo["who"]
    return thing_point(plan, ref, t)


def thing_point(plan, ref, t):
    if isinstance(ref, (list, tuple)):
        return tuple(ref)
    head, _, anchor = ref.partition(".")
    if head in plan.stage.performers:
        return plan.stage.performers[head].anchor(anchor or "chest", t)
    if head in plan.stage.props:
        tr = plan.stage.props[head]
        return tr.point(anchor or None, t) if anchor else tr.point(None, t)
    return None


def speed_of(plan, ref, t, dt=0.1):
    """Ground speed (m/s) of a person or prop over the dt before t."""
    a, b = thing_point(plan, ref, t - dt), thing_point(plan, ref, t)
    if a is None or b is None:
        return 0.0
    return math.dist(a, b) / dt


def force_of(plan, mo):
    if mo.get("force") is not None:
        return mo["force"]
    ref = mo.get("at") if isinstance(mo.get("at"), str) else mo["who"]
    return max(speed_of(plan, ref, mo["t"]), speed_of(plan, mo["who"], mo["t"]))


def shake_amp(force):
    """A camera shake sized by how hard the thing hit (m/s): a 2 m/s landing barely moves the frame."""
    return round(min(1.4, max(0.25, force / 5.0)), 3)


# ------------------------------------------------------------------ reactions
def choose_reaction(dist, force, behind=False, posture=None):
    """(kind, intensity) for an actor `dist` metres from an event of `force` (m/s of what hit or
    passed). Severity falls with distance; a seated or riding actor cannot hop or trip."""
    sev = force / (1.0 + max(0.0, dist))
    can_move = posture in (None, "stand")
    if sev >= 2.2 and dist < 1.4 and can_move:
        kind = "stumble"
    elif sev >= 1.2 and can_move:
        kind = "startle"
    elif sev >= 0.45:
        kind = "flinch"
    else:
        kind = "look"
    if behind and kind == "stumble":
        kind = "startle"
    intensity = round(min(1.25, max(0.5, sev / 1.6)), 3)
    return kind, intensity


def closest_pass(plan, ref, perf, t0, t1, step=1 / 48):
    """(t, distance, speed) of the moment `ref` (a moving prop or person) passes closest to `perf`."""
    best = None
    t = t0
    while t <= t1:
        q = thing_point(plan, ref, t)
        me = perf.anchor("chest", t)
        if q is not None and me is not None:
            d = math.hypot(q[0] - me[0], q[1] - me[1])
            if best is None or d < best[1] - 1e-9:
                best = (t, d)
        t += step
    if best is None:
        return None
    return best[0], best[1], speed_of(plan, ref, best[0])


# ---------------------------------------------------------------------------------------------
# World clocks: selective time reversal ("do": "rewind").
#
# Every performer and prop evaluates its own timeline at its *world time* w(t), a piecewise-linear
# function of film time t. Without a rewind w(t) = t. A rewind pressed at film time a, lasting d
# seconds on screen and taking back `span` seconds of world time, adds to every affected clock:
#   - the reverse window [a, a + d): w runs backwards from w(a) to w(a - span) (what was on screen
#     between a - span and a, played backwards, compressed into d);
#   - after it, either a *replay* (the deterministic world runs its own past again from w(a - span):
#     extras, vehicles, the cyclist) or a *free* restart (w(t) = t: the person who remembers, given
#     new actions by the screenplay from a + d on, starting where they stood at a - span).
# Things excepted (a being outside time) keep w(t) = t. Rewinds compose: a second rewind reverses
# what the first one put on screen. Clocks end at the scene's end (w(t) = t after it).

class Clock:
    """w(t) as sorted pieces (t0, t1, w0, slope); identity outside every piece."""

    def __init__(self):
        self.pieces = []

    def __bool__(self):
        return bool(self.pieces)

    def __call__(self, t):
        for (t0, t1, w0, k) in self.pieces:
            if t0 <= t < t1:
                return w0 + k * (t - t0)
        return t

    def rewind(self, a, d, s0, mode="replay", end=None):
        """Reverse [s0, a] into [a, a + d), then replay from w(s0) (or run free) until `end`."""
        if d <= 0 or a <= s0:
            raise ValueError("a rewind needs a positive duration and something to take back")
        b = a + d
        end = b + 1e6 if end is None else end
        k = (a - s0) / d                       # world seconds taken back per screen second
        old = list(self.pieces)
        old_w = self.__call__
        w_s0 = old_w(s0)
        # the old clock over [s0, a] as pieces (identity gaps included), mapped into [a, b)
        cuts = sorted({s0, a} | {p[0] for p in old if s0 < p[0] < a} | {p[1] for p in old if s0 < p[1] < a})
        rev = []
        for u0, u1 in zip(cuts, cuts[1:]):
            if u1 - u0 < 1e-9:
                continue
            um = 0.5 * (u0 + u1)
            piece = next((p for p in old if p[0] <= um < p[1]), None)
            slope = piece[3] if piece else 1.0
            w_u1 = (piece[2] + piece[3] * (u1 - piece[0])) if piece else u1
            # display time where src = u1 is a + (a - u1) / k; w there is w_old(u1); slope -k * old
            rev.append((a + (a - u1) / k, a + (a - u0) / k, w_u1, -k * slope))
        rev.sort()
        keep = [(t0, min(t1, a), w0, s) for (t0, t1, w0, s) in old if t0 < a]
        after = [(b, end, w_s0, 1.0)] if mode == "replay" else []
        self.pieces = [p for p in keep if p[1] - p[0] > 1e-9] + rev + after

    def close(self, end):
        """Nothing a rewind did lasts past `end` (the scene's end)."""
        self.pieces = [(t0, min(t1, end), w0, k) for (t0, t1, w0, k) in self.pieces if t0 < end]

    def reversed_at(self, t):
        return any(t0 <= t < t1 and k < 0 for (t0, t1, _, k) in self.pieces)

    def display_times(self, w):
        """Film times at which world time `w` is shown running forward (sound events)."""
        out = []
        cover = []
        for (t0, t1, w0, k) in self.pieces:
            cover.append((t0, t1))
            if k > 0 and w0 - 1e-9 <= w <= w0 + k * (t1 - t0) + 1e-9:
                t = t0 + (w - w0) / k
                if t0 <= t < t1:
                    out.append(t)
        if not any(t0 <= w < t1 for (t0, t1) in cover):
            out.append(w)               # identity there
        return sorted(out)


def warped(arg=0):
    """Decorator for a timeline method `f(self, ..., t, ...)`: a public call takes film time and is
    evaluated at the owner's world time. Inside that evaluation, a call on another performer or
    prop at the same moment (another actor's anchor, a held prop's holder) is evaluated at *that*
    thing's own world time for the same film frame: a watch outside time stays in the hand of a
    man whose body runs backwards, and the hand follows the watch."""
    def deco(fn):
        def wrapper(self, *args, **kw):
            clock = getattr(self, "clock", None)
            stage = getattr(self, "stage", None)
            if stage is None:
                return fn(self, *args, **kw)
            args = list(args)
            frame = getattr(stage, "_world", None)
            if frame is not None:
                film_t, seen = frame
                t = args[arg]
                if any(abs(t - w) < 1e-9 for w in seen):
                    t2 = clock(film_t) if clock else film_t
                    if abs(t2 - t) > 1e-9:
                        seen.add(t2)
                        args[arg] = t2
                return fn(self, *args, **kw)
            if not getattr(stage, "_any_clock", False):
                return fn(self, *args, **kw)       # no rewind in this film: film time is world time
            film_t = args[arg]
            w = clock(film_t) if clock else film_t
            args[arg] = w
            stage._world = (film_t, {w, film_t})
            try:
                return fn(self, *args, **kw)
            finally:
                stage._world = None
        wrapper.__name__ = fn.__name__
        wrapper.__doc__ = fn.__doc__
        wrapper.raw = fn
        return wrapper
    return deco

