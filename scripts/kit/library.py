"""The studio's reusable libraries, read without Blender. Pure Python.

    library/models/<id>.json      recognisable 3-D models (props, furniture, buildings, creatures,
                                  accessories), described for layout and QC: size, grip, points,
                                  solid, surface, seats, collision boxes. Built in Blender from
                                  library/builders by kit/library_build.py.
    library/motions/<id>.json     keyframed R6 motion clips (knock, cower, cheer, punch, fly...).
                                  Every clip becomes a gesture an action can name.
    library/effects/<id>.json     named effects with settings (steam, smoke, fog bank, magic
                                  glow, sparks, power blast, ghost...), built by kit/fx_build.py.
    library/characters/<id>.json  cast presets: a look (skin, hair, outfits, accessories), a body
                                  (scale, build) and a voice suggestion. A screenplay's cast entry
                                  says {"preset": "mom_warm", ...overrides}.

How a film uses them: a set places models (`model(s, ...)`), a scene puts props on marks
("props": {"pot": {"model": "soup_pot", "on": "stove.burner_fl"}}), actions pick props up,
carry, hand over and put down (kit/handling.py), clips play like gestures, and the fx action
names an effect. Nothing in a film edits a library item; a missing item is made once, in the
library, and every later film gets it.
"""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "library"

# Where accessories sit on the body, in studs in a joint's space (kit/rig.py conventions:
# facing -Y, the neck joint at the top of the torso, the pelvis joint at the hips).
ANCHORS = {
    "head_top": ("neck", (0.0, 0.0, 1.27)),
    "face": ("neck", (0.0, -0.62, 0.70)),
    "neck": ("neck", (0.0, 0.0, 0.0)),
    "chest": ("pelvis", (0.0, -0.5, 1.45)),
    "back": ("pelvis", (0.0, 0.5, 1.2)),
    "shoulders_back": ("pelvis", (0.0, 0.5, 1.95)),
    "waist_front": ("pelvis", (0.0, -0.5, 0.0)),
    "hand_r": ("arm_r", (0.0, 0.0, -1.3)),
    "hand_l": ("arm_l", (0.0, 0.0, -1.3)),
}

# Effect types kit/fx_build.py implements; every preset in library/effects names one.
EFFECT_TYPES = ("puffs", "flame", "sparks", "glow", "beam", "fog_move", "ring", "flash", "symbols", "combo")

_CACHE = {}


def _load_dir(kind):
    if kind not in _CACHE:
        d = LIB / kind
        _CACHE[kind] = {p.stem: json.loads(p.read_text()) for p in sorted(d.glob("*.json"))} if d.exists() else {}
    return _CACHE[kind]


def models():
    return _load_dir("models")


def motions():
    return _load_dir("motions")


def effects():
    return _load_dir("effects")


def characters():
    return _load_dir("characters")


def _unknown(kind, name, pool):
    near = [k for k in pool if name.split("_")[0] in k or k.split("_")[0] in name][:8]
    hint = f" Close: {near}." if near else ""
    return KeyError(f"Unknown {kind} '{name}'.{hint} The library has {len(pool)}: see `python3 scripts/studio.py catalog library`.")


def model(mid):
    pool = models()
    if mid not in pool:
        raise _unknown("model", mid, pool)
    return pool[mid]


def effect(eid):
    pool = effects()
    if eid not in pool:
        raise _unknown("effect", eid, pool)
    return pool[eid]


def find(text, kind="models"):
    """Library items whose id, tags or description mention every word of `text`."""
    words = text.lower().split()
    pool = _load_dir(kind)
    out = []
    for k, d in pool.items():
        hay = " ".join([k, d.get("desc", ""), " ".join(d.get("tags", []))]).lower()
        if all(w in hay for w in words):
            out.append(k)
    return out


