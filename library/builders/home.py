"""Things people carry and use at home: letters, books, phones, gifts, toys, tools."""

import math

from . import model
from .mk import heart

PAPER = "paint:#F3EEDF"


@model("letter", "home", "Sealed envelope with a red wax heart", tags=["letter", "envelope", "mail", "note"],
       grip={"one": (0.0, 0, 0.0)}, hold="tool", points={"seal": (0, -0.004, 0.0)})
def letter(m):
    # held as a tool: the envelope stands up out of the fist, its face to the front
    m.box((0.24, 0.006, 0.16), PAPER, loc=(0, 0, 0.06), bevel=0.002)
    m.extrude([(-0.12, 0.14), (0.12, 0.14), (0.0, 0.065)], 0.002, "paint:#E6DFCC", loc=(0, -0.004, 0.0))
    m.extrude(heart(0.04), 0.006, "plastic:#B3262E", loc=(0, -0.007, 0.07), bevel=0.0015)


@model("open_letter", "home", "Handwritten letter, unfolded", tags=["letter", "note", "read"],
       grip={"two": [(-0.11, 0, 0.0), (0.11, 0, 0.0)]}, hold="upright", points={"text": (0, -0.01, 0.14)})
def open_letter(m):
    m.box((0.22, 0.004, 0.3), PAPER, loc=(0, 0, 0.14), rot=(-8, 0, 0), bevel=0.001)
    for k in range(9):
        w = 0.16 if k % 3 != 2 else 0.1
        m.box((w, 0.002, 0.007), "paint:#2E3A5A", loc=(-0.08 + w / 2, -0.004 + 0.0 * k, 0.24 - 0.025 * k), rot=(-8, 0, 0), bevel=0.0)


@model("book", "home", "Hardback book with a ribbon", tags=["book", "read", "study"], grip={"two": [(-0.09, 0, 0.0), (0.09, 0, 0.0)]},
       hold="upright", points={"cover": (0, -0.02, 0.12)}, variants={"color": "#7D3C2E", "title": "#D9B45A"})
def book(m, color="#7D3C2E", title="#D9B45A"):
    # held up to read: standing open towards the holder
    m.box((0.17, 0.035, 0.24), f"fabric:{color}", loc=(0, 0, 0.12), bevel=0.006)
    m.box((0.162, 0.03, 0.228), PAPER, loc=(0.006, 0.003, 0.12), bevel=0.002)
    m.box((0.1, 0.002, 0.02), f"metal:{title}", loc=(0, -0.0185, 0.17), bevel=0.0)
    m.box((0.06, 0.002, 0.008), f"metal:{title}", loc=(0, -0.0185, 0.145), bevel=0.0)
    m.box((0.012, 0.002, 0.07), "fabric:#B3262E", loc=(0.03, 0.0, -0.025), bevel=0.0)


@model("spell_book", "fantasy", "Thick leather spellbook with brass corners and a glowing rune", tags=["book", "magic", "spell", "wizard"],
       grip={"two": [(-0.13, 0, 0.0), (0.13, 0, 0.0)]}, hold="upright", points={"rune": (0, -0.04, 0.15)})
def spell_book(m):
    m.box((0.24, 0.07, 0.32), "fabric:#4A2A3A", loc=(0, 0, 0.16), bevel=0.012)
    m.box((0.23, 0.06, 0.3), "paint:#E9DDBF", loc=(0.008, 0.004, 0.16), bevel=0.003)
    for sx in (-1, 1):
        for sz in (0, 1):
            m.box((0.05, 0.075, 0.05), "metal:#C9A24A", loc=(sx * 0.1, 0, 0.025 + sz * 0.27), bevel=0.008)
    m.torus(0.05, 0.006, "emit:#7FE0FF:6", loc=(0, -0.037, 0.16), rot=(90, 0, 0))
    m.extrude([(0, 0.035), (0.03, -0.02), (-0.03, -0.02)], 0.004, "emit:#7FE0FF:6", loc=(0, -0.037, 0.16))


