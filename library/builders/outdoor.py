"""Streets, gardens, graveyards, parks and the countryside."""

import math

from . import model
from .mk import arch_top


@model("gravestone", "outdoor", "Weathered arched headstone with a carved cross and flowers at its foot",
       tags=["grave", "tombstone", "cemetery", "death", "memorial"], solid=True, points={"face": (0, -0.08, 0.6), "flowers": (0, -0.25, 0.1)},
       variants={"flowers": True})
def gravestone(m, flowers=True):
    m.extrude(arch_top(0.62, 0.95), 0.14, "concrete:#8C8A86", loc=(0, 0, 0.08), bevel=0.02)
    m.box((0.78, 0.3, 0.1), "stone:#7A7874", loc=(0, 0, 0), base=True, bevel=0.015)
    m.box((0.05, 0.012, 0.3), "stone:#5E5C58", loc=(0, -0.072, 0.68), bevel=0.004)
    m.box((0.2, 0.012, 0.05), "stone:#5E5C58", loc=(0, -0.072, 0.74), bevel=0.004)
    for k in range(3):
        m.box((0.3 - 0.08 * k, 0.012, 0.022), "stone:#5E5C58", loc=(0, -0.072, 0.44 - 0.06 * k), bevel=0.003)
    m.blob(0.12, "leaf:#5E7F3A", loc=(0.25, 0.04, 0.12), scale=(1, 0.8, 0.7), seed=2)
    if flowers:
        for k, c in enumerate(("#E8435A", "#F2EEE6", "#F2C94C", "#E8435A", "#F2EEE6")):
            a = -0.6 + 0.3 * k
            m.tube([(0, -0.22, 0.1), (0.12 * math.sin(a), -0.25, 0.22)], 0.004, "leaf:#4E8B3A", smooth=0)
            m.sphere(0.025, f"plastic:{c}", loc=(0.12 * math.sin(a), -0.25, 0.23))


@model("cross_grave", "outdoor", "Old iron cross grave marker", tags=["grave", "cross", "cemetery", "horror"], solid=True)
def cross_grave(m):
    m.box((0.08, 0.06, 1.1), "iron:#2A2622", loc=(0, 0, 0), base=True, bevel=0.01)
    m.box((0.55, 0.06, 0.08), "iron:#2A2622", loc=(0, 0, 0.78), bevel=0.01)
    m.torus(0.13, 0.015, "iron:#2A2622", loc=(0, 0, 0.82), rot=(90, 0, 0))
    m.blob(0.25, "grass:#4E6B3A", loc=(0, -0.1, 0.0), scale=(1.4, 1.8, 0.25), seed=5)


@model("mailbox", "outdoor", "Rural mailbox on a post with its flag up", tags=["mailbox", "letter", "post", "mail"], solid=True,
       points={"slot": (0, -0.28, 1.12), "flag": (0.16, 0, 1.2)})
def mailbox(m):
    m.box((0.1, 0.1, 1.0), "wood:#6E4730", loc=(0, 0, 0), base=True, bevel=0.008)
    m.box((0.24, 0.5, 0.17), "metal:#3C6E9E", loc=(0, 0, 1.0), base=True, bevel=0.01)
    m.cyl(0.12, 0.5, "metal:#3C6E9E", loc=(0, 0, 1.17), rot=(90, 0, 0), base=False)
    m.box((0.23, 0.01, 0.26), "metal:#2F5A85", loc=(0, -0.252, 1.12), bevel=0.004)
    m.box((0.012, 0.012, 0.24), "metal:#C23B30", loc=(0.125, 0.05, 1.1), base=True, bevel=0.002)
    m.box((0.012, 0.1, 0.07), "metal:#C23B30", loc=(0.125, 0.1, 1.3), bevel=0.002)


@model("park_bench", "outdoor", "Park bench with iron ends and wooden slats", tags=["bench", "park", "seat", "wait"], solid=True,
       seats=[(-0.45, -0.02, 0.46, 0, "chair"), (0.45, -0.02, 0.46, 0, "chair")],
       collide=[(0, 0.0, 0.225, 1.62, 0.46, 0.45), (0, 0.24, 0.74, 1.8, 0.08, 0.5)])
def park_bench(m):
    for sx in (-1, 1):
        x = sx * 0.78
        m.tube([(x, -0.25, 0.0), (x, -0.2, 0.42), (x, 0.18, 0.44), (x, 0.24, 0.9)], 0.025, "iron:#1F2226", smooth=3)
        m.tube([(x, 0.2, 0.0), (x, 0.15, 0.42)], 0.025, "iron:#1F2226", smooth=0)
        m.tube([(x, -0.2, 0.6), (x, -0.25, 0.62), (x, 0.0, 0.62), (x, 0.15, 0.6)], 0.02, "iron:#1F2226")
    for k in range(4):
        m.box((1.8, 0.09, 0.035), "wood:#9A6A3E", loc=(0, -0.18 + 0.11 * k, 0.44), bevel=0.008)
    for k in range(3):
        m.box((1.8, 0.035, 0.09), "wood:#9A6A3E", loc=(0, 0.2 + 0.02 * k, 0.56 + 0.12 * k), rot=(-15, 0, 0), bevel=0.008)


