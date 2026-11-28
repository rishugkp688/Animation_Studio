"""Compile a screenplay into a timed, staged, camera-solved plan.

    plan = compile_plan(screenplay_dict, timing_dict_or_None)

Timing comes from the recorded/synthesised takes (voice/timing.json). Without
it, line lengths are estimated from word count so boards can be cut before
casting; the plan then reports `scratch_timing = True`.
"""

import json
import math
import re
from pathlib import Path

from . import mathx as mx
from . import sets as setlib
from .acting import Performer, Stage, GESTURES
from .camera import Solver
from .geom import Nav, element_obb
from . import library as lib
from . import handling as H

GREEN_ROOM = (-400.0, -400.0)
SET_SPACING = 70.0


class CompileError(ValueError):
    pass


class Plan:
    def __init__(self, sp):
        self.sp = sp
        self.fps = sp.get("fps", 24)
        self.sets = {}
        self.stage = Stage()
        self.shots = []
        self.lines = []
        self.fx = []
        self.music = []
        self.duration = 0.0
        self.scratch_timing = False
        self.notes = []
        self._navs = {}

    # ------------------------------------------------------------ resolution
    def point(self, name, set_, t):
        if isinstance(name, (list, tuple)):
            if len(name) == 2:
                return set_.world((name[0], name[1], 1.0))
            return set_.world(tuple(name))
        if "." in name:
            cid, anchor = name.split(".", 1)
            if cid in self.stage.performers:
                return self.stage.performers[cid].anchor(anchor, t)
            if cid in self.stage.props and name not in set_.points:
                pt = self.stage.props[cid].point(anchor, t)
                if pt is None:
                    raise CompileError(f"prop '{cid}' is not on stage at {t:.2f}s")
                return pt
        if name in self.stage.props and name not in set_.points:
            pt = self.stage.props[name].point(None, t)
            if pt is None:
                raise CompileError(f"prop '{name}' is not on stage at {t:.2f}s")
            return pt
        if name in self.stage.performers:
            return self.stage.performers[name].anchor("eyes", t)
        if name in set_.points:
            return set_.world(set_.points[name])
        if name in set_.marks:
            m = set_.marks[name]
            return set_.world((m[0], m[1], 1.1))
        if name in self.stage.points:
            return self.stage.points[name]
        raise CompileError(f"Unknown point '{name}' in set {set_.id}")

    def nav(self, set_, radius):
        key = (set_.id, round(radius, 2))
        if key not in self._navs:
            boxes = [element_obb(e, set_.offset) for e in set_.elements if e.get("nav")]
            self._navs[key] = Nav(set_, [b for b in boxes if b is not None], radius=radius)
        return self._navs[key]

    def frame(self, t):
        return int(round(t * self.fps)) + 1

    def summary(self):
        perf = self.stage.performers
        events = []
        for cid, p in perf.items():
            for (t, kind, data) in p.events:
                where = p.where(t)
                if where is None:
                    continue
                shot = self.shot_at(t)
                events.append(dict(t=round(t, 4), kind=kind, who=cid, surface=self.sets[where].surface if where in self.sets else "wood",
                                   set=where, shot=shot["id"] if shot else None, scale=p.body.k))
        events.sort(key=lambda e: e["t"])
        import hashlib
        return dict(
            title=self.sp.get("title"), narrator=self.sp.get("narrator"), fps=self.fps, duration=round(self.duration, 4),
            # Everything on screen comes from the screenplay: its hash makes frames rendered from an
            # older version stale even when no shot time, line or event moved (a camera, a glance).
            screenplay=hashlib.sha1(json.dumps(self.sp, sort_keys=True).encode()).hexdigest()[:12],
            frames=self.frame(self.duration) - 1, scratch_timing=self.scratch_timing,
            shots=[dict(id=s["id"], scene=s["scene"], set=s["set"], time=s["time"], beat=s.get("beat"),
                        t0=round(s["t0"], 4), t1=round(s["t1"], 4), f0=self.frame(s["t0"]), f1=self.frame(s["t1"]) - 1,
                        size=s["cam"].get("size"), ambience=s.get("ambience"), reverb=list(self.sets[s["set"]].reverb), subjects=s["camera"]["subjects"] if s.get("camera") else [])
                   for s in self.shots],
            lines=self.lines, events=events, fx=self.fx, music=self.music, notes=self.notes,
        )

    def shot_at(self, t):
        for s in self.shots:
            if s["t0"] <= t < s["t1"]:
                return s
        return self.shots[-1] if self.shots else None


