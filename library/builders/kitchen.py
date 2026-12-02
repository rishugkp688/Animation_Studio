"""Kitchen and food: pots, pans, crockery, food, the stove."""

import math

from . import model
from .mk import rounded_rect

IRON = "iron:#26221F"
STEEL = "metal:#B9BEC4"
BLACK = "rubber:#1C1917"


def _handles(m, r_body, z, mat=BLACK, reach=0.05, gap=0.05, r=0.012):
    for sd in (-1, 1):
        x0 = sd * (r_body - 0.004)
        m.tube([(x0, -gap, z), (sd * (r_body + reach * 0.55), -gap * 0.9, z + 0.004), (sd * (r_body + reach), 0, z + 0.006),
                (sd * (r_body + reach * 0.55), gap * 0.9, z + 0.004), (x0, gap, z)], r, mat)


@model("soup_pot", "kitchen", "Enamel soup pot with two loop handles, full of golden soup",
       tags=["pot", "cooking", "soup", "stew"], grip={"two": [(-0.225, 0, 0.165), (0.225, 0, 0.165)]}, hold="upright",
       points={"top": (0, 0, 0.21), "steam": (0, 0, 0.2), "soup": (0, 0, 0.17)},
       variants={"color": "#B8392B", "soup": "#E0A23A", "lid": False},
       inside={"r": 0.162, "bottom": 0.016, "rim": 0.2, "fill": 0.166, "wall": 0.008})
def soup_pot(m, color="#B8392B", soup="#E0A23A", lid=False):
    R, H, t = 0.17, 0.2, 0.008
    m.lathe([(0, 0), (R - 0.015, 0), (R - 0.004, 0.006), (R, 0.02), (R, H - 0.01), (R + 0.008, H), (R + 0.006, H + 0.006),
             (R - t, H + 0.002), (R - t, 0.016), (0, 0.016)], f"ceramic:{color}", segs=48)
    m.lathe([(R + 0.001, H - 0.004), (R + 0.009, H + 0.001), (R + 0.007, H + 0.007), (R - t - 0.001, H + 0.003)], "metal:#2A2624", segs=48)
    m.cyl(R - t - 0.001, 0.003, f"ceramic:{soup}", loc=(0, 0, H - 0.035))
    for i, (dx, dy, c) in enumerate(((0.05, 0.03, "#E2733A"), (-0.06, 0.04, "#7FAE4A"), (0.01, -0.07, "#E2733A"), (-0.04, -0.03, "#F1D79A"), (0.08, -0.03, "#7FAE4A"))):
        m.box((0.03, 0.03, 0.02), f"ceramic:{c}", loc=(dx, dy, H - 0.032), rot=(0, 0, 30 * i), bevel=0.006)
    _handles(m, R, 0.165, reach=0.05)
    if lid:
        m.lathe([(0, H + 0.06), (0.05, H + 0.055), (0.12, H + 0.035), (R + 0.004, H + 0.006), (R + 0.004, H + 0.002), (0, H + 0.02)], f"ceramic:{color}", segs=48)
        m.cyl(0.022, 0.03, BLACK, loc=(0, 0, H + 0.055), bevel=0.008)


@model("stock_pot", "kitchen", "Tall steel stock pot with lid", tags=["pot", "cooking"],
       grip={"two": [(-0.215, 0, 0.27), (0.215, 0, 0.27)]}, hold="upright", points={"top": (0, 0, 0.36)})
def stock_pot(m):
    R, H = 0.16, 0.3
    m.lathe([(0, 0), (R - 0.01, 0), (R, 0.012), (R, H), (R - 0.006, H + 0.004), (R - 0.006, 0.01), (0, 0.01)], STEEL, segs=48)
    m.lathe([(0, H + 0.05), (0.05, H + 0.045), (R + 0.006, H + 0.004), (R + 0.006, H), (0, H + 0.012)], STEEL, segs=48)
    m.cyl(0.02, 0.025, BLACK, loc=(0, 0, H + 0.045), bevel=0.006)
    _handles(m, R, 0.27, mat=STEEL, reach=0.05)


@model("frying_pan", "kitchen", "Cast-iron frying pan with a long handle", tags=["pan", "cooking", "weapon"],
       grip={"one": (0, 0, 0.0)}, hold="tool", points={"top": (0, 0, 0.32)})
