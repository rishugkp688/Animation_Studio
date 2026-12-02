"""Build, bake and render an episode in Blender from its screenplay.

    blender -b -P scripts/kit/blender_build.py -- EPISODE_DIR --preset board|preview|final \
        [--out DIR] [--render] [--frames A-B] [--stills 12,48,...] [--contacts]

Compiles the same plan QC checked (kit.layout), builds R6 characters, sets, lights,
cameras and FX, bakes every frame, saves episode.blend and optionally renders PNG
frames (resumable: existing frames are skipped).
"""

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from kit import layout as L  # noqa: E402
from kit import faces  # noqa: E402
from kit.acting import BROWS  # noqa: E402

# per-head face channels, baked per frame: atlas cells (constant) then pupil size and gaze (linear)
FACE_CHANNELS = ("eyes", "brows", "mouth", "extra", "extra2", "pupil", "pupil_size", "gaze_x", "gaze_y")
FACE_REST = (0, 1, 0, 0, 0, 0, 1.0, 0.0, 0.0)
from kit import fonts  # noqa: E402
from kit.rig import ORDER, HEAD_RADIUS, HEAD_HEIGHT  # noqa: E402
from kit.acting import smooth_track  # noqa: E402
from kit import camera as camlib  # noqa: E402
from kit import hair as hairlib  # noqa: E402
import zlib  # noqa: E402

PRESETS = {
    "board": dict(engine="BLENDER_WORKBENCH", res=(360, 640), samples=1),
    "preview": dict(engine="BLENDER_EEVEE", res=(540, 960), samples=24),
    "final": dict(engine="BLENDER_EEVEE", res=(1080, 1920), samples=32),
    "final_hq": dict(engine="BLENDER_EEVEE", res=(1080, 1920), samples=64),
}


# ===================================================================== utils
def rgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def new_obj(name, mesh, parent=None, coll=None):
    o = bpy.data.objects.new(name, mesh)
    (coll or bpy.context.scene.collection).objects.link(o)
    if parent:
        o.parent = parent
    return o


