"""Shot intent and attention: what a shot is for, and whether the eye lands where the story needs it.

A shot may say what it is *for* instead of (or as well as) how to film it:

    "intent": {"purpose": "react", "attention": "rose", "feel": "intimate", "space": "dense"}

  purpose    establish, follow, reveal, react, insert, isolate, connect, transition, climax
  attention  who or what the viewer must look at: a person ("sam"), two people (["sam", "rose"]),
             a prop or animal ("parcel", "cat"), a point on one ("truck.lip"), a set point or
             [x, y, z]. A list names the primary target first; the rest may share the frame
             (they never count as competing with it).
  feel       calm, tense, intimate, lonely, chaotic, joyful, epic (optional)
  space      dense, open, negative (deliberate emptiness: excuses empty/flat/static notes)

From it the engine derives whatever the shot's "cam" leaves out (size, height, side, lens, move,
key moment, insert target and angle), so `"cam"` becomes optional; anything the screenplay does
write wins. And from it QC measures the shot at its key moment (kit/qc.py):

  attention.lost      the target is out of frame, hidden, or far from any composition point
  attention.competes  something else (larger or faster on screen) out-competes the target
  frame.lookroom      a person looks into the near edge of the frame
  frame.headroom      a full or wide shot cuts the top of the head

Pure Python; the camera solver and QC call it. Old screenplays without intent are unchanged.
"""

import math

from . import mathx as mx
from .camera import ASPECT, at as cam_at, project

PURPOSES = {
    # purpose: size, height, move, lens (None: the size's own), key moment, what density it expects
    "establish": dict(size="ws", height="slight_high", move="drift", lens=24, key=0.5, space="dense"),
    "follow": dict(size="fs", height="eye", move="track", lens=None, key=0.6, space="dense"),
    "reveal": dict(size="ws", height="eye", move="pull", lens=None, key=0.8, space="dense"),
    "react": dict(size="mcu", height="eye", move="push", lens=None, key=0.6, space="any"),
    "insert": dict(size="insert", height="slight_high", move="static", lens=None, key=0.5, space="none"),
    "isolate": dict(size="ws", height="high", move="static", lens=24, key=0.6, space="negative"),
    "connect": dict(size="two", height="eye", move="drift", lens=None, key=0.6, space="any"),
    "transition": dict(size="ws", height="eye", move="drift", lens=24, key=0.5, space="dense"),
    "climax": dict(size="cu", height="slight_low", move="push_fast", lens=None, key=0.6, space="any"),
}
# Default angle off the subject's facing, degrees (sign follows the scene's side of the line).
SIDE = {"establish": 30, "follow": 40, "reveal": 20, "react": 15, "isolate": 0, "connect": 0, "transition": 30,
        "climax": 10, "insert": 0}
FEELS = {
    # size steps (-1 closer, +1 wider), height, move replacements, handheld
    "calm": dict(step=0, height=None, moves={"push_fast": "push", "track": "track", "push": "drift"}, handheld=0.15),
    "tense": dict(step=0, height="slight_low", moves={"drift": "push"}, handheld=0.7),
    "intimate": dict(step=-1, height="eye", moves={"push_fast": "push"}, handheld=0.25),
    "lonely": dict(step=1, height="high", moves={"push": "static", "drift": "static", "push_fast": "static"}, handheld=0.0),
    "chaotic": dict(step=0, height=None, moves={"drift": "track", "static": "drift"}, handheld=1.0),
    "joyful": dict(step=0, height="slight_low", moves={}, handheld=0.35),
    "epic": dict(step=1, height="low", moves={"drift": "arc"}, handheld=0.2),
}
SPACES = ("dense", "open", "negative")
LADDER = ("ecu", "cu", "mcu", "ms", "fs", "ws", "ews")
PERSON_SIZES = set(LADDER) | {"two", "ots"}
TRAVEL_TRACK = 1.0       # metres the attention subject travels in a shot before the camera follows it

