"""Set dressing library: furniture, practical lights, clutter, buildings and landscape pieces.

Every function adds ordinary elements to a `sets.Set`, so layout QC collides with, routes around
and frames exactly what Blender builds. Pure Python (no bpy).

Conventions (the same as sets.py): metres, floor at z = 0, yaw in degrees with 0 = the prop's
front faces -Y (the camera side). A prop's (x, y) is the centre of its footprint. Small clutter
is never solid, so it never blocks a walk; furniture people collide with is.

A look that reads as "lived in" comes from three things the reference reels all have and our
first sets lacked: surfaces with a pattern you can see (planks, tiles, stone), many small objects
at eye level (shelves of cups, jars, books, frames), and light sources visible in the frame
(pendants, lamps, a stove's glow, street lamps). These pieces supply all three.
"""

import math

from .mathx import hash01


# ------------------------------------------------------------------ helpers
def _rot(dx, dy, yaw):
    a = math.radians(yaw)
    return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)


def put(s, name, x, y, yaw, dx, dy, z, size, mat, shape="box", rot=0.0, **kw):
    """Add an element at a local offset (dx, dy) from a prop origin (x, y) turned by yaw."""
    ox, oy = _rot(dx, dy, yaw)
    return s.add(name, shape, (x + ox, y + oy, z), size, mat, rot=yaw + rot, **kw)


def _pick(seq, *k):
    return seq[int(hash01(*k) * len(seq)) % len(seq)]


CROCKERY = ["#F2EEE6", "#E8DCC6", "#C9D6DF", "#D9A89A", "#7FA3B8", "#E6D3A3"]
JARS = ["#C98A4B", "#9CB86B", "#D9C27A", "#B5553F", "#E8E1D0", "#7A8F5A"]
BOOKS = ["#7D3C2E", "#2F5466", "#C9A35B", "#4E6B3A", "#8A6F9B", "#B5553F", "#3B3F57", "#D8C9A8"]


# ------------------------------------------------------------------ room trim
def trim(s, name, axis, fixed, a0, a1, inward, height, gaps=(), base="paint:#EFE8DA", crown="paint:#EFE8DA", cut=None):
    """Skirting board and crown moulding along one wall's inner face.

    axis 'x' = wall runs along X at y = fixed; 'y' = along Y at x = fixed. inward = +1/-1 is the
    side of the wall the room is on. gaps: (start, end) spans to skip (doorways)."""
    spans, cur = [], a0
    for g0, g1 in sorted(gaps):
        if g0 > cur:
            spans.append((cur, g0))
        cur = max(cur, g1)
    if cur < a1:
        spans.append((cur, a1))
    f = fixed + inward * 0.115
    for i, (p, q) in enumerate(spans):
        if axis == "x":
            s.box(f"{name}.skirt{i}", p, f - 0.015, 0.0, q, f + 0.015, 0.12, base, solid=False, nav=False, cut=cut)
        else:
            s.box(f"{name}.skirt{i}", f - 0.015, p, 0.0, f + 0.015, q, 0.12, base, solid=False, nav=False, cut=cut)
    if axis == "x":
        s.box(f"{name}.crown", a0, f - 0.04, height - 0.09, a1, f + 0.04, height, crown, solid=False, nav=False, cut=cut)
    else:
        s.box(f"{name}.crown", f - 0.04, a0, height - 0.09, f + 0.04, a1, height, crown, solid=False, nav=False, cut=cut)


def beams(s, name, x0, y0, x1, y1, height, n=4, along="x", mat="wood:#5A3B28", size=0.16, cut=(0, 0, -1)):
    """Exposed ceiling beams under a ceiling at `height`."""
    for i in range(n):
        u = (i + 0.5) / n
        if along == "x":
            y = y0 + (y1 - y0) * u
            s.box(f"{name}{i}", x0, y - size / 2, height - size, x1, y + size / 2, height, mat, solid=False, nav=False, cut=cut)
        else:
            x = x0 + (x1 - x0) * u
            s.box(f"{name}{i}", x - size / 2, y0, height - size, x + size / 2, y1, height, mat, solid=False, nav=False, cut=cut)


# ------------------------------------------------------------------ practical lights
def pendant(s, name, x, y, ceiling, drop=0.75, shade="#2E3B33", color="#FFD9A0", power=60, lit=True):
    """A hanging lamp you can see in frame: cord, shade, glowing bulb and its light (named `name`,
    so a scene can switch it with "lights": {name: 0})."""
    z = ceiling - drop
    s.add(name + ".cord", "cyl", (x, y, (ceiling + z) / 2 + 0.1), (0.008, 0, drop - 0.2), "rubber:#151515", solid=False)
    s.add(name + ".shade", "cone", (x, y, z + 0.1), (0.26, 0.05, 0.24), "metal:" + shade, solid=False)
    s.add(name + ".bulb", "sphere", (x, y, z - 0.02), 0.06, f"emit:{color}:{12 if lit else 0.2}", solid=False, glow=name)
    s.light(name=name, type="point", at=(x, y, z - 0.1), color=color, power=power, radius=0.08)


def table_lamp(s, name, x, y, z, shade="#E8D8B8", color="#FFC27A", power=30):
    s.add(name + ".base", "cyl", (x, y, z + 0.13), (0.07, 0, 0.26), "ceramic:#E8DCC2", solid=False)
    s.add(name + ".shade", "cone", (x, y, z + 0.4), (0.19, 0.11, 0.24), "lampshade:" + shade, solid=False)
    s.light(name=name, type="point", at=(x, y, z + 0.4), color=color, power=power, radius=0.1)


def lantern(s, name, x, y, z, color="#FFB45A", power=25, hang=False):
    """Ship's / storm lantern: iron cage around a glowing glass, with its own light."""
    s.add(name + ".base", "cyl", (x, y, z + 0.02), (0.09, 0, 0.04), "iron:#2A2622", solid=False)
    s.add(name + ".glass", "cyl", (x, y, z + 0.15), (0.07, 0, 0.22), f"emit:{color}:6", solid=False, glow=name)
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        s.add(f"{name}.bar{i}", "box", (x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), z + 0.15), (0.015, 0.015, 0.24), "iron:#2A2622", solid=False)
    s.add(name + ".top", "cone", (x, y, z + 0.3), (0.1, 0.03, 0.08), "iron:#2A2622", solid=False)
    s.add(name + ".ring", "cyl", (x, y, z + 0.37), (0.025, 0, 0.05), "iron:#2A2622", solid=False)
    if hang:
        s.add(name + ".chain", "cyl", (x, y, z + 0.6), (0.006, 0, 0.45), "iron:#2A2622", solid=False)
    s.light(name=name, type="point", at=(x, y, z + 0.16), color=color, power=power, radius=0.06)


