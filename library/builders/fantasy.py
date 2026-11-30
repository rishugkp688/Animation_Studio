"""Fantasy, horror and superhero props: weapons, magic, treasure, the uncanny."""

import math

from . import model
from .mk import star, arch_top

GOLD = "metal:#D9AE4A"
STEEL = "metal:#C7CCD2"


@model("sword", "fantasy", "Knight's longsword with a gold crossguard", tags=["sword", "knight", "fight", "weapon"], grip={"one": (0, 0, 0.0)},
       hold="tool", points={"tip": (0, 0, 0.98)})
def sword(m):
    m.tube([(0, 0, -0.1), (0, 0, 0.08)], 0.018, "fabric:#4A2418", smooth=0)
    m.sphere(0.032, GOLD, loc=(0, 0, -0.12))
    m.box((0.26, 0.04, 0.035), GOLD, loc=(0, 0, 0.1), bevel=0.012)
    for sd in (-1, 1):
        m.sphere(0.022, GOLD, loc=(sd * 0.13, 0, 0.1))
    m.extrude([(-0.035, 0.12), (0.035, 0.12), (0.03, 0.85), (0.0, 0.98), (-0.03, 0.85)], 0.012, STEEL, bevel=0.003)
    m.box((0.012, 0.016, 0.6), "metal:#9AA0A8", loc=(0, 0, 0.45), bevel=0.003)


@model("shield", "fantasy", "Round wooden shield with an iron rim and a painted crest", tags=["shield", "knight", "defend"],
       grip={"one": (0, 0.05, 0.0)}, hold="upright", points={"crest": (0, -0.08, 0.0)}, variants={"color": "#2F5466", "crest": "#D9AE4A"})
def shield(m, color="#2F5466", crest="#D9AE4A"):
    m.lathe([(0, -0.03), (0.3, -0.02), (0.33, 0.0), (0.0, 0.03)], f"planks:{color}", rot=(90, 0, 0), segs=40)
    m.torus(0.33, 0.02, "iron:#2A2622", rot=(90, 0, 0), segs=40)
    m.sphere(0.07, "iron:#3A3530", loc=(0, -0.03, 0), scale=(1, 0.6, 1))
    m.extrude(star(0.2, 0.09), 0.01, f"paint:{crest}", loc=(0, -0.03, 0))


@model("magic_wand", "fantasy", "Wand of dark wood with a glowing star tip", tags=["wand", "magic", "spell", "wizard"], grip={"one": (0, 0, 0.0)},
       hold="tool", points={"tip": (0, 0, 0.36)})
def magic_wand(m):
    m.tube([(0, 0, -0.08), (0, 0, 0.3)], 0.011, "wood:#3A2418", radii=[0.013, 0.007], smooth=0)
    m.torus(0.012, 0.004, GOLD, loc=(0, 0, 0.02))
    m.extrude(star(0.045, 0.02), 0.012, "emit:#FFE9A3:12", loc=(0, 0, 0.35))


@model("magic_staff", "fantasy", "Wizard's gnarled staff holding a glowing crystal", tags=["staff", "wizard", "magic", "mage"], grip={"one": (0, 0, 0.0)},
       hold="tool", points={"crystal": (0, 0, 0.98)})
def magic_staff(m):
    m.tube([(0, 0, -0.85), (0.01, 0, -0.3), (-0.01, 0, 0.3), (0.0, 0, 0.8)], 0.02, "bark:#5A3B28", radii=[0.016, 0.02, 0.022, 0.026])
    for sd in (-1, 1, 0):
        a = sd * 2.1
        m.tube([(0, 0, 0.8), (0.07 * math.cos(a), 0.07 * math.sin(a), 0.92), (0.03 * math.cos(a), 0.03 * math.sin(a), 1.05)], 0.012, "bark:#5A3B28")
    m.lathe([(0, -0.07), (0.05, 0), (0, 0.1)], "emit:#9F7FFF:10", loc=(0, 0, 0.96), segs=6, sharp=30)