# Attention, measured at the key moment
FRAME_MARGIN = 0.03      # normalised: the target must be this far inside the frame edge
POWER_X = (1 / 3, 1 / 2, 2 / 3)       # vertical 9:16 frames centre a single subject as often as they use thirds
POWER_Y = (1 / 3, 1 / 2, 2 / 3, 0.75)  # (0.75: eyes in a close-up sit high)
POWER_DIST = 0.26        # frame heights: the target is "near a composition point" within this distance
COMPETE_RATIO = 1.5      # a competitor this much more salient than the target out-competes it...
COMPETE_SPEED = 0.15     # ...if it moves at least this fast on screen (frame heights per second)
SPEED_WEIGHT = 4.0       # salience = area x (1 + SPEED_WEIGHT x screen speed)
FACE_WEIGHT = 2.0        # a face draws the eye twice as hard as the same area of anything else
LOOKROOM_MIN = 0.36      # share of frame width a person in profile needs in front of their face
LOOKROOM_TURN = 50.0     # degrees off the lens before a face counts as looking sideways
LOOK_SIZES = ("ecu", "cu", "mcu", "ms", "fs")
HEAD_SIZES = ("fs", "ws")


# ---------------------------------------------------------------------- reading the screenplay
def of(spec):
    """The shot's intent as a normalised dict, or None. Raises ValueError on unknown words."""
    it = spec.get("intent")
    if not it:
        return None
    if isinstance(it, str):
        it = {"purpose": it}
    it = dict(it)
    p = it.get("purpose")
    if p not in PURPOSES:
        raise ValueError(f"{spec.get('id')}: intent purpose '{p}' is not one of {', '.join(PURPOSES)}")
    if it.get("feel") is not None and it["feel"] not in FEELS:
        raise ValueError(f"{spec.get('id')}: intent feel '{it['feel']}' is not one of {', '.join(FEELS)}")
    sp = it.get("space")
    if sp is None:
        sp = PURPOSES[p]["space"]
        sp = sp if sp in SPACES else None
    elif sp not in SPACES:
        raise ValueError(f"{spec.get('id')}: intent space '{sp}' is not one of {', '.join(SPACES)}")
    it["space"] = sp
    att = it.get("attention")
    if att is None:
        cam = spec.get("cam") or {}
        att = cam.get("on") or cam.get("at")
    if att is None:
        raise ValueError(f"{spec.get('id')}: intent needs \"attention\" (who or what the viewer must look at)")
    if isinstance(att, list) and att and all(isinstance(v, (int, float)) for v in att):
        att = [att]           # one coordinate, not a list of targets
    it["targets"] = list(att) if isinstance(att, list) else [att]
    return it


def size_for(it):
    """The camera size an intent asks for, without a plan (the story gate counts sizes with it)."""
    size = PURPOSES[it["purpose"]]["size"]
    step = FEELS.get(it.get("feel"), {}).get("step", 0)
    if step and size in LADDER:
        size = LADDER[mx.clamp(LADDER.index(size) + step, 0, len(LADDER) - 1)]
    return size


def excuses(spec):
    """Why this shot may be empty, flat or still (None: it may not): a declared hold or negative space."""
    if spec.get("hold"):
        return f"hold: {spec['hold']}"
    it = spec.get("intent")
    if isinstance(it, dict) and it.get("space") == "negative":
        return "intent space negative" + (f" ({it['why']})" if it.get("why") else "")
    if isinstance(it, (dict, str)) and (it if isinstance(it, str) else it.get("purpose")) == "isolate" \
            and not (isinstance(it, dict) and it.get("space")):
        return "intent isolate (negative space)"
    return None


# ---------------------------------------------------------------------- what the targets are
def _kind(plan, target):
    """person | prop | point, and the id it refers to."""
    if isinstance(target, (list, tuple)):
        return "point", None
    root = target.split(".", 1)[0]
    if target in plan.stage.performers:
        return "person", target
    if root in plan.stage.props:
        return "prop", root
    return "point", None


