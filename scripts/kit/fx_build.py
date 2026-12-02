"""Library effects in Blender: steam, smoke, fire, sparks, glows, beams, fog banks, rings,
flashes and floating symbols, from the presets in library/effects (runs inside Blender).

Each fx entry from the plan (`plan.fx`) names a preset, a start time, a duration, an anchor
("at": an actor point, a prop point such as "pot.steam", a set point or [x, y, z]) and, for
beams and fog banks, a target ("to"). Anchors are evaluated every frame, so steam follows the
pot when someone carries it. Particles are a fixed pool of small objects whose motion is a pure
function of time (hashed per particle), so a chunked render matches a whole one.
"""

import math

import bpy
import bmesh
from mathutils import Vector

from kit import library as lib
from kit.mathx import hash01, noise1

B = None    # kit/blender_build, set by build()


def _h(*k):
    return hash01(*k)


def _mat_soft(name, col, glow, base_alpha=1.0):
    """A soft translucent puff: emission + transparency, fading at the silhouette; the object's
    colour alpha (keyed per frame) sets its opacity."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for nd in list(N):
        if nd.type != "OUTPUT_MATERIAL":
            N.remove(nd)
    out = [nd for nd in N if nd.type == "OUTPUT_MATERIAL"][0]
    oi = N.new("ShaderNodeObjectInfo")
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.6
    inv = N.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(lw.outputs["Facing"], inv.inputs[1])
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.6
    L.new(inv.outputs[0], pw.inputs[0])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    L.new(pw.outputs[0], mul.inputs[0])
    L.new(oi.outputs["Alpha"], mul.inputs[1])
    diff = N.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (*col, 1)
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*col, 1)
    em.inputs["Strength"].default_value = glow
    add = N.new("ShaderNodeAddShader")
    L.new(diff.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    tr = N.new("ShaderNodeBsdfTransparent")
    mix = N.new("ShaderNodeMixShader")
    L.new(mul.outputs[0], mix.inputs[0])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(add.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.diffuse_color = (*col, 0.5)
    return m


def _mat_glow(name, col, strength):
    """Emission whose strength is scaled by the object's colour alpha (fade in/out per frame)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for nd in list(N):
        if nd.type != "OUTPUT_MATERIAL":
            N.remove(nd)
    out = [nd for nd in N if nd.type == "OUTPUT_MATERIAL"][0]
    oi = N.new("ShaderNodeObjectInfo")
    em = N.new("ShaderNodeEmission")
    L.new(oi.outputs["Color"], em.inputs["Color"])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = strength
    L.new(oi.outputs["Alpha"], mul.inputs[0])
    L.new(mul.outputs[0], em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    mix = N.new("ShaderNodeMixShader")
    L.new(oi.outputs["Alpha"], mix.inputs[0])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.diffuse_color = (*col, 1)
    return m


def _ico(name, r, coll, subdiv=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def _hide_outside(o, f0, f1, n_frames):
    B.key_vis(o, [(1, False), (max(1, f0), True), (f1 + 1, False)], n_frames)
    B.set_constant(o)


class Ctx:
    def __init__(self, plan, fx, cams_by_shot, coll, n_frames, idx):
        self.plan, self.fx, self.coll, self.n_frames, self.i = plan, fx, coll, n_frames, idx
        self.cams = cams_by_shot
        self.fps = plan.fps
        self.f0 = plan.frame(fx["t"])
        self.n = max(1, int(round(fx["dur"] * self.fps)))
        self.f1 = min(n_frames, self.f0 + self.n)
        self.frames = list(range(self.f0, self.f1 + 1))
        self.set_ = plan.sets[fx["set"]]
        self.scale = fx.get("scale", 1.0)
        self.shot_end = {}
        self.seed = int(hash01("fx", idx) * 9973)

    def t(self, f):
        return (f - 1) / self.fps

    def anchor(self, spec, f):
        t = self.t(f)
        if isinstance(spec, (list, tuple)):
            return tuple(self.set_.world(tuple(spec)))
        try:
            p = self.plan.point(spec, self.set_, t)
        except Exception:
            p = None
        return tuple(p) if p else None

    def at(self, f):
        return self.anchor(self.fx["at"], f)

    def cam(self, f):
        shot = self.plan.shot_at(self.t(f))
        co, fr_list, clocs = self.cams[shot["id"]]
        return Vector(clocs[min(max(0, f - fr_list[0]), len(clocs) - 1)])


def _col(spec, override=None):
    return B.rgb(override or spec)


# ---------------------------------------------------------------------- types
def fx_puffs(c, pr):
    col = _col(pr["color"], c.fx.get("color"))
    mat = _mat_soft(f"fx{c.i}.puff", col, pr.get("glow", 0.0))
    count, life = pr["count"], pr["life"]
    s0, s1 = [v * c.scale for v in pr["size"]]
    burst = pr.get("burst", False)
    for k in range(count):
        o = _ico(f"FX {c.i} puff{k}", 1.0, c.coll)
        o.data.materials.append(mat)
        locs, scales, cols = [], [], []
        born = _h(c.i, k, 1) * life if not burst else _h(c.i, k, 9) * 0.12
        for f in c.frames:
            t = (f - c.f0) / c.fps
            if burst:
                age = t - born
                alive = 0 <= age <= life
            else:
                age = (t - born) % life if t >= born else -1
                alive = age >= 0 and t < c.fx["dur"] + life * 0.0
            a = c.at(f)
            if a is None or not alive:
                locs.append((0, 0, -100))
                scales.append((0.001,) * 3)
                cols.append((*col, 0.0))
                continue
            u = age / life
            ang = _h(c.i, k, 2) * math.tau + pr.get("swirl", 0.0) * age
            rad = pr["spread"] * c.scale * (0.3 + 0.7 * _h(c.i, k, 3)) * (1 + u * (3 if burst else 1.5))
            wob = pr.get("drift", 0.0) * noise1(age * 1.3, k * 7 + c.seed)
            fwd = Vector((0, 0, 0))
            if pr.get("forward"):
                # breath: puff out of the face direction
                who = c.fx.get("who")
                pose = c.plan.stage.performers[who].pose(c.t(f)) if who else None
                if pose:
                    fwd = Vector(pose["points"]["face_dir"]) * pr["forward"] * u
            z = pr["rise"] * c.scale * (u if not burst else math.sqrt(u)) * (0.7 + 0.6 * _h(c.i, k, 4))
            p = Vector(a) + Vector((math.cos(ang) * rad + wob, math.sin(ang) * rad - wob * 0.5, z)) + fwd
            sz = s0 + (s1 - s0) * u
            fade = min(1.0, u / 0.15) * (1 - u) ** 1.3
            if not burst:
                tail = c.fx["dur"] - t
                fade *= max(0.0, min(1.0, tail / 0.6))
            locs.append(tuple(p))
            scales.append((sz, sz, sz * 0.9))
            cols.append((*col, pr["opacity"] * fade))
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "color", c.frames, cols)
        _hide_outside(o, c.f0, c.f1, c.n_frames)


def fx_flame(c, pr):
    col, core = _col(pr["color"], c.fx.get("color")), _col(pr["core"])
    mo = _mat_glow(f"fx{c.i}.flame", col, 14.0)
    mc = _mat_glow(f"fx{c.i}.core", core, 20.0)
    H, R = pr["height"] * c.scale, pr["radius"] * c.scale
    tongues = []
    for k in range(pr["tongues"]):
        for mat, sc, tag in ((mo, 1.0, "o"), (mc, 0.55, "c")):
            prof = [(0.0001, 0.0), (1.0, 0.12), (0.8, 0.45), (0.35, 0.8), (0.0001, 1.0)]
            o = bpy.data.objects.new(f"FX {c.i} flame{k}{tag}", B.lathe_mesh(f"fl{c.i}{k}{tag}", prof, 12, cap=False))
            c.coll.objects.link(o)
            o.data.materials.append(mat)
            tongues.append((o, k, sc, mat))
    ld = bpy.data.lights.new(f"FX {c.i} light", "POINT")
    ld.color = col
    ld.shadow_soft_size = R
    lo = bpy.data.objects.new(f"FX {c.i} light", ld)
    c.coll.objects.link(lo)
    for o, k, sc, mat in tongues:
        locs, scales, cols = [], [], []
        ang = _h(c.i, k, 1) * math.tau
        off = R * 0.6 * _h(c.i, k, 2) if k else 0.0
        hk = H * (0.55 + 0.45 * _h(c.i, k, 3)) * (1.0 if k == 0 else 0.8)
        for f in c.frames:
            t = c.t(f)
            a = c.at(f)
            fl = 1 + pr["flicker"] * noise1(t * 6.0, k * 13 + c.seed)
            env = min(1.0, (f - c.f0) / 6.0) * min(1.0, (c.f1 - f) / 6.0 + 0.0001)
            if a is None:
                locs.append((0, 0, -100)), scales.append((0.001,) * 3), cols.append((*col, 0.0))
                continue
            locs.append((a[0] + math.cos(ang) * off, a[1] + math.sin(ang) * off, a[2]))
            r = R * sc * (0.7 + 0.3 * _h(c.i, k, 4))
            scales.append((r, r, hk * sc * fl))
            base = mat.diffuse_color
            cols.append((base[0], base[1], base[2], env))
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "color", c.frames, cols)
        _hide_outside(o, c.f0, c.f1, c.n_frames)
    lp, le = [], []
    for f in c.frames:
        a = c.at(f) or (0, 0, -100)
        lp.append((a[0], a[1], a[2] + H * 0.4))
        le.append(pr["light"] * c.scale * (1 + 0.35 * noise1(c.t(f) * 7.0, c.seed)) * min(1.0, (f - c.f0) / 6.0))
    B.bake_channels(lo, "location", c.frames, lp)
    B.bake_channels(ld, "energy", c.frames, le)
    ld.energy = 0.0
    ld.keyframe_insert("energy", frame=max(1, c.f0 - 1))
    ld.keyframe_insert("energy", frame=c.f1 + 1)