@model("potion", "fantasy", "Round potion bottle with bubbling green liquid", tags=["potion", "magic", "witch", "bottle", "poison"],
       grip={"one": (0, 0, 0.07)}, hold="upright", points={"top": (0, 0, 0.21), "glow": (0, 0, 0.07)}, variants={"color": "#5BE37A"})
def potion(m, color="#5BE37A"):
    m.lathe([(0, 0.0), (0.04, 0.003), (0.075, 0.04), (0.08, 0.075), (0.06, 0.12), (0.024, 0.14), (0.022, 0.17), (0.028, 0.18), (0.02, 0.18)], "clearglass:#CFE8F0", smooth_profile=2)
    m.lathe([(0, 0.006), (0.04, 0.008), (0.072, 0.04), (0.077, 0.075), (0.065, 0.1), (0, 0.1)], f"emit:{color}:2.5", smooth_profile=2)
    m.cyl(0.022, 0.035, "wood:#C99A62", loc=(0, 0, 0.175), r2=0.026)
    m.tube([(0.02, 0, 0.15), (0.06, -0.02, 0.12), (0.07, -0.04, 0.09)], 0.003, "fabric:#C9B48A")
    m.box((0.035, 0.004, 0.045), "paint:#E9DDBF", loc=(0.07, -0.045, 0.075), rot=(0, 0, -30), bevel=0.0)


@model("crown", "fantasy", "Gold crown with jewels", tags=["crown", "king", "queen", "royal"], grip={"two": [(-0.11, 0, 0.05), (0.11, 0, 0.05)]},
       hold="upright", attach={"anchor": "head_top", "at": (0, 0, -0.05)})
def crown(m):
    n = 8
    m.lathe([(0.2, 0), (0.21, 0.0), (0.21, 0.08), (0.2, 0.08)], GOLD, segs=48)
    for k in range(n):
        a = 2 * math.pi * k / n
        x, y = 0.205 * math.cos(a), 0.205 * math.sin(a)
        m.extrude([(-0.05, 0), (0.05, 0), (0.0, 0.12)], 0.02, GOLD, loc=(x, y, 0.07), rot=(0, 0, math.degrees(a) + 90), bevel=0.004)
        m.sphere(0.02, GOLD, loc=(x * 1.0, y * 1.0, 0.2))
        m.sphere(0.022, "glass:#C2263A" if k % 2 else "glass:#2F6ED9", loc=(x * 1.04, y * 1.04, 0.04), scale=(1, 1, 1.2))


@model("treasure_chest", "fantasy", "Treasure chest overflowing with gold coins", tags=["treasure", "chest", "gold", "pirate"], solid=True,
       grip={"two": [(-0.38, 0, 0.3), (0.38, 0, 0.3)]}, hold="upright", points={"gold": (0, 0, 0.5)})
def treasure_chest(m):
    W, D, H = 0.7, 0.45, 0.36
    m.box((W, D, H), "planks:#7A4A2A", loc=(0, 0, 0), base=True, bevel=0.012)
    for x in (-W / 2 + 0.05, W / 2 - 0.05):
        m.box((0.05, D + 0.01, H + 0.01), "iron:#2A2622", loc=(x, 0, 0), base=True, bevel=0.006)
    m.box((W, 0.06, 0.4), "planks:#7A4A2A", loc=(0, D / 2 + 0.04, H + 0.2), rot=(-15, 0, 0), bevel=0.01)
    m.box((W * 0.96, D * 0.9, 0.06), GOLD, loc=(0, 0, H - 0.02), base=True, bevel=0.03)
    for k in range(16):
        x = -0.28 + 0.56 * ((k * 37) % 16) / 16
        y = -0.15 + 0.3 * ((k * 23) % 11) / 11
        m.cyl(0.03, 0.008, GOLD, loc=(x, y, H + 0.04 + 0.02 * (k % 3)), rot=(20 * (k % 4), 15 * (k % 3), 0), base=False)
    m.sphere(0.05, "glass:#C2263A", loc=(0.1, 0.0, H + 0.07))
    m.box((0.08, 0.03, 0.1), GOLD, loc=(0, -D / 2 - 0.012, H - 0.06), bevel=0.01)
    for sd in (-1, 1):
        m.tube([(sd * W / 2, -0.05, H * 0.7), (sd * (W / 2 + 0.04), -0.05, H * 0.62), (sd * (W / 2 + 0.04), 0.05, H * 0.62), (sd * W / 2, 0.05, H * 0.7)], 0.01, "iron:#2A2622")