def _line_lookup(sp):
    return {l["id"]: l for l in sp.get("lines", [])}


def _estimate(text):
    words = len(re.findall(r"[\w']+", text))
    # Fitted on 35 real Qwen3/Kokoro takes (One Hug Left, Three Words): mean error 0.37 s.
    return 0.26 + 0.30 * words


def compile_plan(sp, timing=None, solve_cameras=True):
    lib.resolve_cast(sp)            # cast presets from library/characters, in place
    plan = Plan(sp)
    lines_by_id = _line_lookup(sp)
    tl = (timing or {}).get("lines", {})
    if not timing:
        plan.scratch_timing = True

    # Sets, in first-use order.
    for sc in sp["scenes"]:
        sid = sc["set"]
        if sid not in plan.sets:
            s = setlib.load(sid)
            s.offset = (len(plan.sets) * SET_SPACING, 0.0, 0.0)
            plan.sets[sid] = s

    # Props: every prop the film moves, built from a library model
    for pid, pr in sp.get("props", {}).items():
        if not isinstance(pr, dict) or "model" not in pr:
            raise CompileError(f"prop '{pid}' needs a library model: {{\"model\": \"soup_pot\"}} (see `studio.py catalog library`)")
        try:
            meta = lib.model(pr["model"])
        except KeyError as e:
            raise CompileError(f"prop '{pid}': {e}")
        tr = H.PropTrack(pid, pr["model"], meta, pr.get("scale", 1.0), pr.get("variant"))
        tr.stage = plan.stage
        plan.stage.props[pid] = tr

    # Cast
    for i, (cid, c) in enumerate(sp["cast"].items()):
        p = Performer(cid, c.get("scale", 1.0), c.get("build", 1.0), seed=17 + i * 31)
        plan.stage.add(p)
        p.place(0.0, (GREEN_ROOM[0] + i * 4, GREEN_ROOM[1]), 0.0, where=None)

    t = 0.0
    voice_cursor = 0.0
    for sc in sp["scenes"]:
        set_ = plan.sets[sc["set"]]
        time_of_day = sc.get("time", set_.default_time)
        scene_t0 = t
        cast = sc.get("cast", {})
        for cid, p in plan.stage.performers.items():
            p.outfits.append((scene_t0, sc.get("wardrobe", {}).get(cid, "default")))
            if cid in cast:
                _place(plan, p, set_, cast[cid], scene_t0)
            else:
                i = list(plan.stage.performers).index(cid)
                p.place(scene_t0, (GREEN_ROOM[0] + i * 4, GREEN_ROOM[1]), 0.0, where=None)
        unknown = sorted(set(sc.get("props", {})) - set(plan.stage.props))
        if unknown:
            raise CompileError(f"scene {sc['id']}: props {unknown} are not declared in the screenplay's \"props\" "
                               f"(declared: {sorted(plan.stage.props)})")
        # a prop a scene does not mention is off stage for that scene
        for pid, tr in plan.stage.props.items():
            _place_prop(plan, set_, tr, sc.get("props", {}).get(pid), scene_t0, sc["id"])
        for k, v in sc.get("start_expr", {}).items():
            plan.stage.performers[k].face(scene_t0, v)
        for k, v in sc.get("start_look", {}).items():
            plan.stage.performers[k].look(scene_t0, _look_target(plan, set_, v, scene_t0))
        for k, v in sc.get("start_badge", {}).items():
            plan.stage.performers[k].badge(scene_t0, v)

        for sh in sc["shots"]:
            shot = dict(id=sh["id"], scene=sc["id"], set=sc["set"], time=time_of_day, t0=t, beat=sh.get("beat", sc.get("beat")),
                        cam=sh.get("cam", {}), ambience=sh.get("ambience", sc.get("ambience")), spec=sh)
            # ---- place lines
            line_times = {}
            offset = t + sh.get("lead", 0.12 if t > 0 else 0.25)
            offset = max(offset, voice_cursor + 0.10)
            end_need = t
            for entry in sh.get("lines", []):
                if isinstance(entry, str):
                    entry = {"id": entry}
                lid = entry["id"]
                if lid not in lines_by_id:
                    raise CompileError(f"{sh['id']}: unknown line '{lid}'")
                L = lines_by_id[lid]
                info = tl.get(lid)
                dur = info["dur"] if info else _estimate(L["text"])
                start = t + entry["at"] if "at" in entry else offset
                end = start + dur
                line_times[lid] = (start, end)
                plan.lines.append(dict(id=lid, who=L["who"], kind=L.get("kind", "vo"), text=L["text"], t0=round(start, 4),
                                       t1=round(end, 4), shot=sh["id"], file=info.get("file") if info else None,
                                       words=[dict(w=w["w"], s=round(start + w["s"], 4), e=round(start + w["e"], 4)) for w in info.get("words", [])] if info else None,
                                       gain=L.get("gain", 0.0)))
                if L.get("kind") == "dialogue" and info and info.get("env"):
                    plan.stage.performers[L["who"]].talk(start, info["env"], info.get("env_fps", 24))
                elif L.get("kind") == "dialogue":
                    n = int(dur * 24)
                    env = [0.35 + 0.3 * math.sin(i * 1.3) ** 2 for i in range(n)]
                    plan.stage.performers[L["who"]].talk(start, env, 24)
                offset = end + entry.get("gap", 0.14)
                voice_cursor = max(voice_cursor, end)
                if not entry.get("spill"):
                    end_need = max(end_need, end)
            dur = sh.get("dur")
            if dur is None:
                dur = max(sh.get("min", 1.3), end_need - t + sh.get("pad", 0.3)) if sh.get("lines") else 2.0
            dur = max(dur, end_need - t + 0.05) if sh.get("lines") and not sh.get("dur_strict") else dur
            shot["t1"] = t + dur
            shot["lines"] = line_times
            # ---- actions
            last_end = {}
            for a in sh.get("act", []):
                _action(plan, set_, shot, a, line_times, last_end)
            plan.shots.append(shot)
            t += dur
        plan.notes.append(f"scene {sc['id']} at {sc['set']} {time_of_day}: {scene_t0:.2f}-{t:.2f}s")
    plan.duration = t

    # Music cues to absolute times
    for m in sp.get("music", []):
        sh = next((s for s in plan.shots if s["id"] == m["at"]), None)
        if sh is None:
            raise CompileError(f"music cue at unknown shot {m['at']}")
        plan.music.append(dict(m, t=round(sh["t0"] + m.get("offset", 0.0), 4)))

    if solve_cameras:
        solver = Solver(plan)
        for shot in plan.shots:
            shot["camera"] = solver.solve(shot)
            # Expose the camera position for "look at camera" acting.
            plan.stage.points["__cam__" + shot["id"]] = shot["camera"]["frames"][0][1]
    return plan


# Where a walk to a seat ends (and a sit starts), in front of the seat centre: the chair's own
# clearance plus a margin for the actor's legs. 0.45 m x body scale put shins into the seat while
# turning around in front of it, worst for children (the chair does not shrink with the actor).
SEAT_APPROACH = (0.35, 0.20)   # metres + metres x body scale (0.55 m for an adult)


def _seat_approach(seat, p):
    d = SEAT_APPROACH[0] + SEAT_APPROACH[1] * p.body.k
    return (seat["x"] + math.sin(seat["yaw"]) * d, seat["y"] - math.cos(seat["yaw"]) * d)


def _seat_world(set_, name):
    st = set_.seats[name]
    x, y = set_.world((st["x"], st["y"]))
    return dict(x=x, y=y, z=st["z"] + set_.offset[2], yaw=math.radians(st["yaw"]), kind=st.get("kind", "chair"), name=name)


def _place(plan, p, set_, spec, t):
    if isinstance(spec, str):
        spec = {"seat": spec} if spec in set_.seats else {"mark": spec}
    if "seat" in spec:
        seat = _seat_world(set_, spec["seat"])
        p.place(t, (seat["x"], seat["y"]), seat["yaw"], floor=set_.offset[2],
                posture="bed" if seat["kind"] == "bed" else "sit", seat=seat, where=set_.id)
        return
    if "contact" in spec:
        other = plan.stage.performers[spec["contact"]]
        ox, oy = other.state["pos"]
        oyaw = other.state["yaw"]
        gap = _contact_gap(p, other)
        x, y = ox + math.sin(oyaw) * gap, oy - math.cos(oyaw) * gap
        p.place(t, (x, y), mx.yaw_to((x, y), (ox, oy)), floor=set_.offset[2], where=set_.id)
        return
    if "mark" in spec:
        if spec["mark"] not in set_.marks:
            raise CompileError(f"{p.id}: unknown mark '{spec['mark']}' in {set_.id}")
        x, y, yaw = set_.marks[spec["mark"]]
    else:
        x, y = spec["at"]
        yaw = spec.get("yaw", 0.0)
    if "yaw" in spec:
        yaw = spec["yaw"]
    wx, wy = set_.world((x, y))
    p.place(t, (wx, wy), math.radians(yaw), floor=set_.offset[2], where=set_.id)


