"""Contacts: what a prop action must achieve, as geometry measured on every frame. Pure Python.

A collision check only says that nothing passes through anything. It cannot see a spoon that
stirs 10 cm above the soup, a cup that stops short of the mouth, or a kettle that pours onto
the table. So every use action records what it is for, and QC (kit/qc.py, rule `prop.contact`)
measures that on every frame of the action's working window:

  in      a prop's point is inside a container's hollow (`wet`: under the liquid's surface)
          stir: the spoon's bowl is in the soup
  over    a prop's point is in the column just above a container's opening
          pour: the spout hangs over the cup
  rim_at  the container's rim, at its point nearest the target, touches a body point
          drink: the cup's rim is at the mouth
  at      a prop's point is within `tol` of a body point
          eat: the apple is at the mouth
  over_pt a prop's point hangs just above a spot (pour onto the table beside the cup: a miss the
          story wants, checked like a hit)
  touch   the fist reaches a point it was sent to touch (the stove's door, the rail)
  grip    the fist stays on a prop's grip while the prop moves (a lever pulled about its hinge)
  hit     at one frame, the working end (a tool's point or the fist) touches the target's
          surface: the bat's sweet spot on the ball, the fist on the dummy's chest

Each contact carries the hint layout computed when it solved the hold ("move mom 0.16 m
forward"), so the QC error says what to change in the screenplay. Containers describe their
hollow in the library (`inside`: r, bottom, rim, fill, wall); a model with a lid down has none.
`wall_depth` also catches a tool's end passing through a pot's wall or floor on its way in.
"""

import math

from . import mathx as mx

TOL = 0.015          # metres a contact may miss (rounding, the circling stir)
RIM_TOL = 0.035      # the rim may sit this far off the mouth point (lips are not a point)
OVER = (0.01, 0.25)  # a spout pours from this high above the rim (metres)


def hollow(tr):
    """The open hollow of a container prop ({r, bottom, rim, fill, wall}, model units) or None."""
    ins = tr.meta.get("inside")
    if not ins:
        return None
    if tr.variant.get("lid", (tr.meta.get("variants") or {}).get("lid")):
        return None
    return ins


def _local(tr, p, t):
    """World point to the container's own frame, in model units (unscaled)."""
    x = tr.xf(t)
    if x is None:
        return None
    r, o = x
    d = mx.v_sub(p, o)
    k = tr.scale or 1.0
    return tuple((r[0][i] * d[0] + r[1][i] * d[1] + r[2][i] * d[2]) / k for i in range(3))


def _world(tr, local, t):
    r, o = tr.xf(t)
    k = tr.scale or 1.0
    return tuple(o[i] + k * (r[i][0] * local[0] + r[i][1] * local[1] + r[i][2] * local[2]) for i in range(3))


def hollow_point(tr, t, depth=0.03):
    """World point at the centre of the hollow, `depth` m under the liquid (or a third of the way
    up from the floor of an empty container)."""
    ins = hollow(tr)
    if ins["fill"] is not None:
        z = ins["fill"] - depth / (tr.scale or 1.0)
    else:
        z = ins["bottom"] + 0.35 * (ins["rim"] - ins["bottom"])
    z = max(z, ins["bottom"] + 0.015)
    return _world(tr, (0.0, 0.0, z), t)


def opening(tr, t, above=0.0):
    """World point at the centre of the opening, `above` m over the rim."""
    ins = hollow(tr)
    return _world(tr, (0.0, 0.0, ins["rim"] + above / (tr.scale or 1.0)), t)


def miss_in(tr, p, t, wet=False, margin=0.0):
    """Metres the world point p lies outside the container's hollow (or above its liquid, when
    `wet`). `margin` keeps the point that far from the wall (the half-width of a spoon's bowl)."""
    ins = hollow(tr)
    q = _local(tr, p, t)
    if ins is None or q is None:
        return None
    k = tr.scale or 1.0
    top = ins["fill"] if (wet and ins["fill"] is not None) else ins["rim"]
    radial = max(0.0, math.hypot(q[0], q[1]) - (ins["r"] - margin / k))
    vert = max(0.0, ins["bottom"] - q[2], q[2] - top)
    return math.hypot(radial, vert) * k


