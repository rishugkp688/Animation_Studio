"""A small town at sunset: one place built from shared pieces, seen as four sets.

`town_street` (the main street: shops, a park across the road, the lane a bicycle rides in),
`town_park` (the shortcut path across the park), `town_crossing` (the junction with the traffic
light) and `granny_house` (a cottage on a quiet street). They share the road, kerb, shop and
lamp builders and one sunset, so cutting between them reads as one town. Roads run along X;
traffic in the near lane (y < 0) drives towards +X (a rider or a truck at yaw 90).
"""

from . import props as P
from .library import place_model
from .sets import Set

SUNSET = dict(sky=("#6A78B8", "#FFB27A"), strength=1.1, sun=dict(elev=15, azim=200, color="#FFA860", power=5.5),
              rig=dict(key="#FFC08A", rim="#FFB070", fill="#8A96C8", key_w=85, rim_w=200, fill_w=14, haze=0.005, world=0.85, exposure=0.3))

SHOP_COLOURS = ["#E9C9A0", "#C9DCE6", "#EED1C4", "#D6E3C3", "#F2E2B0", "#D9C4E0"]


def _town_set(sid, title):
    s = Set(sid, title, "exterior")
    s.surface, s.reverb = "concrete", (0.5, 0.05)
    s.default_time = "sunset"
    s.times = {"sunset": dict(SUNSET)}
    return s


def road_x(s, name, y0, y1, x0=-45, x1=45, dashes=True, zebra=()):
    """A road along X between y0 and y1 with a dashed centre line, and zebra crossings at x."""
    s.box(name, x0, y0, -0.05, x1, y1, 0.0, "asphalt:#5A5D64", solid=False, nav=False)
    yc = (y0 + y1) / 2
    if dashes:
        for i, x in enumerate(range(int(x0) + 1, int(x1), 4)):
            if any(abs(x - z) < 3.5 for z in zebra):
                continue
            s.box(f"{name}.dash{i}", x, yc - 0.07, 0.0, x + 2, yc + 0.07, 0.006, "paint:#F2D24B", solid=False, nav=False)
    for j, zx in enumerate(zebra):
        for k in range(int((y1 - y0) / 0.9)):
            y = y0 + 0.3 + k * 0.9
            s.box(f"{name}.zebra{j}_{k}", zx - 1.2, y, 0.0, zx + 1.2, y + 0.45, 0.007, "paint:#F2EEE6", solid=False, nav=False)


# Paving is flush with the floor people and props stand on (z 0): a sidewalk 10 cm up hid every
# foot and paw on it (found by QC creature.feet, 2026-12-01). The kerb keeps a low lip.
PAVING = 0.02
KERB = 0.06


def sidewalk_x(s, name, y_road, y_far, x0=-45, x1=45):
    """Kerb and paved sidewalk from the road edge y_road out to y_far (either side)."""
    lo, hi = sorted((y_road, y_far))
    sg = 1 if y_far > y_road else -1
    s.box(name + ".kerb", x0, min(y_road, y_road + sg * 0.15), 0.0, x1, max(y_road, y_road + sg * 0.15), KERB, "concrete:#B9B6AE", solid=False, nav=False)
    s.box(name, x0, lo, -0.05, x1, hi, PAVING, "pavers:#CFC6B8", solid=False, nav=False)


def shop(s, name, x, y, sign, colour, w=5.6, d=4.0, awning="#C9553F", yaw=0, lit=True):
    """A two-storey shop facing -Y (yaw 0): a cottage body with a sign over the door and a
    striped awning over the shop window."""
    P.cottage(s, name, x, y, w=w, d=d, wall_h=4.6, yaw=yaw, wall="plaster:" + colour, roof="shingle:#7A3B2E",
              door="#2F5D8C", lit=(lit, False), roof_h=1.3, chimney=False, sign=sign)
    if yaw == 0:
        fy = y - d / 2
        for i in range(6):
            col = awning if i % 2 == 0 else "#F2EEE6"
            x0 = x + w * 0.22 - 0.6 + i * 0.2
            s.box(f"{name}.awning{i}", x0, fy - 0.75, 2.35, x0 + 0.2, fy, 2.45, "fabric:" + col, solid=False, nav=False,
                  rx=-14)