@model("street_sign", "outdoor", "Street name sign on a pole", tags=["sign", "street", "road"], solid=True, points={"sign": (0, 0, 2.3)},
       variants={"color": "#2E6B3E"})
def street_sign(m, color="#2E6B3E"):
    m.cyl(0.04, 2.5, "metal:#8E949A")
    for k, rot in enumerate((0, 90)):
        m.box((0.7, 0.02, 0.16), f"paint:{color}", loc=(0.3 if k == 0 else 0, 0 if k == 0 else 0.3, 2.3 + 0.18 * k), rot=(0, 0, rot), bevel=0.01)
        m.box((0.66, 0.024, 0.012), "paint:#F2EEE6", loc=(0.3 if k == 0 else 0, 0 if k == 0 else 0.3, 2.37 + 0.18 * k), rot=(0, 0, rot), bevel=0)


@model("campfire", "outdoor", "Ring of stones round a crackling campfire", tags=["campfire", "fire", "camping", "night", "warm"],
       points={"fire": (0, 0, 0.25)})
def campfire(m):
    for k in range(10):
        a = 2 * math.pi * k / 10
        m.blob(0.09, "rock:#6E6A64", loc=(0.36 * math.cos(a), 0.36 * math.sin(a), 0.04), scale=(1.2, 1, 0.7), seed=k, sharp=40, subdiv=2, noise=0.25)
    for k in range(5):
        a = 2 * math.pi * k / 5
        m.tube([(0.26 * math.cos(a), 0.26 * math.sin(a), 0.03), (0.02 * math.cos(a), 0.02 * math.sin(a), 0.3)], 0.035, "bark:#4A2E1E", smooth=0)
    for k, (x, y, h, c) in enumerate(((0, 0, 0.55, "#FFC24A"), (0.06, 0.03, 0.4, "#FF8A2A"), (-0.07, 0.02, 0.38, "#FF8A2A"), (0.0, -0.06, 0.32, "#FFE08A"))):
        m.lathe([(0, 0), (0.09, 0.02), (0.07, h * 0.45), (0.02, h * 0.85), (0.0, h)], f"emit:{c}:14", loc=(x, y, 0.04), segs=12, sharp=None, smooth_profile=2)
    m.cyl(0.2, 0.02, "emit:#FF6A1A:4", loc=(0, 0, 0.02))


@model("tent", "outdoor", "Two-person camping tent", tags=["tent", "camping", "forest"], solid=True, points={"door": (0, -1.0, 0.5)},
       variants={"color": "#D9733A"})
def tent(m, color="#D9733A"):
    W, L, H = 1.6, 2.0, 1.25
    m.extrude([(-W / 2, 0), (W / 2, 0), (0, H)], L, f"fabric:{color}", loc=(0, 0, 0), bevel=0.01)
    m.extrude([(-0.35, 0.0), (0.35, 0.0), (0, 0.85)], 0.01, "fabric:#3A2418", loc=(0, -L / 2 - 0.005, 0.0))
    m.tube([(0, -L / 2 - 0.05, 0), (0, -L / 2 - 0.05, H + 0.15)], 0.012, "metal:#8E949A", smooth=0)
    for sx in (-1, 1):
        m.tube([(0, -L / 2 - 0.05, H + 0.1), (sx * 1.1, -L / 2 - 0.5, 0)], 0.004, "fabric:#E9E1D2", smooth=0)


@model("well", "outdoor", "Stone wishing well with a little roof, crank and bucket", tags=["well", "wish", "village", "water"], solid=True,
       points={"water": (0, 0, 0.3), "rim": (0, -0.6, 0.8), "bucket": (0, 0, 1.3)})
def well(m):
    m.lathe([(0.56, 0), (0.62, 0.0), (0.62, 0.72), (0.66, 0.76), (0.66, 0.82), (0.5, 0.82), (0.5, 0.76), (0.54, 0.72), (0.54, 0.0)], "stone:#8A847A", segs=32)
    m.cyl(0.54, 0.02, "water:#1E3A52", loc=(0, 0, 0.45))
    for sx in (-1, 1):
        m.box((0.1, 0.1, 1.55), "wood:#6E4730", loc=(sx * 0.6, 0, 0.6), base=True, bevel=0.01)
    m.cyl(0.05, 1.3, "wood:#8A5B3C", loc=(0, 0, 1.55), rot=(0, 90, 0), base=False)
    m.tube([(0.65, 0, 1.55), (0.75, 0, 1.55), (0.75, -0.18, 1.55), (0.85, -0.18, 1.55)], 0.015, "iron:#2A2622", smooth=0)
    m.tube([(0, 0, 1.5), (0, 0, 1.2)], 0.008, "fabric:#C9B48A", smooth=0)
    m.lathe([(0, 0), (0.08, 0), (0.1, 0.14), (0.094, 0.14), (0.074, 0.01), (0, 0.01)], "wood:#8A5B3C", loc=(0, 0, 1.06), segs=20)
    m.extrude([(-0.95, 0), (0.95, 0), (0, 0.55)], 1.0, "shingle:#7A3A2E", loc=(0, 0, 2.08), rot=(0, 0, 90), bevel=0.01)
    m.box((0.1, 1.0, 0.1), "wood:#5A3B28", loc=(0, 0, 2.1), bevel=0.01)