def fx_sparks(c, pr):
    multi = pr["color"] == "multi"
    palette = ["#FF4A6A", "#FFD24A", "#4AC8FF", "#7AE07A", "#C77AFF", "#FF9A3A"]
    col = _col("#FFFFFF" if multi else pr["color"], c.fx.get("color"))
    mat = _mat_glow(f"fx{c.i}.spark", col, pr.get("glow", 8.0))
    count, life = pr["count"], pr["life"]
    sz = pr["size"] * c.scale
    cone = math.radians(pr.get("cone", 60))
    for k in range(count):
        if multi:
            o = bpy.data.objects.new(f"FX {c.i} spark{k}", B.box_mesh(f"sp{c.i}{k}", (1.0, 0.1, 0.6)))
        else:
            o = _ico(f"FX {c.i} spark{k}", 1.0, c.coll, subdiv=1)
        if multi:
            c.coll.objects.link(o)
        o.data.materials.append(mat)
        kc = B.rgb(palette[k % len(palette)]) if multi else col
        born = _h(c.i, k, 1) * (c.fx["dur"] if pr.get("rate") else 0.15)
        az = _h(c.i, k, 2) * math.tau
        el = cone * _h(c.i, k, 3)
        sp = pr["speed"] * c.scale * (0.5 + 0.5 * _h(c.i, k, 4))
        v = Vector((math.sin(el) * math.cos(az), math.sin(el) * math.sin(az), math.cos(el))) * sp
        locs, scales, cols, rots = [], [], [], []
        start = None
        for f in c.frames:
            t = (f - c.f0) / c.fps
            age = t - born
            if pr.get("rate") and age > life:
                born += life * (1 + int(age / life))
                age = t - born
            a = c.at(f)
            if a is None or age < 0 or age > life:
                locs.append((0, 0, -100)), scales.append((0.001,) * 3), cols.append((*kc, 0.0)), rots.append((0, 0, 0))
                continue
            if start is None or pr.get("rate"):
                start = Vector(a)
            g = pr["gravity"]
            drag = 1.0 if not pr.get("flutter") else math.exp(-1.6 * age)
            p = Vector(a) + v * (age * drag if not pr.get("flutter") else (1 - math.exp(-1.6 * age)) / 1.6) + Vector((0, 0, -0.5 * g * age * age * (0.35 if pr.get("flutter") else 1.0)))
            if pr.get("flutter"):
                p += Vector((0.05 * math.sin(age * 9 + k), 0.05 * math.cos(age * 7 + k), 0))
            u = age / life
            tw = 1.0 if not pr.get("twinkle") else 0.5 + 0.5 * math.sin(age * 18 + k)
            s = sz * (1 - 0.6 * u) * (0.6 + 0.8 * tw)
            locs.append(tuple(p))
            scales.append((s, s, s))
            rots.append((age * 5 + k, age * 3, age * 4) if multi else (0, 0, 0))
            cols.append((*kc, (1 - u) ** 0.7 * tw))
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "color", c.frames, cols)
        if multi:
            B.bake_channels(o, "rotation_euler", c.frames, rots)
        _hide_outside(o, c.f0, c.f1, c.n_frames)


