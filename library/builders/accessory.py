"""Accessories worn by characters: hats, helmets, aprons, capes, masks, halos.

Modelled for a scale-1 R6 character in metres: head radius 0.215 m and height 0.40 m (head_top
is the flat top of the head), torso 0.66 wide x 0.33 deep x 0.66 tall. The origin of each model
goes to its anchor (see kit/library.ANCHORS); `at` nudges it and `rot` turns it.
"""

import math

from . import model
from .mk import star

HR = 0.215     # head radius (m, scale 1)


def _brim(m, r, mat, z=0.0, t=0.02):
    m.cyl(r, t, mat, loc=(0, 0, z), bevel=t * 0.4)


@model("chef_hat", "accessory", "Tall pleated white chef's toque", tags=["chef", "cook", "hat", "kitchen"],
       attach={"anchor": "head_top", "at": (0, 0, -0.07)})
def chef_hat(m):
    m.cyl(HR + 0.012, 0.11, "fabric:#F7F5F0", bevel=0.01)
    for k in range(10):
        a = 2 * math.pi * k / 10
        m.sphere(0.1, "fabric:#FFFFFF", loc=(0.15 * math.cos(a), 0.15 * math.sin(a), 0.2), scale=(1, 1, 1.15))
    m.sphere(0.17, "fabric:#FFFFFF", loc=(0, 0, 0.24), scale=(1, 1, 0.75))


@model("apron", "accessory", "Kitchen apron with a pocket and neck strap", tags=["apron", "cook", "chef", "baker"],
       attach={"anchor": "waist_front", "at": (0, -0.006, -0.04)}, variants={"color": "#F2EEE6", "trim": "#C9553F"})
def apron(m, color="#F2EEE6", trim="#C9553F"):
    m.box((0.5, 0.014, 0.6), f"fabric:{color}", loc=(0, 0, 0.0), base=True, bevel=0.006)
    m.box((0.5, 0.016, 0.03), f"fabric:{trim}", loc=(0, 0, 0.0), base=True, bevel=0.004)
    m.box((0.2, 0.018, 0.12), f"fabric:{trim}", loc=(0, -0.003, 0.14), base=True, bevel=0.004)
    for sd in (-1, 1):
        m.tube([(sd * 0.23, 0.0, 0.6), (sd * 0.12, 0.0, 0.66), (sd * 0.08, 0.06, 0.68)], 0.008, f"fabric:{color}")
        m.box((0.1, 0.012, 0.025), f"fabric:{color}", loc=(sd * 0.3, 0.06, 0.32), rot=(0, 0, sd * 70), bevel=0.003)


@model("baseball_cap", "accessory", "Baseball cap with a front peak", tags=["cap", "hat", "sport", "teen"],
       attach={"anchor": "head_top", "at": (0, 0, -0.1)}, variants={"color": "#C23B30"})
def baseball_cap(m, color="#C23B30"):
    m.lathe([(HR + 0.01, 0), (HR + 0.012, 0.06), (HR * 0.85, 0.13), (0.06, 0.16), (0, 0.165)], f"fabric:{color}", smooth_profile=2, sharp=None)
    m.extrude([(-0.14, 0.0), (0.14, 0.0), (0.11, -0.08), (0, -0.11), (-0.11, -0.08)], 0.012, f"fabric:{color}", axis="z", loc=(0, -HR + 0.02, 0.015), rot=(-8, 0, 0), bevel=0.004)
    m.sphere(0.016, f"fabric:{color}", loc=(0, 0, 0.165))


@model("beanie", "accessory", "Knitted beanie with a pom-pom", tags=["beanie", "winter", "hat", "cold"],
       attach={"anchor": "head_top", "at": (0, 0, -0.12)}, variants={"color": "#3C7AC9", "pom": "#F2EEE6"})
def beanie(m, color="#3C7AC9", pom="#F2EEE6"):
    m.lathe([(HR + 0.02, 0), (HR + 0.025, 0.05), (HR + 0.012, 0.06), (HR + 0.008, 0.1), (HR * 0.8, 0.17), (0.05, 0.21), (0, 0.215)], f"fabric:{color}", smooth_profile=2, sharp=None)
    m.blob(0.05, f"fabric:{pom}", loc=(0, 0, 0.24), noise=0.2, seed=2)


@model("wizard_hat", "accessory", "Tall pointed wizard hat with stars", tags=["wizard", "magic", "hat", "mage"],
       attach={"anchor": "head_top", "at": (0, 0, -0.08)}, variants={"color": "#3B3F8F"})
