"""Environment dressing by zones and rules. Pure Python.

A set declares its zones (kit/sets.py `Set.zone`): a sidewalk strip, a front yard, a lawn, a
kitchen floor, a counter top, each a rectangle of one kind (library/ZONES) with the areas inside it
that must stay clear (a garden path, a doorway). A screenplay asks for a density instead of
placing objects by hand:

    "dress": {"town_street": {"density": "busy", "seed": 3},
              "granny_house": {"density": "normal", "zones": ["yard_l", "yard_r"]},
              "house_kitchen": {"density": "sparse"}}

The old form, a list of models at absolute coordinates, still works and can sit beside it
({"set": [{"model": "trash_can", "at": [x, y]}]} or {"set": {"density": ..., "items": [...]}}).

Rules, from each model's library metadata (kit/library.py, Phase 4): a model goes only where its
`placement` says (its zone kinds, floor or surface, indoors or outdoors, the film's style), turned
and scaled within its range, with its clearance kept from the set's solids, from every other dressed
thing, from marks and seats, and from the zone's keep-clear areas; it prefers to stand `near` the
tags it likes. Everything is seeded: the same seed gives the same set.

After the action is staged, the dresser keeps clear what the film needs: anything a person or a
moving prop passes through, and anything standing between a shot's camera and its attention target
(kit/intent.py), is taken away again (plan.notes says what and why). With `"foreground": "auto"`
(the default for normal and busy) it also puts one zone-appropriate piece in the foreground of each
shot whose intent allows it and whose frame has none (a per-shot cheat, kit/direction.py).

Background life, off by default: `"life": {"walkers": 2, "sitters": 1}` adds extras who stroll
along the set's walkable zones or sit on free seats, scene by scene. They are actors like any other
(QC checks them).
"""

import math
import random

from . import library as lib
from . import mathx as mx
from .geom import element_obb, overlap_depth, segment_hits_obb

DENSITY = {"sparse": 0.012, "normal": 0.035, "busy": 0.07}     # things per square metre of zone
MAX_PER_ZONE = {"sparse": 2, "normal": 8, "busy": 16}
MARK_CLEAR = 0.9          # metres kept free round a mark or a seat (someone stands or sits there)
TRIES = 14                # positions tried per thing; the best scoring valid one is kept
PATH_CLEAR = 0.35         # metres either side of where anyone walks
LIFE_PRESETS = ("mom_warm", "dad_tired", "grandpa_kind", "teacher_ms_lin", "nurse_rosa", "builder_bo", "teen_maya", "chef_marco")
FG_SIZES = ("ms", "fs", "ws", "ews", "two", "ots")
FG_MAX_H = 3.6            # a foreground piece no taller than this (a lamp post, not an oak)


def spec_of(sp, sid):
    """(rules dict or None, hand list) of the screenplay's dressing for one set."""
    d = (sp.get("dress") or {}).get(sid)
    if d is None:
        return None, []
    if isinstance(d, list):
        return None, d
    return d, list(d.get("items", []))


def _hand(plan, s, sid, items):
    for i, d in enumerate(items):
        if "model" not in d or "at" not in d:
            raise ValueError(f"dress {sid}[{i}]: needs \"model\" and \"at\": [x, y]")
        lib.model(d["model"])
        name = d.get("name") or f"dress{i}.{d['model']}"
        x, y = d["at"][:2]
        lib.place_model(s, name, d["model"], x, y, d.get("z", 0.0), d.get("yaw", 0.0), d.get("scale", 1.0),
                        variant=d.get("variant"), **({"sway": d["sway"]} if "sway" in d else {}))


def dress_sets(plan, sp):
    """Dress every set the screenplay asks for (before navigation is built): hand items, then zones."""
    plan.dressed = getattr(plan, "dressed", {})
    for sid in (sp.get("dress") or {}):
        if sid not in plan.sets:
            raise ValueError(f"dress: set '{sid}' is not used by any scene (sets: {sorted(plan.sets)})")
        rules, hand = spec_of(sp, sid)
        s = plan.sets[sid]
        _hand(plan, s, sid, hand)
        if rules:
            plan.dressed[sid] = dict(rules=rules, items=_dress_zones(plan, s, rules, sp))


# ---------------------------------------------------------------------- zones
def _rect_area(r):
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def _in_rect(x, y, r, pad=0.0):
    return r[0] - pad <= x <= r[2] + pad and r[1] - pad <= y <= r[3] + pad