def _look_target(plan, set_, v, t, shot_id=None):
    if v in (None, "none", "ahead"):
        return None
    if v == "cam":
        return "__cam__" + (shot_id or "")
    if isinstance(v, str) and v.startswith("cam:"):
        return "__cam__" + v[4:]
    if isinstance(v, str) and v in plan.stage.performers:
        return v
    return plan.point(v, set_, t)


def _time(spec, shot, line_times, last_end, who):
    if spec is None:
        return last_end.get(who, shot["t0"])
    if isinstance(spec, (int, float)):
        return shot["t0"] + spec
    m = re.fullmatch(r"(line|end):([\w-]+)([+-][\d.]+)?", spec)
    if m:
        kind, lid, off = m.groups()
        if lid not in line_times:
            raise CompileError(f"{shot['id']}: action timed to line '{lid}' which is not in this shot")
        base = line_times[lid][0 if kind == "line" else 1]
        return base + float(off or 0)
    m = re.fullmatch(r"\+([\d.]+)", spec)
    if m:
        return last_end.get(who, shot["t0"]) + float(m.group(1))
    raise CompileError(f"{shot['id']}: bad time '{spec}'")


def _yaw_toward(plan, set_, p, target, t):
    st = p.state
    if isinstance(target, (int, float)):
        return math.radians(target)
    if isinstance(target, str) and target in plan.stage.performers:
        o = plan.stage.performers[target].state["pos"]
    elif isinstance(target, str) and target in set_.marks:
        m = set_.marks[target]
        o = set_.world((m[0], m[1]))
    else:
        o = plan.point(target, set_, t)
    return mx.yaw_to(st["pos"], o)


def _contact_gap(a, b):
    """Root distance for a front-to-front embrace.

    The shorter actor's head protrudes past their torso and meets the taller actor's chest,
    which also tilts forward in the hug; size the gap for that.
    """
    short, tall = (a, b) if a.body.height < b.body.height else (b, a)
    head = short.body.head_radius
    gap = max(a.body.half_depth + b.body.half_depth, head + tall.body.half_depth)
    if tall.body.height - short.body.height > 0.15:
        gap += 0.07
    return gap + 0.03