def frying_pan(m):
    # modelled as a tool: the handle runs along +Z from the fist, the pan at its end
    R = 0.15
    m.lathe([(0, 0), (R - 0.02, 0), (R, 0.04), (R + 0.006, 0.045), (R - 0.006, 0.045), (R - 0.022, 0.008), (0, 0.008)], IRON, loc=(0, 0, 0.34), rot=(90, 0, 0), segs=40)
    m.tube([(0, 0, -0.08), (0, 0, 0.1), (0, 0, 0.2)], 0.016, "wood:#5B3A24")
    m.cyl(0.02, 0.04, IRON, loc=(0, 0, 0.18))


@model("ladle", "kitchen", "Steel soup ladle", tags=["ladle", "cooking", "soup"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"bowl": (0, -0.03, 0.34)}, handle=(-0.03, 0.12))
def ladle(m):
    m.tube([(0, 0, -0.06), (0, 0, 0.22), (0, -0.015, 0.31), (0, -0.05, 0.345)], 0.009, STEEL)
    m.lathe([(0, -0.055), (0.04, -0.045), (0.06, -0.015), (0.062, 0.0), (0.056, 0.0), (0.035, -0.04), (0, -0.048)], STEEL, loc=(0, -0.1, 0.35), rot=(-15, 0, 0), smooth_profile=2)
    m.tube([(0, 0, -0.07), (0, 0.012, -0.09), (0, 0.025, -0.075)], 0.007, STEEL)


@model("wooden_spoon", "kitchen", "Wooden cooking spoon", tags=["spoon", "cooking", "stir"], grip={"one": (0, 0, 0.0)}, hold="tool",
       points={"tip": (0, 0, 0.36), "bowl": (0, 0, 0.31)}, handle=(-0.04, 0.15))
def wooden_spoon(m):
    m.tube([(0, 0, -0.07), (0, 0, 0.27)], 0.011, "wood:#C99A62", radii=[0.012, 0.009])
    m.sphere(0.04, "wood:#C99A62", loc=(0, 0, 0.31), scale=(0.75, 0.35, 1.1))


@model("bowl", "kitchen", "Ceramic soup bowl", tags=["bowl", "soup", "food", "dish"],
       grip={"two": [(-0.1, 0, 0.04), (0.1, 0, 0.04)]}, hold="upright", points={"top": (0, 0, 0.08), "steam": (0, 0, 0.07)},
       variants={"color": "#E9E1D2", "band": "#3C6E9E", "soup": None},
       inside={"r": 0.07, "bottom": 0.02, "rim": 0.078, "fill": None, "wall": 0.01})
def bowl(m, color="#E9E1D2", band="#3C6E9E", soup=None):
    m.lathe([(0, 0), (0.045, 0), (0.05, 0.012), (0.085, 0.045), (0.1, 0.075), (0.098, 0.08), (0.09, 0.075), (0.078, 0.048), (0.04, 0.02), (0, 0.02)], f"ceramic:{color}", segs=40)
    m.lathe([(0.093, 0.058), (0.1, 0.068), (0.1, 0.07), (0.094, 0.06)], f"ceramic:{band}", segs=40)
    if soup:
        m.cyl(0.082, 0.002, f"ceramic:{soup}", loc=(0, 0, 0.058))


@model("plate", "kitchen", "Dinner plate", tags=["plate", "dish", "food"], grip={"two": [(-0.14, 0, 0.012), (0.14, 0, 0.012)]}, hold="upright",
       points={"top": (0, 0, 0.02)}, variants={"color": "#F4F0E8", "rim": "#7FA3B8"})
def plate(m, color="#F4F0E8", rim="#7FA3B8"):
    m.lathe([(0, 0), (0.07, 0), (0.08, 0.008), (0.13, 0.016), (0.14, 0.02), (0.135, 0.022), (0.08, 0.013), (0, 0.012)], f"ceramic:{color}", segs=48)
    m.lathe([(0.122, 0.0175), (0.136, 0.0205), (0.134, 0.0215), (0.12, 0.0185)], f"ceramic:{rim}", segs=48)