def target_point(plan, shot, target, t, size=None):
    """World point the eye should land on: eyes in a close shot, the chest in a wide one."""
    set_ = plan.sets[shot["set"]]
    kind, ref = _kind(plan, target)
    if kind == "person":
        pose = plan.stage.performers[ref].pose(t)
        if pose is None:
            return None
        pts = pose["points"]
        return pts["eyes"] if (size or "") in ("ecu", "cu", "mcu", "ms", "two", "ots", "insert", "pov") else pts["chest"]
    try:
        return plan.point(target, set_, t)
    except Exception:
        return None


def _prop_size(plan, pid):
    tr = plan.stage.props.get(pid)
    if tr is None:
        return 0.6
    return max(tr.meta.get("size", (0.5, 0.5, 0.5))) * tr.scale


def _travel(plan, who, t0, t1):
    p = plan.stage.performers[who]
    pts = []
    for i in range(9):
        b = p.base(t0 + (t1 - t0) * i / 8)
        if b is not None:
            pts.append(b["root"])
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(pts, pts[1:])) if len(pts) > 1 else 0.0


def _prop_travel(plan, pid, t0, t1):
    tr = plan.stage.props[pid]
    pts = [x[1] for x in (tr.xf(t0 + (t1 - t0) * i / 8) for i in range(9)) if x is not None]
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) if len(pts) > 1 else 0.0


# ---------------------------------------------------------------------- deriving the camera
def scene_side(plan, shot):
    """+1 or -1: the side of the line this scene films from (its first written camera side)."""
    for sc in plan.sp["scenes"]:
        if sc["id"] != shot["scene"]:
            continue
        for sh in sc["shots"]:
            s = (sh.get("cam") or {}).get("side")
            if s:
                return 1 if s > 0 else -1
    return -1


def camera(plan, shot, prev=None):
    """The shot's "cam" with everything it leaves out derived from its intent (unchanged without one).
    `prev` is the previous shot, already solved (an insert looks from that side of the action)."""
    spec = shot["spec"]
    it = of(spec)
    cam = dict(shot.get("cam") or {})
    if it is None:
        return cam
    P = PURPOSES[it["purpose"]]
    F = FEELS.get(it.get("feel"), {})
    targets = it["targets"]
    first = targets[0]
    kind, ref = _kind(plan, first)
    people = [x for x in targets if _kind(plan, x)[0] == "person"]
    size = cam.get("size")
    if size is None:
        size = size_for(it)
        if kind != "person" and size != "insert":
            size = "insert"         # only people can be framed by size; a thing or a point gets an insert
        if size in ("two", "ots") and len(people) < 2:
            size = "ms"
        if size not in ("two", "ots", "insert") and len(people) >= 2 and it["purpose"] == "connect":
            size = "two"
        cam["size"] = size
    if size == "insert":
        cam.setdefault("at", first if not isinstance(first, list) else list(first))
    elif "on" not in cam:
        cam["on"] = people[:2] if size in ("two", "ots") else (people[0] if people else first)
    cam.setdefault("height", F.get("height") or P["height"])
    if "key" not in cam:
        cam["key"] = P["key"]
    if "lens" not in cam and P["lens"] and size in ("ws", "ews", "fs"):
        cam["lens"] = P["lens"]
    t0, t1 = shot["t0"], shot["t1"]
    if "move" not in cam:
        mv = P["move"]
        mv = F.get("moves", {}).get(mv, mv)
        if size == "insert":
            moving = kind == "prop" and _prop_travel(plan, ref, t0, t1) > TRAVEL_TRACK
            mv = "drift" if moving else ("static" if mv == "static" else "push")
        else:
            subj = cam["on"] if isinstance(cam["on"], str) else cam["on"][0]
            far = subj in plan.stage.performers and _travel(plan, subj, t0, t1) > TRAVEL_TRACK
            if far and size not in ("two", "ots"):
                mv = "track"        # a subject that travels is followed, whatever the purpose
            elif mv == "track":
                mv = "drift"        # nothing to follow
        cam["move"] = mv
    if "handheld" not in cam and F.get("handheld") is not None:
        cam["handheld"] = F["handheld"]
    if "side" not in cam and size not in ("insert", "two", "ots", "pov"):
        cam["side"] = SIDE[it["purpose"]] * scene_side(plan, shot)
    if size == "insert":
        if "yaw" not in cam:
            cam["yaw"] = _insert_yaw(plan, shot, cam["at"], prev)
        if "dist" not in cam:
            s = _prop_size(plan, ref) if kind == "prop" else 0.5
            if kind == "prop" and isinstance(first, str) and "." in first:
                s *= 0.5            # a point on a thing: closer than the whole thing
            cam["dist"] = round(mx.clamp(1.6 * s + 0.5, 0.6, 4.0), 2)
        if "lens" not in cam and cam["dist"] > 2.0:
            cam["lens"] = 30
    return cam