def _action(plan, set_, shot, a, line_times, last_end):
    who_list = a["who"] if isinstance(a["who"], list) else [a["who"]]
    for who in who_list:
        if who not in plan.stage.performers:
            raise CompileError(f"{shot['id']}: unknown performer '{who}'")
        p = plan.stage.performers[who]
        if p.state.get("where") != set_.id:
            raise CompileError(f"{shot['id']}: {who} acts but is not cast in this scene")
        t = _time(a.get("t"), shot, line_times, last_end, who)
        do = a.get("do")
        end = t
        if "expr" in a:
            p.face(t + a.get("expr_delay", 0.0), a["expr"])
        if "look" in a and do != "look":
            p.look(t, _look_target(plan, set_, a["look"], t, shot["id"]))
        if do in (None, "face", "expr"):
            pass
        elif do in ("walk", "run", "approach"):
            run = do == "run" or a.get("run", False)
            target = a["to"]
            radius = 2.05 * p.body.s * p.body.build + 0.06
            stop_face = None
            if isinstance(target, str) and target in plan.stage.performers:
                other = plan.stage.performers[target]
                op = other.state["pos"]
                gap = a.get("gap", _contact_gap(p, other) if do == "approach" else 0.9)
                d = mx.v_norm((p.state["pos"][0] - op[0], p.state["pos"][1] - op[1], 0))
                if "side" in a:
                    ang = other.state["yaw"] + math.radians(a["side"])
                    d = (math.sin(ang), -math.cos(ang), 0)
                dest = (op[0] + d[0] * gap, op[1] + d[1] * gap)
                if "offset" in a:
                    dest = (dest[0] - d[1] * a["offset"], dest[1] + d[0] * a["offset"])
                stop_face = mx.yaw_to(dest, op)
            elif isinstance(target, str) and target in set_.marks:
                m = set_.marks[target]
                dest = set_.world((m[0], m[1]))
                stop_face = math.radians(m[2])
            elif isinstance(target, str) and target in set_.seats:
                st = _seat_world(set_, target)
                dest = _seat_approach(st, p)
                stop_face = st["yaw"]
            else:
                dest = set_.world(tuple(target))
            if "face_offset" in a and stop_face is not None:
                stop_face += math.radians(a["face_offset"])
            if "face" in a:
                stop_face = _yaw_toward(plan, set_, p, a["face"], t) if not isinstance(a["face"], (int, float)) else math.radians(a["face"])
                # recompute from destination
                if isinstance(a["face"], str) and a["face"] in plan.stage.performers:
                    stop_face = mx.yaw_to(dest, plan.stage.performers[a["face"]].state["pos"])
            if "face_offset" in a and "face" in a:
                stop_face += math.radians(a["face_offset"])
            path = plan.nav(set_, radius).route(p.state["pos"], dest) if not a.get("direct") else [dest]
            if a.get("backward") and stop_face is None:
                stop_face = p.state["yaw"]
            end = p.walk(t, path, speed=a.get("speed", 1.15), run=run, end_yaw=stop_face, duration=a.get("dur"), backward=a.get("backward", False))
        elif do == "turn":
            yaw = _yaw_toward(plan, set_, p, a["to"], t)
            end = p.turn(t, yaw, a.get("dur", 0.55))
        elif do == "sit":
            seat = _seat_world(set_, a["seat"])
            ap = _seat_approach(seat, p)
            if math.hypot(ap[0] - p.state["pos"][0], ap[1] - p.state["pos"][1]) > 0.15:
                path = plan.nav(set_, 1.9 * p.body.s * p.body.build).route(p.state["pos"], ap)
                t = p.walk(t, path, end_yaw=seat["yaw"])
            elif abs(mx.wrap(p.state["yaw"] - seat["yaw"])) > 0.3:
                t = p.turn(t, seat["yaw"])
            end = p.sit(t, seat, a.get("dur", 0.7))
        elif do == "stand":
            to = set_.world(tuple(a["to"])) if "to" in a else None
            end = p.stand_up(t, to, a.get("dur", 0.7))
        elif do in ("crouch", "uncrouch"):
            end = p.crouch(t, do == "crouch", a.get("dur", 0.45))
        elif do == "look":
            p.look(t, _look_target(plan, set_, a.get("at"), t, shot["id"]))
            end = t
        elif do == "badge":
            p.badge(t, a["text"])
            if a.get("sfx", True):
                p.events.append((t, "badge", {"text": a["text"]}))
        elif do == "fx":
            kind = a["kind"]
            if kind not in ("ripple", "sparkle"):
                try:
                    lib.effect(kind)
                except KeyError as e:
                    raise CompileError(f"{shot['id']}: {e}")
            at = a.get("at", who + ".chest")
            for ref in (at, a.get("to")):
                if isinstance(ref, str):
                    plan.point(ref, set_, t)     # fail now, not in Blender, on a bad anchor
            plan.fx.append(dict(kind=kind, t=round(t, 4), dur=a.get("dur", 0.8), at=at, who=who, set=set_.id,
                                color=a.get("color"), to=a.get("to"), scale=a.get("scale", 1.0), shot=shot["id"],
                                **({"opts": a["opts"]} if a.get("opts") else {})))
            end = t if not a.get("wait") else t + a.get("dur", 0.8)
        elif do == "release":
            names = a.get("gesture")
            for i, (g0, g1, gname, gp) in enumerate(p.gestures):
                if g0 <= t < g1 and (names is None or gname == names):
                    p.gestures[i] = (g0, t, gname, gp)
                    p.allow = [(a0, (t if (a0 == g0 and a1 == g1) else a1), m, o, d) for (a0, a1, m, o, d) in p.allow]
            end = t
        elif do == "sfx":
            p.events.append((t, a["kind"], {}))
        elif do in PROP_ACTIONS and (a.get("prop") or do not in GESTURES):
            # a verb that is also a gesture ("offer", "show"...) is the prop action only with a prop
            end = _prop_action(plan, set_, shot, p, a, t)
        elif do in GESTURES:
            dur = a.get("dur", 1.2)
            params = {k: v for k, v in a.items() if k not in ("who", "do", "t", "dur", "expr", "look", "expr_delay", "hold")}
            if "with" in params:
                params["who"] = params.pop("with")
            if do == "hug" and params.get("who") in plan.stage.performers:
                for k, v in hug_defaults(p, plan.stage.performers[params["who"]]).items():
                    params.setdefault(k, v)
            # Targets that name set points, marks or coordinates become world points now;
            # actor targets ("mom", "mom.head") stay symbolic so they follow the actor.
            for key in ("at", "to"):
                v = params.get(key)
                if key == "at" and do == "hug":
                    continue
                if isinstance(v, (list, tuple)):
                    params[key] = plan.point(list(v), set_, t)
                elif isinstance(v, str) and v.split(".", 1)[0] not in plan.stage.performers:
                    params[key] = plan.point(v, set_, t)
            p.gesture(t, t + dur, do, **params)
            if do == "hug":
                p.events.append((t + 0.3, "cloth", {}))
            end = t + dur if not a.get("hold") else t
        else:
            raise CompileError(f"{shot['id']}: unknown action '{do}'. Gestures: {sorted(GESTURES)}")
        last_end[who] = end