@model("mug", "kitchen", "Mug with handle", tags=["mug", "cup", "drink", "coffee", "tea"], grip={"one": (0.085, 0, 0.06)}, hold="upright",
       points={"top": (0, 0, 0.12), "steam": (0, 0, 0.115), "lip": (0, -0.05, 0.12)}, variants={"color": "#D9654B", "drink": "#5A3420"},
       inside={"r": 0.046, "bottom": 0.01, "rim": 0.118, "fill": 0.095, "wall": 0.006})
def mug(m, color="#D9654B", drink="#5A3420"):
    m.lathe([(0, 0), (0.048, 0), (0.052, 0.006), (0.052, 0.115), (0.046, 0.118), (0.046, 0.01), (0, 0.01)], f"ceramic:{color}", segs=36)
    m.cyl(0.046, 0.002, f"ceramic:{drink}", loc=(0, 0, 0.095))
    m.tube([(0.05, 0, 0.095), (0.078, 0, 0.09), (0.085, 0, 0.06), (0.078, 0, 0.03), (0.05, 0, 0.025)], 0.009, f"ceramic:{color}")


@model("teacup", "kitchen", "Teacup on a saucer", tags=["cup", "tea", "drink"], grip={"one": (0.07, 0, 0.05)}, hold="upright",
       points={"top": (0, 0, 0.08), "steam": (0, 0, 0.075), "lip": (0, -0.054, 0.077)},
       inside={"r": 0.046, "bottom": 0.02, "rim": 0.077, "fill": 0.062, "wall": 0.006})
def teacup(m):
    m.lathe([(0, 0), (0.06, 0), (0.075, 0.01), (0.07, 0.014), (0, 0.008)], "ceramic:#F3EEE4", segs=36)
    m.lathe([(0, 0.012), (0.025, 0.012), (0.048, 0.04), (0.056, 0.075), (0.052, 0.077), (0.044, 0.042), (0, 0.02)], "ceramic:#F3EEE4", segs=36)
    m.lathe([(0.053, 0.066), (0.057, 0.072), (0.055, 0.074), (0.051, 0.068)], "metal:#C9A24A", segs=36)
    m.cyl(0.046, 0.002, "ceramic:#B5672E", loc=(0, 0, 0.062))
    m.tube([(0.05, 0, 0.065), (0.07, 0, 0.06), (0.072, 0, 0.042), (0.048, 0, 0.034)], 0.006, "ceramic:#F3EEE4")


@model("kettle", "kitchen", "Stovetop kettle with a curved spout and top handle", tags=["kettle", "tea", "pour", "water"],
       grip={"one": (0, 0, 0.3)}, hold="upright", points={"spout": (0, -0.2, 0.2), "top": (0, 0, 0.32), "steam": (0, -0.2, 0.21)},
       variants={"color": "#2E7D6B"})
def kettle(m, color="#2E7D6B"):
    m.lathe([(0, 0), (0.12, 0), (0.135, 0.02), (0.14, 0.07), (0.125, 0.15), (0.08, 0.2), (0.04, 0.21), (0, 0.21)], f"ceramic:{color}", segs=44)
    m.cyl(0.04, 0.02, f"ceramic:{color}", loc=(0, 0, 0.205))
    m.sphere(0.018, BLACK, loc=(0, 0, 0.23))
    m.tube([(0, -0.12, 0.06), (0, -0.16, 0.12), (0, -0.19, 0.18), (0, -0.205, 0.205)], 0.02, f"ceramic:{color}", radii=[0.028, 0.02, 0.014, 0.012])
    m.tube([(-0.085, 0, 0.17), (-0.07, 0, 0.27), (0, 0, 0.31), (0.07, 0, 0.27), (0.085, 0, 0.17)], 0.012, BLACK)


@model("teapot", "kitchen", "Round china teapot", tags=["teapot", "tea", "pour"], grip={"one": (0.15, 0, 0.11)}, hold="upright",
       points={"spout": (-0.19, 0, 0.17), "top": (0, 0, 0.22), "steam": (-0.19, 0, 0.18)}, variants={"color": "#F1ECE2", "flower": "#C2476B"})