@model("phone", "home", "Smartphone with a lit screen", tags=["phone", "call", "text", "screen"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"screen": (0, -0.006, 0.08)}, variants={"case": "#2B2D35"})
def phone(m, case="#2B2D35"):
    m.box((0.085, 0.012, 0.17), f"plastic:{case}", loc=(0, 0, 0.07), bevel=0.01)
    m.box((0.075, 0.002, 0.15), "screen:#8FC7FF:2.5", loc=(0, -0.0065, 0.07), bevel=0.004)
    m.box((0.05, 0.002, 0.03), "screen:#FFFFFF:3", loc=(0, -0.0078, 0.1), bevel=0.002)
    m.cyl(0.006, 0.003, "plastic:#111111", loc=(0, -0.0072, 0.135), rot=(90, 0, 0), base=False)


@model("photo_frame", "home", "Framed family photo on a stand", tags=["photo", "picture", "frame", "memory"],
       grip={"two": [(-0.1, 0, 0.1), (0.1, 0, 0.1)]}, hold="upright", points={"photo": (0, -0.02, 0.13)})
def photo_frame(m):
    m.box((0.2, 0.025, 0.25), "wood:#6E4730", loc=(0, 0, 0.125), rot=(-10, 0, 0), bevel=0.006)
    m.box((0.15, 0.004, 0.19), "photo:portrait", loc=(0, -0.014, 0.13), rot=(-10, 0, 0), bevel=0.0)
    m.box((0.02, 0.1, 0.18), "wood:#6E4730", loc=(0, 0.05, 0.09), rot=(25, 0, 0), bevel=0.004)


@model("gift_box", "home", "Wrapped present with ribbon and a bow", tags=["gift", "present", "birthday", "box"],
       grip={"two": [(-0.15, 0, 0.11), (0.15, 0, 0.11)]}, hold="upright", points={"top": (0, 0, 0.28)},
       variants={"color": "#3C7AC9", "ribbon": "#F2C94C"})
def gift_box(m, color="#3C7AC9", ribbon="#F2C94C"):
    m.box((0.28, 0.28, 0.22), f"paint:{color}", loc=(0, 0, 0), base=True, bevel=0.006)
    m.box((0.295, 0.295, 0.05), f"paint:{color}", loc=(0, 0, 0.19), base=True, bevel=0.008)
    m.box((0.05, 0.3, 0.244), f"fabric:{ribbon}", loc=(0, 0, 0), base=True, bevel=0.002)
    m.box((0.3, 0.05, 0.244), f"fabric:{ribbon}", loc=(0, 0, 0), base=True, bevel=0.002)
    for sd in (-1, 1):
        m.torus(0.04, 0.014, f"fabric:{ribbon}", loc=(sd * 0.038, 0, 0.27), rot=(90, 0, sd * 15), scale=(1, 0.6, 1))
    m.sphere(0.022, f"fabric:{ribbon}", loc=(0, 0, 0.255))


@model("parcel", "home", "Cardboard delivery parcel with tape and an address label", tags=["parcel", "package", "box", "delivery", "post"],
       grip={"two": [(-0.2, 0, 0.15), (0.2, 0, 0.15)]}, hold="upright", points={"top": (0, 0, 0.3), "label": (0, -0.17, 0.2)})
def parcel(m):
    m.box((0.4, 0.32, 0.3), "paint:#C49A6C", loc=(0, 0, 0), base=True, bevel=0.008)
    m.box((0.41, 0.06, 0.305), "plastic:#E2C08E", loc=(0, 0, 0), base=True, bevel=0.002)
    m.box((0.06, 0.325, 0.305), "plastic:#E2C08E", loc=(0, 0, 0), base=True, bevel=0.002)
    m.box((0.16, 0.006, 0.1), "paint:#F5F2EA", loc=(0.09, -0.163, 0.12), base=True, bevel=0.002)
    for i in range(3):
        m.box((0.11, 0.004, 0.008), "paint:#3A3A3A", loc=(0.09, -0.167, 0.19 - i * 0.025), base=True, bevel=0.0)
    m.box((0.08, 0.006, 0.05), "paint:#C9553F", loc=(-0.1, -0.163, 0.2), base=True, bevel=0.002)


