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
EFFECT_TYPES = ("puffs", "flame", "sparks", "glow", "beam", "fog_move", "ring", "flash", "symbols", "combo", "trail", "speed_lines", "pop")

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


# ---------------------------------------------------------------------- semantics (roadmap Phase 4)
# What a model *means* to a dresser, a choreographer and a lawyer, beside what it measures:
#   license      {"source": "own" | where it came from, "spdx": "own" | an SPDX id ("CC0-1.0"),
#                 "author": who made it, "url": where (None for our own)}. Required: the library
#                 refuses a model without one (`studio.py library add`).
#   style        the art style it is drawn in ("blocky"), or "any" for style-free things.
#   placement    where it may stand: {"on": floor | wall | surface | ceiling | hang | worn | held,
#                 "clearance": metres kept free around it, "indoor": bool, "outdoor": bool,
#                 "zones": [zone kinds it belongs in], "near": [tags it likes beside it],
#                 "avoid": [tags it keeps away from], "scale": [lo, hi]}
#   affordances  what a person can do with it, each with its anchor(s) in the model's frame:
#                 sit [{at, yaw, kind}], hold {grip, hold, hands}, carry {...}, ride {seat}, open
#                 {inside}, lean {at}, put_on {z}, wear {anchor}, pour {from}, contain {inside}...
# The old keys (seats, grip, hold, surface, attach, inside) stay readable until every caller moves.
STYLES = ("blocky", "any")
PLACE_ON = ("floor", "wall", "surface", "ceiling", "hang", "worn", "held")
ZONES = ("sidewalk", "road", "lawn", "yard", "garden", "path", "forest", "beach", "dock", "room", "kitchen", "counter",
         "table", "bedroom", "shop", "street_corner", "cemetery", "camp", "any")
AFFORDANCES = ("sit", "hold", "carry", "ride", "open", "lean", "put_on", "wear", "pour", "contain", "climb", "light", "read",
               "eat", "drink", "strike", "pull", "lie", "drive")
SEMANTIC_KEYS = ("license", "style", "placement", "affordances", "swing", "shape")   # shape "sphere": round, so its box never tumbles
SPDX_OK = ("own", "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0", "OFL-1.1")

# zone kinds by model (outdoor things a dresser puts in a street, a park, a garden...)
_ZONES = {
    "lamp_post": ["sidewalk", "path"], "trash_can": ["sidewalk", "street_corner", "path"], "fire_hydrant": ["sidewalk"],
    "mailbox": ["sidewalk", "yard"], "street_sign": ["sidewalk", "street_corner"], "signpost": ["path", "street_corner"],
    "park_bench": ["sidewalk", "lawn", "path"], "bicycle": ["sidewalk", "yard"], "car": ["road"], "garbage_truck": ["road"],
    "tree_oak": ["lawn", "yard", "forest"], "pine_tree": ["lawn", "forest", "yard"], "bush_round": ["lawn", "yard", "garden"],
    "flower_bed": ["yard", "garden", "lawn"], "rock_large": ["lawn", "forest", "beach"], "fence_section": ["yard", "garden"],
    "well": ["yard", "garden"], "wheelbarrow": ["yard", "garden"], "watering_can": ["yard", "garden"], "shovel": ["yard", "garden"],
    "campfire": ["camp", "beach", "forest"], "tent": ["camp", "forest"], "gravestone": ["cemetery"], "cross_grave": ["cemetery"],
    "rowboat": ["beach", "dock"], "bucket": ["yard", "garden", "dock", "kitchen"], "batting_tee": ["lawn", "yard"],
    "stool": ["kitchen", "room"], "wooden_chair": ["kitchen", "room"], "baby_bundle": ["room"], "teddy_bear": ["bedroom", "room"],
    "ball": ["lawn", "yard", "room"], "parcel": ["room", "table"],
}
_NEAR = {"trash_can": ["lamp_post", "bench"], "park_bench": ["tree", "lamp", "bush"], "flower_bed": ["fence", "house", "bush"],
         "mailbox": ["fence", "house"], "fire_hydrant": ["lamp"], "lamp_post": ["bench"], "bush_round": ["tree", "fence"]}
_WALL = ("photo_frame", "haunted_mirror")
_INDOOR_CATS = ("kitchen", "home", "furniture", "school")
_OUTDOOR_CATS = ("outdoor", "nature", "vehicle")