def lamps_x(s, name, y, xs, lit=True, power=120):
    for i, x in enumerate(xs):
        P.street_lamp(s, f"{name}{i}", x, y, h=3.4, power=power, lit=lit)


def traffic_light(s, name, x, y, facing="-x"):
    """A signal on a pole whose three lamps face `facing` (where the traffic comes from). The
    lamps are named lights with glowing lenses: `NAME_red`, `NAME_amber`, `NAME_green`, switched
    per shot with "lights": {"NAME_red": 1, "NAME_green": 0} (red starts on, green off)."""
    s.add(name + ".pole", "cyl", (x, y, 1.6), (0.07, 0, 3.2), "iron:#2A2D31")
    s.add(name + ".foot", "cyl", (x, y, 0.1), (0.14, 0, 0.2), "iron:#2A2D31", solid=False)
    dx, dy = {"-x": (-0.18, 0.0), "x": (0.18, 0.0), "-y": (0.0, -0.18), "y": (0.0, 0.18)}[facing]
    hx, hy = x + dx, y + dy
    size = (0.18, 0.34, 0.95) if facing in ("-x", "x") else (0.34, 0.18, 0.95)
    s.add(name + ".head", "box", (hx, hy, 3.05), size, "paint:#2A2D31", solid=False, bevel=0.03)
    for k, (col, z) in enumerate((("red", 3.35), ("amber", 3.05), ("green", 2.75))):
        hexc = {"red": "#FF3B2E", "amber": "#FFB020", "green": "#3BE07A"}[col]
        lx, ly = hx + dx * 0.6, hy + dy * 0.6
        s.add(f"{name}_{col}.lens", "sphere", (lx, ly, z), 0.1, f"emit:{hexc}:6", solid=False, glow=f"{name}_{col}")
        s.light(name=f"{name}_{col}", type="point", at=(lx + dx, ly + dy, z), color=hexc, power=25, radius=0.08)
    s.times["sunset"].setdefault("lights", {}).update({f"{name}_red": 1, f"{name}_amber": 0, f"{name}_green": 0})


def park_edge(s, name, y, x0, x1, seed=0):
    """Grass beyond a low railing, with bushes and trees: the park side of a street."""
    s.box(name + ".grass", x0, y - 30, -0.05, x1, y, 0.04, "grass:#6FA34A", solid=False, nav=False)
    s.box(name + ".rail", x0, y - 0.05, 0.55, x1, y + 0.05, 0.62, "iron:#2E4C3B", solid=False)
    for i, x in enumerate(range(int(x0), int(x1), 3)):
        s.box(f"{name}.post{i}", x - 0.04, y - 0.04, 0.0, x + 0.04, y + 0.04, 0.62, "iron:#2E4C3B", solid=False)