@model("teddy_bear", "home", "Worn teddy bear with a patched ear and a bow", tags=["teddy", "toy", "child", "comfort"],
       grip={"two": [(-0.11, 0, 0.17), (0.11, 0, 0.17)]}, hold="upright", points={"face": (0, -0.1, 0.33)},
       variants={"fur": "#A8743F", "bow": "#C2476B"})
def teddy_bear(m, fur="#A8743F", bow="#C2476B"):
    F = f"fabric:{fur}"
    m.sphere(0.11, F, loc=(0, 0, 0.14), scale=(1, 0.85, 1.15))
    m.sphere(0.04, "fabric:#E8C9A0", loc=(0, -0.08, 0.13), scale=(1.4, 0.6, 1.6))
    m.sphere(0.085, F, loc=(0, 0, 0.32))
    m.sphere(0.035, "fabric:#E8C9A0", loc=(0, -0.07, 0.3), scale=(1.2, 0.9, 0.9))
    m.sphere(0.012, "rubber:#1A1412", loc=(0, -0.1, 0.31))
    for sd in (-1, 1):
        m.sphere(0.011, "rubber:#1A1412", loc=(sd * 0.032, -0.074, 0.345))
        m.sphere(0.035, F, loc=(sd * 0.065, 0, 0.39), scale=(1, 0.6, 1))
        m.sphere(0.045, F, loc=(sd * 0.12, -0.02, 0.18), scale=(0.8, 0.8, 1.4), rot=(0, sd * 30, 0))
        m.sphere(0.05, F, loc=(sd * 0.06, -0.06, 0.04), scale=(0.9, 1.4, 0.8))
    m.sphere(0.025, f"fabric:{bow}", loc=(0, -0.075, 0.245))
    for sd in (-1, 1):
        m.sphere(0.03, f"fabric:{bow}", loc=(sd * 0.035, -0.07, 0.245), scale=(1.2, 0.5, 0.8))


@model("umbrella", "home", "Open umbrella", tags=["umbrella", "rain", "weather"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"top": (0, 0, 0.95)}, variants={"color": "#C23B30"})
def umbrella(m, color="#C23B30"):
    m.tube([(0, 0, -0.12), (0, 0, 0.92)], 0.011, "metal:#3A3A3A", smooth=0)
    m.tube([(0, 0, -0.12), (0, 0.0, -0.17), (0, 0.04, -0.2), (0, 0.07, -0.17)], 0.014, "wood:#6E4730")
    n = 8
    prof = [(0.0, 0.95), (0.2, 0.92), (0.4, 0.84), (0.52, 0.76)]
    for k in range(n):
        m.lathe(prof + [(0.519, 0.758), (0.399, 0.836), (0.199, 0.916), (0.0, 0.946)], f"fabric:{color}" if k % 2 == 0 else "fabric:#F2EEE6",
                rot=(0, 0, 360 * k / n), segs=n * 6, arc=1.0 / n)
    m.sphere(0.02, "metal:#3A3A3A", loc=(0, 0, 0.96))


@model("lantern_hand", "home", "Hand lantern with a warm flame", tags=["lantern", "light", "night", "carry"], grip={"one": (0, 0, 0.33)},
       hold="upright", points={"flame": (0, 0, 0.15), "top": (0, 0, 0.36)})
def lantern_hand(m):
    IRON = "iron:#2A2622"
    m.cyl(0.075, 0.03, IRON, bevel=0.008)
    m.cyl(0.055, 0.17, "glass:#FFE0A8", loc=(0, 0, 0.03))
    m.sphere(0.022, "emit:#FFB45A:25", loc=(0, 0, 0.11), scale=(1, 1, 1.6))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        m.box((0.012, 0.012, 0.18), IRON, loc=(0.062 * math.cos(a), 0.062 * math.sin(a), 0.03), base=True, bevel=0.003)
    m.cyl(0.075, 0.03, IRON, loc=(0, 0, 0.2), r2=0.035, bevel=0.005)
    m.torus(0.04, 0.007, IRON, loc=(0, 0, 0.28), rot=(90, 0, 0))


