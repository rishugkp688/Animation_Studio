"""Creatures and companions in the blocky style (static poses; they can be carried or moved as
props, and effects can be attached to them)."""

import math

from . import model


@model("dog", "creature", "Friendly blocky golden dog, sitting, with a red collar", tags=["dog", "pet", "puppy", "companion"],
       grip={"two": [(-0.17, -0.05, 0.25), (0.17, -0.05, 0.25)]}, hold="upright", points={"head": (0, -0.22, 0.55)}, variants={"fur": "#D9A04A"})
def dog(m, fur="#D9A04A"):
    F = f"fabric:{fur}"
    m.box((0.3, 0.42, 0.26), F, loc=(0, 0.06, 0.08), base=True, bevel=0.06, segs=3)
    m.box((0.28, 0.24, 0.3), F, loc=(0, -0.08, 0.2), base=True, bevel=0.06, segs=3, rot=(-20, 0, 0))
    m.box((0.26, 0.24, 0.24), F, loc=(0, -0.16, 0.45), base=True, bevel=0.06, segs=3)
    m.box((0.14, 0.14, 0.1), "fabric:#F2E3C4", loc=(0, -0.31, 0.49), base=True, bevel=0.035, segs=3)
    m.sphere(0.03, "rubber:#1A1412", loc=(0, -0.38, 0.57))
    for sd in (-1, 1):
        m.sphere(0.022, "rubber:#1A1412", loc=(sd * 0.065, -0.28, 0.62))
        m.sphere(0.008, "ceramic:#FFFFFF", loc=(sd * 0.065 + 0.008, -0.298, 0.628))
        m.box((0.07, 0.04, 0.16), "fabric:#8A5B2C", loc=(sd * 0.14, -0.14, 0.52), rot=(0, sd * 20, 0), base=True, bevel=0.02)
        m.box((0.08, 0.09, 0.22), F, loc=(sd * 0.08, -0.17, 0.0), base=True, bevel=0.025)
        m.box((0.1, 0.18, 0.1), F, loc=(sd * 0.12, 0.12, 0.0), base=True, bevel=0.03)
    m.tube([(0, 0.27, 0.15), (0, 0.36, 0.22), (0.04, 0.4, 0.32)], 0.03, F, radii=[0.035, 0.03, 0.02])
    m.cyl(0.13, 0.04, "fabric:#C23B30", loc=(0, -0.14, 0.42), rot=(-20, 0, 0), base=False)
    m.cyl(0.025, 0.008, "metal:#D9AE4A", loc=(0, -0.27, 0.38), rot=(70, 0, 0), base=False)


CAT_RIG = {"kind": "quadruped", "size": 1.0, "parts": {
    "leg_fl": {"at": (0.06, -0.12, 0.2)}, "leg_fr": {"at": (-0.06, -0.12, 0.2)},
    "leg_bl": {"at": (0.06, 0.15, 0.21)}, "leg_br": {"at": (-0.06, 0.15, 0.21)},
    "head": {"at": (0.0, -0.17, 0.31)}, "tail": {"at": (0.0, 0.205, 0.3)}}}


@model("cat", "creature", "Grey tabby cat on all fours: it walks, trots, gallops, sits, lies, grooms and looks about",
       tags=["cat", "pet", "kitten", "animal"], grip={"two": [(-0.11, 0.0, 0.25), (0.11, 0.0, 0.25)]},
       hold="upright", points={"head": (0, -0.28, 0.4), "back": (0, 0.02, 0.34)}, variants={"fur": "#8E8A86", "belly": "#D9D4CC"},
       rig=CAT_RIG)