def teapot(m, color="#F1ECE2", flower="#C2476B"):
    m.lathe([(0, 0), (0.07, 0), (0.08, 0.01), (0.115, 0.06), (0.12, 0.1), (0.1, 0.15), (0.06, 0.17), (0, 0.17)], f"ceramic:{color}", segs=44)
    m.lathe([(0, 0.2), (0.02, 0.197), (0.06, 0.18), (0.065, 0.168), (0, 0.168)], f"ceramic:{color}", segs=36)
    m.sphere(0.018, f"ceramic:{flower}", loc=(0, 0, 0.205))
    m.tube([(-0.1, 0, 0.05), (-0.15, 0, 0.09), (-0.175, 0, 0.15), (-0.195, 0, 0.175)], 0.02, f"ceramic:{color}", radii=[0.026, 0.018, 0.013, 0.011])
    m.tube([(0.105, 0, 0.14), (0.16, 0, 0.14), (0.17, 0, 0.09), (0.11, 0, 0.05)], 0.011, f"ceramic:{color}")
    m.sphere(0.012, "ceramic:#F2C94C", loc=(0, -0.121, 0.095), scale=(1, 0.35, 1))
    for k in range(6):
        a = 2 * math.pi * k / 6
        m.sphere(0.012, f"ceramic:{flower}", loc=(0.022 * math.cos(a), -0.12, 0.095 + 0.022 * math.sin(a)), scale=(1, 0.35, 1))


@model("bread_loaf", "kitchen", "Crusty bread loaf with scored top", tags=["bread", "food", "bakery"],
       grip={"two": [(-0.12, 0, 0.05), (0.12, 0, 0.05)]}, hold="upright", points={"top": (0, 0, 0.1)})
def bread_loaf(m):
    m.blob(0.13, "ceramic:#B8732F", loc=(0, 0, 0.052), scale=(1.0, 0.6, 0.42), noise=0.05, seed=3)
    for k in range(3):
        m.sphere(0.04, "ceramic:#EBC583", loc=(-0.07 + 0.07 * k, 0, 0.098), scale=(0.28, 1.25, 0.12), rot=(0, 0, 32))


@model("apple", "kitchen", "Red apple with a leaf", tags=["apple", "fruit", "food"], grip={"one": (0, 0, 0.04)}, hold="upright",
       points={"top": (0, 0, 0.09)}, variants={"color": "#C9302C"})
def apple(m, color="#C9302C"):
    m.lathe([(0, 0.006), (0.02, 0), (0.042, 0.012), (0.05, 0.04), (0.045, 0.068), (0.025, 0.08), (0.008, 0.074), (0, 0.07)], f"plastic:{color}", segs=32, smooth_profile=4, sharp=None)
    m.tube([(0, 0, 0.07), (0.003, 0, 0.09), (0.008, 0, 0.098)], 0.004, "bark:#5A3A22")
    m.sphere(0.018, "leaf:#4E8B3A", loc=(0.02, 0, 0.092), scale=(1.2, 0.25, 0.5), rot=(0, -25, 0))


@model("jar", "kitchen", "Glass preserve jar with a gingham lid", tags=["jar", "jam", "food"], grip={"one": (0, 0, 0.07)}, hold="upright",
       points={"top": (0, 0, 0.16)}, variants={"fill": "#B5333A"})
def jar(m, fill="#B5333A"):
    m.lathe([(0, 0), (0.055, 0), (0.06, 0.01), (0.06, 0.11), (0.045, 0.13), (0, 0.13)], f"ceramic:{fill}", segs=32)
    m.cyl(0.047, 0.02, "metal:#C9A24A", loc=(0, 0, 0.128), bevel=0.004)
    m.cyl(0.07, 0.004, "fabric:#D9473B", loc=(0, 0, 0.146), r2=0.06)


@model("milk_bottle", "kitchen", "Glass milk bottle", tags=["milk", "bottle", "drink"], grip={"one": (0, 0, 0.09)}, hold="upright",
       points={"top": (0, 0, 0.24), "spout": (0, 0, 0.24)})
def milk_bottle(m):
    m.lathe([(0, 0), (0.045, 0), (0.05, 0.01), (0.05, 0.13), (0.03, 0.19), (0.024, 0.22), (0.026, 0.235), (0, 0.235)], "ceramic:#F7F5EF", segs=32)
    m.cyl(0.027, 0.012, "metal:#3C7AC9", loc=(0, 0, 0.228))


