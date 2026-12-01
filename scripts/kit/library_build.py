"""Build the model library: measure every model, write its description, render its preview.

    blender -b --factory-startup -P scripts/kit/library_build.py -- [--only ID,ID] [--category C]
        [--no-render] [--sheet] [--poses] [--scale]

For each model in library/builders: build it in an empty scene, measure the real bounding box,
and write library/models/<id>.json (what pure-Python layout and QC read: size, footprint, grip,
points, solid, surface, seats, attach, and a fingerprint of the builder source). Then render a
3/4 studio still to library/previews/<id>.png and, with --sheet, one contact sheet per category
(library/previews/sheet_<category>.jpg) with the id under every picture. --scale stands an R6
child beside each model, so its size can be judged against a person.

--poses renders every motion clip in library/motions as a strip of key poses
(library/previews/motion_<id>.jpg): a clip is checked the way a model is, by looking at it.

This is the library builder's job (see library/README.md): make one asset, render it, look at
it, fix it, commit the builder and the JSON. Films never edit a model; they place it.
"""

import argparse
import hashlib
import inspect
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "kit"))
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import blender_build as B  # noqa: E402
from library import builders  # noqa: E402
from library.builders import mk  # noqa: E402
from kit import library as KL  # noqa: E402

LIB = ROOT / "library"


def fingerprint(meta):
    src = inspect.getsource(meta["fn"]) + inspect.getsource(mk)
    return hashlib.sha1(src.encode()).hexdigest()[:12]


def build_model(mid, coll=None, textures=None, name=None, **variant):
    """Build one model into the current scene and return its object."""
    return builders.build(mid, lambda spec: B.material(spec, textures), coll=coll, name=name, **variant)


def measure(ob):
    # moving parts (wheels) are child objects at their pivots: they count towards the size
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    for ch in ob.children:
        pts += [ob.matrix_world @ (Vector(ch.location) + Vector(c)) for c in ch.bound_box]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def describe(mid, ob):
    meta = builders.MODELS[mid]
    lo, hi = measure(ob)
    r = lambda v: [round(x, 4) for x in v]  # noqa: E731
    d = {k: meta[k] for k in ("id", "category", "desc", "tags", "hold", "solid", "surface", "attach")}
    d["grip"] = {k: (r(v) if k == "one" else [r(p) for p in v]) for k, v in (meta["grip"] or {}).items()} or None
    d["points"] = {k: r(v) for k, v in meta["points"].items()}
    d["seats"] = [list(s) for s in meta["seats"]]
    d["collide"] = [list(c) for c in meta["collide"]] if meta.get("collide") else None
    d["variants"] = meta["variants"]
    # what using the prop needs (kit/contact.py): a container's hollow, the stretch of a tool's handle a fist may hold
    d["inside"] = {k: (r(v) if isinstance(v, (list, tuple)) else (None if v is None else round(v, 4))) for k, v in meta["inside"].items()} if meta.get("inside") else None
    d["handle"] = r(meta["handle"]) if meta.get("handle") else None
    d["spin"] = {k: dict(v, at=r(v["at"])) for k, v in meta["spin"].items()} if meta.get("spin") else None
    d["rig"] = dict(meta["rig"], parts={k: dict(v, at=r(v["at"])) for k, v in meta["rig"]["parts"].items()}) if meta.get("rig") else None
    d["bbox"] = [r(lo), r(hi)]
    d["size"] = r([hi[i] - lo[i] for i in range(3)])
    d["polys"] = len(ob.data.polygons) + sum(len(ch.data.polygons) for ch in ob.children)
    d["builder"] = f"{meta['module'].split('.')[-1]}.{meta['fn'].__name__}"
    d["fingerprint"] = fingerprint(meta)
    return d


