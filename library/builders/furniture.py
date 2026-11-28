"""Furniture people walk around, sit on and put things on. All solid.

R6 thighs are a third of a metre thick, so tables stand a little taller (0.86 m) than real ones
and seats sit at 0.46 m: the same proportions as kit/sets.py, so a seated actor's legs clear
the top.
"""

import math

from . import model
from .mk import rounded_rect


def _legs(m, w, d, h, r, mat, inset=0.06, turned=False):
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - inset), sy * (d / 2 - inset)
            if turned:
                m.lathe([(0, 0), (r * 0.8, 0), (r, 0.04), (r * 0.7, 0.12), (r * 1.1, h * 0.35), (r * 0.75, h * 0.6), (r * 1.15, h * 0.85),
                         (r * 1.2, h), (0, h)], mat, loc=(x, y, 0), segs=16, smooth_profile=2)
            else:
                m.box((2 * r, 2 * r, h), mat, loc=(x, y, 0), base=True, bevel=0.006)


def _table(m, wood, T, W=1.5, D=0.95):
    m.box((W, D, 0.05), f"wood:{wood}", loc=(0, 0, T), base=True, bevel=0.012)
    m.box((W - 0.14, D - 0.14, 0.09), f"wood:{wood}", loc=(0, 0, T - 0.09), base=True, bevel=0.006)
    _legs(m, W, D, T - 0.02, 0.035, f"wood:{wood}", inset=0.1, turned=True)