def fx_glow(c, pr):
    col = _col(pr["color"], c.fx.get("color"))
    R = pr["radius"] * c.scale
    if pr.get("soft"):
        mat = _mat_soft(f"fx{c.i}.aura", col, 3.0)
    else:
        mat = _mat_glow(f"fx{c.i}.orb", col, 12.0)
    o = _ico(f"FX {c.i} glow", 1.0, c.coll, subdiv=3)
    o.data.materials.append(mat)
    ld = bpy.data.lights.new(f"FX {c.i} glowlight", "POINT")
    ld.color = col
    lo = bpy.data.objects.new(f"FX {c.i} glowlight", ld)
    c.coll.objects.link(lo)
    locs, scales, cols, le = [], [], [], []
    for f in c.frames:
        t = c.t(f)
        a = c.at(f) or (0, 0, -100)
        env = min(1.0, (f - c.f0) / 8.0) * min(1.0, (c.f1 - f) / 8.0 + 0.0001)
        pulse = 1 + 0.15 * math.sin(t * math.tau * pr.get("pulse", 1.0))
        locs.append(a)
        scales.append((R * pulse,) * 3)
        cols.append((*col, env * (0.45 if pr.get("soft") else 1.0)))
        le.append(pr["light"] * c.scale * env * pulse)
    for ob in (o, lo):
        B.bake_channels(ob, "location", c.frames, locs)
    B.bake_channels(o, "scale", c.frames, scales)
    B.bake_channels(o, "color", c.frames, cols)
    B.bake_channels(ld, "energy", c.frames, le)
    _hide_outside(o, c.f0, c.f1, c.n_frames)
    ld.energy = 0
    ld.keyframe_insert("energy", frame=max(1, c.f0 - 1))
    ld.keyframe_insert("energy", frame=c.f1 + 1)