def candidates(s, zone, style="blocky"):
    """Library models a zone may hold, by its metadata."""
    exterior = s.kind == "exterior"
    out = []
    for mid in lib.query(zone=zone["kind"]):
        m = lib.model(mid)
        pl = m["placement"]
        if m.get("style") not in (style, "any") or m.get("rig") or m["category"] in ("creature", "accessory"):
            continue
        if zone.get("z", 0.0) > 0.05:
            if pl["on"] != "surface":
                continue
        elif pl["on"] != "floor" or m.get("surface") is not None:
            continue        # (tables, stoves, sinks, beds are the set designer's: not scattered by a dresser)
        if (exterior and not pl["outdoor"]) or (not exterior and not pl["indoor"]):
            continue
        if m["category"] == "vehicle" and zone["kind"] != "road":
            continue
        out.append(mid)
    return out


def _footprint(mid, x, y, z, yaw, scale, pad=0.0):
    from .direction import model_box
    from .rig import OBB
    b = model_box(mid, (x, y, z), yaw, scale)
    return OBB(b.name, b.centre, b.axes, (b.half[0] + pad, b.half[1] + pad, b.half[2]))


def _dress_zones(plan, s, rules, sp):
    density = rules.get("density", "normal")
    if density not in DENSITY:
        raise ValueError(f"dress {s.id}: density '{density}' is not one of {', '.join(DENSITY)}")
    names = rules.get("zones") or sorted(s.zones)
    bad = [z for z in names if z not in s.zones]
    if bad:
        raise ValueError(f"dress {s.id}: no zones {bad} (the set has: {sorted(s.zones) or 'none; declare them in kit/sets*.py'})")
    seed = rules.get("seed", 0)
    style = sp.get("style_tag") or "blocky"
    ox, oy, oz = s.offset
    solids = [b for b in (element_obb(e, s.offset) for e in s.elements if e.get("solid")) if b is not None]
    keep = [(r[0] + ox, r[1] + oy, r[2] + ox, r[3] + oy) for r in list(s.keep_clear) + [tuple(k) for k in rules.get("keep", [])]]
    spots = [s.world((m[0], m[1])) for m in s.marks.values()] + [s.world((st["x"], st["y"])) for st in s.seats.values()]
    placed = []      # (name, mid, OBB padded by its clearance, tags)
    for zi, zname in enumerate(names):
        z = s.zones[zname]
        pool = candidates(s, z, style)
        if not pool:
            plan.notes.append(f"dress {s.id}: zone {zname} ({z['kind']}) has no library models that fit it")
            continue
        rng = random.Random(f"{s.id}:{zname}:{seed}")
        n = min(MAX_PER_ZONE[density], max(1 if density != "sparse" or _rect_area(z["rect"]) > 6 else 0,
                                           round(_rect_area(z["rect"]) * DENSITY[density] * rng.uniform(0.8, 1.2))))
        r = z["rect"]
        wr = (r[0] + ox, r[1] + oy, r[2] + ox, r[3] + oy)
        zkeep = [(k[0] + ox, k[1] + oy, k[2] + ox, k[3] + oy) for k in z.get("keep", ())]
        for k in range(n):
            mid = rng.choice(pool)
            m = lib.model(mid)
            pl = m["placement"]
            best = None
            for _ in range(TRIES):
                scale = round(rng.uniform(*pl["scale"]), 3)
                yaw = z["facing"] + rng.choice((0, 0, 180)) if z.get("facing") is not None else rng.uniform(0, 360)
                yaw = round(yaw + rng.uniform(-12, 12), 1)
                x = rng.uniform(wr[0], wr[2])
                y = rng.uniform(wr[1], wr[3])
                zz = oz + z.get("z", 0.0)
                box = _footprint(mid, x, y, zz, yaw, scale)
                corners = box.corners()
                if not all(_in_rect(c[0], c[1], wr, 0.05) for c in corners):
                    continue
                padded = _footprint(mid, x, y, zz, yaw, scale, pl["clearance"])
                if any(_in_rect(c[0], c[1], kr) for kr in keep + zkeep for c in padded.corners()[::2]) or \
                        any(_in_rect(x, y, kr, pl["clearance"]) for kr in keep + zkeep):
                    continue
                if any(overlap_depth(box, b) > 0.01 for b in solids):
                    continue
                if any(overlap_depth(padded, q[2]) > 0.0 for q in placed):
                    continue
                if any(math.dist((x, y), sp_) < MARK_CLEAR + max(box.half[0], box.half[1]) for sp_ in spots):
                    continue
                # prefer standing near what it likes, away from what it avoids
                score = rng.random() * 0.1
                for q in placed:
                    d = math.dist((x, y), q[2].centre[:2])
                    if d < 3.5:
                        score += sum(1 for t in pl.get("near", []) if t in q[3] or t in q[1])
                        score -= 2 * sum(1 for t in pl.get("avoid", []) if t in q[3] or t in q[1])
                if best is None or score > best[0]:
                    best = (score, x, y, zz, yaw, scale, padded)
            if best is None:
                continue
            _, x, y, zz, yaw, scale, padded = best
            name = f"dz{zi}{k}_{zname}_{mid}"
            lib.place_model(s, name, mid, x - ox, y - oy, zz - oz, yaw, scale, variant=None)
            placed.append((name, mid, padded, set(m.get("tags", []))))
            solids += [b for b in (element_obb(e, s.offset) for e in s.elements if e["name"].startswith(name + ".") and e.get("solid"))
                       if b is not None]
    return [dict(name=q[0], model=q[1]) for q in placed]


