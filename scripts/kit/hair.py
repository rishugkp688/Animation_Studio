"""Hair as layered, tapered locks (pure Python: geometry only; blender_build makes the mesh).

A lock is a curved, flattened clump that tapers to a point: a spine of points with, at each
point, a width, a thickness and the direction its flat side faces. Locks follow a shell
around the head (over the crown and down the sides, hugging it) and then hang free past the
hairline, in two layers with a little lift and sweep. That gives the layered, chunky look of
modern Roblox hair (fringes that fall over the forehead, long hair in strands) instead of a
helmet with spikes on it.

Coordinates are head-local, in metres: origin at the head centre, front = -y, up = +z.
Azimuth `phi` is measured from the front, toward +x. `build()` returns (verts, faces, bands).
"""

import math
import random

from .rig import HEAD_RADIUS, HEAD_HEIGHT, NECK_GAP, PARTS

STYLES = ("messy", "swept", "spiky", "short", "long", "wavy", "bob", "pigtails", "bun", "bald_sides")
SECTION = 6      # vertices around a lock
SEGMENTS = 9     # spine segments per lock


class Shell:
    """A rounded-cylinder surface just outside the head: flat top, round shoulder, vertical
    sides. `sv` is arc length from the crown centre along the profile (negative = the far side)."""

    def __init__(self, R, H, o_top, o_side, round_frac=0.62):
        self.H = H
        self.Rs = R + o_side
        self.zt = H / 2 + o_top
        self.rb = self.Rs * round_frac
        self.rf = self.Rs - self.rb
        self.a1 = self.rf
        self.a2 = self.rb * math.pi / 2

    def prof(self, sv):
        """(r, z, dr/ds, dz/ds) on the profile at arc length sv >= 0."""
        if sv <= self.a1:
            return sv, self.zt, 1.0, 0.0
        if sv <= self.a1 + self.a2:
            al = (sv - self.a1) / self.rb
            return self.rf + self.rb * math.sin(al), self.zt - self.rb + self.rb * math.cos(al), math.cos(al), -math.sin(al)
        return self.Rs, self.zt - self.rb - (sv - self.a1 - self.a2), 0.0, -1.0

    def point(self, sv, phi, lift=0.0):
        """World point and outward normal at arc length sv, azimuth phi, lifted off the shell."""
        if sv < 0:
            sv, phi = -sv, phi + math.pi
        r, z, dr, dz = self.prof(sv)
        nr, nz = -dz, dr
        rr, zz = r + nr * lift, z + nz * lift
        sp, cp = math.sin(phi), math.cos(phi)
        return (rr * sp, -rr * cp, zz), (nr * sp, -nr * cp, nz)

    def s_at_z(self, z):
        """Arc length where the profile reaches height z (bisection; z decreases with sv)."""
        lo, hi = 0.0, self.a1 + self.a2 + 4 * self.H
        for _ in range(48):
            mid = (lo + hi) / 2
            if self.prof(mid)[1] > z:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2


def _hairline(phi, front, side, back):
    c = math.cos(phi)
    if c >= 0:
        return side + (front - side) * c ** 1.5
    return side + (back - side) * (-c) ** 1.2


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm(v):
    m = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    return (v[0] / m, v[1] / m, v[2] / m)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