# ====================================================================== sets
def town_street():
    """The main street at sunset. Shops along the far sidewalk (BAKERY, BOOKS, FLOWERS, CAFE,
    TOYS), the park across the road on the near side behind a railing, lamps lighting up, a
    parked car. Riders and the garbage truck use the near lane (y = -1.8) heading +X; a cat
    can dart out of the park bush at x = 9.6 (mark `cat_bush`)."""
    s = _town_set("town_street", "Main street (sunset)")
    s.bounds = (-30, -6.0, 30, 6.0)
    road_x(s, "road", -3.6, 3.6)
    sidewalk_x(s, "walk_n", 3.6, 6.4)
    sidewalk_x(s, "walk_s", -3.6, -6.2)
    for i, (x, sign) in enumerate(((-17.0, "TOYS"), (-11.0, "BAKERY"), (-5.0, "BOOKS"), (1.0, "FLOWERS"), (7.0, "CAFE"),
                                   (13.0, "POST"), (19.0, "BARBER"))):
        shop(s, f"shop{i}", x, 8.5, sign, SHOP_COLOURS[i % len(SHOP_COLOURS)], awning=["#C9553F", "#2F7A5D", "#2F5D8C"][i % 3])
    park_edge(s, "park", -6.3, -45, 45)
    for i, x in enumerate((-20, -12, -6, 9, 16, 24)):
        place_model(s, f"park_tree{i}", "tree_oak", x, -9.5 - (i % 2) * 2.5, yaw=i * 47, scale=1.1 + 0.15 * (i % 3))
    for i, x in enumerate((-9, -2.5, 1.5, 4.0, 9.6, 13)):
        place_model(s, f"park_bush{i}", "bush_round", x, -7.2, scale=1.0 + 0.2 * (i % 2))
    lamps_x(s, "lamp_n", 4.1, (-24, -14, -4, 6, 16, 26))
    lamps_x(s, "lamp_s", -4.1, (-19, -9, 11, 21))
    place_model(s, "hydrant", "fire_hydrant", 4.0, 4.2)
    place_model(s, "bin", "trash_can", -2.0, 4.4)
    place_model(s, "bench", "park_bench", -7.5, 5.6, yaw=0)
    place_model(s, "postbox", "mailbox", 12.8, 4.4)
    place_model(s, "parked_car", "car", -14.0, 2.5, yaw=90, variant={"color": "#D9A23A"})
    place_model(s, "parked_car2", "car", 22.0, 2.5, yaw=90, variant={"color": "#3C7AC9"})
    place_model(s, "sign", "street_sign", 14.5, -4.4, yaw=0)
    s.mark("lane_start", -14.0, -1.8, 90)
    s.mark("lane_mid", 0.0, -1.8, 90)
    s.mark("brake_spot", 1.0, -1.8, 90)
    s.mark("cat_bush", 9.6, -6.9, 180)
    s.mark("shop_door", 1.0, 5.6, 180)
    s.mark("walk_n_w", -10.0, 5.0, 90)
    s.mark("walk_n_e", 10.0, 5.0, -90)
    s.mark("walk_s", -3.0, -4.8, 90)
    s.zone("walk_n", "sidewalk", (-28.0, 4.7, 28.0, 6.2), facing=180)
    s.zone("walk_s", "sidewalk", (-28.0, -6.0, 28.0, -4.6), facing=0)
    s.zone("park_strip", "lawn", (-28.0, -12.0, 28.0, -6.7))
    s.keep_clear += [(-30, -3.7, 30, 3.7)]          # the road: traffic and riders
    s.points["shops"] = (1.0, 6.5, 2.5)
    s.points["street_far"] = (18.0, 0.0, 1.2)
    return s