def wizard_hat(m, color="#3B3F8F"):
    _brim(m, 0.36, f"fabric:{color}", t=0.025)
    m.tube([(0, 0, 0.0), (0, 0, 0.25), (0.03, 0, 0.45), (0.12, 0, 0.6)], 0.2, f"fabric:{color}", radii=[HR + 0.02, 0.15, 0.07, 0.015], segs=20)
    for k, (a, z) in enumerate(((0.3, 0.12), (2.4, 0.22), (4.2, 0.08), (5.3, 0.3))):
        r = HR + 0.02 - z * 0.45
        m.extrude(star(0.03, 0.013), 0.006, "emit:#F2C94C:2", loc=(r * math.cos(a), r * math.sin(a), z + 0.04), rot=(90, 0, math.degrees(a) + 90))


@model("witch_hat", "accessory", "Crooked black witch hat with a purple band", tags=["witch", "halloween", "hat", "magic"],
       attach={"anchor": "head_top", "at": (0, 0, -0.08)})
def witch_hat(m):
    _brim(m, 0.38, "fabric:#1E1A22", t=0.02)
    m.tube([(0, 0, 0.0), (0, 0, 0.22), (-0.04, 0, 0.42), (-0.16, 0, 0.52)], 0.2, "fabric:#1E1A22", radii=[HR + 0.02, 0.14, 0.06, 0.012], segs=20)
    m.cyl(HR + 0.025, 0.05, "fabric:#6B3FA0", loc=(0, 0, 0.02))
    m.box((0.06, 0.01, 0.05), "metal:#C9A24A", loc=(0, -HR - 0.03, 0.045), bevel=0.004)


@model("top_hat", "accessory", "Black silk top hat", tags=["top hat", "gentleman", "magician", "hat"], attach={"anchor": "head_top", "at": (0, 0, -0.06)})
def top_hat(m):
    _brim(m, 0.32, "fabric:#151517", t=0.02)
    m.cyl(HR - 0.005, 0.3, "fabric:#151517", loc=(0, 0, 0.01), r2=HR + 0.015, bevel=0.01)
    m.cyl(HR + 0.002, 0.05, "fabric:#7A2430", loc=(0, 0, 0.02), r2=HR + 0.006)


@model("pirate_hat", "accessory", "Black pirate captain's bicorne with a skull and crossbones", tags=["pirate", "captain", "hat", "sea"],
       attach={"anchor": "head_top", "at": (0, 0, -0.1)})
def pirate_hat(m):
    m.lathe([(HR + 0.01, 0), (HR + 0.012, 0.08), (0.14, 0.15), (0, 0.16)], "fabric:#1A1716", smooth_profile=2, sharp=None)
    n = 16
    outline = [(-0.34, 0.0)] + [(0.34 * math.cos(math.pi * (1 - k / n)), 0.26 * math.sin(math.pi * (1 - k / n))) for k in range(n + 1)][1:]
    m.extrude(outline, 0.07, "fabric:#1A1716", loc=(0, -0.04, 0.0), bevel=0.012)
    m.tube([(x, -0.08, y + 0.004) for x, y in outline[1:]], 0.008, "metal:#C9A24A", smooth=0)
    m.sphere(0.045, "ceramic:#F2EEE6", loc=(0, -0.08, 0.13), scale=(1, 0.35, 1.05))
    for sd in (-1, 1):
        m.sphere(0.01, "rubber:#111111", loc=(sd * 0.016, -0.096, 0.135))
        m.box((0.12, 0.012, 0.018), "ceramic:#F2EEE6", loc=(0, -0.078, 0.08), rot=(0, sd * 35, 0), bevel=0.005)


@model("knight_helmet", "accessory", "Steel knight helmet with a visor slit and a red plume", tags=["knight", "helmet", "armor", "medieval"],
       attach={"anchor": "head_top", "at": (0, 0, -0.43)})
def knight_helmet(m):
    m.lathe([(HR + 0.03, 0.0), (HR + 0.035, 0.3), (HR + 0.01, 0.4), (0.12, 0.46), (0, 0.48)], "metal:#B9BEC4", smooth_profile=2, sharp=None)
    m.box((0.28, 0.06, 0.03), "rubber:#111111", loc=(0, -HR - 0.02, 0.27), bevel=0.01)
    m.box((0.03, 0.04, 0.2), "metal:#9AA0A8", loc=(0, -HR - 0.03, 0.16), bevel=0.01)
    m.tube([(0, 0, 0.46), (0, 0.05, 0.56), (0, 0.18, 0.6), (0, 0.3, 0.52)], 0.04, "fabric:#C2263A", radii=[0.03, 0.05, 0.045, 0.02])