def empty(name, parent=None, coll=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.1
    (coll or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    o.location = loc
    return o


def box_mesh(name, size, bevel=0.0, segs=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    if bevel > 0:
        b = min(bevel, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=segs, profile=0.5, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = bevel > 0
    return me


def prism_mesh(name, size):
    """Triangular prism: a w x d base at z = -h/2 with the ridge along x at z = +h/2 (gable roofs,
    the triangle above a door, a tent)."""
    w, d, h = size
    v = [(-w / 2, -d / 2, -h / 2), (w / 2, -d / 2, -h / 2), (w / 2, d / 2, -h / 2), (-w / 2, d / 2, -h / 2),
         (-w / 2, 0, h / 2), (w / 2, 0, h / 2)]
    f = [(0, 1, 2, 3), (0, 4, 5, 1), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    return me


def fog_material(spec, density):
    key = f"fog:{spec}:{density}"
    if key in _MATS:
        return _MATS[key]
    parts = spec.split(":")
    col = rgb(parts[1]) if len(parts) > 1 else (0.8, 0.82, 0.85)
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    vn = m.node_tree.nodes
    vn.remove(vn["Principled BSDF"])
    vol = vn.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*col, 1)
    vol.inputs["Density"].default_value = density
    # a faint glow of its own: at night nothing lights a fog bank, but on screen it must read as a
    # pale wall rolling in
    if "Emission Color" in vol.inputs:
        vol.inputs["Emission Color"].default_value = (*col, 1)
        vol.inputs["Emission Strength"].default_value = 0.06
    # soft edges: density falls off towards the box sides so the bank has no hard wall
    tc = vn.new("ShaderNodeTexCoord")
    grad = vn.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mp = vn.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-1.0, -1.0, -1.0)   # Generated 0..1 -> -1..1
    mp.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
    m.node_tree.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    m.node_tree.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    nz = vn.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 3.0
    m.node_tree.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mul = vn.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    m.node_tree.links.new(grad.outputs["Fac"], mul.inputs[0])
    m.node_tree.links.new(nz.outputs["Fac"], mul.inputs[1])
    mul2 = vn.new("ShaderNodeMath")
    mul2.operation = "MULTIPLY"
    mul2.inputs[1].default_value = density * 3.0
    m.node_tree.links.new(mul.outputs[0], mul2.inputs[0])
    m.node_tree.links.new(mul2.outputs[0], vol.inputs["Density"])
    m.node_tree.links.new(vol.outputs[0], vn["Material Output"].inputs["Volume"])
    _MATS[key] = m
    return m


def lathe_mesh(name, profile, segments=40, cap=True):
    """profile: list of (radius, z) from bottom to top."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = [bm.verts.new((r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def cyl_mesh(name, r, h, segs=24, r2=None, bevel=0.0):
    r2 = r if r2 is None else r2
    prof = [(0.0001, -h / 2)]
    if bevel:
        prof += [(r - bevel, -h / 2), (r, -h / 2 + bevel)]
    else:
        prof += [(r, -h / 2)]
    prof += [(r2, h / 2 - bevel)] + ([(r2 - bevel, h / 2)] if bevel else []) + [(0.0001, h / 2)]
    return lathe_mesh(name, prof, segs, cap=False)


def key_vis(obj, frames_visible, n_frames):
    """Key hide_render/hide_viewport from a sorted list of (frame, visible) changes."""
    for f, vis in frames_visible:
        obj.hide_render = not vis
        obj.hide_viewport = not vis
        obj.keyframe_insert("hide_render", frame=f)
        obj.keyframe_insert("hide_viewport", frame=f)


def set_constant(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for fc in fcurves(ad.action):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


def fcurves(action):
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                out.extend(bag.fcurves)
    return out


def add_sway(o, deg, period, phase):
    """Wind: a slow noise on the lean (X and Y rotation) about the model's base. A modifier on a
    one-key curve, so it costs no baking and the rest pose stays the authored one."""
    for i in (0, 1):
        o.keyframe_insert("rotation_euler", index=i, frame=1)
    for fc in fcurves(o.animation_data.action):
        if fc.data_path == "rotation_euler" and fc.array_index in (0, 1):
            m = fc.modifiers.new("NOISE")
            m.strength = math.radians(deg) * 2
            m.scale = period
            m.phase = phase + 31 * fc.array_index
            m.depth = 1


def bake_channels(obj, data_path, frames, values, interp="LINEAR"):
    """Fast keyframing: values is a list of tuples (one per frame) or scalars."""
    if not obj.animation_data:
        obj.animation_data_create()
    if not obj.animation_data.action:
        obj.animation_data.action = bpy.data.actions.new(obj.name + "Action")
    act = obj.animation_data.action
    n = len(values[0]) if isinstance(values[0], (tuple, list)) else 1
    for i in range(n):
        idx = i if n > 1 else 0
        fc = None
        try:
            fc = act.fcurve_ensure_for_datablock(obj, data_path, index=idx) if hasattr(act, "fcurve_ensure_for_datablock") else None
        except Exception:
            fc = None
        if fc is None:
            # Fallback: insert one key to create the curve, then fill.
            if n > 1:
                getattr(obj, data_path.strip('[]"') if not data_path.startswith('[') else data_path)
            obj.keyframe_insert(data_path, index=idx if n > 1 else -1, frame=frames[0])
            fc = next(c for c in fcurves(act) if c.data_path == data_path and c.array_index == idx)
            fc.keyframe_points.clear()
        fc.keyframe_points.add(len(frames))
        co = []
        for f, v in zip(frames, values):
            co += [f, v[i] if n > 1 else v]
        fc.keyframe_points.foreach_set("co", co)
        fc.keyframe_points.foreach_set("interpolation", [{"CONSTANT": 0, "LINEAR": 1, "BEZIER": 2}[interp]] * len(frames))
        fc.update()


# ===================================================================== materials
_MATS = {}
SET_LIGHTS = {}   # (set id, light name) -> (light data, base energy), for per-shot switching
SET_GLOWS = {}    # (set id, light name) -> [(emission strength socket, base)], glows that follow a light


def principled(name, color, rough=0.5, metal=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    m.diffuse_color = (*color, 1)  # Workbench boards show this colour
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = spec
    return m


def add_noise_color(m, c0, c1, scale=8.0, detail=3.0, mapping=(1, 1, 1), bump=0.0, kind="noise", coords="Object", vertical=False):
    nt = m.node_tree
    n = nt.nodes
    ln = nt.links.new
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = mapping
    src = tc.outputs["Object" if vertical else coords]
    if vertical:
        # Walls: run the pattern along the wall (x + y) and up it (z), using world space.
        geo = n.new("ShaderNodeNewGeometry")
        sep = n.new("ShaderNodeSeparateXYZ")
        ln(geo.outputs["Position"], sep.inputs[0])
        add = n.new("ShaderNodeMath")
        add.operation = "ADD"
        ln(sep.outputs["X"], add.inputs[0])
        ln(sep.outputs["Y"], add.inputs[1])
        comb = n.new("ShaderNodeCombineXYZ")
        ln(add.outputs[0], comb.inputs["X"])
        ln(sep.outputs["Z"], comb.inputs["Y"])
        src = comb.outputs[0]
    ln(src, mp.inputs["Vector"])
    if kind == "wave":
        tex = n.new("ShaderNodeTexWave")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Distortion"].default_value = 6.0
        tex.inputs["Detail"].default_value = detail
        out = tex.outputs["Fac"]
    elif kind == "brick":
        tex = n.new("ShaderNodeTexBrick")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Color1"].default_value = (*c1, 1)
        tex.inputs["Color2"].default_value = (*c0, 1)
        tex.inputs["Mortar"].default_value = (*[min(1, x * 1.9 + 0.25) for x in c1], 1)
        tex.inputs["Mortar Size"].default_value = 0.018
        ln(mp.outputs["Vector"], tex.inputs["Vector"])
        ln(tex.outputs["Color"], b.inputs["Base Color"])
        if bump:
            bp = n.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            ln(tex.outputs["Fac"], bp.inputs["Height"])
            ln(bp.outputs["Normal"], b.inputs["Normal"])
        return m
    elif kind == "checker":
        tex = n.new("ShaderNodeTexChecker")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Color1"].default_value = (*c0, 1)
        tex.inputs["Color2"].default_value = (*c1, 1)
        ln(mp.outputs["Vector"], tex.inputs["Vector"])
        ln(tex.outputs["Color"], b.inputs["Base Color"])
        return m
    else:
        tex = n.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = detail
        out = tex.outputs["Fac"]
    ln(mp.outputs["Vector"], tex.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c0, 1)
    ramp.color_ramp.elements[1].color = (*c1, 1)
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[1].position = 0.7
    ln(out, ramp.inputs["Fac"])
    ln(ramp.outputs["Color"], b.inputs["Base Color"])
    if bump:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        ln(out, bp.inputs["Height"])
        ln(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def shade(c, k):
    return tuple(min(1.0, x * k) for x in c)


def _wall_coords(nt):
    """World-space (along the wall, up the wall) coordinates, so a pattern keeps its size on
    walls of any length or direction."""
    n, ln = nt.nodes, nt.links.new
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    ln(geo.outputs["Position"], sep.inputs[0])
    add = n.new("ShaderNodeMath")
    add.operation = "ADD"
    ln(sep.outputs["X"], add.inputs[0])
    ln(sep.outputs["Y"], add.inputs[1])
    comb = n.new("ShaderNodeCombineXYZ")
    ln(add.outputs[0], comb.inputs["X"])
    ln(sep.outputs["Z"], comb.inputs["Y"])
    return comb.outputs[0]


def _base_color_source(m):
    """The socket feeding Base Color (unlinked from it), or None when the colour is constant."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    links = [lk for lk in nt.links if lk.to_socket == b.inputs["Base Color"]]
    if not links:
        return None
    src = links[0].from_socket
    nt.links.remove(links[0])
    return src


def add_grime(m, low=0.62, height=0.55, top=0.9, ceiling=None):
    """Darken a surface towards the floor (and the ceiling line), as dirt and bounce shadow do in a
    lived-in room. Uses world z, so it works on any wall piece."""
    nt = m.node_tree
    n, ln = nt.nodes, nt.links.new
    b = n["Principled BSDF"]
    src = _base_color_source(m)
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    ln(geo.outputs["Position"], sep.inputs[0])
    ramp = n.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.0
    ramp.inputs["From Max"].default_value = height
    ramp.inputs["To Min"].default_value = low
    ramp.inputs["To Max"].default_value = 1.0
    ramp.interpolation_type = "SMOOTHSTEP"
    ln(sep.outputs["Z"], ramp.inputs["Value"])
    fac = ramp.outputs["Result"]
    if ceiling:
        r2 = n.new("ShaderNodeMapRange")
        r2.inputs["From Min"].default_value = ceiling - 0.45
        r2.inputs["From Max"].default_value = ceiling
        r2.inputs["To Min"].default_value = 1.0
        r2.inputs["To Max"].default_value = top
        r2.interpolation_type = "SMOOTHSTEP"
        ln(sep.outputs["Z"], r2.inputs["Value"])
        mul0 = n.new("ShaderNodeMath")
        mul0.operation = "MULTIPLY"
        ln(fac, mul0.inputs[0])
        ln(r2.outputs["Result"], mul0.inputs[1])
        fac = mul0.outputs[0]
    mul = n.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    if src is None:
        mul.inputs[0].default_value = b.inputs["Base Color"].default_value[:3]
    else:
        ln(src, mul.inputs[0])
    ln(fac, mul.inputs["Scale"])
    ln(mul.outputs[0], b.inputs["Base Color"])
    return m


def _grain(nt, vec, scale, c0, c1, stretch=(1, 0.12, 0.12)):
    """Wood grain colour from a stretched wave texture."""
    n, ln = nt.nodes, nt.links.new
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    ln(vec, mp.inputs["Vector"])
    w = n.new("ShaderNodeTexWave")
    w.inputs["Scale"].default_value = scale
    w.inputs["Distortion"].default_value = 5.0
    w.inputs["Detail"].default_value = 4.0
    ln(mp.outputs["Vector"], w.inputs["Vector"])
    r = n.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*c0, 1)
    r.color_ramp.elements[1].color = (*c1, 1)
    ln(w.outputs["Fac"], r.inputs["Fac"])
    return r.outputs["Color"]


def boards(m, col, board_h=0.2, board_w=1.6, vertical=True, groove=0.012, vary=0.16, offset=0.5, square=False, grout=None, bump=0.2):
    """Planks, floorboards, tiles or roof shingles: a brick texture with per-board colour
    variation, a dark (or light, for tile grout) joint, wood grain on boards, and a bumped joint."""
    nt = m.node_tree
    n, ln = nt.nodes, nt.links.new
    b = n["Principled BSDF"]
    if vertical:
        vec = _wall_coords(nt)
    else:
        tc = n.new("ShaderNodeTexCoord")
        vec = tc.outputs["Object"]
    br = n.new("ShaderNodeTexBrick")
    br.offset = offset
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Row Height"].default_value = board_h
    br.inputs["Brick Width"].default_value = board_h if square else board_w
    br.inputs["Mortar Size"].default_value = groove
    br.inputs["Mortar Smooth"].default_value = 0.2
    br.inputs["Bias"].default_value = 0.0
    br.inputs["Color1"].default_value = (*shade(col, 1 - vary), 1)
    br.inputs["Color2"].default_value = (*shade(col, 1 + vary * 0.6), 1)
    joint = grout if grout is not None else shade(col, 0.35)
    br.inputs["Mortar"].default_value = (*joint, 1)
    ln(vec, br.inputs["Vector"])
    color = br.outputs["Color"]
    if not square:
        # multiply in a soft grain so long boards don't read as flat paint
        g = _grain(nt, vec, 2.2, (0.82, 0.82, 0.82), (1.08, 1.08, 1.08), stretch=(0.35, 1.0, 1.0) if vertical else (1, 0.18, 0.18))
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        ln(color, mix.inputs["A"])
        ln(g, mix.inputs["B"])
        color = mix.outputs["Result"]
    ln(color, b.inputs["Base Color"])
    if bump:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.01
        inv = n.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        ln(br.outputs["Fac"], inv.inputs[1])
        ln(inv.outputs[0], bp.inputs["Height"])
        ln(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def stones(m, col, scale=3.0, vertical=True, mortar=None, vary=0.22, bump=0.35, edge=0.06):
    """Irregular stones (rubble walls, cobbles, rock) from a Voronoi distance-to-edge: each cell
    gets its own shade, the edges become mortar and the bump rounds every stone."""
    nt = m.node_tree
    n, ln = nt.nodes, nt.links.new
    b = n["Principled BSDF"]
    if vertical:
        vec = _wall_coords(nt)
    else:
        vec = n.new("ShaderNodeTexCoord").outputs["Object"]
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.35 if vertical else 1.0, 1.0)
    ln(vec, mp.inputs["Vector"])
    vo = n.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = scale
    ln(mp.outputs["Vector"], vo.inputs["Vector"])
    vc = n.new("ShaderNodeTexVoronoi")            # F1 gives each stone a random colour
    vc.inputs["Scale"].default_value = scale
    ln(mp.outputs["Vector"], vc.inputs["Vector"])
    shade_r = n.new("ShaderNodeValToRGB")
    shade_r.color_ramp.elements[0].color = (*shade(col, 1 - vary), 1)
    shade_r.color_ramp.elements[1].color = (*shade(col, 1 + vary * 0.7), 1)
    sepc = n.new("ShaderNodeSeparateColor")
    ln(vc.outputs["Color"], sepc.inputs[0])
    ln(sepc.outputs[0], shade_r.inputs["Fac"])
    nz = n.new("ShaderNodeTexNoise")              # weathering inside each stone
    nz.inputs["Scale"].default_value = scale * 6
    nz.inputs["Detail"].default_value = 4
    ln(mp.outputs["Vector"], nz.inputs["Vector"])
    mixn = n.new("ShaderNodeMix")
    mixn.data_type = "RGBA"
    mixn.blend_type = "MULTIPLY"
    mixn.inputs["Factor"].default_value = 0.35
    ln(shade_r.outputs["Color"], mixn.inputs["A"])
    ln(nz.outputs["Color"], mixn.inputs["B"])
    edge_r = n.new("ShaderNodeMapRange")
    edge_r.inputs["From Min"].default_value = 0.0
    edge_r.inputs["From Max"].default_value = edge
    ln(vo.outputs["Distance"], edge_r.inputs["Value"])
    mixm = n.new("ShaderNodeMix")
    mixm.data_type = "RGBA"
    ln(edge_r.outputs["Result"], mixm.inputs["Factor"])
    mixm.inputs["A"].default_value = (*(mortar or shade(col, 0.45)), 1)
    ln(mixn.outputs["Result"], mixm.inputs["B"])
    ln(mixm.outputs["Result"], b.inputs["Base Color"])
    if bump:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.03
        ln(edge_r.outputs["Result"], bp.inputs["Height"])
        ln(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def rug_pattern(m, col, accent=None):
    """A woven rug: two border bands, a diamond field and fine weave noise (Generated coords, so the
    pattern fits the rug whatever its size)."""
    nt = m.node_tree
    n, ln = nt.nodes, nt.links.new
    b = n["Principled BSDF"]
    accent = accent or tuple(min(1.0, 1.0 - x * 0.6) * 0.75 for x in col)
    gold = (0.62, 0.42, 0.12)
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    ln(tc.outputs["Generated"], sep.inputs[0])

    def edge_dist():
        parts = []
        for ax in ("X", "Y"):
            a = n.new("ShaderNodeMath")
            a.operation = "SUBTRACT"
            ln(sep.outputs[ax], a.inputs[1])
            a.inputs[0].default_value = 1.0
            mn = n.new("ShaderNodeMath")
            mn.operation = "MINIMUM"
            ln(sep.outputs[ax], mn.inputs[0])
            ln(a.outputs[0], mn.inputs[1])
            parts.append(mn.outputs[0])
        mn = n.new("ShaderNodeMath")
        mn.operation = "MINIMUM"
        ln(parts[0], mn.inputs[0])
        ln(parts[1], mn.inputs[1])
        return mn.outputs[0]

    d = edge_dist()
    ramp = n.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*shade(accent, 0.8), 1)
    for pos, c in ((0.035, gold), (0.05, accent), (0.1, gold), (0.115, col)):
        e = cr.elements.new(pos)
        e.color = (*c, 1)
    cr.elements[-1].color = (*col, 1)
    ln(d, ramp.inputs["Fac"])
    # diamond lattice in the field
    rot = n.new("ShaderNodeMapping")
    rot.inputs["Rotation"].default_value = (0, 0, math.radians(45))
    ln(tc.outputs["Generated"], rot.inputs["Vector"])
    chk = n.new("ShaderNodeTexChecker")
    chk.inputs["Scale"].default_value = 7.0
    chk.inputs["Color1"].default_value = (*col, 1)
    chk.inputs["Color2"].default_value = (*shade(col, 0.78), 1)
    ln(rot.outputs["Vector"], chk.inputs["Vector"])
    inner = n.new("ShaderNodeMath")
    inner.operation = "GREATER_THAN"
    inner.inputs[1].default_value = 0.115
    ln(d, inner.inputs[0])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    ln(inner.outputs[0], mix.inputs["Factor"])
    ln(ramp.outputs["Color"], mix.inputs["A"])
    ln(chk.outputs["Color"], mix.inputs["B"])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 220
    nz.inputs["Detail"].default_value = 2
    ln(tc.outputs["Object"], nz.inputs["Vector"])
    mixn = n.new("ShaderNodeMix")
    mixn.data_type = "RGBA"
    mixn.blend_type = "MULTIPLY"
    mixn.inputs["Factor"].default_value = 0.25
    ln(mix.outputs["Result"], mixn.inputs["A"])
    ln(nz.outputs["Color"], mixn.inputs["B"])
    ln(mixn.outputs["Result"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.15
    ln(nz.outputs["Fac"], bp.inputs["Height"])
    ln(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def water_material(name, col):
    """Sea or harbour water: dark, glossy, with large and small waves in the normal."""
    m = principled(name, col, 0.06, spec=0.7)
    nt = m.node_tree
    n, ln = nt.nodes, nt.links.new
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.35
    nz.inputs["Detail"].default_value = 6
    nz.inputs["Roughness"].default_value = 0.6
    ln(tc.outputs["Object"], nz.inputs["Vector"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.2
    ln(nz.outputs["Fac"], bp.inputs["Height"])
    ln(bp.outputs["Normal"], b.inputs["Normal"])
    r = n.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*shade(col, 0.7), 1)
    r.color_ramp.elements[1].color = (*shade(col, 1.25), 1)
    ln(nz.outputs["Fac"], r.inputs["Fac"])
    ln(r.outputs["Color"], b.inputs["Base Color"])
    return m


def emissive(name, color, strength, alpha=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    m.diffuse_color = (*color, 1)
    if alpha is None:
        nt.links.new(em.outputs[0], out.inputs[0])
    else:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        m.surface_render_method = "BLENDED"
    return m


def material(spec, textures=None):
    """Material from a 'kind:#hex[:extra]' spec. Cached."""
    if spec in _MATS:
        return _MATS[spec]
    parts = spec.split(":")
    kind = parts[0]
    col = rgb(parts[1]) if len(parts) > 1 and parts[1].startswith("#") else (0.5, 0.5, 0.5)
    extra = parts[2] if len(parts) > 2 else None
    name = spec
    if kind in ("plastic", "paint", "ceramic"):
        m = principled(name, col, 0.42 if kind == "plastic" else 0.55 if kind == "paint" else 0.3)
        add_noise_color(m, shade(col, 0.96), shade(col, 1.03), scale=3.0)
    elif kind == "carpaint":
        m = principled(name, col, 0.25, spec=0.8)
    elif kind in ("wall", "plaster"):
        m = principled(name, col, 0.85)
        if kind == "plaster":
            add_noise_color(m, shade(col, 0.84), shade(col, 1.06), scale=2.2, detail=6, bump=0.12)
        else:
            add_noise_color(m, shade(col, 0.93), shade(col, 1.04), scale=1.5, detail=4, bump=0.04)
        add_grime(m)
    elif kind == "wallpaper":
        m = principled(name, col, 0.8)
        add_noise_color(m, shade(col, 0.86), shade(col, 1.06), scale=9, mapping=(1, 0.0, 1), kind="wave", vertical=True)
        add_grime(m)
    elif kind == "planks":            # wooden plank walls (cabins, cottages, boathouses)
        m = principled(name, col, 0.7)
        boards(m, col, board_h=0.19, board_w=2.1, vertical=True, groove=0.02, vary=0.2, bump=0.3)
        add_grime(m, low=0.7)
    elif kind in ("wood", "floor_wood"):
        m = principled(name, col, 0.45 if kind == "floor_wood" else 0.55)
        if kind == "floor_wood":
            boards(m, col, board_h=0.17, board_w=1.3, vertical=False, groove=0.014, vary=0.18, bump=0.25)
        else:
            add_noise_color(m, shade(col, 0.78), shade(col, 1.12), scale=3.0, detail=6, mapping=(1, 0.15, 0.15), kind="wave")
    elif kind in ("tile", "tile_floor"):
        m = principled(name, col, 0.25, spec=0.6)
        boards(m, col, board_h=0.15 if kind == "tile" else 0.3, square=True, vertical=kind == "tile", groove=0.03,
               vary=0.06, offset=0.0, grout=shade(col, 0.72) if sum(col) < 1.2 else (0.55, 0.53, 0.5), bump=0.15)
    elif kind == "shingle":           # roof tiles / shingles on a sloped roof slab
        m = principled(name, col, 0.8)
        boards(m, col, board_h=0.22, board_w=0.32, vertical=False, groove=0.035, vary=0.18, bump=0.45)
    elif kind in ("stone", "cobble", "rock"):
        m = principled(name, col, 0.9 if kind != "cobble" else 0.7)
        if kind == "stone":
            stones(m, col, scale=3.2, vertical=True)
            add_grime(m, low=0.7)
        elif kind == "cobble":
            stones(m, col, scale=8.0, vertical=False, bump=0.5)
        else:
            stones(m, col, scale=0.9, vertical=False, vary=0.15, bump=0.6, edge=0.02, mortar=shade(col, 0.6))
    elif kind == "sand":
        m = principled(name, col, 0.95)
        add_noise_color(m, shade(col, 0.88), shade(col, 1.06), scale=40, detail=3, bump=0.06)
        nt = m.node_tree
        w = nt.nodes.new("ShaderNodeTexWave")
        w.inputs["Scale"].default_value = 1.6
        w.inputs["Distortion"].default_value = 3.0
        nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], w.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.2
        nt.links.new(w.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    elif kind == "water":
        m = water_material(name, col)
    elif kind == "snow":
        m = principled(name, col, 0.55)
        add_noise_color(m, shade(col, 0.9), col, scale=6, detail=4, bump=0.15)
    elif kind == "iron":              # cast iron: stoves, lamp posts, railings
        m = principled(name, col, 0.55, metal=0.7)
        add_noise_color(m, shade(col, 0.8), shade(col, 1.15), scale=12, detail=4, bump=0.1)
    elif kind == "brick":
        m = principled(name, col, 0.8)
        add_noise_color(m, shade(col, 0.82), col, scale=1.6, mapping=(1, 2.2, 1), kind="brick", bump=0.25, vertical=True)
        add_grime(m, low=0.75)
    elif kind in ("concrete", "pavers", "asphalt", "floor_vinyl", "ceiling_tile"):
        rough = {"concrete": 0.85, "pavers": 0.8, "asphalt": 0.9, "floor_vinyl": 0.35, "ceiling_tile": 0.9}[kind]
        m = principled(name, col, rough)
        if kind == "pavers":
            add_noise_color(m, shade(col, 0.86), col, scale=1.25, mapping=(1, 1, 1), kind="brick", bump=0.12)
        elif kind == "floor_vinyl":
            add_noise_color(m, shade(col, 0.93), shade(col, 1.04), scale=3.0, kind="checker")   # ~30 cm squares
        elif kind == "ceiling_tile":
            add_noise_color(m, shade(col, 0.9), col, scale=1.6, kind="brick", bump=0.05)
        else:
            add_noise_color(m, shade(col, 0.85), shade(col, 1.08), scale=6, detail=6, bump=0.08)
    elif kind == "grass":
        m = principled(name, col, 0.9)
        add_noise_color(m, shade(col, 0.75), shade(col, 1.15), scale=5, detail=8, bump=0.3)
    elif kind in ("leaf",):
        m = principled(name, col, 0.7)
        add_noise_color(m, shade(col, 0.78), shade(col, 1.12), scale=6, detail=4, bump=0.25)
    elif kind == "bark":
        m = principled(name, col, 0.85)
        add_noise_color(m, shade(col, 0.7), shade(col, 1.1), scale=4, mapping=(1, 1, 0.2), kind="wave")
    elif kind == "rug":
        m = principled(name, col, 0.95)
        rug_pattern(m, col, rgb(extra) if extra and extra.startswith("#") else None)
    elif kind in ("fabric", "lampshade"):
        m = principled(name, col, 0.9)
        add_noise_color(m, shade(col, 0.9), shade(col, 1.06), scale=60, detail=2, bump=0.05)
        if kind == "lampshade":
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Emission Color"].default_value = (*col, 1)
            b.inputs["Emission Strength"].default_value = 1.6
    elif kind == "metal":
        m = principled(name, col, 0.35, metal=0.8)
    elif kind == "rubber":
        m = principled(name, col, 0.8)
    elif kind == "roof":
        m = principled(name, col, 0.8)
        add_noise_color(m, shade(col, 0.8), col, scale=2.2, mapping=(1, 3, 1), kind="brick", vertical=True)
    elif kind == "glass":
        m = principled(name, col, 0.08, spec=1.0)
    elif kind == "clearglass":        # window glass you can see the sky and the set through
        m = principled(name, col, 0.04, spec=1.0)
        nt = m.node_tree
        out = nt.nodes["Material Output"]
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.18
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(nt.nodes["Principled BSDF"].outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        m.surface_render_method = "BLENDED"
    elif kind in ("emit", "screen"):
        strength = float(extra) if extra else 4.0
        m = emissive(name, col, strength)
    elif kind == "ghost":             # a spirit: see-through in the middle, glowing at the edges
        m = ghost_material(name, col, float(extra) if extra else 1.0)
    elif kind.startswith("window_"):
        m = window_material(name, kind, col)
    elif kind == "photo":
        m = photo_material(name, parts[1], textures)
    elif kind == "monitor":
        m = emissive(name, rgb("#0B2A1E"), 1.0)
        nt = m.node_tree
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value = 3.0
        wave.inputs["Distortion"].default_value = 0.0
        wave.bands_direction = "X"
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.96
        ramp.color_ramp.elements[0].color = (0.01, 0.05, 0.03, 1)
        ramp.color_ramp.elements[1].position = 1.0
        ramp.color_ramp.elements[1].color = (0.3, 1.0, 0.6, 1)
        nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        em = [n for n in nt.nodes if n.type == "EMISSION"][0]
        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
        em.inputs["Strength"].default_value = 3.0
    else:
        m = principled(name, col, 0.5)
    _MATS[spec] = m
    return m


def ghost_material(name, col, strength=1.0):
    """Translucent glowing body for ghosts and spirits: mostly transparent where it faces the
    camera, a soft glow towards its silhouette (Fresnel), so it reads as 'not solid' at a glance."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    for nd in list(nodes):
        if nd.type != "OUTPUT_MATERIAL":
            nodes.remove(nd)
    out = [nd for nd in nodes if nd.type == "OUTPUT_MATERIAL"][0]
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*col, 1)
    em.inputs["Strength"].default_value = 1.6 * strength
    tr = nodes.new("ShaderNodeBsdfTransparent")
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.55
    ramp = nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.0
    ramp.inputs["From Max"].default_value = 1.0
    ramp.inputs["To Min"].default_value = 0.35
    ramp.inputs["To Max"].default_value = 1.0
    links.new(lw.outputs["Facing"], ramp.inputs["Value"])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(ramp.outputs["Result"], mix.inputs[0])
    links.new(tr.outputs[0], mix.inputs[1])
    links.new(em.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    if hasattr(m, "use_transparency_overlap"):
        m.use_transparency_overlap = False
    m.diffuse_color = (*col, 0.5)
    return m


def window_material(name, kind, col):
    """Bright sky/outside backdrop: gradient + soft shapes, emissive so it reads as daylight or night."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    if kind == "window_night":
        ramp.color_ramp.elements[0].color = (*rgb("#0A1022"), 1)
        ramp.color_ramp.elements[1].color = (*rgb("#1F3566"), 1)
        strength = 1.2
    elif kind == "window_storm":      # bruised grey-blue sky, no lights
        ramp.color_ramp.elements[0].color = (*rgb("#1A2028"), 1)
        ramp.color_ramp.elements[1].color = (*rgb("#46566A"), 1)
        strength = 0.8
    elif kind == "window_dusk":       # warm horizon under a blue sky
        ramp.color_ramp.elements[0].color = (*rgb("#F0A35E"), 1)
        ramp.color_ramp.elements[1].color = (*rgb("#3A4E7A"), 1)
        strength = 1.6
    elif kind == "window_class":
        ramp.color_ramp.elements[0].color = (*shade(col, 0.55), 1)
        ramp.color_ramp.elements[1].color = (*col, 1)
        strength = 0.9
    else:
        ramp.color_ramp.elements[0].color = (*col, 1)
        ramp.color_ramp.elements[1].color = (*rgb("#FFF6E8"), 1)
        strength = 2.2
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    col_out = ramp.outputs["Color"]
    if kind == "window_night":
        # City lights: a few warm dots low in the frame.
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 18
        nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
        r2 = nt.nodes.new("ShaderNodeValToRGB")
        r2.color_ramp.elements[0].position = 0.0
        r2.color_ramp.elements[0].color = (1.0, 0.75, 0.4, 1)
        r2.color_ramp.elements[1].position = 0.08
        r2.color_ramp.elements[1].color = (0, 0, 0, 1)
        nt.links.new(vor.outputs["Distance"], r2.inputs["Fac"])
        low = nt.nodes.new("ShaderNodeMath")
        low.operation = "LESS_THAN"
        low.inputs[1].default_value = 0.45
        nt.links.new(sep.outputs["Z"], low.inputs[0])
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        nt.links.new(r2.outputs["Color"], mul.inputs[0])
        nt.links.new(low.outputs[0], mul.inputs["Scale"])
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        nt.links.new(ramp.outputs["Color"], add.inputs[0])
        nt.links.new(mul.outputs[0], add.inputs[1])
        col_out = add.outputs[0]
    elif kind == "window_class":
        # Classroom interior hints: horizontal bands.
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value = 2.0
        wave.bands_direction = "Z"
        nt.links.new(tc.outputs["Generated"], wave.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["Factor"].default_value = 0.15
        nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
        nt.links.new(wave.outputs["Color"], mix.inputs["B"])
        col_out = mix.outputs["Result"]
    nt.links.new(col_out, em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def photo_material(name, which, textures):
    path = (textures or {}).get("photo_" + which)
    m = principled(name, (0.8, 0.7, 0.6), 0.35)
    if path:
        img = bpy.data.images.load(str(path))
        nt = m.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Generated"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def draw_photos(out_dir):
    """Small framed pictures for set dressing (grandma portrait, landscape)."""
    from PIL import Image, ImageDraw
    out = {}
    im = Image.new("RGB", (256, 320), (236, 214, 178))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 256, 320], fill=(196, 170, 140))
    d.rectangle([60, 150, 196, 320], fill=(150, 72, 90))
    d.rounded_rectangle([82, 46, 174, 150], 30, fill=(232, 186, 150))
    d.pieslice([68, 20, 188, 110], 180, 360, fill=(220, 220, 225))
    d.ellipse([70, 40, 96, 120], fill=(220, 220, 225))
    d.ellipse([160, 40, 186, 120], fill=(220, 220, 225))
    for x in (108, 148):
        d.ellipse([x - 8, 86, x + 8, 102], fill=(40, 30, 30))
    d.arc([108, 104, 148, 130], 20, 160, fill=(60, 30, 30), width=4)
    p = out_dir / "photo_grandma.png"
    im.save(p)
    out["photo_grandma"] = p
    im = Image.new("RGB", (320, 240), (150, 200, 235))
    d = ImageDraw.Draw(im)
    d.polygon([(0, 170), (90, 90), (170, 160), (240, 100), (320, 150), (320, 240), (0, 240)], fill=(90, 130, 80))
    d.ellipse([240, 20, 290, 70], fill=(255, 230, 160))
    p = out_dir / "photo_landscape.png"
    im.save(p)
    out["photo_landscape"] = p
    im = Image.new("RGB", (240, 320), (205, 190, 170))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([70, 60, 170, 170], 28, fill=(232, 186, 150))
    d.rectangle([50, 180, 190, 320], fill=(70, 90, 120))
    p = out_dir / "photo_portrait.png"
    im.save(p)
    out["photo_portrait"] = p
    return out


# ===================================================================== sets
_MODEL_CACHE = {}


def library_object(mid, variant, name, coll, textures=None):
    """A library model as a new object; the mesh is built once per (model, variant) and shared.
    Moving parts (wheels) come as child objects named NAME.part with a "spin_part" property."""
    from library import builders
    key = (mid, json.dumps(variant or {}, sort_keys=True))
    if key not in _MODEL_CACHE:
        proto = builders.build(mid, lambda spec: material(spec, textures), coll=None, name=f"LIB {mid}", **(variant or {}))
        parts = [(ch["spin_part"], ch.data, tuple(ch.location)) for ch in proto.children]
        for o in [proto] + list(proto.children):
            bpy.context.scene.collection.objects.unlink(o) if o.name in bpy.context.scene.collection.objects else None
        _MODEL_CACHE[key] = (proto.data, parts)
    data, parts = _MODEL_CACHE[key]
    o = bpy.data.objects.new(name, data)
    (coll or bpy.context.scene.collection).objects.link(o)
    for part, pdata, piv in parts:
        ch = bpy.data.objects.new(f"{name}.{part}", pdata)
        (coll or bpy.context.scene.collection).objects.link(ch)
        ch.parent = o
        ch.location = piv
        ch["spin_part"] = part
    return o


def build_set(set_, coll, textures):
    ox, oy, oz = set_.offset
    objs = {}
    for e in set_.elements:
        shape = e["shape"]
        if e.get("hidden"):
            continue            # collision boxes of library models: for QC, never rendered
        if shape == "model":
            x, y, z = e["origin"]
            o = library_object(e["model"], e.get("variant"), f"{set_.id}/{e['name']}", coll, textures)
            o.location = (x + ox, y + oy, z + oz)
            o.rotation_euler = (0, 0, math.radians(e.get("rot", 0.0)))
            k = e.get("scale", 1.0)
            o.scale = (k, k, k)
            objs[o.name] = o
            from kit.library import model as lib_model, sway_for
            sw = sway_for(lib_model(e["model"]), getattr(set_, "kind", None) == "exterior", e.get("sway"))
            if sw:
                add_sway(o, sw[0], sw[1], zlib.crc32(o.name.encode()) % 997)
            continue
        x, y, z = e["at"]
        loc = (x + ox, y + oy, z + oz)
        mat = material(e["mat"], textures)
        e = dict(e, name=f"{set_.id}/{e['name']}")
        if shape == "box":
            me = box_mesh(e["name"], e["size"], e.get("bevel", 0.0 if min(e["size"]) < 0.03 else 0.008), segs=2)
            o = new_obj(e["name"], me, coll=coll)
        elif shape == "cyl":
            r, _, h = e["size"]
            o = new_obj(e["name"], cyl_mesh(e["name"], r, h, 20, bevel=min(0.02, r * 0.2)), coll=coll)
        elif shape == "cone":
            r, r2, h = e["size"]
            o = new_obj(e["name"], cyl_mesh(e["name"], r, h, 20, r2=r2), coll=coll)
        elif shape == "sphere":
            r = e["size"]
            prof = [(r * math.sin(math.pi * i / 10) + 0.0001, -r * math.cos(math.pi * i / 10)) for i in range(11)]
            o = new_obj(e["name"], lathe_mesh(e["name"], prof, 16, cap=False), coll=coll)
        elif shape == "plane":
            w, d, h = e["size"]
            me = box_mesh(e["name"], (max(w, 0.002), max(d, 0.002), max(h, 0.002)))
            o = new_obj(e["name"], me, coll=coll)
        elif shape == "prism":
            o = new_obj(e["name"], prism_mesh(e["name"], e["size"]), coll=coll)
        elif shape == "fog":
            # a bank of fog or mist: a volume box, invisible to QC and to actors
            w, d, h = e["size"]
            o = new_obj(e["name"], box_mesh(e["name"], (w, d, h)), coll=coll)
            mat = fog_material(e["mat"], e.get("density", 0.15))
        elif shape == "text":
            cu = bpy.data.curves.new(e["name"], "FONT")
            cu.body = e["text"]
            cu.align_x = "CENTER"
            cu.align_y = "CENTER"
            cu.size = e["size"]
            cu.extrude = 0.01
            cu.font = FONT_BOLD
            o = new_obj(e["name"], cu, coll=coll)
            face = e.get("face", "-y")
            o.rotation_euler = {"-y": (math.pi / 2, 0, 0), "y": (math.pi / 2, 0, math.pi), "x": (math.pi / 2, 0, math.pi / 2), "-x": (math.pi / 2, 0, -math.pi / 2)}[face]
        else:
            continue
        o.location = loc
        if shape != "text":
            o.rotation_euler = (math.radians(e.get("rx", 0)), math.radians(e.get("ry", 0)), math.radians(e.get("rot", 0)))
            if shape in ("cyl", "cone") and e.get("rx"):
                pass
        if e.get("glow"):
            # a lamp's glass, a stove's window, the lens: its glow follows the named light's level,
            # so switching the light off darkens the visible source too
            mat = mat.copy()
            for nd in mat.node_tree.nodes:
                if nd.type == "EMISSION":
                    SET_GLOWS.setdefault((set_.id, e["glow"]), []).append((nd.inputs["Strength"], nd.inputs["Strength"].default_value))
        o.data.materials.append(mat)
        objs[e["name"]] = o
    for i, lt in enumerate(set_.lights):
        kind = lt["type"].upper()
        ld = bpy.data.lights.new(f"{set_.id}.light{i}", kind if kind != "AREA" else "AREA")
        ld.color = rgb(lt.get("color", "#FFFFFF"))
        ld.energy = lt.get("power", 50)
        if kind == "AREA":
            ld.size = lt.get("size", 1.0)
            ld.shape = "SQUARE"
        if kind == "POINT":
            ld.shadow_soft_size = lt.get("radius", 0.1)
        if hasattr(ld, "use_custom_distance"):
            ld.use_custom_distance = True
            ld.cutoff_distance = 14
        lo = new_obj(f"{set_.id}.light{i}", ld, coll=coll)
        if lt.get("name"):
            SET_LIGHTS[(set_.id, lt["name"])] = (ld, ld.energy)
        x, y, z = lt["at"]
        lo.location = (x + ox, y + oy, z + oz)
        rot = lt.get("rot", (0, 0, 0))
        lo.rotation_euler = tuple(math.radians(v) for v in rot)
    return objs


# ===================================================================== weather and atmosphere
WEATHER = {
    # kind: (drops per m^2 of ground, fall speed m/s, drift m/s, size, colour, emission)
    "rain": dict(density=12, speed=7.5, wind=1.2, size=(0.004, 0.004, 0.22), color="#B8C6D8", glow=0.22, sway=0.0),
    "storm": dict(density=22, speed=11.0, wind=4.0, size=(0.005, 0.005, 0.3), color="#B8C6D8", glow=0.3, sway=0.0),
    "snow": dict(density=10, speed=0.8, wind=0.25, size=(0.022, 0.022, 0.022), color="#F4F7FF", glow=0.5, sway=0.25),
    "dust": dict(density=4, speed=0.03, wind=0.05, size=(0.006, 0.006, 0.006), color="#FFE7B8", glow=2.5, sway=0.08),
    "embers": dict(density=2, speed=-0.6, wind=0.3, size=(0.012, 0.012, 0.012), color="#FF9A3A", glow=8.0, sway=0.2),
    # atmosphere layers (2026-12): things drifting through the air make the air itself visible
    "leaves": dict(density=0.35, speed=0.7, wind=0.9, size=(0.07, 0.045, 0.004), color="#C8702E", glow=0.0, sway=0.6,
                   tumble=2.5, palette=("#C8702E", "#D9A23A", "#9C4A2A", "#7FA040")),
    "petals": dict(density=0.5, speed=0.45, wind=0.7, size=(0.035, 0.03, 0.003), color="#F4A9C0", glow=0.0, sway=0.5,
                   tumble=3.0, palette=("#F4A9C0", "#FBD3DE", "#F7F0F2")),
    "ash": dict(density=1.2, speed=0.35, wind=0.3, size=(0.02, 0.02, 0.003), color="#8A8A8E", glow=0.0, sway=0.35,
                tumble=2.0, palette=("#6E6E72", "#9A9A9E", "#4A4A4E")),
    "fireflies": dict(density=0.25, speed=0.0, wind=0.08, size=(0.014, 0.014, 0.014), color="#D8FF7A", glow=14.0, sway=0.35,
                      blink=1.4, bob=0.25),
    "shafts": dict(count=5, color="#FFE2A8", glow=0.12),
}


def _layers(w):
    """A scene's "weather": a kind, {"kind": .., "amount": ..}, or a list of either (layers)."""
    if not w:
        return []
    if not isinstance(w, list):
        w = [w]
    return [{"kind": x} if isinstance(x, str) else dict(x) for x in w]


def build_weather(scene, plan, sp, n_frames):
    """Rain, snow, dust motes, embers, falling leaves or petals, ash, fireflies and sun shafts
    for every scene that asks for them ("weather": "rain", {"kind": "snow", "amount": 0.6}, or a
    list of layers: ["dust", "leaves", "shafts"]). Each particle layer is one geometry-nodes point
    cloud over the set's camera area; each particle's position is a pure function of scene time,
    so any frame renders the same whether the movie is rendered whole or in chunks."""
    coll = None
    for sc in sp["scenes"]:
        layers = _layers(sc.get("weather"))
        if not layers:
            continue
        shots = [s for s in plan.shots if s["scene"] == sc["id"]]
        if not shots:
            continue
        st = plan.sets[shots[0]["set"]]
        if coll is None:
            coll = bpy.data.collections.new("WEATHER")
            scene.collection.children.link(coll)
        f0 = plan.frame(min(s["t0"] for s in shots))
        f1 = plan.frame(max(s["t1"] for s in shots))
        vis = [(1, False), (f0, True), (f1, False)] if f0 > 1 else [(1, True), (f1, False)]
        for li, w in enumerate(layers):
            if w["kind"] == "shafts":
                objs = _sun_shafts(plan, sc, st, shots, w, coll, li)
            else:
                objs = [_particle_layer(plan, sc, st, w, coll, li)]
            for o in objs:
                key_vis(o, vis, n_frames)


def _particle_layer(plan, sc, st, w, coll, li):
    cfg = WEATHER[w["kind"]]
    x0, y0, x1, y1 = st.camera_bounds or st.bounds
    m = w.get("margin", 3.0)
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
    ox, oy, oz = st.offset
    top = w.get("height", 7.0 if st.kind == "exterior" else 4.0)
    if w["kind"] == "fireflies":
        top = w.get("height", 2.2)
    count = int(min(60000, cfg["density"] * w.get("amount", 1.0) * (x1 - x0) * (y1 - y0) * (top / 7.0 if st.kind == "exterior" else 1.0)))
    tag = f"{sc['id']}_{li}_{w['kind']}"
    me = bpy.data.meshes.new(f"weather_{tag}")
    o = new_obj(f"WEATHER {tag}", me, coll=coll)
    o.location = (ox, oy, oz)
    mod = o.modifiers.new("weather", "NODES")
    ng = bpy.data.node_groups.new(f"weather_{tag}", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    n, ln = ng.nodes, ng.links.new

    def op(name, a, b=None):
        nd = n.new("ShaderNodeMath")
        nd.operation = name
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                ln(v, nd.inputs[i])
        return nd.outputs[0]

    pts = n.new("GeometryNodePoints")
    pts.inputs["Count"].default_value = count
    rnd = n.new("FunctionNodeRandomValue")
    rnd.data_type = "FLOAT_VECTOR"
    rnd.inputs["Min"].default_value = (0.0, 0.0, 0.0)
    rnd.inputs["Max"].default_value = (1.0, 1.0, 1.0)
    rnd.inputs["Seed"].default_value = (zlib.crc32(sc["id"].encode()) + 101 * li) & 0xFFFF
    sep = n.new("ShaderNodeSeparateXYZ")
    ln(rnd.outputs["Value"], sep.inputs[0])
    t = n.new("GeometryNodeInputSceneTime").outputs["Seconds"]
    W, D, H = x1 - x0, y1 - y0, top
    # each particle has its own pace (0.7..1.3) so a layer never moves as one sheet
    pace = op("ADD", 0.7, op("MULTIPLY", op("FRACT", op("MULTIPLY", sep.outputs["X"], 37.0)), 0.6))
    # z: start at a random height and fall (or rise), wrapping from the floor back to the top
    z = op("SUBTRACT", top, op("FLOORED_MODULO", op("ADD", op("MULTIPLY", sep.outputs["Z"], H), op("MULTIPLY", op("MULTIPLY", t, cfg["speed"]), pace)), H))
    if cfg.get("bob"):
        z = op("ADD", op("MULTIPLY", z, 0.8), op("ADD", 0.25, op("MULTIPLY", op("SINE", op("ADD", op("MULTIPLY", t, 0.9), op("MULTIPLY", sep.outputs["Y"], 50.0))), cfg["bob"])))
    # x: drift with the wind (wrapping), plus a sway; y: a slower sway of its own
    sway = op("MULTIPLY", op("SINE", op("ADD", op("MULTIPLY", t, 1.3), op("MULTIPLY", sep.outputs["Z"], 40.0))), cfg["sway"])
    x = op("ADD", x0, op("FLOORED_MODULO", op("ADD", op("ADD", op("MULTIPLY", sep.outputs["X"], W), op("MULTIPLY", t, cfg["wind"])), sway), W))
    sway_y = op("MULTIPLY", op("SINE", op("ADD", op("MULTIPLY", t, 0.8), op("MULTIPLY", sep.outputs["X"], 33.0))), cfg["sway"] * 0.6)
    y = op("ADD", y0, op("ADD", op("MULTIPLY", sep.outputs["Y"], D), sway_y))
    comb = n.new("ShaderNodeCombineXYZ")
    ln(x, comb.inputs["X"])
    ln(y, comb.inputs["Y"])
    ln(z, comb.inputs["Z"])
    ln(comb.outputs[0], pts.inputs["Position"])
    geo_out = pts.outputs["Points"]
    if st.kind != "exterior" and w["kind"] not in ("dust", "fireflies"):
        # indoors the weather is outside: carve the room out so it only shows through windows
        bx0, by0, bx1, by1 = st.camera_bounds or st.bounds
        pos = n.new("ShaderNodeSeparateXYZ")
        ln(n.new("GeometryNodeInputPosition").outputs[0], pos.inputs[0])
        inside = None
        for axis, lo, hi in (("X", bx0 - 0.45, bx1 + 0.45), ("Y", by0 - 0.45, by1 + 0.45)):
            a = op("GREATER_THAN", pos.outputs[axis], lo)
            b = op("LESS_THAN", pos.outputs[axis], hi)
            ab = op("MULTIPLY", a, b)
            inside = ab if inside is None else op("MULTIPLY", inside, ab)
        cmp = n.new("FunctionNodeCompare")
        cmp.data_type = "FLOAT"
        cmp.operation = "GREATER_THAN"
        cmp.inputs["B"].default_value = 0.5
        ln(inside, cmp.inputs["A"])
        dele = n.new("GeometryNodeDeleteGeometry")
        dele.domain = "POINT"
        ln(geo_out, dele.inputs["Geometry"])
        ln(cmp.outputs["Result"], dele.inputs["Selection"])
        geo_out = dele.outputs["Geometry"]
    flat = "tumble" in cfg
    if flat:
        drop = n.new("GeometryNodeMeshCube")
        drop.inputs["Size"].default_value = cfg["size"]
        mat = _flutter_material(f"weather_{tag}", cfg.get("palette") or (w.get("color", cfg["color"]),))
    elif w["kind"] in ("snow", "dust", "embers", "fireflies"):
        drop = n.new("GeometryNodeMeshIcoSphere")
        drop.inputs["Radius"].default_value = cfg["size"][0]
        drop.inputs["Subdivisions"].default_value = 1
        mat = emissive(f"weather_{tag}", rgb(w.get("color", cfg["color"])), cfg["glow"] * w.get("glow", 1.0))
    else:
        drop = n.new("GeometryNodeMeshCube")
        drop.inputs["Size"].default_value = cfg["size"]
        mat = emissive(f"weather_{tag}", rgb(w.get("color", cfg["color"])), cfg["glow"] * w.get("glow", 1.0))
    setm = n.new("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = mat
    ln(drop.outputs["Mesh"], setm.inputs["Geometry"])
    inst = n.new("GeometryNodeInstanceOnPoints")
    ln(geo_out, inst.inputs["Points"])
    ln(setm.outputs["Geometry"], inst.inputs["Instance"])
    if w["kind"] in ("rain", "storm"):
        # lean the streaks with the wind
        rot = n.new("ShaderNodeCombineXYZ")
        rot.inputs["Y"].default_value = math.atan2(cfg["wind"], cfg["speed"])
        ln(rot.outputs[0], inst.inputs["Rotation"])
    elif flat:
        # leaves, petals and ash tumble as they fall, each on its own axes
        rot = n.new("ShaderNodeCombineXYZ")
        for i, axis in enumerate("XYZ"):
            spin = op("MULTIPLY", t, cfg["tumble"] * (0.6 + 0.3 * i))
            ln(op("ADD", op("MULTIPLY", sep.outputs["XYZ"[(i + 1) % 3]], 6.283), op("MULTIPLY", spin, pace)), rot.inputs[axis])
        ln(rot.outputs[0], inst.inputs["Rotation"])
    if cfg.get("blink"):
        # fireflies glow and fade, each on its own beat
        sc_ = op("MAXIMUM", 0.0, op("SINE", op("ADD", op("MULTIPLY", t, cfg["blink"] * 3.1), op("MULTIPLY", sep.outputs["Z"], 77.0))))
        ln(op("ADD", 0.05, sc_), inst.inputs["Scale"])
    out = n.new("NodeGroupOutput")
    ln(inst.outputs["Instances"], out.inputs[0])
    return o


def _flutter_material(name, palette):
    """Two-sided leaves (petals, ash): a colour per instance from the palette, light passing
    through when the sun is behind them."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    oi = N.new("ShaderNodeObjectInfo")
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    while len(els) < len(palette):
        els.new(0.5)
    for i, c in enumerate(palette):
        els[i].position = i / len(palette)
        els[i].color = (*rgb(c), 1)
    L.new(oi.outputs["Random"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    if "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.0
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 0.25
    if hasattr(m, "use_backface_culling"):
        m.use_backface_culling = False
    m.diffuse_color = (*rgb(palette[0]), 1)
    return m


def _sun_shafts(plan, sc, st, shots, w, coll, li):
    """Light shafts: long soft slabs laid along the sun's direction over the action, glowing
    faintly and fading at their ends and edges, so the low sun is something you can see."""
    cfg = WEATHER["shafts"]
    tod = st.times.get(shots[0]["time"]) or st.times[st.default_time]
    sun = tod.get("sun") or dict(elev=40, azim=30, color=cfg["color"])
    el, az = math.radians(max(8.0, sun["elev"])), math.radians(sun["azim"])
    d = (-math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el))   # light travels along d
    x0, y0, x1, y1 = st.camera_bounds or st.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ox, oy, oz = st.offset
    col = rgb(w.get("color", sun.get("color", cfg["color"])))
    mat = bpy.data.materials.new(f"shaft_{sc['id']}_{li}")
    mat.use_nodes = True
    nt = mat.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    tc = N.new("ShaderNodeTexCoord")
    sp_ = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sp_.inputs[0])

    def mth(o_, a, b):
        nd = N.new("ShaderNodeMath")
        nd.operation = o_
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                L.new(v, nd.inputs[i])
        return nd.outputs[0]
    # fade across the slab (generated X) and along it (generated Z): brightest in the middle
    across = mth("MULTIPLY", mth("SINE", mth("MULTIPLY", sp_.outputs["X"], math.pi), 0.0), 1.0)
    along = mth("SINE", mth("MULTIPLY", sp_.outputs["Z"], math.pi), 0.0)
    fac = mth("MULTIPLY", mth("POWER", mth("MAXIMUM", across, 0.0), 2.0), mth("MAXIMUM", along, 0.0))
    fac = mth("MULTIPLY", fac, cfg["glow"] * w.get("amount", 1.0))
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*col, 1)
    L.new(fac, em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    add = N.new("ShaderNodeAddShader")
    L.new(tr.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs[0])
    mat.surface_render_method = "BLENDED"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False
    objs = []
    rnd = random.Random(zlib.crc32(sc["id"].encode()) + li)
    n = int(w.get("count", cfg["count"]))
    from mathutils import Vector
    dv = Vector(d)
    length = 14.0
    for k in range(n):
        wdt = rnd.uniform(0.2, 0.6)
        me = box_mesh(f"shaft_{sc['id']}_{li}_{k}", (wdt, 0.02, length))
        o = new_obj(f"SHAFT {sc['id']} {k}", me, coll=coll)
        o.data.materials.append(mat)
        # spread across the area, centred about head height where they cross the action
        px = cx + rnd.uniform(-0.45, 0.45) * (x1 - x0)
        py = cy + rnd.uniform(-0.45, 0.45) * (y1 - y0)
        mid = Vector((px + ox, py + oy, 1.6 + oz))
        o.location = mid
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (-dv).to_track_quat("Z", "Y")
        objs.append(o)
    return objs


# ===================================================================== characters
def face_material(cid, skin, atlases, detail_path):
    m = bpy.data.materials.new(f"{cid}.face")
    m.diffuse_color = (*skin, 1)
    m.use_nodes = True
    nt = m.node_tree
    n = nt.nodes
    ln = nt.links.new
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.45
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    ln(tc.outputs["Generated"], sep.inputs[0])

    def math_node(op, a=None, bval=None, inputs=()):
        nd = n.new("ShaderNodeMath")
        nd.operation = op
        if a is not None:
            if isinstance(a, (int, float)):
                nd.inputs[0].default_value = a
            else:
                ln(a, nd.inputs[0])
        if bval is not None:
            if isinstance(bval, (int, float)):
                nd.inputs[1].default_value = bval
            else:
                ln(bval, nd.inputs[1])
        return nd.outputs[0]

    gx = math_node("SUBTRACT", sep.outputs["X"], 0.5)
    gy = math_node("SUBTRACT", 0.5, sep.outputs["Y"])
    ang = math_node("ARCTAN2", gx, gy)
    u = math_node("ADD", math_node("DIVIDE", ang, 2.1), 0.5)
    v = sep.outputs["Z"]

    def attr(name):
        a = n.new("ShaderNodeAttribute")
        a.attribute_type = "OBJECT"
        a.attribute_name = name
        return a.outputs["Fac"]

    def lookup(img_path, index_socket, du=None, dv=None, grid=4):
        uu = u if du is None else math_node("SUBTRACT", u, du)
        vv = v if dv is None else math_node("SUBTRACT", v, dv)
        img = bpy.data.images.load(str(img_path), check_existing=True)
        tex = n.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "CLIP"
        tex.interpolation = "Cubic"
        if index_socket is None:
            au, av = uu, vv
        else:
            col = math_node("FLOORED_MODULO", index_socket, grid)
            row = math_node("FLOOR", math_node("DIVIDE", index_socket, grid))
            au = math_node("DIVIDE", math_node("ADD", uu, col), grid)
            av = math_node("DIVIDE", math_node("ADD", vv, math_node("SUBTRACT", grid - 1, row)), grid)
        comb = n.new("ShaderNodeCombineXYZ")
        ln(au, comb.inputs["X"])
        ln(av, comb.inputs["Y"])
        ln(comb.outputs[0], tex.inputs["Vector"])
        inside = math_node("MULTIPLY",
                           math_node("MULTIPLY", math_node("GREATER_THAN", uu, 0.003), math_node("LESS_THAN", uu, 0.997)),
                           math_node("MULTIPLY", math_node("GREATER_THAN", vv, 0.003), math_node("LESS_THAN", vv, 0.997)))
        alpha = math_node("MULTIPLY", tex.outputs["Alpha"], inside)
        return tex.outputs["Color"], alpha

    def mix(base, top, fac):
        mx = n.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        ln(fac, mx.inputs["Factor"])
        if isinstance(base, tuple):
            mx.inputs["A"].default_value = (*base, 1)
        else:
            ln(base, mx.inputs["A"])
        ln(top, mx.inputs["B"])
        return mx.outputs["Result"]

    G = faces.GRID
    col = skin
    for ch in ("extra", "extra2"):
        ec, ea = lookup(atlases["extras"], attr(ch), grid=G["extras"])
        col = mix(col, ec, ea)
    yc, ya = lookup(atlases["eyes"], attr("eyes"), grid=G["eyes"])
    col = mix(col, yc, ya)
    # pupils: shifted by the gaze, scaled about each eye's centre by the pupil size
    gxs = math_node("MULTIPLY", attr("gaze_x"), 0.032)
    gys = math_node("MULTIPLY", attr("gaze_y"), 0.03)
    size = math_node("MAXIMUM", attr("pupil_size"), 0.3)
    eye_u = math_node("ADD", 0.5 - faces.EYE_DU, math_node("MULTIPLY", math_node("GREATER_THAN", u, 0.5), 2 * faces.EYE_DU))
    pu = math_node("SUBTRACT", u, math_node("ADD", eye_u, gxs))
    pv = math_node("SUBTRACT", v, math_node("ADD", faces.PUPIL_CV, gys))
    du = math_node("SUBTRACT", u, math_node("ADD", eye_u, math_node("DIVIDE", pu, size)))
    dv = math_node("SUBTRACT", v, math_node("ADD", faces.PUPIL_CV, math_node("DIVIDE", pv, size)))
    pc, pa = lookup(atlases["pupils"], attr("pupil"), du=du, dv=dv, grid=G["pupils"])
    sepc = n.new("ShaderNodeSeparateColor")
    ln(yc, sepc.inputs[0])
    white = math_node("MULTIPLY", math_node("GREATER_THAN", sepc.outputs[0], 0.6), ya)
    col = mix(col, pc, math_node("MULTIPLY", pa, white))
    bc, ba = lookup(atlases["brows"], attr("brows"), grid=G["brows"])
    col = mix(col, bc, ba)
    mc, ma = lookup(atlases["mouths"], attr("mouth"), grid=G["mouths"])
    col = mix(col, mc, ma)
    if detail_path:
        dc, da = lookup(detail_path, None)
        col = mix(col, dc, da)
    ln(col, b.inputs["Base Color"])
    return m


def fabric(name, color, rough=0.75, scale=90):
    key = f"cloth:{name}:{color}"
    if key in _MATS:
        return _MATS[key]
    c = rgb(color)
    m = principled(key, c, rough)
    add_noise_color(m, shade(c, 0.92), shade(c, 1.05), scale=scale, detail=2, bump=0.08)
    _MATS[key] = m
    return m


def skin_mat(color):
    key = f"skin:{color}"
    if key not in _MATS:
        _MATS[key] = principled(key, rgb(color), 0.42, spec=0.4)
    return _MATS[key]


def part_obj(name, size, mat, parent, loc, bevel_frac=0.09, coll=None):
    me = box_mesh(name, size, bevel=min(size) * bevel_frac, segs=3)
    o = new_obj(name, me, parent, coll)
    o.location = loc
    me.materials.append(mat)
    return o


def hair_mat(color):
    """Soft-sheen hair: slight tonal variation along the locks, a little sheen, darker roots."""
    key = f"hair:{color}"
    if key in _MATS:
        return _MATS[key]
    c = rgb(color)
    m = principled(key, c, 0.42, spec=0.55)
    add_noise_color(m, shade(c, 0.78), shade(c, 1.12), scale=14, detail=3, bump=0.05, mapping=(1, 1, 6))
    b = m.node_tree.nodes["Principled BSDF"]
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.25
    _MATS[key] = m
    return m


def build_hair(cid, style, color, head, s, coll):
    """Layered, tapered locks from kit/hair.py, one smooth mesh parented to the head."""
    verts, faces_, bands = hairlib.build(style, s, faces.EYE_CV, seed=zlib.crc32(cid.encode()) & 0xFFFF)
    me = bpy.data.meshes.new(f"{cid}.hair")
    me.from_pydata(verts, [], faces_)
    me.validate(clean_customdata=False)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(hair_mat(color))
    o = new_obj(f"{cid}.hair", me, head, coll)
    pieces = [o]
    for k, (c, r, axis) in enumerate(bands):
        band = new_obj(f"{cid}.band{k}", cyl_mesh(f"{cid}.band{k}", r, r * 0.9, 16, bevel=r * 0.2), head, coll)
        band.location = c
        band.rotation_euler = (0, math.pi / 2, 0) if axis[0] else (0, 0, 0)
        band.data.materials.append(fabric("band", "#F2547D"))
        pieces.append(band)
    return pieces


def build_glasses(cid, color, head, s, coll):
    m = principled(f"{cid}.glasses", rgb(color), 0.3, metal=0.6)
    R = HEAD_RADIUS * s
    zc = (faces.EYE_CV - 0.5) * HEAD_HEIGHT * s
    for sd in (-1, 1):
        ang = sd * faces.EYE_DU * 2.1
        x = (R + 0.035 * s) * math.sin(ang)
        y = -(R + 0.035 * s) * math.cos(ang)
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=False, radius=0.19 * s, segments=24)
        me = bpy.data.meshes.new(f"{cid}.lens{sd}")
        bm.to_mesh(me)
        bm.free()
        o = new_obj(f"{cid}.lens{sd}", me, head, coll)
        o.location = (x, y - 0.02 * s, zc)
        o.rotation_euler = (math.pi / 2, 0, ang)
        o.data.materials.append(m)
        # Give the rim thickness with a skin-free trick: convert to curve bevel.
        cu = bpy.data.curves.new(f"{cid}.rim{sd}", "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        sp.points.add(24)
        for i in range(25):
            a = 2 * math.pi * i / 24
            sp.points[i].co = (0.115 * s * math.cos(a), 0.10 * s * math.sin(a), 0, 1)
        cu.bevel_depth = 0.014 * s
        co = new_obj(f"{cid}.rim{sd}", cu, head, coll)
        co.location = o.location
        co.rotation_euler = o.rotation_euler
        cu.materials.append(m)
        bpy.data.objects.remove(o)
    part_obj(f"{cid}.bridge", (0.1 * s, 0.03 * s, 0.03 * s), m, head, (0, -(R + 0.03 * s), zc + 0.02 * s), 0.3, coll)


def build_outfit(cid, body, look, outfit, joints, coll, tag):
    """Torso, arms (sleeve + hand) and legs (pants + shoe) for one outfit."""
    s = body.s
    skin = skin_mat(look["skin"])
    top = outfit["top"]
    style = top["style"]
    tm = fabric(style, top["color"])
    trim = fabric("trim", top.get("trim", "#FFFFFF"))
    pants = fabric("pants", outfit.get("pants", "#333333"), scale=110)
    shoes = fabric("shoes", outfit.get("shoes", "#222222"), 0.5, scale=30)
    objs = []
    _, tc, tsz = body.part("torso")
    t = part_obj(f"{cid}.{tag}.torso", tsz, tm, joints["pelvis"], tc, 0.07, coll)
    objs.append(t)
    W, D, Hh = tsz
    front = -D / 2 - 0.004
    if style == "hoodie":
        objs.append(part_obj(f"{cid}.{tag}.pocket", (W * 0.62, 0.03 * s, Hh * 0.26), fabric("hoodie_p", top["color"], 0.8), joints["pelvis"], (0, front - 0.01 * s, Hh * 0.26), 0.3, coll))
        for sd in (-1, 1):
            objs.append(part_obj(f"{cid}.{tag}.string{sd}", (0.06 * s, 0.03 * s, Hh * 0.28), trim, joints["pelvis"], (sd * 0.18 * s, front - 0.01 * s, Hh * 0.78), 0.3, coll))
        objs.append(part_obj(f"{cid}.{tag}.hood", (W * 0.8, D * 0.45, Hh * 0.22), tm, joints["pelvis"], (0, D * 0.42, Hh * 0.98), 0.35, coll))
        objs.append(part_obj(f"{cid}.{tag}.hem", (W * 1.005, D * 1.005, Hh * 0.08), trim if top.get("trim_hem") else fabric("rib", top["color"], 0.85, 200), joints["pelvis"], (0, 0, Hh * 0.04), 0.2, coll))
    elif style == "cardigan":
        objs.append(part_obj(f"{cid}.{tag}.inner", (W * 0.3, 0.02 * s, Hh * 0.96), trim, joints["pelvis"], (0, front, Hh * 0.5), 0.2, coll))
        for k in range(4):
            objs.append(part_obj(f"{cid}.{tag}.btn{k}", (0.07 * s, 0.03 * s, 0.07 * s), fabric("btn", "#3A2A20", 0.3), joints["pelvis"], (W * 0.17, front - 0.012 * s, Hh * (0.2 + 0.19 * k)), 0.4, coll))
        for sd in (-1, 1):
            objs.append(part_obj(f"{cid}.{tag}.pocket{sd}", (W * 0.24, 0.025 * s, Hh * 0.16), tm, joints["pelvis"], (sd * W * 0.3, front - 0.008 * s, Hh * 0.22), 0.3, coll))
    elif style == "shirt":
        objs.append(part_obj(f"{cid}.{tag}.placket", (0.1 * s, 0.02 * s, Hh * 0.95), trim, joints["pelvis"], (0, front, Hh * 0.5), 0.2, coll))
        for sd in (-1, 1):
            c = part_obj(f"{cid}.{tag}.collar{sd}", (W * 0.2, 0.04 * s, Hh * 0.12), tm, joints["pelvis"], (sd * W * 0.12, front - 0.01 * s, Hh * 0.93), 0.3, coll)
            c.rotation_euler = (0, sd * 0.5, 0)
            objs.append(c)
        objs.append(part_obj(f"{cid}.{tag}.chestpocket", (W * 0.2, 0.02 * s, Hh * 0.14), trim, joints["pelvis"], (-W * 0.25, front - 0.006 * s, Hh * 0.7), 0.2, coll))
        objs.append(part_obj(f"{cid}.{tag}.belt", (W * 1.01, D * 1.01, Hh * 0.07), fabric("belt", "#2A1E18", 0.4), joints["pelvis"], (0, 0, Hh * 0.035), 0.2, coll))
    elif style == "sweater":
        objs.append(part_obj(f"{cid}.{tag}.hem", (W * 1.005, D * 1.005, Hh * 0.1), fabric("rib", top["color"], 0.9, 200), joints["pelvis"], (0, 0, Hh * 0.05), 0.2, coll))
        objs.append(part_obj(f"{cid}.{tag}.collar", (W * 0.42, D * 0.6, Hh * 0.06), trim, joints["pelvis"], (0, 0, Hh * 0.99), 0.3, coll))
        objs.append(part_obj(f"{cid}.{tag}.stripe", (W * 1.004, D * 1.004, Hh * 0.08), trim, joints["pelvis"], (0, 0, Hh * 0.62), 0.1, coll))
    elif style == "tee":
        objs.append(part_obj(f"{cid}.{tag}.print", (W * 0.36, 0.02 * s, W * 0.36), trim, joints["pelvis"], (0, front, Hh * 0.62), 0.5, coll))
        objs.append(part_obj(f"{cid}.{tag}.collar", (W * 0.42, D * 0.6, Hh * 0.05), trim, joints["pelvis"], (0, 0, Hh * 0.99), 0.3, coll))
    elif style == "gown":
        for k in range(5):
            for j in range(4):
                objs.append(part_obj(f"{cid}.{tag}.dot{k}{j}", (0.06 * s, 0.015 * s, 0.06 * s), trim, joints["pelvis"], (-W * 0.36 + W * 0.18 * k, front, Hh * (0.15 + 0.22 * j)), 0.4, coll))
        objs.append(part_obj(f"{cid}.{tag}.collar", (W * 0.5, D * 0.7, Hh * 0.05), trim, joints["pelvis"], (0, 0, Hh * 0.99), 0.3, coll))
    sleeve = {"tee": 0.42, "gown": 0.4, "shirt": 0.6}.get(style, 0.8)
    for side in ("r", "l"):
        joint, ac, asz = body.part("arm_" + side)
        aw, ad, ah = asz
        top_z = ac[2] + ah / 2
        sl_h = ah * sleeve
        objs.append(part_obj(f"{cid}.{tag}.sleeve_{side}", (aw, ad, sl_h), tm, joints[joint], (0, 0, top_z - sl_h / 2), 0.1, coll))
        objs.append(part_obj(f"{cid}.{tag}.hand_{side}", (aw * 0.985, ad * 0.985, ah - sl_h), skin, joints[joint], (0, 0, top_z - sl_h - (ah - sl_h) / 2), 0.12, coll))
        if style in ("hoodie", "sweater", "cardigan"):
            objs.append(part_obj(f"{cid}.{tag}.cuff_{side}", (aw * 1.02, ad * 1.02, ah * 0.07), fabric("cuff", top["color"], 0.9, 200), joints[joint], (0, 0, top_z - sl_h + ah * 0.035), 0.2, coll))
        if style == "shirt":
            objs.append(part_obj(f"{cid}.{tag}.roll_{side}", (aw * 1.03, ad * 1.03, ah * 0.08), trim, joints[joint], (0, 0, top_z - sl_h + ah * 0.04), 0.3, coll))
        joint, lc, lsz = body.part("leg_" + side)
        lw, ld, lh = lsz
        shoe_h = lh * 0.16
        objs.append(part_obj(f"{cid}.{tag}.pants_{side}", (lw, ld, lh - shoe_h), pants, joints[joint], (0, 0, lc[2] + shoe_h / 2), 0.08, coll))
        objs.append(part_obj(f"{cid}.{tag}.shoe_{side}", (lw * 1.01, ld * 1.06, shoe_h), shoes, joints[joint], (0, -ld * 0.03, lc[2] - lh / 2 + shoe_h / 2), 0.25, coll))
        objs.append(part_obj(f"{cid}.{tag}.sole_{side}", (lw * 1.015, ld * 1.07, shoe_h * 0.25), fabric("sole", "#E9E4DA" if outfit.get("shoes", "#222") not in ("#F1F1F1", "#FFFFFF") else "#7A7A7A", 0.6), joints[joint], (0, -ld * 0.03, lc[2] - lh / 2 + shoe_h * 0.12), 0.3, coll))
    return objs


def build_character(cid, spec, performer, atlases, tex_dir, coll):
    body = performer.body
    look = spec["look"]
    s = body.s
    root = empty(f"{cid}.root", coll=coll)
    joints = {"root": root}
    for j in ORDER:
        parent, off = body.joint_offset(j)
        joints[j] = empty(f"{cid}.{j}", joints[parent], coll, off)
    joints["pelvis"].location = (0, 0, body.hip_height)
    # Head
    _, hc, hsz = body.part("head")
    R, H = HEAD_RADIUS * s, HEAD_HEIGHT * s
    bev = 0.2 * R
    prof = [(0.0001, -H / 2), (R - bev, -H / 2), (R - bev * 0.3, -H / 2 + bev * 0.3), (R, -H / 2 + bev)]
    prof += [(R, H / 2 - bev), (R - bev * 0.3, H / 2 - bev * 0.3), (R - bev, H / 2), (0.0001, H / 2)]
    head = new_obj(f"{cid}.head", lathe_mesh(f"{cid}.head", prof, 48, cap=False), joints["neck"], coll)
    head.location = hc
    detail = tex_dir / f"detail_{cid}.png"
    has_detail = faces.draw_detail(look, detail)
    if HIDE_FACES:
        # body-language check (studio.py lab --stills on a fixture with "_hide_faces"): a blank head
        m = bpy.data.materials.new(f"{cid}.blank")
        m.diffuse_color = (*rgb(look["skin"]), 1)
        head.data.materials.append(m)
    else:
        head.data.materials.append(face_material(cid, rgb(look["skin"]), atlases, detail if has_detail else None))
    for k in FACE_CHANNELS:
        head[k] = 0.0
    head["brows"] = float(BROWS.index("neutral"))
    head["pupil_size"] = 1.0
    hair = look.get("hair")
    if hair:
        build_hair(cid, hair["style"], hair["color"], head, s, coll)
    if look.get("glasses"):
        build_glasses(cid, look["glasses"], head, s, coll)
    outfits = {}
    for name, outfit in look["outfits"].items():
        outfits[name] = build_outfit(cid, body, look, outfit, joints, coll, name)
    build_accessories(cid, look, body, joints, coll)
    if look.get("ghost"):
        ghostify(cid, look, coll)
    return dict(root=root, joints=joints, head=head, outfits=outfits)


def build_accessories(cid, look, body, joints, coll):
    """Library accessories (hats, aprons, capes, masks...) parented to the joint of their anchor
    (kit/library.ANCHORS), scaled with the wearer."""
    from kit.library import ANCHORS, model as lib_model
    from kit.rig import STUD
    for i, acc in enumerate(look.get("accessories", [])):
        spec = {"model": acc} if isinstance(acc, str) else acc
        meta = lib_model(spec["model"])
        att = dict(meta.get("attach") or {}, **spec.get("attach", {}))
        joint, at = ANCHORS[att.get("anchor", "head_top")]
        o = library_object(spec["model"], spec.get("variant"), f"{cid}.acc{i}.{spec['model']}", coll)
        o.parent = joints[joint]
        k = body.s / STUD
        off = att.get("at", (0, 0, 0))
        o.location = tuple(at[j] * body.s + off[j] * k for j in range(3))
        o.rotation_euler = tuple(math.radians(v) for v in att.get("rot", (0, 0, 0)))
        o.scale = (k, k, k)


def ghostify(cid, look, coll):
    """A ghost: every part of the body see-through and glowing at the edges, the face kept."""
    m = material("ghost:" + look.get("ghost_color", "#DCE8FF"))
    for o in coll.objects:
        if not o.name.startswith(cid + ".") or o.type != "MESH" or o.name == f"{cid}.head":
            continue
        o.data = o.data.copy()
        o.data.materials.clear()
        o.data.materials.append(m)


# ===================================================================== badge
FONT_BOLD = None


def badge_objects(cid, values, coll):
    """One white-on-ink text pair per distinct counter value."""
    out = {}
    root = empty(f"{cid}.badge", coll=coll)
    fill = emissive("badge_fill", (1, 1, 1), 2.2) if "badge_fill" not in _MATS else _MATS["badge_fill"]
    _MATS["badge_fill"] = fill
    ink = principled("badge_ink", (0.02, 0.02, 0.03), 0.6) if "badge_ink" not in _MATS else _MATS["badge_ink"]
    _MATS["badge_ink"] = ink
    glow = emissive("badge_glow", rgb("#FFE08A"), 4.0, alpha=0.6) if "badge_glow" not in _MATS else _MATS["badge_glow"]
    _MATS["badge_glow"] = glow
    for v in values:
        objs = []
        for layer, mat, off, z in (("ink", ink, 0.018, 0.0), ("fill", fill, 0.0, 0.006)):
            cu = bpy.data.curves.new(f"{cid}.badge.{v}.{layer}", "FONT")
            cu.body = v
            cu.font = FONT_BOLD
            cu.align_x = "CENTER"
            cu.align_y = "CENTER"
            cu.size = 0.2
            cu.offset = off
            cu.extrude = 0.006
            o = new_obj(f"{cid}.badge.{v}.{layer}", cu, root, coll)
            o.location = (0, -z, 0)
            o.rotation_euler = (math.pi / 2, 0, 0)
            cu.materials.append(mat)
            objs.append(o)
        out[v] = objs
    return root, out


# ===================================================================== main build
# ===================================================================== cinematic look
LOOK = False
HIDE_FACES = False
# f-stop multipliers: close shots get a shallow, out-of-focus background (the reference reels'
# lens look); wides stay readable.
LOOK_FSTOP = {"ecu": 0.32, "cu": 0.35, "mcu": 0.4, "insert": 0.35, "ots": 0.42, "ms": 0.5, "two": 0.55, "fs": 0.65, "ws": 0.8, "ews": 0.9}
# Light rig per time of day (set time presets may override with "rig"): colours and watts.
RIG = {
    "night": dict(key="#FFB57A", rim="#7FA6FF", fill="#5A6E9E", key_w=95, rim_w=210, fill_w=10, world=0.35, haze=0.012, exposure=0.15),
    "interior": dict(key="#FFD2A0", rim="#FFE6C8", fill="#8FA3C0", key_w=80, rim_w=150, fill_w=12, world=0.55, haze=0.01, exposure=0.0),
    "day": dict(key="#FFE6C8", rim="#FFF4E6", fill="#9FB6D6", key_w=45, rim_w=120, fill_w=10, world=0.9, haze=0.0015, exposure=0.0),
}


def look_fstop(size):
    return LOOK_FSTOP.get(size, 0.7)


def rig_for(set_, time):
    tod = set_.times.get(time) or set_.times[set_.default_time]
    base = "night" if time in ("night", "dusk", "blackout") else ("interior" if set_.kind == "interior" else "day")
    return dict(RIG[base], **tod.get("rig", {}))


def _light_keys(spec, f0, f1, fps, seed):
    """(frame, level) keys for one light in one shot: a level (0 = off, 1 = as built), a list of
    [seconds into the shot, level] (lamps going out one after another), or "flicker" (a failing
    lamp: mostly on, dropping out for a few frames at a time)."""
    if isinstance(spec, (int, float)):
        return [(f0, float(spec))]
    if spec == "flicker":
        import random
        rng = random.Random(seed * 7919 + f0)
        out, f = [(f0, 1.0)], f0
        while f < f1:
            f += rng.randint(3, 14)
            out.append((f, 0.08 if rng.random() < 0.45 else rng.uniform(0.6, 1.0)))
        return out
    if isinstance(spec, list):
        return [(f0, float(spec[0][1]) if spec and spec[0][0] <= 0 else 1.0)] + \
               [(f0 + int(round(float(tt) * fps)), float(lv)) for tt, lv in spec]
    raise ValueError(f"light level {spec!r}: a number, [[seconds, level], ...] or \"flicker\"")


def switch_lights(plan, sp):
    """Named set lights follow the scene's and then the shot's "lights": {name: level} (0 = off,
    1 = as built). Lets a story switch a lamp on, black out a room, or open a fridge. Elements
    with "glow": name (a bulb, a lens, a stove window) dim and brighten with that light."""
    names = set(SET_LIGHTS) | set(SET_GLOWS)
    if not names:
        return
    scenes = {sc["id"]: sc for sc in sp["scenes"]}
    for shot in plan.shots:
        st = plan.sets[shot["set"]]
        tod = st.times.get(shot["time"]) or st.times[st.default_time]
        levels = dict(tod.get("lights", {}), **scenes[shot["scene"]].get("lights", {}))
        levels.update(shot["spec"].get("lights", {}))
        f0 = plan.frame(shot["t0"])
        for key in names:
            sid, name = key
            if sid != shot["set"]:
                continue
            for f, lvl in _light_keys(levels.get(name, 1.0), f0, plan.frame(shot["t1"]) - 1, plan.fps, hash(key) % 997):
                if key in SET_LIGHTS:
                    ld, base = SET_LIGHTS[key]
                    ld.energy = base * lvl
                    ld.keyframe_insert("energy", frame=f)
                for sock, base in SET_GLOWS.get(key, []):
                    sock.default_value = base * lvl
                    sock.keyframe_insert("default_value", frame=f)
    owners = [ld for ld, _ in SET_LIGHTS.values()]
    owners += list({id(s.id_data): s.id_data for socks in SET_GLOWS.values() for s, _ in socks}.values())
    for idb in owners:
        ad = idb.animation_data
        if ad and ad.action:
            for fc in fcurves(ad.action):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


def build_fog_and_beams(scene, plan, sp, n_frames):
    """Scene-level moving fog and lighthouse beams.

    "fog": {"size": [w, d, h], "density": 0.1, "color": "#B9C2CC",
            "path": [[0.0, x, y, z], [1.0, x, y, z]]}   (times are fractions of the scene)
    "beam": {"at": "lamp", "speed": 45, "length": 40, "radius": 2.5, "color": "#FFE8B0"}
    A beam is a pair of soft glowing cones turning round the set point; fog is a soft volume that
    moves along its path (it can roll in, stop, and roll back out)."""
    coll = None
    for sc in sp["scenes"]:
        if not (sc.get("fog") or sc.get("beam")):
            continue
        shots = [s for s in plan.shots if s["scene"] == sc["id"]]
        if not shots:
            continue
        st = plan.sets[shots[0]["set"]]
        t0, t1 = min(s["t0"] for s in shots), max(s["t1"] for s in shots)
        f0, f1 = plan.frame(t0), plan.frame(t1)
        vis = [(1, False), (f0, True), (f1, False)] if f0 > 1 else [(1, True), (f1, False)]
        if coll is None:
            coll = bpy.data.collections.new("FOG AND BEAMS")
            scene.collection.children.link(coll)
        fog = sc.get("fog")
        if fog:
            w, d, h = fog.get("size", (60, 16, 8))
            o = new_obj(f"FOG {sc['id']}", box_mesh(f"fog_{sc['id']}", (w, d, h)), coll=coll)
            o.data.materials.append(fog_material("fog:" + fog.get("color", "#B9C2CC"), fog.get("density", 0.1)))
            for frac, x, y, z in fog["path"]:
                o.location = st.world((x, y, z))
                o.keyframe_insert("location", frame=plan.frame(t0 + frac * (t1 - t0)))
            key_vis(o, vis, n_frames)
        beam = sc.get("beam")
        if beam:
            at = beam["at"]
            pt = st.world(st.points[at]) if isinstance(at, str) else st.world(tuple(at))
            L, R = beam.get("length", 40.0), beam.get("radius", 2.5)
            me = bpy.data.meshes.new(f"beam_{sc['id']}")
            seg = 16
            verts, faces_ = [], []
            for side in (1, -1):
                base = len(verts)
                for i in range(seg):
                    a = math.tau * i / seg
                    verts.append((side * 0.2, 0.18 * math.cos(a), 0.18 * math.sin(a)))
                for i in range(seg):
                    a = math.tau * i / seg
                    verts.append((side * L, R * math.cos(a), R * math.sin(a)))
                for i in range(seg):
                    j = (i + 1) % seg
                    faces_.append((base + i, base + j, base + seg + j, base + seg + i))
            me.from_pydata(verts, [], faces_)
            me.update()
            o = new_obj(f"BEAM {sc['id']}", me, coll=coll)
            m = bpy.data.materials.new(f"beam_{sc['id']}")
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*rgb(beam.get("color", "#FFE8B0")), 1)
            em.inputs["Strength"].default_value = beam.get("strength", 3.0)
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            mix = nt.nodes.new("ShaderNodeMixShader")
            # fade along the beam: bright at the lamp, gone at the far end
            tc = nt.nodes.new("ShaderNodeTexCoord")
            sepn = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(tc.outputs["Object"], sepn.inputs[0])
            ab = nt.nodes.new("ShaderNodeMath")
            ab.operation = "ABSOLUTE"
            nt.links.new(sepn.outputs["X"], ab.inputs[0])
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["From Min"].default_value = 0.0
            mr.inputs["From Max"].default_value = L
            mr.inputs["To Min"].default_value = beam.get("opacity", 0.32)
            mr.inputs["To Max"].default_value = 0.0
            nt.links.new(ab.outputs[0], mr.inputs["Value"])
            nt.links.new(mr.outputs["Result"], mix.inputs[0])
            nt.links.new(tr.outputs[0], mix.inputs[1])
            nt.links.new(em.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], out.inputs["Surface"])
            m.surface_render_method = "BLENDED"
            if hasattr(m, "use_backface_culling"):
                m.use_backface_culling = False
            o.data.materials.append(m)
            o.location = pt
            spd = math.radians(beam.get("speed", 45.0))
            for f, t in ((f0, t0), (f1, t1)):
                o.rotation_euler = (0, 0, spd * t)
                o.keyframe_insert("rotation_euler", frame=f)
            for fc in fcurves(o.animation_data.action):
                if fc.data_path == "rotation_euler":
                    for k in fc.keyframe_points:
                        k.interpolation = "LINEAR"
            key_vis(o, vis, n_frames)


def _ceiling_z(set_):
    """World height of an interior set's ceiling (its element named 'ceiling'), or None."""
    if set_.kind == "exterior":
        return None
    for e in set_.elements:
        if e["name"] == "ceiling":
            z, h = e["at"][2], (e["size"][2] if isinstance(e["size"], (list, tuple)) else e["size"])
            return z - h / 2 + set_.offset[2]
    return None


def _aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def cinematic(scene, plan, sp, cams_by_shot, world, bg, preset):
    """Motivated light on the faces (key, rim, fill per shot from the camera and the subject),
    darker ambient with haze, motion blur and a film grade: low-key, warm/cool, glowing practicals."""
    coll = bpy.data.collections.new("LOOK")
    scene.collection.children.link(coll)
    rig = {}
    for name, size in (("key", 1.4), ("rim", 0.7), ("fill", 2.5)):
        ld = bpy.data.lights.new(f"RIG {name}", "AREA")
        ld.size = size
        ld.shape = "DISK"
        if hasattr(ld, "use_custom_distance"):
            ld.use_custom_distance = True
            ld.cutoff_distance = 6
        # Like film lights off-screen, the rig is not blocked by the set: in a narrow hallway the
        # key and rim sit beyond the walls. Shadows still come from the set's own lights.
        ld.use_shadow = False
        if hasattr(ld, "spread"):     # aimed at the subject: no spill onto a low ceiling
            ld.spread = math.radians(75)
        # nor does it light the haze: a film light off-screen makes no visible beam or glow ball
        if hasattr(ld, "volume_factor"):
            ld.volume_factor = 0.0
        ob = new_obj(f"RIG {name}", ld, coll=coll)
        # the rim sits behind the subject, often near a wall: it lights only the cast, so the set
        # keeps its own motivated light and the wall behind gets no hot spot
        cast = bpy.data.collections.get("CAST")
        if name == "rim" and cast is not None and hasattr(ob, "light_linking"):
            ob.light_linking.receiver_collection = cast
        rig[name] = (ob, ld)
    for shot in plan.shots:
        sol = shot["camera"]
        st = plan.sets[shot["set"]]
        r = rig_for(st, shot["time"])
        f0 = plan.frame(shot["t0"])
        t_key = shot["t0"] + (shot["t1"] - shot["t0"]) * shot["cam"].get("key", 0.6)
        co, fr_list, clocs = cams_by_shot[shot["id"]]
        C = Vector(clocs[min(len(clocs) - 1, max(0, plan.frame(t_key) - f0))])
        subj = sol["subjects"][0] if sol.get("subjects") else None
        pose = plan.stage.performers[subj].pose(min(t_key, shot["t1"] - 0.01)) if subj else None
        S = Vector(pose["points"]["eyes"]) if pose else Vector(sol["frames"][0][2])
        h = S - C
        h.z = 0
        h = h.normalized() if h.length > 1e-6 else Vector((0, 1, 0))
        right = Vector((h.y, -h.x, 0))
        side = -1 if shot["cam"].get("side", 0) > 0 else 1         # key from the side the camera favours
        pos = {"key": S - h * 1.5 + right * side * 1.7 + Vector((0, 0, 1.0)),
               "rim": S + h * 1.6 - right * side * 0.9 + Vector((0, 0, 1.3)),
               "fill": S - h * 2.4 - right * side * 1.2 + Vector((0, 0, 0.2))}
        ceil = _ceiling_z(st)
        if ceil is not None:            # under a low ceiling the key would leave a hot spot on it
            pos["key"].z = min(pos["key"].z, ceil - 1.05)
            pos["rim"].z = min(pos["rim"].z, ceil - 0.75)
        for name, (obj, ld) in rig.items():
            obj.location = pos[name]
            _aim(obj, S)
            ld.color = rgb(r[name])
            ld.energy = r[name + "_w"]
            obj.keyframe_insert("location", frame=f0)
            obj.keyframe_insert("rotation_euler", frame=f0)
            ld.keyframe_insert("color", frame=f0)
            ld.keyframe_insert("energy", frame=f0)
        # darker world, per time of day
        bg.inputs["Strength"].default_value = (st.times.get(shot["time"]) or st.times[st.default_time])["strength"] * r["world"]
        bg.inputs["Strength"].keyframe_insert("default_value", frame=f0)
    for idb in [o for o, _ in rig.values()] + [ld for _, ld in rig.values()] + [world.node_tree]:
        ad = idb.animation_data
        if ad and ad.action:
            for fc in fcurves(ad.action):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"
    # haze: a volume box over each set that needs it (night, interiors). Not a world volume:
    # Eevee treats that as infinite, and even a trace of it swallows an exterior's whole sky.
    for sid, st in plan.sets.items():
        hz = max((rig_for(st, sh["time"])["haze"] for sh in plan.shots if sh["set"] == sid), default=0.0)
        if hz < 0.003:
            continue
        x0, y0, x1, y1 = st.bounds
        ox, oy, oz = st.offset
        box = new_obj(f"HAZE {sid}", box_mesh(f"haze_{sid}", (x1 - x0 + 2, y1 - y0 + 2, 4.0)), coll=coll)
        box.location = ((x0 + x1) / 2 + ox, (y0 + y1) / 2 + oy, 2.0 + oz)
        vm = bpy.data.materials.new(f"haze_{sid}")
        vm.use_nodes = True
        vn = vm.node_tree.nodes
        vn.remove(vn["Principled BSDF"])
        vol = vn.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = hz
        if "Anisotropy" in vol.inputs:
            vol.inputs["Anisotropy"].default_value = 0.45
        vm.node_tree.links.new(vol.outputs[0], vn["Material Output"].inputs["Volume"])
        box.data.materials.append(vm)
    e = scene.eevee
    e.volumetric_start = 0.3
    e.volumetric_end = 120.0 if any(st.kind == "exterior" for st in plan.sets.values()) else 30.0
    e.volumetric_tile_size = "8" if preset == "preview" else "4"
    e.volumetric_samples = 32 if preset == "preview" else 64
    if hasattr(e, "use_volumetric_shadows"):
        e.use_volumetric_shadows = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5
    scene.view_settings.exposure = RIG["night"]["exposure"] if any(s["time"] == "night" for s in plan.shots) else 0.0
    film_grade(scene)
    grade_keys(scene, plan)


def _set_input(node, name, value, index=None):
    """Set a compositor node input by name (Blender 5 compositor nodes take settings as sockets)."""
    socks = [x for x in node.inputs if x.name == name]
    if not socks:
        return False
    sock = socks[index or 0] if index is None else socks[index]
    try:
        sock.default_value = value
        return True
    except (TypeError, ValueError, AttributeError):
        return False


def film_grade(scene):
    """Compositor: glow on bright practicals, warm highlights / cool shadows, a contrast S-curve
    and a soft vignette."""
    ng = bpy.data.node_groups.new("Film grade", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n, ln = ng.nodes, ng.links.new
    rl = n.new("CompositorNodeRLayers")
    glare = n.new("CompositorNodeGlare")
    _set_input(glare, "Type", "Fog Glow")
    _set_input(glare, "Quality", "Medium")
    _set_input(glare, "Threshold", 0.9)
    _set_input(glare, "Strength", 0.3)
    _set_input(glare, "Size", 0.55)
    bal = n.new("CompositorNodeColorBalance")
    _set_input(bal, "Lift", (0.97, 0.99, 1.05, 1.0), index=1)      # cool shadows
    _set_input(bal, "Gain", (1.05, 1.0, 0.93, 1.0), index=1)       # warm highlights
    curve = n.new("CompositorNodeCurveRGB")
    c = curve.mapping.curves[3]
    c.points.new(0.25, 0.2)
    c.points.new(0.75, 0.8)
    curve.mapping.update()
    mask = n.new("CompositorNodeEllipseMask")
    _set_input(mask, "Size", (0.92, 0.8))
    blur = n.new("CompositorNodeBlur")
    _set_input(blur, "Size", (220.0, 220.0))
    vign = n.new("ShaderNodeMix")
    vign.data_type = "RGBA"
    vign.blend_type = "MULTIPLY"
    vign.inputs[0].default_value = 0.5
    gout = n.new("NodeGroupOutput")
    ln(rl.outputs["Image"], glare.inputs["Image"])
    ln(glare.outputs["Image"], bal.inputs["Image"])
    ln(bal.outputs["Image"], curve.inputs["Image"])
    hs = n.new("CompositorNodeHueSat")       # per-shot "grade" and rewinds (grade_keys)
    hs.name = "GRADE_HS"
    ln(curve.outputs["Image"], hs.inputs["Image"])
    ln(hs.outputs["Image"], vign.inputs[6])
    ln(rl.outputs["Alpha"], mask.inputs["Mask"])                     # full-frame value, so the mask has a size
    _set_input(mask, "Operation", "Multiply")
    ln(mask.outputs[0], blur.inputs["Image"])
    ln(blur.outputs[0], vign.inputs[7])
    ln(vign.outputs[2], gout.inputs[0])
    scene.compositing_node_group = ng
    scene.render.use_compositing = True


REWIND_GRADE = dict(saturation=0.3, exposure=0.1, hue=0.53)   # the colour of time running backwards


def _grade_of(plan, shot):
    """A shot's grade: {"exposure": stops, "saturation": 0..2} from the shot, else its scene."""
    sc = next((x for x in plan.sp["scenes"] if x["id"] == shot["scene"]), {})
    g = dict(sc.get("grade") or {})
    g.update(shot["spec"].get("grade") or {})
    return g


def grade_keys(scene, plan):
    """Per-shot exposure and saturation (a town that drains of colour scene by scene) and the
    rewind look: in every rewind window the picture drains to near grey with a cold tint and a
    lift, then snaps back as the world re-runs."""
    ng = scene.compositing_node_group
    hs = ng.nodes.get("GRADE_HS") if ng else None
    base_exp = scene.view_settings.exposure
    grades = [_grade_of(plan, s) for s in plan.shots]
    rws = getattr(plan, "rewinds", [])
    if not any(grades) and not rws:
        return
    sat_in = hs.inputs["Saturation"] if hs else None
    hue_in = hs.inputs["Hue"] if hs else None
    fps = plan.fps
    keys = []       # (frame, exposure, saturation, hue)
    for s, g in zip(plan.shots, grades):
        f0, f1 = plan.frame(s["t0"]), plan.frame(s["t1"]) - 1
        e, sat = base_exp + g.get("exposure", 0.0), g.get("saturation", 1.0)
        keys += [(f0, e, sat, 0.5), (f1, e, sat, 0.5)]
    for rw in rws:
        fa, fb = plan.frame(rw["t0"]), plan.frame(rw["t1"])
        s = plan.shot_at(rw["t0"])
        g = _grade_of(plan, s) if s else {}
        e = base_exp + g.get("exposure", 0.0)
        mid = (fa + fb) // 2
        keys = [k for k in keys if not (fa <= k[0] <= fb)]
        keys += [(fa, e + REWIND_GRADE["exposure"], REWIND_GRADE["saturation"], REWIND_GRADE["hue"]),
                 (mid, e + REWIND_GRADE["exposure"] * 0.5, REWIND_GRADE["saturation"], REWIND_GRADE["hue"]),
                 (fb - 1, e + REWIND_GRADE["exposure"], REWIND_GRADE["saturation"] * 1.5, REWIND_GRADE["hue"])]
    keys.sort()
    for f, e, sat, hue in keys:
        scene.view_settings.exposure = e
        scene.view_settings.keyframe_insert("exposure", frame=f)
        if sat_in is not None:
            sat_in.default_value = sat
            sat_in.keyframe_insert("default_value", frame=f)
            hue_in.default_value = hue
            hue_in.keyframe_insert("default_value", frame=f)
    scene.view_settings.exposure = base_exp
    for owner in (scene, ng):
        ad = getattr(owner, "animation_data", None)
        if ad and ad.action:
            for fc in fcurves(ad.action):
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"


def render_contacts(scene, plan, cams_by_shot, out):
    """A close-up still of every prop contact (kit/contact.py) at the middle of its working window:
    the spoon in the soup, the rim at the lips, the spout over the cup. The camera comes in from the
    side the shot's own camera sees it from, a little higher, so the still shows what the shot shows,
    only close enough to judge. Writes stills/contact_NN.png and stills/contacts.json."""
    from kit import contact as C
    rows = []
    markers = [(m, m.camera) for m in scene.timeline_markers]
    for m, _ in markers:
        m.camera = None                     # a bound marker would switch the camera back on frame_set
    cd = bpy.data.cameras.new("CONTACT")
    cam = bpy.data.objects.new("CONTACT", cd)
    scene.collection.objects.link(cam)
    cd.lens = 40
    cast = bpy.data.collections.get("CAST")
    cast_names = {c.name for c in cast.children_recursive} if cast else set()
    # an inspection light on the camera: a close-up is for checking a contact, and the lamp room at
    # dusk is black (these stills are never part of the film)
    ld = bpy.data.lights.new("CONTACT LIGHT", "POINT")
    ld.energy, ld.shadow_soft_size = 60.0, 0.3
    lamp = bpy.data.objects.new("CONTACT LIGHT", ld)
    scene.collection.objects.link(lamp)
    cd.sensor_fit = "VERTICAL"
    cd.clip_start = 0.02
    for i, c in enumerate(plan.contacts):
        t = (c["t0"] + c["t1"]) / 2
        f = plan.frame(t)
        scene.frame_set(f)
        props = plan.stage.props
        if c["kind"] in ("in", "over", "over_pt"):
            focus = props[c["prop"]].point(c["point"], t)
        elif c["kind"] == "touch":
            focus = tuple(c["target"]) if isinstance(c["target"], list) else C.body_point(plan, c["target"], t)
        elif c["kind"] == "grip":
            focus = props[c["prop"]].grip_world(t)[0]
        elif c["kind"] == "hit":
            # between the working end and the target, seen side-on to the line of the strike
            tp, wp = C.target_point(plan, c["target"], t), C.work_point(plan, c, t)
            focus = tuple((x + y) / 2 for x, y in zip(tp, wp))
        else:
            focus = C.body_point(plan, c["target"], t)
        shot_cam = cams_by_shot.get(c["shot"], (None,))[0]
        src = shot_cam.matrix_world.translation if shot_cam else Vector(focus) + Vector((0, -1, 0.5))
        d = Vector(focus) - Vector(src)
        d.z = 0
        d = d.normalized() if d.length > 1e-6 else Vector((0, 1, 0))
        # from the shot's side first, then swinging round: the first view whose line to the working
        # end is clear (an arm or a head in the way would hide exactly what the still is for)
        dg = bpy.context.evaluated_depsgraph_get()
        own = c.get("who") if c["kind"] in ("touch", "grip", "hit") else None

        def blocked(cand):
            """How many of a fan of rays round the working end something stops before it gets there:
            a person, a wall, the lens's glass, the room's ceiling (a hit within 0.15 m of the
            working end is the thing itself, such as the soup's surface over a spoon's bowl)."""
            n = 0
            for ox, oy, oz in ((0, 0, 0), (0, 0, 0.12), (0.1, 0, 0.05), (-0.1, 0, 0.05), (0, 0.1, 0.05), (0, -0.1, 0.05),
                               (0.18, 0, 0.15), (-0.18, 0, 0.15), (0, 0.18, 0.15), (0, -0.18, 0.15)):
                tgt = Vector(focus) + Vector((ox, oy, oz))
                ray = tgt - cand
                hit, hloc, _, _, hob, _ = scene.ray_cast(dg, cand, ray.normalized(), distance=ray.length)
                if hit and (hloc - tgt).length > 0.15:
                    # the one making the contact is part of the picture (his hand on the grip)
                    if own and hob.original.name.startswith(own + "."):
                        continue
                    n += 2 if any(c.name == "CAST" or c.name in cast_names for c in hob.original.users_collection) else 1
            return n

        dirs = []
        if c["kind"] == "hit":
            line = Vector(tp) - Vector(wp)
            line.z = 0
            side = Vector((-line.y, line.x, 0)).normalized() if line.length > 1e-6 else d
            dirs = [side if side.dot(d) > 0 else -side, -side if side.dot(d) > 0 else side]
        for swing in (0, 35, -35, 70, -70, 110, -110, 150, -150, 180):
            dd = d.copy()
            dd.rotate(Euler((0, 0, math.radians(swing))))
            dirs.append(dd)
        best = None
        for dist, up in ((0.85, 0.6), (0.6, 0.45), (1.1, 0.75), (0.45, 0.3)):
            for dd in dirs:
                cand = Vector(focus) - dd * dist + Vector((0, 0, up))
                b = blocked(cand)
                if best is None or b < best[0]:
                    best = (b, cand)
                if b == 0:
                    break
            if best[0] == 0:
                break
        loc = best[1]
        cam.location = loc
        lamp.location = loc + Vector((0, 0, 0.15))
        cam.rotation_euler = (Vector(focus) - loc).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        path = out / "stills" / f"contact_{i:02d}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        miss = C.measure(plan, c, t)
        rows.append(dict(i=i, shot=c["shot"], what=c["what"], frame=f, text=C.describe(c), miss=None if miss is None else round(miss, 3),
                         file=path.name))
        print(f"[contact] {c['shot']} {c['what']} frame {f}: miss {miss}", flush=True)
    for m, co in markers:
        m.camera = co
    bpy.data.objects.remove(lamp)
    (out / "stills").mkdir(exist_ok=True)
    (out / "stills" / "contacts.json").write_text(json.dumps(rows, indent=1))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--preset", default="preview")
    ap.add_argument("--out")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--frames")
    ap.add_argument("--stills")
    ap.add_argument("--contacts", action="store_true", help="a close-up still of every prop contact (stills/contact_NN.png)")
    ap.add_argument("--fast-bake", action="store_true", help="bake every 2nd frame (boards)")
    a = ap.parse_args(argv)
    t_start = time.time()
    ep = Path(a.episode).resolve()
    sp = json.loads((ep / "screenplay.json").read_text())
    timing = L.load_timing(ep)
    plan = L.compile_plan(sp, timing)
    sp = plan.sp                    # the compiled copy: cast presets resolved, background extras added
    slug = ep.name
    global LOOK, HIDE_FACES
    LOOK = sp.get("look") == "cinematic"
    HIDE_FACES = bool(sp.get("_hide_faces"))
    out = Path(a.out).resolve() if a.out else ROOT / "renders" / slug / a.preset
    out.mkdir(parents=True, exist_ok=True)
    tex_dir = out / "textures"
    tex_dir.mkdir(exist_ok=True)
    print(f"[build] plan: {len(plan.shots)} shots, {plan.duration:.2f}s, scratch timing={plan.scratch_timing}", flush=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = sp["title"]
    global FONT_BOLD
    font_path, _ = fonts.find("extrabold")
    if font_path:
        FONT_BOLD = bpy.data.fonts.load(font_path)
    fps = plan.fps
    scene.render.fps = fps
    n_frames = plan.frame(plan.duration) - 1
    scene.frame_start, scene.frame_end = 1, n_frames
    atlases = faces.build_atlases(tex_dir)
    textures = draw_photos(tex_dir)

    # ---- sets
    for sid, st in plan.sets.items():
        coll = bpy.data.collections.new(f"SET {sid}")
        scene.collection.children.link(coll)
        build_set(st, coll, textures)
    if a.preset != "board":
        build_weather(scene, plan, sp, n_frames)
        build_fog_and_beams(scene, plan, sp, n_frames)

    # ---- characters
    chars = {}
    cast_coll = bpy.data.collections.new("CAST")
    scene.collection.children.link(cast_coll)
    for cid, spec in sp["cast"].items():
        chars[cid] = build_character(cid, spec, plan.stage.performers[cid], atlases, tex_dir, cast_coll)
    print(f"[build] assets ready in {time.time() - t_start:.1f}s", flush=True)

    # ---- bake performances
    frames = list(range(1, n_frames + 1))
    step = 2 if a.fast_bake else 1
    bake_frames = frames[::step] + ([frames[-1]] if frames[-1] % step else [])
    cams_by_shot = {}
    for cid, ch in chars.items():
        p = plan.stage.performers[cid]
        rows = {k: [] for k in ("root_loc", "root_rot", "pelvis_loc", "pelvis_rot", "neck", "arm_r", "arm_l", "leg_r", "leg_l", "face", "badge", "vis")}
        for f in bake_frames:
            t = (f - 1) / fps
            pose = p.pose(t)
            if pose is None or pose.get("where") is None:
                rows["root_loc"].append((-500.0, -500.0 - 5 * len(rows["root_loc"]) * 0, 0.0))
                rows["root_rot"].append((0, 0, 0))
                rows["pelvis_loc"].append((0, 0, p.body.hip_height))
                rows["pelvis_rot"].append((0, 0, 0))
                for j in ("neck", "arm_r", "arm_l", "leg_r", "leg_l"):
                    rows[j].append((0, 0, 0))
                rows["face"].append(FACE_REST)
                rows["badge"].append(None)
                rows["vis"].append(False)
                continue
            rows["root_loc"].append(pose["root"])
            rows["root_rot"].append((pose["lean"][0], pose["lean"][1], pose["yaw"]))
            rows["pelvis_loc"].append(pose["pelvis"])
            rows["pelvis_rot"].append(pose["pelvis_rot"])
            for j in ("neck", "arm_r", "arm_l", "leg_r", "leg_l"):
                rows[j].append(tuple(pose.get(j, (0, 0, 0))))
            fc = pose["face"]
            rows["face"].append((fc["eyes"], fc["brows"], fc["mouth"], fc["extra"], fc["extra2"], fc["pupil"],
                                 fc["size"], fc["gaze"][0], fc["gaze"][1]))
            rows["badge"].append((pose["badge"], pose["points"]["top"]) if pose["badge"] else None)
            rows["vis"].append(True)
        # Smooth the upper body within each shot (never across a cut or an appearance).
        breaks = [i for i in range(1, len(bake_frames))
                  if rows["vis"][i] != rows["vis"][i - 1]
                  or plan.shot_at((bake_frames[i] - 1) / fps) is not plan.shot_at((bake_frames[i - 1] - 1) / fps)]
        for j in ("neck", "arm_r", "arm_l", "pelvis_rot"):
            rows[j] = smooth_track(rows[j], breaks)
        gz = smooth_track([r[7:9] for r in rows["face"]], breaks)
        rows["face"] = [r[:7] + g for r, g in zip(rows["face"], gz)]
        J = ch["joints"]
        bake_channels(J["root"], "location", bake_frames, rows["root_loc"])
        bake_channels(J["root"], "rotation_euler", bake_frames, rows["root_rot"])
        bake_channels(J["pelvis"], "location", bake_frames, rows["pelvis_loc"])
        bake_channels(J["pelvis"], "rotation_euler", bake_frames, rows["pelvis_rot"])
        for j in ("neck", "arm_r", "arm_l", "leg_r", "leg_l"):
            bake_channels(J[j], "rotation_euler", bake_frames, rows[j])
        head = ch["head"]
        for i, k in enumerate(FACE_CHANNELS):
            bake_channels(head, f'["{k}"]', bake_frames, [r[i] for r in rows["face"]], interp="CONSTANT" if i < 6 else "LINEAR")
        # Outfit visibility by scene.
        if len(ch["outfits"]) > 1:
            for name in ch["outfits"]:
                seq = []
                last = None
                for f in range(1, n_frames + 1):
                    vis = p.outfit_at((f - 1) / fps) == name     # world time: a rewind undoes a change
                    if vis != last:
                        seq.append((f, vis))
                        last = vis
                for o in ch["outfits"][name]:
                    key_vis(o, seq, n_frames)
                    set_constant(o)
        # Badge
        if sp["cast"][cid].get("badge") and p.badges:
            values = sorted({v for _, v in p.badges})
            broot, bobjs = badge_objects(cid, values, cast_coll)
            ch["badge_root"], ch["badge_objs"] = broot, bobjs
            ch["badge_rows"] = rows["badge"]
            for v, objs in bobjs.items():
                seq, last = [], None
                for f, row in zip(bake_frames, rows["badge"]):
                    vis = bool(row) and row[0]["text"] == v
                    if vis != last:
                        seq.append((f, vis))
                        last = vis
                for o in objs:
                    key_vis(o, seq, n_frames)
                    set_constant(o)
        print(f"[build] baked {cid}", flush=True)

    # ---- cameras
    cam_coll = bpy.data.collections.new("CAMERAS")
    scene.collection.children.link(cam_coll)
    hide_rows = {}
    for shot in plan.shots:
        sol = shot["camera"]
        cd = bpy.data.cameras.new(shot["id"])
        cd.sensor_fit = "VERTICAL"
        cd.sensor_height = camlib.SENSOR
        cd.sensor_width = camlib.SENSOR
        cd.clip_start = 0.05
        cd.clip_end = 400
        co = new_obj(f"CAM {shot['id']}", cd, coll=cam_coll)
        f0, f1 = plan.frame(shot["t0"]), plan.frame(shot["t1"]) - 1
        keys = sol["frames"]
        hh = sol.get("handheld", 0.0)
        seed = sum(map(ord, shot["id"]))
        fr_list = list(range(f0, f1 + 1))
        locs, rots, lens = [], [], []
        for f in fr_list:
            t = (f - 1) / fps
            loc, rot, ln = camlib.view(sol, t, seed)
            if rots:        # keep the heading continuous: a pan through due south must not spin round
                rot = (rot[0], rot[1], rot[2] + 2 * math.pi * round((rots[-1][2] - rot[2]) / (2 * math.pi)))
            locs.append(loc)
            rots.append(rot)
            lens.append(ln)
        bake_channels(co, "location", fr_list, locs)
        bake_channels(co, "rotation_euler", fr_list, rots)
        cd.lens = lens[0]
        if abs(lens[-1] - lens[0]) > 0.01:
            bake_channels(cd, "lens", fr_list, lens)
        # Depth of field on the subject's eyes.
        if (sol.get("focus") or sol.get("rack")) and a.preset != "board":
            cd.dof.use_dof = True
            cd.dof.aperture_fstop = sol["fstop"] * (look_fstop(sol["size"]) if LOOK else 1.0)
            dists = [camlib.focus_distance(plan, shot, (f - 1) / fps, locs[i]) for i, f in enumerate(fr_list)]
            bake_channels(cd, "dof.focus_distance", fr_list, dists)
        elif sol["size"] == "insert" and a.preset != "board":
            cd.dof.use_dof = True
            cd.dof.aperture_fstop = sol["fstop"] * (look_fstop("insert") if LOOK else 1.0)
            cd.dof.focus_distance = (Vector(keys[0][1]) - Vector(keys[0][2])).length
        m = scene.timeline_markers.new(shot["id"], frame=f0)
        m.camera = co
        cams_by_shot[shot["id"]] = (co, fr_list, locs)
        for name in sol["hide"]:
            hide_rows.setdefault(f"{shot['set']}/{name}", []).append((f0, f1))
    scene.camera = cams_by_shot[plan.shots[0]["id"]][0]

    # ---- wild walls
    for name, spans in hide_rows.items():
        o = bpy.data.objects.get(name)
        if not o:
            continue
        seq = [(1, True)]
        for f0, f1 in sorted(spans):
            seq.append((f0, False))
            seq.append((f1 + 1, True))
        key_vis(o, seq, n_frames)
        set_constant(o)

    # ---- badges follow heads and face the active camera
    for cid, ch in chars.items():
        if "badge_rows" not in ch:
            continue
        locs, rots, scales = [], [], []
        for f, row in zip(bake_frames, ch["badge_rows"]):
            shot = plan.shot_at((f - 1) / fps)
            co, fr_list, clocs = cams_by_shot[shot["id"]]
            cl = clocs[min(max(0, f - fr_list[0]), len(clocs) - 1)]
            if not row:
                locs.append((-500, -500, -50))
                rots.append((0, 0, 0))
                scales.append((1, 1, 1))
                continue
            b, top = row
            p = (top[0], top[1], top[2] + 0.2)
            d = Vector(cl) - Vector(p)
            yaw = math.atan2(d.x, -d.y)
            pitch = math.atan2(d.z, math.hypot(d.x, d.y))
            dist = d.length
            k = max(0.55, min(2.2, dist / 3.2)) * b["pop"]
            locs.append(p)
            rots.append((pitch * 0.8, 0, yaw))
            scales.append((k, k, k))
        r = ch["badge_root"]
        bake_channels(r, "location", bake_frames, locs)
        bake_channels(r, "rotation_euler", bake_frames, rots)
        bake_channels(r, "scale", bake_frames, scales)

    # ---- FX: ripples and badge sparkles
    fx_coll = bpy.data.collections.new("FX")
    scene.collection.children.link(fx_coll)
    fx_items = list(plan.fx)
    for cid, p in plan.stage.performers.items():
        for (t, kind, data) in p.events:
            if kind == "badge" and p.where(t):
                fx_items.append(dict(kind="sparkle", t=t, dur=0.6, at=cid + ".top", who=cid))
    for i, fx in enumerate(fx_items):
        f0 = plan.frame(fx["t"])
        n = int(fx["dur"] * fps)
        set_ = plan.sets[plan.shot_at(fx["t"])["set"]]
        at = fx["at"]
        pt = plan.point(at, set_, fx["t"]) if not isinstance(at, list) else set_.world(tuple(at))
        if fx["kind"] == "ripple":
            mat = emissive(f"ripple{i}", rgb("#9FE3FF"), 6.0, alpha=0.0)
            mix = [nd for nd in mat.node_tree.nodes if nd.type == "MIX_SHADER"][0]
            bm = bmesh.new()
            bmesh.ops.create_circle(bm, cap_ends=False, radius=1.0, segments=48)
            me = bpy.data.meshes.new(f"ripple{i}")
            bm.to_mesh(me)
            bm.free()
            o = new_obj(f"FX ripple {i}", me, coll=fx_coll)
            cu = bpy.data.curves.new(f"ripplec{i}", "CURVE")
            cu.dimensions = "3D"
            spl = cu.splines.new("POLY")
            spl.points.add(48)
            for k in range(49):
                ang = 2 * math.pi * k / 48
                spl.points[k].co = (math.cos(ang) * 0.5, 0, math.sin(ang) * 0.5, 1)
            cu.bevel_depth = 0.018
            bpy.data.objects.remove(o)
            o = new_obj(f"FX ripple {i}", cu, coll=fx_coll)
            cu.materials.append(mat)
            o.location = pt
            # face the shot camera
            co, fr_list, clocs = cams_by_shot[plan.shot_at(fx["t"])["id"]]
            d = Vector(clocs[0]) - Vector(pt)
            o.rotation_euler = (0, 0, math.atan2(d.x, -d.y))
            # hex wall: a translucent plane too
            pl = new_obj(f"FX wall {i}", box_mesh(f"wall{i}", (1.4, 0.005, 1.6)), coll=fx_coll)
            wm = emissive(f"wallfx{i}", rgb("#BFEFFF"), 1.5, alpha=0.0)
            pl.data.materials.append(wm)
            pl.location = pt
            pl.rotation_euler = o.rotation_euler
            wmix = [nd for nd in wm.node_tree.nodes if nd.type == "MIX_SHADER"][0]
            for k in range(n + 1):
                u = k / n
                f = f0 + k
                for ob, sc in ((o, 0.2 + 1.6 * u), ):
                    ob.scale = (sc, sc, sc)
                    ob.keyframe_insert("scale", frame=f)
                mix.inputs[0].default_value = max(0.0, 1 - u) ** 1.5 * 0.95
                mix.inputs[0].keyframe_insert("default_value", frame=f)
                wmix.inputs[0].default_value = 0.35 * math.sin(math.pi * u) ** 0.7
                wmix.inputs[0].keyframe_insert("default_value", frame=f)
            for ob in (o, pl):
                key_vis(ob, [(1, False), (f0, True), (f0 + n + 1, False)], n_frames)
            mix.inputs[0].default_value = 0.0
            mix.inputs[0].keyframe_insert("default_value", frame=f0 - 1)
            mix.inputs[0].keyframe_insert("default_value", frame=f0 + n + 1)
            wmix.inputs[0].default_value = 0.0
            wmix.inputs[0].keyframe_insert("default_value", frame=f0 - 1)
            wmix.inputs[0].keyframe_insert("default_value", frame=f0 + n + 1)
        elif fx["kind"] == "sparkle":
            perf = plan.stage.performers[fx["who"]]
            mat = emissive(f"spark{i}", rgb("#FFE9A3"), 8.0, alpha=0.0)
            mix = [nd for nd in mat.node_tree.nodes if nd.type == "MIX_SHADER"][0]
            parts = []
            for k in range(8):
                ang = 2 * math.pi * k / 8
                ob = new_obj(f"FX spark {i}.{k}", box_mesh(f"spark{i}{k}", (0.025, 0.025, 0.025), 0.008), coll=fx_coll)
                ob.data.materials.append(mat)
                parts.append((ob, ang))
            for k in range(n + 1):
                u = k / n
                f = f0 + k
                t = fx["t"] + u * fx["dur"]
                pose = perf.pose(min(t, plan.shot_at(fx["t"])["t1"] - 0.01))
                top = pose["points"]["top"] if pose else pt
                for ob, ang in parts:
                    r = 0.12 + 0.35 * u
                    ob.location = (top[0] + math.cos(ang) * r, top[1] + math.sin(ang) * r * 0.4, top[2] + 0.2 + math.sin(ang) * r * 0.6)
                    ob.keyframe_insert("location", frame=f)
                mix.inputs[0].default_value = max(0.0, 1 - u) ** 1.2
                mix.inputs[0].keyframe_insert("default_value", frame=f)
            for ob, _ in parts:
                key_vis(ob, [(1, False), (f0, True), (f0 + n + 1, False)], n_frames)

    # ---- library effects (steam, fire, sparks, beams, fog banks...)
    from kit import fx_build
    n_fx = fx_build.build(sys.modules[__name__], plan, fx_items, cams_by_shot, fx_coll, n_frames)
    if n_fx:
        print(f"[build] {n_fx} library effects", flush=True)
    n_rw = fx_build.rewind(sys.modules[__name__], plan, fx_items, fx_coll)
    if n_rw:
        print(f"[build] {n_rw} effect objects played backwards in rewinds", flush=True)

    # ---- props people hold: one library model each, baked from its track
    prop_coll = bpy.data.collections.new("PROPS")
    scene.collection.children.link(prop_coll)
    from kit.handling import mat_to_euler
    for pid, tr in plan.stage.props.items():
        o = library_object(tr.model, tr.variant, f"PROP {pid}", prop_coll, textures)
        k = tr.scale
        o.scale = (k, k, k)
        locs, rots, vis = [], [], []
        last_rot = None
        for f in bake_frames:
            x = tr.xf((f - 1) / fps)
            if x is None:
                locs.append((-500.0, -500.0, -50.0))
                rots.append(last_rot or (0.0, 0.0, 0.0))
                vis.append(False)
                continue
            r, org = x
            e = mat_to_euler(r)
            if last_rot is not None:       # keep Euler angles continuous so the blend never spins
                e = tuple(lr + math.atan2(math.sin(v - lr), math.cos(v - lr)) for v, lr in zip(e, last_rot))
            last_rot = e
            locs.append(tuple(org))
            rots.append(e)
            vis.append(True)
        bake_channels(o, "location", bake_frames, locs)
        bake_channels(o, "rotation_euler", bake_frames, rots)
        seq, last = [], None
        for f, v in zip(bake_frames, vis):
            if v != last:
                seq.append((f, v))
                last = v
        key_vis(o, seq, n_frames)
        # wheels turn with the distance rolled (and stop in a skid)
        for ch in o.children:
            part = ch.get("spin_part")
            if part and part in (tr.meta.get("spin") or {}):
                ax = "xyz".index((tr.meta["spin"][part].get("axis") or "x")[-1])
                bake_channels(ch, "rotation_euler", bake_frames,
                              [tuple(tr.spin_angle(part, (f - 1) / fps) if i == ax else 0.0 for i in range(3)) for f in bake_frames])
            elif part and tr.creature is not None:
                # an animal's legs, head and tail (kit/creature.py), smoothed like a person's limbs
                angs = [tr.part_euler(part, (f - 1) / fps) or (0.0, 0.0, 0.0) for f in bake_frames]
                bake_channels(ch, "rotation_euler", bake_frames, angs)
            key_vis(ch, seq, n_frames)
        print(f"[build] prop {pid} ({tr.model}) baked", flush=True)

    # ---- frame cheats: dressing a director adds for one angle (kit/direction.place_cheats)
    for d in plan.dressing:
        o = library_object(d["model"], d["variant"], f"FRAME {d['name']}", prop_coll, textures)
        o.location = d["pos"]
        o.rotation_euler = (0.0, 0.0, math.radians(d["yaw"]))
        o.scale = (d["scale"],) * 3
        st = plan.sets[d["set"]]
        from kit.library import model as lib_model, sway_for
        sw = sway_for(lib_model(d["model"]), getattr(st, "kind", None) == "exterior")
        if sw:
            add_sway(o, sw[0], sw[1], zlib.crc32(o.name.encode()) % 997)
        seq = [(1, False), (plan.frame(d["t0"]), True), (plan.frame(d["t1"]), False)]
        for ob in [o] + list(o.children):
            key_vis(ob, seq, n_frames)
            set_constant(ob)
    if plan.dressing:
        print(f"[build] {len(plan.dressing)} frame cheats", flush=True)

    # ---- world and sun per shot
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree.nodes
    bg = wn["Background"]
    grad_tc = wn.new("ShaderNodeTexCoord")
    sepw = wn.new("ShaderNodeSeparateXYZ")
    world.node_tree.links.new(grad_tc.outputs["Generated"], sepw.inputs[0])
    wr = wn.new("ShaderNodeValToRGB")
    world.node_tree.links.new(sepw.outputs["Z"], wr.inputs["Fac"])
    world.node_tree.links.new(wr.outputs["Color"], bg.inputs["Color"])
    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun = new_obj("Sun", sun_d)
    sun_d.angle = math.radians(3)
    for shot in plan.shots:
        st = plan.sets[shot["set"]]
        tod = st.times.get(shot["time"]) or st.times[st.default_time]
        f0 = plan.frame(shot["t0"])
        hi, lo = tod["sky"]
        wr.color_ramp.elements[0].color = (*rgb(lo), 1)
        wr.color_ramp.elements[1].color = (*rgb(hi), 1)
        wr.color_ramp.elements[0].position = 0.0
        wr.color_ramp.elements[1].position = 0.6
        wr.color_ramp.interpolation = "EASE"      # no visible band where the gradient stops
        bg.inputs["Strength"].default_value = tod["strength"]
        for el in wr.color_ramp.elements:
            el.keyframe_insert("color", frame=f0)
        bg.inputs["Strength"].keyframe_insert("default_value", frame=f0)
        s_ = tod.get("sun")
        if s_:
            sun_d.energy = s_["power"]
            sun_d.color = rgb(s_["color"])
            el, az = math.radians(s_["elev"]), math.radians(s_["azim"])
            sun.rotation_euler = (math.pi / 2 - el, 0, az)
        else:
            sun_d.energy = 0.0
        sun_d.keyframe_insert("energy", frame=f0)
        sun_d.keyframe_insert("color", frame=f0)
        sun.keyframe_insert("rotation_euler", frame=f0)
    for idb in (world.node_tree, sun_d, sun):
        ad = getattr(idb, "animation_data", None)
        if ad and ad.action:
            for fc in fcurves(ad.action):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"

    # ---- per-shot light switches (any look)
    switch_lights(plan, sp)
    # ---- cinematic look
    if LOOK and a.preset != "board":
        cinematic(scene, plan, sp, cams_by_shot, world, bg, a.preset)

    # ---- render settings
    pr = PRESETS[a.preset]
    r = scene.render
    r.engine = pr["engine"]
    r.resolution_x, r.resolution_y = pr["res"]
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.use_overwrite = False
    r.use_placeholder = True
    r.filepath = str(out / "frames" / "f_")
    try:
        scene.view_settings.view_transform = "AgX"
        for look in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"):
            try:
                scene.view_settings.look = look
                break
            except TypeError:
                continue
    except TypeError:
        pass
    if pr["engine"] == "BLENDER_EEVEE":
        e = scene.eevee
        e.taa_render_samples = pr["samples"]
        e.use_shadows = True
        if hasattr(e, "use_raytracing"):
            e.use_raytracing = a.preset == "final_hq"
        if hasattr(e, "use_fast_gi"):
            e.use_fast_gi = True
        if hasattr(e, "shadow_ray_count"):
            e.shadow_ray_count = 2 if a.preset == "final_hq" else 1
        r.film_transparent = False
        scene.render.use_motion_blur = False
    else:
        sh = scene.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = True
        sh.show_cavity = True
        scene.display.render_aa = "8"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "episode.blend"), compress=True)
    print(f"[build] saved {out / 'episode.blend'} in {time.time() - t_start:.1f}s", flush=True)
    (out / "plan.json").write_text(json.dumps(plan.summary(), indent=1))

    if a.stills:
        for f in [int(x) for x in a.stills.split(",")]:
            scene.frame_set(f)
            r.filepath = str(out / "stills" / f"{f:04d}.png")
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"[still] frame {f} in {time.time() - t0:.1f}s", flush=True)
        r.filepath = str(out / "frames" / "f_")
    if a.contacts:
        render_contacts(scene, plan, cams_by_shot, out)
        r.filepath = str(out / "frames" / "f_")
    if a.render:
        if a.frames:
            f0, f1 = map(int, a.frames.split("-"))
            scene.frame_start, scene.frame_end = f0, f1
        t0 = time.time()
        bpy.ops.render.render(animation=True)
        print(f"[render] frames {scene.frame_start}-{scene.frame_end} in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
