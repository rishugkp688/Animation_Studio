"""Modelling toolkit for library models (runs inside Blender).

A builder adds *pieces* to a `Model`: lathed vessels, bevelled boxes, tubes along a path,
extruded outlines, spheres, tori. Each piece carries a material spec in the same
"kind:#hex[:extra]" language the sets use (kit/blender_build.material), so a library model
shades exactly like the room it stands in. `Model.finish()` merges every piece into one mesh
with one material slot per spec, smooth-shaded with sharp edges kept above 35 degrees.
Pieces added inside `with m.part("wheel_f"):` become a child object pivoted at the part's
`spin` point (the model's `spin` metadata), so the renderer can turn a wheel as the prop rolls;
an animal's legs, head and tail are parts at the pivots of its `rig` (kit/creature.py).

Conventions: metres, origin at the centre of the footprint on the floor (z = 0 at the bottom),
front faces -Y, the character's right hand is -X when the character faces -Y. R6 adults are
1.74 m tall; hand props are drawn about 1.3x real size so they read on a phone.
"""

import math
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Matrix, Vector

TAU = 2 * math.pi


def _xf(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Matrix from a location, Euler XYZ rotation in degrees and scale."""
    from mathutils import Euler
    sc = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    return Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot], "XYZ"), Vector(sc))


class Model:
    def __init__(self, name, spin=None, rig=None):
        self.name = name
        self.pieces = []            # (bmesh, matrix, material spec, smooth, sharp, part)
        self.spin = spin or {}      # part name -> {"at": pivot xyz, "axis": "x", "r": rolling radius}
        # moving parts of an animal (legs, head, tail): rig["parts"][name]["at"] is the pivot
        self.pivots = dict({k: v["at"] for k, v in self.spin.items()},
                           **{k: v["at"] for k, v in ((rig or {}).get("parts") or {}).items()})
        self._part = None

    @contextmanager
    def part(self, name):
        """Pieces added inside go to a separate moving part (a wheel, a leg), pivoted at its
        spin or rig entry's "at"."""
        if name not in self.pivots:
            raise KeyError(f"{self.name}: part '{name}' needs a spin or rig entry in the model's metadata")
        prev, self._part = self._part, name
        try:
            yield
        finally:
            self._part = prev

    # ------------------------------------------------------------------ primitives
    def add(self, bm, mat, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, smooth=True, sharp=35.0):
        """Add a piece. sharp: edges whose faces meet at more than this many degrees render
        hard (None: everything smooth, for organic forms)."""
        self.pieces.append((bm, _xf(loc, rot, scale), mat, smooth, sharp, self._part))
        return bm

    def box(self, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.01, segs=2, base=False):
        """A bevelled box of size (w, d, h) centred at loc (base=True: loc is the bottom centre)."""
        w, d, h = size
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
        b = min(bevel, min(size) * 0.45)
        if b > 0.0005:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=segs, profile=0.5, affect="EDGES")
        if base:
            loc = (loc[0], loc[1], loc[2] + h / 2)
        return self.add(bm, mat, loc, rot, smooth=b > 0.0005)

    def lathe(self, profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), segs=40, scale=1.0, close=False, arc=1.0, sharp=35.0, smooth_profile=0):
        """Revolve a (radius, z) polyline around Z. A profile that starts and ends on the axis
        is a closed solid; a vessel goes up the outside, over the rim and down the inside.
        close=True caps open ends with flat discs (only for solids whose profile stops short of
        the axis). smooth_profile=n inserts n Catmull-Rom points between profile points."""
        if smooth_profile:
            profile = catmull(profile, smooth_profile)
        bm = bmesh.new()
        full = arc >= 0.999
        n = segs if full else max(2, int(segs * arc)) + 1
        rings = []
        for r, z in profile:
            ring = []
            for i in range(n):
                a = TAU * arc * i / (segs if full else n - 1)
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            for i in range(n if full else n - 1):
                j = (i + 1) % n
                try:
                    bm.faces.new((a[i], a[j], b[j], b[i]))
                except ValueError:
                    pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        if close and profile[0][0] > 1e-4:
            bm.faces.new(list(reversed(rings[0][:n]))) if full else None
        if close and profile[-1][0] > 1e-4 and full:
            bm.faces.new(rings[-1][:n])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, mat, loc, rot, scale, sharp=sharp)

    def cyl(self, r, h, mat, loc=(0, 0, 0), rot=(0, 0, 0), segs=32, r2=None, bevel=0.0, base=True):
        """Cylinder (or cone with r2) standing on loc when base=True, else centred."""
        r2 = r if r2 is None else r2
        b = min(bevel, r * 0.4, h * 0.4)
        z0 = 0 if base else -h / 2
        prof = [(0, z0)]
        prof += [(r - b, z0), (r - b * 0.3, z0 + b * 0.3), (r, z0 + b)] if b else [(r, z0)]
        prof += [(r2, z0 + h - b), (r2 - b * 0.3, z0 + h - b * 0.3), (r2 - b, z0 + h)] if b else [(r2, z0 + h)]
        prof += [(0, z0 + h)]
        return self.lathe(prof, mat, loc, rot, segs)

    def sphere(self, r, mat, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), segs=24, rings=14):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
        return self.add(bm, mat, loc, rot, scale, sharp=None)

    def torus(self, R, r, mat, loc=(0, 0, 0), rot=(0, 0, 0), segs=36, tube_segs=12, arc=1.0, scale=1.0):
        """Ring of major radius R and tube radius r in the XY plane (arc < 1 for a handle)."""
        n = segs if arc >= 0.999 else int(segs * arc) + 1
        pts = [(R * math.cos(TAU * arc * i / segs), R * math.sin(TAU * arc * i / segs), 0) for i in range(n)]
        return self.tube(pts, r, mat, loc, rot, segs=tube_segs, closed=arc >= 0.999, scale=scale)

    def tube(self, pts, r, mat, loc=(0, 0, 0), rot=(0, 0, 0), segs=12, closed=False, caps=True, radii=None, scale=1.0, smooth=4):
        """A round tube through points (handles, wires, ropes, branches), smoothed through them
        with a Catmull-Rom curve (smooth = points inserted per span). radii tapers it."""
        if smooth and len(pts) > 2:
            if radii:
                rp = catmull([(i, rr) for i, rr in enumerate(radii)], smooth)
                radii = [rr for _, rr in rp]
            pts = catmull(pts, smooth, closed=closed)
            if radii and len(radii) != len(pts):
                radii = [radii[min(len(radii) - 1, int(i * len(radii) / len(pts)))] for i in range(len(pts))]
        P = [Vector(p) for p in pts]
        n = len(P)
        tangents = []
        for i in range(n):
            if closed:
                t = P[(i + 1) % n] - P[i - 1]
            else:
                t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
            tangents.append(t.normalized())
        # parallel transport frames
        up = Vector((0, 0, 1)) if abs(tangents[0].z) < 0.9 else Vector((1, 0, 0))
        nrm = tangents[0].cross(up).normalized()
        frames = []
        for i, t in enumerate(tangents):
            if i:
                b = tangents[i - 1].cross(t)
                if b.length > 1e-6:
                    ang = tangents[i - 1].angle(t)
                    nrm = Matrix.Rotation(ang, 3, b.normalized()) @ nrm
            frames.append((nrm.copy(), t.cross(nrm).normalized()))
        bm = bmesh.new()
        rings = []
        for i, (p, (a, b)) in enumerate(zip(P, frames)):
            rr = radii[i] if radii else r
            rings.append([bm.verts.new(p + (a * math.cos(TAU * k / segs) + b * math.sin(TAU * k / segs)) * rr) for k in range(segs)])
        pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
        for ra, rb in pairs:
            for k in range(segs):
                bm.faces.new((ra[k], ra[(k + 1) % segs], rb[(k + 1) % segs], rb[k]))
        if caps and not closed:
            bm.faces.new(list(reversed(rings[0])))
            bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, mat, loc, rot, scale, sharp=60.0)

    def extrude(self, outline, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, axis="y", segs=2):
        """Extrude a 2-D outline [(u, v), ...] (counter-clockwise) by depth, centred on its depth.
        axis 'y': the outline is drawn in XZ (a gravestone, a sign, a blade seen from the front);
        'z': drawn in XY (a heart lying flat, a rug). bevel rounds every edge."""
        bm = bmesh.new()
        if axis == "y":
            vs = [bm.verts.new((u, depth / 2, v)) for u, v in outline]
            vec = (0, -depth, 0)
        else:
            vs = [bm.verts.new((u, v, -depth / 2)) for u, v in outline]
            vec = (0, 0, depth)
        f = bm.faces.new(vs)
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=vec, verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        return self.add(bm, mat, loc, rot)

    def blob(self, r, mat, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), noise=0.15, seed=1, subdiv=3, freq=2.2, sharp=None):
        """A lumpy rounded form (rocks, bread, a bush, a cloud puff): an icosphere displaced by
        smooth noise (freq = lumps across the radius). sharp=None keeps it soft; give an angle
        for faceted rock."""
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
        for v in bm.verts:
            n = v.co.normalized()
            k = _vnoise(n.x * freq + seed * 1.7, n.y * freq, n.z * freq)
            v.co *= 1 + noise * (k - 0.5) * 2
        return self.add(bm, mat, loc, rot, scale, sharp=sharp)

    # ------------------------------------------------------------------ finishing
    def finish(self, coll=None, materials=None):
        """Merge the pieces into one object named after the model (moving parts become child
        objects at their pivots). `materials(spec)` builds a material (kit/blender_build.material)."""
        ob = self._merge(self.name, [p for p in self.pieces if p[5] is None], coll, materials, (0, 0, 0))
        for name in sorted({p[5] for p in self.pieces if p[5] is not None}):
            piv = tuple(self.pivots[name])
            ch = self._merge(f"{self.name}.{name}", [p for p in self.pieces if p[5] == name], coll, materials, piv)
            ch.parent = ob
            ch.location = piv
            ch["spin_part"] = name
        return ob

    @staticmethod
    def _merge(name, pieces, coll, materials, pivot):
        specs = []
        out = bmesh.new()
        shift = Matrix.Translation(-Vector(pivot))
        for bm, m, spec, smooth, sharp, _ in pieces:
            if spec not in specs:
                specs.append(spec)
            idx = specs.index(spec)
            bm.transform(shift @ m)
            for f in bm.faces:
                f.material_index = idx
                f.smooth = smooth
            lim = math.radians(sharp) if sharp is not None else None
            for e in bm.edges:
                if lim is None or len(e.link_faces) != 2:
                    e.smooth = lim is None
                else:
                    e.smooth = e.calc_face_angle(0.0) <= lim
            tmp = bpy.data.meshes.new("_tmp")
            bm.to_mesh(tmp)
            out.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
            bm.free()
        me = bpy.data.meshes.new(name)
        out.to_mesh(me)
        out.free()
        ob = bpy.data.objects.new(name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        for spec in specs:
            me.materials.append(materials(spec) if materials else _plain(spec))
        return ob


def _plain(spec):
    m = bpy.data.materials.get(spec) or bpy.data.materials.new(spec)
    return m


def catmull(pts, n, closed=False):
    """Catmull-Rom through points (any dimension), n points inserted per span."""
    P = [tuple(p) for p in pts]
    if len(P) < 3 or n <= 0:
        return P
    out = []
    m = len(P)
    spans = m if closed else m - 1
    for i in range(spans):
        p0 = P[(i - 1) % m] if closed else P[max(i - 1, 0)]
        p1, p2 = P[i % m], P[(i + 1) % m]
        p3 = P[(i + 2) % m] if closed else P[min(i + 2, m - 1)]
        for k in range(n + 1):
            if k == n and (closed or i < spans - 1):
                continue
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def _vnoise(x, y, z):
    """Smooth 3-D value noise in 0..1."""
    xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
    xf, yf, zf = x - xi, y - yi, z - zi
    u, v, w = (t * t * (3 - 2 * t) for t in (xf, yf, zf))
    def h(i, j, k):
        return _hash3(xi + i, yi + j, zi + k)
    l = lambda a, b, t: a + (b - a) * t  # noqa: E731
    return l(l(l(h(0, 0, 0), h(1, 0, 0), u), l(h(0, 1, 0), h(1, 1, 0), u), v),
             l(l(h(0, 0, 1), h(1, 0, 1), u), l(h(0, 1, 1), h(1, 1, 1), u), v), w)


def _hash3(x, y, z):
    v = math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453
    return v - math.floor(v)


# ---------------------------------------------------------------------- outline helpers
def rounded_rect(w, h, r, n=6, cx=0.0, cy=0.0):
    """Counter-clockwise outline of a rounded rectangle (u right, v up), bottom at cy - h/2."""
    pts = []
    for (ox, oy, a0) in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a)))
    return pts


def arch_top(w, h, n=14):
    """A tombstone/door outline: straight sides, a semicircular top; bottom at v = 0."""
    r = w / 2
    pts = [(-r, 0.0), (r, 0.0)]
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((r * math.cos(a), h - r + r * math.sin(a)))
    return pts


def heart(size, n=40):
    pts = []
    for i in range(n):
        t = TAU * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x * size / 32, y * size / 32))
    return pts


def star(r_out, r_in, n=5, rot=90.0):
    pts = []
    for i in range(2 * n):
        a = math.radians(rot) + math.pi * i / n
        r = r_out if i % 2 == 0 else r_in
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts
