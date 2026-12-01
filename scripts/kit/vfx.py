"""Effects that follow from what happens (pure Python, run at the end of compile_plan).

A film that sets `"vfx": "auto"` (new films do) gets an effect on every beat that calls for
one, without writing each by hand:

- marks on a change of face: a comic "!" on shock or surprise, "?" on confusion, a sweat drop
  on nerves or effort, an anger mark on anger, hearts on love (one per person per shot);
- a whoosh trail behind anything thrown, flung or tumbling (a prop "move" with an arc or a
  spin, a struck ball);
- dust where a flung prop lands on another;
- speed lines on fast riders, sprinters and animals at a gallop.

`"vfx": {"auto": true, "off": ["marks", "trails", "landing", "speed"]}` turns kinds off.
Any action can also ask for a mark by hand: `"mark": "!"` (or "?", "sweat", "anger", "hearts",
"zzz", "stars", "sparkle"), placed beside the actor's head; `"mark": false` on an action that
changes the face keeps the automatic mark off it.
"""

import math

from .acting import expr_name

MARKS = {"!": "exclaim", "?": "question", "sweat": "sweat_drop", "anger": "anger_mark", "hearts": "hearts",
         "zzz": "zzz", "stars": "dizzy_stars", "sparkle": "magic_sparkle", "impact": "impact_star"}
MARK_DUR = {"exclaim": 0.9, "question": 1.2, "sweat_drop": 1.4, "anger_mark": 1.3, "hearts": 1.6, "zzz": 2.0,
            "dizzy_stars": 1.6, "magic_sparkle": 1.0, "impact_star": 0.35}
EXPR_MARKS = (
    ("exclaim", {"shock", "surprise", "gasp", "realise", "horror"}),
    ("question", {"confused", "suspicious"}),
    ("sweat_drop", {"nervous", "worried", "embarrassed", "exhausted", "pained", "relieved", "scared"}),
    ("anger_mark", {"angry", "furious", "annoyed"}),
    ("hearts", {"in_love"}),
)
KINDS = ("marks", "trails", "landing", "speed")


def settings(sp):
    v = sp.get("vfx")
    if v in (None, False, "off"):
        return None
    if v in (True, "auto"):
        v = {"auto": True}
    if not isinstance(v, dict) or not v.get("auto"):
        return None
    off = set(v.get("off", ()))
    bad = off - set(KINDS)
    if bad:
        raise ValueError(f"vfx off: unknown kind(s) {sorted(bad)} (valid: {', '.join(KINDS)})")
    return {k: k not in off for k in KINDS}


def mark_fx(kind, who, t, set_id, shot_id, scale=1.0):
    k = MARKS.get(kind, kind)
    return dict(kind=k, t=round(t, 4), dur=MARK_DUR.get(k, 1.0), at=f"{who}.top", who=who, set=set_id,
                color=None, to=None, scale=scale, shot=shot_id, auto=True)


def _add(plan, fx):
    plan.fx.append(fx)


def _near(plan, who, kinds, t, window=0.6):
    return any(f.get("who") == who and f["kind"] in kinds and abs(f["t"] - t) < window for f in plan.fx)