def remove(plan, s, name, why):
    """Take one dressed thing out of a set again (with its collision boxes, points and seats)."""
    s.elements = [e for e in s.elements if not (e["name"] == name or e["name"].startswith(name + "."))]
    for k in [k for k in s.points if k.startswith(name + ".")]:
        del s.points[k]
    for k in [k for k in s.seats if k.startswith(name + ".")]:
        del s.seats[k]
    plan.__dict__.pop("_visible_boxes", None)
    d = plan.dressed.get(s.id)
    if d:
        d["items"] = [i for i in d["items"] if i["name"] != name]
        d.setdefault("removed", []).append(dict(name=name, why=why))
    plan.notes.append(f"dress {s.id}: took out {name} ({why})")


def _items(plan, s):
    out = []
    for it in plan.dressed.get(s.id, {}).get("items", []):
        e = next((e for e in s.elements if e["name"] == it["name"]), None)
        if e is not None:
            out.append((it["name"], _footprint(it["model"], e["origin"][0] + s.offset[0], e["origin"][1] + s.offset[1],
                                               e["origin"][2] + s.offset[2], e.get("rot", 0.0), e.get("scale", 1.0))))
    return out


def keep_paths_clear(plan):
    """After the action is staged: nothing dressed may stand where someone walks or a prop travels."""
    for sid in list(getattr(plan, "dressed", {})):
        s = plan.sets[sid]
        items = _items(plan, s)
        if not items:
            continue
        t, end = 0.0, plan.duration
        while t <= end and items:
            for cid, p in plan.stage.performers.items():
                b = p.base(t)
                if b is None or b.get("where") != sid:
                    continue
                for name, box in list(items):
                    from .rig import OBB
                    fat = OBB(box.name, box.centre, box.axes, (box.half[0] + PATH_CLEAR, box.half[1] + PATH_CLEAR, box.half[2] + 2))
                    from .geom import point_in_obb
                    if point_in_obb((b["root"][0], b["root"][1], box.centre[2]), fat, 0.0):
                        remove(plan, s, name, f"{cid} passes there at {t:.1f}s")
                        items = [i for i in items if i[0] != name]
                # a body standing still reaches further than its root: arms, a reaction, a turn
                po = p.pose(t)
                if po is None or not items:
                    continue
                from .rig import part_boxes
                parts = list(part_boxes(p.body, po["mats"]).values())
                for name, box in list(items):
                    if any(overlap_depth(pb, box) > 0.0 for pb in parts):
                        remove(plan, s, name, f"{cid} stands there at {t:.1f}s")
                        items = [i for i in items if i[0] != name]
            for pid, tr in plan.stage.props.items():
                if tr.where(t) != sid or tr.holder(t):
                    continue
                for pb in tr.obbs(t):
                    for name, box in list(items):
                        if overlap_depth(pb, box) > 0.0:
                            remove(plan, s, name, f"{pid} passes there at {t:.1f}s")
                            items = [i for i in items if i[0] != name]
            t += 0.1