@model("crystal_cluster", "fantasy", "Cluster of glowing magic crystals on a rock", tags=["crystal", "magic", "cave", "glow"], points={"glow": (0, 0, 0.3)},
       variants={"color": "#7FE0FF"})
def crystal_cluster(m, color="#7FE0FF"):
    m.blob(0.22, "rock:#4E4A48", loc=(0, 0, 0.06), scale=(1.3, 1.1, 0.5), noise=0.3, seed=4, sharp=40, subdiv=2)
    for k, (x, y, h, tx, ty) in enumerate(((0, 0, 0.5, 0, 0), (0.12, 0.05, 0.32, 20, 10), (-0.12, -0.02, 0.36, -18, 5), (0.03, -0.12, 0.28, 5, -22), (-0.05, 0.12, 0.25, -8, 20))):
        m.lathe([(0, 0), (0.06 * h / 0.5 + 0.02, 0.0), (0.06 * h / 0.5 + 0.02, h * 0.75), (0, h)], f"emit:{color}:3", loc=(x, y, 0.08), rot=(tx, ty, k * 20), segs=6, sharp=20)


@model("cauldron", "fantasy", "Black iron cauldron on legs, brimming with green brew", tags=["cauldron", "witch", "potion", "magic"], solid=True,
       points={"brew": (0, 0, 0.55), "steam": (0, 0, 0.58)})
def cauldron(m):
    m.lathe([(0, 0.1), (0.2, 0.11), (0.33, 0.22), (0.37, 0.38), (0.33, 0.52), (0.3, 0.56), (0.34, 0.58), (0.33, 0.6), (0.28, 0.57), (0.28, 0.54), (0, 0.5)], "iron:#1E1C1A", smooth_profile=2)
    m.cyl(0.29, 0.01, "emit:#5BE37A:3", loc=(0, 0, 0.53))
    for k in range(3):
        a = 2 * math.pi * k / 3
        m.tube([(0.22 * math.cos(a), 0.22 * math.sin(a), 0.15), (0.3 * math.cos(a), 0.3 * math.sin(a), 0.0)], 0.03, "iron:#1E1C1A", smooth=0)
    for k in range(5):
        a = 1.3 * k
        m.sphere(0.03 + 0.01 * (k % 2), "emit:#8CFF9E:4", loc=(0.15 * math.cos(a), 0.15 * math.sin(a), 0.55))
    for sd in (-1, 1):
        m.torus(0.06, 0.012, "iron:#1E1C1A", loc=(sd * 0.36, 0, 0.5), rot=(90, 0, 90))


@model("torch", "fantasy", "Burning wooden torch", tags=["torch", "fire", "dungeon", "night", "mob"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"flame": (0, 0, 0.5)})
def torch(m):
    m.tube([(0, 0, -0.18), (0, 0, 0.35)], 0.022, "wood:#6E4730", radii=[0.018, 0.026], smooth=0)
    m.cyl(0.04, 0.08, "fabric:#3A2A1E", loc=(0, 0, 0.3), bevel=0.01)
    m.lathe([(0, 0), (0.05, 0.02), (0.045, 0.1), (0.015, 0.2), (0, 0.24)], "emit:#FFB040:16", loc=(0, 0, 0.36), segs=10, sharp=None, smooth_profile=2)
    m.lathe([(0, 0), (0.03, 0.02), (0.025, 0.07), (0, 0.12)], "emit:#FFF0B0:22", loc=(0, 0, 0.37), segs=10, sharp=None)