def auto(plan, sp):
    """Append the automatic effects to plan.fx. Returns how many were added."""
    on = settings(sp)
    if not on:
        return 0
    n0 = len(plan.fx)
    scene_starts = {}
    for s in plan.shots:
        scene_starts.setdefault(s["scene"], s["t0"])
    starts = sorted(scene_starts.values())

    def shot_at(t):
        sh = plan.shot_at(t)
        return sh if sh and sh["t0"] - 1e-6 <= t < sh["t1"] else None

    if on["marks"]:
        marked = set()
        for cid, p in plan.stage.performers.items():
            prev = None
            for (t, e) in p.faces:
                name = expr_name(e).split("+")[0]
                changed = name != prev
                prev = name
                if not changed or any(abs(t - s0) < 0.05 for s0 in starts):
                    continue
                kind = next((k for k, names in EXPR_MARKS if name in names), None)
                sh = shot_at(t)
                if kind is None or sh is None or p.where(t) is None or (cid, sh["id"]) in marked:
                    continue
                if _near(plan, cid, set(MARKS.values()), t) or any(w == cid and abs(t - tt) < 0.05 for w, tt in plan.no_marks):
                    continue
                marked.add((cid, sh["id"]))
                _add(plan, mark_fx(kind, cid, t + 0.04, sh["set"], sh["id"], scale=p.body.k))

    # dust where a flung or thrown thing comes down, and where a knocked-over thing hits the
    # ground: read from the film's one list of moments (kit/choreo.py), like foley and shakes
    lands = landings(plan) if on["landing"] else []
    for pid, tr in plan.stage.props.items():
        segs = tr.segs
        for i, (t0, _, st) in enumerate(segs):
            sh = shot_at(t0)
            if sh is None:
                continue
            if st["kind"] == "path":
                dur = st["t1"] - st["t0"]
                dist = math.dist(st["p0"], st["p1"])
                flung = st.get("arc", 0.0) > 0.05 or abs(st.get("spin", 0.0)) > 30
                if on["trails"] and flung and dur >= 0.2:
                    _add(plan, dict(kind="whoosh_trail", t=round(t0, 4), dur=round(dur + 0.3, 4), at=pid, who=None, set=sh["set"],
                                    color=None, to=None, scale=max(0.6, tr.scale), shot=sh["id"], auto=True))
                for mo in lands:
                    if mo["who"] == pid and mo["seg"] is st and shot_at(mo["t"]) is not None:
                        _add(plan, dict(kind="dust_puff", t=round(mo["t"], 4), dur=0.6, at=pid, who=None, set=sh["set"],
                                        color=None, to=None, scale=mo["scale"], shot=shot_at(mo["t"])["id"], auto=True))
                if on["speed"] and tr.creature is not None and dur > 0 and dist / dur >= 3.0:
                    _add(plan, dict(kind="speed_lines", t=round(t0, 4), dur=round(dur, 4), at=pid, who=None, set=sh["set"],
                                    color=None, to=None, scale=0.45, shot=sh["id"], auto=True))
            elif st["kind"] == "topple":
                for mo in lands:
                    if mo["who"] == pid and mo["seg"] is st and shot_at(mo["t"]) is not None:
                        _add(plan, dict(kind="dust_puff", t=round(mo["t"], 4), dur=0.6, at=pid, who=None, set=sh["set"],
                                        color=None, to=None, scale=mo["scale"], shot=shot_at(mo["t"])["id"], auto=True))
            elif st["kind"] == "flight" and on["trails"]:
                _add(plan, dict(kind="whoosh_trail", t=round(t0, 4), dur=1.0, at=pid, who=None, set=sh["set"],
                                color=None, to=None, scale=max(0.6, tr.scale), shot=sh["id"], auto=True))

    if on["speed"]:
        for cid, p in plan.stage.performers.items():
            for seg in p.segments:
                dur = seg.t1 - seg.t0
                if dur < 0.4:
                    continue
                if seg.kind == "ride":
                    v = seg.data["cum"][-1] / dur
                elif seg.kind == "walk" and seg.data.get("run"):
                    v = seg.data["walk"].L / dur
                else:
                    continue
                sh = shot_at(seg.t0)
                if v >= 3.2 and sh is not None:
                    _add(plan, dict(kind="speed_lines", t=round(seg.t0, 4), dur=round(dur, 4), at=f"{cid}.chest", who=cid,
                                    set=sh["set"], color=None, to=None, scale=p.body.k, shot=sh["id"], auto=True))
    return len(plan.fx) - n0


def landings(plan):
    """Moments a prop comes down hard: a flung move ending on another prop, a throw landing on the
    ground, a knocked-over thing hitting the floor. [{t, who, scale}] from plan.moments/knocks."""
    out = []
    for mo in getattr(plan, "moments", ()):
        if mo["moment"] != "land" or mo["who"] not in plan.stage.props:
            continue
        tr = plan.stage.props[mo["who"]]
        seg = next((st for (t0, _, st) in tr.segs if st["kind"] == "path" and abs(st["t1"] - mo["t"]) < 0.05), None)
        if seg is None:
            continue
        flung = seg.get("arc", 0.0) > 0.05 or abs(seg.get("spin", 0.0)) > 30
        after = tr.state_at(mo["t"] + 0.01)
        if flung and after is not None and (after["kind"] == "on" or (seg.get("thrown") and after["kind"] == "world")):
            out.append(dict(t=mo["t"], who=mo["who"], scale=0.6, seg=seg))
    for k in getattr(plan, "knocks", ()):
        if k["kind"] == "topple":
            st = plan.stage.props[k["prop"]].state_at(k["t"] + 0.01)
            out.append(dict(t=k["t"] + st["dur"], who=k["prop"], scale=0.7, seg=st))
    out.sort(key=lambda m: m["t"])
    return out
