"""Direction: what is in each frame and where it stands, as a director plans it. Pure Python.

A film's frames looked empty because nothing decided what fills them: the camera solver finds a
clear view of a face and the set is whatever the set library built. This module is that missing
decision, in four parts:

  dress_sets(plan, sp)   the film's own set dressing, screenplay "dress": {set_id: [{"model":
                         "trash_can", "at": [x, y], "yaw": 90, "scale": 1, "z": 0}]}. Placed with
                         library.place_model, so navigation, QC and the camera all see it.
  place_cheats(plan)     per-shot "cheats" a director adds for one angle only, shot "frame":
                         [{"model": "lamp_post", "place": "fg_left"}]. Places: fg_left, fg_right
                         (near the lens at the frame's edge: depth), bg_left, bg_right, bg_centre
                         (behind the subject: life). Each is placed where it fits: not in a wall,
                         a path or a person, and never between the lens and a subject's eyes.
  frame_density(...)     rays through a 9x16 grid of the frame at the shot's key moment: how
                         much of it is sky or bare surface, how many distinct things it shows and
                         at which depths (foreground, subject, background).
  blocking_svg(...)      the floor plan of a scene, drawn from above: the set, who walks where
                         (paths, start and end), what moves, and every camera with its field of
                         view. `studio.py blocking SLUG` writes one per scene.

These are measurements and placements, not taste: the director still looks at the board.
"""

import math

from . import mathx as mx
from . import library as lib
from .camera import at as cam_at, hfov, vfov
from .geom import element_obb, overlap_depth, ray_obb, segment_hits_obb
from .rig import OBB, part_boxes

PLACES = ("fg_left", "fg_right", "bg_left", "bg_right", "bg_centre")
GRID = (9, 16)          # rays across, down: one per 120 px of a 1080x1920 frame
FAR = 80.0              # metres: a ray that hits nothing nearer is sky
SURFACE_M = 3.0         # a set element this long or longer (not a model) is a bare surface: wall, road, roof
EMPTY_BARE = 0.60       # a frame more than this much sky or bare surface...
EMPTY_THINGS = 6        # ...that shows fewer distinct things than this reads as empty
BARE_MAX = 0.78         # and past this much, however many small things it shows
NO_DENSITY = ("insert", "ecu", "pov")


# ---------------------------------------------------------------------- film set dressing
def dress_sets(plan, sp):
    """Moved to kit/dressing.py (zones and rules beside the old hand list); kept for old callers."""
    from .dressing import dress_sets as _d
    return _d(plan, sp)


# ---------------------------------------------------------------------- per-shot cheats
def model_box(mid, pos, yaw_deg, scale=1.0):
    """World OBB of a library model standing at pos (footprint centre on the floor), turned by yaw."""
    meta = lib.model(mid)
    lo, hi = meta["bbox"]
    yaw = math.radians(yaw_deg)
    c, s = math.cos(yaw), math.sin(yaw)
    mid_ = [(lo[i] + hi[i]) / 2 * scale for i in range(3)]
    centre = (pos[0] + c * mid_[0] - s * mid_[1], pos[1] + s * mid_[0] + c * mid_[1], pos[2] + mid_[2])
    half = tuple((hi[i] - lo[i]) / 2 * scale for i in range(3))
    return OBB(mid, centre, [(c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)], half)


def _frame_basis(loc, aim):
    fwd = mx.v_norm(mx.v_sub(aim, loc))
    right = mx.v_norm(mx.v_cross(fwd, (0, 0, 1)))
    up = mx.v_cross(right, fwd)
    return fwd, right, up


def _key_t(shot):
    return shot["t0"] + (shot["t1"] - shot["t0"]) * shot["cam"].get("key", 0.6)


def _floor_z(plan, shot, t):
    subs = shot["camera"].get("subjects") or []
    for s in subs:
        p = plan.stage.performers.get(s)
        b = p.base(t) if p else None
        if b:
            return b["floor"]
    return plan.sets[shot["set"]].offset[2]