def _table_boxes(T, W=1.5, D=0.95):
    boxes = [(0, 0, T - 0.04, W, D, 0.18)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            boxes.append((sx * (W / 2 - 0.1), sy * (D / 2 - 0.1), (T - 0.13) / 2, 0.09, 0.09, T - 0.13))
    return boxes


@model("dining_table", "furniture", "Wooden dining table with turned legs (0.86 m: R6 actors can sit at it)", tags=["table", "dining", "kitchen", "dinner"],
       solid=True, surface=0.91, points={"centre": (0, 0, 0.91)}, variants={"wood": "#8A5B3C"}, collide=_table_boxes(0.86))
def dining_table(m, wood="#8A5B3C"):
    _table(m, wood, 0.86)


@model("kitchen_table", "furniture", "Lower wooden kitchen table with turned legs (0.74 m: for standing at and putting things on; "
       "too low for seated R6 thighs)", tags=["table", "kitchen", "work"], solid=True, surface=0.79,
       points={"centre": (0, 0, 0.79)}, variants={"wood": "#9A6A42"}, collide=_table_boxes(0.74, 1.3, 0.85))
def kitchen_table(m, wood="#9A6A42"):
    _table(m, wood, 0.74, 1.3, 0.85)


@model("round_table", "furniture", "Small round café table", tags=["table", "cafe", "round"], solid=True, surface=0.82,
       points={"centre": (0, 0, 0.82)})
def round_table(m):
    m.cyl(0.42, 0.04, "wood:#6E4730", loc=(0, 0, 0.78), bevel=0.012)
    m.lathe([(0, 0), (0.25, 0), (0.24, 0.03), (0.06, 0.06), (0.035, 0.12), (0.03, 0.7), (0.06, 0.74), (0.06, 0.78), (0, 0.78)], "iron:#26221F")


@model("wooden_chair", "furniture", "Ladder-back wooden chair", tags=["chair", "seat", "kitchen"], solid=True,
       seats=[(0, 0.0, 0.46, 0, "chair")], variants={"wood": "#8A5B3C"},
       collide=[(0, 0, 0.22, 0.48, 0.46, 0.44), (0, 0.19, 0.74, 0.46, 0.06, 0.58)])
def wooden_chair(m, wood="#8A5B3C"):
    W = f"wood:{wood}"
    m.box((0.48, 0.46, 0.05), W, loc=(0, 0, 0.41), base=True, bevel=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            h = 0.41 if sy < 0 else 1.02
            m.box((0.04, 0.04, h), W, loc=(sx * 0.2, sy * 0.19, 0), base=True, bevel=0.006)
        m.box((0.03, 0.36, 0.03), W, loc=(sx * 0.2, 0, 0.14), bevel=0.005)
    for k in range(3):
        m.box((0.4, 0.025, 0.06), W, loc=(0, 0.19, 0.62 + 0.13 * k), bevel=0.008)
    for sx in (-1, 1):
        m.sphere(0.028, W, loc=(sx * 0.2, 0.19, 1.03))


@model("stool", "furniture", "Three-legged wooden stool", tags=["stool", "seat"], solid=True, seats=[(0, 0, 0.5, 0, "chair")])
def stool(m):
    m.cyl(0.19, 0.045, "wood:#A8743F", loc=(0, 0, 0.46), bevel=0.012)
    for k in range(3):
        a = 2 * math.pi * k / 3
        m.tube([(0.16 * math.cos(a), 0.16 * math.sin(a), 0.0), (0.1 * math.cos(a), 0.1 * math.sin(a), 0.46)], 0.02, "wood:#8A5B3C", smooth=0)
    m.torus(0.12, 0.01, "wood:#8A5B3C", loc=(0, 0, 0.18))


@model("armchair", "furniture", "Overstuffed armchair with a knitted throw", tags=["armchair", "sofa", "seat", "cosy"], solid=True,
       seats=[(0, -0.05, 0.47, 0, "chair")], variants={"color": "#7A4E6B"})
def armchair(m, color="#7A4E6B"):
    F = f"fabric:{color}"
    m.box((0.86, 0.82, 0.3), F, loc=(0, 0, 0.1), base=True, bevel=0.06, segs=3)
    m.box((0.66, 0.66, 0.1), F, loc=(0, -0.05, 0.38), base=True, bevel=0.045, segs=3)
    m.box((0.86, 0.2, 0.62), F, loc=(0, 0.31, 0.38), base=True, bevel=0.08, segs=3)
    for sx in (-1, 1):
        m.box((0.16, 0.8, 0.28), F, loc=(sx * 0.35, 0.0, 0.38), base=True, bevel=0.07, segs=3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl(0.03, 0.1, "wood:#4A2E1E", loc=(sx * 0.36, sy * 0.33, 0), r2=0.025)
    m.box((0.4, 0.06, 0.5), "fabric:#E9D7B0", loc=(0.12, 0.2, 0.55), rot=(10, 0, 0), base=True, bevel=0.03)


@model("sofa", "furniture", "Three-seat sofa with cushions", tags=["sofa", "couch", "living room", "seat"], solid=True,
       seats=[(-0.55, -0.06, 0.47, 0, "chair"), (0.0, -0.06, 0.47, 0, "chair"), (0.55, -0.06, 0.47, 0, "chair")],
       variants={"color": "#4F6E8A"})
def sofa(m, color="#4F6E8A"):
    F = f"fabric:{color}"
    m.box((2.0, 0.85, 0.3), F, loc=(0, 0, 0.1), base=True, bevel=0.06, segs=3)
    for k in range(3):
        m.box((0.56, 0.66, 0.1), F, loc=(-0.57 + 0.57 * k, -0.06, 0.38), base=True, bevel=0.045, segs=3)
        m.box((0.5, 0.18, 0.4), F, loc=(-0.57 + 0.57 * k, 0.25, 0.47), rot=(-12, 0, 0), base=True, bevel=0.07, segs=3)
    m.box((2.0, 0.18, 0.55), F, loc=(0, 0.34, 0.38), base=True, bevel=0.07, segs=3)
    for sx in (-1, 1):
        m.box((0.18, 0.84, 0.32), F, loc=(sx * 0.92, 0, 0.38), base=True, bevel=0.08, segs=3)
    m.box((0.36, 0.14, 0.34), "fabric:#E0B83A", loc=(-0.65, 0.12, 0.47), rot=(-15, 0, 20), base=True, bevel=0.06, segs=3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl(0.03, 0.1, "wood:#3A2418", loc=(sx * 0.92, sy * 0.36, 0))


@model("bed", "furniture", "Single bed with quilt, pillow and wooden headboard", tags=["bed", "sleep", "bedroom", "sick"], solid=True,
       seats=[(0, -0.3, 0.55, 0, "bed")], surface=0.55, points={"pillow": (0, 0.82, 0.62)}, variants={"quilt": "#C9553F", "wood": "#8A5B3C"})
def bed(m, quilt="#C9553F", wood="#8A5B3C"):
    W, L = 1.0, 2.05
    m.box((W, L, 0.24), f"wood:{wood}", loc=(0, 0, 0.12), base=True, bevel=0.015)
    m.box((W - 0.04, L - 0.06, 0.18), "fabric:#F2EEE6", loc=(0, 0, 0.36), base=True, bevel=0.05, segs=3)
    m.box((W + 0.02, L * 0.7, 0.07), f"fabric:{quilt}", loc=(0, -L * 0.15, 0.5), base=True, bevel=0.03, segs=3)
    m.box((W + 0.04, 0.08, 0.3), f"fabric:{quilt}", loc=(0, -L / 2 + 0.03, 0.26), base=True, bevel=0.03, segs=3)
    for k in range(6):
        m.box((W + 0.025, 0.03, 0.072), "fabric:#F2E3C4", loc=(0, -L * 0.48 + 0.22 * k, 0.5), base=True, bevel=0.012)
    m.box((W * 0.7, 0.32, 0.12), "fabric:#FFFFFF", loc=(0, L / 2 - 0.25, 0.54), base=True, bevel=0.05, segs=3)
    m.extrude(rounded_rect(W + 0.08, 1.0, 0.12), 0.06, f"wood:{wood}", loc=(0, L / 2 + 0.02, 0.5), bevel=0.01)
    m.box((W + 0.06, 0.06, 0.5), f"wood:{wood}", loc=(0, -L / 2 - 0.02, 0), base=True, bevel=0.012)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.07, 0.07, 0.28), f"wood:{wood}", loc=(sx * (W / 2 - 0.02), sy * (L / 2 - 0.02), 0), base=True, bevel=0.01)


@model("crib", "furniture", "Wooden baby crib with a mobile", tags=["crib", "baby", "nursery", "cot"], solid=True, surface=0.45,
       points={"inside": (0, 0, 0.5), "mobile": (0, 0, 1.25)})
def crib(m):
    W, L, H = 0.7, 1.25, 0.95
    m.box((W - 0.06, L - 0.06, 0.12), "fabric:#F2EEE6", loc=(0, 0, 0.33), base=True, bevel=0.03)
    m.box((W - 0.05, L - 0.05, 0.04), "wood:#E8D2B0", loc=(0, 0, 0.3), base=True, bevel=0.006)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.05, 0.05, H), "wood:#E8D2B0", loc=(sx * W / 2, sy * L / 2, 0), base=True, bevel=0.012)
            m.sphere(0.035, "wood:#E8D2B0", loc=(sx * W / 2, sy * L / 2, H + 0.02))
    for sy in (-1, 1):
        for z in (0.28, H - 0.04):
            m.box((W, 0.035, 0.04), "wood:#E8D2B0", loc=(0, sy * L / 2, z), bevel=0.006)
        n = 6
        for k in range(n):
            m.cyl(0.012, H - 0.3, "wood:#E8D2B0", loc=(-W / 2 + W * (k + 0.5) / n, sy * L / 2, 0.28))
    for sx in (-1, 1):
        for z in (0.28, H - 0.04):
            m.box((0.035, L, 0.04), "wood:#E8D2B0", loc=(sx * W / 2, 0, z), bevel=0.006)
        n = 10
        for k in range(n):
            m.cyl(0.012, H - 0.3, "wood:#E8D2B0", loc=(sx * W / 2, -L / 2 + L * (k + 0.5) / n, 0.28))
    m.tube([(W / 2, L / 2, H), (W / 2, L / 2, 1.35), (W / 2 - 0.1, L / 2 - 0.1, 1.42), (0, 0, 1.4)], 0.01, "wood:#E8D2B0")
    for k, c in enumerate(("#F2C94C", "#7FB3E0", "#F28CB1", "#9CD39C")):
        a = 2 * math.pi * k / 4
        x, y = 0.15 * math.cos(a), 0.15 * math.sin(a)
        m.tube([(0, 0, 1.4), (x, y, 1.36)], 0.003, "metal:#BBBBBB", smooth=0)
        m.tube([(x, y, 1.36), (x, y, 1.26)], 0.002, "metal:#BBBBBB", smooth=0)
        m.sphere(0.035, f"plastic:{c}", loc=(x, y, 1.23)) if k % 2 == 0 else m.extrude([(0, 0.04), (0.035, -0.03), (-0.035, -0.03)], 0.015, f"plastic:{c}", loc=(x, y, 1.22))


