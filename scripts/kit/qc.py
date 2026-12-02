"""Layout and animation QC on a compiled plan, before anything renders.

Measures the exact poses the Blender build will bake:
  collision.set     a body part penetrates solid set geometry
  collision.actor   two actors interpenetrate outside a declared contact (hug, ruffle...)
  feet.slide        a planted foot moves on the floor (in a whole-body clip, the feet its
                    "plant" channel keeps down)
  feet.sink/hover   a standing actor is below/above the floor
  creature.feet     an animal's paw that is down slides, or its paws are in or over the ground
  creature.collision an animal's body inside furniture or a person
  prop.float/sink   a prop at rest (placed, put down, stopped, landed) hangs in the air or sits
                    in the floor (a hand-over between two people is not a rest)
  continuity.place  a prop left at rest in a set has moved when that set is next on screen
                    (warning: it vanished; people jump between back-to-back scenes in one set)
  continuity.hold   a prop held at a cut is put down or gone when the next scene opens in the
                    same place straight after ("later": "why" on the scene excuses both)
  cut.direction     (warning) travel on screen flips left/right across a cut with no neutral shot
  face.hidden       the shot subject's face is outside the frame, under the caption band or blocked
  camera.inside     the lens sits inside solid geometry
  cut.axis          two actors swap screen sides across a cut in the same scene (180-degree rule)
  cut.jump          consecutive shots of the same subject at the same size and angle
  film.variety      fewer than three shot sizes in the film
  prop.grip         a holder's hand is off the prop's grip
  prop.collision    a prop inside furniture or a person, or a tool's end through a pot's wall
  prop.contact      a use misses what it is for: the spoon's bowl out of the soup, the cup's rim
                    off the mouth, the spout not over the cup, the bat off the ball at the hit
                    (kit/contact.py; the message says what to move)
  motion.pop        a limb, the head or a prop jumps between two frames far more than on the frames
                    around it (a snap, a teleport), inside one shot: smooth motion builds up
  hook.motion       (warning) nothing big moves on screen in the film's first second: no person
                    travels half their height, no prop flies, no big effect fires (quality bar
                    scene.hook)
  sync.impact       a strike out of order: the swing passes through the target before the hit,
                    the target moves before it is hit or does not react on the impact frame,
                    or the hit has no sound on that frame
Errors block rendering; warnings need a note in the review.
"""

import fnmatch
import json
import math
from pathlib import Path

from . import mathx as mx
from .camera import project, at as camera_at
from .geom import element_obb, overlap_depth, aabb_overlap, segment_hits_obb
from .rig import part_boxes
from .shotreport import _cam_at

QUALITY_BAR = Path(__file__).resolve().parents[2] / "studio/quality-bar.json"

BODY_TOL = 0.025     # metres of penetration ignored (bevels, rounding)
SLIDE_TOL = 0.022    # metres per frame for a planted foot corner
CAPTION_BAND = (0.24, 0.40)  # normalised screen y range used by captions


class Report:
    def __init__(self):
        self.issues = []

    def add(self, rule, severity, shot, t, msg, **extra):
        self.issues.append(dict(rule=rule, severity=severity, shot=shot, t=round(t, 3), msg=msg, **extra))

    def merged(self, fps=24):
        """Collapse per-frame repeats into frame ranges."""
        out = {}
        for i in self.issues:
            key = (i["rule"], i["shot"], i["msg"])
            if key in out:
                o = out[key]
                o["t1"] = max(o["t1"], i["t"])
                o["count"] += 1
                o["depth"] = max(o.get("depth", 0), i.get("depth", 0))
            else:
                out[key] = dict(i, t0=i["t"], t1=i["t"], count=1)
        res = sorted(out.values(), key=lambda x: (x["t0"], x["rule"]))
        for r in res:
            r.pop("t", None)
        return res

    @property
    def errors(self):
        return [i for i in self.merged() if i["severity"] == "error"]


def _cyl(box, other):
    """Re-orient a head box (a rounded cylinder) to face `other`, so turning the head
    does not swing phantom box corners into a partner."""
    from .rig import OBB
    z = box.axes[2]
    d = mx.v_sub(other.centre, box.centre)
    d = mx.v_sub(d, mx.v_scale(z, mx.v_dot(d, z)))
    if mx.v_len(d) < 1e-6:
        return box
    x = mx.v_norm(d)
    y = mx.v_cross(z, x)
    r = min(box.half[0], box.half[1])
    return OBB(box.name, box.centre, [x, y, z], (r, r, box.half[2]))


def _depth(a, an, b, bn):
    if an == "head":
        a = _cyl(a, b)
    if bn == "head":
        b = _cyl(b, a)
    return overlap_depth(a, b)


def _allowed(perf, t, my_part, other_cid, other_part, depth):
    for (t0, t1, mine, other, max_depth) in perf.allow:
        if not (t0 - 0.45 <= t <= t1 + 0.45):
            continue
        if not fnmatch.fnmatch(my_part, mine):
            continue
        if other == "*":
            if depth <= max_depth:
                return True
            continue
        ocid, _, opart = other.partition(":")
        if ocid == "self":
            ocid = perf.id
        if ocid != other_cid:
            continue
        if fnmatch.fnmatch(other_part, opart or "*") and depth <= max_depth:
            return True
    return False


