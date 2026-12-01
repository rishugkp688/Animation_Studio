"""Body attitude: how a feeling sits in the whole body, as abstract parameters. Pure Python, style-neutral.

A face says what someone feels in a close-up; in a wide shot, from behind or on a phone screen the
body has to say it. A mood is a small set of numbers that colours everything the body does at
once: how it stands, walks, sits, gestures and breathes. They speak of a spine, a chest, a head,
shoulders and arms, not of any rig; `acting.py` maps them onto R6 joints (the style seam,
Agent_Docs/06-style-seam.md).

Posture (offsets from neutral, radians unless said):
  spine       forward curve of the back (+ hunched, - arched back)
  chest       chest lift (+ proud and open, - caved in)
  head        head carriage (+ hangs down, - chin up)
  shoulders   0..1 raised toward the ears (tension, fear, shyness)
  arm_tension 0..1 arms held, elbows working (anger, determination) rather than hanging
  arm_spread  arms away from (+) or tucked into (-) the body
  energy      gesture amplitude multiplier (a grieving wave stays low, a joyful one goes high)
  idle        breathing and sway amplitude multiplier
  settle      seconds a change of mood takes to sink into the body
Gait (the walk this mood walks; these are the old walk styles' numbers):
  speed, stride, lift, lean, neck, swing, arm_fwd, arm_out, roll, limp

Screenplay: `"mood": "grief"` on a cast member (from the start) or on any action (from its time),
like `expr`. A walk with no "style" walks in the current mood. Presets below; a dict
`{"base": "grief", "head": 0.5}` adjusts one. Every old walk style name is a preset too.
"""

POSTURE = dict(spine=0.0, chest=0.0, head=0.0, shoulders=0.0, arm_tension=0.0, arm_spread=0.0, energy=1.0, idle=1.0, settle=0.6)
GAIT = dict(speed=1.0, stride=1.0, lift=1.0, lean=0.0, neck=0.0, swing=1.0, arm_fwd=0.0, arm_out=0.0, roll=0.0, limp=0.0)

# The core moods: posture and the gait that goes with it.
MOODS = {
    "neutral": ({}, {}),
    "joy": (dict(spine=-0.05, chest=0.10, head=-0.10, arm_spread=0.06, energy=1.3, idle=1.4, settle=0.4),
            dict(speed=1.12, stride=1.05, lift=1.9, lean=-0.05, neck=-0.08, swing=1.45, arm_out=0.12, roll=0.07)),
    "grief": (dict(spine=0.16, chest=-0.10, head=0.42, shoulders=0.2, arm_spread=-0.04, energy=0.6, idle=0.6, settle=1.2),
              dict(speed=0.7, stride=0.78, lift=0.5, lean=0.08, neck=0.40, swing=0.25, arm_out=-0.03)),
    "dread": (dict(spine=0.10, chest=-0.04, head=0.12, shoulders=0.8, arm_tension=0.4, arm_spread=-0.05, energy=0.7, idle=1.7, settle=0.5),
              dict(speed=0.75, stride=0.8, lift=0.8, lean=0.1, neck=0.1, swing=0.3, arm_fwd=-0.35, arm_out=-0.03)),
    "anger": (dict(spine=0.08, chest=0.06, head=0.10, shoulders=0.4, arm_tension=1.0, arm_spread=0.08, energy=1.35, idle=1.5, settle=0.3),
              dict(speed=1.2, stride=1.05, lift=1.2, lean=0.12, neck=0.1, swing=1.3, arm_fwd=-0.2, arm_out=0.08)),
    "shame": (dict(spine=0.12, chest=-0.12, head=0.50, shoulders=0.5, arm_spread=-0.06, energy=0.55, idle=0.7, settle=0.9),
              dict(speed=0.75, stride=0.75, lift=0.6, lean=0.07, neck=0.45, swing=0.3, arm_out=-0.04)),
    "pride": (dict(spine=-0.10, chest=0.16, head=-0.16, arm_spread=0.05, energy=1.1, idle=0.9, settle=0.6),
              dict(speed=0.95, stride=1.05, lift=1.3, lean=-0.09, neck=-0.12, swing=1.2, roll=0.05)),
    "exhausted": (dict(spine=0.14, chest=-0.08, head=0.30, arm_spread=0.02, energy=0.65, idle=1.6, settle=1.0),
                  dict(speed=0.7, stride=0.78, lift=0.45, lean=0.1, neck=0.28, swing=0.35)),
    "determined": (dict(spine=0.06, chest=0.06, head=0.05, arm_tension=0.7, energy=1.15, idle=1.0, settle=0.35),
                   dict(speed=1.15, stride=1.1, lift=1.1, lean=0.1, neck=0.0, swing=1.2, arm_fwd=-0.15)),
    "shy": (dict(spine=0.06, chest=-0.06, head=0.28, shoulders=0.6, arm_spread=-0.08, energy=0.7, idle=0.8, settle=0.7),
            dict(speed=0.8, stride=0.8, lift=0.8, lean=0.03, neck=0.25, swing=0.45, arm_fwd=-0.25, arm_out=-0.05)),
}
# The six a viewer must tell apart with the faces hidden (tests/test_kit.py Attitude).
CORE = ("joy", "grief", "dread", "anger", "shame", "pride")