def sightline_hits(plan, shot):
    """Dressed things standing between the shot's camera and its attention target(s)."""
    from .camera import at as cam_at
    from . import intent
    s = plan.sets[shot["set"]]
    items = _items(plan, s)
    if not items or not shot.get("camera"):
        return []
    it = intent.of(shot["spec"])
    targets = it["targets"] if it else (shot["camera"].get("subjects") or [])
    hits = []
    for u in (0.05, shot["cam"].get("key", 0.6), 0.95):
        t = shot["t0"] + (shot["t1"] - shot["t0"]) * u
        loc = cam_at(shot["camera"], t)[0]
        for tg in targets:
            p = intent.target_point(plan, shot, tg, t, shot["camera"]["size"])
            if p is None:
                continue
            q = mx.v_lerp(p, loc, 0.04)
            for name, box in items:
                if name not in hits and segment_hits_obb(loc, q, box, shrink=0.01):
                    hits.append(name)
    return hits


def keep_sightlines(plan):
    """After the cameras are solved: no dressed thing hides a shot's attention target."""
    for shot in plan.shots:
        if shot["set"] not in getattr(plan, "dressed", {}):
            continue
        for name in sightline_hits(plan, shot):
            remove(plan, plan.sets[shot["set"]], name, f"it hides the attention target of {shot['id']}")


def auto_foreground(plan):
    """One zone-appropriate piece in the foreground of each shot that has none and whose intent allows it."""
    from .direction import frame_density, solve_cheat
    from . import intent
    for k, shot in enumerate(plan.shots):
        d = getattr(plan, "dressed", {}).get(shot["set"])
        if not d or not shot.get("camera"):
            continue
        rules = d["rules"]
        if rules.get("foreground", "auto" if rules.get("density", "normal") != "sparse" else "off") != "auto":
            continue
        if shot["camera"]["size"] not in FG_SIZES or intent.excuses(shot["spec"]):
            continue
        if any(x["shot"] == shot["id"] for x in plan.dressing):
            continue            # the screenplay's own cheats for this shot stand (one that fits nowhere does not)
        it = intent.of(shot["spec"])
        if it and it.get("space") in ("negative", "open"):
            continue
        if frame_density(plan, shot)["layers"]["fg"]:
            continue
        s = plan.sets[shot["set"]]
        pool = sorted({m for z in s.zones.values() for m in candidates(s, z) if lib.model(m)["size"][2] <= FG_MAX_H
                       and not lib.model(m).get("seats")})
        if not pool:
            continue
        rng = random.Random(f"{shot['id']}:{rules.get('seed', 0)}")
        rng.shuffle(pool)
        place = "fg_left" if (k + rules.get("seed", 0)) % 2 else "fg_right"
        for mid in pool[:4]:
            got, why = solve_cheat(plan, shot, {"model": mid, "place": place}, f"auto{k}")
            if got:
                got["auto"] = True
                plan.dressing.append(got)
                break


# ---------------------------------------------------------------------- background life
LIFE_CLEAR = 1.4           # metres an extra keeps from anywhere a lead goes in that scene


def lead_paths(sp):
    """{scene id: [(x, y) set-local]} where the screenplay's own cast goes in each scene: the film
    staged once without extras or cameras (so life can keep out of the way)."""
    import json
    from .layout import compile_plan
    bare = json.loads(json.dumps(sp))
    for d in (bare.get("dress") or {}).values():
        if isinstance(d, dict):
            d.pop("life", None)
    plan = compile_plan(bare, None, solve_cameras=False)
    out = {}
    starts = {}
    for sh in plan.shots:
        starts.setdefault(sh["scene"], [sh["t0"], sh["t1"]])[1] = sh["t1"]
    for sc, (t0, t1) in starts.items():
        sid = next(s["set"] for s in plan.shots if s["scene"] == sc)
        ox, oy, _ = plan.sets[sid].offset
        pts = []
        t = t0
        while t <= t1:
            for p in plan.stage.performers.values():
                b = p.base(t)
                if b is not None and b.get("where") == sid:
                    pts.append((b["root"][0] - ox, b["root"][1] - oy))
            for tr in plan.stage.props.values():
                x = tr.xf(t)
                if x is not None and tr.where(t) == sid:
                    pts.append((x[1][0] - ox, x[1][1] - oy))
            t += 0.2
        out[sc] = pts
    return out