@model("candle_holder", "home", "Brass candlestick with a lit candle", tags=["candle", "light", "night", "carry"], grip={"one": (0.08, 0, 0.03)},
       hold="upright", points={"flame": (0, 0, 0.21)})
def candle_holder(m):
    m.lathe([(0, 0), (0.07, 0), (0.07, 0.012), (0.02, 0.025), (0.016, 0.05), (0.03, 0.06), (0.03, 0.07), (0, 0.07)], "metal:#C9A24A")
    m.tube([(0.065, 0, 0.01), (0.09, 0, 0.03), (0.08, 0, 0.05), (0.06, 0, 0.04)], 0.006, "metal:#C9A24A")
    m.cyl(0.018, 0.12, "ceramic:#F1E6CF", loc=(0, 0, 0.07))
    m.sphere(0.012, "emit:#FFB860:30", loc=(0, 0, 0.205), scale=(0.8, 0.8, 1.7))


@model("alarm_clock", "home", "Twin-bell alarm clock", tags=["clock", "time", "morning"], grip={"one": (0, 0, 0.08)}, hold="upright",
       points={"face": (0, -0.04, 0.09)})
def alarm_clock(m):
    m.cyl(0.07, 0.05, "metal:#C23B30", loc=(0, 0.025, 0.09), rot=(90, 0, 0), base=False, bevel=0.01)
    m.cyl(0.058, 0.004, "ceramic:#F4F0E8", loc=(0, -0.002, 0.09), rot=(90, 0, 0), base=False)
    m.box((0.004, 0.002, 0.045), "paint:#1A1A1A", loc=(0, -0.006, 0.105), bevel=0)
    m.box((0.032, 0.002, 0.004), "paint:#1A1A1A", loc=(0.014, -0.006, 0.09), bevel=0)
    for sd in (-1, 1):
        m.lathe([(0, 0.0), (0.035, 0.0), (0.03, 0.02), (0, 0.03)], "metal:#C9A24A", loc=(sd * 0.05, 0.025, 0.15), rot=(0, sd * 30, 0))
        m.tube([(sd * 0.04, 0.025, 0.04), (sd * 0.06, 0.025, 0.0)], 0.006, "metal:#3A3A3A", smooth=0)


@model("flower_vase", "home", "Vase of tulips", tags=["flowers", "vase", "gift", "love"], grip={"two": [(-0.07, 0, 0.12), (0.07, 0, 0.12)]},
       hold="upright", points={"flowers": (0, 0, 0.45)})
def flower_vase(m):
    m.lathe([(0, 0), (0.05, 0), (0.07, 0.06), (0.06, 0.16), (0.04, 0.2), (0.048, 0.23), (0.043, 0.232), (0.035, 0.205), (0, 0.205)], "ceramic:#3D6E9E", smooth_profile=2)
    cols = ["#E8435A", "#F2C94C", "#F28CB1", "#E8435A", "#FFFFFF", "#F2C94C", "#E8435A"]
    for k, c in enumerate(cols):
        a = 2 * math.pi * k / len(cols)
        r = 0.02 + 0.05 * ((k * 37) % 7) / 7
        x, y, z = r * math.cos(a), r * math.sin(a), 0.36 + 0.06 * ((k * 53) % 5) / 5
        m.tube([(x * 0.2, y * 0.2, 0.18), (x * 0.7, y * 0.7, 0.28), (x, y, z)], 0.005, "leaf:#4E8B3A")
        m.lathe([(0, -0.005), (0.022, 0.0), (0.026, 0.03), (0.018, 0.05), (0.0, 0.035)], f"plastic:{c}", loc=(x, y, z), segs=6, sharp=50)
        m.sphere(0.03, "leaf:#5C9E3E", loc=(x * 0.6, y * 0.6, 0.26), scale=(0.25, 1, 0.12), rot=(0, 30, math.degrees(a)))