def _insert_yaw(plan, shot, target, prev):
    """Look at the thing from the side the audience already sits on: toward it from the previous
    shot's camera in this scene (keeps the line), else from the nearest person watching it."""
    set_ = plan.sets[shot["set"]]
    tk = shot["t0"] + 0.5 * (shot["t1"] - shot["t0"])
    try:
        p = plan.point(target, set_, tk)
    except Exception:
        return 0.0
    src = None
    if prev is not None and prev.get("camera") and prev["scene"] == shot["scene"]:
        src = cam_at(prev["camera"], prev["t1"])[0]
    if src is None:
        best = None
        for cid, perf in plan.stage.performers.items():
            pose = perf.pose(tk)
            if pose is None or pose.get("where") != shot["set"]:
                continue
            d = math.dist(pose["points"]["eyes"][:2], p[:2])
            if best is None or d < best[0]:
                best = (d, pose["points"]["eyes"])
        src = best[1] if best else None
    if src is None or math.dist(src[:2], p[:2]) < 1e-3:
        return 0.0
    dx, dy = src[0] - p[0], src[1] - p[1]
    # the solver puts an insert camera at (sin yaw, -cos yaw) from its target
    return round(math.degrees(math.atan2(dx, -dy)), 1)


# ---------------------------------------------------------------------- measuring attention
def _screen_box(loc, aim, lens, boxes):
    xs, ys = [], []
    for b in boxes:
        for c in b.corners():
            pr = project(loc, aim, lens, c)
            if pr is None:
                continue
            xs.append(pr[0])
            ys.append(pr[1])
    if not xs:
        return None
    x0, x1 = max(0.0, min(xs)), min(1.0, max(xs))
    y0, y1 = max(0.0, min(ys)), min(1.0, max(ys))
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def _area(box):
    return 0.0 if box is None else (box[2] - box[0]) * (box[3] - box[1])


def _things(plan, shot, t):
    """Everything that can draw the eye in the shot's set at t: (id, kind, [OBB], head OBB or None).
    A person draws the eye with the face: their salience is measured on the head, doubled."""
    from .rig import part_boxes
    out = []
    for cid, p in plan.stage.performers.items():
        pose = p.pose(t)
        if pose is None or pose.get("where") != shot["set"]:
            continue
        out.append((cid, "person", list(part_boxes(p.body, pose["mats"]).values())))
        out[-1] += (part_boxes(p.body, pose["mats"])["head"],)
    for pid, tr in plan.stage.props.items():
        if tr.where(t) == shot["set"]:
            bs = tr.obbs(t)
            if bs:
                out.append((pid, "prop", bs, None))
    return out