def miss_over(tr, p, t):
    """Metres p lies outside the column above the opening that a pour must come from."""
    ins = hollow(tr)
    q = _local(tr, p, t)
    if ins is None or q is None:
        return None
    k = tr.scale or 1.0
    radial = max(0.0, math.hypot(q[0], q[1]) - 0.75 * ins["r"])
    vert = max(0.0, ins["rim"] + OVER[0] / k - q[2], q[2] - ins["rim"] - OVER[1] / k)
    return math.hypot(radial, vert) * k


def to_column(tr, p, t, margin=0.01):
    """World vector from p to the nearest point of the column a pour must come from (zero inside)."""
    ins = hollow(tr)
    q = _local(tr, p, t)
    k = tr.scale or 1.0
    rad = math.hypot(q[0], q[1])
    rmax = 0.75 * ins["r"] - margin / k
    sc = min(1.0, rmax / rad) if rad > 1e-9 else 1.0
    z = min(max(q[2], ins["rim"] + (OVER[0] + margin) / k), ins["rim"] + (OVER[1] - margin) / k)
    near = _world(tr, (q[0] * sc, q[1] * sc, z), t)
    return mx.v_sub(near, p)


SPOT_R = 0.04        # a pour onto a spot lands within this of it


def to_spot_column(spot, p):
    """World vector from p to the nearest point of the column a pour onto `spot` must come from."""
    dx, dy = p[0] - spot[0], p[1] - spot[1]
    rad = math.hypot(dx, dy)
    k = min(1.0, (SPOT_R - 0.01) / rad) if rad > 1e-9 else 1.0
    z = min(max(p[2], spot[2] + OVER[0] + 0.02), spot[2] + OVER[1])
    return (spot[0] + dx * k - p[0], spot[1] + dy * k - p[1], z - p[2])


def rim_nearest(tr, q, t=None, xf=None):
    """World point of the container's rim (its outer lip) nearest the world point q. With `xf`
    the container is placed by that (rotation, origin) instead of its track (the solvers use it)."""
    ins = hollow(tr)
    r, o = xf or tr.xf(t)
    k = tr.scale or 1.0
    d = mx.v_sub(q, o)
    ql = tuple((r[0][i] * d[0] + r[1][i] * d[1] + r[2][i] * d[2]) / k for i in range(3))
    a = math.atan2(ql[1], ql[0])
    rr = ins["r"] + ins.get("wall", 0.006)
    loc = (rr * math.cos(a), rr * math.sin(a), ins["rim"])
    return tuple(o[i] + k * (r[i][0] * loc[0] + r[i][1] * loc[1] + r[i][2] * loc[2]) for i in range(3))


def wall_depth(tr, p, t):
    """Metres the world point p is buried in the container's wall or floor (0 when it is in the
    hollow, above the rim or outside the pot)."""
    ins = hollow(tr)
    q = _local(tr, p, t)
    if ins is None or q is None:
        return 0.0
    k = tr.scale or 1.0
    rad = math.hypot(q[0], q[1])
    outer = ins["r"] + ins.get("wall", 0.008)
    if q[2] < 0.0 or q[2] > ins["rim"] or rad > outer:
        return 0.0
    if rad > ins["r"]:
        return min(rad - ins["r"], outer - rad, ins["rim"] - q[2]) * k
    if q[2] < ins["bottom"]:
        return min(ins["bottom"] - q[2], q[2]) * k
    return 0.0


def body_point(plan, spec, t, poses=None):
    """World position of "mom.mouth": from the full pose QC measured, else the performer's pose."""
    cid, name = spec.split(".", 1)
    if poses and cid in poses:
        return poses[cid][0]["points"][name]
    pose = plan.stage.performers[cid].pose(t)
    return None if pose is None else pose["points"][name]