@model("lamp_post", "outdoor", "Victorian street lamp, lit", tags=["lamp", "street", "night", "light"], solid=True, points={"light": (0, 0, 3.05)})
def lamp_post(m):
    m.lathe([(0, 0), (0.18, 0), (0.18, 0.08), (0.1, 0.2), (0.06, 0.5), (0.05, 2.8), (0.08, 2.85), (0, 2.85)], "iron:#1F2226", segs=20)
    m.lathe([(0, 2.85), (0.14, 2.88), (0.16, 2.92), (0.12, 3.2), (0.2, 3.22), (0.0, 3.36)], "iron:#1F2226", segs=8, sharp=30)
    m.lathe([(0, 2.92), (0.13, 2.93), (0.11, 3.18), (0, 3.18)], "emit:#FFC37A:10", segs=8, sharp=30)
    m.sphere(0.03, "iron:#1F2226", loc=(0, 0, 3.4))


@model("fire_hydrant", "outdoor", "Red fire hydrant", tags=["hydrant", "street", "city"], solid=True)
def fire_hydrant(m):
    m.lathe([(0, 0), (0.15, 0), (0.15, 0.06), (0.11, 0.08), (0.11, 0.5), (0.13, 0.52), (0.13, 0.56), (0.08, 0.66), (0.03, 0.7), (0, 0.7)], "paint:#C23B30", segs=24)
    for a in (0, 180):
        m.cyl(0.05, 0.12, "paint:#C23B30", loc=(0, 0, 0.4), rot=(0, 90, a), base=False)
    m.cyl(0.06, 0.08, "paint:#C23B30", loc=(0, -0.1, 0.35), rot=(90, 0, 0), base=False)
    m.cyl(0.02, 0.06, "metal:#C9A24A", loc=(0, 0, 0.7))


@model("trash_can", "outdoor", "Dented metal trash can with a lid", tags=["trash", "bin", "alley", "street"], solid=True, points={"top": (0, 0, 0.8)})
def trash_can(m):
    m.lathe([(0, 0), (0.24, 0), (0.27, 0.72), (0.0, 0.72)], "metal:#8E949A", segs=28)
    for z in (0.15, 0.4, 0.62):
        m.torus(0.245 + 0.04 * z, 0.01, "metal:#7E878C", loc=(0, 0, z))
    m.lathe([(0, 0.82), (0.1, 0.8), (0.28, 0.74), (0.29, 0.72), (0, 0.73)], "metal:#9AA3A8", segs=28)
    m.tube([(-0.05, 0, 0.81), (0, 0, 0.85), (0.05, 0, 0.81)], 0.01, "metal:#555555")


@model("signpost", "outdoor", "Wooden fingerpost with three arrows", tags=["signpost", "direction", "crossroads", "village"], solid=True,
       points={"top": (0, 0, 2.0)})
def signpost(m):
    m.box((0.1, 0.1, 2.1), "wood:#6E4730", loc=(0, 0, 0), base=True, bevel=0.01)
    for k, (z, yaw) in enumerate(((1.85, 20), (1.6, 160), (1.35, -60))):
        a = math.radians(yaw)
        m.extrude([(0, -0.07), (0.55, -0.07), (0.65, 0), (0.55, 0.07), (0, 0.07)], 0.03, "wood:#C99A62", loc=(0.03 * math.cos(a), 0.03 * math.sin(a), z), rot=(0, 0, yaw), bevel=0.006)


@model("wheelbarrow", "outdoor", "Garden wheelbarrow", tags=["wheelbarrow", "garden", "farm"], solid=True, grip={"two": [(-0.25, 0.72, 0.55), (0.25, 0.72, 0.55)]},
       hold="upright")
def wheelbarrow(m):
    m.lathe([(0, 0), (0.3, 0), (0.3, 0.04), (0, 0.04)], "rubber:#1C1917", loc=(0, -0.55, 0.2), rot=(0, 90, 0), segs=28)
    m.extrude([(-0.35, 0.25), (0.35, 0.25), (0.42, 0.6), (-0.42, 0.6)], 0.8, "metal:#3F8A5A", rot=(0, 0, 90), loc=(0, -0.1, 0.0), bevel=0.02)
    for sx in (-1, 1):
        m.tube([(sx * 0.18, -0.55, 0.2), (sx * 0.22, 0.2, 0.4), (sx * 0.25, 0.75, 0.55)], 0.02, "wood:#8A5B3C", smooth=0)
        m.tube([(sx * 0.2, 0.2, 0.4), (sx * 0.2, 0.25, 0.0)], 0.018, "metal:#555555", smooth=0)


@model("fence_section", "outdoor", "White picket fence section, 2 m", tags=["fence", "garden", "house"], solid=True)
def fence_section(m):
    for k in range(9):
        x = -0.9 + 0.225 * k
        m.extrude([(-0.04, 0), (0.04, 0), (0.04, 0.85), (0, 0.92), (-0.04, 0.85)], 0.025, "paint:#F2EEE6", loc=(x, 0, 0), bevel=0.004)
    for z in (0.22, 0.65):
        m.box((2.0, 0.03, 0.07), "paint:#E6E1D6", loc=(0, 0.025, z), bevel=0.005)