def run(plan, step=1, window=None, shot_checks=True):
    """QC every `step`-th frame. `window=(t0, t1)` limits the frame checks to that span and
    `shot_checks=False` skips the camera/cutting checks (used by kit/repair.py to test
    candidates quickly; the layout gate always runs everything)."""
    rep = Report()
    perf = plan.stage.performers
    fps = plan.fps
    solids = {}
    for sid, s in plan.sets.items():
        lst = []
        for e in s.elements:
            if not e.get("solid"):
                continue
            b = element_obb(e, s.offset)
            if b is not None:
                lst.append((e, b, b.aabb()))
        solids[sid] = lst

    n_frames = int(plan.duration * fps)
    f0, f1 = (0, n_frames) if window is None else (max(0, int(window[0] * fps)), min(n_frames, int(window[1] * fps) + 1))
    prev_feet = {}
    prev_paws = {}
    prev_scene = None
    track = {}                     # (who, part) -> [(frame, shot, value)] for motion.pop
    for f in range(f0, f1, step):
        t = f / fps
        shot = plan.shot_at(t)
        sid = shot["set"] if shot else None
        poses = {}
        plan._rr = _reruns(plan, t)     # what is re-running already-checked history (rewinds)
        rr = plan._rr
        for cid, p in perf.items():
            pose = p.pose(t)
            if pose is None or pose.get("where") is None:
                continue
            boxes = part_boxes(p.body, pose["mats"], shrink=0.004)
            poses[cid] = (pose, boxes)
        # ---- actor vs set
        for cid, (pose, boxes) in poses.items():
            where = pose["where"]
            p = perf[cid]
            if cid in rr:
                continue
            seat = None
            if pose["sit"] > 0:
                seat = p.base(t).get("seat")
            for pname, box in boxes.items():
                bb = box.aabb()
                for e, sb, sbb in solids[where]:
                    if not aabb_overlap(bb, sbb):
                        continue
                    d = _depth(box, pname, sb, "")
                    if d <= BODY_TOL:
                        continue
                    if seat and e.get("tag") in ("seat", "bed") and d < 0.06:
                        continue
                    if _allowed(p, t, pname, "set", e["name"], d):
                        continue
                    rep.add("collision.set", "error", shot["id"] if shot else None, t,
                            f"{cid}.{pname} inside '{e['name']}'", depth=round(d, 3))
        # ---- actor vs actor
        cids = list(poses)
        for i in range(len(cids)):
            for j in range(i + 1, len(cids)):
                a, b = cids[i], cids[j]
                pa, ba = poses[a]
                pb, bb_ = poses[b]
                if pa["where"] != pb["where"] or _same_rerun(rr, a, b):
                    continue
                if mx.v_len(mx.v_sub(pa["points"]["hips"], pb["points"]["hips"])) > 3.0:
                    continue
                for na, xa in ba.items():
                    for nb, xb in bb_.items():
                        if not aabb_overlap(xa.aabb(), xb.aabb()):
                            continue
                        d = _depth(xa, na, xb, nb)
                        if d <= BODY_TOL:
                            continue
                        if _allowed(perf[a], t, na, b, nb, d) or _allowed(perf[b], t, nb, a, na, d):
                            continue
                        rep.add("collision.actor", "error", shot["id"] if shot else None, t,
                                f"{a}.{na} inside {b}.{nb}", depth=round(d, 3))
        # ---- self collision (arms through own head/torso)
        for cid, (pose, boxes) in poses.items():
            p = perf[cid]
            if cid in rr:
                continue
            for arm in ("arm_r", "arm_l"):
                for other in ("head", "torso"):
                    d = _depth(boxes[arm], arm, boxes[other], other)
                    if d > 0.2 and not _allowed(p, t, arm, cid, other, d):
                        rep.add("collision.self", "warn", shot["id"] if shot else None, t, f"{cid}.{arm} inside own {other}", depth=round(d, 3))
        # ---- feet
        scene_now = shot["scene"] if shot else None
        if scene_now != prev_scene:
            prev_feet.clear()      # a new scene re-places everyone; a cut between scenes is not a slide
            prev_scene = scene_now
        for cid, (pose, boxes) in poses.items():
            if pose["sit"] > 0 or pose["posture"] == "crouch":
                prev_feet.pop(cid, None)
                continue
            floor = perf[cid].base(t)["floor"]
            low = min(boxes["leg_r"].lowest(), boxes["leg_l"].lowest())
            if low < floor - 0.03 and cid not in rr:
                rep.add("feet.sink", "error", shot["id"] if shot else None, t, f"{cid} feet {floor - low:.2f} m under the floor")
            if low > floor + 0.04 and all(pose["feet_planted"].values()):
                rep.add("feet.hover", "warn", shot["id"] if shot else None, t, f"{cid} hovering {low - floor:.2f} m")
            corners = {side: pose["points"]["foot_" + side] for side in ("r", "l")}
            if cid in prev_feet and step == 1 and _steady(perf[cid], t, fps):
                pf, pplant = prev_feet[cid]
                for side in ("r", "l"):
                    if pose["feet_planted"].get(side) and pplant.get(side):
                        dxy = math.hypot(corners[side][0] - pf[side][0], corners[side][1] - pf[side][1])
                        if SLIDE_TOL < dxy < 1.0 and pose["points"]["foot_" + side][2] < floor + 0.05:
                            rep.add("feet.slide", "error", shot["id"] if shot else None, t, f"{cid} {side} foot slides", depth=round(dxy, 3))
            prev_feet[cid] = (corners, dict(pose["feet_planted"]))

        # ---- what motion.pop compares frame to frame
        if step == 1:
            for cid, (pose, _) in poses.items():
                m = pose["mats"]
                # a rewound step (time running backwards, or jumping back) is never compared
                sh_id = (shot["id"] if shot else None) if _steady(perf[cid], t, fps) else ("~rewind", f)
                for part, axis in POP_PARTS:
                    track.setdefault((cid, part), []).append((f, sh_id, mx.rotate(m[part], axis)))
                track.setdefault((cid, "root"), []).append((f, sh_id, tuple(pose["root"])))
            for pid, tr in plan.stage.props.items():
                x = tr.xf(t)
                if x is not None:
                    sh_id = (shot["id"] if shot else None) if _steady(tr, t, fps) else ("~rewind", f)
                    track.setdefault((pid, "prop"), []).append((f, sh_id, x[1]))

        # ---- props: hands on the grips, nothing through people or furniture
        _prop_checks(plan, rep, t, shot, poses, solids)
        _prop_pair_checks(plan, rep, t, shot)
        _contact_checks(plan, rep, t, shot, poses)
        _face_cover_checks(plan, rep, t, shot, poses)
        _face_gap_checks(plan, rep, t, shot, poses)
        _camera_inside_check(rep, t, shot, solids)
        if step == 1:
            _creature_checks(plan, rep, t, shot, prev_paws, solids)

    if step == 1:
        _pop_checks(plan, rep, track)
    if window is None:
        _impact_checks(plan, rep)
        _choreo_checks(plan, rep)
        _rest_checks(plan, rep)
        _continuity_checks(plan, rep)
    if shot_checks:
        _shot_checks(plan, rep)
        _direction_checks(plan, rep)
        _attention_checks(plan, rep)
        hook_check(plan, rep)
    return rep


def hook_bar(path=QUALITY_BAR):
    return json.loads(Path(path).read_text())["scene"]["hook"]


def hook_motion(plan, hb=None):
    """What moves on screen in the first hb["window_s"] seconds, measured on the plan.
    Returns dict(people={cid: travel in body heights}, props={pid: metres}, fx=[kinds], ok=bool):
    travel is the largest distance from where the person (or prop) first appears, counted only
    on frames where it is inside the camera's frame."""
    hb = hb or hook_bar()
    win, fps = hb["window_s"], plan.fps
    people, props = {}, {}
    start, pstart = {}, {}
    for f in range(0, int(win * fps) + 1):
        t = f / fps
        shot = plan.shot_at(t)
        cam = shot.get("camera") if shot else None
        if not cam:
            continue
        loc, aim, lens = _cam_at(cam, t, shot["t0"], shot["t1"])

        def on_screen(pt):
            pr = project(loc, aim, lens, pt)
            return pr is not None and 0 <= pr[0] <= 1 and 0 <= pr[1] <= 1

        for cid, p in plan.stage.performers.items():
            pose = p.pose(t)
            if pose is None or pose.get("where") != shot["set"]:
                continue
            pts = pose["points"]
            hips = pts["hips"]
            if cid not in start:
                start[cid] = (hips, max(0.5, pts["top"][2] - min(pts["foot_l"][2], pts["foot_r"][2])))
            if on_screen(hips) or on_screen(pts["head"]):
                d = mx.v_len(mx.v_sub(hips, start[cid][0])) / start[cid][1]
                people[cid] = max(people.get(cid, 0.0), d)
        for pid, tr in plan.stage.props.items():
            x = tr.xf(t)
            if x is None:
                continue
            o = tuple(x[1])
            pstart.setdefault(pid, o)
            if on_screen(o):
                props[pid] = max(props.get(pid, 0.0), mx.v_len(mx.v_sub(o, pstart[pid])))
    fx = sorted({e["kind"] for e in plan.fx if e["t"] < win and e["kind"] in hb["big_fx"]})
    ok = (any(v >= hb["min_travel_body"] for v in people.values())
          or any(v >= hb["min_prop_travel_m"] for v in props.values()) or bool(fx))
    return dict(people={k: round(v, 2) for k, v in people.items()}, props={k: round(v, 2) for k, v in props.items()},
                fx=fx, ok=ok)


def hook_check(plan, rep, hb=None):
    hb = hb or hook_bar()
    m = hook_motion(plan, hb)
    if m["ok"] or not plan.shots:
        return
    most = sorted(m["people"].items(), key=lambda kv: -kv[1])[:2]
    seen = ", ".join(f"{c} travels {v} of their height" for c, v in most) or "nobody on screen moves"
    if m["props"]:
        pid, v = max(m["props"].items(), key=lambda kv: kv[1])
        seen += f", {pid} moves {v} m"
    rep.add("hook.motion", "warn", plan.shots[0]["id"], 0.0,
            f"nothing big moves on screen in the first {hb['window_s']} s ({seen}); a face change or a camera push "
            f"on a still person reads as a still photo to a scrolling viewer. Start mid-action: someone runs, falls "
            f"or is launched {hb['min_travel_body']} of their height, a prop flies {hb['min_prop_travel_m']} m, or "
            f"a big effect fires (quality bar scene.hook.big_fx)")


PROP_TOL = 0.025       # metres a prop may sink into furniture or a person
PROP_HOLDER_TOL = 0.05  # into the holder's own torso (a carried pot rests against the belly)