def candle(s, name, x, y, z, h=0.12, color="#FFB860", power=4):
    s.add(name + ".wax", "cyl", (x, y, z + h / 2), (0.022, 0, h), "ceramic:#F1E6CF", solid=False)
    s.add(name + ".flame", "sphere", (x, y, z + h + 0.022), 0.012, f"emit:{color}:20", solid=False, glow=name)
    s.light(name=name, type="point", at=(x, y, z + h + 0.05), color=color, power=power, radius=0.02)


def street_lamp(s, name, x, y, h=3.3, color="#FFC37A", power=180, lit=True):
    """Iron lamp post with a lantern head; the light is named `name`."""
    s.add(name + ".foot", "cyl", (x, y, 0.15), (0.13, 0, 0.3), "iron:#1F2226")
    s.add(name + ".post", "cyl", (x, y, h / 2), (0.05, 0, h), "iron:#1F2226", nav=True)
    s.add(name + ".collar", "cyl", (x, y, h - 0.05), (0.09, 0, 0.1), "iron:#1F2226", solid=False)
    s.add(name + ".glass", "box", (x, y, h + 0.17), (0.2, 0.2, 0.28), f"emit:{color}:{8 if lit else 0.3}", solid=False, glow=name)
    for i, (dx, dy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        s.add(f"{name}.frame{i}", "box", (x + dx * 0.105, y + dy * 0.105, h + 0.17), (0.025, 0.025, 0.3), "iron:#1F2226", solid=False)
    s.add(name + ".cap", "cone", (x, y, h + 0.39), (0.19, 0.03, 0.16), "iron:#1F2226", solid=False)
    s.light(name=name, type="point", at=(x, y, h + 0.15), color=color, power=power if lit else 0, radius=0.12)


# ------------------------------------------------------------------ furniture
def table(s, name, x, y, w=1.4, d=0.9, h=0.86, mat="wood:#8A5B3C", yaw=0, cloth=None):
    """Table with four legs. R6 thighs are thick: 0.86 m clears a seated actor's knees."""
    put(s, name + ".top", x, y, yaw, 0, 0, h + 0.025, (w, d, 0.05), mat, bevel=0.01)
    for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        put(s, f"{name}.leg{i}", x, y, yaw, sx * (w / 2 - 0.07), sy * (d / 2 - 0.07), h / 2, (0.08, 0.08, h), mat)
    if cloth:
        put(s, name + ".cloth", x, y, yaw, 0, 0, h + 0.052, (w * 0.62, d + 0.06, 0.006), cloth, solid=False)


def chair(s, name, x, y, yaw=0, seat_h=0.46, mat="wood:#8A5B3C", w=0.5):
    from .sets import chair as _chair
    _chair(s, name, x, y, yaw, seat_h, mat, w)


def bench(s, name, x, y, yaw=0, w=1.6, mat="wood:#9A6A45", legs="iron:#26221F", seat_h=0.46):
    """Slatted bench with a back (+Y at yaw 0); registers a seat named `name`."""
    for i in range(3):
        put(s, f"{name}.slat{i}", x, y, yaw, 0, -0.16 + i * 0.13, seat_h - 0.02, (w, 0.11, 0.04), mat, bevel=0.01, solid=(i == 1), tag="seat")
    for i in range(2):
        put(s, f"{name}.back{i}", x, y, yaw, 0, 0.24, seat_h + 0.18 + i * 0.16, (w, 0.04, 0.1), mat, rx=-8, bevel=0.01, solid=False)
    for sx in (-1, 1):
        put(s, f"{name}.leg{sx}", x, y, yaw, sx * (w / 2 - 0.12), 0.02, seat_h / 2, (0.06, 0.5, seat_h), legs, solid=False)
        put(s, f"{name}.arm{sx}", x, y, yaw, sx * (w / 2 - 0.12), 0.05, seat_h + 0.42, (0.06, 0.06, 0.84), legs, solid=False)
    s.seat(name, x, y, seat_h, yaw)


def armchair(s, name, x, y, yaw=0, color="#7A4A3A", seat_h=0.48, w=1.72):
    """Upholstered armchair sized for R6 (a 1.3 m-wide adult with arms at the sides fits between
    the armrests); registers a seat named `name`."""
    f = "fabric:" + color
    put(s, name + ".base", x, y, yaw, 0, 0, 0.22, (w, 0.8, 0.44), f, bevel=0.06)
    put(s, name + ".cushion", x, y, yaw, 0, -0.04, seat_h - 0.03, (w - 0.32, 0.62, 0.1), "fabric:" + _lighter(color), bevel=0.04, solid=False, tag="seat")
    put(s, name + ".back", x, y, yaw, 0, 0.42, 0.72, (w, 0.18, 0.62), f, bevel=0.07)
    for sx in (-1, 1):
        put(s, f"{name}.arm{sx}", x, y, yaw, sx * (w / 2 - 0.07), -0.02, 0.56, (0.14, 0.76, 0.24), f, bevel=0.05)
    fx, fy = _rot(0, -0.04, yaw)
    s.seat(name, x + fx, y + fy, seat_h, yaw, kind="armchair")


def _lighter(hexcol, k=1.15):
    c = [min(255, int(int(hexcol.lstrip("#")[i:i + 2], 16) * k)) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(c)


def bed(s, name, x, y, yaw=0, w=1.0, l=2.0, blanket="#5A7FB0", frame="wood:#6E4730", pillow="#F2EEE6"):
    """Bed with its headboard at the back (+Y at yaw 0)."""
    put(s, name + ".frame", x, y, yaw, 0, 0, 0.18, (w + 0.08, l + 0.08, 0.36), frame, bevel=0.02, tag="bed")
    put(s, name + ".mattress", x, y, yaw, 0, 0, 0.44, (w, l, 0.16), "fabric:#ECE6DA", bevel=0.04, solid=False)
    put(s, name + ".blanket", x, y, yaw, 0, -l * 0.12, 0.53, (w + 0.06, l * 0.72, 0.05), "fabric:" + blanket, bevel=0.025, solid=False)
    put(s, name + ".fold", x, y, yaw, 0, l * 0.22, 0.56, (w + 0.04, 0.16, 0.06), "fabric:#F2EEE6", bevel=0.03, solid=False)
    put(s, name + ".pillow", x, y, yaw, 0, l / 2 - 0.25, 0.6, (w * 0.7, 0.32, 0.12), "fabric:" + pillow, bevel=0.05, solid=False)
    put(s, name + ".head", x, y, yaw, 0, l / 2 + 0.06, 0.6, (w + 0.12, 0.07, 1.2), frame, bevel=0.02)


def dresser(s, name, x, y, yaw=0, w=1.0, h=0.9, d=0.45, mat="wood:#6E4730", knobs="metal:#C9B27C"):
    put(s, name + ".body", x, y, yaw, 0, 0, h / 2, (w, d, h), mat, bevel=0.01)
    rows = 3
    for r in range(rows):
        z = 0.12 + (h - 0.2) * (r + 0.5) / rows
        put(s, f"{name}.drawer{r}", x, y, yaw, 0, -d / 2 - 0.005, z, (w - 0.08, 0.01, (h - 0.2) / rows - 0.04), mat, solid=False)
        for sx in (-1, 1):
            put(s, f"{name}.knob{r}{sx}", x, y, yaw, sx * w * 0.25, -d / 2 - 0.02, z, 0.02, knobs, shape="sphere", solid=False)


def shelf(s, name, x, y, z, length=1.2, yaw=0, items="dishes", seed=0, depth=0.24, mat="wood:#5A3B28", brackets=True):
    """A wall shelf (back against the wall behind it) crowded with small things.

    items: dishes | jars | books | tins | bottles | mixed. The clutter is what makes a room read
    as somebody's home at a glance."""
    put(s, name + ".board", x, y, yaw, 0, 0, z, (length, depth, 0.03), mat, solid=False)
    if brackets:
        for i, u in enumerate((-0.4, 0.4)):
            put(s, f"{name}.bracket{i}", x, y, yaw, u * length, depth * 0.3, z - 0.08, (0.03, depth * 0.5, 0.14), "iron:#2A2622", solid=False)
    kinds = {"dishes": ["plates", "cup", "cup", "bowl"], "jars": ["jar"], "books": ["book"], "tins": ["tin"],
             "bottles": ["bottle"], "mixed": ["jar", "cup", "book", "tin", "bottle", "plates"]}[items]
    u = -length / 2 + 0.06
    i = 0
    while u < length / 2 - 0.08:
        k = _pick(kinds, seed, i, 7)
        c = hash01(seed, i, 3)
        zt = z + 0.015
        nm = f"{name}.{k}{i}"
        if k == "plates":
            n = 3 + int(c * 4)
            for j in range(n):
                put(s, f"{nm}.{j}", x, y, yaw, u + 0.09, 0.0, zt + 0.012 + j * 0.016, (0.1, 0, 0.012), "ceramic:" + _pick(CROCKERY, seed, i), shape="cyl", solid=False)
            u += 0.22
        elif k == "cup":
            put(s, nm, x, y, yaw, u + 0.04, -0.02, zt + 0.045, (0.035, 0, 0.09), "ceramic:" + _pick(CROCKERY, seed, i, 1), shape="cyl", solid=False)
            u += 0.11
        elif k == "bowl":
            put(s, nm, x, y, yaw, u + 0.07, 0.0, zt + 0.03, (0.07, 0.05, 0.06), "ceramic:" + _pick(CROCKERY, seed, i, 2), shape="cone", solid=False)
            u += 0.16
        elif k == "jar":
            h = 0.12 + 0.08 * c
            put(s, nm, x, y, yaw, u + 0.05, 0.0, zt + h / 2, (0.045, 0, h), "glass:" + _pick(JARS, seed, i), shape="cyl", solid=False)
            put(s, nm + ".fill", x, y, yaw, u + 0.05, 0.0, zt + h * 0.35, (0.04, 0, h * 0.68), "ceramic:" + _pick(JARS, seed, i, 4), shape="cyl", solid=False)
            put(s, nm + ".lid", x, y, yaw, u + 0.05, 0.0, zt + h + 0.01, (0.048, 0, 0.02), "metal:#B89A5A", shape="cyl", solid=False)
            u += 0.12
        elif k == "tin":
            h = 0.1 + 0.06 * c
            put(s, nm, x, y, yaw, u + 0.05, 0.0, zt + h / 2, (0.045, 0, h), "metal:" + _pick(["#B5553F", "#2F5466", "#C9A35B", "#4E6B3A"], seed, i), shape="cyl", solid=False)
            u += 0.12
        elif k == "bottle":
            h = 0.2 + 0.1 * c
            col = _pick(["#2E5A3A", "#6B3A1E", "#3A4E6B", "#C9C3B6"], seed, i)
            put(s, nm, x, y, yaw, u + 0.04, 0.0, zt + h * 0.35, (0.035, 0, h * 0.7), "glass:" + col, shape="cyl", solid=False)
            put(s, nm + ".neck", x, y, yaw, u + 0.04, 0.0, zt + h * 0.82, (0.013, 0, h * 0.3), "glass:" + col, shape="cyl", solid=False)
            u += 0.1
        else:  # books, upright with the odd one leaning
            n = 3 + int(c * 5)
            for j in range(n):
                bh = 0.17 + 0.07 * hash01(seed, i, j)
                bw = 0.03 + 0.02 * hash01(seed, i, j, 1)
                lean = 12 if (j == n - 1 and c > 0.6) else 0
                put(s, f"{nm}.{j}", x, y, yaw, u + bw / 2, 0.0, zt + bh / 2, (bw, depth * 0.7, bh), "plastic:" + _pick(BOOKS, seed, i, j), ry=lean, solid=False)
                u += bw + 0.004
            u += 0.05
        i += 1


def bookcase(s, name, x, y, yaw=0, w=0.9, h=1.9, d=0.32, mat="wood:#4A3426", seed=0):
    put(s, name + ".back", x, y, yaw, 0, d / 2 - 0.02, h / 2, (w, 0.03, h), mat)
    for sx in (-1, 1):
        put(s, f"{name}.side{sx}", x, y, yaw, sx * (w / 2 - 0.015), 0, h / 2, (0.03, d, h), mat)
    put(s, name + ".top", x, y, yaw, 0, 0, h - 0.015, (w, d, 0.03), mat, solid=False)
    rows = max(2, int(h / 0.42))
    for r in range(rows):
        z = 0.05 + r * (h - 0.1) / rows
        shelf(s, f"{name}.row{r}", x, y, z, length=w - 0.06, yaw=yaw, items="books" if (r + seed) % 3 else "mixed",
              seed=seed * 10 + r, depth=d - 0.04, mat=mat, brackets=False)


def counter(s, name, x0, x1, y_back, yaw_front=-1, h=0.9, d=0.6, body="wood:#E5DDCF", top="ceramic:#3E3B38", handles="metal:#C9C9C9"):
    """Kitchen counter run along a back wall at y_back (front facing -Y when yaw_front = -1)."""
    yf = y_back + yaw_front * d
    y0, y1 = min(y_back, yf), max(y_back, yf)
    s.box(name + ".body", x0, y0, 0.0, x1, y1, h - 0.04, body, bevel=0.01)
    s.box(name + ".top", x0 - 0.02, y0 - 0.02, h - 0.04, x1 + 0.02, y1 + 0.02, h, top, bevel=0.005)
    s.box(name + ".kick", x0, yf - 0.005 * yaw_front, 0.0, x1, yf + 0.01 * -yaw_front, 0.1, "paint:#2A2622", solid=False)
    n = max(1, int((x1 - x0) / 0.6))
    for i in range(n):
        cx = x0 + (i + 0.5) * (x1 - x0) / n
        s.box(f"{name}.door{i}", cx - 0.27, yf - 0.012 * -yaw_front, 0.14, cx + 0.27, yf + 0.0, h - 0.12, body, solid=False)
        s.add(f"{name}.handle{i}", "box", (cx + 0.18, yf + 0.02 * yaw_front, h - 0.2), (0.02, 0.02, 0.12), handles, solid=False)


def wood_stove(s, name, x, y, yaw=0, ceiling=2.5, lit=True, power=45):
    """Cast-iron stove with a glowing window and its pipe to the ceiling; light named `name`."""
    put(s, name + ".body", x, y, yaw, 0, 0, 0.42, (0.62, 0.52, 0.66), "iron:#26221F", bevel=0.03)
    put(s, name + ".top", x, y, yaw, 0, 0, 0.77, (0.68, 0.58, 0.04), "iron:#1C1917", bevel=0.01)
    put(s, name + ".window", x, y, yaw, 0, -0.262, 0.42, (0.34, 0.01, 0.24), f"emit:#FF7A2A:{9 if lit else 0.1}", solid=False, glow=name)
    for sx in (-1, 1):
        put(s, f"{name}.leg{sx}", x, y, yaw, sx * 0.24, -0.18, 0.04, (0.06, 0.06, 0.08), "iron:#1C1917", solid=False)
    zt = 0.79
    put(s, name + ".pipe", x, y, yaw, 0, 0.1, (zt + ceiling) / 2, (0.075, 0, ceiling - zt), "iron:#26221F", shape="cyl", solid=False)
    put(s, name + ".kettle", x, y, yaw, -0.14, -0.05, zt + 0.1, (0.1, 0.07, 0.18), "metal:#7A7F84", shape="cone", solid=False)
    fx, fy = _rot(0, -0.6, yaw)
    s.light(name=name, type="point", at=(x + fx, y + fy, 0.45), color="#FF8A3A", power=power if lit else 0, radius=0.2)


def fireplace(s, name, x, y_wall, inward=-1, w=1.6, h=1.3, lit=True, power=70, seed=0):
    """Stone fireplace against a wall at y_wall (room on the `inward` side), mantel with clutter."""
    yf = y_wall + inward * 0.45
    y0, y1 = min(y_wall, yf), max(y_wall, yf)
    s.box(name + ".surround_l", x - w / 2, y0, 0, x - w / 2 + 0.35, y1, h, "stone:#8E8478")
    s.box(name + ".surround_r", x + w / 2 - 0.35, y0, 0, x + w / 2, y1, h, "stone:#8E8478")
    s.box(name + ".lintel", x - w / 2 + 0.35, y0, h - 0.3, x + w / 2 - 0.35, y1, h, "stone:#8E8478")
    s.box(name + ".firebox", x - w / 2 + 0.35, y_wall + inward * 0.05, 0, x + w / 2 - 0.35, y_wall + inward * 0.06, h - 0.3, "paint:#120D0A", solid=False)
    s.box(name + ".fire", x - 0.3, yf - inward * 0.2 - 0.12, 0.02, x + 0.3, yf - inward * 0.2 + 0.12, 0.25, f"emit:#FF7A2A:{7 if lit else 0}", solid=False, glow=name)
    for i in range(3):
        s.add(f"{name}.log{i}", "cyl", (x - 0.2 + i * 0.2, yf - inward * 0.2, 0.08), (0.05, 0, 0.5), "bark:#4A3020", rx=90, rot=20 * (i - 1), solid=False)
    s.box(name + ".mantel", x - w / 2 - 0.1, min(y0, yf + inward * 0.1), h, x + w / 2 + 0.1, max(y1, yf + inward * 0.1), h + 0.08, "wood:#4A3426", solid=False)
    s.box(name + ".chimney", x - w / 2 + 0.15, y0, h + 0.08, x + w / 2 - 0.15, y1 - (0.15 if inward < 0 else 0), 3.2, "stone:#8E8478", solid=False)
    yaw = 0 if inward < 0 else 180
    shelf(s, name + ".mantel_items", x, yf + inward * 0.02 - inward * 0.2, h + 0.08, length=w, yaw=yaw, items="mixed", seed=seed, depth=0.2, brackets=False)
    s.light(name=name, type="point", at=(x, yf + inward * 0.3, 0.35), color="#FF8A3A", power=power if lit else 0, radius=0.3)


def wall_clock(s, name, x, y, z, yaw=0, r=0.16, face="#F2EEE6", rim="wood:#4A3426"):
    put(s, name + ".rim", x, y, yaw, 0, 0, z, (r + 0.02, 0, 0.04), rim, shape="cyl", rx=90, solid=False)
    put(s, name + ".face", x, y, yaw, 0, -0.022, z, (r, 0, 0.01), "ceramic:" + face, shape="cyl", rx=90, solid=False)
    put(s, name + ".hour", x, y, yaw, 0.03, -0.03, z + 0.03, (0.012, 0.005, r * 0.55), "paint:#1A1A1A", ry=-50, solid=False)
    put(s, name + ".minute", x, y, yaw, -0.02, -0.031, z + 0.05, (0.008, 0.005, r * 0.85), "paint:#1A1A1A", ry=20, solid=False)


def picture(s, name, x, y, z, yaw=0, w=0.4, h=0.5, img="photo:landscape", frame="wood:#2E2018"):
    put(s, name, x, y, yaw, 0, 0, z, (w + 0.06, 0.03, h + 0.06), frame, solid=False)
    put(s, name + ".img", x, y, yaw, 0, -0.017, z, (w, 0.01, h), img, solid=False, face="-y")


def plant(s, name, x, y, size=1.0, pot="#B86A45", leaf="#3F6E33", seed=0, z=0.0, solid=True):
    s.add(name + ".pot", "cyl", (x, y, z + 0.2 * size), (0.17 * size, 0, 0.4 * size), "ceramic:" + pot, solid=solid, nav=solid)
    for i in range(8):
        a = i * 0.8 + hash01(seed, i) * 0.5
        s.add(f"{name}.leaf{i}", "box", (x + 0.12 * size * math.cos(a), y + 0.12 * size * math.sin(a), z + (0.55 + 0.08 * (i % 3)) * size),
              (0.11 * size, 0.38 * size, 0.025), "leaf:" + leaf, rot=math.degrees(a) + 90, rx=30 + 15 * hash01(seed, i, 1), solid=False)


def coat_rack(s, name, x, y, yaw=0, coats=("#3D4A5C", "#8A3A2E"), hat=True):
    """Wall rail with pegs, coats and a hat (against the wall behind it)."""
    put(s, name + ".rail", x, y, yaw, 0, 0, 1.7, (0.9, 0.04, 0.1), "wood:#4A3426", solid=False)
    for i, c in enumerate(coats):
        dx = -0.25 + i * 0.4
        put(s, f"{name}.peg{i}", x, y, yaw, dx, -0.06, 1.68, (0.025, 0.12, 0.025), "iron:#2A2622", solid=False)
        put(s, f"{name}.coat{i}", x, y, yaw, dx, -0.1, 1.22, (0.42, 0.14, 0.86), "fabric:" + c, bevel=0.05, solid=False)
        put(s, f"{name}.collar{i}", x, y, yaw, dx, -0.1, 1.62, (0.3, 0.16, 0.08), "fabric:" + _lighter(c, 0.8), bevel=0.03, solid=False)
    if hat:
        put(s, name + ".hat", x, y, yaw, 0.38, -0.08, 1.78, (0.13, 0.1, 0.12), "fabric:#2A2622", shape="cone", solid=False)
        put(s, name + ".brim", x, y, yaw, 0.38, -0.08, 1.72, (0.2, 0, 0.015), "fabric:#2A2622", shape="cyl", solid=False)


def crate(s, name, x, y, size=0.55, yaw=0, mat="wood:#8A6A45", solid=True):
    s.add(name, "box", (x, y, size / 2), (size, size, size), mat, rot=yaw, bevel=0.015, solid=solid)
    for i, (dz, h) in enumerate(((0.04, 0.06), (size - 0.04, 0.06))):
        put(s, f"{name}.slat{i}", x, y, yaw, 0, -size / 2 - 0.006, dz, (size + 0.01, 0.012, h), "wood:#6E4E30", solid=False)


def barrel(s, name, x, y, r=0.3, h=0.85, mat="wood:#7A5232", solid=True):
    s.add(name, "cyl", (x, y, h / 2), (r, 0, h), mat, solid=solid)
    for i, z in enumerate((0.12, h - 0.12)):
        s.add(f"{name}.hoop{i}", "cyl", (x, y, z), (r + 0.01, 0, 0.05), "iron:#2A2622", solid=False)
    s.add(name + ".lid", "cyl", (x, y, h + 0.005), (r - 0.02, 0, 0.012), "wood:#5A3B22", solid=False)


def rope_coil(s, name, x, y, z=0.0, r=0.26):
    for i in range(4):
        s.add(f"{name}.{i}", "cyl", (x, y, z + 0.025 + i * 0.045), (r - i * 0.02, 0, 0.045), "fabric:#B89A68", solid=False)
    s.add(name + ".hole", "cyl", (x, y, z + 0.1), (r * 0.4, 0, 0.2), "fabric:#6E5A3A", solid=False)


def bucket(s, name, x, y, z=0.0, color="#7A7F84"):
    s.add(name, "cone", (x, y, z + 0.14), (0.13, 0.17, 0.28), "metal:" + color, solid=False)


def mug(s, name, x, y, z, color="#C24A3A"):
    s.add(name, "cyl", (x, y, z + 0.055), (0.045, 0, 0.11), "ceramic:" + color, solid=False)


def teapot(s, name, x, y, z, color="#3D5A78"):
    s.add(name + ".body", "sphere", (x, y, z + 0.09), 0.09, "ceramic:" + color, solid=False)
    s.add(name + ".lid", "cyl", (x, y, z + 0.18), (0.04, 0, 0.03), "ceramic:" + color, solid=False)
    s.add(name + ".spout", "cyl", (x + 0.1, y, z + 0.11), (0.015, 0, 0.12), "ceramic:" + color, ry=50, solid=False)


# ------------------------------------------------------------------ buildings
def cottage(s, name, x, y, w=4.0, d=3.6, wall_h=2.8, yaw=0, wall="plaster:#E8DCC6", roof="shingle:#7A3B2E",
            door="#2F5D8C", trim="paint:#F2EEE6", lit=(True, True), roof_h=1.5, chimney=True, seed=0, sign=None):
    """A small house seen from outside: solid body, pitched roof, chimney, a front door and two
    windows (glowing when lit) facing -Y at yaw 0, flower boxes. Its body is solid to actors."""
    put(s, name + ".body", x, y, yaw, 0, 0, wall_h / 2, (w, d, wall_h), wall)
    put(s, name + ".plinth", x, y, yaw, 0, 0, 0.15, (w + 0.08, d + 0.08, 0.3), "stone:#8E8478", solid=False)
    # pitched roof: two sloped slabs over a gable of wall colour
    run = d / 2 + 0.3
    slope = math.degrees(math.atan2(roof_h, run))
    L = math.hypot(run, roof_h)
    put(s, name + ".gable", x, y, yaw, 0, 0, wall_h + roof_h / 2 - 0.05, (w, d, roof_h - 0.1), wall, shape="prism")
    for side in (-1, 1):
        put(s, f"{name}.roof{side}", x, y, yaw, 0, side * run / 2, wall_h + roof_h / 2 + 0.04, (w + 0.4, L + 0.05, 0.09), roof,
            rx=-side * slope, solid=False)
    put(s, name + ".ridge", x, y, yaw, 0, 0, wall_h + roof_h + 0.06, (w + 0.42, 0.14, 0.1), "wood:#3A2A20", solid=False)
    if chimney:
        put(s, name + ".chimney", x, y, yaw, w * 0.28, d * 0.15, wall_h + roof_h * 0.85, (0.45, 0.45, roof_h * 1.1), "brick:#9A4E3A", solid=False)
        put(s, name + ".chimney_cap", x, y, yaw, w * 0.28, d * 0.15, wall_h + roof_h * 1.4 + 0.04, (0.55, 0.55, 0.08), "stone:#6E6A64", solid=False)
    fy = -d / 2 - 0.02
    # door with frame and step
    put(s, name + ".door", x, y, yaw, -w * 0.18, fy - 0.02, 1.05, (0.95, 0.06, 2.1), "paint:" + door, bevel=0.01, solid=False)
    put(s, name + ".door_frame", x, y, yaw, -w * 0.18, fy - 0.01, 1.1, (1.15, 0.05, 2.25), trim, solid=False)
    put(s, name + ".knob", x, y, yaw, -w * 0.18 + 0.32, fy - 0.07, 1.0, 0.035, "metal:#C9B27C", shape="sphere", solid=False)
    put(s, name + ".step", x, y, yaw, -w * 0.18, fy - 0.25, 0.08, (1.3, 0.45, 0.16), "stone:#8E8478", solid=False)
    put(s, name + ".door_lamp", x, y, yaw, -w * 0.18 + 0.75, fy - 0.08, 2.05, (0.12, 0.1, 0.18), "emit:#FFC37A:6" if lit[0] else "glass:#3A3A3A", solid=False)
    # windows: frame, glass (warm when lit), cross bars, sill, flower box, shutters
    wins = [(w * 0.22, 1.5, lit[0], True)]
    if wall_h >= 4.4:                       # a two-storey house gets an upper row
        wins += [(-w * 0.18, wall_h - 1.1, lit[1], False), (w * 0.22, wall_h - 1.1, lit[1], False)]
    for i, (dxx, z, on, box) in enumerate(wins):
        ww, wh = (1.0, 1.05) if box else (0.8, 0.95)
        pane = "emit:#FFC27A:2.2" if on else "window_night:#1F3566"
        put(s, f"{name}.win{i}", x, y, yaw, dxx, fy - 0.015, z, (ww, 0.02, wh), pane, solid=False)
        put(s, f"{name}.winframe{i}", x, y, yaw, dxx, fy - 0.03, z, (ww + 0.12, 0.04, wh + 0.12), trim, solid=False)
        put(s, f"{name}.winbar_v{i}", x, y, yaw, dxx, fy - 0.05, z, (0.05, 0.02, wh), trim, solid=False)
        put(s, f"{name}.winbar_h{i}", x, y, yaw, dxx, fy - 0.05, z, (ww, 0.02, 0.05), trim, solid=False)
        put(s, f"{name}.sill{i}", x, y, yaw, dxx, fy - 0.1, z - wh / 2 - 0.05, (ww + 0.2, 0.18, 0.05), trim, solid=False)
        for sx in (-1, 1):
            put(s, f"{name}.shutter{i}{sx}", x, y, yaw, dxx + sx * (ww / 2 + 0.22), fy - 0.03, z, (0.32, 0.04, wh + 0.1),
                "paint:" + door, solid=False)
        if box:
            put(s, f"{name}.flowerbox{i}", x, y, yaw, dxx, fy - 0.16, z - wh / 2 - 0.16, (ww, 0.18, 0.16), "wood:#5A3B28", solid=False)
            for j in range(5):
                put(s, f"{name}.flower{i}.{j}", x, y, yaw, dxx - ww / 2 + 0.1 + j * (ww - 0.2) / 4, fy - 0.16, z - wh / 2 - 0.04, 0.05,
                    "plastic:" + _pick(["#D94B3D", "#F2D24B", "#E87AA0", "#F2EEE6"], seed, i, j), shape="sphere", solid=False)
    if sign:
        put(s, name + ".sign", x, y, yaw, -w * 0.18, fy - 0.05, 2.45, (1.4, 0.05, 0.32), "wood:#3A2A20", solid=False)
        ox, oy = _rot(-w * 0.18, fy - 0.085, yaw)
        s.add(name + ".sign_text", "text", (x + ox, y + oy, 2.45), 0.16, "paint:#F2E6C9", text=sign,
              face={0: "-y", 180: "y", 90: "x", 270: "-x"}[int(round(yaw)) % 360], solid=False)


def fence(s, name, x0, y0, x1, y1, h=0.9, mat="paint:#F2EEE6", gap=0.16):
    """Picket fence from (x0, y0) to (x1, y1): rails plus pickets. Solid to actors."""
    L = math.hypot(x1 - x0, y1 - y0)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for i, z in enumerate((0.25, h - 0.2)):
        s.add(f"{name}.rail{i}", "box", (cx, cy, z), (L, 0.04, 0.07), mat, rot=yaw)
    n = max(2, int(L / gap))
    for i in range(n + 1):
        u = i / n
        s.add(f"{name}.picket{i}", "box", (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, h / 2), (0.08, 0.025, h), mat, rot=yaw, solid=False)


def bunting(s, name, x0, y0, x1, y1, z=3.0, sag=0.4, n=14, seed=0):
    """A string of little triangular flags between two points, sagging in the middle."""
    cols = ["#D94B3D", "#F2D24B", "#3D72D9", "#F2EEE6", "#4E9A5A", "#E87AA0"]
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    for i in range(n):
        u = (i + 0.5) / n
        zz = z - sag * 4 * u * (1 - u)
        s.add(f"{name}.{i}", "prism", (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, zz - 0.13), (0.22, 0.01, 0.26),
              "fabric:" + cols[(i + seed) % len(cols)], rot=yaw, ry=180, solid=False)
    L = math.hypot(x1 - x0, y1 - y0)
    for k in range(6):
        u0, u1 = k / 6, (k + 1) / 6
        um = (u0 + u1) / 2
        s.add(f"{name}.string{k}", "box", (x0 + (x1 - x0) * um, y0 + (y1 - y0) * um, z - sag * 4 * um * (1 - um)),
              (L / 6 + 0.02, 0.008, 0.008), "rubber:#2A2622", rot=yaw, solid=False)


# ------------------------------------------------------------------ coast and landscape
def sea(s, name, x0, y0, x1, y1, z=-0.5, color="#1E4A5A"):
    s.box(name, x0, y0, z - 0.2, x1, y1, z, "water:" + color, solid=False, nav=False)


def rocks(s, name, x, y, r=1.2, n=6, seed=0, color="#6E6A64", solid=True, z=0.0):
    """A cluster of weathered boulders around (x, y)."""
    for i in range(n):
        a = hash01(seed, i) * math.tau
        d = r * 0.6 * hash01(seed, i, 1)
        sz = r * (0.35 + 0.45 * hash01(seed, i, 2))
        s.add(f"{name}.{i}", "box", (x + math.cos(a) * d, y + math.sin(a) * d, z + sz * 0.3), (sz, sz * 0.85, sz * 0.75),
              "rock:" + color, rot=hash01(seed, i, 3) * 90, rx=(hash01(seed, i, 4) - 0.5) * 24, ry=(hash01(seed, i, 5) - 0.5) * 24,
              bevel=sz * 0.22, solid=solid)


def meadow(s, name, x0, y0, x1, y1, n=40, seed=0, mounds=True, keep_clear=(), grass="#5E7A45", flowers=("#F2EEE6", "#F2D24B", "#C77AC2")):
    """Rough coastal ground: low grassy mounds, tufts of grass and a scatter of wildflowers over
    (x0, y0)-(x1, y1). Mounds stay out of `keep_clear` rectangles (where people walk); tufts and
    flowers are never solid."""
    def clear(x, y):
        return any(a <= x <= c and b <= y <= d for a, b, c, d in keep_clear)
    for i in range(n):
        x = x0 + hash01(seed, i) * (x1 - x0)
        y = y0 + hash01(seed, i, 1) * (y1 - y0)
        k = hash01(seed, i, 2)
        if mounds and k < 0.25 and not clear(x, y):
            r = 0.8 + hash01(seed, i, 3) * 1.6
            s.add(f"{name}.mound{i}", "sphere", (x, y, -r * 0.72), r, "grass:" + grass, solid=False, nav=False)
        elif k < 0.8:
            for j in range(5):
                a = hash01(seed, i, j, 4) * math.tau
                d = 0.12 * hash01(seed, i, j, 5)
                h = 0.18 + 0.2 * hash01(seed, i, j, 6)
                s.add(f"{name}.tuft{i}.{j}", "cone", (x + math.cos(a) * d, y + math.sin(a) * d, h / 2), (0.05, 0.004, h),
                      "leaf:" + _lighter(grass, 0.85 + 0.4 * hash01(seed, i, j)), rx=(hash01(seed, i, j, 7) - 0.5) * 30,
                      ry=(hash01(seed, i, j, 8) - 0.5) * 30, solid=False, nav=False)
        else:
            c = flowers[int(hash01(seed, i, 9) * len(flowers)) % len(flowers)]
            for j in range(3):
                fx, fy = x + (hash01(seed, i, j, 10) - 0.5) * 0.3, y + (hash01(seed, i, j, 11) - 0.5) * 0.3
                s.add(f"{name}.stem{i}.{j}", "cyl", (fx, fy, 0.1), (0.006, 0, 0.2), "leaf:" + grass, solid=False, nav=False)
                s.add(f"{name}.flower{i}.{j}", "sphere", (fx, fy, 0.21), 0.03, "plastic:" + c, solid=False, nav=False)


def pine(s, name, x, y, h=5.0, seed=0, color="#2F5A3A", snow=False):
    s.add(name + ".trunk", "cyl", (x, y, h * 0.2), (0.14, 0, h * 0.4), "bark:#4A3424", nav=True)
    for i in range(4):
        u = i / 4
        r = (1.0 - u * 0.7) * h * 0.26
        s.add(f"{name}.tier{i}", "cone", (x, y, h * (0.3 + 0.17 * i) + 0.3), (r, 0.05, h * 0.32),
              ("snow:#EEF2F6" if snow and i == 3 else "leaf:" + color), rot=hash01(seed, i) * 90, solid=False)


def boat(s, name, x, y, yaw=0, length=3.2, width=1.2, color="#C94A3A", z=-0.35, solid=True, upturned=False):
    """Small wooden rowing boat: a V hull, gunwales, a thwart and oars, bow towards +Y at yaw 0.
    z is the bottom of the hull. `upturned` lays it keel-up on the ground, as boats sit ashore."""
    if upturned:
        put(s, name + ".hull", x, y, yaw, 0, 0, z + 0.25, (length, width, 0.5), "paint:" + color, shape="prism", rot=90, solid=solid)
        for sx in (-1, 1):
            put(s, f"{name}.gunwale{sx}", x, y, yaw, sx * (width / 2 - 0.03), 0, z + 0.03, (0.06, length - 0.1, 0.06), "wood:#5A3B28", solid=False)
        return
    put(s, name + ".hull", x, y, yaw, 0, 0, z + 0.25, (length, width, 0.5), "paint:" + color, shape="prism", rot=90, ry=180, solid=solid)
    put(s, name + ".inside", x, y, yaw, 0, 0, z + 0.47, (width - 0.16, length - 0.25, 0.04), "wood:#8A6A45", solid=False)
    for sx in (-1, 1):
        put(s, f"{name}.gunwale{sx}", x, y, yaw, sx * (width / 2 - 0.03), 0, z + 0.5, (0.06, length - 0.1, 0.06), "wood:#5A3B28", solid=False)
    put(s, name + ".thwart", x, y, yaw, 0, 0, z + 0.45, (width - 0.1, 0.22, 0.04), "wood:#8A6A45", solid=False)
    for sx in (-1, 1):
        put(s, f"{name}.oar{sx}", x, y, yaw, sx * 0.25, -0.2, z + 0.52, (0.04, length * 0.75, 0.03), "wood:#B89A68", rot=sx * 4, solid=False)


def pier(s, name, x0, y0, x1, y1, deck_z=0.0, water_z=-0.5, mat="wood:#7A5E44", post_mat="wood:#4A3828"):
    """Plank pier: deck boards across its width, posts down into the water, low rails."""
    l = y1 - y0
    s.box(name + ".deck", x0, y0, deck_z - 0.1, x1, y1, deck_z, "floor_" + mat if mat.startswith("wood") else mat, solid=False, nav=False)
    n = max(2, int(l / 2.0))
    for i in range(n + 1):
        y = y0 + l * i / n
        for j, x in enumerate((x0 + 0.1, x1 - 0.1)):
            s.add(f"{name}.post{i}{j}", "cyl", (x, y, (deck_z + water_z) / 2 + 0.25), (0.11, 0, deck_z - water_z + 1.0), post_mat, solid=False)


def ring(s, name, x, y, z, r, n=24, thick=0.04, mat="iron:#26221F"):
    """A thin circular rail (n short segments). Never use a cyl for a rail: a cyl is a filled disc."""
    seg = 2 * r * math.tan(math.pi / n) + 0.01
    for i in range(n):
        a = math.tau * (i + 0.5) / n
        s.add(f"{name}.{i}", "box", (x + r * math.cos(a), y + r * math.sin(a), z), (seg, thick, thick), mat,
              rot=math.degrees(a) + 90, solid=False, nav=False)


def lighthouse(s, name, x, y, r=1.6, h=11.0, lit=True, power=900, band="#C23B30", body="#F2EEE6"):
    """Lighthouse tower: tapering striped body, a door, a railed gallery, the glass lamp room
    (glowing when lit) and a red cap. The lamp's light is named `name`."""
    top_r = r * 0.68
    bands = 6
    for i in range(bands):
        z0, z1 = h * i / bands, h * (i + 1) / bands
        ra = r - (r - top_r) * i / bands
        rb = r - (r - top_r) * (i + 1) / bands
        s.add(f"{name}.band{i}", "cone", (x, y, (z0 + z1) / 2), (ra, rb, z1 - z0), "plaster:" + (band if i % 2 else body),
              solid=(i == 0), nav=(i == 0))
    s.add(name + ".door", "box", (x, y - r + 0.06, 1.05), (0.95, 0.12, 2.1), "paint:#2A3A4A", solid=False)
    s.add(name + ".door_arch", "cyl", (x, y - r + 0.05, 2.1), (0.48, 0, 0.12), "paint:#2A3A4A", rx=90, solid=False)
    for i, z in enumerate((h * 0.35, h * 0.62)):
        s.add(f"{name}.slit{i}", "box", (x, y - (r - (r - top_r) * z / h) + 0.03, z), (0.25, 0.08, 0.6), "emit:#FFC37A:1.5" if lit else "paint:#1A1A1A", solid=False, glow=name)
    s.add(name + ".gallery", "cyl", (x, y, h + 0.08), (top_r + 0.45, 0, 0.16), "iron:#26221F", solid=False)
    n = 18
    for i in range(n):
        a = math.tau * i / n
        s.add(f"{name}.rail{i}", "box", (x + (top_r + 0.4) * math.cos(a), y + (top_r + 0.4) * math.sin(a), h + 0.6), (0.04, 0.04, 0.9), "iron:#26221F", solid=False)
    ring(s, name + ".railtop", x, y, h + 1.05, top_r + 0.42, n=18)
    s.add(name + ".lamproom", "cyl", (x, y, h + 1.0), (top_r * 0.8, 0, 1.7), "emit:#FFE2A0:5" if lit else "glass:#3A4A5A", solid=False, glow=name)
    for i in range(8):
        a = math.tau * i / 8
        s.add(f"{name}.mullion{i}", "box", (x + top_r * 0.82 * math.cos(a), y + top_r * 0.82 * math.sin(a), h + 1.0), (0.05, 0.05, 1.7), "iron:#26221F", solid=False)
    s.add(name + ".cap", "cone", (x, y, h + 2.25), (top_r * 0.95, 0.08, 0.9), "metal:" + band, solid=False)
    s.add(name + ".vane", "cyl", (x, y, h + 2.9), (0.03, 0, 0.5), "iron:#26221F", solid=False)
    s.light(name=name, type="point", at=(x, y, h + 1.0), color="#FFE2A0", power=power if lit else 0, radius=0.4)


def cliff(s, name, x0, y0, x1, y1, top=0.0, bottom=-6.0, color="#8A7A66", seed=0):
    """A rock face: a stack of offset strata between bottom and top along a front edge at y0."""
    layers = 5
    for i in range(layers):
        z0 = bottom + (top - bottom) * i / layers
        z1 = bottom + (top - bottom) * (i + 1) / layers
        jut = (hash01(seed, i) - 0.5) * 0.6
        s.box(f"{name}.{i}", x0, y0 + jut, z0, x1, y1, z1, "rock:" + color, solid=False, nav=False)
