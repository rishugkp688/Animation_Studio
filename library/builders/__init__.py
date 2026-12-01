"""Library model builders (run inside Blender).

Each model is a function decorated with `@model(...)`. The decorator records what layout and
QC need to know about the model, in the model's own frame (metres, origin at the bottom centre
of the footprint, front facing -Y):

  grip    how a character holds it. {"two": [right_hand_xyz, left_hand_xyz]} for both hands
          (right hand at -X), {"one": xyz} for one hand. The point is the centre of the fist.
  hold    "upright" (it stays level and turns with the body: pots, boxes, mugs, lanterns) or
          "tool" (it turns with the hand: its +Z points out of the front of the fist; swords,
          wands, ladles, torches, umbrellas).
  points  named points (look targets, effect anchors, where soup pours from): {"top": xyz}.
  solid   people collide with it and walk around it (furniture, big props).
  surface height of a top that other props can be put on (tables, counters, stoves).
  seats   [(x, y, z_top, yaw_deg, kind)] places to sit.
  collide [(cx, cy, cz, w, d, h)] collision boxes for a solid model whose bounding box would be
          dishonest (a table people stand at, a chair people sit on). Default: the bounding box.
  attach  accessories worn on the body: {"anchor": name, "at": xyz metres, "rot": degrees}. The
          model's origin goes to the anchor (kit/library.ANCHORS: head_top, face, chest, back,
          shoulders_back, waist_front, neck, hand_r, hand_l), offset by `at` and turned by `rot`.
          Accessories are modelled for a scale-1 character (1 stud = 0.33 m, head radius
          0.215 m, torso 0.66 x 0.33 x 0.66 m) and scale with the wearer.
  inside  the hollow of an open container (pots, bowls, cups, buckets): {"r": inner radius,
          "bottom": inner floor z, "rim": rim z, "fill": liquid surface z or None, "wall": wall
          thickness}. Stirring, pouring into, drinking from and dipping into it are measured
          against this (kit/contact.py), so a spoon in the soup is a fact QC checks every frame.
  handle  for a tool, the stretch of its +Z axis a fist may hold: (lo, hi) in metres. The hand
          chokes up or down the handle so the working end lands where the action needs it.
  spin    moving parts that turn as the prop travels (wheels): {"wheel_f": {"at": pivot xyz,
          "axis": "x", "r": rolling radius, "lock": true if it stops turning in a skid}}. The
          builder draws each inside `with m.part("wheel_f"):`; kit/handling.PropTrack.spin_angle
          gives its angle at any time from the distance the prop has rolled.
  rig     a four-legged animal (kit/creature.py): {"kind": "quadruped", "size": 1.0, "parts":
          {"leg_fl": {"at": hip pivot}, "leg_fr", "leg_bl", "leg_br", "head": {"at": neck
          pivot}, "tail": {"at": tail root}}}. The builder draws each inside `with m.part(name)`,
          standing square on all fours with the head level; gait, poses (sit, lie, groom,
          crouch), looks and the tail are solved per frame from where the prop goes.

`kit/library_build.py` builds every model, measures its real bounding box and writes
`library/models/<id>.json`, which pure-Python code (kit/library.py) reads without Blender.
"""

import importlib

MODELS = {}

CATEGORIES = ("kitchen", "home", "furniture", "outdoor", "fantasy", "horror", "hero", "school",
              "nature", "vehicle", "creature", "accessory")


def model(mid, category, desc, tags=(), grip=None, hold=None, points=None, solid=False, surface=None,
          seats=None, attach=None, variants=None, collide=None, inside=None, handle=None, spin=None, rig=None):
    assert category in CATEGORIES, category
    if grip and hold not in ("upright", "tool"):
        raise ValueError(f"{mid}: a model with a grip needs hold='upright' or 'tool'")

    def deco(fn):
        MODELS[mid] = dict(id=mid, category=category, desc=desc, tags=list(tags), grip=grip, hold=hold,
                           points=points or {}, solid=solid, surface=surface, seats=seats or [],
                           attach=attach, variants=variants or {}, collide=collide, inside=inside, handle=handle,
                           spin=spin or {}, rig=rig, fn=fn, module=fn.__module__)
        return fn
    return deco


MODULES = ("kitchen", "home", "furniture", "outdoor", "fantasy", "accessory", "creature")


def load_all():
    from pathlib import Path
    here = Path(__file__).parent
    for m in MODULES:
        if (here / f"{m}.py").exists():
            importlib.import_module(f"{__name__}.{m}")
    return MODELS


def build(mid, materials, coll=None, name=None, **variant):
    """Build one model into the current Blender scene and return its object. `materials(spec)`
    makes a material from a "kind:#hex" spec (kit/blender_build.material)."""
    from . import mk
    if not MODELS:
        load_all()
    if mid not in MODELS:
        imported = _imported(mid)
        if imported:
            return _import_mesh(mid, imported, coll=coll, name=name)
        raise KeyError(f"no builder for model '{mid}'")
    meta = MODELS[mid]
    m = mk.Model(name or f"MODEL {mid}", spin=meta.get("spin"), rig=meta.get("rig"))
    meta["fn"](m, **dict(meta["variants"], **variant))
    return m.finish(coll, materials=materials)


# ---------------------------------------------------------------- imported models (studio.py library add)
def _imported(mid):
    """The mesh file of a model added from outside (library/models/<id>.json "mesh"), or None."""
    import json
    from pathlib import Path
    j = Path(__file__).resolve().parents[1] / "models" / f"{mid}.json"
    if not j.exists():
        return None
    mesh = json.loads(j.read_text()).get("mesh")
    return (Path(__file__).resolve().parents[1] / mesh) if mesh else None


def _import_mesh(mid, path, coll=None, name=None):
    """Bring an imported model (glTF/GLB or OBJ, origin at the bottom centre of its footprint, front
    facing -Y, metres) into the scene as one object with its own materials."""
    import bpy
    before = set(bpy.data.objects)
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path), forward_axis="NEGATIVE_Y", up_axis="Z")
    else:
        raise ValueError(f"{mid}: cannot import {path.name} (glb, gltf or obj)")
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not new:
        raise ValueError(f"{mid}: {path.name} has no mesh")
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name or f"MODEL {mid}"
    if coll is not None:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        coll.objects.link(ob)
    return ob