def derive_semantics(meta, builder=True):
    """The semantic fields a procedural model gets from what it already declares (the migration;
    a hand-written field in the JSON always wins). Pure: no files touched."""
    mid, cat = meta["id"], meta["category"]
    tags = set(meta.get("tags", []))
    size = meta.get("size") or [0.3, 0.3, 0.3]
    big = max(size)
    lic = {"source": "own", "spdx": "own", "author": f"Blocky Studio procedural builder {meta.get('builder', mid)}", "url": None}
    if meta.get("attach"):
        on = "worn"
    elif mid in _WALL:
        on = "wall"
    elif meta.get("grip") and big < 0.6 and not meta.get("solid"):
        on = "surface"
    elif meta.get("grip") and not meta.get("solid"):
        on = "held" if meta.get("hold") == "tool" else "floor"
    else:
        on = "floor"
    outdoor = cat in _OUTDOOR_CATS or bool(tags & {"street", "park", "garden", "road", "forest", "camping", "cemetery", "sea"})
    indoor = cat in _INDOOR_CATS or cat in ("fantasy", "horror", "hero", "creature", "accessory") or not outdoor
    zones = _ZONES.get(mid)
    if zones is None:
        if cat == "kitchen":
            zones = ["kitchen", "counter", "table"] if on == "surface" else ["kitchen"]
        elif cat in ("home", "school") and on == "surface":
            zones = ["table", "counter", "room"]
        elif cat in ("furniture", "home", "school"):
            zones = ["bedroom", "room"] if tags & {"bed", "bedroom", "crib", "sleep"} else ["room"]
        else:
            zones = ["any"]
    clearance = 0.0 if on in ("worn", "held") else (0.45 if meta.get("seats") else (0.3 if meta.get("solid") else 0.05))
    aff = {}
    if meta.get("seats"):
        kind = meta["seats"][0][4]
        aff["lie" if kind == "bed" else "sit"] = [dict(at=list(st[:3]), yaw=st[3], kind=st[4]) for st in meta["seats"]]
    if meta.get("grip"):
        hands = "two" if "two" in meta["grip"] else "one"
        aff["hold"] = dict(grip=meta["grip"], hold=meta.get("hold"), hands=hands)
        if meta.get("hold") == "upright" and big >= 0.25:
            aff["carry"] = dict(grip=meta["grip"], hands=hands)
        if meta.get("hold") == "tool":
            aff["strike"] = dict(grip=meta["grip"], handle=meta.get("handle"))
    if meta.get("surface") is not None:
        aff["put_on"] = dict(z=meta["surface"])
    if meta.get("attach"):
        aff["wear"] = dict(anchor=meta["attach"].get("anchor"))
    if meta.get("inside"):
        aff["contain"] = dict(inside=meta["inside"])
        if tags & {"pour", "teapot", "kettle"} or mid in ("teapot", "kettle", "watering_can", "milk_bottle"):
            aff["pour"] = dict(points=[k for k in meta.get("points", {}) if k in ("spout", "lip", "pour")] or ["top"])
        if tags & {"drink", "cup", "mug"}:
            aff["drink"] = dict(points=[k for k in meta.get("points", {}) if k in ("lip", "top")] or ["top"])
    if mid == "bicycle":
        aff["ride"] = dict(seat="saddle", kind="bicycle")
    if mid in ("car", "garbage_truck", "rowboat"):
        aff["drive" if mid != "rowboat" else "ride"] = dict(kind=mid)
    if mid in ("treasure_chest", "mailbox", "dresser", "stove") or tags & {"drawers"}:
        aff["open"] = dict(points=sorted(meta.get("points", {}))[:3])
    if mid in ("lever", "lever_arm"):
        aff["pull"] = dict(points=sorted(meta.get("points", {})))
    if mid in ("lamp_post", "tree_oak", "pine_tree", "fence_section", "street_sign", "signpost", "well", "bookcase"):
        aff["lean"] = dict(at=[0.0, -min(size[1], size[0]) / 2, 0.0])
    if tags & {"read", "book", "letter"}:
        aff["read"] = {}
    if tags & {"food", "fruit"}:
        aff["eat"] = {}
    if tags & {"light", "fire"} and on != "worn":
        aff["light"] = {}
    return dict(license=lic, style="blocky",
                placement=dict(on=on, clearance=clearance, indoor=bool(indoor), outdoor=bool(outdoor), zones=zones,
                               near=_NEAR.get(mid, []), avoid=["door", "doorstep"] if on == "floor" and meta.get("solid") else [],
                               scale=[0.8, 1.3] if cat == "nature" else [0.9, 1.1]),
                affordances=aff)