@model("viking_helmet", "accessory", "Horned viking helmet", tags=["viking", "helmet", "horns", "warrior"], attach={"anchor": "head_top", "at": (0, 0, -0.14)})
def viking_helmet(m):
    m.lathe([(HR + 0.025, 0.0), (HR + 0.02, 0.08), (HR * 0.8, 0.19), (0, 0.23)], "metal:#9AA0A8", smooth_profile=2, sharp=None)
    m.torus(HR + 0.025, 0.018, "metal:#C9A24A", loc=(0, 0, 0.02))
    for sd in (-1, 1):
        m.tube([(sd * (HR - 0.01), 0, 0.1), (sd * (HR + 0.1), 0, 0.14), (sd * (HR + 0.15), 0, 0.28), (sd * (HR + 0.12), 0, 0.36)], 0.04,
               "ceramic:#EFE6D0", radii=[0.045, 0.035, 0.022, 0.006])


@model("hard_hat", "accessory", "Yellow construction hard hat", tags=["hard hat", "builder", "worker", "construction"], attach={"anchor": "head_top", "at": (0, 0, -0.12)})
def hard_hat(m):
    m.lathe([(HR + 0.06, 0.0), (HR + 0.065, 0.015), (HR + 0.015, 0.03), (HR + 0.01, 0.1), (HR * 0.75, 0.2), (0, 0.23)], "plastic:#F2C21C", smooth_profile=2, sharp=50)
    m.box((0.035, 0.3, 0.04), "plastic:#E0B010", loc=(0, 0, 0.2), bevel=0.014)


@model("police_cap", "accessory", "Police peaked cap with a badge", tags=["police", "officer", "cop", "hat"], attach={"anchor": "head_top", "at": (0, 0, -0.08)})
def police_cap(m):
    m.cyl(HR + 0.01, 0.06, "fabric:#1A2238", bevel=0.005)
    m.cyl(0.25, 0.07, "fabric:#1A2238", loc=(0, 0.01, 0.06), r2=0.26, bevel=0.02)
    m.extrude([(-0.13, 0.0), (0.13, 0.0), (0.1, -0.08), (-0.1, -0.08)], 0.012, "rubber:#0F0F12", axis="z", loc=(0, -HR + 0.01, 0.012), rot=(-15, 0, 0), bevel=0.004)
    m.extrude(star(0.035, 0.018, 6), 0.01, "metal:#D9AE4A", loc=(0, -0.25, 0.1))


@model("nurse_cap", "accessory", "White nurse cap with a red cross", tags=["nurse", "hospital", "medic", "hat"], attach={"anchor": "head_top", "at": (0, -0.04, -0.02)})
def nurse_cap(m):
    m.box((0.26, 0.14, 0.09), "fabric:#FFFFFF", loc=(0, 0, 0), base=True, bevel=0.02)
    m.box((0.05, 0.01, 0.015), "paint:#D9342B", loc=(0, -0.075, 0.045), bevel=0)
    m.box((0.015, 0.01, 0.05), "paint:#D9342B", loc=(0, -0.075, 0.045), bevel=0)


@model("flower_crown", "accessory", "Crown of daisies and roses", tags=["flowers", "crown", "wedding", "spring"], attach={"anchor": "head_top", "at": (0, 0, -0.03)})
def flower_crown(m):
    m.torus(HR + 0.01, 0.012, "leaf:#4E8B3A", segs=40)
    cols = ["#F2EEE6", "#F28CB1", "#F2C94C", "#E8435A"]
    for k in range(14):
        a = 2 * math.pi * k / 14
        m.sphere(0.03, f"plastic:{cols[k % 4]}", loc=((HR + 0.01) * math.cos(a), (HR + 0.01) * math.sin(a), 0.01), scale=(1, 1, 0.6))
        m.sphere(0.022, "leaf:#5C9E3E", loc=((HR + 0.03) * math.cos(a + 0.2), (HR + 0.03) * math.sin(a + 0.2), -0.005), scale=(1.4, 0.5, 0.3), rot=(0, 0, math.degrees(a)))


@model("halo", "accessory", "Floating golden halo", tags=["halo", "angel", "heaven", "ghost"], attach={"anchor": "head_top", "at": (0, 0, 0.12)})
def halo(m):
    m.torus(0.16, 0.018, "emit:#FFE08A:6", segs=40)


@model("devil_horns", "accessory", "Little red horns", tags=["horns", "devil", "villain", "demon"], attach={"anchor": "head_top", "at": (0, 0, -0.04)})
def devil_horns(m):
    for sd in (-1, 1):
        m.tube([(sd * 0.11, -0.03, 0.0), (sd * 0.14, -0.03, 0.07), (sd * 0.13, -0.02, 0.13), (sd * 0.09, -0.01, 0.17)], 0.03, "plastic:#B3162A",
               radii=[0.035, 0.028, 0.016, 0.004])


@model("domino_mask", "accessory", "Superhero domino eye mask", tags=["mask", "superhero", "hero", "secret identity"], attach={"anchor": "face", "at": (0, 0, 0.0)},
       variants={"color": "#1A1A1E"})