@model("bookcase", "furniture", "Tall bookcase stuffed with books and trinkets", tags=["bookcase", "shelves", "books", "library"], solid=True)
def bookcase(m):
    W, D, H = 1.0, 0.34, 1.9
    wood = "wood:#5A3B28"
    m.box((W, 0.03, H), wood, loc=(0, D / 2 - 0.015, 0), base=True, bevel=0.004)
    for sx in (-1, 1):
        m.box((0.04, D, H), wood, loc=(sx * (W / 2 - 0.02), 0, 0), base=True, bevel=0.006)
    cols = ["#7D3C2E", "#2F5466", "#C9A35B", "#4E6B3A", "#8A6F9B", "#B5553F", "#3B3F57", "#D8C9A8"]
    for k in range(5):
        z = 0.06 + k * 0.38
        m.box((W, D, 0.03), wood, loc=(0, 0, z - 0.03), base=True, bevel=0.004)
        if k == 4:
            continue
        x = -W / 2 + 0.06
        i = 0
        while x < W / 2 - 0.1:
            h = 0.22 + 0.08 * (((i * 7 + k * 3) % 5) / 5)
            t = 0.03 + 0.02 * (((i * 5 + k) % 3) / 3)
            lean = 8 if (i + k) % 9 == 4 else 0
            m.box((t, D * 0.75, h), f"fabric:{cols[(i * 3 + k * 5) % len(cols)]}", loc=(x + t / 2, -0.02, z), rot=(0, lean, 0), base=True, bevel=0.003)
            x += t + 0.004
            i += 1
            if (i + k) % 11 == 6:
                m.lathe([(0, 0), (0.04, 0), (0.05, 0.08), (0.03, 0.14), (0, 0.14)], "ceramic:#3D6E9E", loc=(x + 0.05, -0.02, z), segs=16)
                x += 0.12
    m.box((W + 0.04, D + 0.02, 0.05), wood, loc=(0, 0, H), base=True, bevel=0.008)