@model("key", "home", "Old brass key", tags=["key", "door", "secret"], grip={"one": (0, 0, 0.0)}, hold="tool", points={"tip": (0, 0, 0.14)})
def key(m):
    m.torus(0.03, 0.008, "metal:#C9A24A", loc=(0, 0, -0.02), rot=(90, 0, 0))
    m.tube([(0, 0, 0.01), (0, 0, 0.14)], 0.007, "metal:#C9A24A", smooth=0)
    m.box((0.004, 0.025, 0.012), "metal:#C9A24A", loc=(0, 0.012, 0.125), bevel=0.002)
    m.box((0.004, 0.018, 0.01), "metal:#C9A24A", loc=(0, 0.009, 0.1), bevel=0.002)


@model("broom", "home", "Straw broom", tags=["broom", "sweep", "clean", "witch"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"bristles": (0, 0, -0.95)})
def broom(m):
    # held low: the handle runs up through the fist, the bristles hang down to the floor
    m.tube([(0, 0, -0.75), (0, 0, 0.55)], 0.016, "wood:#8A5B3C", smooth=0)
    m.lathe([(0, -1.05), (0.13, -1.04), (0.14, -0.98), (0.07, -0.8), (0.03, -0.74), (0, -0.74)], "fabric:#D9B45A", segs=28, smooth_profile=2)
    m.torus(0.075, 0.012, "fabric:#B3262E", loc=(0, 0, -0.82))


@model("bucket", "home", "Tin bucket with a wire handle", tags=["bucket", "water", "carry", "well"], grip={"one": (0, 0, 0.36)}, hold="upright",
       points={"top": (0, 0, 0.27), "water": (0, 0, 0.22)},
       inside={"r": 0.115, "bottom": 0.012, "rim": 0.27, "fill": 0.215, "wall": 0.008})
def bucket(m):
    m.lathe([(0, 0), (0.11, 0), (0.115, 0.01), (0.14, 0.26), (0.146, 0.27), (0.14, 0.272), (0.132, 0.26), (0.106, 0.012), (0, 0.012)], "metal:#9AA3A8", segs=40)
    for z in (0.06, 0.2):
        m.torus(0.115 + 0.1 * z, 0.005, "metal:#7E878C", loc=(0, 0, z))
    m.cyl(0.13, 0.003, "water:#4A7FA6", loc=(0, 0, 0.215))
    m.tube([(-0.142, 0, 0.24), (-0.12, 0, 0.33), (0, 0, 0.37), (0.12, 0, 0.33), (0.142, 0, 0.24)], 0.005, "metal:#555555")
    m.cyl(0.012, 0.06, "wood:#6E4730", loc=(0, 0, 0.37), rot=(0, 90, 0), base=False)


@model("backpack", "school", "School backpack with a front pocket", tags=["backpack", "school", "bag"], grip={"one": (0, 0.05, 0.42)},
       hold="upright", points={"top": (0, 0, 0.44)}, variants={"color": "#3C7AC9", "trim": "#F2C94C"},
       attach={"anchor": "back", "at": (0, 0.1, -0.27), "rot": (0, 0, 180)})
def backpack(m, color="#3C7AC9", trim="#F2C94C"):
    m.box((0.32, 0.16, 0.4), f"fabric:{color}", loc=(0, 0, 0), base=True, bevel=0.05, segs=3)
    m.box((0.24, 0.06, 0.18), f"fabric:{color}", loc=(0, -0.095, 0.04), base=True, bevel=0.03, segs=3)
    m.box((0.2, 0.012, 0.012), f"metal:{trim}", loc=(0, -0.128, 0.2), bevel=0.004)
    m.tube([(-0.08, 0.0, 0.4), (-0.04, 0, 0.45), (0.04, 0, 0.45), (0.08, 0, 0.4)], 0.012, f"fabric:{trim}")
    for sd in (-1, 1):
        m.tube([(sd * 0.1, 0.085, 0.36), (sd * 0.11, 0.12, 0.2), (sd * 0.1, 0.09, 0.04)], 0.018, "fabric:#2A2D35")


@model("suitcase", "home", "Travel suitcase with stickers", tags=["suitcase", "travel", "leave"], grip={"one": (0, 0, 0.58)}, hold="upright",
       points={"top": (0, 0, 0.6)})