@model("rowboat", "vehicle", "Wooden rowboat with oars", tags=["boat", "rowboat", "sea", "lake", "fishing"], solid=True,
       seats=[(0, 0.05, 0.3, 0, "chair")])
def rowboat(m):
    L, W = 2.6, 1.0
    # hull: a lathe squashed along x
    m.lathe([(0, 0.0), (0.35, 0.02), (0.48, 0.2), (0.5, 0.42), (0.46, 0.42), (0.44, 0.22), (0.32, 0.07), (0, 0.06)], "planks:#8A5B3C",
            scale=(L / 1.0, W / 1.0, 1.0), rot=(0, 0, 90), segs=40)
    m.lathe([(0.49, 0.41), (0.52, 0.43), (0.52, 0.46), (0.47, 0.44)], "wood:#5A3B28", scale=(L, W, 1.0), rot=(0, 0, 90), segs=40)
    for y in (-0.5, 0.05, 0.6):
        m.box((W * 0.86 * (1 - (y / 1.4) ** 2), 0.18, 0.04), "wood:#A8743F", loc=(0, y, 0.28), bevel=0.006)
    for sx in (-1, 1):
        m.tube([(sx * 0.48, 0.05, 0.45), (sx * 0.9, -0.6, 0.15)], 0.02, "wood:#C99A62", smooth=0)
        m.box((0.12, 0.35, 0.02), "wood:#C99A62", loc=(sx * 0.95, -0.72, 0.13), rot=(0, 0, sx * 35), bevel=0.006)


@model("bicycle", "vehicle", "Red city bicycle with a front basket", tags=["bicycle", "bike", "ride", "street"], solid=True,
       points={"saddle": (0, -0.17, 0.9), "crank": (0, -0.05, 0.32), "bar_r": (0.25, 0.4, 0.92), "bar_l": (-0.25, 0.4, 0.92),
               "basket": (0, 0.62, 0.7), "wheel_f": (0, 0.52, 0.0), "wheel_r": (0, -0.52, 0.0)},
       spin={"spin_f": {"at": (0, 0.52, 0.33), "axis": "x", "r": 0.33},
             "spin_r": {"at": (0, -0.52, 0.33), "axis": "x", "r": 0.33, "lock": True}})
def bicycle(m):
    R = 0.33
    for y, part in ((-0.52, "spin_r"), (0.52, "spin_f")):
        with m.part(part):
            m.torus(R, 0.022, "rubber:#1C1917", loc=(0, y, R), rot=(0, 90, 0), segs=40)
            m.torus(R - 0.03, 0.008, "metal:#B9BEC4", loc=(0, y, R), rot=(0, 90, 0), segs=40)
            # thick, few spokes and a coloured valve: a turning wheel must read at phone size
            for k in range(6):
                a = math.pi * k / 3
                m.tube([(0, y, R), (0, y + (R - 0.03) * math.cos(a), R + (R - 0.03) * math.sin(a))], 0.007, "metal:#B9BEC4", smooth=0)
            m.box((0.05, 0.05, 0.05), "carpaint:#E8C547", loc=(0, y, R + R - 0.035), bevel=0.01)
    F = "carpaint:#C23B30"
    m.tube([(0, 0.52, R), (0, 0.42, 0.85)], 0.018, F, smooth=0)
    m.tube([(0, 0.42, 0.8), (0, -0.12, 0.72)], 0.02, F, smooth=0)
    m.tube([(0, 0.4, 0.7), (0, -0.05, 0.32)], 0.022, F, smooth=0)
    m.tube([(0, -0.05, 0.32), (0, -0.15, 0.8)], 0.02, F, smooth=0)
    m.tube([(0, -0.05, 0.32), (0, -0.52, R)], 0.014, F, smooth=0)
    m.tube([(0, -0.13, 0.74), (0, -0.52, R)], 0.012, F, smooth=0)
    m.box((0.12, 0.24, 0.05), "rubber:#2A2018", loc=(0, -0.17, 0.85), bevel=0.02)
    m.tube([(-0.25, 0.4, 0.92), (-0.1, 0.42, 0.88), (0.1, 0.42, 0.88), (0.25, 0.4, 0.92)], 0.012, "metal:#B9BEC4")
    m.box((0.3, 0.22, 0.18), "wood:#C99A62", loc=(0, 0.62, 0.66), base=True, bevel=0.02)
    m.cyl(0.06, 0.02, "metal:#B9BEC4", loc=(0, -0.05, 0.32), rot=(0, 90, 0), base=False)


@model("garbage_truck", "vehicle", "Green garbage truck with a cab, a compactor body and an open rear hopper",
       tags=["truck", "garbage", "rubbish", "bin", "street", "drive"], solid=True,
       points={"hopper": (0, 2.72, 1.0), "rear": (0, 3.6, 0.0), "cab": (0, -2.4, 2.0), "lip": (0, 3.05, 1.25)},
       collide=[(0, -2.3, 1.45, 2.3, 1.6, 2.9), (0, 0.45, 1.75, 2.3, 3.7, 2.3), (0, 2.7, 0.85, 2.3, 0.8, 1.1)],
       variants={"color": "#3E8A4F"},
       spin={f"spin_{i}{'rl'[j]}": {"at": (sx * 1.0, y, 0.52), "axis": "x", "r": 0.52}
             for i, y in enumerate((-2.2, 1.0, 2.2)) for j, sx in enumerate((-1, 1))})
