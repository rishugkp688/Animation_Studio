"""Layout and animation QC on a compiled plan, before anything renders.

Measures the exact poses the Blender build will bake:
  collision.set     a body part penetrates solid set geometry
  collision.actor   two actors interpenetrate outside a declared contact (hug, ruffle...)
  feet.slide        a planted foot moves on the floor
  feet.sink/hover   a standing actor is below/above the floor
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
  sync.impact       a strike out of order: the swing passes through the target before the hit,
                    the target moves before it is hit or does not react on the impact frame,
                    or the hit has no sound on that frame
Errors block rendering; warnings need a note in the review.
"""

import fnmatch
import math

from . import mathx as mx
from .camera import project
from .geom import element_obb, overlap_depth, aabb_overlap
from .rig import part_boxes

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
    prev_scene = None
    track = {}                     # (who, part) -> [(frame, shot, value)] for motion.pop
    for f in range(f0, f1, step):
        t = f / fps
        shot = plan.shot_at(t)
        sid = shot["set"] if shot else None
        poses = {}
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
                if pa["where"] != pb["where"]:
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
            if low < floor - 0.03:
                rep.add("feet.sink", "error", shot["id"] if shot else None, t, f"{cid} feet {floor - low:.2f} m under the floor")
            if low > floor + 0.04 and all(pose["feet_planted"].values()):
                rep.add("feet.hover", "warn", shot["id"] if shot else None, t, f"{cid} hovering {low - floor:.2f} m")
            corners = {side: pose["points"]["foot_" + side] for side in ("r", "l")}
            if cid in prev_feet and step == 1:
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
                for part, axis in POP_PARTS:
                    track.setdefault((cid, part), []).append((f, shot["id"] if shot else None, mx.rotate(m[part], axis)))
                track.setdefault((cid, "root"), []).append((f, shot["id"] if shot else None, tuple(pose["root"])))
            for pid, tr in plan.stage.props.items():
                x = tr.xf(t)
                if x is not None:
                    track.setdefault((pid, "prop"), []).append((f, shot["id"] if shot else None, x[1]))

        # ---- props: hands on the grips, nothing through people or furniture
        _prop_checks(plan, rep, t, shot, poses, solids)
        _contact_checks(plan, rep, t, shot, poses)

    if step == 1:
        _pop_checks(plan, rep, track)
    if window is None:
        _impact_checks(plan, rep)
    if shot_checks:
        _shot_checks(plan, rep)
    return rep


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
    # furniture (a prop resting on a top touches it: that is depth ~0, inside the tolerance)
    for e, sb, sbb in solids.get(where, []):
        if not aabb_overlap(bb, sbb):
            continue
        d = overlap_depth(box, sb)
        if d > PROP_TOL:
            rep.add("prop.collision", "error", sid, t, f"prop {pid} inside '{e['name']}'", depth=round(d, 3))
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
            if cid == holder and d <= PROP_HOLDER_TOL:
                continue
            if pname.startswith("arm_") and _handling(plan.stage.performers[cid], pid, t):
                continue
            rep.add("prop.collision", "error", sid, t, f"prop {pid} inside {cid}.{pname}", depth=round(d, 3))


def _contact_checks(plan, rep, t, shot, poses):
    from . import contact as C
    sid = shot["id"] if shot else None
    for c in getattr(plan, "contacts", ()):
        if not (c["t0"] <= t <= c["t1"]):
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


def _pop_checks(plan, rep, track):
    """Smoothness: a frame where something jumps. Fast motion is allowed (a swing builds over
    frames); a step that is both large and far bigger than its neighbours is a snap or a
    teleport. Compared only inside one shot and across consecutive frames."""
    for (who, part), seq in track.items():
        steps = []
        for (fa, sa, va), (fb, sb, vb) in zip(seq, seq[1:]):
            if fb != fa + 1 or sa != sb:
                steps.append(None)
                continue
            if part in ("root", "prop"):
                steps.append((fb, sb, math.dist(va, vb)))
            else:
                c = max(-1.0, min(1.0, mx.v_dot(va, vb)))
                steps.append((fb, sb, math.degrees(math.acos(c))))
        big = POP_M if part in ("root", "prop") else POP_DEG
        # a struck thing may go from still to fast on the impact frame: that is the hit
        hits = [im["t"] for im in getattr(plan, "impacts", ()) if im["target"].split(".", 1)[0] == who]
        for i, st in enumerate(steps):
            if st is None or st[2] <= big:
                continue
            if any(-0.5 <= st[0] - th * plan.fps <= 2.5 for th in hits):
                continue
            nb = [x[2] for x in (steps[i - 1] if i > 0 else None, steps[i + 1] if i + 1 < len(steps) else None) if x is not None]
            if not nb or st[2] > POP_RATIO * max(nb):
                what = f"{who}.{part}" if part != "prop" else who
                unit = "m" if part in ("root", "prop") else "deg"
                t = st[0] / plan.fps
                snap = _authored_snap(plan, who, t) if part != "prop" else None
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
            fr = cam["frames"][len(cam["frames"]) // 2]
            for sid in cam["subjects"][:1]:
                pts = perf[sid].pose(t)["points"]
                pr = project(fr[1], fr[2], fr[3], pts["eyes"])
                if pr and pr[1] < CAPTION_BAND[1] + 0.08:
                    rep.add("face.caption", "warn", shot["id"], t, f"{sid}'s eyes at y={pr[1]:.2f} sit near the caption band")
        # 180-degree rule across cuts in the same scene
        if prev and prev["scene"] == shot["scene"]:
            pc, cc = prev["camera"], cam
            common = [c for c in perf if perf[c].where(shot["t0"]) == shot["set"]]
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
    fr = min(cam["frames"], key=lambda f: abs(f[0] - t))
    out = {}
    for c in cids:
        pose = plan.stage.performers[c].pose(t)
        if pose is None:
            continue
        pr = project(fr[1], fr[2], fr[3], pose["points"]["eyes"])
        if pr and 0 <= pr[0] <= 1 and 0 <= pr[1] <= 1:
            out[c] = pr[0]
    return out