def fx_beam(c, pr):
    col, core = _col(pr["color"], c.fx.get("color")), _col(pr["core"])
    mo, mc = _mat_glow(f"fx{c.i}.beam", col, 10.0), _mat_glow(f"fx{c.i}.beamc", core, 20.0)
    segs = pr.get("segments", 1)
    R = pr["radius"] * c.scale
    pieces = []
    for k in range(segs):
        for mat, sc, tag in ((mo, 1.0, "o"), (mc, 0.4, "c")):
            o = bpy.data.objects.new(f"FX {c.i} beam{k}{tag}", B.cyl_mesh(f"bm{c.i}{k}{tag}", 1.0, 1.0, 12))
            c.coll.objects.link(o)
            o.data.materials.append(mat)
            pieces.append((o, k, sc, mat))
    ld = bpy.data.lights.new(f"FX {c.i} beamlight", "POINT")
    ld.color = col
    lo = bpy.data.objects.new(f"FX {c.i} beamlight", ld)
    c.coll.objects.link(lo)
    rows = {id(o): ([], [], [], []) for o, *_ in pieces}
    lrow, erow = [], []
    for f in c.frames:
        t = (f - c.f0) / c.fps
        a, b = c.at(f), c.anchor(c.fx.get("to"), f) if c.fx.get("to") is not None else None
        if a is None or b is None:
            for o, *_ in pieces:
                r = rows[id(o)]
                r[0].append((0, 0, -100)), r[1].append((0, 0, 0)), r[2].append((0.001,) * 3), r[3].append((0, 0, 0, 0))
            lrow.append((0, 0, -100)), erow.append(0)
            continue
        A, Bv = Vector(a), Vector(b)
        grow = min(1.0, t / max(0.01, pr["grow"]))
        end = A + (Bv - A) * grow
        env = min(1.0, (c.f1 - f) / 4.0 + 0.0001)
        if pr.get("flicker"):
            env *= 0.4 + 0.6 * (1 if _h(c.i, f, 5) > 0.35 else 0)
        pts = [A]
        for k in range(1, segs):
            u = k / segs
            q = A + (end - A) * u
            j = pr.get("jitter", 0.0) * c.scale
            q += Vector(((_h(c.i, f // 2, k, 1) - 0.5) * 2 * j, (_h(c.i, f // 2, k, 2) - 0.5) * 2 * j, (_h(c.i, f // 2, k, 3) - 0.5) * 2 * j))
            pts.append(q)
        pts.append(end)
        for o, k, sc, mat in pieces:
            p0, p1 = pts[k], pts[k + 1]
            d = p1 - p0
            L = max(d.length, 1e-4)
            rot = d.to_track_quat("Z", "Y").to_euler()
            w = R * sc * (1 + (pr.get("jitter", 0) > 0) * 0.3 * math.sin(t * 40 + k))
            r = rows[id(o)]
            r[0].append(tuple((p0 + p1) / 2)), r[1].append(tuple(rot)), r[2].append((w, w, L)), r[3].append((*mat.diffuse_color[:3], env))
        lrow.append(tuple(end)), erow.append(pr["light"] * env)
    for o, *_ in pieces:
        loc, rot, scl, cl = rows[id(o)]
        B.bake_channels(o, "location", c.frames, loc)
        B.bake_channels(o, "rotation_euler", c.frames, rot)
        B.bake_channels(o, "scale", c.frames, scl)
        B.bake_channels(o, "color", c.frames, cl)
        _hide_outside(o, c.f0, c.f1, c.n_frames)
    B.bake_channels(lo, "location", c.frames, lrow)
    B.bake_channels(ld, "energy", c.frames, erow)
    ld.energy = 0
    ld.keyframe_insert("energy", frame=max(1, c.f0 - 1))
    ld.keyframe_insert("energy", frame=c.f1 + 1)


def fx_fog_move(c, pr):
    w, d, h = [v * c.scale for v in pr["size"]]
    o = bpy.data.objects.new(f"FX {c.i} fogbank", B.box_mesh(f"fog{c.i}", (w, d, h)))
    c.coll.objects.link(o)
    o.data.materials.append(B.fog_material("fog:" + (c.fx.get("color") or pr["color"]), pr["density"]))
    locs = []
    for f in c.frames:
        u = (f - c.f0) / max(1, c.f1 - c.f0)
        a = Vector(c.at(f))
        b = Vector(c.anchor(c.fx["to"], f)) if c.fx.get("to") is not None else a
        p = a + (b - a) * (u * u * (3 - 2 * u))
        locs.append((p.x, p.y, p.z + h / 2 - 0.2))
    B.bake_channels(o, "location", c.frames, locs)
    # it stays where it rolled to until the scene ends
    shot = c.plan.shot_at(c.fx["t"])
    scene_end = max(s["t1"] for s in c.plan.shots if s["scene"] == shot["scene"])
    _hide_outside(o, c.f0, c.plan.frame(scene_end) - 1, c.n_frames)


def fx_ring(c, pr):
    col = _col(pr["color"], c.fx.get("color"))
    mat = _mat_glow(f"fx{c.i}.ring", col, pr.get("glow", 6.0))
    cu = bpy.data.curves.new(f"ring{c.i}", "CURVE")
    cu.dimensions = "3D"
    spl = cu.splines.new("POLY")
    spl.points.add(63)
    for k in range(64):
        a = math.tau * k / 63
        spl.points[k].co = (math.cos(a), math.sin(a), 0, 1)
    cu.bevel_depth = pr["thickness"]
    o = bpy.data.objects.new(f"FX {c.i} ring", cu)
    c.coll.objects.link(o)
    cu.materials.append(mat)
    locs, scales, cols, rots = [], [], [], []
    for f in c.frames:
        u = (f - c.f0) / max(1, c.f1 - c.f0)
        a = c.at(f) or (0, 0, -100)
        if pr.get("hold"):
            r = pr["radius"] * c.scale * min(1.0, u / 0.15)
            al = min(1.0, (c.f1 - f) / 6.0 + 0.0001)
        else:
            r = pr["radius"] * c.scale * (0.15 + 0.85 * math.sqrt(u))
            al = (1 - u) ** 1.3
        cam = c.cam(f)
        dv = cam - Vector(a)
        rots.append((math.pi / 2 if pr.get("hold") else 0.0, 0, math.atan2(dv.x, -dv.y) + (c.t(f) * pr.get("spin", 0.0) if not pr.get("hold") else 0)))
        locs.append(a)
        scales.append((r, r, r))
        cols.append((*col, al))
    B.bake_channels(o, "location", c.frames, locs)
    B.bake_channels(o, "scale", c.frames, scales)
    B.bake_channels(o, "rotation_euler", c.frames, rots)
    B.bake_channels(o, "color", c.frames, cols)
    _hide_outside(o, c.f0, c.f1, c.n_frames)


def fx_flash(c, pr):
    col = _col(pr["color"], c.fx.get("color"))
    ld = bpy.data.lights.new(f"FX {c.i} flash", "SUN")
    ld.color = col
    lo = bpy.data.objects.new(f"FX {c.i} flash", ld)
    c.coll.objects.link(lo)
    lo.rotation_euler = (0.6, 0.2, 0.4)
    vals = []
    for f in c.frames:
        u = (f - c.f0) / max(1, c.f1 - c.f0)
        pulses = pr.get("pulses", 1)
        v = max(0.0, math.sin(u * math.pi * pulses * 2 - 0.3)) ** 3 * (1 - u * 0.5)
        vals.append(pr["power"] / 1000.0 * 12 * v)
    B.bake_channels(ld, "energy", c.frames, vals)
    ld.energy = 0
    ld.keyframe_insert("energy", frame=max(1, c.f0 - 1))
    ld.keyframe_insert("energy", frame=c.f1 + 1)


def _symbol_mesh(shape, name):
    from library.builders.mk import heart, star
    if shape == "heart":
        pts = heart(1.0)
    elif shape == "star":
        pts = star(0.5, 0.22)
    else:   # a Z
        pts = [(-0.4, 0.5), (0.4, 0.5), (0.4, 0.35), (-0.15, -0.35), (0.4, -0.35), (0.4, -0.5), (-0.4, -0.5), (-0.4, -0.35), (0.15, 0.35), (-0.4, 0.35)]
    bm = bmesh.new()
    vs = [bm.verts.new((u, 0.0, v)) for u, v in pts]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0.15, 0), verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def fx_symbols(c, pr):
    col = _col(pr["color"], c.fx.get("color"))
    mat = _mat_glow(f"fx{c.i}.sym", col, pr.get("glow", 2.0))
    count, life = pr["count"], pr["life"]
    for k in range(count):
        o = bpy.data.objects.new(f"FX {c.i} sym{k}", _symbol_mesh(pr["shape"], f"sym{c.i}{k}"))
        c.coll.objects.link(o)
        o.data.materials.append(mat)
        locs, scales, cols, rots = [], [], [], []
        born = k * life / count
        for f in c.frames:
            t = (f - c.f0) / c.fps
            age = (t - born) % life if t >= born else -1
            a = c.at(f)
            if a is None or age < 0:
                locs.append((0, 0, -100)), scales.append((0.001,) * 3), cols.append((*col, 0)), rots.append((0, 0, 0))
                continue
            u = age / life
            cam = c.cam(f)
            dv = cam - Vector(a)
            yaw = math.atan2(dv.x, -dv.y)
            if pr.get("orbit"):
                ang = math.tau * (k / count + t * 0.8)
                p = Vector(a) + Vector((math.cos(ang) * pr["orbit"] * c.scale, math.sin(ang) * pr["orbit"] * c.scale * 0.6, 0.08))
                al = min(1.0, (c.f1 - f) / 6.0 + 0.0001)
            else:
                side = (_h(c.i, k, 1) - 0.5) * 0.3 * c.scale
                p = Vector(a) + Vector((math.cos(yaw) * side, math.sin(yaw) * side, pr["rise"] * c.scale * u + 0.05))
                al = min(1.0, u / 0.15) * (1 - u)
            s = pr["size"] * c.scale * (0.6 + 0.4 * min(1.0, u * 4))
            locs.append(tuple(p))
            scales.append((s, s, s))
            rots.append((0, 0.25 * math.sin(age * 4 + k), yaw))
            cols.append((*col, al))
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "rotation_euler", c.frames, rots)
        B.bake_channels(o, "color", c.frames, cols)
        _hide_outside(o, c.f0, c.f1, c.n_frames)


# ---------------------------------------------------------------------- motion and emotion marks
def _anchor_t(c, t):
    """The effect's anchor at any time t (not only on a frame)."""
    spec = c.fx["at"]
    if isinstance(spec, (list, tuple)):
        return tuple(c.set_.world(tuple(spec)))
    try:
        p = c.plan.point(spec, c.set_, t)
    except Exception:
        p = None
    return tuple(p) if p else None


def _env(c, f, fade=4.0):
    return max(0.0, min(1.0, (f - c.f0 + 1) / fade, (c.f1 - f + 1) / fade))


def fx_trail(c, pr):
    """A whoosh behind something thrown or dashing: soft glowing beads along where it just
    was, stretched along its path, fading towards the tail; nothing shows while it is still."""
    col = _col(pr["color"], c.fx.get("color"))
    mat = _mat_glow(f"fx{c.i}.trail", col, pr.get("glow", 3.0))
    n, lag = pr["count"], pr["lag"]
    for k in range(1, n + 1):
        o = _ico(f"FX {c.i} trail{k}", 1.0, c.coll, subdiv=1)
        o.data.materials.append(mat)
        o.rotation_mode = "QUATERNION"
        locs, scales, cols, rots = [], [], [], []
        for f in c.frames:
            t = c.t(f)
            a = _anchor_t(c, t - k * lag)
            b = _anchor_t(c, t - (k - 1) * lag)
            if a is None or b is None:
                locs.append((0, 0, -100)), scales.append((0.001,) * 3), cols.append((*col, 0.0)), rots.append((1, 0, 0, 0))
                continue
            seg = Vector(b) - Vector(a)
            speed = seg.length / lag
            u = k / n
            vis = max(0.0, min(1.0, (speed - pr.get("min_speed", 0.8)) / 1.5))
            r = pr["size"] * c.scale * (1.0 - 0.65 * u)
            locs.append(tuple((Vector(a) + Vector(b)) / 2))
            scales.append((r, r, max(r, seg.length * 0.55)))
            q = seg.normalized().to_track_quat("Z", "Y") if seg.length > 1e-4 else Vector((0, 0, 1)).to_track_quat("Z", "Y")
            rots.append(tuple(q))
            cols.append((*col, pr.get("opacity", 0.8) * (1 - u) ** 1.4 * vis * _env(c, f)))
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "rotation_quaternion", c.frames, rots)
        B.bake_channels(o, "color", c.frames, cols)
        _hide_outside(o, c.f0, c.f1, c.n_frames)


def fx_speed_lines(c, pr):
    """Speed lines: thin streaks around and behind a fast mover, parallel to its motion, each
    redrawn every few frames somewhere new (the cartoon shorthand for speed)."""
    col = _col(pr["color"], c.fx.get("color"))
    mat = _mat_glow(f"fx{c.i}.speed", col, pr.get("glow", 1.5))
    dt = 1.0 / c.fps
    for k in range(pr["count"]):
        o = bpy.data.objects.new(f"FX {c.i} speed{k}", B.box_mesh(f"spd{c.i}{k}", (1.0, 1.0, 1.0)))
        c.coll.objects.link(o)
        o.data.materials.append(mat)
        o.rotation_mode = "QUATERNION"
        locs, scales, cols, rots = [], [], [], []
        life = pr["life"]
        for f in c.frames:
            t = c.t(f)
            a0, a1 = _anchor_t(c, t - 2 * dt), _anchor_t(c, t)
            if a0 is None or a1 is None:
                locs.append((0, 0, -100)), scales.append((0.001,) * 3), cols.append((*col, 0.0)), rots.append((1, 0, 0, 0))
                continue
            v = (Vector(a1) - Vector(a0)) / (2 * dt)
            speed = v.length
            d = v.normalized() if speed > 1e-3 else Vector((0, 1, 0))
            cyc = int((t + _h(c.i, k, 5) * life) / life)
            age = ((t + _h(c.i, k, 5) * life) % life) / life
            side = d.cross(Vector((0, 0, 1)))
            if side.length < 1e-3:
                side = Vector((1, 0, 0))
            side.normalize()
            up = side.cross(d).normalized()
            ang = _h(c.i, k, cyc, 1) * math.tau
            rad = pr["radius"] * c.scale * (0.55 + 0.45 * _h(c.i, k, cyc, 2))
            back = pr["length"] * c.scale * (0.2 + 0.8 * _h(c.i, k, cyc, 3))
            pos = Vector(a1) + side * math.cos(ang) * rad + up * math.sin(ang) * rad * 0.8 - d * back
            L = pr["length"] * c.scale * (0.5 + 0.5 * _h(c.i, k, cyc, 4))
            vis = max(0.0, min(1.0, (speed - pr.get("min_speed", 2.5)) / 2.0))
            locs.append(tuple(pos))
            scales.append((pr["width"] * c.scale, pr["width"] * c.scale, L))
            rots.append(tuple(d.to_track_quat("Z", "Y")))
            cols.append((*col, pr.get("opacity", 0.7) * math.sin(math.pi * age) * vis * _env(c, f)))
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "rotation_quaternion", c.frames, rots)
        B.bake_channels(o, "color", c.frames, cols)
        _hide_outside(o, c.f0, c.f1, c.n_frames)