def _prop_checks(plan, rep, t, shot, poses, solids):
    from . import handling as H
    sid = shot["id"] if shot else None
    for pid, tr in plan.stage.props.items():
        where = tr.where(t)
        if where is None:
            continue
        box = tr.obb(t)
        if box is None:
            continue
        st = tr.state_at(t)
        holder = st["who"] if st and st["kind"] == "held" else None
        rr = getattr(plan, "_rr", {})
        if pid in rr and (holder is None or _same_rerun(rr, pid, holder)):
            # re-running history (a rewind): checked when it first happened, except against
            # whoever is not re-running it (a being outside time, the one who remembers)
            for box in tr.obbs(t):
                _prop_box_checks(plan, rep, t, shot["id"] if shot else None, pid, tr, box, holder, where,
                                 {c: v for c, v in poses.items() if not _same_rerun(rr, pid, c)}, {})
            continue
        # hands on the grips once the hold has settled
        if holder and holder in poses and tr.hold != "tool" and tr.settled(t):
            pose, _ = poses[holder]
            grips = tr.grip_world(t)
            hands = st.get("hands", "two")
            sides = ("r", "l") if hands == "two" and len(grips) == 2 else ((hands if hands in ("r", "l") else "r"),)
            fists = [H.fist_world(plan.stage.performers[holder], pose["mats"], sd) for sd in sides]
            if len(fists) == 2:
                miss = max(min(mx.v_len(mx.v_sub(f, g)) for g in grips) for f in fists)
                miss -= H.FIST_IN * plan.stage.performers[holder].body.s
            else:
                miss = mx.v_len(mx.v_sub(fists[0], grips[0]))
            if miss > H.GRIP_TOL:
                rep.add("prop.grip", "error", sid, t, f"{holder}'s hand is {miss:.2f} m off {pid}'s grip (out of reach: move closer or change the spot)",
                        depth=round(miss, 3))
        for box in tr.obbs(t):
            _prop_box_checks(plan, rep, t, sid, pid, tr, box, holder, where, poses, solids)


def _prop_box_checks(plan, rep, t, sid, pid, tr, box, holder, where, poses, solids):
    bb = box.aabb()
    # an animal's body is held to the same rule as a prop's, under its own name
    rule, what = ("creature.collision", "animal") if tr.creature is not None else ("prop.collision", "prop")
    # furniture (a prop resting on a top touches it: that is depth ~0, inside the tolerance)
    for e, sb, sbb in solids.get(where, []):
        if not aabb_overlap(bb, sbb):
            continue
        d = overlap_depth(box, sb)
        if d > PROP_TOL:
            rep.add(rule, "error", sid, t, f"{what} {pid} inside '{e['name']}'", depth=round(d, 3))
    # people
    for cid, (pose, boxes) in poses.items():
        if pose["where"] != where:
            continue
        for pname, pb in boxes.items():
            if not aabb_overlap(bb, pb.aabb()):
                continue
            d = overlap_depth(box, pb)
            if d <= PROP_TOL:
                continue
            if cid == holder and pname.startswith("arm_"):
                continue
            if _riding(plan.stage.performers[cid], pid, t):
                continue
            if cid == holder and d <= PROP_HOLDER_TOL:
                continue
            if pname.startswith("arm_") and _handling(plan.stage.performers[cid], pid, t):
                continue
            if _knocking(plan, pid, cid, t, d):
                continue
            if pname.startswith("arm_") and any(c["prop"] == pid and c.get("who") == cid and 0.0 <= t - c["t_release"] <= 0.2
                                                for c in getattr(plan, "catches", ())):
                continue        # leaving the thrower's hand: the fist opens round it for a few frames
            rep.add(rule, "error", sid, t, f"{what} {pid} inside {cid}.{pname}", depth=round(d, 3))


def _camera_inside_check(rep, t, shot, solids):
    """The lens inside a solid (a tracking camera through a wall corner: a black frame). Walls the
    shot hides on purpose (wild walls) and cut-away geometry do not count."""
    cam = (shot or {}).get("camera")
    if not cam:
        return
    from .geom import point_in_obb
    loc = camera_at(cam, t)[0]
    hidden = set(cam.get("hide") or [])
    for e, b, bb in solids.get(shot["set"], ()):
        if e.get("cut") or e["name"] in hidden or e["name"].split(".", 1)[0] in hidden:
            continue
        if bb[0][0] <= loc[0] <= bb[1][0] and bb[0][1] <= loc[1] <= bb[1][1] and bb[0][2] <= loc[2] <= bb[1][2] \
                and point_in_obb(loc, b, 0.0):
            rep.add("camera.inside", "error", shot["id"], t, f"the camera is inside '{e['name']}'")
            return


FACE_CLOSE = ("ecu", "cu", "mcu", "ms", "two", "ots")
MOUTH_USES = ("drink", "eat")


def _extras(plan):
    """Background life (kit/dressing.py add_life): extras the story never cuts on. Their faces
    and screen sides are not the audience's to track, so face and axis rules skip them."""
    return {cid for cid, c in (getattr(plan, "sp", None) or {}).get("cast", {}).items() if isinstance(c, dict) and c.get("extra")}


def _face_cover_checks(plan, rep, t, shot, poses):
    """A prop between the lens and a face: the old woman's letter held up over her eyes. The
    camera solver ignores what a subject holds (a cup at the lips is part of the shot), so this
    is where a held prop that hides its own holder's face is caught. Drinking and eating, and
    the second either side of them, are allowed."""
    cam = (shot or {}).get("camera")
    if not cam or cam["size"] in ("insert", "pov"):
        return
    loc, aim, lens = camera_at(cam, t)
    props = [(pid, tr) for pid, tr in plan.stage.props.items() if tr.where(t) == shot["set"]]
    if not props:
        return
    extras = _extras(plan) - set(cam["subjects"])
    for cid, (pose, _) in poses.items():
        if pose["where"] != shot["set"] or cid in extras:
            continue
        eyes = pose["points"]["eyes"]
        pr = project(loc, aim, lens, eyes)
        if pr is None or not (0.0 <= pr[0] <= 1.0 and 0.0 <= pr[1] <= 1.0):
            continue
        tgt = mx.v_lerp(eyes, loc, 0.06)
        for pid, tr in props:
            st = tr.state_at(t)
            if pid in getattr(plan, "_rr", {}) and tr.holder(t) in getattr(plan, "_rr", {}):
                continue        # re-running a hold already checked (a rewind)
            if st and st["kind"] == "path":
                continue        # a thrown or darting prop crossing a face is action, not a hold
            if any(c["prop"] == pid and c["what"] in MOUTH_USES and c["t0"] - 1.0 <= t <= c["t1"] + 1.0
                   for c in getattr(plan, "contacts", ())):
                continue
            if not any(segment_hits_obb(loc, tgt, b, shrink=0.01) for b in tr.obbs(t)):
                continue
            held = tr.holder(t) == cid
            subject = cid in cam["subjects"]
            sev = "error" if subject and cam["size"] in FACE_CLOSE else "warn"
            fix = (f"hold it lower (spot 'chest' or 'carry'), or turn the camera (side)" if held
                   else "move the prop or the actor, or turn the camera (side)")
            rep.add("prop.face", sev, shot["id"], t, f"prop {pid} hides {cid}'s eyes from the camera: {fix}")
            break


def _prop_pair_checks(plan, rep, t, shot):
    """Props never pass through each other, except what rides in or on another prop, a tool
    in the pot it stirs (its contact), and a bicycle with what its rider carries."""
    sid = shot["id"] if shot else None
    live = []
    for pid, tr in plan.stage.props.items():
        w = tr.where(t)
        if w is None:
            continue
        bx = tr.obbs(t)
        if bx:
            live.append((pid, tr, w, bx))
    for i in range(len(live)):
        for j in range(i + 1, len(live)):
            a, ta, wa, ba = live[i]
            b, tb, wb, bb = live[j]
            if wa != wb or _props_linked(plan, ta, tb, t) or _same_rerun(getattr(plan, "_rr", {}), a, b):
                continue
            d = 0.0
            for x in ba:
                xa = x.aabb()
                for y in bb:
                    if aabb_overlap(xa, y.aabb()):
                        d = max(d, overlap_depth(x, y))
            if d > PROP_TOL and (_contains(ba, bb) or _contains(bb, ba)):
                continue        # wholly inside the other: a card hidden in its parcel
            if d > PROP_TOL:
                rep.add("prop.collision", "error", sid, t, f"prop {a} inside prop {b}", depth=round(d, 3))