# ---------------------------------------------------------------- preview studio
def studio(scene, dark=False):
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.05, 0.05, 0.06, 1) if dark else (0.36, 0.38, 0.42, 1)
    bg.inputs["Strength"].default_value = 0.6
    lights = []
    for name, loc, energy, size, col in (("key", (-2.2, -2.6, 3.0), 600, 2.0, (1.0, 0.92, 0.82)),
                                         ("fill", (2.8, -1.6, 1.4), 180, 3.0, (0.8, 0.88, 1.0)),
                                         ("rim", (1.4, 2.8, 2.6), 380, 1.5, (1.0, 0.95, 0.9))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size, ld.color = energy, size, col
        o = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        lights.append(o)
    floor = bpy.data.objects.new("floor", B.box_mesh("floor", (40, 40, 0.02)))
    scene.collection.objects.link(floor)
    floor.location = (0, 0, -0.011)
    floor.data.materials.append(B.material("floor_wood:#8A6A4E"))
    back = bpy.data.objects.new("back", B.box_mesh("back", (40, 0.02, 20)))
    scene.collection.objects.link(back)
    back.location = (0, 6, 5)
    back.data.materials.append(B.material("wall:#6F7A80"))
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    e = scene.eevee
    e.taa_render_samples = 16
    if hasattr(e, "use_fast_gi"):
        e.use_fast_gi = True
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    return cam, lights, (floor, back)


def frame_camera(cam, lo, hi, aspect=1.0, yaw=-35.0, pitch=22.0, lens=50.0):
    c = Vector([(lo[i] + hi[i]) / 2 for i in range(3)])
    rad = max(0.06, (Vector(hi) - Vector(lo)).length / 2)
    cam.data.lens = lens
    fov = 2 * math.atan(18 / lens)
    dist = rad / math.sin(fov / 2) * 1.02
    a, p = math.radians(yaw), math.radians(pitch)
    d = Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p)))
    cam.location = c + d * dist
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start = max(0.005, dist * 0.02)
    cam.data.clip_end = dist * 20 + 50


def render_previews(ids, scale_ref=False, size=420):
    out = LIB / "previews"
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for mid in ids:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        B._MATS.clear()
        sc = bpy.context.scene
        sc.render.resolution_x = sc.render.resolution_y = size
        cam, _, _ = studio(sc, dark=builders.MODELS[mid]["category"] in ("horror",))
        (out / "_tex").mkdir(exist_ok=True)
        textures = B.draw_photos(out / "_tex")
        ob = build_model(mid, textures=textures)
        lo, hi = measure(ob)
        if lo[2] < 0 or builders.MODELS[mid]["attach"]:
            # tools hang below their grip and accessories sit round their anchor: stand them on
            # the floor for the picture
            ob.location.z -= lo[2]
            hi = [hi[0], hi[1], hi[2] - lo[2]]
            lo = [lo[0], lo[1], 0.0]
        if scale_ref:
            from kit.acting import Performer
            tex = out / "_tex"
            tex.mkdir(exist_ok=True)
            look = {"skin": "#E9BE95", "hair": {"style": "pigtails", "color": "#6B3A1E"},
                    "outfits": {"default": {"top": {"style": "hoodie", "color": "#E0B83A", "trim": "#F4EEE4"}, "pants": "#2C3E50", "shoes": "#C23B30"}}}
            ch = B.build_character("ada", {"look": look}, Performer("ada", 0.76), B.faces.build_atlases(tex), tex, sc.collection)
            ch["root"].location = (hi[0] + 0.35, 0.15, 0)
            lo = [min(lo[0], hi[0]), min(lo[1], -0.2), 0]
            hi = [hi[0] + 0.7, max(hi[1], 0.4), max(hi[2], 1.35)]
        frame_camera(cam, lo, hi)
        p = out / f"{mid}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths[mid] = p
        print(f"[library] preview {mid}", flush=True)
    return paths