@model("dresser", "furniture", "Chest of drawers with brass handles", tags=["dresser", "drawers", "bedroom"], solid=True, surface=0.92)
def dresser(m):
    W, D, H = 1.0, 0.48, 0.9
    m.box((W, D, H), "wood:#7A5236", loc=(0, 0, 0.06), base=True, bevel=0.01)
    m.box((W + 0.04, D + 0.03, 0.035), "wood:#5A3B28", loc=(0, 0, H + 0.04), base=True, bevel=0.008)
    for k in range(3):
        z = 0.12 + k * 0.27
        m.box((W - 0.06, 0.02, 0.23), "wood:#8A6044", loc=(0, -D / 2 - 0.005, z), base=True, bevel=0.008)
        for sx in (-1, 1):
            m.tube([(sx * 0.25 - 0.04, -D / 2 - 0.016, z + 0.12), (sx * 0.25, -D / 2 - 0.04, z + 0.12), (sx * 0.25 + 0.04, -D / 2 - 0.016, z + 0.12)], 0.007, "metal:#C9A24A")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl(0.03, 0.06, "wood:#5A3B28", loc=(sx * (W / 2 - 0.05), sy * (D / 2 - 0.05), 0))


@model("desk", "furniture", "Study desk with a drawer, lamp and papers", tags=["desk", "study", "homework", "office"], solid=True,
       surface=0.78, seats=[], points={"lamp": (0.42, 0.12, 1.15), "top": (0, 0, 0.78)})