def validate_model(meta):
    """Problems with a model's semantic fields (empty list: valid)."""
    out = []
    mid = meta.get("id", "?")
    lic = meta.get("license")
    if not isinstance(lic, dict):
        return [f"{mid}: no license (every model says where it came from and under what terms)"]
    for k in ("source", "spdx", "author", "url"):
        if k not in lic:
            out.append(f"{mid}: license needs '{k}'")
    if lic.get("spdx") not in SPDX_OK:
        out.append(f"{mid}: license spdx '{lic.get('spdx')}' is not one the studio accepts ({', '.join(SPDX_OK)})")
    if lic.get("spdx") != "own" and not lic.get("url"):
        out.append(f"{mid}: a model from outside needs the url it came from")
    if meta.get("style") not in STYLES:
        out.append(f"{mid}: style '{meta.get('style')}' is not one of {STYLES}")
    pl = meta.get("placement")
    if not isinstance(pl, dict):
        out.append(f"{mid}: no placement")
    else:
        if pl.get("on") not in PLACE_ON:
            out.append(f"{mid}: placement.on '{pl.get('on')}' is not one of {PLACE_ON}")
        if not isinstance(pl.get("clearance"), (int, float)) or pl["clearance"] < 0:
            out.append(f"{mid}: placement.clearance must be metres >= 0")
        for k in ("indoor", "outdoor"):
            if not isinstance(pl.get(k), bool):
                out.append(f"{mid}: placement.{k} must be true or false")
        bad = [z for z in pl.get("zones", []) if z not in ZONES]
        if bad or not pl.get("zones"):
            out.append(f"{mid}: placement.zones {bad or '(none)'} must name zone kinds from {ZONES}")
        sc = pl.get("scale")
        if not (isinstance(sc, list) and len(sc) == 2 and 0 < sc[0] <= sc[1]):
            out.append(f"{mid}: placement.scale must be [lo, hi]")
    aff = meta.get("affordances")
    if not isinstance(aff, dict):
        out.append(f"{mid}: no affordances (an empty object is fine)")
    else:
        bad = [a for a in aff if a not in AFFORDANCES]
        if bad:
            out.append(f"{mid}: unknown affordances {bad} (valid: {', '.join(AFFORDANCES)})")
        for a in ("sit", "lie"):
            for st in aff.get(a, []):
                if not (isinstance(st, dict) and len(st.get("at", [])) == 3):
                    out.append(f"{mid}: {a} anchors need an 'at' [x, y, z]")
    return out


def affordance(meta, name):
    """A model's affordance by name (None if it has none), with the old keys as a fallback."""
    aff = meta.get("affordances")
    if aff is None:
        aff = derive_semantics(meta)["affordances"]
    return aff.get(name)


def query(affords=None, zone=None, style=None, on=None, indoor=None, outdoor=None, category=None):
    """Model ids that match every condition given (`catalog library --affords sit --zone sidewalk`)."""
    out = []
    for mid, m in models().items():
        pl = m.get("placement") or {}
        if affords and not (m.get("affordances") or {}).get(affords):
            continue
        if zone and zone not in pl.get("zones", []):       # ("any" is for hand placement, not a dresser's zone)
            continue
        if style and m.get("style") not in (style, "any"):
            continue
        if on and pl.get("on") != on:
            continue
        if indoor is not None and pl.get("indoor") != indoor:
            continue
        if outdoor is not None and pl.get("outdoor") != outdoor:
            continue
        if category and m.get("category") != category:
            continue
        out.append(mid)
    return sorted(out)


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


# channels that move the whole body: a clip using any of them must say which feet stay planted
WHOLE_BODY = ("leg_r", "leg_l", "lift", "body", "crouch")


def whole_body(clip):
    return any(ch in key for key in clip["keys"] for ch in WHOLE_BODY)