# ---------------------------------------------------------------------- props in hands
PROP_ACTIONS = H.PROP_ACTIONS
# use actions: (spot, tilt degrees, default duration)
USE = {"drink": ("mouth", -55, 1.6), "eat": ("mouth", 0, 1.4), "pour": ("pour", 65, 1.8), "show": ("up", 0, 1.6),
       "read": ("read", 0, 2.0), "offer": ("out", 0, 1.4), "call": ("ear", 0, 2.0), "hug_prop": ("chest", 0, 1.6)}


def _check_hold(where, tr, hands, spot, point):
    """A hold the prop can actually take, named in the screenplay's words (never a silent default)."""
    if hands not in ("two", "r", "l"):
        raise CompileError(f"{where}: hands must be \"two\", \"r\" or \"l\", not {hands!r}")
    if tr.hold == "tool":
        if point not in ("up", "along", "back", "down"):
            raise CompileError(f"{where}: {tr.id} is a tool; point must be up, along, back or down, not {point!r}")
        return
    spots = H.SPOTS_TWO if hands == "two" and tr.mode == "two" else H.SPOTS_ONE
    if spot not in spots:
        how = "with two hands" if spots is H.SPOTS_TWO else "in one hand"
        raise CompileError(f"{where}: {tr.id} held {how} has no spot {spot!r}; spots: {sorted(spots)}")


def _surface_point(plan, set_, spec, t):
    """A resting place for a prop: a set point ("table.surface"), [x, y, z] in set coordinates, or
    a point plus an offset {"on": "table.surface", "at": [dx, dy]}."""
    if isinstance(spec, dict):
        base = _surface_point(plan, set_, spec["on"], t)
        dx, dy = spec.get("at", (0.0, 0.0))[:2]
        return (base[0] + dx, base[1] + dy, base[2])
    if isinstance(spec, (list, tuple)):
        return set_.world(tuple(spec) if len(spec) == 3 else (spec[0], spec[1], 0.0))
    if spec in set_.points:
        return set_.world(set_.points[spec])
    if spec in set_.marks:
        m = set_.marks[spec]
        return set_.world((m[0], m[1], 0.0))
    raise CompileError(f"no surface or point '{spec}' in {set_.id} (points: {sorted(set_.points)[:30]})")


def _place_prop(plan, set_, tr, spec, t, scene):
    prev = tr.state_at(t - 1e-6)
    if prev and prev["kind"] == "held":
        _close_handle(plan.stage.performers[prev["who"]], tr.id, t)
    if spec is None:
        tr.add(t, {"kind": "off"})
        return
    if isinstance(spec, str):
        spec = {"on": spec}
    if "held_by" in spec:
        who = spec["held_by"]
        if who not in plan.stage.performers:
            raise CompileError(f"scene {scene}: prop {tr.id} held by unknown '{who}'")
        hands = spec.get("hands") or ("two" if tr.mode == "two" else "r")
        _check_hold(f"scene {scene}: prop {tr.id}", tr, hands, spec.get("spot", "carry"), spec.get("point", "up"))
        tr.add(t, {"kind": "held", "who": who, "hands": hands, "spot": spec.get("spot", "carry"), "point": spec.get("point", "up")})
        extra = {"ready": spec["ready"]} if "ready" in spec else {}
        plan.stage.performers[who].gesture(t, 1e9, "handle", prop=tr.id, hands=hands, **extra)
        return
    pos = _surface_point(plan, set_, spec.get("on", spec.get("at")), t)
    if "at" in spec and "on" in spec:
        dx, dy = spec["at"][:2]
        pos = (pos[0] + dx, pos[1] + dy, pos[2])
    tr.add(t, {"kind": "world", "pos": pos, "yaw": spec.get("yaw", 0.0), "set": set_.id})