@model("lever", "fantasy", "Wall lever on an iron plate, handle up", tags=["lever", "switch", "machine", "trap"], solid=False,
       grip={"one": (0, -0.3, 0.32)}, hold="upright", points={"handle": (0, -0.3, 0.32), "plate": (0, -0.02, 0.0)})
def lever(m):
    # mounted on a wall: the plate's back is at y = 0 (the wall), the handle sticks out to -Y
    m.box((0.22, 0.04, 0.4), "iron:#2A2622", loc=(0, -0.02, 0), bevel=0.01)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.sphere(0.014, "metal:#8E949A", loc=(sx * 0.08, -0.045, sz * 0.16))
    m.cyl(0.04, 0.06, "metal:#5A5650", loc=(0, -0.06, 0), rot=(90, 0, 0), base=False)
    m.tube([(0, -0.08, 0), (0, -0.2, 0.18), (0, -0.28, 0.3)], 0.016, "metal:#7E878C", smooth=0)
    m.sphere(0.04, "plastic:#C23B30", loc=(0, -0.3, 0.33))


@model("coffin", "horror", "Dark wooden coffin with brass handles", tags=["coffin", "funeral", "vampire", "horror", "death"], solid=True)
def coffin(m):
    outline = [(-0.25, -1.0), (0.25, -1.0), (0.32, 0.45), (0.2, 1.0), (-0.2, 1.0), (-0.32, 0.45)]
    m.extrude(outline, 0.4, "wood:#3A2418", axis="z", loc=(0, 0, 0.2), bevel=0.02)
    m.extrude([(x * 0.93, y * 0.97) for x, y in outline], 0.06, "wood:#4A2E1E", axis="z", loc=(0, 0, 0.42), bevel=0.012)
    m.box((0.04, 0.5, 0.012), GOLD, loc=(0, 0.1, 0.455), bevel=0.003)
    m.box((0.22, 0.04, 0.012), GOLD, loc=(0, 0.2, 0.455), bevel=0.003)
    for sx in (-1, 1):
        for y in (-0.5, 0.0, 0.5):
            m.tube([(sx * 0.3, y - 0.07, 0.22), (sx * 0.35, y, 0.22), (sx * 0.3, y + 0.07, 0.22)], 0.01, GOLD)


@model("skull", "horror", "Human skull", tags=["skull", "bones", "horror", "pirate", "death"], grip={"one": (0, 0.0, 0.07)}, hold="upright",
       points={"eyes": (0, -0.09, 0.11)})
def skull(m):
    B = "ceramic:#E8E0CC"
    m.sphere(0.1, B, loc=(0, 0.01, 0.12), scale=(0.9, 1.05, 0.95))
    m.box((0.12, 0.1, 0.07), B, loc=(0, -0.04, 0.04), bevel=0.03, segs=3)
    for sd in (-1, 1):
        m.sphere(0.03, "rubber:#151210", loc=(sd * 0.038, -0.075, 0.11), scale=(1, 0.7, 1.1))
    m.extrude([(0, 0.03), (0.015, 0.0), (-0.015, 0.0)], 0.02, "rubber:#151210", loc=(0, -0.085, 0.06))
    for k in range(6):
        m.box((0.014, 0.012, 0.022), "ceramic:#F4EEDC", loc=(-0.035 + 0.014 * k, -0.092, 0.025), bevel=0.003)


@model("jack_o_lantern", "horror", "Carved pumpkin glowing from inside", tags=["pumpkin", "halloween", "horror", "autumn"],
       grip={"two": [(-0.2, 0, 0.13), (0.2, 0, 0.13)]}, hold="upright", points={"face": (0, -0.18, 0.15)})