class Builder:
    def __init__(self, R, H, s, eye_z, seed, o_top=0.2, o_side=0.08):
        self.R, self.H, self.s, self.eye_z = R, H, s, eye_z
        self.rnd = random.Random(seed)
        self.shell = Shell(R, H, o_top * R, o_side * R)
        self.verts, self.faces, self.bands = [], [], []
        self.chin = -H / 2
        self.torso_top = -H / 2 - NECK_GAP * s
        self.back_clear = PARTS["torso"][2][1] / 2 * s + 0.06 * R   # behind the torso's back face

    # ---- primitives
    def tube(self, pts, normals, widths, thicks):
        """Append one lock: a lens-shaped section swept along pts, closed at the root, pointed at the tip."""
        n = len(pts)
        base = len(self.verts)
        rings = []
        for i in range(n - 1):
            t = _norm(_sub(pts[i + 1], pts[i]))
            nrm = _norm(normals[i])
            side = _norm(_cross(t, nrm))
            nrm = _norm(_cross(side, t))
            ring = []
            for k in range(SECTION):
                a = 2 * math.pi * k / SECTION
                cw, ct = math.cos(a) * widths[i] / 2, math.sin(a) * thicks[i] / 2
                p = pts[i]
                ring.append(len(self.verts))
                self.verts.append((p[0] + side[0] * cw + nrm[0] * ct, p[1] + side[1] * cw + nrm[1] * ct, p[2] + side[2] * cw + nrm[2] * ct))
            rings.append(ring)
        tip = len(self.verts)
        self.verts.append(pts[-1])
        self.faces.append(tuple(reversed(rings[0])))
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(SECTION):
                k2 = (k + 1) % SECTION
                self.faces.append((r0[k], r0[k2], r1[k2], r1[k]))
        last = rings[-1]
        for k in range(SECTION):
            self.faces.append((last[k], last[(k + 1) % SECTION], tip))
        return base

    def taper(self, w0, t0, n, power=2.4):
        """Wide along most of the lock, closing to a point over the last third (a clump, not a needle)."""
        ws, ts = [], []
        for i in range(n):
            u = i / (n - 1)
            ws.append(w0 * max(1 - u ** power, 0.05))
            ts.append(t0 * max(1 - u ** 1.6, 0.12))
        return ws, ts

    def lock(self, phi0, s0, s1, width, thick, sweep=0.0, lift=(0.03, 0.10), wave=0.0, lift_pow=2.0, curl=0.0, to_back=0.0):
        """A lock that follows the shell from arc length s0 to s1 (then the shell's vertical side),
        sweeping `sweep` radians of azimuth, lifting off the shell toward the tip."""
        R, sh = self.R, self.shell
        pts, nrms = [], []
        for i in range(SEGMENTS + 1):
            u = i / SEGMENTS
            sv = s0 + (s1 - s0) * u
            phi = phi0 + sweep * u * u
            if to_back:
                phi += to_back * max(0.0, u - 0.4) / 0.6 * (math.pi - abs(((phi0 + math.pi) % (2 * math.pi)) - math.pi)) * (1 if math.sin(phi0) >= 0 else -1)
            lf = (lift[0] + (lift[1] - lift[0]) * u ** lift_pow - curl * u ** 8) * R
            p, nrm = sh.point(sv, phi, lf)
            if wave:
                side = _norm(_cross(nrm, (0, 0, 1))) if abs(nrm[2]) < 0.9 else (1, 0, 0)
                w = wave * R * math.sin(u * math.pi * 3.0)
                p = (p[0] + side[0] * w, p[1] + side[1] * w, p[2])
            p = self._clear_torso(p)
            pts.append(p)
            nrms.append(nrm)
        ws, ts = self.taper(width * R, thick * R, len(pts))
        return self.tube(pts, nrms, ws, ts)

    def free(self, pts, width, thick, normal_hint=(0, 1, 0)):
        """A lock along explicit points (pigtails, bun wraps)."""
        pts = [self._clear_torso(p) for p in pts]
        ws, ts = self.taper(width * self.R, thick * self.R, len(pts), power=1.8)
        return self.tube(pts, [normal_hint] * len(pts), ws, ts)

    def _clear_torso(self, p):
        """Hair that hangs below the chin passes behind the back, never through the torso."""
        if p[2] < self.torso_top + 0.04 * self.R and abs(p[0]) < PARTS["torso"][2][0] / 2 * self.s + 0.3 * self.R:
            k = min(1.0, (self.torso_top + 0.04 * self.R - p[2]) / (0.25 * self.R))
            y = max(p[1], self.back_clear * k + p[1] * (1 - k)) if p[1] > -0.2 * self.R else p[1]
            return (p[0], y, p[2])
        return p

    def cap(self, front, side, back, phi_range=(0.0, 2 * math.pi), z_top=None, lift=0.01):
        """Hair-coloured surface under the locks down to the hairline, so no scalp shows between them."""
        sh = self.shell
        nphi, ns = 40, 9
        p0, p1 = phi_range
        full = abs((p1 - p0) - 2 * math.pi) < 1e-6
        cols = nphi if full else nphi + 1
        grid = []
        for i in range(cols):
            phi = p0 + (p1 - p0) * i / nphi
            s_end = sh.s_at_z(_hairline(phi, front, side, back))
            s_beg = sh.s_at_z(z_top) if z_top is not None else 0.0
            col = []
            for j in range(ns + 1):
                sv = s_beg + (s_end - s_beg) * j / ns
                p, _ = sh.point(max(sv, 1e-4), phi, lift * self.R)
                col.append(len(self.verts))
                self.verts.append(p)
            grid.append(col)
        for i in range(nphi if full else nphi):
            a, b = grid[i], grid[(i + 1) % cols]
            for j in range(ns):
                self.faces.append((a[j], a[j + 1], b[j + 1], b[j]))

    def sphere(self, c, r, nu=12, nv=8):
        top = len(self.verts)
        self.verts.append((c[0], c[1], c[2] + r))
        rings = []
        for j in range(1, nv):
            v = math.pi * j / nv
            ring = []
            for i in range(nu):
                u = 2 * math.pi * i / nu
                ring.append(len(self.verts))
                self.verts.append((c[0] + r * math.sin(v) * math.cos(u), c[1] + r * math.sin(v) * math.sin(u), c[2] + r * math.cos(v)))
            rings.append(ring)
        bot = len(self.verts)
        self.verts.append((c[0], c[1], c[2] - r))
        for i in range(nu):
            self.faces.append((top, rings[0][i], rings[0][(i + 1) % nu]))
            self.faces.append((bot, rings[-1][(i + 1) % nu], rings[-1][i]))
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(nu):
                self.faces.append((r0[i], r1[i], r1[(i + 1) % nu], r0[(i + 1) % nu]))

    # ---- helpers for styles
    def s_end(self, z):
        return self.shell.s_at_z(z)

    def j(self, a):
        return self.rnd.uniform(-a, a)