def _contains(outer, inner):
    """Every corner of `inner` inside one of the `outer` boxes."""
    from .geom import point_in_obb
    return all(any(point_in_obb(c, o, 0.0) for o in outer) for b in inner for c in b.corners())


FACE_GAP = 0.10     # metres a held prop keeps from its holder's face (outside drinking/eating/a call)


def _face_gap_checks(plan, rep, t, shot, poses):
    """A letter read 4 cm from the eyes is "in her face" even when nothing intersects."""
    from .rig import OBB
    sid = shot["id"] if shot else None
    for pid, tr in plan.stage.props.items():
        st = tr.state_at(t)
        if not st or st["kind"] != "held" or tr.hold == "tool" or st.get("spot") in ("ear", "mouth") or st.get("dir"):
            continue
        who = st["who"]
        if who not in poses or not tr.settled(t) or who in getattr(plan, "_rr", {}):
            continue
        if any(c["prop"] == pid and c["what"] in MOUTH_USES and c["t0"] - 1.0 <= t <= c["t1"] + 1.0
               for c in getattr(plan, "contacts", ())):
            continue
        head = poses[who][1]["head"]
        g = FACE_GAP * plan.stage.performers[who].body.k
        # the zone in front of the eyes: the head's upper part pushed forward by the gap (a pot
        # hugged under the chin is a hold, a letter over the eyes is not)
        fd = poses[who][0]["points"]["face_dir"]
        i = max(range(3), key=lambda k: abs(mx.v_dot(head.axes[k], fd)))
        up = max(range(3), key=lambda k: abs(head.axes[k][2]))
        half = list(head.half)
        half[i] += g / 2
        half[up] *= 0.6
        c = mx.v_add(head.centre, mx.v_scale(fd, g / 2))
        c = mx.v_add(c, mx.v_scale(head.axes[up], (1 if head.axes[up][2] > 0 else -1) * head.half[up] * 0.4))
        big = OBB(head.name, c, head.axes, tuple(half))
        d = max((overlap_depth(b, big) for b in tr.obbs(t)), default=0.0)
        if d > 0.01:
            rep.add("prop.face", "error", sid, t, f"{who} holds {pid} over their eyes, closer than {g:.2f} m "
                    f"(spot '{st.get('spot', 'carry')}'): hold it lower or further out", depth=round(d, 3))


def _props_linked(plan, ta, tb, t):
    for x, y in ((ta, tb), (tb, ta)):
        st = x.state_at(t)
        if st and st["kind"] == "on" and st.get("to") == y.id:
            return True
        if st and st["kind"] == "held" and y.holder(t) == st["who"]:
            return True             # two props in the same hands (a cup on its saucer)
        if st and st["kind"] == "path" and t - st["t0"] < 0.35:
            prev = x.state_at(st["t0"] - 0.01)
            if prev and prev["kind"] == "on" and prev.get("to") == y.id:
                return True         # launched out of it (the parcel flung from the basket)
        if st and st["kind"] == "path" and st["t1"] - t < 0.35:
            nxt = x.state_at(st["t1"] + 0.01)
            if nxt and nxt["kind"] == "on" and nxt.get("to") == y.id:
                return True         # landing in it: collision boxes are solid, a truck's bin is not
        if st and st["kind"] == "held":
            # taken out of the other (a card lifted out of its parcel) in the second after the pick-up
            ts = max((t0 for (t0, _, s_) in x.segs if t0 <= t and s_ is st), default=None)
            if ts is not None and t - ts < 1.2:
                prev = x.state_at(ts - 0.02)
                if prev and prev["kind"] == "on" and prev.get("to") == y.id:
                    return True
                before = x.obbs(ts - 0.02)
                if before and _contains(y.obbs(ts - 0.02), before):
                    return True
    for c in getattr(plan, "contacts", ()):
        if {c.get("prop"), c.get("target") if isinstance(c.get("target"), str) else None} == {ta.id, tb.id}:
            return True
    return False


def _riding(perf, pid, t):
    """A rider and their bicycle overlap by design (legs round the frame, hands on the bars),
    also while getting on and off it."""
    bs = perf.base(t)
    seat = (bs or {}).get("seat") or {}
    return seat.get("kind") == "ride" and seat.get("bike") == pid


def _contact_checks(plan, rep, t, shot, poses):
    from . import contact as C
    sid = shot["id"] if shot else None
    rr = getattr(plan, "_rr", {})
    for c in getattr(plan, "contacts", ()):
        if not (c["t0"] <= t <= c["t1"]) or c["who"] in rr:
            continue
        miss = C.measure(plan, c, t, poses)
        if miss is None or miss <= C.TOL:
            continue
        msg = f"{C.describe(c)}; it misses by {miss:.2f} m"
        if c.get("hint"):
            msg += f": {c['hint']}"
        rep.add("prop.contact", "error", c.get("shot", sid), t, msg, depth=round(miss, 3))
    props = plan.stage.props
    # a held tool never goes through the floor (a bat into the grass, a sword into the ground)
    for tr in props.values():
        who = tr.holder(t)
        if tr.hold != "tool" or who is None or who not in poses:
            continue
        floor = plan.stage.performers[who].base(t)["floor"]
        for name in tr.meta.get("points", {}):
            z = tr.point(name, t)[2]
            if z < floor - PROP_TOL:
                rep.add("prop.collision", "error", sid, t, f"{tr.id}.{name} {floor - z:.2f} m into the floor", depth=round(floor - z, 3))
    # a tool's working end never passes through a pot's wall or floor (going in, coming out)
    boxes = [b for b in props.values() if C.hollow(b) is not None and b.xf(t) is not None]
    if not boxes:
        return
    for tr in props.values():
        if tr.hold != "tool" or tr.holder(t) is None:
            continue
        for name in tr.meta.get("points", {}):
            p = tr.point(name, t)
            for b in boxes:
                if b.where(t) != tr.where(t):
                    continue
                d = C.wall_depth(b, p, t)
                if d > PROP_TOL:
                    rep.add("prop.collision", "error", sid, t, f"{tr.id}.{name} through the wall of {b.id}", depth=round(d, 3))


# a limb's direction (its own -Z), the face's direction, the torso's forward
POP_PARTS = (("arm_r", (0.0, 0.0, -1.0)), ("arm_l", (0.0, 0.0, -1.0)), ("leg_r", (0.0, 0.0, -1.0)), ("leg_l", (0.0, 0.0, -1.0)),
             ("neck", (0.0, -1.0, 0.0)), ("pelvis", (0.0, -1.0, 0.0)))
POP_DEG = 25.0       # a limb turning more than this in one frame...
POP_M = 0.12         # ...or a body or prop moving more than this in one frame...
POP_RATIO = 3.0      # ...and more than 3x as far as on the frames either side, is a pop (not a fast move)


def _reruns(plan, t):
    """{id: world time} of every performer and prop whose world clock is not film time at t: it is
    showing history again (a rewind playing backwards, or the world re-running its past)."""
    out = {}
    for x in list(plan.stage.performers.values()) + list(plan.stage.props.values()):
        c = getattr(x, "clock", None)
        if c:
            w = c(t)
            if abs(w - t) > 1e-6:
                out[x.id] = w
    return out


def _same_rerun(rr, a, b):
    """Both show the same moment of history again: they met then, and were checked then."""
    return a in rr and b in rr and abs(rr[a] - rr[b]) < 1e-6


def _steady(x, t, fps):
    """Its world clock ran forward one frame from t - 1/fps to t (no rewind between: kit/choreo.Clock)."""
    c = getattr(x, "clock", None)
    if not c:
        return True
    return abs((c(t) - c(t - 1.0 / fps)) - 1.0 / fps) < 1e-4


def _pop_checks(plan, rep, track):
    """Smoothness: a frame where something jumps. Fast motion is allowed (a swing builds over
    frames); a step that is both large and far bigger than its neighbours is a snap or a
    teleport. Compared only inside one shot and across consecutive frames."""
    set_of = {s["id"]: s.get("set") for s in plan.shots}
    for (who, part), seq in track.items():
        steps, across = [], []    # across: a step over a cut inside one set (a neighbour, never a pop itself)
        for (fa, sa, va), (fb, sb, vb) in zip(seq, seq[1:]):
            if fb != fa + 1 or (sa != sb and set_of.get(sa) != set_of.get(sb)):
                steps.append(None)
                across.append(False)
                continue
            if part in ("root", "prop"):
                steps.append((fb, sb, math.dist(va, vb)))
            else:
                c = max(-1.0, min(1.0, mx.v_dot(va, vb)))
                steps.append((fb, sb, math.degrees(math.acos(c))))
            across.append(sa != sb)
        big = POP_M if part in ("root", "prop") else POP_DEG
        # a struck thing may go from still to fast on the impact frame: that is the hit
        hits = [im["t"] for im in getattr(plan, "impacts", ()) if im["target"].split(".", 1)[0] == who]
        # ...and so may a prop a body knocks over, or one leaving a thrower's hand
        hits += [k["t"] for k in getattr(plan, "knocks", ()) if k["prop"] == who]
        hits += [c["t_release"] for c in getattr(plan, "catches", ()) if c["prop"] == who]
        for i, st in enumerate(steps):
            if st is None or across[i] or st[2] <= big:
                continue
            if any(-0.5 <= st[0] - th * plan.fps <= 2.5 for th in hits):
                continue
            before = steps[i - 1] if i > 0 else None
            after = steps[i + 1] if i + 1 < len(steps) else None
            nb = [x[2] for x in (before, after) if x is not None]
            if len(nb) == 1:
                # one side ends (a scene cut, the end of the checked window): a fast swing still has
                # a big step two frames along the side that goes on
                far = (steps[i - 2] if i > 1 and before is not None else None) if after is None else \
                      (steps[i + 2] if i + 2 < len(steps) else None)
                if far is not None:
                    nb.append(far[2])
            if not nb or st[2] > POP_RATIO * max(nb):
                what = f"{who}.{part}" if part != "prop" else who
                unit = "m" if part in ("root", "prop") else "deg"
                t = st[0] / plan.fps
                snap = _authored_snap(plan, who, t) if part != "prop" else None
                if part != "prop" and _placed(plan, who, t):
                    continue        # "do": "place": an authored appearance, not a glitch
                if snap:
                    rep.add("motion.pop", "warn", st[1], t, f"{what} snaps {st[2]:.1f} {unit} in one frame on purpose ({snap}): "
                            f"say in the picture review that the snap is meant")
                else:
                    why = ""
                    if part.startswith("leg_"):
                        root = {f: v for f, _, v in track.get((who, "root"), [])}
                        if st[0] in root and st[0] - 1 in root:
                            v = math.dist(root[st[0]], root[st[0] - 1]) * plan.fps
                            b = plan.stage.performers[who].base(t)
                            if v > 1.8 and b and not b.get("run"):
                                why = f": the walk is {v:.1f} m/s, too fast for walking legs; make it \"run\": true or give it a longer \"dur\""
                    rep.add("motion.pop", "error", st[1], t,
                            f"{what} jumps {st[2]:.2f} {unit} in one frame (neighbours {max(nb) if nb else 0:.2f}): a snap, not motion" + why)


def _placed(plan, who, t):
    perf = plan.stage.performers.get(who)
    return perf is not None and any(sg.kind == "place" and abs(sg.t0 - t) <= 1.5 / plan.fps for sg in perf.segments)


def _authored_snap(plan, who, t):
    """The gesture that starts or ends instantly (a blend under two frames) at t, if any: a
    flinch or a jolt the screenplay asked for, not a glitch."""
    from .acting import GESTURES
    perf = plan.stage.performers.get(who)
    if perf is None:
        return None
    lim = 2.0 / plan.fps
    for (g0, g1, name, gp) in perf.gestures:
        g = GESTURES.get(name)
        bi = gp.get("blend_in", g.blend_in if g else 0.3)
        bo = gp.get("blend_out", g.blend_out if g else 0.3)
        if bi < lim and -lim <= t - g0 <= lim:
            return f"'{name}' blends in over {bi:.2f} s"
        if bo < lim and -lim <= t - g1 <= lim + bo:
            return f"'{name}' blends out over {bo:.2f} s"
    return None


def _impact_checks(plan, rep):
    """Every strike in order: nothing touches the target before the impact frame, the target
    stays still until it is hit and reacts on that frame, and the hit is heard on that frame."""
    from . import contact as C
    fps = plan.fps
    dt = 1.0 / fps
    perf = plan.stage.performers
    props = plan.stage.props
    for im in getattr(plan, "impacts", ()):
        sid, th = im["shot"], im["t"]
        c = dict(kind="hit", who=im["who"], hand=im["hand"], prop=im["tool"], point=im["work"], target=im["target"], r=im["r"])
        # 1. the swing comes in clean: no frame before the hit already inside the target
        f = int(round(im["t_ready"] * fps))
        while f / fps < th - dt / 2:
            t = f / fps
            w, q = C.work_point(plan, c, t), C.target_point(plan, im["target"], t)
            if w is not None and q is not None and math.dist(w, q) < im["r"] - 0.015:
                rep.add("sync.impact", "error", sid, t, f"{im['who']}'s strike reaches {im['target']} {th - t:.2f} s before the hit "
                        f"(it passes through it on the way in): change the swing plane or the arc")
                break
            f += 1
        # 2. the target is still until the impact frame, then reacts on it
        head = im["target"].split(".", 1)[0]
        if head in props:
            tr = props[head]
            a, b = tr.xf(th - 0.3), tr.xf(th - dt)
            if a and b and (math.dist(a[1], b[1]) > 0.002 or _turned(a[0], b[0]) > 0.5):
                rep.add("sync.impact", "error", sid, th - dt, f"{head} moves before it is hit")
            later = tr.xf(th + 3 * dt)
            if later and b and math.dist(later[1], b[1]) < 0.005 and _turned(later[0], b[0]) < 1.0:
                rep.add("sync.impact", "error", sid, th, f"{head} does not react to the hit")
        elif head in perf:
            if not any(abs(g0 - th) <= dt * 1.01 for (g0, _, _, _) in perf[head].gestures):
                rep.add("sync.impact", "error", sid, th, f"{head} is hit but nothing starts on the impact frame (a flinch, a stagger)")
        # 3. heard on that frame
        if not any(k.startswith("hit") and abs(et - th) <= dt * 1.01 for (et, k, _) in perf[im["who"]].events):
            rep.add("sync.impact", "error", sid, th, "the hit has no sound on the impact frame")


KNOCK_DEPTH = 0.08      # metres a body may press into a prop it knocks over, just after the hit
KNOCK_SPAN = 0.3        # seconds after the hit it may (the prop is getting out of the way)


def _knocking(plan, pid, cid, t, d):
    return any(k["prop"] == pid and k["by"] == cid and k["t"] - 1.01 / plan.fps <= t <= k["t"] + KNOCK_SPAN and d <= KNOCK_DEPTH
               for k in getattr(plan, "knocks", ()))