def clip_plant(clip, u):
    """The feet a clip keeps planted at normalised time u: its "plant" channel ("rl", "r", "l" or
    "") held from the key that sets it until the next one (a step, not a blend). Both feet when
    no key sets it yet."""
    v = "rl"
    for k in clip["keys"]:
        if k["u"] > u + 1e-9:
            break
        if "plant" in k:
            v = k["plant"]
    return v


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


def _holding_arms(ctx):
    """The arms ("r", "l") holding a prop at this moment (a "handle" gesture)."""
    out = set()
    for (g0, g1, name, params) in ctx.p.gestures:
        if name == "handle" and g0 <= ctx.t <= g1:
            h = params.get("hands", "r")
            out |= {"r", "l"} if h == "two" else {h}
    return out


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
            busy = _holding_arms(ctx)
            swap = {"r": "l", "l": "r"} if mirror else {"r": "r", "l": "l"}
            for side in ("r", "l"):
                v = clip_sample(clip, u, "arm_" + swap[side])
                if v is not None:
                    out["arm_" + side] = (v[0], -v[1], -v[2]) if mirror else tuple(v)
            for ch in ("neck", "neck_set", "gaze"):
                v = clip_sample(clip, u, ch)
                if v is not None:
                    out[ch] = _mirror_turn(ch, v) if mirror else tuple(v)
            # whole-body channels: legs (Euler offsets added to where the feet put them), hips
            # lifted (metres at scale 1, negative drops them) and the body tilted about the feet
            # ([forward, sideways] radians); a body that would go through the floor is raised
            for side in ("r", "l"):
                v = clip_sample(clip, u, "leg_" + swap[side])
                if v is not None:
                    out["leg_" + side] = (v[0], -v[1], -v[2]) if mirror else tuple(v)
            v = clip_sample(clip, u, "lift")
            if v is not None:
                out["lift"] = v
            v = clip_sample(clip, u, "body")
            if v is not None:
                out["body"] = (v[0], -v[1]) if mirror else tuple(v)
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
            for side in busy:
                # a hand holding a prop keeps holding it: the clip plays on the rest of the body
                out.pop("arm_" + side, None)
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

        def plant(lt, dur, p, clip=clip):
            # the action may say otherwise ("plant": "r"): keep this foot down this time
            v = p["plant"] if "plant" in p else clip_plant(clip, clip_time(clip, lt, dur))
            return {{"r": "l", "l": "r"}[c] for c in v} if p.get("mirror") else set(v)

        contacts = clip.get("contacts")
        g = Gesture(fn, clip.get("blend_in", 0.2), clip.get("blend_out", 0.3),
                    lean=lean if any("lean" in k for k in clip["keys"]) else None,
                    contacts=(lambda p, c=contacts: [tuple(x) for x in c]) if contacts else None,
                    crouch=crouch if any("crouch" in k for k in clip["keys"]) else None,
                    plant=plant if any("plant" in k for k in clip["keys"]) or whole_body(clip) else None)
        g.clip = True
        g.whole_body = whole_body(clip)
        g.dir_blend = True
        # acted (wind-up, overshoot, settle) unless the clip must land exactly or says not to
        g.acting = clip.get("acting", not contacts and not any(k.startswith("aim_") for key in clip["keys"] for k in key))
        g.doc = clip.get("desc", "")
        gestures[cid] = g
    return gestures


# ---------------------------------------------------------------------- wind
# Outdoors, plants move: a frozen tree is what makes a still frame look like a model kit.
# (degrees of lean either way, frames per gust) by tag; the first matching tag wins.
SWAY = (("tree", (1.1, 60)), ("pine", (1.0, 70)), ("palm", (1.6, 55)), ("bush", (2.2, 34)), ("hedge", (1.4, 40)),
        ("flowers", (3.5, 26)), ("plant", (3.0, 30)), ("grass", (4.0, 22)), ("reeds", (4.5, 24)), ("flag", (6.0, 14)))


def sway_for(meta, exterior=True, override=None):
    """(degrees, frames per gust) a placed model sways in the wind, or None. `override`: a set
    element's own "sway" (degrees, or false)."""
    if override is False:
        return None
    tags = set(meta.get("tags", ())) | {meta.get("id", "")}
    base = next((v for k, v in SWAY if k in tags), None)
    if isinstance(override, (int, float)):
        return (float(override), base[1] if base else 40)
    if base is None or not exterior:
        return None
    return base