def contact_sheets(metas):
    from PIL import Image, ImageDraw
    from kit import fonts
    fp, _ = fonts.find("bold")
    from PIL import ImageFont
    font = ImageFont.truetype(fp, 22) if fp else ImageFont.load_default()
    by_cat = {}
    for d in metas:
        by_cat.setdefault(d["category"], []).append(d)
    outs = []
    for cat, ds in sorted(by_cat.items()):
        ims = [(d, LIB / "previews" / f"{d['id']}.png") for d in ds]
        ims = [(d, p) for d, p in ims if p.exists()]
        if not ims:
            continue
        cols = 5
        cell = 300
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cell, rows * (cell + 34) + 50), (24, 24, 28))
        dr = ImageDraw.Draw(sheet)
        dr.text((12, 12), f"{cat}  ({len(ims)} models)", fill=(240, 230, 210), font=font)
        for i, (d, p) in enumerate(ims):
            im = Image.open(p).convert("RGB").resize((cell - 8, cell - 8))
            x, y = (i % cols) * cell, 50 + (i // cols) * (cell + 34)
            sheet.paste(im, (x + 4, y))
            sz = d["size"]
            dr.text((x + 6, y + cell - 4), f"{d['id']}  {sz[0]:.2f}x{sz[1]:.2f}x{sz[2]:.2f}", fill=(235, 235, 235), font=ImageFont.truetype(fp, 17) if fp else font)
        o = LIB / "previews" / f"sheet_{cat}.jpg"
        sheet.save(o, quality=88)
        outs.append(o)
        print(f"[library] sheet {o}", flush=True)
    return outs


# ---------------------------------------------------------------- motion clips
POSE_TARGETS = {"reach_up": (0.15, -0.45, 2.3), "knock": (0.0, -0.6, 1.35), "pull_lever": (0.25, -0.5, 1.15)}


def render_poses(only=None):
    """A strip of each clip's poses (at its keys), on an R6 adult, from the front 3/4."""
    from PIL import Image, ImageDraw, ImageFont
    from kit import library as lib, fonts
    from kit.acting import Performer, Stage
    fp, _ = fonts.find("bold")
    font = ImageFont.truetype(fp, 20) if fp else ImageFont.load_default()
    out = LIB / "previews"
    tex = out / "_tex"
    tex.mkdir(parents=True, exist_ok=True)
    look = {"skin": "#DDA982", "hair": {"style": "bun", "color": "#5B3A26"},
            "outfits": {"default": {"top": {"style": "cardigan", "color": "#C9553F", "trim": "#F4EEE4"}, "pants": "#3E4F72", "shoes": "#5A3A28"}}}
    for cid, clip in lib.motions().items():
        if only and cid not in only:
            continue
        n = 6
        cells = []
        for k in range(n):
            u = k / (n - 1)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            B._MATS.clear()
            sc = bpy.context.scene
            sc.render.resolution_x, sc.render.resolution_y = 300, 420
            cam, _, _ = studio(sc)
            st = Stage()
            p = Performer("mom", 1.0)
            st.add(p)
            p.place(0.0, (0, 0), 0.0, where="tour")
            dur = clip["dur"]
            params = {} if clip.get("self_target") else {"at": POSE_TARGETS.get(cid, (0.0, -1.2, 1.1))}
            p.gesture(0.0, dur, cid, **params)
            t = min(dur, max(0.0, u * dur))
            pose = p.pose(t)
            ch = B.build_character("mom", {"look": look}, p, B.faces.build_atlases(tex), tex, sc.collection)
            J = ch["joints"]
            J["root"].location = pose["root"]
            J["root"].rotation_euler = (pose["lean"][0], pose["lean"][1], pose["yaw"])
            J["pelvis"].location = pose["pelvis"]
            J["pelvis"].rotation_euler = pose["pelvis_rot"]
            for j in ("neck", "arm_r", "arm_l", "leg_r", "leg_l"):
                J[j].rotation_euler = pose[j]
            frame_camera(cam, (-0.7, -0.6, 0), (0.7, 0.6, 2.0), yaw=-30, pitch=8, lens=50)
            pth = out / f"_pose_{k}.png"
            sc.render.filepath = str(pth)
            bpy.ops.render.render(write_still=True)
            cells.append((t, pth))
        strip = Image.new("RGB", (300 * n, 460), (24, 24, 28))
        dr = ImageDraw.Draw(strip)
        for i, (t, pth) in enumerate(cells):
            strip.paste(Image.open(pth).convert("RGB"), (300 * i, 40))
            dr.text((300 * i + 8, 8), f"{t:.2f}s", fill=(230, 230, 230), font=font)
        dr.text((8, 430), f"{cid}: {clip.get('desc', '')}"[:120], fill=(240, 220, 180), font=font)
        o = out / f"motion_{cid}.jpg"
        strip.save(o, quality=85)
        print(f"[library] motion {o}", flush=True)


def render_cast():
    """Every character preset standing in a line-up (5 per picture), front three-quarter, to judge
    looks, accessories and scale together: library/previews/cast_<n>.jpg."""
    from PIL import Image, ImageDraw, ImageFont
    from kit import library as lib, fonts
    from kit.acting import Performer
    fp, _ = fonts.find("bold")
    font = ImageFont.truetype(fp, 18) if fp else ImageFont.load_default()
    out = LIB / "previews"
    tex = out / "_tex"
    tex.mkdir(parents=True, exist_ok=True)
    ids = sorted(lib.characters())
    for gi in range(0, len(ids), 5):
        group = ids[gi:gi + 5]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        B._MATS.clear()
        B._MODEL_CACHE.clear()
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = 1200, 700
        cam, _, _ = studio(sc)
        atl = B.faces.build_atlases(tex)
        for i, cid in enumerate(group):
            c = lib.characters()[cid]
            coll = bpy.data.collections.new(cid)
            sc.collection.children.link(coll)
            p = Performer(cid, c.get("scale", 1.0), c.get("build", 1.0))
            ch = B.build_character(cid, {"look": c["look"]}, p, atl, tex, coll)
            ch["root"].location = (-2.0 + i * 1.0, 0, 0)
            ch["root"].rotation_euler = (0, 0, math.radians(-15))
            head = ch["head"]
            head["eyes"], head["mouth"], head["brows"] = 1.0, 1.0, 2.0          # happy eyes, smile, happy brows
        frame_camera(cam, (-2.5, -0.5, 0), (2.5, 0.5, 1.9), yaw=-12, pitch=6, lens=45)
        pth = out / f"_cast_{gi // 5}.png"
        sc.render.filepath = str(pth)
        bpy.ops.render.render(write_still=True)
        im = Image.open(pth).convert("RGB")
        canvas = Image.new("RGB", (1200, 740), (24, 24, 28))
        canvas.paste(im, (0, 0))
        d = ImageDraw.Draw(canvas)
        for i, cid in enumerate(group):
            d.text((40 + i * 232, 708), cid, fill=(240, 220, 180), font=font)
        o = out / f"cast_{gi // 5}.jpg"
        canvas.save(o, quality=88)
        print(f"[library] cast {o}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--category")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--scale", action="store_true")
    ap.add_argument("--poses", action="store_true")
    ap.add_argument("--cast", action="store_true")
    a = ap.parse_args(argv)
    if a.cast:
        render_cast()
        return
    if a.poses:
        render_poses(a.only.split(",") if a.only else None)
        return
    builders.load_all()
    ids = sorted(builders.MODELS)
    if a.only:
        ids = [i for i in a.only.split(",")]
    if a.category:
        ids = [i for i in ids if builders.MODELS[i]["category"] == a.category]
    (LIB / "models").mkdir(parents=True, exist_ok=True)
    for mid in ids:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        B._MATS.clear()
        ob = build_model(mid)
        d = describe(mid, ob)
        old = LIB / "models" / f"{mid}.json"
        if old.exists():
            # what a model means (licence, style, placement, affordances) is written by hand or by
            # scripts/migrate_library.py, not measured: a rebuild keeps it
            prev = json.loads(old.read_text())
            d.update({k: prev[k] for k in KL.SEMANTIC_KEYS if k in prev})
        (LIB / "models" / f"{mid}.json").write_text(json.dumps(d, indent=1) + "\n")
        print(f"[library] {mid}: {d['size']} {d['polys']} faces", flush=True)
    if not a.no_render:
        render_previews(ids, scale_ref=a.scale)
    if a.sheet:
        metas = [json.loads(p.read_text()) for p in sorted((LIB / "models").glob("*.json"))]
        contact_sheets(metas)


if __name__ == "__main__":
    main()