def _attached(plan, a, b, t):
    """a and b move as one at t (a rider and the bike, a holder and what they hold, a parcel in a basket)."""
    pr = plan.stage.props
    for x, y in ((a, b), (b, a)):
        if y in pr:
            st = pr[y].state_at(t) or {}
            if st.get("kind") in ("held", "ridden") and st.get("who") == x:
                return True
            if st.get("kind") == "on" and (st.get("to") == x or _attached(plan, st["to"], x, t)):
                return True
    return False


def measure(plan, shot):
    """Attention at the shot's key moment: where the target sits in the frame, whether it is hidden,
    and what competes with it. None when the shot has no intent."""
    it = of(shot["spec"])
    sol = shot.get("camera")
    if it is None or not sol:
        return None
    from .geom import segment_hits_obb
    from .camera import Solver
    t0, t1 = shot["t0"], shot["t1"]
    tk = t0 + (t1 - t0) * shot["cam"].get("key", 0.6)
    tk = min(max(tk, t0 + 0.02), t1 - 1.0 / 24)
    loc, aim, lens = cam_at(sol, tk)
    size = sol["size"]
    target = it["targets"][0]
    kind, ref = _kind(plan, target)
    res = dict(shot=shot["id"], target=target if not isinstance(target, list) else "point", t=round(tk, 3), problems=[],
               competes=[], lookroom=None, headroom=None)
    pt = target_point(plan, shot, target, tk, size)
    if pt is None:
        res["problems"].append(f"{target} is not on stage at {tk:.2f}s")
        res["on_target"] = False
        return res
    pr = project(loc, aim, lens, pt)
    res["screen"] = None if pr is None else (round(pr[0], 3), round(pr[1], 3))
    in_frame = pr is not None and FRAME_MARGIN < pr[0] < 1 - FRAME_MARGIN and FRAME_MARGIN < pr[1] < 1 - FRAME_MARGIN
    if not in_frame:
        res["problems"].append(f"{target} is out of frame at the key moment" + (f" (x {pr[0]:.2f}, y {pr[1]:.2f})" if pr else " (behind the lens)"))
    # hidden: every probe point of the target blocked by the set or someone else
    set_ = plan.sets[shot["set"]]
    solids = [(e, b) for e, b in Solver(plan).solids(set_) if not e.get("cut") and not e.get("see_through")]
    hide = set(sol.get("hide") or ())
    solids = [(e, b) for e, b in solids if e["name"] not in hide]
    things = _things(plan, shot, tk)
    probes = [pt]
    if kind == "person":
        pts = plan.stage.performers[ref].pose(tk)["points"]
        probes = [pts["eyes"], pts["chest"]]
    blocked_by = []
    for p in probes:
        tgt = mx.v_lerp(p, loc, 0.04)
        hit = next((e["name"] for e, b in solids if segment_hits_obb(loc, tgt, b, shrink=0.01)), None)
        if hit is None:
            for tid, tk_, bs, _h in things:
                if tid == ref or (ref and _attached(plan, tid, ref, tk)):
                    continue
                if tk_ == "prop" and kind == "point":
                    continue
                if any(segment_hits_obb(loc, tgt, b, shrink=0.01) for b in bs):
                    hit = tid
                    break
        blocked_by.append(hit)
    if in_frame and all(blocked_by):
        res["problems"].append(f"{target} is hidden behind {blocked_by[0]}")
    # composition: near a point of power (thirds, centre line)
    if in_frame and size not in ("insert", "pov"):
        d = min(math.hypot((pr[0] - x) * ASPECT, pr[1] - y) for x in POWER_X for y in POWER_Y)
        res["composition"] = round(d, 3)
        if d > POWER_DIST:
            res["problems"].append(f"{target} sits far from any composition point (x {pr[0]:.2f}, y {pr[1]:.2f})")
    # competition: something larger or faster on screen than the target, that is not the target's company
    if in_frame:
        dt = 0.1
        ta, tb = max(t0, tk - dt), min(t1 - 1e-3, tk + dt)
        ca, cb = cam_at(sol, ta), cam_at(sol, tb)
        allowed = set(x for x in it["targets"] if isinstance(x, str)) | set(it.get("with") or [])

        def eye_boxes(bs, head):
            return ([head], FACE_WEIGHT) if head is not None else (bs, 1.0)

        def screen(tid, t, cam):
            for i, k_, bs, head in _things(plan, shot, t):
                if i == tid:
                    return _screen_box(cam[0], cam[1], cam[2], eye_boxes(bs, head)[0])
            return None

        def salience(tid, bs, head):
            boxes, wgt = eye_boxes(bs, head)
            box = _screen_box(loc, aim, lens, boxes)
            a = _area(box) * wgt
            if a <= 0:
                return 0.0, 0.0, None
            ba, bb = screen(tid, ta, ca), screen(tid, tb, cb)
            if ba and bb:
                c0 = ((ba[0] + ba[2]) / 2 * ASPECT, (ba[1] + ba[3]) / 2)
                c1 = ((bb[0] + bb[2]) / 2 * ASPECT, (bb[1] + bb[3]) / 2)
                v = math.dist(c0, c1) / max(tb - ta, 1e-3)
            else:
                v = 0.0
            return a * (1 + SPEED_WEIGHT * v), v, box
        tgt = next(((bs, head) for i, k_, bs, head in things if i == ref), None)
        if tgt is not None:
            s_t, v_t, _ = salience(ref, *tgt)
        else:
            s_t, v_t = 0.002, 0.0      # a point: a small thing
        res["salience"] = round(s_t, 4)
        for tid, kind_, bs, head in things:
            if tid == ref or tid in allowed or (ref and _attached(plan, tid, ref, tk)):
                continue
            if any(_attached(plan, tid, a, tk) for a in allowed if isinstance(a, str)):
                continue
            s_o, v_o, box = salience(tid, bs, head)
            if v_o >= COMPETE_SPEED and s_o > COMPETE_RATIO * max(s_t, 1e-4):
                res["competes"].append(dict(id=tid, salience=round(s_o, 4), speed=round(v_o, 3)))
    # look room and head room for a person
    if kind == "person" and in_frame and size in LOOK_SIZES:
        pts = plan.stage.performers[ref].pose(tk)["points"]
        fd = pts["face_dir"]
        to_cam = mx.v_norm(mx.v_sub(loc, pts["eyes"]))
        ang = math.degrees(math.acos(mx.clamp(mx.v_dot(mx.v_norm((fd[0], fd[1], 0.0)), mx.v_norm((to_cam[0], to_cam[1], 0.0))), -1, 1)))
        if LOOKROOM_TURN < ang < 140:
            ahead = project(loc, aim, lens, mx.v_add(pts["eyes"], mx.v_scale(fd, 0.5)))
            if ahead is not None:
                right = ahead[0] > pr[0]
                room = (1 - pr[0]) if right else pr[0]
                res["lookroom"] = round(room, 3)
                if room < LOOKROOM_MIN:
                    res["lookroom_short"] = f"{ref} looks {'right' if right else 'left'} with {room:.0%} of the frame in front of them"
    if kind == "person" and in_frame and size in HEAD_SIZES:
        top = project(loc, aim, lens, plan.stage.performers[ref].pose(tk)["points"]["top"])
        if top is not None:
            res["headroom"] = round(1 - top[1], 3)
            if top[1] > 1.0:
                res["headroom_cut"] = f"the top of {ref}'s head is out of frame in a {size}"
    res["on_target"] = not res["problems"] and not res["competes"]
    return res


def film_summary(plan):
    """Attention over every shot that declares an intent: how many land on target, and each result."""
    rows = [m for m in (measure(plan, s) for s in plan.shots) if m is not None]
    on = sum(1 for m in rows if m["on_target"])
    return dict(shots=len(rows), on_target=on, share=round(on / len(rows), 3) if rows else None, per_shot=rows)