def _cheat_fits(plan, shot, box, samples):
    """Why a cheat may not stand here (None: it fits)."""
    set_ = plan.sets[shot["set"]]
    for e in set_.elements:
        if not e.get("solid"):
            continue
        b = element_obb(e, set_.offset)
        if b is not None and overlap_depth(box, b) > 0.03:
            return f"inside '{e['name']}'"
    for t, loc, _aim in samples:
        from .geom import point_in_obb
        if point_in_obb(loc, box, 0.15):
            return "the lens is inside it"
        for cid, p in plan.stage.performers.items():
            pose = p.pose(t)
            if pose is None or pose.get("where") != shot["set"]:
                continue
            for b in part_boxes(p.body, pose["mats"]).values():
                if overlap_depth(box, b) > 0.0:
                    return f"in {cid}'s way"
            if cid in shot["camera"].get("subjects", []):
                eyes = mx.v_lerp(pose["points"]["eyes"], loc, 0.05)
                if segment_hits_obb(loc, eyes, box, shrink=0.02):
                    return f"between the lens and {cid}'s eyes"
        for pid, tr in plan.stage.props.items():
            if tr.where(t) == shot["set"] and any(overlap_depth(box, b) > 0.0 for b in tr.obbs(t)):
                return f"in {pid}'s way"
    return None


def _in_view(box, loc, aim, lens, place):
    """Why a cheat would not read in the frame at the key moment (None: it does): sample points
    through its box; a foreground piece must reach into the frame (not fill it), a background one
    must stand mostly inside it."""
    from .camera import project
    fr = (-0.9, -0.45, 0.0, 0.45, 0.9)
    n = inside = 0
    for a in fr:
        for b in fr:
            for c in fr:
                p = mx.v_add(box.centre, mx.v_add(mx.v_scale(box.axes[0], a * box.half[0]),
                                                  mx.v_add(mx.v_scale(box.axes[1], b * box.half[1]), mx.v_scale(box.axes[2], c * box.half[2]))))
                pr = project(loc, aim, lens, p)
                n += 1
                if pr is not None and 0.0 < pr[0] < 1.0 and 0.0 < pr[1] < 1.0:
                    inside += 1
    share = inside / n
    if place.startswith("fg"):
        return None if share >= 0.12 else "outside the frame"
    return None if share >= 0.4 else "outside the frame"


def solve_cheat(plan, shot, it, k):
    """Place one per-shot cheat {"model", "place", "dist", "yaw", "scale", "variant"} where it fits and
    reads at the key moment. Returns (dressing dict, None) or (None, why it fits nowhere)."""
    sol = shot["camera"]
    tk = _key_t(shot)
    loc, aim, lens = cam_at(sol, tk)
    fwd, right, _ = _frame_basis(loc, aim)
    flat = mx.v_norm((fwd[0], fwd[1], 0.0))
    rflat = (flat[1], -flat[0], 0.0)
    D = max(1.0, math.hypot(aim[0] - loc[0], aim[1] - loc[1]))
    tx = math.tan(hfov(lens) / 2)
    floor = _floor_z(plan, shot, tk)
    samples = []
    for i in range(5):
        t = shot["t0"] + (shot["t1"] - shot["t0"]) * (0.02 + 0.96 * i / 4)
        l_, a_, _ = cam_at(sol, t)
        samples.append((t, l_, a_))
    place = it.get("place", "fg_left")
    if place not in PLACES:
        raise ValueError(f"{shot['id']}: frame place '{place}' is not one of {PLACES}")
    mid = it["model"]
    lib.model(mid)
    scale = it.get("scale", 1.0)
    fg = place.startswith("fg")
    side = -1 if place.endswith("left") else (1 if place.endswith("right") else 0)
    depth0 = it.get("dist") or (mx.clamp(0.4 * D, 0.8, 3.0) if fg else D * 1.8 + 2.5)
    lo_, hi_ = lib.model(mid)["bbox"]
    hw = max(hi_[0] - lo_[0], hi_[1] - lo_[1]) / 2 * scale
    # a foreground piece overlaps the frame's edge by about half its width (a thin lamp post
    # stays in view, a wide bush still leaves the subject the middle of the frame)
    edge = 0.88 if fg else 0.5
    found, why = None, None
    for dm in (1.0, 0.8, 1.25, 0.65, 1.5, 0.5, 2.0):
        for lm in ((1.0, 1.2, 0.85, 1.4, 1.7) if side else (0.0, 0.3, -0.3, 0.6, -0.6)):
            depth = depth0 * dm
            lat = (side * (depth * tx * edge * lm + (0.1 * hw if fg else 0.0))) if side else lm * depth * tx
            p = mx.v_add(mx.v_add(loc, mx.v_scale(flat, depth)), mx.v_scale(rflat, lat))
            pos = (p[0], p[1], floor)
            to_cam = (loc[0] - pos[0], loc[1] - pos[1])
            yaw = math.degrees(math.atan2(to_cam[0], -to_cam[1])) + it.get("yaw", 0.0)
            box = model_box(mid, pos, yaw, scale)
            why = _in_view(box, loc, aim, lens, place) or _cheat_fits(plan, shot, box, samples)
            if why is None:
                found = (pos, yaw, box)
                break
        if found:
            break
    if not found:
        return None, why
    pos, yaw, box = found
    return dict(shot=shot["id"], set=shot["set"], model=mid, place=place, pos=tuple(round(v, 4) for v in pos),
                yaw=round(yaw, 2), scale=scale, variant=it.get("variant") or {}, t0=shot["t0"], t1=shot["t1"],
                name=f"{shot['id']}.frame{k}.{mid}"), None