def _seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay or 1e-9
    u = mx.clamp(((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2)
    return math.hypot(p[0] - a[0] - u * ax, p[1] - a[1] - u * ay)


def add_life(sp):
    """A copy of the screenplay with background extras for every set whose dressing asks for life:
    walkers stroll along its walkable zones, sitters take its free seats, scene by scene, each kept
    LIFE_CLEAR from wherever the film's own cast and props go in that scene."""
    import json
    from . import sets as setlib
    want = {sid: d["life"] for sid, d in (sp.get("dress") or {}).items() if isinstance(d, dict) and d.get("life")}
    if not want:
        return sp
    paths = lead_paths(sp)
    sp = json.loads(json.dumps(sp))
    n = 0
    for sid, life in want.items():
        s = setlib.load(sid)
        bx0, by0, bx1, by1 = s.bounds          # people walk only where navigation reaches: inside the set's bounds
        lanes = []
        for zn, z in sorted(s.zones.items()):
            r = z["rect"]
            r = (max(r[0], bx0 + 0.5), max(r[1], by0 + 0.5), min(r[2], bx1 - 0.5), min(r[3], by1 - 0.5))
            if z["kind"] in ("sidewalk", "path", "lawn", "yard", "room") and z.get("z", 0.0) == 0.0 and r[2] - r[0] > 2.5 and r[3] - r[1] > 0.6:
                lanes.append(dict(z, rect=r))
        rng = random.Random(f"life:{sid}:{life.get('seed', 0)}")
        for sc in sp["scenes"]:
            if sc["set"] != sid:
                continue
            lead = paths.get(sc["id"], [])
            used = json.dumps(sc)
            dur = sum(sh.get("dur", 2.5) for sh in sc["shots"]) + 2.0
            first = sc["shots"][0].setdefault("act", [])
            k = 0
            for i in range(life.get("walkers", 0)):
                # a lane along a zone's long axis, at the first offset across it that keeps clear of the leads
                got = None
                for z in lanes[i % max(1, len(lanes)):] + lanes[:i % max(1, len(lanes))]:
                    r = z["rect"]
                    long_x = (r[2] - r[0]) >= (r[3] - r[1])
                    lo_, hi_ = (r[1], r[3]) if long_x else (r[0], r[2])
                    a, b = (r[0] + 1.0, r[2] - 1.0) if long_x else (r[1] + 1.0, r[3] - 1.0)
                    for frac in (0.5, 0.25, 0.75, 0.1, 0.9):
                        c = lo_ + (hi_ - lo_) * frac
                        span = min((b - a) * rng.uniform(0.35, 0.6), 0.8 * 0.8 * max(1.0, dur - 1.5))   # a leg it has time to walk
                        start = rng.uniform(a, b - span)
                        pts = [[start, c], [start + span, c]] if long_x else [[c, start], [c, start + span]]
                        if all(_seg_dist(q, pts[0], pts[1]) > LIFE_CLEAR for q in lead):
                            got = [[round(v, 2) for v in q] for q in pts]
                            break
                    if got:
                        break
                if not got:
                    continue
                # the dresser keeps the lane free (rules "keep": set-local rects)
                xs, ys = sorted((got[0][0], got[1][0])), sorted((got[0][1], got[1][1]))
                sp["dress"][sid].setdefault("keep", []).append([xs[0] - 0.8, ys[0] - 0.8, xs[1] + 0.8, ys[1] + 0.8])
                cid = f"life_{sid}_{i}"
                sp["cast"].setdefault(cid, {"preset": LIFE_PRESETS[(n + i) % len(LIFE_PRESETS)], "extra": True})
                dx, dy = got[1][0] - got[0][0], got[1][1] - got[0][1]
                sc.setdefault("cast", {})[cid] = {"at": got[0], "yaw": round(math.degrees(math.atan2(dx, -dy)), 1)}
                first.append({"who": cid, "t": 0.0, "do": "stroll", "between": got, "dur": dur, "pause": 1.2, "speed": 0.8})
                k += 1
            free = [nm for nm in sorted(s.seats) if nm not in used
                    and all(math.dist(q, (s.seats[nm]["x"], s.seats[nm]["y"])) > LIFE_CLEAR + 0.4 for q in lead)]
            for j in range(min(life.get("sitters", 0), len(free))):
                cid = f"life_{sid}_s{j}"
                sp["cast"].setdefault(cid, {"preset": LIFE_PRESETS[(n + 3 + j) % len(LIFE_PRESETS)], "extra": True})
                sc.setdefault("cast", {})[cid] = {"seat": free[j]}
                st = s.seats[free[j]]
                sp["dress"][sid].setdefault("keep", []).append([st["x"] - 1.0, st["y"] - 1.0, st["x"] + 1.0, st["y"] + 1.0])
            n += k
    return sp