def target_point(plan, spec, t, poses=None):
    """World point of a strike target: a prop's centre ("ball"), a prop point ("dummy.chest") or
    a body point ("vex.chest")."""
    props = plan.stage.props
    if spec in props:
        return props[spec].point(None, t)
    head, name = spec.split(".", 1)
    if head in props:
        return props[head].point(name, t)
    return body_point(plan, spec, t, poses)


def work_point(plan, c, t, poses=None):
    """World point of a strike's working end: the tool's striking point or the fist."""
    if c.get("prop"):
        return plan.stage.props[c["prop"]].point(c["point"], t)
    from .handling import fist_world
    perf = plan.stage.performers[c["who"]]
    pose = poses[c["who"]][0] if poses and c["who"] in poses else perf.pose(t)
    return None if pose is None else fist_world(perf, pose["mats"], c.get("hand", "r"))


def measure(plan, c, t, poses=None):
    """Metres by which contact `c` is missed at t (0 when it holds), or None when it cannot be
    measured (a prop off stage)."""
    props = plan.stage.props
    kind = c["kind"]
    if kind == "hit":
        w, q = work_point(plan, c, t, poses), target_point(plan, c["target"], t, poses)
        if w is None or q is None:
            return None
        return max(0.0, math.dist(w, q) - c["r"])
    if kind == "touch":
        w = work_point(plan, dict(c, prop=None), t, poses)
        q = tuple(c["target"]) if isinstance(c["target"], list) else body_point(plan, c["target"], t, poses)
        if w is None or q is None:
            return None
        return max(0.0, math.dist(w, q) - c["tol"])
    if kind == "grip":
        w = work_point(plan, dict(c, prop=None), t, poses)
        g = props[c["prop"]].grip_world(t)
        if w is None or not g:
            return None
        from .handling import GRIP_TOL
        return max(0.0, math.dist(w, g[0]) - GRIP_TOL)
    if kind == "over_pt":
        p = props[c["prop"]].point(c["point"], t)
        return mx.v_len(to_spot_column(tuple(c["target"]), p)) if p is not None else None
    tr = props[c["prop"]]
    if kind in ("in", "over"):
        p = tr.point(c["point"], t)
        box = props[c["target"]]
        if p is None or box.xf(t) is None:
            return None
        if kind == "in":
            return miss_in(box, p, t, wet=c.get("wet", False), margin=c.get("margin", 0.0))
        return miss_over(box, p, t)
    q = body_point(plan, c["target"], t, poses)
    if q is None or tr.xf(t) is None:
        return None
    if kind == "rim_at":
        return max(0.0, math.dist(rim_nearest(tr, q, t), q) - RIM_TOL)
    if kind == "at":
        return max(0.0, math.dist(tr.point(c["point"], t), q) - c.get("tol", 0.06))
    raise ValueError(f"unknown contact kind {kind!r}")


def describe(c):
    """The contact in words, for QC messages."""
    k, what = c["kind"], c.get("what", "use")
    if k == "in":
        return f"{what}: {c['prop']}.{c['point']} must be inside {c['target']}" + (" under the surface" if c.get("wet") else "")
    if k == "over":
        return f"{what}: {c['prop']}.{c['point']} must hang over {c['target']}'s opening"
    if k == "over_pt":
        return f"{what}: {c['prop']}.spout must hang over the spot {[round(x, 2) for x in c['target']]}"
    if k == "touch":
        return f"{what}: {c['who']}'s hand must reach {c['target'] if isinstance(c['target'], str) else [round(x, 2) for x in c['target']]}"
    if k == "grip":
        return f"{what}: {c['who']}'s hand must stay on {c['prop']}'s grip"
    if k == "hit":
        return f"{what}: {(c['prop'] + '.' + c['point']) if c.get('prop') else c['who'] + ' fist'} must touch {c['target']} on the impact frame"
    if k == "rim_at":
        return f"{what}: {c['prop']}'s rim must touch {c['target']}"
    return f"{what}: {c['prop']}.{c['point']} must reach {c['target']}"