def desk(m):
    W, D, T = 1.2, 0.6, 0.76
    m.box((W, D, 0.04), "wood:#A8743F", loc=(0, 0, T - 0.02), base=True, bevel=0.008)
    m.box((0.4, D - 0.04, T - 0.04), "wood:#956535", loc=(W / 2 - 0.22, 0, 0), base=True, bevel=0.008)
    for k in range(3):
        m.box((0.36, 0.02, 0.2), "wood:#A8743F", loc=(W / 2 - 0.22, -D / 2 + 0.01, 0.04 + k * 0.23), base=True, bevel=0.006)
        m.box((0.08, 0.02, 0.02), "metal:#C9A24A", loc=(W / 2 - 0.22, -D / 2 - 0.005, 0.16 + k * 0.23), bevel=0.005)
    for sy in (-1, 1):
        m.box((0.04, 0.04, T - 0.04), "wood:#956535", loc=(-W / 2 + 0.04, sy * (D / 2 - 0.04), 0), base=True, bevel=0.006)
    m.cyl(0.07, 0.02, "metal:#2F5466", loc=(0.42, 0.15, T))
    m.tube([(0.42, 0.15, T + 0.02), (0.4, 0.13, T + 0.3), (0.42, 0.05, T + 0.42)], 0.01, "metal:#2F5466")
    m.lathe([(0.0, 0.0), (0.03, 0.0), (0.09, -0.1), (0.085, -0.1), (0.0, -0.01)], "metal:#2F5466", loc=(0.42, 0.04, T + 0.44), rot=(20, 0, 0))
    m.sphere(0.03, "emit:#FFD9A0:8", loc=(0.42, 0.03, T + 0.38))
    for k in range(3):
        m.box((0.21, 0.29, 0.004), "paint:#F3EEDF", loc=(-0.25 + 0.02 * k, -0.05 + 0.01 * k, T + 0.002 + 0.004 * k), rot=(0, 0, 8 * k - 6), base=True, bevel=0)
    m.cyl(0.006, 0.15, "paint:#F2C94C", loc=(-0.05, -0.12, T + 0.008), rot=(0, 90, 20), base=False)


@model("fireplace_mantel", "furniture", "Brick fireplace with a mantel shelf and a glowing fire", tags=["fireplace", "fire", "cosy", "winter"],
       solid=True, surface=1.2, points={"fire": (0, -0.05, 0.25)})
def fireplace_mantel(m):
    W, D, H = 1.5, 0.4, 1.15
    for sx in (-1, 1):
        m.box((0.38, D, H), "brick:#9A4A3A", loc=(sx * (W / 2 - 0.19), 0, 0), base=True, bevel=0.006)
    m.box((W, D, 0.35), "brick:#9A4A3A", loc=(0, 0, H - 0.35), base=True, bevel=0.006)
    m.box((W + 0.16, D + 0.12, 0.07), "wood:#5A3B28", loc=(0, -0.04, H), base=True, bevel=0.012)
    m.box((W - 0.76, 0.04, H - 0.35), "iron:#1A1816", loc=(0, D / 2 - 0.04, 0), base=True, bevel=0.0)
    m.box((W + 0.1, D + 0.25, 0.05), "stone:#7A746C", loc=(0, -0.1, 0), base=True, bevel=0.008)
    for k in range(3):
        m.cyl(0.05, 0.4, "bark:#4A2E1E", loc=(-0.12 + 0.12 * k, 0.0, 0.1), rot=(0, 90, 20 * k - 20), base=False)
    for k, (x, h) in enumerate(((-0.1, 0.28), (0.05, 0.36), (0.14, 0.24), (-0.02, 0.3))):
        m.lathe([(0, 0), (0.07, 0.0), (0.05, h * 0.5), (0.0, h)], "emit:#FF8A2A:12" if k % 2 else "emit:#FFC24A:14", loc=(x, -0.02, 0.12), segs=10, sharp=None)
    for k in range(3):
        m.lathe([(0, 0), (0.04, 0), (0.05, 0.12), (0.025, 0.2), (0, 0.2)], f"ceramic:{('#3D6E9E', '#E8DCC6', '#B5553F')[k]}", loc=(-0.5 + 0.45 * k, -0.04, H + 0.07), segs=16)