def town_park():
    """The park: a paved path along X across the lawn, oaks and pines, benches, flower beds,
    lamps, a low fence at the back and houses beyond it. A runner takes the path towards +X."""
    s = _town_set("town_park", "Town park (sunset)")
    s.surface = "grass"
    s.bounds = (-20, -6.0, 20, 6.0)
    s.box("lawn", -45, -30, -0.05, 45, 30, 0.0, "grass:#6FA34A", solid=False, nav=False)
    s.box("path", -45, -1.2, 0.0, 45, 1.2, 0.02, "pavers:#D8CFBE", solid=False, nav=False)
    s.box("path_branch", 5.0, 1.2, 0.0, 7.2, 14.0, 0.02, "pavers:#D8CFBE", solid=False, nav=False)
    for i, (x, y, m, sc) in enumerate(((-14, 4.5, "tree_oak", 1.2), (-6, -5.0, "tree_oak", 1.0), (2, 5.5, "pine_tree", 1.1),
                                       (11, -4.5, "tree_oak", 1.3), (16, 5.0, "pine_tree", 1.0), (-20, -6, "pine_tree", 1.2),
                                       (22, -7, "tree_oak", 1.2))):
        place_model(s, f"tree{i}", m, x, y, yaw=i * 33, scale=sc)
    for i, (x, y, yaw) in enumerate(((-9.0, 2.2, 0), (8.5, 2.2, 0), (0.0, -2.3, 180))):
        place_model(s, f"bench{i}", "park_bench", x, y, yaw=yaw)
    for i, x in enumerate((-16, -3, 3, 13)):
        place_model(s, f"flowers{i}", "flower_bed", x, -2.6 if i % 2 else 2.7, yaw=0)
    for i, (x, y) in enumerate(((-11, -3.2), (4, 3.4), (14, 3.4), (-1, -3.6))):
        place_model(s, f"bush{i}", "bush_round", x, y, scale=0.9 + 0.2 * (i % 2))
    lamps_x(s, "lamp", 1.7, (-12, 0, 12), power=90)
    P.fence(s, "fence", -45, 12.0, 45, 12.0, h=1.0, mat="paint:#F2EEE6")
    for i, x in enumerate((-18, -9, 0, 9, 18)):
        P.cottage(s, f"house{i}", x, 16.0, w=5.0, d=4.0, wall_h=3.0, wall="plaster:" + SHOP_COLOURS[i], lit=(True, False), seed=i)
    s.zone("lawn_n", "lawn", (-20.0, 1.6, 20.0, 11.0))
    s.zone("lawn_s", "lawn", (-20.0, -11.0, 20.0, -1.6))
    s.keep_clear += [(-45, -1.3, 45, 1.3), (4.9, 1.2, 7.3, 14.0)]     # the paths
    s.mark("path_w", -14.0, 0.0, 90)
    s.mark("path_mid", 0.0, 0.0, 90)
    s.mark("path_e", 14.0, 0.0, 90)
    return s


def town_crossing():
    """The junction: the main street (along X) crosses a side street (along Y) with zebra
    crossings, a traffic light for the near lane at the corner (lamps `signal_red` /
    `signal_amber` / `signal_green`, facing the traffic coming from -X), a stop line at x = -5,
    and shops on the far corners."""
    s = _town_set("town_crossing", "Junction with the traffic light (sunset)")
    s.bounds = (-20, -12, 20, 12)
    road_x(s, "road", -3.6, 3.6, zebra=(-4.0, 4.0))
    s.box("side_road", -3.6, -45, -0.05, 3.6, 45, 0.0, "asphalt:#5A5D64", solid=False, nav=False)
    s.box("stop_line", -5.6, -3.5, 0.0, -5.3, -0.1, 0.007, "paint:#F2EEE6", solid=False, nav=False)
    for qx in (-1, 1):
        for qy in (-1, 1):
            x0, x1 = sorted((qx * 3.6, qx * 45))
            y0, y1 = sorted((qy * 3.6, qy * 45))
            s.box(f"corner{qx}{qy}", x0, y0, -0.05, x1, y1, PAVING, "pavers:#CFC6B8", solid=False, nav=False)
    for i, (x, sign) in enumerate(((-15.0, "BAKERY"), (-9.0, "MARKET"), (9.0, "PHARMACY"), (15.0, "CINEMA"))):
        shop(s, f"shop{i}", x, 8.5, sign, SHOP_COLOURS[(i + 2) % len(SHOP_COLOURS)], awning=["#2F5D8C", "#C9553F"][i % 2])
    for i, x in enumerate((-15.0, -9.0, 9.0, 15.0)):
        P.cottage(s, f"house{i}", x, -9.5, w=5.0, d=4.0, wall_h=3.0, yaw=180, wall="plaster:" + SHOP_COLOURS[i], lit=(True, False), seed=i)
    traffic_light(s, "signal", -4.6, -4.4, facing="-x")
    lamps_x(s, "lamp", 4.1, (-12, 12))
    lamps_x(s, "lamp_s", -4.1, (12,))
    place_model(s, "bin", "trash_can", -6.5, -4.4)
    place_model(s, "hydrant", "fire_hydrant", 5.5, -4.3)
    place_model(s, "sign", "street_sign", 4.6, 4.3, yaw=180)
    for qx in (-1, 1):
        for qy in (-1, 1):
            x0, x1 = sorted((qx * 4.2, qx * 20.0))
            y0, y1 = sorted((qy * 4.0, qy * 6.2))
            s.zone(f"corner{'e' if qx > 0 else 'w'}{'n' if qy > 0 else 's'}", "sidewalk", (x0, y0, x1, y1), facing=0 if qy < 0 else 180)
    s.keep_clear += [(-45, -3.7, 45, 3.7), (-3.7, -45, 3.7, 45), (-5.6, -6.2, -2.4, -3.6), (2.4, -6.2, 5.6, -3.6)]   # roads, crossings
    s.mark("stop_truck", -9.0, -1.8, 90)
    s.mark("run_in", -18.0, -4.8, 90)
    s.mark("corner_sw", -5.5, -4.9, 90)
    s.points["signal"] = (-4.8, -4.4, 3.05)
    return s