def jack_o_lantern(m):
    for k in range(8):
        a = 2 * math.pi * k / 8
        m.sphere(0.12, "plastic:#E2742A", loc=(0.07 * math.cos(a), 0.07 * math.sin(a), 0.14), scale=(0.8, 0.8, 1.0), rot=(0, 0, math.degrees(a)))
    m.tube([(0, 0, 0.24), (0.01, 0, 0.29), (0.03, 0, 0.31)], 0.016, "bark:#4E6B3A")
    for sd in (-1, 1):
        m.extrude([(-0.03, -0.02), (0.03, -0.02), (0, 0.03)], 0.03, "emit:#FFC24A:12", loc=(sd * 0.06, -0.17, 0.19))
    m.extrude([(-0.09, 0.0), (-0.05, -0.03), (0, -0.01), (0.05, -0.03), (0.09, 0.0), (0.04, -0.06), (-0.04, -0.06)], 0.03, "emit:#FFC24A:12",
              loc=(0, -0.17, 0.12))


@model("haunted_mirror", "horror", "Tall standing mirror in a carved black frame, its glass faintly glowing",
       tags=["mirror", "haunted", "magic", "horror", "reflection"], solid=True, points={"glass": (0, -0.06, 1.1)})
def haunted_mirror(m):
    m.extrude(arch_top(0.85, 1.9), 0.08, "wood:#1E1614", loc=(0, 0, 0.12), bevel=0.02)
    m.extrude(arch_top(0.66, 1.68), 0.02, "emit:#7FA8C8:0.8", loc=(0, -0.045, 0.23))
    for sd in (-1, 1):
        m.tube([(sd * 0.3, 0.0, 0.0), (sd * 0.36, 0.25, 0.0), (sd * 0.42, 0.35, 0.0)], 0.03, "wood:#1E1614", smooth=2)
    m.box((0.9, 0.3, 0.14), "wood:#1E1614", loc=(0, 0.05, 0), base=True, bevel=0.03)
    m.sphere(0.06, "wood:#1E1614", loc=(0, -0.02, 2.06))


@model("training_dummy", "hero", "Padded training dummy on a post, a target painted on its chest",
       tags=["dummy", "training", "fight", "punch", "target", "hero"],
       points={"chest": (0, -0.205, 1.0), "head": (0, -0.165, 1.5), "top": (0, 0, 1.67)},
       collide=[(0, 0, 0.035, 0.6, 0.6, 0.07), (0, 0, 0.36, 0.1, 0.1, 0.58), (0, 0, 0.98, 0.4, 0.4, 0.7), (0, 0, 1.5, 0.33, 0.33, 0.35)])
def training_dummy(m):
    # "chest" and "head" sit on the front surfaces (-Y): that is where a punch lands
    m.cyl(0.3, 0.07, "metal:#4A4F55", bevel=0.015)
    m.cyl(0.05, 0.6, "wood:#7A5232", loc=(0, 0, 0.07))
    m.cyl(0.2, 0.68, "fabric:#B98C57", loc=(0, 0, 0.64), bevel=0.05)
    for z in (0.75, 1.12):
        m.cyl(0.205, 0.04, "leather:#5A3A22", loc=(0, 0, z))
    m.cyl(0.11, 0.012, "paint:#F2EEE6", loc=(0, -0.199, 1.0), rot=(90, 0, 0), base=False)
    m.cyl(0.07, 0.014, "paint:#C23B30", loc=(0, -0.2, 1.0), rot=(90, 0, 0), base=False)
    m.cyl(0.03, 0.016, "paint:#F2EEE6", loc=(0, -0.201, 1.0), rot=(90, 0, 0), base=False)
    m.sphere(0.165, "fabric:#B98C57", loc=(0, 0, 1.5), scale=(1, 1, 1.05))