def garbage_truck(m, color="#3E8A4F"):
    G = f"carpaint:{color}"
    W = "carpaint:#F2EEE6"
    D = "metal:#3A3D40"
    # chassis and wheels
    m.box((2.0, 6.0, 0.35), D, loc=(0, 0.1, 0.45), base=True, bevel=0.04)
    for i, y in enumerate((-2.2, 1.0, 2.2)):
        for j, sx in enumerate((-1, 1)):
            with m.part(f"spin_{i}{'rl'[j]}"):
                m.cyl(0.52, 0.36, "rubber:#1C1917", loc=(sx * 1.0, y, 0.52), rot=(0, 90, 0), base=False, bevel=0.06)
                m.cyl(0.26, 0.37, "metal:#B9BEC4", loc=(sx * 1.01, y, 0.52), rot=(0, 90, 0), base=False, bevel=0.03)
                for k in range(5):     # wheel nuts: they show the turn
                    a = 2 * math.pi * k / 5
                    m.cyl(0.035, 0.03, "metal:#5A5E62", loc=(sx * 1.19, y + 0.14 * math.cos(a), 0.52 + 0.14 * math.sin(a)), rot=(0, 90, 0), base=False)
    # cab (front faces -Y): body, windscreen, side windows, grille, lights, bumper
    m.box((2.3, 1.6, 2.1), W, loc=(0, -2.3, 0.6), base=True, bevel=0.18, segs=3)
    m.box((2.32, 1.62, 0.5), G, loc=(0, -2.3, 0.6), base=True, bevel=0.12, segs=3)
    m.box((2.0, 0.06, 0.9), "glass:#2A3A4A", loc=(0, -3.11, 1.65), base=True, bevel=0.03)
    for sx in (-1, 1):
        m.box((0.06, 1.0, 0.75), "glass:#2A3A4A", loc=(sx * 1.16, -2.4, 1.72), base=True, bevel=0.02)
        m.sphere(0.13, "emit:#FFF2D0:4", loc=(sx * 0.8, -3.12, 0.95), scale=(1, 0.4, 1))
        m.box((0.06, 0.28, 0.2), "metal:#2A2A2A", loc=(sx * 1.25, -2.9, 1.9), bevel=0.02)
    m.box((1.2, 0.06, 0.4), "metal:#2A2A2A", loc=(0, -3.12, 0.9), base=True, bevel=0.03)
    m.box((2.4, 0.2, 0.22), D, loc=(0, -3.15, 0.45), base=True, bevel=0.05)
    m.box((0.5, 0.3, 0.12), "emit:#FFB030:3", loc=(0, -2.3, 2.7), base=True, bevel=0.04)
    # compactor body with a white stripe
    m.box((2.3, 3.7, 2.3), G, loc=(0, 0.45, 0.8), base=True, bevel=0.14, segs=3)
    m.box((2.34, 3.5, 0.28), W, loc=(0, 0.45, 1.75), base=True, bevel=0.03)
    for y in (-0.8, 0.0, 0.8, 1.6):
        m.box((2.36, 0.08, 2.0), G, loc=(0, y, 0.95), base=True, bevel=0.02)
    # rear hopper: side walls, a low back sill so what lands inside still shows, a lifting frame
    m.box((2.3, 0.8, 0.25), D, loc=(0, 2.7, 0.75), base=True, bevel=0.03)
    for sx in (-1, 1):
        m.box((0.12, 0.8, 1.2), G, loc=(sx * 1.09, 2.7, 0.75), base=True, bevel=0.03)
        m.box((0.1, 0.1, 2.3), "metal:#B9BEC4", loc=(sx * 1.0, 3.15, 0.8), base=True, bevel=0.02)
        m.sphere(0.09, "emit:#FF3030:2", loc=(sx * 0.95, 3.22, 0.95), scale=(1, 0.4, 1))
    m.box((2.3, 0.12, 0.5), G, loc=(0, 3.05, 0.75), base=True, bevel=0.03)
    m.box((2.2, 0.1, 0.1), "metal:#B9BEC4", loc=(0, 3.15, 3.05), base=True, bevel=0.02)
    m.box((2.0, 0.3, 0.06), D, loc=(0, 3.35, 0.45), base=True, bevel=0.02)


@model("car", "vehicle", "Rounded little hatchback car", tags=["car", "drive", "road", "street"], solid=True, variants={"color": "#3C7AC9"},
       spin={f"spin_{'fr'[i]}{'rl'[j]}": {"at": (sx * 0.78, y, 0.32), "axis": "x", "r": 0.32}
             for i, y in enumerate((-1.15, 1.15)) for j, sx in enumerate((-1, 1))})