def place_cheats(plan):
    """Solve every shot's "frame" cheats into plan.dressing (world position, yaw, the shot)."""
    plan.dressing = []
    for shot in plan.shots:
        items = shot["spec"].get("frame") or []
        if not items or not shot.get("camera"):
            continue
        for k, it in enumerate(items):
            got, why = solve_cheat(plan, shot, it, k)
            if got is None:
                plan.notes.append(f"{shot['id']}: frame cheat {it['model']} at {it.get('place', 'fg_left')} does not fit anywhere ({why}); left out")
                continue
            plan.dressing.append(got)


# ---------------------------------------------------------------------- frame density
def _visible_boxes(plan, set_):
    out = []
    for e in set_.elements:
        if e.get("hidden") or e["shape"] in ("text", "plane"):
            continue
        b = element_obb(dict(e, shape="box") if e["shape"] == "model" else e, set_.offset)
        if b is None:
            continue
        surface = e["shape"] != "model" and 2 * max(b.half) >= SURFACE_M
        out.append(("surface" if surface else "thing", e["name"], b))
    return out


def frame_density(plan, shot, t=None):
    """What the frame shows at t (default: the key moment), from a grid of rays: shares of sky,
    bare surface, things and actors; how many distinct things; and how many at each depth."""
    sol = shot["camera"]
    t = _key_t(shot) if t is None else t
    loc, aim, lens = cam_at(sol, t)
    fwd, right, up = _frame_basis(loc, aim)
    set_ = plan.sets[shot["set"]]
    cache = plan.__dict__.setdefault("_visible_boxes", {})
    if set_.id not in cache:
        cache[set_.id] = _visible_boxes(plan, set_)
    boxes = list(cache[set_.id])
    for cid, p in plan.stage.performers.items():
        pose = p.pose(t)
        if pose is None or pose.get("where") != set_.id:
            continue
        for n, b in part_boxes(p.body, pose["mats"]).items():
            boxes.append(("actor", cid, b))
    for pid, tr in plan.stage.props.items():
        if tr.where(t) == set_.id:
            for b in tr.obbs(t):
                boxes.append(("thing", "prop:" + pid, b))
    for d in getattr(plan, "dressing", ()):
        if d["shot"] == shot["id"]:
            boxes.append(("thing", d["name"], model_box(d["model"], d["pos"], d["yaw"], d["scale"])))
    # cull what cannot be in view (behind the lens or outside a cone round the frame)
    tx, ty = math.tan(hfov(lens) / 2), math.tan(vfov(lens) / 2)
    cone = math.atan(math.hypot(tx, ty))
    live = []
    for kind, name, b in boxes:
        rel = mx.v_sub(b.centre, loc)
        dist = mx.v_len(rel)
        r = mx.v_len(b.half)
        if dist <= r:
            live.append((kind, name, b))
            continue
        if dist - r > FAR:
            continue
        ang = math.acos(mx.clamp(mx.v_dot(rel, fwd) / dist, -1.0, 1.0))
        if ang - math.asin(min(1.0, r / dist)) <= cone:
            live.append((kind, name, b))
    D = max(0.5, mx.v_len(mx.v_sub(aim, loc)))
    counts = dict(sky=0, surface=0, thing=0, actor=0)
    things = {}
    nx, ny = GRID
    for j in range(ny):
        for i in range(nx):
            u, v = (i + 0.5) / nx * 2 - 1, (j + 0.5) / ny * 2 - 1
            d = mx.v_norm(mx.v_add(fwd, mx.v_add(mx.v_scale(right, u * tx), mx.v_scale(up, v * ty))))
            best = None
            for kind, name, b in live:
                h = ray_obb(loc, d, b, FAR)
                if h is not None and (best is None or h < best[0]):
                    best = (h, kind, name)
            if best is None:
                counts["sky"] += 1
                continue
            counts[best[1]] += 1
            if best[1] in ("thing", "actor"):
                root = best[2].split(".")[0] if best[1] == "thing" and not best[2].startswith(("prop:", "sh")) else best[2]
                things.setdefault(root, []).append(best[0])
    n = nx * ny
    layers = {"fg": set(), "mid": set(), "bg": set()}
    for name, ds in things.items():
        dm = min(ds)
        layers["fg" if dm < 0.6 * D else ("bg" if dm > 1.6 * D else "mid")].add(name)
    return dict(sky=round(counts["sky"] / n, 3), surface=round(counts["surface"] / n, 3), things=round(counts["thing"] / n, 3),
                actors=round(counts["actor"] / n, 3), bare=round((counts["sky"] + counts["surface"]) / n, 3),
                n_things=len(things), layers={k: sorted(v) for k, v in layers.items()})