def _glyph_mesh(ch, name):
    """A character ("!", "?") from the studio's bold font as a thick, centred mesh whose front
    faces -Y (like _symbol_mesh)."""
    from kit import fonts
    path, _ = fonts.find("extrabold")
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = ch
    cu.extrude = 0.08
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    if path:
        cu.font = bpy.data.fonts.load(str(path), check_existing=True)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 2, 3, "X"))
    vs = [v.co for v in bm.verts]
    c = Vector((sum(v.x for v in vs) / len(vs), sum(v.y for v in vs) / len(vs), sum(v.z for v in vs) / len(vs)))
    h = max(v.z for v in vs) - min(v.z for v in vs) or 1.0
    for v in bm.verts:
        v.co = (v.co - c) / h
    bm.to_mesh(me)
    bm.free()
    return me


def _mark_mesh(shape, name):
    from library.builders.mk import star
    if shape in ("!", "?"):
        return _glyph_mesh(shape, name)
    if shape == "drop":
        pts = [(0.42 * math.sin(a), -0.15 - 0.42 * math.cos(a)) for a in [math.pi * (i / 16 - 0.5) * 2 * 0.75 for i in range(17)]]
        pts = [(x, y) for x, y in pts] + [(0.0, 0.62)]
    elif shape == "burst":
        pts = []
        for i in range(16):
            a = math.tau * i / 16
            r = 0.5 if i % 2 == 0 else 0.24 + 0.06 * (i % 4 == 1)
            pts.append((r * math.cos(a), r * math.sin(a)))
    elif shape == "vein":
        bm = bmesh.new()
        for qx, qy in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            ox, oy = qx * 0.26, qy * 0.26
            a0 = math.atan2(-qy, -qx)
            inner, outer = [], []
            for i in range(9):
                a = a0 - 0.8 + 1.6 * i / 8
                inner.append((ox + 0.16 * math.cos(a), oy + 0.16 * math.sin(a)))
                outer.append((ox + 0.27 * math.cos(a), oy + 0.27 * math.sin(a)))
            ring = inner + outer[::-1]
            vs = [bm.verts.new((u, 0.0, v)) for u, v in ring]
            f = bm.faces.new(vs)
            r = bmesh.ops.extrude_face_region(bm, geom=[f])
            bmesh.ops.translate(bm, vec=(0, 0.12, 0), verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        return me
    else:
        pts = star(0.5, 0.22)
    bm = bmesh.new()
    vs = [bm.verts.new((u, 0.0, v)) for u, v in pts]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0.12, 0), verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def fx_pop(c, pr):
    """A comic mark that pops in beside a head (! ? a sweat drop, an anger vein, an impact
    burst): it springs up past full size, wobbles, holds, and shrinks away. It always faces
    the camera and sits to the side of the anchor so it never covers the face."""
    col = _col(pr["color"], c.fx.get("color"))
    mat = _mat_glow(f"fx{c.i}.pop", col, pr.get("glow", 1.2))
    ink = _mat_glow(f"fx{c.i}.ink", B.rgb(pr.get("outline", "#1E1418")), 0.2)
    me = _mark_mesh(pr["shape"], f"pop{c.i}")
    front = bpy.data.objects.new(f"FX {c.i} pop", me)
    c.coll.objects.link(front)
    front.data.materials.append(mat)
    back = bpy.data.objects.new(f"FX {c.i} pop ink", me.copy())
    c.coll.objects.link(back)
    back.data.materials.clear()
    back.data.materials.append(ink)
    back.parent = front
    back.location = (0.0, 0.05, 0.0)
    back.scale = (1.22, 1.0, 1.22)
    back.color = (*B.rgb(pr.get("outline", "#1E1418")), 1.0)
    life = max(0.3, c.fx["dur"])
    locs, scales, rots, cols = [], [], [], []
    for f in c.frames:
        t = c.t(f)
        a = _anchor_t(c, t)
        lt = t - c.fx["t"]
        if a is None:
            locs.append((0, 0, -100)), scales.append((0.001,) * 3), rots.append((0, 0, 0)), cols.append((*col, 0.0))
            continue
        cam = c.cam(f)
        dv = cam - Vector(a)
        yaw = math.atan2(dv.x, -dv.y)
        right = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        p = Vector(a) + right * pr.get("side", 0.22) * c.scale + Vector((0, 0, pr.get("up", 0.12) * c.scale))
        if pr.get("slide"):
            p += Vector((0, 0, -pr["slide"] * c.scale * min(1.0, lt / life)))
        # scale: spring past full size, settle, hold, shrink away
        pop_t = 0.14
        if lt < pop_t:
            k = math.sin(lt / pop_t * math.pi / 2) * 1.3
        elif lt < pop_t + 0.12:
            k = 1.3 - 0.3 * math.sin((lt - pop_t) / 0.12 * math.pi / 2)
        else:
            k = 1.0
        k *= max(0.0, min(1.0, (life - lt) / 0.15))
        if pr.get("pulse"):
            k *= 1.0 + 0.12 * math.sin(lt * math.tau * pr["pulse"])
        wob = pr.get("wobble", 0.18) * math.sin(lt * 14) * math.exp(-lt * 3.5)
        sz = pr["size"] * c.scale * k
        locs.append(tuple(p))
        scales.append((max(sz, 0.001),) * 3)
        rots.append((0.0, wob + pr.get("tilt", 0.0), yaw))
        cols.append((*col, 1.0 if k > 0.01 else 0.0))
    for o in (front,):
        B.bake_channels(o, "location", c.frames, locs)
        B.bake_channels(o, "scale", c.frames, scales)
        B.bake_channels(o, "rotation_euler", c.frames, rots)
        B.bake_channels(o, "color", c.frames, cols)
    for o in (front, back):
        _hide_outside(o, c.f0, c.f1, c.n_frames)