@model("fresnel_lens", "fantasy", "A lighthouse's great lens: rings of glass prisms in a brass cage round a lamp",
       tags=["lighthouse", "lens", "lamp", "beacon", "sea"], points={"core": (0, 0, 0.62), "top": (0, 0, 1.38)},
       solid=True, collide=[(0, 0, 0.66, 1.0, 1.0, 1.32)])
def fresnel_lens(m):
    # the core is left hollow: the set puts the lamp's glow (an emission that follows the light) there
    BRASS = "metal:#C9A24A"
    for k in range(9):
        z = 0.08 + k * 0.13
        r = 0.48 - abs(k - 4) * 0.045
        m.lathe([(r - 0.07, 0.0), (r, 0.03), (r - 0.02, 0.11), (r - 0.08, 0.1)], "clearglass:#E6F0F8", loc=(0, 0, z), segs=40)
        m.torus(r - 0.01, 0.008, BRASS, loc=(0, 0, z + 0.115), segs=40)
    for i in range(8):
        a = math.tau * i / 8
        m.tube([(0.5 * math.cos(a), 0.5 * math.sin(a), 0.04), (0.52 * math.cos(a), 0.52 * math.sin(a), 0.62), (0.5 * math.cos(a), 0.5 * math.sin(a), 1.24)],
               0.014, BRASS)
    m.cyl(0.52, 0.06, BRASS, loc=(0, 0, 0.0), bevel=0.01)
    m.lathe([(0.5, 0.0), (0.42, 0.06), (0.12, 0.16), (0.0, 0.18)], BRASS, loc=(0, 0, 1.22), segs=40)
    m.sphere(0.05, BRASS, loc=(0, 0, 1.42))


@model("lever_mount", "fantasy", "Iron post with a brass hinge boss, the fixed half of a big lever", tags=["lever", "machine", "lighthouse"],
       points={"hinge": (0, -0.1, 1.0)}, solid=True, collide=[(0, 0, 0.5, 0.14, 0.14, 1.0)])
def lever_mount(m):
    m.box((0.14, 0.14, 1.0), "iron:#2A2622", bevel=0.015, base=True)
    m.box((0.26, 0.26, 0.05), "iron:#2A2622", bevel=0.01, base=True)
    m.cyl(0.06, 0.06, "metal:#C9A24A", loc=(0, -0.07, 1.0), rot=(90, 0, 0), base=False)
    m.box((0.18, 0.04, 0.14), "iron:#2A2622", loc=(0, -0.07, 0.93), bevel=0.01, base=True)


@model("lever_arm", "fantasy", "The moving half of a big lever: a brass rod with a red knob, pivoting at its foot",
       tags=["lever", "handle", "machine", "lighthouse"], grip={"one": (0, 0, 0.44)}, hold="upright",
       points={"knob": (0, 0, 0.46)}, solid=False)
def lever_arm(m):
    # origin at the hinge: a prop turned about its own X axis (PropTrack.tilt) swings like a lever
    m.cyl(0.035, 0.05, "metal:#C9A24A", loc=(0, 0, -0.025), rot=(0, 90, 0), base=False)
    m.tube([(0, 0, 0.0), (0, 0, 0.42)], 0.018, "metal:#C9A24A")
    m.sphere(0.05, "plastic:#C23B30", loc=(0, 0, 0.46))


@model("hero_emblem", "hero", "Glowing chest emblem badge (a star in a shield)", tags=["emblem", "superhero", "badge"],
       attach={"anchor": "chest", "at": (0, -0.012, 0), "rot": (90, 0, 0)}, variants={"color": "#F2C94C"})
def hero_emblem(m, color="#F2C94C"):
    m.extrude([(-0.13, 0.1), (0.13, 0.1), (0.12, -0.02), (0, -0.14), (-0.12, -0.02)], 0.03, "carpaint:#C23B30", axis="z", bevel=0.01)
    m.extrude(star(0.075, 0.032), 0.02, f"emit:{color}:3", axis="z", loc=(0, 0, 0.02))