def atmosphere_of(scene):
    """The atmosphere layers a scene asks for (its "weather"), as kind names."""
    w = scene.get("weather")
    layers = w if isinstance(w, list) else [w] if w else []
    return [x if isinstance(x, str) else x.get("kind") for x in layers]


def density_flags(shot, dens):
    """Storyboard notes from a frame_density result (empty frame, no depth)."""
    size = shot["camera"]["size"]
    if size in NO_DENSITY:
        return []
    out = []
    if dens["bare"] > BARE_MAX or (dens["bare"] > EMPTY_BARE and dens["n_things"] < EMPTY_THINGS):
        out.append(f"empty frame: {dens['bare']:.0%} sky or bare surface, {dens['n_things']} things in view "
                   f"(dress the set, add a \"frame\" cheat, or find an angle with the world behind)")
    if not dens["layers"]["fg"] and not dens["layers"]["bg"] and size not in ("cu", "mcu"):
        out.append("flat frame: nothing in the foreground or the background (a \"frame\" cheat at fg_left/fg_right or bg_*)")
    return out


def judge_density(shot, dens):
    """(flags, excused): the density notes that stand, and those the shot's intent excuses, as
    (note, why). A declared hold or `"intent": {"space": "negative"}` (or purpose isolate) says
    the emptiness is the point; the notes still print, marked excused, so the review sees them."""
    from .intent import excuses
    flags = density_flags(shot, dens)
    why = excuses(shot["spec"]) if flags else None
    if why:
        return [], [(f, why) for f in flags]
    return flags, []