@model("cutting_board", "kitchen", "Wooden chopping board with vegetables", tags=["board", "cooking", "chop"],
       grip={"two": [(-0.2, 0, 0.02), (0.2, 0, 0.02)]}, hold="upright", points={"top": (0, 0, 0.03)})
def cutting_board(m):
    m.extrude(rounded_rect(0.42, 0.26, 0.04), 0.03, "wood:#C99A62", axis="z", loc=(0, 0, 0.015), bevel=0.006)
    m.cyl(0.012, 0.031, "wood:#8A5B3C", loc=(0.18, 0, 0))
    for k in range(4):
        m.cyl(0.028, 0.012, "ceramic:#E2733A", loc=(-0.12 + 0.035 * k, 0.03, 0.03), rot=(90, 0, 0), base=False)
    m.blob(0.04, "leaf:#5C9E3E", loc=(0.06, -0.03, 0.05), scale=(1, 1, 0.8), seed=4)


@model("kitchen_knife", "kitchen", "Chef's knife", tags=["knife", "cooking"], grip={"one": (0, 0, 0.0)}, hold="tool", points={"tip": (0, 0, 0.3)})
def kitchen_knife(m):
    m.box((0.026, 0.02, 0.11), BLACK, loc=(0, 0, 0.0), bevel=0.006)
    m.extrude([(-0.002, 0.06), (0.024, 0.06), (0.03, 0.2), (0.0, 0.3), (-0.004, 0.2)], 0.004, STEEL, rot=(0, 0, 90))


@model("stove", "kitchen", "Enamel kitchen stove with four burners, knobs and an oven door with a window",
       tags=["stove", "cooker", "oven", "kitchen"], solid=True, surface=0.94,
       points={"burner_fl": (-0.17, -0.12, 0.94), "burner_fr": (0.17, -0.12, 0.94), "burner_bl": (-0.17, 0.12, 0.94),
               "burner_br": (0.17, 0.12, 0.94), "oven": (0, -0.33, 0.45), "knobs": (0, -0.34, 0.83)},
       collide=[(0, -0.01, 0.46, 0.77, 0.72, 0.92), (0, 0.305, 1.0, 0.77, 0.06, 0.12)],
       variants={"color": "#E9E2D2", "trim": "#2A2624"})
def stove(m, color="#E9E2D2", trim="#2A2624"):
    W, D, H = 0.76, 0.66, 0.9
    m.box((W, D, H), f"ceramic:{color}", loc=(0, 0, 0), base=True, bevel=0.025)
    m.box((W + 0.01, D + 0.01, 0.025), f"metal:{trim}", loc=(0, 0, H - 0.005), base=True, bevel=0.006)
    m.box((W - 0.1, 0.02, 0.5), f"ceramic:{color}", loc=(0, -D / 2 - 0.006, 0.12), base=True, bevel=0.012)
    m.box((W - 0.24, 0.01, 0.22), "glass:#1C1410", loc=(0, -D / 2 - 0.017, 0.34), base=True, bevel=0.01)
    m.box((W - 0.26, 0.004, 0.2), "emit:#FF8A3A:0.6", loc=(0, -D / 2 - 0.012, 0.35), base=True, bevel=0.0)
    m.tube([(-0.22, -D / 2 - 0.02, 0.6), (-0.22, -D / 2 - 0.06, 0.6), (0.22, -D / 2 - 0.06, 0.6), (0.22, -D / 2 - 0.02, 0.6)], 0.012, STEEL)
    m.box((W, 0.06, 0.14), f"ceramic:{color}", loc=(0, -D / 2 + 0.01, 0.75), base=True, bevel=0.015)
    for k in range(4):
        x = -0.27 + 0.18 * k
        m.cyl(0.026, 0.03, f"metal:{trim}", loc=(x, -D / 2 - 0.035, 0.82), rot=(90, 0, 0), base=False, bevel=0.006)
        m.box((0.006, 0.01, 0.03), "ceramic:#F4F0E8", loc=(x, -D / 2 - 0.052, 0.825), bevel=0.002)
    for x, y in ((-0.17, -0.12), (0.17, -0.12), (-0.17, 0.12), (0.17, 0.12)):
        m.cyl(0.1, 0.012, "iron:#1A1816", loc=(x, y, H + 0.018), bevel=0.003)
        for k in range(4):
            a = math.pi / 4 * (2 * k + 1)
            m.box((0.2, 0.014, 0.012), "iron:#1A1816", loc=(x, y, H + 0.034), rot=(0, 0, math.degrees(a)), bevel=0.003)
        m.torus(0.05, 0.006, "iron:#3A3530", loc=(x, y, H + 0.03))
    # back splash rail with a clock
    m.box((W, 0.05, 0.16), f"ceramic:{color}", loc=(0, D / 2 - 0.025, H), base=True, bevel=0.012)
    m.cyl(0.045, 0.01, "ceramic:#F4F0E8", loc=(0, D / 2 - 0.055, H + 0.08), rot=(90, 0, 0), base=False)
    m.box((W - 0.02, D - 0.02, 0.06), f"metal:{trim}", loc=(0, 0, 0), base=True, bevel=0.01)