def suitcase(m):
    m.box((0.46, 0.2, 0.55), "fabric:#7D3C2E", loc=(0, 0, 0), base=True, bevel=0.03)
    for x in (-0.14, 0.14):
        m.box((0.03, 0.21, 0.56), "fabric:#4A2418", loc=(x, 0, 0), base=True, bevel=0.01)
    m.tube([(-0.06, 0, 0.55), (-0.06, 0, 0.6), (0.06, 0, 0.6), (0.06, 0, 0.55)], 0.012, "rubber:#1C1917", smooth=2)
    for k, (x, z, c) in enumerate(((-0.06, 0.32, "#F2C94C"), (0.05, 0.18, "#3C7AC9"), (0.0, 0.42, "#E8435A"))):
        m.cyl(0.05, 0.004, f"paint:{c}", loc=(x, -0.102, z), rot=(90, 0, 0), base=False)


@model("baby_bundle", "home", "Swaddled baby in a blanket", tags=["baby", "newborn", "carry", "family"],
       grip={"two": [(-0.13, 0.0, 0.09), (0.13, 0.0, 0.09)]}, hold="upright", points={"face": (0.15, -0.06, 0.13)})
def baby_bundle(m):
    m.sphere(0.12, "fabric:#BFD8EE", loc=(0, 0, 0.1), scale=(1.6, 0.9, 0.85))
    m.sphere(0.075, "fabric:#BFD8EE", loc=(0.17, 0, 0.12), scale=(1, 1, 1))
    m.sphere(0.055, "plastic:#F0C8A8", loc=(0.17, -0.03, 0.125), scale=(0.9, 0.8, 1))
    for sd in (-1, 1):
        m.sphere(0.006, "rubber:#1A1412", loc=(0.17 + sd * 0.018, -0.08, 0.135))
    m.box((0.2, 0.012, 0.03), "fabric:#F2EEE6", loc=(0.0, -0.105, 0.1), rot=(0, 20, 0), bevel=0.008)


@model("ball", "home", "Red rubber ball with a stripe", tags=["ball", "toy", "play", "child"], grip={"one": (0, 0, 0.1)}, hold="upright",
       points={"top": (0, 0, 0.2)})
def ball(m):
    m.sphere(0.1, "plastic:#D9342B", loc=(0, 0, 0.1), segs=32, rings=18)
    m.torus(0.1, 0.012, "plastic:#F2EEE6", loc=(0, 0, 0.1), rot=(70, 0, 20), scale=1.002)


@model("baseball_bat", "home", "Wooden baseball bat with a black grip", tags=["bat", "baseball", "sport", "hit", "weapon"],
       grip={"one": (0, 0, 0.0)}, hold="tool", points={"sweet": (0, 0, 0.6), "tip": (0, 0, 0.79)}, handle=(-0.06, 0.16))
def baseball_bat(m):
    # a tool: the handle runs along +Z from the fist; "sweet" is the middle of the barrel, where a hit lands
    m.tube([(0, 0, -0.08), (0, 0, 0.2), (0, 0, 0.45), (0, 0, 0.78)], 0.016, "wood:#D8B27A", radii=[0.015, 0.017, 0.032, 0.04])
    m.sphere(0.04, "wood:#D8B27A", loc=(0, 0, 0.78), scale=(1, 1, 0.5))
    m.cyl(0.026, 0.02, "wood:#D8B27A", loc=(0, 0, -0.1), bevel=0.006)
    m.tube([(0, 0, -0.08), (0, 0, 0.16)], 0.018, "rubber:#1E1E1E")


@model("wood_stove", "home", "Cast-iron wood stove on legs with a window in its door", tags=["stove", "fire", "heat", "cottage", "cabin"],
       points={"door": (0, -0.28, 0.44), "fire": (0, -0.05, 0.4), "top": (0, 0, 0.8), "window": (0, -0.272, 0.44)},
       solid=True, surface=0.8, collide=[(0, 0, 0.44, 0.62, 0.52, 0.72)])