def _choreo_checks(plan, rep):
    """Knocks, throws and reactions in order (sync.impact): a knocked prop is still until the body
    reaches it and moves on that frame; a thrown prop leaves the hand on the release frame and is
    in the catcher's hands on the catch frame; nobody reacts before what they react to."""
    from . import handling as H
    fps = plan.fps
    dt = 1.0 / fps
    props, perf = plan.stage.props, plan.stage.performers
    for k in getattr(plan, "knocks", ()):
        tr, th, sid = props[k["prop"]], k["t"], k["shot"]
        a, b = tr.xf(th - 0.3), tr.xf(th - dt)
        if a and b and (math.dist(a[1], b[1]) > 0.002 or _turned(a[0], b[0]) > 0.5):
            rep.add("sync.impact", "error", sid, th - dt, f"{k['prop']} moves before {k['by']} knocks it")
        later = tr.xf(th + 2 * dt)
        if later and b and math.dist(later[1], b[1]) < 0.003 and _turned(later[0], b[0]) < 0.8:
            rep.add("sync.impact", "error", sid, th, f"{k['prop']} does not move when {k['by']} knocks it")
        if k["by"] in perf:
            from .rig import part_boxes
            po = perf[k["by"]].pose(th)
            if po:
                boxes = part_boxes(perf[k["by"]].body, po["mats"])
                gap = min((_box_gap(pb, ob) for pb in boxes.values() for ob in tr.obbs(th - dt, shrink=0.0)), default=0.0)
                if gap > 0.12:
                    rep.add("sync.impact", "error", sid, th, f"{k['prop']} is knocked while {k['by']} is still {gap:.2f} m away")
    for c in getattr(plan, "catches", ()):
        tr, sid = props[c["prop"]], c["shot"]
        thrower = perf[c["who"]]
        tr_rel = c["t_release"]
        po = thrower.pose(tr_rel - dt)
        x = tr.xf(tr_rel - dt)
        if po and x:
            f = H.fist_world(thrower, po["mats"], "r")
            g = tr.grip_world(tr_rel - dt)
            miss = math.dist(f, g[0]) if g else 0.0
            if miss > H.GRIP_TOL + 0.02:
                rep.add("sync.impact", "error", sid, tr_rel, f"{c['prop']} is {miss:.2f} m from {c['who']}'s hand before the release")
        if c.get("catcher"):
            q = perf[c["catcher"]]
            tc = c["t"] + 0.15
            po = q.pose(tc)
            g = tr.grip_world(tc)
            if po and g:
                st = tr.state_at(tc)
                sides = ("r", "l") if st.get("hands") == "two" and len(g) == 2 else ("r",)
                miss = max(min(math.dist(H.fist_world(q, po["mats"], s_), gg) for gg in g) for s_ in sides)
                if len(sides) == 2:
                    miss -= H.FIST_IN * q.body.s
                if miss > H.GRIP_TOL + 0.02:
                    rep.add("sync.impact", "error", sid, c["t"], f"{c['catcher']} misses {c['prop']}: hands {miss:.2f} m off it at the catch")
    for r in getattr(plan, "reactions", ()):
        if r["t"] < r["cue_t"] - 1e-6:
            rep.add("sync.impact", "error", r["shot"], r["t"], f"{r['who']} reacts {r['cue_t'] - r['t']:.2f} s before what they react to")


def _box_gap(a, b):
    """Distance between two OBBs' surfaces, roughly (0 when they touch): centre distance less
    the half extents along the line between them."""
    d = mx.v_sub(b.centre, a.centre)
    n = mx.v_len(d)
    if n < 1e-9:
        return 0.0
    u = mx.v_scale(d, 1.0 / n)
    ra = sum(abs(mx.v_dot(u, ax)) * h for ax, h in zip(a.axes, a.half))
    rb = sum(abs(mx.v_dot(u, ax)) * h for ax, h in zip(b.axes, b.half))
    return max(0.0, n - ra - rb)


def _turned(ra, rb):
    """Degrees between two rotation matrices."""
    tr = sum(ra[i][j] * rb[i][j] for i in range(3) for j in range(3))
    return math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2))))


def _handling(perf, pid, t):
    """True while this performer's hands are reaching for or holding the prop."""
    for (g0, g1, name, gp) in perf.gestures:
        # holding it, or any gesture that names it (stirring the pot, knocking on the box)
        if gp.get("prop") == pid and g0 - 0.1 <= t <= g1 + 0.5:
            return True
    return False


def _shot_checks(plan, rep):
    perf = plan.stage.performers
    sizes = set()
    prev = None
    extras = _extras(plan)
    for shot in plan.shots:
        cam = shot.get("camera")
        if not cam:
            continue
        sizes.add(cam["size"])
        for msg in cam.get("report", []):
            close = cam["size"] in ("ecu", "cu", "mcu", "ms", "ots")
            sev = "error" if (("blocks" in msg or "out of frame" in msg) and close) or "inside" in msg else "warn"
            rep.add("camera.solve", sev, shot["id"], shot["t0"], msg)
        # Caption band check for close shots: the mouth should sit above the captions.
        if cam["size"] in ("cu", "ecu", "mcu"):
            t = (shot["t0"] + shot["t1"]) / 2
            fr = (t,) + camera_at(cam, t)
            for sid in cam["subjects"][:1]:
                pts = perf[sid].pose(t)["points"]
                pr = project(fr[1], fr[2], fr[3], pts["eyes"])
                if pr and pr[1] < CAPTION_BAND[1] + 0.08:
                    rep.add("face.caption", "warn", shot["id"], t, f"{sid}'s eyes at y={pr[1]:.2f} sit near the caption band")
        # 180-degree rule across cuts in the same scene
        if prev and prev["scene"] == shot["scene"]:
            pc, cc = prev["camera"], cam
            common = [c for c in perf if perf[c].where(shot["t0"]) == shot["set"] and c not in extras]
            order_prev = _screen_order(plan, prev, pc, common, prev["t1"] - 0.02)
            order_cur = _screen_order(plan, shot, cc, common, shot["t0"] + 0.02)
            both = [c for c in order_prev if c in order_cur]
            if len(both) >= 2:
                a, b = both[0], both[1]
                if (order_prev[a] < order_prev[b]) != (order_cur[a] < order_cur[b]):
                    if abs(order_prev[a] - order_prev[b]) > 0.08 and abs(order_cur[a] - order_cur[b]) > 0.08:
                        rep.add("cut.axis", "warn", shot["id"], shot["t0"], f"{a} and {b} swap screen sides across the cut from {prev['id']}")
            if pc["size"] == cc["size"] and pc["subjects"][:1] == cc["subjects"][:1] and abs(pc["side"] - cc["side"]) < 20:
                rep.add("cut.jump", "warn", shot["id"], shot["t0"], f"same size and angle as {prev['id']} on {cc['subjects'][:1]}")
        prev = shot
    if len(sizes) < 3:
        rep.add("film.variety", "error", None, 0, f"only {len(sizes)} shot sizes")


def _screen_order(plan, shot, cam, cids, t):
    fr = (t,) + camera_at(cam, t)
    out = {}
    for c in cids:
        pose = plan.stage.performers[c].pose(t)
        if pose is None:
            continue
        pr = project(fr[1], fr[2], fr[3], pose["points"]["eyes"])
        if pr and 0 <= pr[0] <= 1 and 0 <= pr[1] <= 1:
            out[c] = pr[0]
    return out


# ---------------------------------------------------------------------- animals (kit/creature.py)
PAW_SLIDE = 0.015    # metres per frame (at scale 1) a paw that is down may move
PAW_GROUND = 0.025   # metres (at scale 1) a standing paw may be under or over the ground


def _creature_checks(plan, rep, t, shot, prev, solids):
    """Paws that are down stay put (creature.feet: slide), and stand on the ground, neither in it
    nor over it (creature.feet: sink, float). `prev` carries each animal's paws from the last frame."""
    from .creature import paws
    sid = shot["id"] if shot else None
    for pid, tr in plan.stage.props.items():
        cr = tr.creature
        where = tr.where(t)
        if cr is None or where is None:
            prev.pop(pid, None)
            continue
        st = tr.state_at(t)
        if st and st["kind"] in ("held", "on", "flight"):
            prev.pop(pid, None)         # carried or thrown: its paws are not on the ground
            continue
        P = paws(tr, t)
        down = cr.stance(t)
        k = tr.scale
        base = tr._xf_base(t)
        ground = _support_under(plan, where, base[1], base[1][2] + 0.15, skip=pid, t=t) if base else None
        if ground is not None and any(down.values()):
            low = min(P[n][2] for n in P if down.get(n))
            if low < ground - PAW_GROUND * k:
                rep.add("creature.feet", "error", sid, t, f"{pid}'s paws {ground - low:.2f} m under the ground", depth=round(ground - low, 3))
            elif low > ground + PAW_GROUND * k and all(down.values()):
                rep.add("creature.feet", "error", sid, t, f"{pid} stands {low - ground:.2f} m above the ground", depth=round(low - ground, 3))
        last = prev.get(pid)
        if last is not None and last[2] == (shot or {}).get("id") and _steady(tr, t, plan.fps):
            for n, p in P.items():
                if down.get(n) and last[1].get(n):
                    d = math.hypot(p[0] - last[0][n][0], p[1] - last[0][n][1])
                    if PAW_SLIDE * k < d < 0.5:
                        rep.add("creature.feet", "error", sid, t, f"{pid}'s {n} paw slides while it is down", depth=round(d, 3))
        prev[pid] = (P, down, (shot or {}).get("id"))