def cat(m, fur="#8E8A86", belly="#D9D4CC"):
    F, Bl, D = f"fabric:{fur}", f"fabric:{belly}", "fabric:#5E5A56"
    # body: a long rounded block, chest a little deeper, tabby stripes over the back
    m.box((0.19, 0.4, 0.17), F, loc=(0, 0.02, 0.165), base=True, bevel=0.065, segs=3)
    m.box((0.2, 0.16, 0.185), F, loc=(0, -0.12, 0.16), base=True, bevel=0.07, segs=3)
    m.box((0.15, 0.3, 0.02), Bl, loc=(0, -0.01, 0.16), base=True, bevel=0.01)
    for k in range(4):
        m.box((0.11, 0.03, 0.012), D, loc=(0, 0.16 - 0.08 * k, 0.33 + (0.012 if k == 3 else 0)), bevel=0.005)
    for name, part in CAT_RIG["parts"].items():
        if not name.startswith("leg"):
            continue
        x, y, z = part["at"]
        hind = name[4] == "b"
        with m.part(name):
            if hind:
                m.box((0.07, 0.11, 0.1), F, loc=(x, y + 0.01, z - 0.1), base=True, bevel=0.03, segs=2)
            m.box((0.055, 0.06, z - 0.02), F, loc=(x, y + (0.015 if hind else 0.0), 0.02), base=True, bevel=0.022, segs=2)
            m.box((0.064, 0.08, 0.035), Bl, loc=(x, y - 0.008, 0.0), base=True, bevel=0.016, segs=2)
    with m.part("head"):
        m.box((0.18, 0.15, 0.15), F, loc=(0, -0.265, 0.3), base=True, bevel=0.055, segs=3)
        m.box((0.1, 0.05, 0.06), Bl, loc=(0, -0.335, 0.305), base=True, bevel=0.022, segs=2)
        m.box((0.13, 0.015, 0.025), D, loc=(0, -0.29, 0.445), bevel=0.008)
        for sd in (-1, 1):
            m.extrude([(-0.032, 0), (0.032, 0), (0, 0.065)], 0.025, F, loc=(sd * 0.055, -0.255, 0.44), bevel=0.006)
            m.extrude([(-0.018, 0.006), (0.018, 0.006), (0, 0.04)], 0.008, "fabric:#E8A6AE", loc=(sd * 0.055, -0.27, 0.44), bevel=0.003)
            m.sphere(0.022, "emit:#A8E05A:1.2", loc=(sd * 0.045, -0.338, 0.385), scale=(1, 0.5, 1.15))
            m.sphere(0.009, "rubber:#111111", loc=(sd * 0.045, -0.35, 0.385), scale=(0.45, 0.5, 1.5))
            m.sphere(0.004, "ceramic:#FFFFFF", loc=(sd * 0.045 + 0.007, -0.352, 0.395))
            for k in range(2):
                m.tube([(sd * 0.04, -0.36, 0.33 - 0.012 * k), (sd * 0.14, -0.375, 0.34 - 0.035 * k)], 0.002, "ceramic:#F2EEE6", smooth=0)
        m.extrude([(-0.016, 0.012), (0.016, 0.012), (0, -0.01)], 0.01, "plastic:#E89AA6", loc=(0, -0.362, 0.345))
    with m.part("tail"):
        m.tube([(0, 0.205, 0.3), (0, 0.29, 0.33), (0, 0.34, 0.43), (0.015, 0.33, 0.53)], 0.026, F, radii=[0.03, 0.026, 0.022, 0.018])
        m.sphere(0.02, D, loc=(0.015, 0.33, 0.535))


@model("bird", "creature", "Little round songbird", tags=["bird", "robin", "spring", "messenger"], grip={"one": (0, 0, 0.03)}, hold="upright",
       points={"head": (0, -0.04, 0.1)}, variants={"color": "#C2563A"})
def bird(m, color="#C2563A"):
    m.sphere(0.06, "fabric:#6E5A4A", loc=(0, 0.01, 0.06), scale=(0.9, 1.2, 1))
    m.sphere(0.045, f"fabric:{color}", loc=(0, -0.03, 0.055), scale=(0.9, 0.8, 1))
    m.sphere(0.04, "fabric:#6E5A4A", loc=(0, -0.04, 0.11))
    m.lathe([(0, 0), (0.012, 0.0), (0, 0.03)], "plastic:#E8A23A", loc=(0, -0.075, 0.11), rot=(90, 0, 0), segs=8)
    for sd in (-1, 1):
        m.sphere(0.008, "rubber:#111111", loc=(sd * 0.025, -0.07, 0.12))
        m.sphere(0.035, "fabric:#4A3C30", loc=(sd * 0.05, 0.02, 0.06), scale=(0.3, 1.2, 0.7))
    m.box((0.04, 0.07, 0.01), "fabric:#4A3C30", loc=(0, 0.09, 0.07), rot=(25, 0, 0), bevel=0.004)
    for sd in (-1, 1):
        m.tube([(sd * 0.015, 0, 0.01), (sd * 0.015, 0, -0.01)], 0.004, "plastic:#E8A23A", smooth=0)