def build(style, s, eye_cv, seed=1):
    """(verts, faces, bands) for a hair style on a head of scale s. bands: [(centre, radius, axis)] hair ties."""
    R, H = HEAD_RADIUS * s, HEAD_HEIGHT * s
    eye_z = (eye_cv - 0.5) * H
    tight = {"bald_sides": (0.2, 0.035)}
    b = Builder(R, H, s, eye_z, seed, *tight.get(style, (0.2, 0.08)))
    D = math.radians
    brow = eye_z + 0.17 * H           # a fringe ends here at the lowest: over the brows, clear of the eyes

    if style in ("messy", "swept", "spiky", "short"):
        front, side, back = 0.30 * H, 0.02 * H, -0.40 * H
        if style == "short":
            front, side = 0.33 * H, 0.06 * H
        b.cap(front, side, back)
        lift_a = {"messy": (0.03, 0.11), "swept": (0.03, 0.08), "spiky": (0.05, 0.24), "short": (0.02, 0.05)}[style]
        lift_b = {"messy": (0.09, 0.26), "swept": (0.07, 0.16), "spiky": (0.16, 0.50), "short": (0.04, 0.09)}[style]
        sweep_front = {"messy": 0.35, "swept": 0.75, "spiky": 0.15, "short": 0.30}[style]
        n_a = 22 if style != "short" else 20
        for i in range(n_a):
            phi = 2 * math.pi * i / n_a + b.j(0.06)
            c = math.cos(phi)
            drop = 0.08 * H if c > 0.3 else (0.12 * H if c > -0.4 else 0.10 * H)
            end_z = max(_hairline(phi, front, side, back) - drop, brow if c > 0.55 else -1e9)
            if style == "spiky":
                end_z += 0.06 * H
            sw = sweep_front * max(0.0, c) + b.j(0.08)
            b.lock(phi, b.rnd.uniform(0.0, 0.22) * R, b.s_end(end_z), 0.64 * b.rnd.uniform(0.85, 1.15), 0.22,
                   sweep=sw, lift=lift_a)
        n_b = {"messy": 11, "swept": 8, "spiky": 14, "short": 5}[style]
        for i in range(n_b):
            phi = b.rnd.uniform(0, 2 * math.pi)
            c = math.cos(phi)
            end_z = _hairline(phi, front, side, back) + b.rnd.uniform(0.0, 0.25) * H
            if c > 0.55:
                end_z = max(end_z, brow + 0.04 * H)
            b.lock(phi, b.rnd.uniform(0.0, 0.15) * R, b.s_end(end_z), 0.52 * b.rnd.uniform(0.8, 1.2), 0.2,
                   sweep=sweep_front * max(0.0, c) + b.j(0.15), lift=lift_b)
        # Fringe: a few locks that fall over the forehead and flick at the tips.
        n_f = {"messy": 5, "swept": 5, "spiky": 4, "short": 4}[style]
        for i in range(n_f):
            phi = D(-40 + 80 * i / (n_f - 1)) + b.j(0.05)
            end_z = brow + b.rnd.uniform(0.0, 0.07) * H + (0.05 * H if style == "short" else 0.0)
            tip = {"messy": 0.16, "swept": 0.12, "spiky": 0.32, "short": 0.07}[style]
            b.lock(phi, b.rnd.uniform(0.05, 0.25) * R, b.s_end(end_z), 0.6, 0.2,
                   sweep=sweep_front + b.j(0.1), lift=(0.06, tip), lift_pow=3.0)

    elif style in ("long", "wavy"):
        front, side, back = 0.32 * H, 0.0, -0.45 * H
        wave = 0.07 if style == "wavy" else 0.0
        b.cap(front, side, back)
        # Centre part: over the forehead the locks stop at the brow and sweep apart; only the
        # locks beside the face (60-80 degrees) fall to the chin, framing it without covering it.
        for sd in (-1, 1):
            for i in range(3):
                phi = sd * D(10 + 16 * i) + b.j(0.03)
                b.lock(phi, 0.02 * R, b.s_end(brow + 0.04 * H + 0.03 * H * i), 0.6, 0.2, sweep=sd * 0.55, lift=(0.04, 0.12), lift_pow=2.5)
            for i in range(2):
                phi = sd * D(74 + 12 * i) + b.j(0.03)
                b.lock(phi, 0.05 * R, b.s_end(b.chin + 0.02 * H), 0.6, 0.2, sweep=sd * 0.12, lift=(0.03, 0.10), wave=wave)
        # Sides: to just above the shoulder.
        for sd in (-1, 1):
            for i in range(3):
                phi = sd * D(92 + 10 * i) + b.j(0.04)
                b.lock(phi, b.rnd.uniform(0.0, 0.2) * R, b.s_end(b.chin - 0.04 * H), 0.66, 0.22, sweep=sd * 0.12, lift=(0.03, 0.14), wave=wave)
        # Back: long, falling behind the shoulders, flaring out.
        n = 15
        for i in range(n):
            phi = D(125 + 110 * i / (n - 1)) + b.j(0.04)
            L = b.chin - H * b.rnd.uniform(0.9, 1.05)
            b.lock(phi, b.rnd.uniform(0.0, 0.25) * R, b.s_end(L), 0.7 * b.rnd.uniform(0.9, 1.1), 0.22,
                   lift=(0.03, 0.30), lift_pow=1.6, wave=wave)
        # Top layer for volume.
        for i in range(8):
            phi = b.rnd.uniform(D(60), D(300))
            b.lock(phi, b.rnd.uniform(0, 0.1) * R, b.s_end(_hairline(phi, front, side, back) + 0.12 * H), 0.56, 0.2,
                   sweep=0.3 * (1 if math.sin(phi) >= 0 else -1), lift=(0.08, 0.18))

    elif style == "bob":
        front, side, back = 0.30 * H, 0.0, -0.40 * H
        b.cap(front, side, back)
        for i in range(20):
            phi = D(64 + 232 * i / 19) + b.j(0.03)
            b.lock(phi, b.rnd.uniform(0.0, 0.2) * R, b.s_end(b.chin + 0.02 * H), 0.7, 0.24, lift=(0.03, 0.20), lift_pow=1.5, curl=0.12)
        for i in range(6):     # blunt bangs
            phi = D(-46 + 92 * i / 5)
            b.lock(phi, 0.12 * R, b.s_end(brow + 0.03 * H), 0.6, 0.2, lift=(0.05, 0.1))

    elif style == "pigtails":
        front, side, back = 0.32 * H, 0.05 * H, -0.30 * H
        b.cap(front, side, back)
        for sd in (-1, 1):       # centre part, hair combed to the ties
            for i in range(6):
                phi = sd * D(12 + 28 * i) + b.j(0.03)
                b.lock(phi, 0.02 * R, b.s_end(_hairline(phi, front, side, back) - 0.05 * H), 0.66, 0.2,
                       sweep=sd * 0.25, lift=(0.03, 0.08))
        for i in range(5):
            phi = D(-36 + 72 * i / 4)
            b.lock(phi, 0.15 * R, b.s_end(brow + 0.03 * H), 0.58, 0.2, lift=(0.05, 0.10))
        for sd in (-1, 1):
            tie, _ = b.shell.point(b.s_end(0.0), sd * D(100), 0.12 * R)
            b.bands.append((tie, 0.16 * R, (1, 0, 0)))
            for k in range(5):
                a = 2 * math.pi * k / 5
                off = (0.0, 0.15 * R * math.cos(a), 0.15 * R * math.sin(a))
                pts = []
                for m in range(8):
                    u = m / 7
                    pts.append((tie[0] + sd * (0.14 + 0.5 * math.sin(u * 1.5)) * R + off[0],
                                tie[1] + off[1] * (1 - u * 0.4) + 0.12 * R * u,
                                tie[2] + off[2] * (1 - u * 0.4) - 0.9 * R * u ** 1.2))
                b.free(pts, 0.5, 0.28, normal_hint=(sd, 0, 0))

    elif style == "bun":
        front, side, back = 0.32 * H, 0.04 * H, -0.32 * H
        b.cap(front, side, back)
        bun_s, bun_lift = 0.42 * R, 0.24 * R
        centre, _ = b.shell.point(bun_s, math.pi, bun_lift)
        for i in range(28):     # combed up and back from the hairline into the bun
            phi = 2 * math.pi * i / 28 + b.j(0.04)
            s_hl = b.s_end(_hairline(phi, front, side, back) - 0.03 * H)
            pts, nrms = [], []
            for k in range(SEGMENTS + 1):
                u = k / SEGMENTS
                q = u ** 0.9
                pt, nrm = b.shell.point(s_hl * (1 - q) + 0.05 * R * q, phi, 0.025 * R)
                # pull the last third toward the bun
                w = max(0.0, (u - 0.6) / 0.4)
                pt = tuple(pt[a] * (1 - w) + centre[a] * w for a in range(3))
                pts.append(pt)
                nrms.append(nrm)
            ws, ts = b.taper(0.56 * R, 0.14 * R, len(pts))
            b.tube(pts[::-1], nrms[::-1], ws, ts)     # root in the bun, pointed tips form the hairline
        b.sphere(centre, 0.33 * R)
        for k in range(7):      # wraps around the bun
            a0 = 2 * math.pi * k / 7
            pts = [(centre[0] + 0.33 * R * math.cos(a0 + 2.4 * u) * 1.02, centre[1] + 0.33 * R * math.sin(a0 + 2.4 * u) * 1.02,
                    centre[2] + 0.3 * R * (u - 0.5)) for u in [m / 7 for m in range(8)]]
            b.free(pts, 0.3, 0.14, normal_hint=(0, 0, 1))
        for i in range(4):
            b.lock(D(-30 + 20 * i), 0.3 * R, b.s_end(brow + 0.08 * H), 0.3, 0.12, sweep=0.5, lift=(0.04, 0.1))

    elif style == "bald_sides":
        front, side, back = 0.0, -0.05 * H, -0.32 * H
        z_top = 0.12 * H
        b.cap(front, side, back, phi_range=(D(65), D(295)), z_top=z_top, lift=0.0)
        for i in range(24):
            phi = D(78 + 204 * i / 23) + b.j(0.02)
            b.lock(phi, b.s_end(z_top + 0.04 * H), b.s_end(_hairline(phi, front, side, back) - 0.03 * H), 0.7, 0.09, lift=(0.01, 0.02))
    else:
        raise ValueError(f"unknown hair style {style!r}; known: {', '.join(STYLES)}")
    return b.verts, b.faces, b.bands