# ---------------------------------------------------------------------- props at rest
REST_TOL = 0.03      # metres a resting prop may sit over (or into) what holds it up


GROUND_COVER = 0.06  # metres: a thinner non-solid layer on the floor (grass, a rug, a garden path) is
                     # stood in, not on: feet and paws at the floor are fine, and so is resting on top


def _support_under(plan, where, pt, below, solids=(), skip=None, t=None, cover=False):
    """Height of the highest thing under the point `pt` whose top is no higher than `below`: the
    set's floor, any set element (solid or not: floors are not solid) and other props at rest.
    Ground cover counts only with `cover`. None when the set is unknown."""
    s = plan.sets.get(where)
    if s is None:
        return None
    floor = best = s.offset[2]
    x, y = pt[0], pt[1]
    for e, b in _set_boxes(plan, where):
        lo, hi = b.aabb()
        if not cover and not e.get("solid") and hi[2] <= floor + GROUND_COVER:
            continue
        if lo[0] - 0.01 <= x <= hi[0] + 0.01 and lo[1] - 0.01 <= y <= hi[1] + 0.01 and best < hi[2] <= below:
            best = hi[2]
    if t is not None:
        for pid, tr in plan.stage.props.items():
            if pid == skip or tr.where(t) != where:
                continue
            for b in tr.obbs(t, shrink=0.0):
                lo, hi = b.aabb()
                if lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] and best < hi[2] <= below:
                    best = hi[2]
    return best


def _set_boxes(plan, where):
    cache = plan.__dict__.setdefault("_qc_set_boxes", {})
    if where not in cache:
        s = plan.sets[where]
        cache[where] = [(e, b) for e in s.elements for b in (element_obb(e, s.offset),) if b is not None]
    return cache[where]


def _rests(tr, plan):
    """(time, segment) for each time the prop comes to rest on its own: placed in a set, put down,
    stopped, or at the end of a move that does not land on another prop."""
    out = []
    segs = tr.segs
    end = plan.duration
    for i, (t0, blend, st) in enumerate(segs):
        nxt = segs[i + 1][0] if i + 1 < len(segs) else end
        if st["kind"] == "world" and not st.get("pass"):
            ts = t0 + blend + 0.02
        elif st["kind"] == "path":
            ts = st["t1"] + 0.02
        elif st["kind"] == "topple":
            ts = st["t0"] + st["dur"] + 0.4       # lying on its side after the rebound
        else:
            continue
        if ts < nxt and ts < end and tr.state_at(ts) is st:
            out.append((ts, st))
    return out


def _touches(plan, where, pid, boxes, t):
    """True when the prop's boxes, grown by REST_TOL, meet a set element or another prop."""
    from .rig import OBB
    grown = [OBB(b.name, b.centre, b.axes, tuple(h + REST_TOL for h in b.half)) for b in boxes]
    for e, sb in _set_boxes(plan, where):
        if any(aabb_overlap(g.aabb(), sb.aabb()) and overlap_depth(g, sb) > 0.0 for g in grown):
            if e.get("solid") or sb.aabb()[1][2] > plan.sets[where].offset[2] + GROUND_COVER:
                return True
    for oid, tr in plan.stage.props.items():
        if oid == pid or tr.where(t) != where:
            continue
        for ob in tr.obbs(t, shrink=0.0):
            if any(aabb_overlap(g.aabb(), ob.aabb()) and overlap_depth(g, ob) > 0.0 for g in grown):
                return True
    return False


def _rest_checks(plan, rep):
    """A prop at rest touches what holds it up: not floating over a table or the ground
    (prop.float), not sunk into the floor (prop.sink). Animals are held to their paws instead."""
    for pid, tr in plan.stage.props.items():
        if tr.creature is not None or tr.meta.get("attach"):
            continue
        for ts, st in _rests(tr, plan):
            where = tr.where(ts)
            if where is None:
                continue
            boxes = tr.obbs(ts, shrink=0.0)
            if not boxes:
                continue
            bottom = min(b.lowest() for b in boxes)
            lo = [min(b.aabb()[0][i] for b in boxes) for i in range(2)]
            hi = [max(b.aabb()[1][i] for b in boxes) for i in range(2)]
            c = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
            shot = plan.shot_at(ts)
            sid = shot["id"] if shot else None
            floor = plan.sets[where].offset[2]
            if bottom < floor - REST_TOL:
                rep.add("prop.sink", "error", sid, ts, f"prop {pid} rests {floor - bottom:.2f} m into the floor of {where}: "
                        f"raise it to the floor (z 0) or put it on a surface", depth=round(floor - bottom, 3))
                continue
            if _touches(plan, where, pid, boxes, ts):
                continue        # leaning on, hung on or set into something (a lever on its mount)
            # what is under any part of it (a parcel half on a step is held up by the step)
            pts = [c] + [(x, y) for x in (lo[0] + 0.02, hi[0] - 0.02) for y in (lo[1] + 0.02, hi[1] - 0.02)]
            sup = max(_support_under(plan, where, p, bottom + REST_TOL, skip=pid, t=ts, cover=True) for p in pts)
            if bottom - sup > REST_TOL:
                rep.add("prop.float", "error", sid, ts, f"prop {pid} rests {bottom - sup:.2f} m above what is under it in {where}: "
                        f"lower it onto the surface (a set point such as \"table.surface\") or the floor", depth=round(bottom - sup, 3))


# ---------------------------------------------------------------------- continuity across scenes
PLACE_TOL = 0.06     # metres a prop left in a set may move between scenes there
PLACE_YAW = 12.0     # degrees


def _scenes(plan):
    """[(scene id, set, t0, t1)] in film order."""
    out = []
    for s in plan.shots:
        if out and out[-1][0] == s["scene"]:
            out[-1] = (s["scene"], s["set"], out[-1][2], s["t1"])
        else:
            out.append((s["scene"], s["set"], s["t0"], s["t1"]))
    return out


def _yaw_of(r):
    return math.degrees(math.atan2(r[1][0], r[0][0]))