# ---------------------------------------------------------------------- placing models in sets
def _rot2(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def place_model(s, name, mid, x, y, z=0.0, yaw=0.0, scale=1.0, solid=None, variant=None, **kw):
    """Put a library model in a set at (x, y, z) (the model's footprint centre on the floor or on
    a surface), turned by yaw degrees. Adds one rendered element (shape 'model') and, for solid
    models, honest collision boxes (shape 'box', hidden) that QC, navigation and the camera use.
    Returns the rendered element. Points, seats and surfaces of the model become set points,
    seats and marks named `name.point`."""
    meta = model(mid)
    lo, hi = meta["bbox"]
    cx, cy = (lo[0] + hi[0]) / 2 * scale, (lo[1] + hi[1]) / 2 * scale
    ox, oy = _rot2(cx, cy, yaw)
    size = [(hi[i] - lo[i]) * scale for i in range(3)]
    e = s.add(name, "model", (x + ox, y + oy, z + (lo[2] + hi[2]) / 2 * scale), size, "plastic:#888888", rot=yaw, solid=False, nav=False,
              model=mid, origin=(x, y, z), scale=scale, variant=variant or {}, **kw)
    solid = meta.get("solid") if solid is None else solid
    if solid:
        boxes = meta.get("collide") or [[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2] + [hi[i] - lo[i] for i in range(3)]]
        seat_tops = [st[2] for st in meta.get("seats", [])]
        for i, (bx, by, bz, w, d, h) in enumerate(boxes):
            px, py = _rot2(bx * scale, by * scale, yaw)
            top = bz + h / 2
            tag = "seat" if any(abs(top - st) < 0.08 for st in seat_tops) else kw.get("tag")
            s.add(f"{name}.col{i}", "box", (x + px, y + py, z + bz * scale), (w * scale, d * scale, h * scale), "plastic:#888888",
                  rot=yaw, solid=True, nav=h * scale > 0.05, hidden=True, tag=tag)
    for pn, (px, py, pz) in meta.get("points", {}).items():
        qx, qy = _rot2(px * scale, py * scale, yaw)
        s.points[f"{name}.{pn}"] = (x + qx, y + qy, z + pz * scale)
    if meta.get("surface") is not None:
        s.points[f"{name}.surface"] = (x, y, z + meta["surface"] * scale)
    for i, (sx, sy, sz, syaw, kind) in enumerate(meta.get("seats", [])):
        qx, qy = _rot2(sx * scale, sy * scale, yaw)
        s.seat(f"{name}.seat{i}" if len(meta["seats"]) > 1 else f"{name}.seat", x + qx, y + qy, z + sz * scale, yaw + syaw, kind)
    return e


# ---------------------------------------------------------------------- character presets
def resolve_cast(sp):
    """Expand {"preset": id} cast entries from library/characters (the screenplay's own keys
    win; looks merge one level deep so an outfit colour can be overridden). Returns the
    screenplay itself, changed in place, so every stage that reads it sees the same cast."""
    pool = characters()
    for cid, c in sp.get("cast", {}).items():
        pid = c.get("preset")
        if not pid:
            continue
        if pid not in pool:
            raise _unknown("character", pid, pool)
        base = json.loads(json.dumps(pool[pid]))
        look = base.get("look", {})
        for k, v in c.get("look", {}).items():
            if isinstance(v, dict) and isinstance(look.get(k), dict):
                look[k] = dict(look[k], **v)
            else:
                look[k] = v
        merged = {k: v for k, v in base.items() if k not in ("desc", "tags", "voice_hint")}
        merged.update({k: v for k, v in c.items() if k != "look"})
        merged["look"] = look
        sp["cast"][cid] = merged
    return sp


# ---------------------------------------------------------------------- motion clips
def _lerp(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def _smooth(u):
    return u * u * (3 - 2 * u)


def clip_sample(clip, u, channel):
    """Value of a channel at normalised time u (0..1) by smooth interpolation between the keys
    that set it; None when no key sets it (the joint keeps its own motion)."""
    keys = [k for k in clip["keys"] if channel in k]
    if not keys:
        return None
    if u <= keys[0]["u"]:
        return tuple(keys[0][channel]) if isinstance(keys[0][channel], list) else keys[0][channel]
    for a, b in zip(keys, keys[1:]):
        if a["u"] <= u <= b["u"]:
            w = (u - a["u"]) / max(1e-6, b["u"] - a["u"])
            w = _smooth(w) if clip.get("ease", "smooth") == "smooth" else w
            va, vb = a[channel], b[channel]
            if isinstance(va, (int, float)):
                return va + (vb - va) * w
            return _lerp(va, vb, w)
    v = keys[-1][channel]
    return tuple(v) if isinstance(v, list) else v


def clip_time(clip, lt, dur):
    """Normalised clip time for local action time lt over an action lasting dur. A clip with a
    "loop": [u0, u1] plays its intro, repeats the loop while the action lasts, then its outro."""
    base = clip["dur"]
    if dur <= base * 1.05 or not clip.get("loop"):
        return max(0.0, min(1.0, lt / max(dur, 1e-6)))
    u0, u1 = clip["loop"]
    t0, t1 = u0 * base, u1 * base
    outro = base - t1
    if lt < t0:
        return lt / base
    if lt > dur - outro:
        return (t1 + (lt - (dur - outro))) / base
    period = max(1e-3, t1 - t0)
    return (t0 + (lt - t0) % period) / base


def _mirror_turn(channel, v):
    """A head channel seen in a mirror: a neck (pitch, yaw, roll) turns and tilts the other way;
    a gaze (x, y) looks to the other side."""
    if channel == "gaze":
        return (-v[0],) + tuple(v[1:])
    return (v[0], -v[1], -v[2])


def register_clips(gestures, Gesture):
    """Turn every motion clip into a gesture (name = clip id) in acting.GESTURES."""
    for cid, clip in motions().items():
        if cid in gestures and not getattr(gestures[cid], "clip", False):
            continue        # a hand-written gesture keeps its name

        def fn(ctx, lt, dur, p, clip=clip):
            # "mirror": true plays the clip with the other hand (a left-handed throw): the arms
            # and aim channels swap sides, and turns and side-leans change direction.
            u = clip_time(clip, lt, dur)
            out = {}
            mirror = p.get("mirror", False)
            swap = {"r": "l", "l": "r"} if mirror else {"r": "r", "l": "l"}
            for side in ("r", "l"):
                v = clip_sample(clip, u, "arm_" + swap[side])
                if v is not None:
                    out["arm_" + side] = (v[0], -v[1], -v[2]) if mirror else tuple(v)
            for ch in ("neck", "neck_set", "gaze"):
                v = clip_sample(clip, u, ch)
                if v is not None:
                    out[ch] = _mirror_turn(ch, v) if mirror else tuple(v)
            # aim channels: an arm points at the action's target ("at"), with an optional offset
            spec = p.get("at")
            if spec is None and clip.get("self_target"):
                spec = f"{ctx.p.id}.{clip['self_target']}"
            for side in ("r", "l"):
                src = swap[side]
                w = clip_sample(clip, u, f"aim_{src}")
                if w and spec is not None:
                    tgt = ctx.target(spec)
                    off = clip_sample(clip, u, f"aim_{src}_offset") or (0.0, 0.0, 0.0)
                    tgt = (tgt[0] + off[0], tgt[1] + off[1], tgt[2] + off[2])
                    aimed = ctx.aim("arm_" + side, tgt)
                    cur = out.get("arm_" + side, ctx.pose["arm_" + side])
                    out["arm_" + side] = _lerp(cur, aimed, w)
            return out

        def lean(lt, dur, p, clip=clip):
            u = clip_time(clip, lt, dur)
            v = clip_sample(clip, u, "lean")
            if v is None:
                return (0.0, 0.0)
            return (v[0], -v[1]) if p.get("mirror") else tuple(v)

        def crouch(lt, dur, p, clip=clip):
            u = clip_time(clip, lt, dur)
            v = clip_sample(clip, u, "crouch")
            return v or 0.0

        contacts = clip.get("contacts")
        g = Gesture(fn, clip.get("blend_in", 0.2), clip.get("blend_out", 0.3),
                    lean=lean if any("lean" in k for k in clip["keys"]) else None,
                    contacts=(lambda p, c=contacts: [tuple(x) for x in c]) if contacts else None,
                    crouch=crouch if any("crouch" in k for k in clip["keys"]) else None)
        g.clip = True
        g.dir_blend = True
        g.doc = clip.get("desc", "")
        gestures[cid] = g
    return gestures