@model("fish", "creature", "Orange fish", tags=["fish", "sea", "pet", "catch"], grip={"one": (0.05, 0, 0.04)}, hold="upright")
def fish(m):
    m.sphere(0.07, "plastic:#F28C2A", loc=(0, 0, 0.04), scale=(1.6, 0.45, 0.8))
    m.extrude([(0.1, 0.0), (0.18, 0.05), (0.18, -0.05)], 0.012, "plastic:#E2741A", loc=(0, 0, 0.04))
    m.extrude([(-0.02, 0.05), (0.04, 0.05), (0.0, 0.1)], 0.01, "plastic:#E2741A", loc=(0, 0, 0.0))
    for sd in (-1, 1):
        m.sphere(0.012, "ceramic:#FFFFFF", loc=(-0.07, sd * 0.03, 0.055))
        m.sphere(0.006, "rubber:#111111", loc=(-0.075, sd * 0.036, 0.055))


@model("ghost_sheet", "creature", "Floating sheet ghost with hollow eyes", tags=["ghost", "spirit", "haunted", "halloween", "horror"],
       points={"eyes": (0, -0.3, 1.25)})
def ghost_sheet(m):
    prof = [(0, 1.62), (0.18, 1.6), (0.3, 1.5), (0.35, 1.3), (0.36, 1.0), (0.4, 0.7), (0.46, 0.5)]
    m.lathe(prof + [(0.452, 0.5), (0.39, 0.7), (0.35, 1.0), (0.0, 1.0)], "ghost:#DCE8FF", smooth_profile=3, sharp=None)
    for k in range(10):
        a = 2 * math.pi * k / 10
        m.sphere(0.09, "ghost:#DCE8FF", loc=(0.42 * math.cos(a), 0.42 * math.sin(a), 0.5), scale=(1, 1, 0.6))
    for sd in (-1, 1):
        m.sphere(0.06, "rubber:#0A0A10", loc=(sd * 0.11, -0.33, 1.3), scale=(0.8, 0.4, 1.3))
    m.sphere(0.05, "rubber:#0A0A10", loc=(0, -0.345, 1.12), scale=(1, 0.4, 1.2))


@model("robot_buddy", "creature", "Small round robot with a screen face and antenna", tags=["robot", "tech", "companion", "future"], solid=True,
       points={"face": (0, -0.24, 0.85), "antenna": (0, 0, 1.25)}, variants={"color": "#E9ECEE", "accent": "#3C9AD9"})
def robot_buddy(m, color="#E9ECEE", accent="#3C9AD9"):
    C, A = f"carpaint:{color}", f"carpaint:{accent}"
    m.cyl(0.18, 0.12, "rubber:#2A2D35", bevel=0.03)
    m.box((0.42, 0.34, 0.42), C, loc=(0, 0, 0.12), base=True, bevel=0.1, segs=4)
    m.box((0.18, 0.02, 0.12), A, loc=(0, -0.17, 0.3), bevel=0.03)
    m.box((0.5, 0.4, 0.36), C, loc=(0, 0, 0.62), base=True, bevel=0.12, segs=4)
    m.box((0.38, 0.02, 0.24), "screen:#0B1A2A:1", loc=(0, -0.2, 0.8), bevel=0.05)
    for sd in (-1, 1):
        m.box((0.07, 0.006, 0.09), f"emit:{accent}:5", loc=(sd * 0.08, -0.213, 0.82), bevel=0.02)
        m.sphere(0.06, A, loc=(sd * 0.27, 0, 0.8))
        m.tube([(sd * 0.22, 0, 0.42), (sd * 0.3, -0.04, 0.28), (sd * 0.28, -0.1, 0.18)], 0.035, C)
        m.sphere(0.05, A, loc=(sd * 0.28, -0.1, 0.16))
    m.box((0.12, 0.006, 0.02), f"emit:{accent}:4", loc=(0, -0.213, 0.72), bevel=0.008)
    m.tube([(0, 0, 0.98), (0, 0, 1.18)], 0.012, "metal:#8E949A", smooth=0)
    m.sphere(0.04, "emit:#E8435A:6", loc=(0, 0, 1.21))