def car(m, color="#3C7AC9"):
    C = f"carpaint:{color}"
    m.box((1.7, 3.6, 0.55), C, loc=(0, 0, 0.28), base=True, bevel=0.18, segs=4)
    m.box((1.5, 2.0, 0.6), C, loc=(0, 0.25, 0.75), base=True, bevel=0.2, segs=4)
    m.box((1.52, 1.7, 0.42), "glass:#2A3A4A", loc=(0, 0.25, 0.86), base=True, bevel=0.14, segs=3)
    m.box((1.44, 0.04, 0.4), "glass:#2A3A4A", loc=(0, -0.78, 0.86), rot=(-35, 0, 0), base=True, bevel=0.02)
    for j, sx in enumerate((-1, 1)):
        for i, y in enumerate((-1.15, 1.15)):
            with m.part(f"spin_{'fr'[i]}{'rl'[j]}"):
                m.cyl(0.32, 0.24, "rubber:#1C1917", loc=(sx * 0.78, y, 0.32), rot=(0, 90, 0), base=False, bevel=0.05)
                m.cyl(0.18, 0.25, "metal:#B9BEC4", loc=(sx * 0.79, y, 0.32), rot=(0, 90, 0), base=False, bevel=0.03)
                m.box((0.03, 0.26, 0.05), "metal:#5A5E62", loc=(sx * 0.92, y, 0.32), bevel=0.01)
        m.sphere(0.1, "emit:#FFF2D0:4", loc=(sx * 0.6, -1.78, 0.6), scale=(1, 0.4, 0.8))
        m.sphere(0.08, "emit:#FF3030:2", loc=(sx * 0.65, 1.79, 0.62), scale=(1, 0.4, 0.8))
    m.box((1.2, 0.08, 0.2), "metal:#2A2A2A", loc=(0, -1.8, 0.35), bevel=0.04)


@model("tree_oak", "nature", "Broad oak tree with a lumpy crown", tags=["tree", "oak", "park", "forest"], solid=True, points={"crown": (0, 0, 3.6)})
def tree_oak(m):
    m.lathe([(0, 0), (0.32, 0), (0.24, 0.3), (0.2, 1.6), (0.16, 2.4), (0, 2.4)], "bark:#5A3B28", segs=14, sharp=None)
    for k, (dx, dz) in enumerate(((-0.6, 2.2), (0.7, 2.4), (0.1, 2.6))):
        m.tube([(0, 0, 1.6), (dx * 0.6, 0, dz - 0.2), (dx, 0.1 * k, dz)], 0.08, "bark:#5A3B28", radii=[0.12, 0.08, 0.05])
    for k, (x, y, z, r) in enumerate(((0, 0, 3.4, 1.3), (-0.9, 0.2, 3.0, 0.9), (0.9, -0.2, 3.1, 0.95), (0.3, 0.6, 3.9, 0.85), (-0.3, -0.6, 3.8, 0.8))):
        m.blob(r, "leaf:#4E8B3A" if k % 2 else "leaf:#5C9E3E", loc=(x, y, z), scale=(1, 1, 0.85), seed=k * 3, noise=0.22, freq=3.0)


@model("pine_tree", "nature", "Tall pine tree", tags=["tree", "pine", "forest", "winter"], solid=True)
def pine_tree(m):
    m.cyl(0.14, 1.0, "bark:#4A2E1E", segs=10)
    for k in range(5):
        z = 0.7 + k * 0.62
        r = 1.15 - k * 0.2
        m.lathe([(0, z - 0.1), (r, z), (r * 0.7, z + 0.1), (0.0, z + 1.0)], "leaf:#2F5E3A" if k % 2 else "leaf:#3B6E44", segs=9, sharp=60)


@model("rock_large", "nature", "Big mossy boulder", tags=["rock", "boulder", "stone"], solid=True)
def rock_large(m):
    m.blob(0.7, "rock:#77736C", loc=(0, 0, 0.35), scale=(1.3, 1, 0.75), noise=0.35, seed=7, subdiv=2, sharp=45)
    m.blob(0.45, "grass:#5E7F3A", loc=(0.1, 0.15, 0.75), scale=(1.3, 1.1, 0.25), noise=0.2, seed=8)


@model("bush_round", "nature", "Round garden bush with flowers", tags=["bush", "garden", "hedge"], solid=True)
def bush_round(m):
    m.blob(0.55, "leaf:#3F7A33", loc=(0, 0, 0.45), scale=(1.2, 1, 0.85), noise=0.3, seed=3, freq=3.2)
    for k in range(9):
        a = 2.4 * k
        z = 0.3 + 0.07 * (k % 4)
        m.sphere(0.04, "plastic:#F28CB1" if k % 2 else "plastic:#FFFFFF", loc=(0.6 * math.cos(a), 0.5 * math.sin(a), z + 0.2))