def wood_stove(m):
    # the door's window is an open recess: the set puts the glow (a light-following emission) in it
    IRON, DARK = "iron:#2A2522", "iron:#1A1715"
    m.box((0.6, 0.5, 0.6), IRON, loc=(0, 0, 0.14), bevel=0.03, base=True)
    m.box((0.66, 0.56, 0.05), DARK, loc=(0, 0, 0.74), bevel=0.012, base=True)
    m.box((0.64, 0.54, 0.04), DARK, loc=(0, 0, 0.12), bevel=0.01, base=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl(0.03, 0.13, DARK, loc=(sx * 0.25, sy * 0.19, 0.0), r2=0.022)
    m.box((0.44, 0.03, 0.34), DARK, loc=(0, -0.255, 0.27), bevel=0.012, base=True)       # door
    m.box((0.32, 0.02, 0.2), "paint:#0B0806", loc=(0, -0.268, 0.34), bevel=0.004, base=True)   # window recess
    for sx in (-1, 1):
        m.box((0.03, 0.02, 0.24), DARK, loc=(sx * 0.11, -0.272, 0.32), base=True)        # grate bars
    m.cyl(0.018, 0.08, "metal:#B89A5A", loc=(0.19, -0.29, 0.44), rot=(90, 0, 0), base=False)  # handle
    for sx in (-1, 1):
        for z in (0.2, 0.68):
            m.sphere(0.012, "metal:#6A6560", loc=(sx * 0.27, -0.252, z))
    m.cyl(0.08, 0.22, IRON, loc=(0, 0.1, 0.79))                                        # pipe collar
    m.box((0.18, 0.03, 0.06), DARK, loc=(0, -0.265, 0.17), bevel=0.006, base=True)       # ash lip


@model("batting_tee", "home", "T-ball batting tee: a rubber post on a weighted base", tags=["tee", "baseball", "sport", "ball"],
       points={"top": (0, 0, 0.6)}, solid=True, collide=[(0, 0, 0.3, 0.06, 0.06, 0.6), (0, 0, 0.015, 0.36, 0.36, 0.03)])
def batting_tee(m):
    # a ball sits on "top"; the post is solid, so a swing that clips the tee instead of the ball is a QC error
    m.cyl(0.18, 0.03, "rubber:#1E1E1E", bevel=0.01)
    m.cyl(0.022, 0.55, "rubber:#2A2A2A", loc=(0, 0, 0.03))
    m.cyl(0.032, 0.03, "rubber:#D9342B", loc=(0, 0, 0.57), r2=0.045)


@model("shovel", "outdoor", "Garden spade", tags=["shovel", "dig", "garden", "grave"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"blade": (0, 0, -0.85)})
def shovel(m):
    m.tube([(0, 0, -0.7), (0, 0, 0.35)], 0.016, "wood:#8A5B3C", smooth=0)
    m.tube([(-0.06, 0, 0.42), (0.06, 0, 0.42)], 0.014, "wood:#8A5B3C", smooth=0)
    m.tube([(-0.06, 0, 0.35), (-0.06, 0, 0.42)], 0.01, "metal:#555555", smooth=0)
    m.tube([(0.06, 0, 0.35), (0.06, 0, 0.42)], 0.01, "metal:#555555", smooth=0)
    m.extrude([(-0.1, -0.7), (0.1, -0.7), (0.1, -0.9), (0.0, -0.98), (-0.1, -0.9)], 0.01, "metal:#7E878C", bevel=0.003)


@model("watering_can", "outdoor", "Green watering can", tags=["watering can", "garden", "plants", "pour"], grip={"one": (0.12, 0, 0.2)},
       hold="upright", points={"spout": (-0.26, 0, 0.26)})
def watering_can(m):
    m.lathe([(0, 0), (0.09, 0), (0.095, 0.01), (0.095, 0.2), (0.07, 0.22), (0, 0.22)], "metal:#3F8A5A", segs=36)
    m.tube([(-0.08, 0, 0.05), (-0.17, 0, 0.16), (-0.24, 0, 0.25)], 0.012, "metal:#3F8A5A", radii=[0.02, 0.014, 0.012])
    m.cyl(0.03, 0.03, "metal:#3F8A5A", loc=(-0.25, 0, 0.255), rot=(0, -55, 0), base=False, r2=0.035)
    m.tube([(0.09, 0, 0.18), (0.14, 0, 0.21), (0.14, 0, 0.12), (0.09, 0, 0.06)], 0.01, "metal:#3F8A5A")


@model("pocket_watch", "home", "Gold pocket watch on a chain, its glass over a cream dial with black hands",
       tags=["watch", "pocket watch", "clock", "time", "antique", "gold"], grip={"one": (0, -0.006, 0.006)}, hold="upright",
       points={"face": (0, 0.03, 0.065), "crown": (0, 0, 0.142), "top": (0, 0, 0.15)},
       variants={"cracks": 0},
       spin={"hand_min": {"at": (0, 0.022, 0.065), "axis": "y", "rate": 150.0},
             "hand_hr": {"at": (0, 0.021, 0.065), "axis": "y", "rate": 12.5}})
def pocket_watch(m, cracks=0):
    """1.3x real size so it reads on a phone. The dial faces +Y, towards whoever holds it up to
    read it (on a table, turn it with "yaw": 180 to face the customer); the hand holds it from
    below. Its hands run backwards: in world time, so a rewind spins them the other way."""
    G = "metal:#D8A93B"
    zc = 0.065
    m.cyl(0.062, 0.03, G, loc=(0, -0.002, zc), rot=(90, 0, 0), base=False, bevel=0.012, segs=48)
    m.torus(0.058, 0.006, "metal:#B8862A", loc=(0, 0.014, zc), rot=(90, 0, 0), segs=48)
    m.cyl(0.054, 0.003, "ceramic:#F3E9D2", loc=(0, 0.016, zc), rot=(90, 0, 0), base=False, segs=48)
    for k in range(12):
        a = 2 * math.pi * k / 12
        L = 0.012 if k % 3 == 0 else 0.006
        r = 0.046
        m.box((0.004 if k % 3 == 0 else 0.0025, 0.002, L), "paint:#2A2020", loc=(r * math.sin(a), 0.0185, zc + r * math.cos(a)),
              rot=(0, math.degrees(a), 0), bevel=0)
    with m.part("hand_min"):
        m.box((0.004, 0.002, 0.042), "paint:#141010", loc=(0, 0.022, zc + 0.018), bevel=0)
    with m.part("hand_hr"):
        m.box((0.006, 0.002, 0.028), "paint:#141010", loc=(0, 0.021, zc + 0.011), bevel=0)
    m.cyl(0.006, 0.006, "metal:#B8862A", loc=(0, 0.024, zc), rot=(90, 0, 0), base=False)
    # the glass reads by its rim and a glint (a dome over the dial rendered it milky)
    m.box((0.003, 0.002, 0.03), "emit:#FFFFFF:1.5", loc=(0.03, 0.0195, zc + 0.024), rot=(0, 40, 0), bevel=0)
    for k in range(int(cracks)):
        a = 0.7 + 1.9 * k
        L = 0.05 - 0.008 * k
        m.box((0.0022, 0.002, L), "emit:#FFFFFF:2", loc=(0.012 * math.cos(a * 1.7), 0.028, zc + 0.01 * math.sin(a)),
              rot=(0, math.degrees(a), 0), bevel=0)
        m.box((0.0016, 0.002, L * 0.55), "paint:#2A2A30", loc=(0.02 * math.cos(a), 0.028, zc - 0.012 * math.sin(a * 1.3)),
              rot=(0, math.degrees(a + 0.8), 0), bevel=0)
    # crown, bow and a short loop of chain
    m.cyl(0.009, 0.014, G, loc=(0, 0, zc + 0.068), base=False, bevel=0.002)
    m.torus(0.016, 0.004, G, loc=(0, 0, zc + 0.088), rot=(90, 0, 0))
    for k in range(5):
        m.torus(0.007, 0.0022, G, loc=(0.008 + 0.012 * k, -0.004, zc + 0.1 - 0.011 * k * k * 0.5), rot=(90 * (k % 2), 0, 30 * k))