def domino_mask(m, color="#1A1A1E"):
    # two thick rings round the eyes, hugging the round face, joined over the nose, ties at the sides
    R = HR + 0.012
    def on_face(ang, z):
        return (R * math.sin(ang), HR - R * math.cos(ang), z)
    for sd in (-1, 1):
        c = sd * 0.3
        ring = [on_face(c + 0.19 * math.cos(t), 0.045 * math.sin(t) + 0.005) for t in [math.tau * k / 20 for k in range(20)]]
        m.tube(ring, 0.02, f"fabric:{color}", closed=True, smooth=2)
        m.tube([on_face(sd * 0.5, 0.01), on_face(sd * 0.9, 0.02), on_face(sd * 1.25, 0.02)], 0.016, f"fabric:{color}")
    m.tube([on_face(-0.12, 0.012), on_face(0.0, 0.016), on_face(0.12, 0.012)], 0.018, f"fabric:{color}")


@model("cape", "accessory", "Flowing superhero cape", tags=["cape", "superhero", "hero", "royal", "vampire"], attach={"anchor": "shoulders_back", "at": (0, 0.02, 0.0)},
       variants={"color": "#C2263A"})
def cape(m, color="#C2263A"):
    # hangs from the shoulders to the hips, flaring out behind
    rows = 8
    for k in range(rows):
        z0, z1 = -0.08 * k, -0.08 * (k + 1)
        w0, w1 = 0.62 + 0.05 * k, 0.62 + 0.05 * (k + 1)
        y = 0.02 + 0.012 * k * k / rows
        m.box(((w0 + w1) / 2, 0.016, 0.085), f"fabric:{color}", loc=(0, y, (z0 + z1) / 2), rot=(-5 - k * 1.2, 0, 0), bevel=0.004)
    m.cyl(0.03, 0.02, "metal:#D9AE4A", loc=(-0.28, -0.06, -0.01), rot=(90, 0, 0), base=False)
    m.cyl(0.03, 0.02, "metal:#D9AE4A", loc=(0.28, -0.06, -0.01), rot=(90, 0, 0), base=False)


@model("scarf", "accessory", "Striped knitted scarf with a hanging end", tags=["scarf", "winter", "cold"], attach={"anchor": "neck", "at": (0, 0, -0.02)},
       variants={"color": "#C2263A", "stripe": "#F2EEE6"})
def scarf(m, color="#C2263A", stripe="#F2EEE6"):
    m.torus(0.16, 0.045, f"fabric:{color}", scale=(1.15, 0.75, 1), segs=28)
    for k in range(5):
        m.box((0.1, 0.03, 0.06), f"fabric:{stripe if k % 2 else color}", loc=(0.12, -0.12, -0.05 - 0.06 * k), rot=(0, 6, 0), bevel=0.01)


@model("headphones", "accessory", "Over-ear headphones", tags=["headphones", "music", "teen"], attach={"anchor": "head_top", "at": (0, 0, -0.2)},
       variants={"color": "#2B2D35", "accent": "#E8435A"})
def headphones(m, color="#2B2D35", accent="#E8435A"):
    m.torus(HR + 0.03, 0.018, f"plastic:{color}", rot=(90, 0, 90), arc=0.5, segs=40)
    for sd in (-1, 1):
        m.cyl(0.075, 0.05, f"plastic:{color}", loc=(sd * (HR + 0.02), 0, -0.02), rot=(0, 90, 0), base=False, bevel=0.015)
        m.cyl(0.055, 0.052, f"plastic:{accent}", loc=(sd * (HR + 0.025), 0, -0.02), rot=(0, 90, 0), base=False)


@model("necktie", "accessory", "Red necktie", tags=["tie", "office", "suit", "formal"], attach={"anchor": "chest", "at": (0, -0.008, 0.14)},
       variants={"color": "#B3262E"})
def necktie(m, color="#B3262E"):
    m.extrude([(-0.03, 0.0), (0.03, 0.0), (0.02, -0.04), (-0.02, -0.04)], 0.02, f"fabric:{color}", axis="y", loc=(0, 0, 0.0), bevel=0.004)
    m.extrude([(-0.02, -0.04), (0.02, -0.04), (0.05, -0.32), (0, -0.37), (-0.05, -0.32)], 0.012, f"fabric:{color}", axis="y", loc=(0, 0, 0.0), bevel=0.003)


@model("bow_hair", "accessory", "Big hair bow", tags=["bow", "girl", "hair", "cute"], attach={"anchor": "head_top", "at": (0.12, 0.02, -0.03)},
       variants={"color": "#F28CB1"})
def bow_hair(m, color="#F28CB1"):
    for sd in (-1, 1):
        m.sphere(0.06, f"fabric:{color}", loc=(sd * 0.055, 0, 0), scale=(1.1, 0.45, 0.8), rot=(0, sd * 15, 0))
    m.sphere(0.03, f"fabric:{color}", loc=(0, -0.005, 0))