@model("flower_bed", "nature", "Low bed of mixed flowers", tags=["flowers", "garden", "spring"])
def flower_bed(m):
    m.box((1.2, 0.5, 0.12), "wood:#6E4730", loc=(0, 0, 0), base=True, bevel=0.01)
    m.box((1.12, 0.42, 0.04), "sand:#4A3424", loc=(0, 0, 0.1), base=True, bevel=0.0)
    cols = ["#E8435A", "#F2C94C", "#F28CB1", "#9A6FD9", "#FFFFFF"]
    for k in range(24):
        x = -0.5 + (k % 8) * 0.14 + 0.03 * ((k * 7) % 3)
        y = -0.14 + (k // 8) * 0.14
        h = 0.18 + 0.1 * ((k * 13) % 5) / 5
        m.tube([(x, y, 0.13), (x, y, 0.13 + h)], 0.004, "leaf:#4E8B3A", smooth=0)
        m.sphere(0.03, f"plastic:{cols[(k * 3) % 5]}", loc=(x, y, 0.13 + h), scale=(1, 1, 0.6))


@model("city_bus", "vehicle", "Yellow city bus with long windows, a door and big wheels",
       tags=["bus", "city", "street", "road", "drive", "transport"], solid=True,
       points={"front": (0, -4.6, 1.5), "rear": (0, 4.6, 1.5), "door": (-1.3, -3.0, 1.0)},
       collide=[(0, 0, 1.6, 2.6, 9.2, 3.2)],
       variants={"color": "#E8B43A"},
       spin={f"spin_{i}{'rl'[j]}": {"at": (sx * 1.15, y, 0.55), "axis": "x", "r": 0.55}
             for i, y in enumerate((-3.0, 3.0)) for j, sx in enumerate((-1, 1))})
def city_bus(m, color="#E8B43A"):
    C = f"carpaint:{color}"
    for i, y in enumerate((-3.0, 3.0)):
        for j, sx in enumerate((-1, 1)):
            with m.part(f"spin_{i}{'rl'[j]}"):
                m.cyl(0.55, 0.38, "rubber:#1C1917", loc=(sx * 1.15, y, 0.55), rot=(0, 90, 0), base=False, bevel=0.06)
                m.cyl(0.28, 0.39, "metal:#B9BEC4", loc=(sx * 1.16, y, 0.55), rot=(0, 90, 0), base=False, bevel=0.03)
                for k in range(6):
                    a = 2 * math.pi * k / 6
                    m.cyl(0.035, 0.03, "metal:#5A5E62", loc=(sx * 1.35, y + 0.15 * math.cos(a), 0.55 + 0.15 * math.sin(a)), rot=(0, 90, 0), base=False)
    m.box((2.6, 9.2, 2.75), C, loc=(0, 0, 0.45), base=True, bevel=0.22, segs=3)
    m.box((2.62, 9.22, 0.35), "carpaint:#2E3236", loc=(0, 0, 0.45), base=True, bevel=0.12, segs=2)
    m.box((2.62, 9.22, 0.12), "carpaint:#FFFFFF", loc=(0, 0, 1.38), base=True, bevel=0.03)
    # windows down both sides, a windscreen, a rear window, a door on the kerb side (-X)
    for sx in (-1, 1):
        for k in range(6):
            y = -3.1 + k * 1.32
            if sx < 0 and k == 0:
                continue
            m.box((0.06, 1.12, 1.05), "glass:#2A3A4A", loc=(sx * 1.3, y, 1.62), base=True, bevel=0.04)
    m.box((0.06, 1.3, 2.2), "glass:#33475A", loc=(-1.3, -3.6, 0.6), base=True, bevel=0.04)
    m.box((0.07, 0.04, 2.2), "metal:#2A2A2A", loc=(-1.31, -3.6, 0.6), base=True, bevel=0)
    m.box((2.3, 0.06, 1.4), "glass:#2A3A4A", loc=(0, -4.61, 1.45), base=True, bevel=0.05)
    m.box((2.0, 0.06, 0.8), "glass:#2A3A4A", loc=(0, 4.61, 1.75), base=True, bevel=0.05)
    m.box((1.6, 0.08, 0.32), "emit:#FFB347:3", loc=(0, -4.62, 2.82), base=True, bevel=0.03)
    for sx in (-1, 1):
        m.sphere(0.15, "emit:#FFF2D0:4", loc=(sx * 0.95, -4.62, 0.95), scale=(1, 0.4, 0.8))
        m.sphere(0.12, "emit:#FF3030:2", loc=(sx * 0.95, 4.62, 0.95), scale=(1, 0.4, 0.8))
        m.box((0.06, 0.3, 0.22), "metal:#2A2A2A", loc=(sx * 1.4, -4.4, 2.2), bevel=0.02)
    m.box((2.4, 0.12, 0.3), "metal:#2A2A2A", loc=(0, -4.65, 0.5), bevel=0.04)


@model("market_stall", "outdoor", "Market stall: a cloth-covered table under a striped awning on four poles",
       tags=["stall", "market", "shop", "vendor", "antique", "street"], solid=True, surface=0.92,
       points={"surface": (0, -0.1, 0.92), "front": (0, -0.6, 0.92), "awning": (0, 0, 2.35)},
       variants={"stripe": "#B3262E", "cloth": "#5A2A6E"},
       collide=[(0, 0, 0.46, 2.0, 0.9, 0.92), (-0.98, -0.55, 1.2, 0.08, 0.08, 2.4), (0.98, -0.55, 1.2, 0.08, 0.08, 2.4),
                (-0.98, 0.5, 1.2, 0.08, 0.08, 2.4), (0.98, 0.5, 1.2, 0.08, 0.08, 2.4)])
def market_stall(m, stripe="#B3262E", cloth="#5A2A6E"):
    m.box((2.0, 0.9, 0.06), "wood:#8A5B3C", loc=(0, 0, 0.86), base=True, bevel=0.01)
    m.box((2.04, 0.94, 0.62), f"fabric:{cloth}", loc=(0, 0, 0.3), base=True, bevel=0.02)
    m.box((2.06, 0.02, 0.1), "fabric:#D9B45A", loc=(0, -0.47, 0.82), base=True, bevel=0.005)
    for sx in (-0.98, 0.98):
        for y in (-0.55, 0.5):
            m.cyl(0.035, 2.4, "wood:#6E4730", loc=(sx, y, 0.0), segs=10)
    # the awning: sloping stripes, front edge scalloped
    for k in range(9):
        x = -1.05 + k * 0.2625
        col = f"fabric:{stripe}" if k % 2 == 0 else "fabric:#F4F0E8"
        m.box((0.2625, 1.4, 0.03), col, loc=(x + 0.131, -0.05, 2.28), rot=(-22, 0, 0), bevel=0.0)
        m.sphere(0.13, col, loc=(x + 0.131, -0.72, 2.12), scale=(1, 0.12, 0.6))
    # antiques: a brass lamp, books, a vase, a little clock, a box
    m.lathe([(0, 0), (0.08, 0), (0.03, 0.04), (0.02, 0.22), (0.1, 0.3), (0.0, 0.34)], "metal:#C9A24A", loc=(-0.75, 0.15, 0.92), segs=16)
    for k, c in enumerate(("#7A2E2E", "#2E4A7A", "#3E6A3A")):
        m.box((0.28, 0.2, 0.05), f"paint:{c}", loc=(-0.35, 0.2, 0.92 + 0.05 * k), rot=(0, 0, 8 * k), base=True, bevel=0.005)
    m.lathe([(0, 0), (0.06, 0), (0.09, 0.08), (0.05, 0.2), (0.06, 0.24), (0, 0.24)], "ceramic:#3D6E9E", loc=(0.75, 0.15, 0.92), segs=20)
    m.box((0.22, 0.14, 0.12), "wood:#5A3B28", loc=(0.4, 0.22, 0.92), base=True, bevel=0.01)
    m.box((0.18, 0.1, 0.02), "metal:#C9A24A", loc=(0.4, 0.22, 1.04), base=True, bevel=0.004)
    # a hanging sign
    m.box((0.7, 0.03, 0.22), "wood:#D9C9A8", loc=(0, -0.66, 1.88), base=True, bevel=0.01)
    m.box((0.5, 0.032, 0.03), "paint:#5A3B28", loc=(0, -0.66, 1.98), base=True, bevel=0)


@model("wooden_crate", "outdoor", "Wooden slatted crate", tags=["crate", "box", "market", "alley", "stack"],
       grip={"two": [(-0.26, 0, 0.3), (0.26, 0, 0.3)]}, hold="upright", points={"top": (0, 0, 0.5)})
def wooden_crate(m):
    W = "wood:#A7774A"
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.05, 0.05, 0.5), "wood:#7A5232", loc=(sx * 0.225, sy * 0.225, 0), base=True, bevel=0.005)
    for z in (0.04, 0.2, 0.36):
        for sy in (-1, 1):
            m.box((0.5, 0.025, 0.11), W, loc=(0, sy * 0.237, z), base=True, bevel=0.004)
            m.box((0.025, 0.5, 0.11), W, loc=(sy * 0.237, 0, z), base=True, bevel=0.004)
    m.box((0.48, 0.48, 0.02), "wood:#8A5B3C", loc=(0, 0, 0.0), base=True, bevel=0.0)