def _continuity_checks(plan, rep):
    """continuity.place: a prop left at rest in a set is where it was left the next time that set
    is on screen (unless the scene says it was moved: "props": {"parcel": {..., "moved": "why"}}),
    and people in back-to-back scenes in one set start where they stood.
    continuity.hold: whoever holds a prop at a cut still holds it in the next scene when that
    scene is in the same place straight after.
    A scene that picks up a little later in the same place says so ("later": "why"): people may
    have moved and put things down, but props left at rest still need their own "moved"."""
    scenes = _scenes(plan)
    eps = 1e-3
    sc_spec = {sc["id"]: sc for sc in (getattr(plan, "sp", None) or {}).get("scenes", [])}
    specs = {k: (v.get("props") or {}) for k, v in sc_spec.items()}
    for pid, tr in plan.stage.props.items():
        if tr.creature is not None:
            continue            # an animal walks about on its own between scenes
        left = None             # (scene, set, xf) where it was last left at rest
        for i, (scid, set_id, t0, t1) in enumerate(scenes):
            st0 = tr.state_at(t0 + eps)
            on = st0 is not None and st0["kind"] != "off" and tr.where(t0 + eps) == set_id
            if left and left[1] == set_id:
                spec = specs.get(scid, {}).get(pid)
                excused = isinstance(spec, dict) and spec.get("moved")
                sid = plan.shot_at(t0 + eps)["id"]
                if on and st0["kind"] == "world" and not excused:
                    x = tr._xf_base(t0 + eps)
                    d = math.hypot(x[1][0] - left[2][1][0], x[1][1] - left[2][1][1])
                    dy = abs(mx.wrap(math.radians(_yaw_of(x[0]) - _yaw_of(left[2][0]))))
                    if d > PLACE_TOL or math.degrees(dy) > PLACE_YAW:
                        o = left[2][1]
                        rep.add("continuity.place", "error", sid, t0, f"{pid} was left at ({o[0] - plan.sets[set_id].offset[0]:.2f}, "
                                f"{o[1]:.2f}) in {set_id} at the end of {left[0]}, but {scid} opens with it {d:.2f} m away"
                                f"{f' and turned {math.degrees(dy):.0f} deg' if math.degrees(dy) > PLACE_YAW else ''}: "
                                f"put it back where it was, or say why in the scene's props (\"moved\": \"...\")", depth=round(d, 3))
                elif not on and not excused and i > 0 and scenes[i - 1][0] == left[0]:
                    rep.add("continuity.place", "warn", sid, t0, f"{pid} was left in {set_id} at the end of {left[0]} and is gone "
                            f"when {scid} opens there: list it in the scene's props where it was, or say why (\"moved\")")
            ste = tr.state_at(t1 - eps)
            if ste is not None and ste["kind"] == "world" and tr.where(t1 - eps) == set_id:
                left = (scid, set_id, tr._xf_base(t1 - eps))
            elif ste is not None and ste["kind"] in ("held", "path", "on", "ridden", "flight"):
                left = None     # taken away (or riding with something): wherever it goes next is new
    # people in back-to-back scenes in the same set, with no time between them
    perf = plan.stage.performers
    for (a, sa, a0, a1), (b, sb, b0, b1) in zip(scenes, scenes[1:]):
        if sa != sb or sc_spec.get(a, {}).get("time") != sc_spec.get(b, {}).get("time") or sc_spec.get(b, {}).get("later"):
            continue
        for cid, p in perf.items():
            ea, sb_ = p.base(a1 - eps), p.base(b0 + eps)
            if not ea or not sb_ or ea.get("where") != sa or sb_.get("where") != sb:
                continue
            d = math.hypot(ea["root"][0] - sb_["root"][0], ea["root"][1] - sb_["root"][1])
            if d > 0.35:
                rep.add("continuity.place", "warn", plan.shot_at(b0 + eps)["id"], b0,
                        f"{cid} ends {a} and starts {b} {d:.2f} m apart in the same set with no time between: "
                        f"start them where they stood, or give {b} a different \"time\"")
    # held props across cuts
    for pid, tr in plan.stage.props.items():
        for (a, sa, a0, a1), (b, sb, b0, b1) in zip(scenes, scenes[1:]):
            who = tr.holder(a1 - eps)
            if who is None or who not in perf:
                continue
            nb = perf[who].base(b0 + eps)
            if not nb or nb.get("where") != sb:
                continue        # not in the next scene: we find out later what they did with it
            if sa != sb or sc_spec.get(b, {}).get("later"):
                continue        # somewhere else, or the scene says time has passed ("later": "why")
            if tr.holder(b0 + eps) != who:
                st = tr.state_at(b0 + eps)
                now = "gone" if st is None or st["kind"] == "off" else ("held by " + st["who"] if st["kind"] == "held" else "set down")
                rep.add("continuity.hold", "error", plan.shot_at(b0 + eps)["id"], b0,
                        f"{who} holds {pid} at the end of {a} but in {b}, straight after in the same place, it is {now}: "
                        f"start {b} with it held (\"props\": {{\"{pid}\": {{\"held_by\": \"{who}\"}}}}) or show it put down")


# ---------------------------------------------------------------------- screen direction
DIR_WINDOW = 0.5     # seconds either side of a cut over which travel is measured
DIR_SPEED = 0.5      # metres per second below which nobody is travelling
DIR_LATERAL = 0.5    # |travel . camera right| / speed above which travel reads left or right


def _screen_travel(plan, shot, who, ta, tb):
    """+1 (travels screen right), -1 (left), 0 (toward or away from the lens: neutral), or None
    (not on screen, or not travelling) for a person or prop over [ta, tb] in this shot."""
    cam = shot.get("camera")
    if not cam:
        return None
    perf = plan.stage.performers.get(who)

    def pos(t):
        if perf is not None:
            b = perf.base(t)
            return None if not b or b.get("where") != shot["set"] else b["root"]
        tr = plan.stage.props[who]
        if tr.where(t) != shot["set"]:
            return None
        x = tr.xf(t)
        return None if x is None else x[1]

    a, b = pos(ta), pos(tb)
    if a is None or b is None:
        return None
    v = mx.v_scale(mx.v_sub(b, a), 1.0 / max(tb - ta, 1e-6))
    v = (v[0], v[1], 0.0)
    sp = mx.v_len(v)
    if sp < DIR_SPEED:
        return None
    tm = (ta + tb) / 2
    loc, aim, lens = camera_at(cam, tm)
    mid = mx.v_lerp(a, b, 0.5)
    lift = perf.body.hip_height if perf is not None else 0.1
    pr = project(loc, aim, lens, (mid[0], mid[1], mid[2] + lift))
    if pr is None or not (0.0 <= pr[0] <= 1.0 and 0.0 <= pr[1] <= 1.0):
        return None
    fwd = mx.v_norm(mx.v_sub(aim, loc))
    right = mx.v_norm(mx.v_cross(fwd, (0, 0, 1)))
    lat = mx.v_dot(v, right) / sp
    if abs(lat) < DIR_LATERAL:
        return 0
    return 1 if lat > 0 else -1


def _direction_checks(plan, rep):
    """cut.direction (warning): someone (or something) travelling left to right before a cut
    travels right to left after it, with no neutral shot (travel toward or away from the lens)
    between. Within a scene, and across a cut into the next scene when they keep moving."""
    movers = list(plan.stage.performers) + [pid for pid in plan.stage.props]
    last = {}               # who -> (direction, shot id, scene)
    for shot in plan.shots:
        t0, t1 = shot["t0"], shot["t1"]
        w = min(DIR_WINDOW, (t1 - t0) / 2)
        for who in movers:
            first = _screen_travel(plan, shot, who, t0 + 0.02, t0 + w)
            prev = last.get(who)
            if first is not None and prev is not None and prev[0] and first and first != prev[0]:
                rep.add("cut.direction", "warn", shot["id"], t0,
                        f"{who} travels {'left to right' if prev[0] > 0 else 'right to left'} in {prev[1]} and "
                        f"{'left to right' if first > 0 else 'right to left'} in {shot['id']}: keep the camera on one side "
                        f"of their path, or cut through a neutral shot (travel toward or away from the lens)")
            end = _screen_travel(plan, shot, who, t1 - w, t1 - 0.02)
            if end is not None:
                last[who] = (end, shot["id"], shot["scene"])
            elif first is not None:
                last[who] = (first, shot["id"], shot["scene"])
            elif prev is not None and prev[2] != shot["scene"]:
                last.pop(who, None)
        # a new scene keeps only those still on the move at its first frame
        for who in list(last):
            if last[who][2] != shot["scene"] and _screen_travel(plan, shot, who, t0 + 0.02, t0 + w) is None:
                last.pop(who, None)


# ---------------------------------------------------------------------- attention (kit/intent.py)
def _attention_checks(plan, rep):
    """Shots that declare an intent: the eye lands on its target at the key moment (attention.lost,
    attention.competes) and a person has room to look and room above the head (frame.lookroom,
    frame.headroom). Warnings: the picture review judges them."""
    from . import intent
    for shot in plan.shots:
        m = intent.measure(plan, shot)
        if m is None:
            continue
        for p in m["problems"]:
            rep.add("attention.lost", "warn", shot["id"], m["t"], p)
        for c in m["competes"]:
            rep.add("attention.competes", "warn", shot["id"], m["t"],
                    f"{c['id']} draws the eye from {m['target']} (larger or faster on screen: salience {c['salience']:.3f} "
                    f"vs {m.get('salience', 0):.3f}, moving {c['speed']:.2f} frame heights/s); add it to the intent's \"with\" if it belongs")
        if m.get("lookroom_short"):
            rep.add("frame.lookroom", "warn", shot["id"], m["t"], m["lookroom_short"])
        if m.get("headroom_cut"):
            rep.add("frame.headroom", "warn", shot["id"], m["t"], m["headroom_cut"])