# The old walk styles, exactly as they were (gait only; posture follows from the gait so they
# colour standing still a little too). One table: a walk style is a mood.
STYLES = {
    "normal": {},
    "tired": dict(speed=0.7, stride=0.78, lift=0.45, lean=0.1, neck=0.28, swing=0.35),
    "sad": dict(speed=0.75, stride=0.8, lift=0.55, lean=0.06, neck=0.36, swing=0.3, arm_out=-0.03),
    "happy": dict(speed=1.12, stride=1.05, lift=1.9, lean=-0.05, neck=-0.08, swing=1.45, arm_out=0.12, roll=0.07),
    "proud": dict(speed=0.95, stride=1.05, lift=1.3, lean=-0.09, neck=-0.12, swing=1.2, roll=0.05),
    "hurried": dict(speed=1.45, stride=1.15, lift=1.2, lean=0.13, neck=0.04, swing=1.25),
    "sneak": dict(speed=0.55, stride=1.12, lift=2.3, lean=0.3, neck=-0.2, swing=0.2, arm_fwd=-0.95, arm_out=0.12),
    "limp": dict(speed=0.6, stride=0.8, lift=0.6, lean=0.06, neck=0.08, swing=0.5, limp=0.55, roll=0.09),
    "heavy": dict(speed=0.75, stride=0.8, lift=0.6, lean=-0.07, neck=0.06, swing=0.4, roll=0.05),
    "sprint": dict(speed=1.15, stride=0.9, lift=1.25, lean=0.18, neck=-0.05, swing=1.55, arm_fwd=-0.3),
}
# A style's standing posture: the walk's lean and head carriage, softened (a sneak still crouches
# its head, a proud walker still stands tall); never stronger than the mood presets.
STYLE_POSTURE = {
    "tired": "exhausted", "sad": "grief", "happy": "joy", "proud": "pride", "hurried": "determined",
}


def names():
    return sorted(set(MOODS) | set(STYLES))


def gait(name):
    """The walk parameters of a preset (a mood or an old walk style), complete."""
    if name in (None, "normal", "neutral"):
        return dict(GAIT, name=name or "normal")
    if name in STYLES:
        return dict(GAIT, **STYLES[name], name=name)
    if name in MOODS:
        return dict(GAIT, **MOODS[name][1], name=name)
    raise ValueError(f"unknown walk style or mood '{name}' (valid: {', '.join(names())})")


def posture(spec):
    """Complete posture parameters for a mood spec: a preset name, or {"base": name, <param>: value}."""
    if spec is None:
        return dict(POSTURE)
    if isinstance(spec, dict):
        base = posture(spec.get("base", "neutral"))
        bad = sorted(set(spec) - set(POSTURE) - {"base"})
        if bad:
            raise ValueError(f"unknown mood parameters {bad} (valid: {', '.join(POSTURE)})")
        base.update({k: v for k, v in spec.items() if k != "base"})
        return base
    if spec in MOODS:
        return dict(POSTURE, **MOODS[spec][0])
    if spec in STYLES:
        return posture(STYLE_POSTURE.get(spec, "neutral")) if spec in STYLE_POSTURE else dict(POSTURE)
    raise ValueError(f"unknown mood '{spec}' (valid: {', '.join(names())})")


def gait_of(spec):
    """The gait a mood spec walks with (a dict spec walks like its base)."""
    if isinstance(spec, dict):
        return gait(spec.get("base", "neutral"))
    return gait(spec)


def name_of(spec):
    return spec.get("base", "custom") if isinstance(spec, dict) else (spec or "neutral")


def _smooth(u):
    u = 0.0 if u < 0 else (1.0 if u > 1 else u)
    return u * u * (3 - 2 * u)


def blend(timeline, t):
    """Posture parameters at t from a timeline [(t, spec)] (sorted): each change sinks in over
    the new mood's settle time, from wherever the body was."""
    cur = dict(POSTURE)
    for (t0, spec) in timeline:
        if t0 > t:
            break
        new = posture(spec)
        u = _smooth((t - t0) / max(new["settle"], 1e-3))
        cur = {k: cur[k] + (new[k] - cur[k]) * u for k in POSTURE}
    return cur


def features(params, g):
    """A body-only feature vector of a mood (posture + gait), for telling moods apart with the
    face hidden: what a viewer reads from the silhouette standing and walking."""
    return (params["spine"] - 0.6 * params["chest"], params["head"], params["shoulders"], params["arm_tension"],
            params["arm_spread"], params["energy"] - 1.0, params["idle"] - 1.0,
            g["speed"] - 1.0, g["stride"] - 1.0, g["swing"] - 1.0, g["lift"] - 1.0, g["lean"], g["neck"], g["arm_fwd"])