@model("puddle", "outdoor", "A dark muddy puddle on the ground", tags=["puddle", "mud", "water", "rain", "road"])
def puddle(m):
    m.blob(0.7, "water:#4A4436", loc=(0, 0, 0.0), scale=(1.3, 0.8, 0.012), noise=0.25, seed=5, subdiv=3, freq=1.6)
    m.blob(0.5, "water:#3A362C", loc=(0.2, -0.05, 0.002), scale=(1.1, 0.7, 0.012), noise=0.3, seed=9, subdiv=3, freq=2.0)


@model("fountain", "outdoor", "Round stone fountain with a basin of water and a tiered spout",
       tags=["fountain", "square", "plaza", "water", "town"], solid=True, points={"top": (0, 0, 1.9), "water": (0, 0, 0.5)},
       collide=[(0, 0, 0.3, 2.6, 2.6, 0.6), (0, 0, 1.0, 0.5, 0.5, 2.0)])
def fountain(m):
    m.lathe([(0, 0), (1.3, 0), (1.3, 0.55), (1.18, 0.6), (1.12, 0.12), (0, 0.12)], "stone:#9A968E", segs=40)
    m.cyl(1.12, 0.02, "water:#4F7F99", loc=(0, 0, 0.46), segs=40)
    m.lathe([(0, 0), (0.22, 0), (0.16, 0.2), (0.12, 1.2), (0.0, 1.2)], "stone:#8C8A86", loc=(0, 0, 0.1), segs=20)
    m.lathe([(0, 0), (0.55, 0.0), (0.6, 0.12), (0.5, 0.16), (0, 0.06)], "stone:#9A968E", loc=(0, 0, 1.2), segs=28)
    m.cyl(0.48, 0.02, "water:#5A8AA6", loc=(0, 0, 1.3), segs=28)
    m.lathe([(0, 0), (0.08, 0), (0.05, 0.3), (0.12, 0.42), (0, 0.5)], "stone:#8C8A86", loc=(0, 0, 1.3), segs=16)