@model("sink_unit", "kitchen", "Kitchen counter section with a steel sink and a swan-neck tap",
       tags=["sink", "counter", "kitchen", "tap"], solid=True, surface=0.92, points={"tap": (0, 0.18, 1.15), "basin": (0, 0, 0.85)},
       collide=[(0, 0, 0.46, 1.03, 0.65, 0.92), (0, 0.2, 1.08, 0.08, 0.08, 0.3)])
def sink_unit(m):
    W, D, H = 1.0, 0.62, 0.88
    m.box((W, D, H), "wood:#7FA08A", loc=(0, 0, 0), base=True, bevel=0.012)
    for sd in (-1, 1):
        m.box((W / 2 - 0.04, 0.02, H - 0.2), "wood:#8DB099", loc=(sd * W / 4, -D / 2 - 0.004, 0.12), base=True, bevel=0.012)
        m.box((0.1, 0.02, 0.02), STEEL, loc=(sd * 0.06, -D / 2 - 0.02, H - 0.17), bevel=0.006)
    m.box((W + 0.03, D + 0.03, 0.04), "ceramic:#3E3B38", loc=(0, 0, H), base=True, bevel=0.006)
    m.box((0.56, 0.38, 0.02), STEEL, loc=(0, -0.02, H + 0.031), base=True, bevel=0.01)
    m.box((0.5, 0.32, 0.02), "metal:#8E949A", loc=(0, -0.02, H + 0.036), base=True, bevel=0.01)
    m.tube([(0, 0.2, H + 0.04), (0, 0.2, H + 0.3), (0, 0.12, H + 0.36), (0, 0.05, H + 0.32), (0, 0.05, H + 0.26)], 0.016, STEEL)
    for sd in (-1, 1):
        m.cyl(0.018, 0.05, STEEL, loc=(sd * 0.1, 0.2, H + 0.04))
        m.box((0.05, 0.012, 0.012), STEEL, loc=(sd * 0.1, 0.2, H + 0.095), bevel=0.004)


@model("coffee_cup", "kitchen", "Takeaway coffee cup with a white lid and a brown sleeve",
       tags=["coffee", "cup", "takeaway", "drink", "cafe"], grip={"one": (0.062, 0, 0.1)}, hold="upright",
       points={"top": (0, 0, 0.2), "lid": (0, -0.02, 0.2), "steam": (0, -0.02, 0.21), "lip": (0, -0.03, 0.2)},
       variants={"color": "#F4F1EA", "sleeve": "#9A6A42"},
       inside={"r": 0.05, "bottom": 0.01, "rim": 0.19, "fill": 0.17, "wall": 0.004})
def coffee_cup(m, color="#F4F1EA", sleeve="#9A6A42"):
    m.lathe([(0, 0), (0.048, 0), (0.062, 0.185), (0.058, 0.188), (0.044, 0.006), (0, 0.006)], f"paint:{color}", segs=36)
    m.lathe([(0.052, 0.06), (0.06, 0.06), (0.064, 0.13), (0.056, 0.13)], f"paint:{sleeve}", segs=36, close=True)
    m.lathe([(0, 0.185), (0.066, 0.185), (0.066, 0.2), (0.05, 0.205), (0.0, 0.207)], "plastic:#FFFFFF", segs=36)
    m.box((0.02, 0.006, 0.004), "paint:#2A2020", loc=(0, -0.035, 0.206), bevel=0)