# ---------------------------------------------------------------------- blocking plan
PALETTE = ("#E4572E", "#2E86AB", "#59A96A", "#F2A541", "#8E6C8A", "#D1495B", "#3D5A80", "#7A9E7E")
SHOT_COL = ("#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD", "#8C564B", "#E377C2", "#17BECF", "#BCBD22")


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def blocking_svg(plan, scene_id, width=1100):
    """The scene's floor plan as SVG text: set, paths, props, cameras (one wedge per shot)."""
    shots = [s for s in plan.shots if s["scene"] == scene_id]
    if not shots:
        raise ValueError(f"no scene '{scene_id}'")
    set_ = plan.sets[shots[0]["set"]]
    ox, oy, _ = set_.offset
    t0, t1 = shots[0]["t0"], shots[-1]["t1"]
    # the drawing covers the set and every camera and path in the scene
    xs, ys = [set_.bounds[0], set_.bounds[2]], [set_.bounds[1], set_.bounds[3]]
    cams = []
    for k, sh in enumerate(shots):
        tk = _key_t(sh)
        loc, aim, lens = cam_at(sh["camera"], tk)
        cams.append((k, sh, tk, loc, aim, lens))
        xs += [loc[0] - ox]
        ys += [loc[1] - oy]
    paths = {}
    for cid, p in plan.stage.performers.items():
        pts = []
        t = t0
        while t <= t1 + 1e-6:
            b = p.base(t)
            if b is not None and p.where(t) == set_.id:
                pts.append((t, b["root"][0] - ox, b["root"][1] - oy))
            t += 0.2
        if pts:
            paths[cid] = pts
            xs += [q[1] for q in pts]
            ys += [q[2] for q in pts]
    props = {}
    for pid, tr in plan.stage.props.items():
        pts = []
        t = t0
        while t <= t1 + 1e-6:
            x = tr.xf(t)
            if x is not None and tr.where(t) == set_.id:
                pts.append((t, x[1][0] - ox, x[1][1] - oy))
            t += 0.25
        if pts:
            props[pid] = pts
    for e in set_.elements:      # what stands outside the set's bounds (trees, far houses) too
        if e["shape"] == "model" or e.get("solid"):
            b = element_obb(dict(e, shape="box") if e["shape"] == "model" else e, set_.offset)
            if b is not None and 2 * max(b.half) < 40:
                xs += [b.centre[0] - ox - b.half[0], b.centre[0] - ox + b.half[0]]
                ys += [b.centre[1] - oy - b.half[1], b.centre[1] - oy + b.half[1]]
    pad = 2.0
    x0, x1 = min(xs) - pad, max(xs) + pad
    y0, y1 = min(ys) - pad, max(ys) + pad
    sc = width / (x1 - x0)
    legend_h = 26 + 18 * (len(shots) + len(paths) + 2)
    height = int((y1 - y0) * sc) + legend_h

    def X(x):
        return (x - x0) * sc

    def Y(y):
        return (y1 - y) * sc

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
         f'font-family="DejaVu Sans, sans-serif">',
         f'<rect width="{width}" height="{height}" fill="#FAFAF7"/>',
         f'<rect x="{X(set_.bounds[0]):.1f}" y="{Y(set_.bounds[3]):.1f}" width="{(set_.bounds[2] - set_.bounds[0]) * sc:.1f}" '
         f'height="{(set_.bounds[3] - set_.bounds[1]) * sc:.1f}" fill="none" stroke="#999" stroke-dasharray="6 4"/>']
    # 1 m grid ticks every 5 m
    gx = math.ceil(x0 / 5) * 5
    while gx < x1:
        o.append(f'<line x1="{X(gx):.1f}" y1="0" x2="{X(gx):.1f}" y2="{(y1 - y0) * sc:.1f}" stroke="#EEE"/>')
        o.append(f'<text x="{X(gx) + 2:.1f}" y="12" font-size="10" fill="#AAA">{gx:g} m</text>')
        gx += 5
    # set elements seen from above (tall solids darker; models labelled once)
    labelled = set()
    for e in set_.elements:
        if e["shape"] in ("text", "plane") or (e.get("hidden") and not e.get("solid")):
            continue
        b = element_obb(dict(e, shape="box") if e["shape"] == "model" else e, set_.offset)
        if b is None or b.half[2] * 2 < 0.04:
            continue
        cs = b.corners()
        foot = [cs[i] for i in (0, 2, 6, 4)]
        pts = " ".join(f"{X(c[0] - ox):.1f},{Y(c[1] - oy):.1f}" for c in foot)
        if e["shape"] == "model":
            o.append(f'<polygon points="{pts}" fill="#C9D6C2" stroke="#7D9475" stroke-width="1"/>')
            key = e["name"].split(".")[0]
            if key not in labelled:
                labelled.add(key)
                o.append(f'<text x="{X(b.centre[0] - ox):.1f}" y="{Y(b.centre[1] - oy) + 3:.1f}" font-size="9" fill="#4C5E47" '
                         f'text-anchor="middle">{_esc(e.get("model", ""))}</text>')
        elif e.get("solid") and not e.get("hidden"):
            fill = "#B8B4AC" if b.half[2] * 2 > 1.2 else "#D8D4CC"
            o.append(f'<polygon points="{pts}" fill="{fill}" stroke="#8A867E" stroke-width="0.6"/>')
    for name, m in set_.marks.items():
        o.append(f'<circle cx="{X(m[0]):.1f}" cy="{Y(m[1]):.1f}" r="3" fill="none" stroke="#666"/>'
                 f'<text x="{X(m[0]) + 5:.1f}" y="{Y(m[1]) - 4:.1f}" font-size="9" fill="#666">{_esc(name)}</text>')
    # cameras: a wedge to the subject per shot, numbered
    for k, sh, tk, loc, aim, lens in cams:
        col = SHOT_COL[k % len(SHOT_COL)]
        ang = math.atan2(aim[1] - loc[1], aim[0] - loc[0])
        half = hfov(lens) / 2
        L = min(max(2.0, math.hypot(aim[0] - loc[0], aim[1] - loc[1]) * 1.25), 30.0)
        a0 = (loc[0] - ox + L * math.cos(ang - half), loc[1] - oy + L * math.sin(ang - half))
        a1 = (loc[0] - ox + L * math.cos(ang + half), loc[1] - oy + L * math.sin(ang + half))
        cx, cy = X(loc[0] - ox), Y(loc[1] - oy)
        o.append(f'<polygon points="{cx:.1f},{cy:.1f} {X(a0[0]):.1f},{Y(a0[1]):.1f} {X(a1[0]):.1f},{Y(a1[1]):.1f}" '
                 f'fill="{col}" fill-opacity="0.10" stroke="{col}" stroke-opacity="0.6" stroke-width="1"/>')
        fr = sh["camera"]["frames"]
        if len(fr) >= 2:                 # where a moving camera travels
            path = " ".join(f"{X(f[1][0] - ox):.1f},{Y(f[1][1] - oy):.1f}" for f in fr)
            o.append(f'<polyline points="{path}" fill="none" stroke="{col}" stroke-width="2" stroke-opacity="0.7"/>')
        o.append(f'<rect x="{cx - 9:.1f}" y="{cy - 7:.1f}" width="18" height="14" rx="3" fill="{col}"/>'
                 f'<text x="{cx:.1f}" y="{cy + 4:.1f}" font-size="9" fill="#FFF" text-anchor="middle">{k + 1}</text>')
    for d in getattr(plan, "dressing", ()):
        if any(d["shot"] == sh["id"] for sh in shots):
            b = model_box(d["model"], d["pos"], d["yaw"], d["scale"])
            cs = b.corners()
            pts = " ".join(f"{X(c[0] - ox):.1f},{Y(c[1] - oy):.1f}" for c in (cs[0], cs[2], cs[6], cs[4]))
            k = next(i for i, sh in enumerate(shots) if sh["id"] == d["shot"])
            o.append(f'<polygon points="{pts}" fill="#F4D58D" fill-opacity="0.8" stroke="#B08A2E" stroke-dasharray="3 2"/>'
                     f'<text x="{X(b.centre[0] - ox):.1f}" y="{Y(b.centre[1] - oy) - 6:.1f}" font-size="9" fill="#7A5C12" '
                     f'text-anchor="middle">{_esc(d["model"])} (shot {k + 1})</text>')
    # moving props: dashed paths
    for pid, pts in props.items():
        if math.dist(pts[0][1:], pts[-1][1:]) < 0.2 and len({(round(q[1], 1), round(q[2], 1)) for q in pts}) < 3:
            q = pts[0]
            o.append(f'<rect x="{X(q[1]) - 3:.1f}" y="{Y(q[2]) - 3:.1f}" width="6" height="6" fill="#555"/>'
                     f'<text x="{X(q[1]) + 5:.1f}" y="{Y(q[2]) + 10:.1f}" font-size="9" fill="#555">{_esc(pid)}</text>')
            continue
        line = " ".join(f"{X(q[1]):.1f},{Y(q[2]):.1f}" for q in pts)
        o.append(f'<polyline points="{line}" fill="none" stroke="#555" stroke-width="1.5" stroke-dasharray="5 3"/>'
                 f'<text x="{X(pts[-1][1]) + 5:.1f}" y="{Y(pts[-1][2]) + 10:.1f}" font-size="9" fill="#555">{_esc(pid)}</text>')
    # people: their path, a dot where they stand at each shot's key moment (numbered)
    for n, (cid, pts) in enumerate(paths.items()):
        col = PALETTE[n % len(PALETTE)]
        line = " ".join(f"{X(q[1]):.1f},{Y(q[2]):.1f}" for q in pts)
        o.append(f'<polyline points="{line}" fill="none" stroke="{col}" stroke-width="2.5" stroke-linejoin="round"/>')
        s0, s1 = pts[0], pts[-1]
        o.append(f'<circle cx="{X(s0[1]):.1f}" cy="{Y(s0[2]):.1f}" r="5" fill="#FFF" stroke="{col}" stroke-width="2"/>')
        if len(pts) > 1 and math.dist(s0[1:], s1[1:]) > 0.3:
            a = math.atan2(-(s1[2] - pts[-2][2]), s1[1] - pts[-2][1])
            tip = (X(s1[1]), Y(s1[2]))
            o.append(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {tip[0] - 10 * math.cos(a - 0.4):.1f},{tip[1] - 10 * math.sin(a - 0.4):.1f} '
                     f'{tip[0] - 10 * math.cos(a + 0.4):.1f},{tip[1] - 10 * math.sin(a + 0.4):.1f}" fill="{col}"/>')
        o.append(f'<text x="{X(s0[1]) + 7:.1f}" y="{Y(s0[2]) - 7:.1f}" font-size="11" font-weight="bold" fill="{col}">{_esc(cid)}</text>')
        for k, sh, tk, *_ in cams:
            near = min(pts, key=lambda q: abs(q[0] - tk))
            if abs(near[0] - tk) < 0.3:
                o.append(f'<circle cx="{X(near[1]):.1f}" cy="{Y(near[2]):.1f}" r="2.5" fill="{col}"/>')
    # legend
    ly = (y1 - y0) * sc + 18
    o.append(f'<text x="10" y="{ly:.1f}" font-size="13" font-weight="bold" fill="#222">{_esc(scene_id)} at {_esc(set_.id)} '
             f'({t0:.1f}-{t1:.1f} s) from above: +x right, +y up</text>')
    ly += 18
    for k, sh, tk, loc, aim, lens in cams:
        cam = sh["camera"]
        col = SHOT_COL[k % len(SHOT_COL)]
        subj = "+".join(cam.get("subjects") or []) or str(sh["cam"].get("at", ""))
        o.append(f'<rect x="10" y="{ly - 10:.1f}" width="12" height="12" fill="{col}"/>'
                 f'<text x="28" y="{ly:.1f}" font-size="11" fill="#222">{k + 1}  {sh["id"]}  {cam["size"]} on {_esc(subj)}  '
                 f'{cam["move"]}  {sh["t1"] - sh["t0"]:.1f} s  {_esc((sh["spec"].get("show") or "")[:90])}</text>')
        ly += 18
    for n, cid in enumerate(paths):
        col = PALETTE[n % len(PALETTE)]
        o.append(f'<line x1="10" y1="{ly - 4:.1f}" x2="24" y2="{ly - 4:.1f}" stroke="{col}" stroke-width="3"/>'
                 f'<text x="28" y="{ly:.1f}" font-size="11" fill="#222">{_esc(cid)} (circle: where they start, arrow: where they end)</text>')
        ly += 18
    o.append("</svg>")
    return "\n".join(o)