def granny_house():
    """A cottage on a quiet street at sunset: a white picket fence with a gate in line with the
    green front door, a path through flower beds, a mailbox, the sidewalk and the road in front,
    an oak by the house. The door is at (0, 3.5); someone answering it stands at mark `door`."""
    s = _town_set("granny_house", "Grandma's cottage (sunset)")
    s.surface = "concrete"
    s.bounds = (-9, -6.0, 9, 4.2)
    road_x(s, "road", -10.0, -3.0, dashes=True)
    sidewalk_x(s, "walk", -3.0, -0.4)
    s.box("garden", -45, -0.4, -0.05, 45, 30, 0.03, "grass:#6FA34A", solid=False, nav=False)
    s.box("garden_path", -0.7, -0.4, 0.0, 0.7, 3.4, 0.045, "pavers:#D8CFBE", solid=False, nav=False)
    P.cottage(s, "cottage", 1.08, 5.5, w=6.0, d=4.0, wall_h=2.9, wall="plaster:#F2E6D0", roof="shingle:#6E3A2E",
              door="#3E7A5A", lit=(True, False), seed=3)
    for side, (x0, x1) in (("l", (-8.0, -0.75)), ("r", (0.75, 8.0))):
        P.fence(s, f"fence_{side}", x0, -0.3, x1, -0.3, h=0.85, mat="paint:#F5F2EA")
    for i, (x, y) in enumerate(((-2.6, 1.2), (2.6, 1.2), (-4.6, 2.6), (4.6, 2.6))):
        place_model(s, f"flowers{i}", "flower_bed", x, y, yaw=0)
    place_model(s, "postbox", "mailbox", 1.3, -0.75)
    place_model(s, "oak", "tree_oak", -6.2, 3.2, yaw=40, scale=1.2)
    place_model(s, "bush", "bush_round", 6.3, 0.6)
    lamps_x(s, "lamp", -2.6, (-7.0, 8.0), power=100)
    place_model(s, "car_far", "car", -12.0, -4.5, yaw=90, variant={"color": "#8A4F9E"})
    s.zone("yard_l", "yard", (-8.5, 0.1, -1.0, 3.6))
    s.zone("yard_r", "yard", (1.0, 0.1, 8.5, 3.6))
    s.zone("walk", "sidewalk", (-9.0, -2.8, 9.0, -0.6), facing=180)
    s.zone("garden_l", "garden", (-16.0, 0.1, -9.0, 9.0))          # the neighbours' gardens either side
    s.zone("garden_r", "garden", (9.0, 0.1, 16.0, 9.0))
    s.keep_clear += [(-0.9, -3.0, 0.9, 4.0), (-10, -10, 10, -3.0)]   # the garden path and gate, the road
    s.mark("door", 0.0, 3.0, 0)
    s.mark("doorstep", 0.0, 2.05, 180)
    s.mark("gate", 0.0, -0.3, 180)
    s.mark("kerb", -1.6, -1.6, 90)
    s.points["door"] = (0.0, 3.45, 1.2)
    return s


LIBRARY = {"town_street": town_street, "town_park": town_park, "town_crossing": town_crossing, "granny_house": granny_house}