@model("dragon", "creature", "Blocky green dragon, sitting tall with wings half open", tags=["dragon", "fantasy", "monster", "beast"], solid=True,
       points={"mouth": (0, -1.05, 2.25), "eyes": (0, -0.85, 2.45)}, variants={"scales": "#3F8A4A", "belly": "#E8C26A"})
def dragon(m, scales="#3F8A4A", belly="#E8C26A"):
    S, Bl = f"fabric:{scales}", f"fabric:{belly}"
    m.box((1.0, 1.4, 0.9), S, loc=(0, 0.2, 0.2), base=True, bevel=0.25, segs=3)
    m.box((0.8, 0.7, 1.1), S, loc=(0, -0.25, 0.8), base=True, bevel=0.22, segs=3, rot=(-15, 0, 0))
    m.box((0.5, 0.1, 0.9), Bl, loc=(0, -0.62, 0.85), base=True, bevel=0.05, rot=(-15, 0, 0))
    m.box((0.45, 0.45, 0.5), S, loc=(0, -0.55, 1.75), base=True, bevel=0.12, segs=3, rot=(-25, 0, 0))
    m.box((0.6, 0.65, 0.42), S, loc=(0, -0.75, 2.1), base=True, bevel=0.12, segs=3)
    m.box((0.4, 0.35, 0.22), S, loc=(0, -1.0, 2.1), base=True, bevel=0.08, segs=3)
    for sd in (-1, 1):
        m.sphere(0.07, "emit:#FFD23A:4", loc=(sd * 0.2, -1.05, 2.4), scale=(1, 0.5, 0.8))
        m.sphere(0.03, "rubber:#111111", loc=(sd * 0.2, -1.09, 2.4), scale=(0.5, 0.5, 1.4))
        m.tube([(sd * 0.18, -0.6, 2.5), (sd * 0.25, -0.45, 2.7), (sd * 0.3, -0.3, 2.8)], 0.06, "ceramic:#EFE6D0", radii=[0.07, 0.05, 0.01])
        m.box((0.3, 0.4, 0.5), S, loc=(sd * 0.42, -0.35, 0.0), base=True, bevel=0.1, segs=3)
        for k in range(3):
            m.lathe([(0, 0), (0.035, 0), (0, 0.08)], "ceramic:#EFE6D0", loc=(sd * 0.42 + (k - 1) * 0.09, -0.56, 0.02), rot=(90, 0, 0), segs=8)
        m.tube([(sd * 0.35, -0.5, 1.4), (sd * 0.42, -0.75, 1.0), (sd * 0.3, -0.85, 0.8)], 0.1, S, radii=[0.13, 0.1, 0.08])
        # wing: bones and membrane panels
        root = (sd * 0.4, 0.1, 1.5)
        tips = [(sd * 1.6, 0.4, 2.6), (sd * 1.9, 0.55, 1.8), (sd * 1.5, 0.6, 1.1)]
        m.tube([root, tips[0]], 0.05, S, smooth=0)
        for tp in tips[1:]:
            m.tube([tips[0], tp], 0.03, S, smooth=0)
        for a, b in zip([root] * 2, zip(tips, tips[1:])):
            p0, (p1, p2) = a, b
            import bmesh
            bm = bmesh.new()
            vs = [bm.verts.new(p) for p in (p0, p1, p2)]
            bm.faces.new(vs)
            m.add(bm, "fabric:#7A3A4A", sharp=None)
    m.tube([(0, 0.85, 0.3), (0.3, 1.4, 0.2), (0.8, 1.5, 0.15), (1.1, 1.2, 0.2)], 0.15, S, radii=[0.3, 0.2, 0.12, 0.05])
    for k in range(5):
        m.lathe([(0, 0), (0.1, 0), (0, 0.18)], S, loc=(0, 0.3 - 0.25 * k, 1.15 + 0.12 * k), rot=(-20, 0, 0), segs=4, sharp=20)