def _close_handle(p, prop, t):
    for i, (g0, g1, gname, gp) in enumerate(p.gestures):
        if gname == "handle" and gp.get("prop") == prop and g0 <= t < g1:
            p.gestures[i] = (g0, t, gname, gp)
            # the contacts the hold declared end with it
            p.allow = [(a0, (t if (a0 == g0 and a1 >= 1e8) else a1), m, o, d) for (a0, a1, m, o, d) in p.allow]


def _prop_action(plan, set_, shot, p, a, t):
    pid = a.get("prop")
    tr = plan.stage.props.get(pid)
    if tr is None:
        raise CompileError(f"{shot['id']}: {a['do']} needs a prop the film declares; props: {sorted(plan.stage.props)}")
    do = a["do"]
    st = tr.state_at(t)
    hands = a.get("hands") or ("two" if tr.mode == "two" else "r")
    if do == "pick_up":
        if st is None or st["kind"] != "world":
            raise CompileError(f"{shot['id']}: {p.id} picks up {pid}, but it is not resting anywhere at {t - shot['t0']:.2f}s")
        _check_hold(shot["id"], tr, hands, a.get("spot", "carry"), a.get("point", "up"))
        reach = a.get("reach", 0.45)
        lift = a.get("lift", 0.55)
        # low props: crouch to them (part of the base pose, so the carry follows it)
        grips = tr.grip_world(t)
        sh = p.anchor("shoulder_r", t)
        crouch = a.get("crouch", bool(grips and sh and min(g[2] for g in grips) < sh[2] - 1.2 * H.FIST * p.body.s))
        if crouch:
            p.crouch(t, True, reach)
        p.gesture(t, 1e9, "handle", prop=pid, hands=hands)
        tr.add(t + reach, {"kind": "held", "who": p.id, "hands": hands, "spot": a.get("spot", "carry"), "point": a.get("point", "up")}, blend=lift)
        if crouch:
            p.crouch(t + reach + lift * 0.6, False, 0.45)
        p.events.append((t + reach, "pickup", {"prop": pid}))
        return t + reach + lift
    if do == "put_down":
        if st is None or st["kind"] != "held" or st["who"] != p.id:
            raise CompileError(f"{shot['id']}: {p.id} puts down {pid}, but is not holding it")
        pos = _surface_point(plan, set_, a.get("on"), t)
        dur = a.get("dur", 0.7)
        cur = tr.xf(t)
        cur_yaw = math.degrees(math.atan2(cur[0][1][0], cur[0][0][0])) if cur else math.degrees(p.state["yaw"])
        state = {"kind": "world", "pos": pos, "yaw": a.get("yaw", cur_yaw), "set": set_.id}   # set down as it is held
        if tr.hold == "tool":
            # a tool is laid down flat (its handle axis horizontal), resting on its side
            lo, hi = tr.meta["bbox"]
            state["lie"] = -90.0
            state["pos"] = (pos[0], pos[1], pos[2] + (hi[1] - lo[1]) / 2 * tr.scale + 0.003)
            # the hand goes down to where the tool will lie (a tool follows the fist, so the arm leads)
            p.gesture(t - 0.1, t + dur, "reach", to=(pos[0], pos[1], pos[2] + a.get("reach_lift", 0.18)), dir_blend=True,
                      hand=st.get("hands", "r") if st.get("hands") in ("r", "l") else "r")
        tr.add(t, state, blend=dur)
        # let_go: how long the hands stay on it after it lands (step back first, then drop the arms)
        _close_handle(p, pid, t + dur + a.get("let_go", 0.1))
        p.events.append((t + dur, "putdown", {"prop": pid}))
        return t + dur + 0.3
    if do == "give":
        if st is None or st["kind"] != "held" or st["who"] != p.id:
            raise CompileError(f"{shot['id']}: {p.id} gives {pid}, but is not holding it")
        to = a.get("to")
        if to not in plan.stage.performers:
            raise CompileError(f"{shot['id']}: give needs \"to\": a performer in the scene")
        q = plan.stage.performers[to]
        reach, swap = a.get("reach", 0.6), a.get("swap", 0.6)
        # the hand-over point: between the two chests, at the lower pair of hands
        ca, cb = p.anchor("chest", t), q.anchor("chest", t)
        mid = mx.v_lerp(ca, cb, 0.5)
        lo, hi = tr.meta["bbox"]
        gz = max(g[2] for g in (tr.grips or [(0, 0, 0)])) * tr.scale
        hz = min(p.anchor("shoulder_r", t)[2], q.anchor("shoulder_r", t)[2]) - 0.55 * H.FIST * min(p.body.s, q.body.s)
        pos = (mid[0], mid[1], hz - gz)
        tr.add(t, {"kind": "world", "pos": pos, "yaw": math.degrees(p.state["yaw"]) + st.get("yaw", 0.0), "set": set_.id}, blend=reach)
        qh = a.get("to_hands") or ("two" if tr.mode == "two" else "r")
        _check_hold(shot["id"], tr, qh, a.get("spot", "carry"), a.get("point", "up"))
        q.gesture(t + 0.1, 1e9, "handle", prop=pid, hands=qh, **{"with": p.id})
        # the receiver takes it as it comes: no half-turn of the prop in the air between them
        rel = mx.wrap(p.state["yaw"] - q.state["yaw"] + math.radians(st.get("yaw", 0.0)))
        rel = math.degrees(round(rel / math.pi) * math.pi) if tr.mode == "two" else math.degrees(rel)
        tr.add(t + reach + 0.15, {"kind": "held", "who": to, "hands": qh, "spot": a.get("spot", "carry"), "point": a.get("point", "up"),
                                  "yaw": rel}, blend=swap)
        _close_handle(p, pid, t + reach + 0.3)
        for x, y in ((p, q), (q, p)):
            x.allow.append((t, t + reach + swap + 0.3, "arm_*", y.id + ":arm_*", 0.25))
        p.events.append((t + reach, "handover", {"prop": pid, "to": to}))
        return t + reach + swap + 0.15
    # holding spots and uses (drink, pour, show, read, offer, call, hug_prop, eat)
    if st is None or st["kind"] != "held" or st["who"] != p.id:
        raise CompileError(f"{shot['id']}: {p.id} {do}s {pid}, but is not holding it")
    if do == "hold":
        spot, tilt, dur = a.get("spot", "carry"), a.get("tilt", 0.0), a.get("dur")
    else:
        spot, tilt, dur0 = USE[do]
        dur = a.get("dur", dur0)
        tilt = a.get("tilt", tilt)
    _check_hold(shot["id"], tr, st.get("hands", hands), spot, st.get("point", "up"))
    blend = a.get("blend", 0.45)
    back = dict(st)
    tr.add(t, dict(st, spot=spot), blend=blend)
    if tilt:
        tr.tilt(t + blend * 0.6, tilt, blend)
    if dur:
        if tilt:
            tr.tilt(t + dur - blend, 0.0, blend)
        tr.add(t + dur, back, blend=blend)
        return t + dur + blend
    return t + blend


# Hug contact by relative height, from the 14 hugs in One Hug Left and Three Words (every one
# tuned by hand to these values): the taller actor holds high, around the head and shoulders,
# leaning in and looking down; the shorter holds low, around the hips, head turned to the side.
# Anything the screenplay states wins. Similar heights (no film has one yet) keep the old
# generic defaults, so that case is still the screenplay's to tune.
HUG_TALLER = dict(at="head", lift=0.12, lean=0.04, head_pitch=-0.08, head_turn=0.45)
HUG_SHORTER = dict(at="hips", lift=0.12, head_turn=-1.0)
HUG_HEIGHT_GAP = 0.15  # metres; below this the pair counts as the same height


def hug_defaults(me, partner):
    """Mechanical defaults for a hug's contact, chosen by the two bodies' heights."""
    dh = me.body.height - partner.body.height
    if abs(dh) < HUG_HEIGHT_GAP:
        return {}
    return dict(HUG_TALLER if dh > 0 else HUG_SHORTER)


def load_screenplay(path):
    return json.loads(Path(path).read_text())


def load_timing(episode_dir):
    p = Path(episode_dir) / "voice" / "timing.json"
    if p.exists():
        return json.loads(p.read_text())
    return None