TYPES = {"puffs": fx_puffs, "flame": fx_flame, "sparks": fx_sparks, "glow": fx_glow, "beam": fx_beam, "fog_move": fx_fog_move,
         "ring": fx_ring, "flash": fx_flash, "symbols": fx_symbols, "trail": fx_trail, "speed_lines": fx_speed_lines, "pop": fx_pop}


def build(blender_build, plan, fx_items, cams_by_shot, coll, n_frames):
    """Build every library effect in the plan. Returns the number built."""
    global B
    B = blender_build
    n = 0
    for i, fx in enumerate(fx_items):
        if fx["kind"] in ("ripple", "sparkle"):
            continue
        pr = dict(lib.effect(fx["kind"]), **fx.get("opts", {}))
        kinds = [(fx, pr)]
        if pr["type"] == "combo":
            kinds = [(fx, dict(lib.effect(part))) for part in pr["parts"]]
        for j, (f, p) in enumerate(kinds):
            TYPES[p["type"]](Ctx(plan, f, cams_by_shot, coll, n_frames, f"{i}_{j}"), p)
            n += 1
    return n


def rewind(blender_build, plan, fx_items, coll):
    """Rewinds (kit/layout._rewind) play effects backwards too: in each rewind window every effect
    object shows what it showed at the matching earlier moment (the coffee flying back into the
    cup, dust settling upwards). Effects of things outside time (the rewind's `unaffected`) are
    left alone. Works on the baked curves, so it covers every effect type."""
    import re
    B_ = blender_build
    rws = getattr(plan, "rewinds", [])
    if not rws:
        return 0
    fps = plan.fps
    n = 0
    for o in list(coll.all_objects):
        ad = o.animation_data
        if not ad or not ad.action:
            continue
        m = re.match(r"FX (?:\w+ )?(\d+)", o.name)
        item = fx_items[int(m.group(1))] if m and int(m.group(1)) < len(fx_items) else {}
        owner = item.get("who")
        curves = B_.fcurves(ad.action)
        for rw in rws:
            if owner in rw.get("unaffected", ()) or rw["t0"] - 1e-3 <= item.get("t", -1.0) < rw["t1"]:
                continue        # outside time, or the rewind's own effect (a shockwave at the press)
            a, b, s0 = rw["t0"], rw["t1"], rw["s0"]
            k = (a - s0) / (b - a)
            fa, fb = int(round(a * fps)) + 1, int(round(b * fps))
            vals = []
            for fc in curves:
                if not len(fc.keyframe_points):
                    continue
                after = fc.evaluate(fb + 1)
                row = []
                for f in range(fa, fb + 1):
                    t = (f - 1) / fps
                    src = a - (t - a) * k
                    row.append((f, fc.evaluate(src * fps + 1)))
                vals.append((fc, row, after))
            changed = False
            for fc, row, after in vals:
                if all(abs(v - fc.evaluate(f)) < 1e-6 for f, v in row):
                    continue
                const = fc.data_path.startswith("hide")
                for f, v in row + [(fb + 1, after)]:
                    kp = fc.keyframe_points.insert(f, v, options={"REPLACE"})
                    if kp is not None:
                        kp.interpolation = "CONSTANT" if const else "LINEAR"
                fc.update()
                changed = True
            n += changed
    return n
