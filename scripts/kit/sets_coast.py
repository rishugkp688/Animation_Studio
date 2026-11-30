"""Coastal village locations: the harbour, the lighthouse point, the keeper's cottage, the
lighthouse stair and lamp room, and a child's bedroom in a fisherman's cottage.

Built from `kit/props.py` so every place has patterned surfaces, eye-level clutter and light
sources you can see. Registered into `sets.LIBRARY` at the bottom of sets.py.
Coordinates follow sets.py: metres, floor z = 0, cameras usually look from -Y toward +Y.
"""

import math

from . import props as P
from .library import place_model
from .mathx import hash01
from .sets import Set, window, chair, NIGHT_HOUSE

# Times of day shared by the coast. "storm" is a wet, cold night with a low key; "dusk" has the
# sun just above the sea; "dawn" is the morning after.
COAST_TIMES = {
    "dusk": dict(sky=("#33466F", "#F2A660"), strength=0.85, sun=dict(elev=8, azim=-115, color="#FF9A5A", power=5.5),
                 rig=dict(key="#FFB27A", rim="#FF9A5A", fill="#55628A", key_w=80, rim_w=200, fill_w=10, haze=0.0012, world=1.0)),
    "storm": dict(sky=("#141A24", "#38475A"), strength=0.45, sun=None,
                  rig=dict(key="#AFC4E6", rim="#8FB0FF", fill="#3F4C66", key_w=90, rim_w=220, fill_w=10, haze=0.005, world=0.7)),
    "night": dict(NIGHT_HOUSE),
    "dawn": dict(sky=("#86A9D6", "#F7C9A0"), strength=0.9, sun=dict(elev=7, azim=70, color="#FFC48A", power=3.0),
                 rig=dict(key="#FFD2A6", rim="#FFE6C8", fill="#8FA3C0", key_w=60, rim_w=150, fill_w=10, haze=0.003)),
}

HOUSE_COLOURS = [("#E8DCC6", "#2F5D8C"), ("#D9A66B", "#3E6B4A"), ("#B8C9C2", "#8A3A2E"), ("#E0B7A8", "#2F4A6B"),
                 ("#F2E6C9", "#B5553F"), ("#A9B8CC", "#5A3B28")]
ROOFS = ["shingle:#7A3B2E", "shingle:#4A4E58", "shingle:#8A4A32", "shingle:#3E4652"]


def _times(*names):
    return {n: dict(COAST_TIMES[n]) for n in names}


# ============================================================ exteriors
def harbour():
    """The village quay at the water's edge: a row of painted cottages (Mom's is nearest the
    water), Mrs. Pell's empty garden, lamp posts with bunting, crates and barrels, a pier running
    out to sea with lanterns, boats, and the lighthouse far off on its point."""
    s = Set("harbour", "Harbour village", "exterior")
    s.surface, s.reverb = "concrete", (0.7, 0.05)
    s.bounds = (-14, -3.7, 14, 4.4)
    s.camera_bounds = (-17, -12, 18, 6.0)
    s.default_time = "dusk"
    s.times = _times("dusk", "storm", "night", "dawn")
    # ground: cobbled quay, a stone quay wall down to the water, the sea
    s.box("quay", -40, -4.3, -0.15, 40, 14, 0.0, "cobble:#8A8378", solid=False, nav=False)
    s.box("quay_wall", -40, -4.7, -1.6, -5.2, -4.25, 0.12, "stone:#7E766C", nav=True)
    s.box("quay_wall_r", -3.2, -4.7, -1.6, 40, -4.25, 0.12, "stone:#7E766C", nav=True)
    s.box("quay_lip", -40, -4.32, 0.0, 40, -4.18, 0.14, "stone:#9A9288", solid=False, nav=False)
    P.sea(s, "sea", -200, -260, 200, -4.6, z=-1.2, color="#1C3C48")
    # the pier, with lanterns the fog will swallow one by one
    P.pier(s, "pier", -5.0, -26, -3.4, -4.3, deck_z=0.0, water_z=-1.2)
    for i, y in enumerate((-8.0, -13.0, -18.0, -23.0)):
        s.add(f"pier_post{i}", "cyl", (-3.5, y, 0.8), (0.06, 0, 1.6), "wood:#4A3828", solid=False)
        P.lantern(s, f"pier_lamp{i}", -3.5, y, 1.62, power=18)
    P.boat(s, "boat_red", -7.2, -7.5, yaw=12, color="#C94A3A", z=-1.45)
    # the little rowboat the fog takes (a library model: it must read in an insert)
    place_model(s, "rowboat", "rowboat", -0.9, -10.5, z=-1.42, yaw=-20, solid=False)
    s.points["rowboat"] = (-0.9, -10.5, -0.95)
    s.points["fog_behind_boat"] = (-0.9, -17.0, -0.9)
    P.boat(s, "boat_green", -9.5, -12.0, yaw=35, length=2.8, color="#4E7A4A", z=-1.45)
    # bollards and the empty mooring (a cut rope where a rowboat used to be)
    for i, x in enumerate((-10.0, -1.0, 6.0, 11.0)):
        s.add(f"bollard{i}", "cyl", (x, -3.95, 0.25), (0.16, 0, 0.5), "iron:#26221F")
        s.add(f"bollard{i}.cap", "sphere", (x, -3.95, 0.5), 0.17, "iron:#26221F", solid=False)
    P.rope_coil(s, "cut_rope", 2.2, -3.6, r=0.22)
    s.add("mooring_post", "cyl", (2.2, -4.05, 0.35), (0.1, 0, 0.7), "wood:#4A3828")
    s.add("rope_end", "cyl", (2.2, -4.35, 0.2), (0.03, 0, 0.5), "fabric:#B89A68", rx=70, solid=False)
    s.points["mooring"] = (2.2, -4.0, 0.4)
    # the cottages along the back of the quay; Mom's (blue door, lit) nearest the water
    row = [(-10.5, 5.6, 4.2, 0), (-4.8, 7.4, 4.6, 1), (1.3, 7.6, 4.0, 2), (9.6, 7.4, 4.4, 3), (14.8, 7.8, 4.0, 4), (-16.0, 7.6, 4.0, 5)]
    for i, (x, y, w, c) in enumerate(row):
        wall, door_col = HOUSE_COLOURS[c]
        name = "mom_house" if i == 0 else f"house{i}"
        P.cottage(s, name, x, y, w=w, d=3.6, wall_h=4.6 if i in (1, 3) else 2.9, wall="plaster:" + wall,
                  roof=ROOFS[i % len(ROOFS)], door=door_col, lit=(True, i % 2 == 0), roof_h=1.6, seed=i)
    s.points["mom_window"] = (-10.5 + 4.2 * 0.22, 5.6 - 1.8, 1.5)
    s.mark("mom_door", -10.5 - 4.2 * 0.18, 3.1, 180)
    # Mrs. Pell's garden: a picket fence round a square of bare earth where her shed stood
    s.box("pell_earth", 3.9, 4.7, 0.0, 7.0, 8.6, 0.03, "sand:#5E4A38", solid=False, nav=False)
    P.fence(s, "pell_fence_f", 3.7, 4.5, 7.2, 4.5)
    P.fence(s, "pell_fence_l", 3.7, 4.5, 3.7, 8.8)
    P.fence(s, "pell_fence_r", 7.2, 4.5, 7.2, 8.8)
    for i in range(4):
        s.add(f"pell_slab{i}", "box", (4.6 + i * 0.75, 6.6, 0.04), (0.5, 0.5, 0.04), "stone:#9A9288", solid=False, nav=False)
    s.points["pell_garden"] = (5.45, 6.6, 0.3)
    s.mark("pell_fence", 5.45, 3.8, 180)
    # lamp posts along the quay edge, bunting strung between them
    lamps = [-12.0, -6.0, 0.0, 6.0, 12.0]
    for i, x in enumerate(lamps):
        P.street_lamp(s, f"lamp{i}", x, -3.3, h=3.3, power=60)
    for i in range(len(lamps) - 1):
        P.bunting(s, f"bunting{i}", lamps[i], -3.3, lamps[i + 1], -3.3, z=3.35, sag=0.45, n=12, seed=i)
    # quay clutter: crates, barrels, lobster pots, nets, a bench facing the sea
    P.barrel(s, "barrel0", -8.1, 3.2)
    P.barrel(s, "barrel1", -7.5, 3.6, r=0.27)
    P.crate(s, "crate0", -2.0, 4.0, 0.6, yaw=8)
    P.crate(s, "crate1", -1.3, 4.1, 0.5, yaw=-10)
    P.crate(s, "crate2", 11.6, 3.9, 0.55, yaw=20)
    s.add("net", "box", (11.6, 3.9, 0.6), (0.7, 0.7, 0.12), "fabric:#5A6E5A", bevel=0.05, solid=False)
    P.rope_coil(s, "rope0", -6.6, 3.9, r=0.28)
    P.bench(s, "bench", -4.0, -2.4, yaw=180)
    P.bucket(s, "bucket0", 8.0, 3.8)
    P.plant(s, "pot0", -8.9, 3.9, size=0.9, seed=1)
    P.plant(s, "pot1", 0.2, 5.5, size=0.8, seed=2, pot="#3D5A78")
    # the lighthouse, far off on its point across the water
    s.box("point_land", 22, -60, -2.0, 60, -26, 1.0, "rock:#6E675E", solid=False, nav=False)
    P.lighthouse(s, "far_lighthouse", 32, -36, r=1.6, h=11, power=0)
    s.points["far_lamp"] = (32, -36, 12.0)
    s.mark("quay_w", -9.0, 0.0, 90)
    s.mark("quay_mid", 0.0, 0.0, 90)
    s.mark("quay_e", 9.0, 0.0, 270)
    s.mark("pier_head", -4.2, -3.2, 180)
    s.mark("path_e", 13.4, -1.0, 90)
    return s


def lighthouse_point():
    """The rocky headland: the striped lighthouse, the keeper's stone cottage, Mr. Brand's rocks,
    a rope-fenced path, the sea on every side and the village's lit windows across the bay."""
    s = Set("lighthouse_point", "Lighthouse point", "exterior")
    s.surface, s.reverb = "concrete", (0.6, 0.04)
    s.bounds = (-10, -6.5, 9.5, 3.4)
    s.camera_bounds = (-14, -14, 14, 9)
    s.default_time = "dusk"
    s.times = _times("dusk", "storm", "night", "dawn")
    # the headland: rock, worn grass, a path of flat stones; cliffs falling to the sea
    s.box("rock_top", -14, -9, -2.2, 14, 12, 0.0, "rock:#77706A", solid=False, nav=False)
    P.meadow(s, "meadow", -13, -8.5, 13, 11, n=70, seed=5, keep_clear=[(-10.5, -6.8, 9.8, 3.6)])
    P.meadow(s, "verge", -10, -6.5, 9.5, 3.4, n=26, seed=6, mounds=False)
    for i in range(14):
        u = i / 13
        x, y = -9.5 + u * 11.3, -4.5 + u * 7.6 + math.sin(u * 3) * 0.6
        s.add(f"path{i}", "box", (x, y, 0.025), (0.7, 0.55, 0.05), "stone:#9A9288", rot=hash01(8, i) * 40, solid=False, nav=False)
    P.cliff(s, "cliff_s", -14, -9.4, 14, -9.0, top=0.0, bottom=-2.4, seed=1)
    P.sea(s, "sea", -220, -260, 220, 260, z=-2.0, color="#1C3C48")
    for i, (x, y, r) in enumerate(((-12, -8, 1.8), (-4, -8.6, 1.4), (6, -8.2, 2.0), (12, -6, 1.8), (13, 4, 2.2), (-13, 6, 1.9), (0, 11, 2.4))):
        P.rocks(s, f"edge_rocks{i}", x, y, r=r, n=5, seed=10 + i, solid=False)
    # the lighthouse and its door
    P.lighthouse(s, "lighthouse", 2.0, 6.0, r=1.7, h=12.0, power=900)
    s.mark("tower_door", 2.0, 3.0, 180)
    s.points["tower_door"] = (2.0, 4.3, 1.2)
    s.points["lamp"] = (2.0, 6.0, 13.0)
    # the keeper's cottage: whitewashed stone, slate roof, lantern by the door, an upturned boat
    P.cottage(s, "keeper_cottage", -5.2, 5.6, w=4.2, d=3.4, wall_h=2.6, wall="stone:#D9D2C6", roof="shingle:#3E4652",
              door="#2A3A4A", lit=(True, True), roof_h=1.4, seed=7)
    P.lantern(s, "cottage_lantern", -5.2 - 4.2 * 0.18 + 0.75, 3.75, 1.85, power=20)
    s.mark("cottage_door", -5.2 - 4.2 * 0.18, 3.0, 180)
    P.boat(s, "upturned_boat", -8.8, 4.2, yaw=90, length=3.0, color="#3E6B4A", z=0.0, upturned=True)
    P.barrel(s, "rain_barrel", -2.6, 4.0, r=0.32, h=0.9)
    P.crate(s, "pots0", -7.6, 2.2, 0.5, yaw=15)
    P.rope_coil(s, "rope", -3.2, 2.6, r=0.25)
    # Mr. Brand's rocks, where kids aren't allowed
    P.rocks(s, "brands_rocks", 5.8, -3.8, r=1.6, n=7, seed=3)
    s.mark("rocks", 4.0, -2.6, 90)
    s.points["rocks"] = (5.8, -3.8, 0.8)
    # rope fence along the cliff path
    for i in range(7):
        x, y = -9.0 + i * 1.7, -5.6 + i * 0.25
        s.add(f"fence_post{i}", "cyl", (x, y, 0.5), (0.06, 0, 1.0), "wood:#5A4430", nav=True)
        if i:
            px, py = -9.0 + (i - 1) * 1.7, -5.6 + (i - 1) * 0.25
            s.add(f"fence_rope{i}", "box", ((x + px) / 2, (y + py) / 2, 0.85), (1.72, 0.03, 0.03), "fabric:#B89A68",
                  rot=math.degrees(math.atan2(y - py, x - px)), solid=False)
    P.bench(s, "bench", -3.05, -4.0, yaw=180, w=1.4)
    # the village across the bay, its windows lit
    s.box("far_shore", -60, -70, -2.0, 30, -48, 0.5, "rock:#5E5850", solid=False, nav=False)
    for i in range(7):
        wall, door_col = HOUSE_COLOURS[i % len(HOUSE_COLOURS)]
        P.cottage(s, f"far_house{i}", -40 + i * 6.2, -52, w=4.2, d=3.4, wall_h=2.9 + (i % 3) * 0.8, yaw=180, wall="plaster:" + wall,
                  roof=ROOFS[i % 4], door=door_col, lit=(True, i % 2 == 1), roof_h=1.5, chimney=i % 2 == 0, seed=20 + i)
    s.mark("path_in", -9.2, -4.2, 60)
    s.mark("path_mid", -3.5, -1.6, 60)
    s.mark("by_bench", -3.05, -3.0, 0)
    return s


# ============================================================ interiors
def keeper_cottage_room():
    """Inside Mr. Brand's cottage: plank walls and beams, a cast-iron stove, a table under a
    hanging lantern, an armchair, shelves of tins and jars, sea charts, an oilskin on the peg."""
    s = Set("keeper_room", "Keeper's cottage (inside)")
    s.surface, s.reverb = "wood", (0.4, 0.08)
    s.bounds = (-2.6, -2.2, 2.6, 1.9)
    s.camera_bounds = (-2.8, -2.4, 2.8, 2.1)
    s.default_time = "dusk"
    s.times = {"dusk": dict(sky=("#33466F", "#F2A660"), strength=0.5, sun=None,
                            rig=dict(key="#FFC28A", rim="#FFB27A", fill="#6E7FA0", key_w=75, rim_w=160, fill_w=12, haze=0.012)),
               "storm": dict(sky=("#141A24", "#38475A"), strength=0.3, sun=None,
                             rig=dict(key="#FFB27A", rim="#8FB0FF", fill="#3F4C66", key_w=80, rim_w=200, fill_w=10, haze=0.016)),
               "dawn": dict(sky=("#86A9D6", "#F7C9A0"), strength=0.6, sun=None)}
    H = 2.5
    s.box("floor", -3.1, -2.9, -0.1, 3.1, 2.6, 0.0, "floor_wood:#5E4430", solid=False, nav=False)
    s.box("ceiling", -3.1, -2.9, H, 3.1, 2.6, H + 0.1, "planks:#6E5440", solid=False, nav=False, cut=(0, 0, -1))
    P.beams(s, "beam", -3.0, -2.6, 3.0, 2.4, H, n=3, along="y", mat="wood:#3E2A1E")
    wall = "planks:#8A6E52"
    s.wall_with_openings("wall_back", "x", 2.2, -3.1, 3.1, H, 0.2, wall, openings=[(0.0, 1.1, 1.0, 1.95)])
    s.wall_with_openings("wall_left", "y", -2.9, -2.9, 2.6, H, 0.2, wall, openings=[(-1.3, -0.25, 0.0, 2.05)], cut=(1, 0))
    s.wall_with_openings("wall_right", "y", 2.9, -2.9, 2.6, H, 0.2, wall, cut=(-1, 0))
    s.wall_with_openings("wall_front", "x", -2.7, -3.1, 3.1, H, 0.2, wall, cut=(0, 1))
    window(s, "window", "x", 2.2, 0.55, 1.0, 1.1, 0.95, outside="window_storm:#46566A", frame="paint:#E9E4DA")
    s.add("door_leaf", "box", (-2.45, -1.3, 1.02), (0.05, 1.0, 2.04), "planks:#5A4430", rot=60, solid=False)
    P.trim(s, "trim_back", "x", 2.2, -2.8, 2.8, -1, H, base="wood:#3E2A1E", crown="wood:#3E2A1E")
    P.trim(s, "trim_right", "y", 2.9, -2.6, 2.1, -1, H, base="wood:#3E2A1E", crown="wood:#3E2A1E")
    P.trim(s, "trim_left", "y", -2.9, -2.6, 2.1, 1, H, gaps=[(-1.3, -0.25)], base="wood:#3E2A1E", crown="wood:#3E2A1E")
    s.box("rug", -1.6, -1.5, 0.0, 0.8, 0.6, 0.012, "rug:#7A2E2A:#D9B45A", solid=False, nav=False)
    # the stove in the back-right corner, its pipe up through the ceiling
    # on a raised stone hearth, as cottage stoves are: it also brings the door within a child's reach
    hz = 0.24
    s.box("stove_plinth", 1.7, 1.2, 0.0, 2.5, 1.95, hz, "stone:#8E8478", bevel=0.02)
    place_model(s, "stove", "wood_stove", 2.1, 1.55, z=hz, yaw=0)
    s.add("stove.window", "box", (2.1, 1.55 - 0.27, hz + 0.48), (0.3, 0.012, 0.18), "emit:#FF7A2A:9", solid=False, glow="stove")
    s.add("stove.pipe", "cyl", (2.1, 1.65, (hz + 0.9 + H) / 2), (0.075, 0, H - hz - 0.9), "iron:#26221F", solid=False)
    s.light(name="stove", type="point", at=(2.1, 0.95, hz + 0.45), color="#FF8A3A", power=45, radius=0.2)
    s.box("hearth", 1.6, 1.05, 0.0, 2.7, 2.1, 0.03, "tile_floor:#7A3B2E", solid=False, nav=False)
    s.add("log_basket", "cyl", (1.25, 1.75, 0.18), (0.22, 0, 0.36), "wood:#6E5232", solid=False)
    for i in range(4):
        s.add(f"basket_log{i}", "cyl", (1.18 + (i % 2) * 0.14, 1.75, 0.4 + (i // 2) * 0.08), (0.05, 0, 0.36), "bark:#4A3020", ry=90, rot=20 * i, solid=False)
    # the table under the lantern, two chairs, the tea things
    P.table(s, "table", -0.5, 0.0, w=1.3, d=1.0, h=0.86, mat="wood:#6E4730", cloth="fabric:#C9C3B6")
    chair(s, "chair_w", -1.7, 0.0, yaw=90, mat="wood:#5A3B28")
    zt = 0.86 + 0.055
    # the teapot and the teacup are props in the screenplay (he pours, and misses the cup)
    P.mug(s, "mug1", -1.0, 0.3, zt, "#3D5A78")
    P.candle(s, "candle", -0.95, -0.2, zt, power=3)
    s.add("radio", "box", (0.0, 0.25, zt + 0.09), (0.3, 0.14, 0.18), "wood:#4A3426", bevel=0.02, solid=False)
    s.add("radio_dial", "cyl", (0.06, 0.175, zt + 0.1), (0.04, 0, 0.01), "emit:#FFD27A:2", rx=90, solid=False)
    s.add("pipe", "cyl", (-0.2, 0.05, zt + 0.02), (0.012, 0, 0.16), "wood:#3A2418", ry=90, solid=False)
    s.points["table"] = (-0.5, 0.0, zt + 0.05)
    s.points["stove"] = (2.1, 1.27, 0.24 + 0.46)   # the stove's door (stove.door is the library point)
    P.lantern(s, "lantern", -0.5, 0.0, 1.55, power=40, hang=True)
    # the armchair by the stove
    P.armchair(s, "armchair", 2.05, -0.9, yaw=-90, color="#6E3A2E")
    # shelves crowded with tins, jars and a ship in a bottle; charts and a barometer
    P.shelf(s, "shelf_hi", -1.6, 2.06, 1.6, length=1.7, items="tins", seed=1)
    P.shelf(s, "shelf_lo", -1.6, 2.06, 1.15, length=1.7, items="jars", seed=2)
    P.shelf(s, "shelf_r", 2.76, -0.4, 1.55, length=1.6, yaw=-90, items="bottles", seed=3)
    P.shelf(s, "shelf_r2", 2.76, -0.4, 1.95, length=1.6, yaw=-90, items="books", seed=4)
    P.picture(s, "chart0", 1.55, 2.08, 1.55, w=0.6, h=0.45, img="photo:landscape")
    P.picture(s, "chart1", -2.78, 0.9, 1.5, yaw=90, w=0.7, h=0.5, img="photo:landscape")
    P.picture(s, "photo_young", -2.78, 1.65, 1.62, yaw=90, w=0.24, h=0.3, img="photo:portrait")
    P.wall_clock(s, "barometer", 2.78, 0.75, 1.75, yaw=-90, r=0.15, face="#E8DCC6", rim="metal:#B89A5A")
    P.coat_rack(s, "pegs", -2.78, -2.0, yaw=90, coats=("#E0B83A", "#2A3A4A"))
    s.box("sea_chest", -2.45, 1.0, 0.0, -1.95, 1.9, 0.5, "wood:#5A3B28", bevel=0.02)
    s.add("chest_band", "box", (-1.94, 1.45, 0.25), (0.01, 0.92, 0.06), "iron:#26221F", solid=False)
    P.rope_coil(s, "rope", 0.55, -2.25, r=0.24)
    for i, (x, c) in enumerate(((-2.3, "#2A2622"), (-2.05, "#2A2622"))):
        s.box(f"boot{i}", x - 0.07, -2.4, 0.0, x + 0.07, -2.12, 0.34, "rubber:" + c, bevel=0.03, solid=False)
    # light: the lantern and stove are the practicals; storm light through the window
    s.light(name="window", type="area", at=(0.55, 3.0, 1.6), rot=(70, 0, 180), size=1.1, color="#8FA8D6", power=90)
    s.times["storm"]["lights"] = {"stove": 0}
    s.mark("door_in", -2.3, -0.75, 90)
    s.mark("by_stove", 1.9, 0.75, 0)
    s.mark("by_table", 0.45, -0.7, 315)
    s.mark("floor", 1.0, 0.75, 135)
    return s


def tower_stair():
    """The bottom of the lighthouse: an eight-sided stone room, the iron spiral stair climbing
    the wall into the dark, a slit window, a lantern bracket by the door."""
    s = Set("tower_stair", "Lighthouse stair")
    s.surface, s.reverb = "concrete", (1.6, 0.18)
    s.bounds = (-1.05, -1.05, 1.05, 1.05)
    s.camera_bounds = (-1.85, -1.85, 1.85, 1.85)
    s.default_time = "storm"
    s.times = {"storm": dict(sky=("#141A24", "#38475A"), strength=0.4, sun=None,
                             rig=dict(key="#9FB6E0", rim="#8FB0FF", fill="#3A4766", key_w=70, rim_w=180, fill_w=12, haze=0.012, world=0.8)),
               "night": dict(NIGHT_HOUSE)}
    R, H = 2.1, 5.0
    s.add("floor", "cyl", (0, 0, -0.05), (R + 0.3, 0, 0.1), "stone:#6E675E", solid=False, nav=False)
    for i in range(8):
        a = math.tau * (i + 0.5) / 8
        cx, cy = R * math.cos(a), R * math.sin(a)
        nx, ny = -math.cos(a), -math.sin(a)
        door_side = i == 5                      # the front-left wall holds the door
        seg = 2 * R * math.tan(math.pi / 8) + 0.05
        if door_side:
            for k, (lo, hi) in enumerate(((0.0, 0.0), (2.1, H))):
                if hi > lo:
                    s.add(f"wall{i}.{k}", "box", (cx, cy, (lo + hi) / 2), (seg, 0.3, hi - lo), "stone:#7E766C", rot=math.degrees(a) + 90,
                          cut=(round(nx, 3), round(ny, 3)), tag="wall")
            for sgn in (-1, 1):
                px, py = cx + sgn * math.cos(a + math.pi / 2) * (seg / 2 - 0.08), cy + sgn * math.sin(a + math.pi / 2) * (seg / 2 - 0.08)
                s.add(f"wall{i}.jamb{sgn}", "box", (px, py, 1.05), (0.16, 0.3, 2.1), "stone:#7E766C", rot=math.degrees(a) + 90, tag="wall")
            s.add("door_glow", "box", (cx - nx * 0.2, cy - ny * 0.2, 1.05), (seg - 0.3, 0.02, 2.05), "window_storm:#46566A", rot=math.degrees(a) + 90, solid=False)
        else:
            s.add(f"wall{i}", "box", (cx, cy, H / 2), (seg, 0.3, H), "stone:#7E766C", rot=math.degrees(a) + 90,
                  cut=(round(nx, 3), round(ny, 3)), tag="wall")
    # the spiral stair: wedge treads rising anticlockwise round the wall from beside the door
    n = 26
    for k in range(n):
        a = math.radians(290) + k * math.radians(22)
        z = 0.18 * (k + 1)
        rr = (1.15 + R - 0.12) / 2
        s.add(f"tread{k}", "box", (rr * math.cos(a), rr * math.sin(a), z - 0.03), (R - 1.15, 0.36, 0.06), "iron:#2E2A26",
              rot=math.degrees(a), solid=k < 6, nav=k < 6)
        if k % 2 == 0:
            s.add(f"baluster{k}", "cyl", (1.12 * math.cos(a), 1.12 * math.sin(a), z + 0.45), (0.018, 0, 0.9), "iron:#2E2A26", solid=False)
    s.add("newel", "cyl", (1.12 * math.cos(math.radians(290)), 1.12 * math.sin(math.radians(290)), 0.55), (0.05, 0, 1.1), "iron:#2E2A26")
    s.points["stairs"] = (1.6 * math.cos(math.radians(310)), 1.6 * math.sin(math.radians(310)), 0.6)
    s.points["stairs_up"] = (0.0, 0.0, 4.6)
    # slit window high on the back wall: cold storm light; a dead lantern on a bracket
    s.add("slit", "box", (0.0, R - 0.1, 2.6), (0.18, 0.12, 0.7), "window_storm:#46566A", solid=False)
    P.lantern(s, "wall_lantern", -1.25, 1.35, 1.6, power=25)
    s.add("bracket", "box", (-1.35, 1.45, 1.55), (0.3, 0.04, 0.04), "iron:#26221F", rot=45, solid=False)
    s.add("hand_on_wall", "box", (1.9, -0.4, 1.2), (0.01, 0.01, 0.01), "paint:#000000", solid=False)
    s.points["wall"] = (1.85, -0.6, 1.25)
    s.points["rail"] = (1.12 * math.cos(math.radians(290)), 1.12 * math.sin(math.radians(290)), 1.0)   # top of the newel post
    s.light(name="slit", type="area", at=(0.0, R + 0.4, 2.6), rot=(80, 0, 180), size=0.4, color="#8FA8D6", power=160)
    s.light(name="lightning", type="area", at=(0.0, R + 0.4, 2.6), rot=(80, 0, 180), size=0.6, color="#DCE6FF", power=600)
    s.times["storm"]["lights"] = {"wall_lantern": 0, "lightning": 0}
    s.mark("door", -0.55, -0.75, 45)
    s.mark("stair_foot", 0.45, -0.7, 60)
    s.mark("centre", 0.0, 0.0, 0)
    return s


def lamp_room():
    """The top of the lighthouse: eight windows of glass onto the sea and sky, the great lens on
    its iron pedestal, the lever that starts it turning, the hatch up from the stair."""
    s = Set("lamp_room", "Lighthouse lamp room")
    s.surface, s.reverb = "concrete", (0.9, 0.12)
    # Bigger than the real thing (the tower outside is never seen beside it): the camera needs room
    # to frame a child beside the lens from inside the glass.
    s.bounds = (-2.3, -2.3, 2.3, 2.3)
    s.camera_bounds = (-2.2, -2.2, 2.2, 2.2)
    s.default_time = "storm"
    s.times = {"storm": dict(sky=("#141A24", "#38475A"), strength=0.45, sun=None,
                             rig=dict(key="#9FB6E0", rim="#8FB0FF", fill="#2E3850", key_w=70, rim_w=200, fill_w=8, haze=0.016)),
               "dusk": dict(COAST_TIMES["dusk"]), "dawn": dict(COAST_TIMES["dawn"])}
    R, H = 3.4, 3.4
    s.add("floor", "cyl", (0, 0, -0.05), (R + 0.3, 0, 0.1), "iron:#3A3632", solid=False, nav=False)
    s.add("ceiling", "cone", (0, 0, H + 0.4), (R + 0.2, 0.3, 0.8), "iron:#2E2A26", solid=False, nav=False, cut=(0, 0, -1))
    for i in range(8):
        a = math.tau * (i + 0.5) / 8
        cx, cy = R * math.cos(a), R * math.sin(a)
        nx, ny = -math.cos(a), -math.sin(a)
        seg = 2 * R * math.tan(math.pi / 8) + 0.04
        rot = math.degrees(a) + 90
        s.add(f"lowwall{i}", "box", (cx, cy, 0.5), (seg, 0.18, 1.0), "paint:#C23B30", rot=rot, cut=(round(nx, 3), round(ny, 3)), tag="wall")
        s.add(f"glass{i}", "box", (cx, cy, 1.0 + (H - 1.0) / 2), (seg - 0.1, 0.03, H - 1.0), "clearglass:#B8C8D8", rot=rot, solid=False,
              cut=(round(nx, 3), round(ny, 3)))
        s.add(f"post{i}", "box", (R * math.cos(math.tau * i / 8) / math.cos(math.pi / 8), R * math.sin(math.tau * i / 8) / math.cos(math.pi / 8), H / 2),
              (0.08, 0.08, H), "iron:#26221F", solid=False)
        s.add(f"sill{i}", "box", (cx * 0.97, cy * 0.97, 1.02), (seg, 0.22, 0.05), "iron:#26221F", rot=rot, solid=False)
    # the gallery rail outside and the sea far below
    for i in range(24):
        a = math.tau * i / 24
        s.add(f"rail{i}", "box", ((R + 0.7) * math.cos(a), (R + 0.7) * math.sin(a), 0.5), (0.04, 0.04, 1.0), "iron:#26221F", solid=False)
    P.ring(s, "railtop", 0, 0, 1.0, R + 0.72, n=24)
    s.add("gallery", "cyl", (0, 0, -0.1), (R + 0.8, 0, 0.12), "iron:#26221F", solid=False, nav=False)
    P.sea(s, "sea", -300, -300, 300, 300, z=-14.0, color="#1C3C48")
    # the lens: brass pedestal, a stack of glass rings round a glowing core
    s.add("pedestal", "cyl", (0, 0, 0.45), (0.42, 0, 0.9), "iron:#3A3632")
    s.add("pedestal_ring", "cyl", (0, 0, 0.9), (0.55, 0, 0.06), "metal:#B89A5A", solid=False)
    place_model(s, "lens_cage", "fresnel_lens", 0.0, 0.0, z=0.93, solid=False)
    s.add("lens_core", "cyl", (0, 0, 0.93 + 0.62), (0.13, 0, 0.8), "emit:#FFE2A0:9", solid=False, glow="lens")
    s.points["lens"] = (0, 0, 1.55)
    # the lever beside the pedestal: a fixed mount; its arm is a prop (lever_arm) on lever_mount.hinge
    # low enough for a child: the knob must come within an eight-year-old's arm all through the pull
    place_model(s, "lever_mount", "lever_mount", 0.0, -0.75, scale=0.54)
    s.points["lever"] = (0.0, -0.75 - 0.054, 0.54 + 0.37)       # where the knob is before the pull
    # the hatch up from the stair
    s.box("hatch", -2.0, 0.45, 0.0, -1.2, 1.25, 0.012, "paint:#0A0A0A", solid=False, nav=True)
    s.box("hatch_lid", -2.0, 1.25, 0.0, -1.2, 1.3, 0.8, "iron:#3A3632", solid=False)
    for i, (x, y) in enumerate(((-2.0, 0.45), (-1.2, 0.45))):
        s.add(f"hatch_rail{i}", "cyl", (x, y, 0.45), (0.025, 0, 0.9), "iron:#26221F", solid=False)
    P.lantern(s, "hand_lantern", 1.7, 1.5, 0.0, power=10)
    s.light(name="lens", type="point", at=(0, 0, 1.6), color="#FFE2A0", power=350, radius=0.3)
    for t in s.times.values():
        t["lights"] = {"lens": 0}
    s.mark("hatch", -1.6, 0.0, 90)
    s.mark("at_lever", 0.0, -1.3, 180)
    s.mark("window", 0.0, -2.0, 0)
    return s


def ada_bedroom():
    """A child's room in a fisherman's cottage: a sloping ceiling, a bed under the window, a
    night-light, shells on every shelf, a rag rug."""
    s = Set("ada_bedroom", "Ada's bedroom")
    s.surface, s.reverb = "wood", (0.35, 0.07)
    s.bounds = (-1.9, -1.6, 1.9, 1.0)
    s.camera_bounds = (-2.1, -1.9, 2.1, 1.3)
    s.default_time = "night"
    s.times = {"night": dict(NIGHT_HOUSE), "storm": dict(COAST_TIMES["storm"]), "dusk": dict(COAST_TIMES["dusk"])}
    H = 2.5
    s.box("floor", -2.4, -2.3, -0.1, 2.4, 1.9, 0.0, "floor_wood:#8A6A4A", solid=False, nav=False)
    s.box("ceiling", -2.4, -2.3, H, 2.4, 1.9, H + 0.1, "plaster:#E8E0D2", solid=False, nav=False, cut=(0, 0, -1))
    P.beams(s, "beam", -2.3, -2.2, 2.3, 1.8, H, n=2, along="y", mat="wood:#6E5232")
    paper = "wallpaper:#A9BCCB"
    s.wall_with_openings("wall_back", "x", 1.6, -2.4, 2.4, H, 0.2, paper, openings=[(-0.5, 0.5, 1.0, 1.9)])
    s.wall_with_openings("wall_left", "y", -2.2, -2.3, 1.9, H, 0.2, paper, cut=(1, 0))
    s.wall_with_openings("wall_right", "y", 2.2, -2.3, 1.9, H, 0.2, paper, openings=[(-1.7, -0.75, 0.0, 2.05)], cut=(-1, 0))
    s.wall_with_openings("wall_front", "x", -2.0, -2.4, 2.4, H, 0.2, paper, cut=(0, 1))
    for nm, (axis, fixed, a0, a1, inward) in {"wb": ("x", 1.6, -2.2, 2.2, -1), "wl": ("y", -2.2, -2.0, 1.6, 1), "wr": ("y", 2.2, -2.0, 1.6, -1)}.items():
        if axis == "x":
            s.box(f"wainscot_{nm}", a0, fixed + inward * 0.12, 0.0, a1, fixed + inward * 0.1, 0.9, "planks:#E8E0D2", solid=False, nav=False)
        else:
            s.box(f"wainscot_{nm}", fixed + inward * 0.1, a0, 0.0, fixed + inward * 0.12, a1, 0.9, "planks:#E8E0D2", solid=False, nav=False)
    window(s, "window", "x", 1.6, 0.0, 1.0, 1.0, 0.9, outside="window_storm:#46566A", frame="paint:#F2EEE6")
    s.box("curtain_l", -0.85, 1.38, 0.9, -0.55, 1.46, 2.2, "fabric:#E8C77A", bevel=0.04, solid=False)
    s.box("curtain_r", 0.55, 1.38, 0.9, 0.85, 1.46, 2.2, "fabric:#E8C77A", bevel=0.04, solid=False)
    P.bed(s, "bed", -1.1, 0.35, yaw=90, w=0.95, l=1.9, blanket="#D9774A")
    s.seat("bed", -0.4, 0.3, 0.52, 90, kind="bed")
    s.box("nightstand", -1.85, -0.95, 0.0, -1.35, -0.55, 0.55, "wood:#B89A68", bevel=0.01)
    s.add("nightlight", "sphere", (-1.6, -0.75, 0.64), 0.08, "emit:#FFC27A:10", solid=False, glow="nightlight")
    s.add("nightlight_base", "cyl", (-1.6, -0.75, 0.57), (0.06, 0, 0.04), "ceramic:#F2EEE6", solid=False)
    s.light(name="nightlight", type="point", at=(-1.6, -0.75, 0.7), color="#FFB868", power=30, radius=0.08)
    P.shelf(s, "shells_hi", 1.3, 1.45, 1.75, length=0.9, items="jars", seed=11)
    P.shelf(s, "shells_lo", -1.2, 1.45, 1.75, length=0.9, items="mixed", seed=12)
    P.dresser(s, "dresser", 1.75, -0.2, yaw=-90, w=0.9, h=0.85, mat="wood:#B89A68")
    P.plant(s, "plant", 1.75, -0.2, size=0.55, z=0.85, seed=4, solid=False)
    s.box("rug", -0.6, -1.2, 0.0, 0.9, 0.2, 0.012, "rug:#5A7FB0:#E8C77A", solid=False, nav=False)
    P.picture(s, "drawing0", -2.08, -0.4, 1.5, yaw=90, w=0.35, h=0.28, img="photo:landscape")
    P.picture(s, "drawing1", -2.08, 0.9, 1.62, yaw=90, w=0.28, h=0.36, img="photo:portrait")
    s.light(name="moon", type="area", at=(0.0, 2.4, 1.8), rot=(68, 0, 180), size=1.0, color="#9DBBFF", power=110)
    s.light(name="ceiling", type="area", at=(0.0, -0.3, H - 0.05), size=1.2, color="#FFE2BC", power=120)
    for t in s.times.values():
        t["lights"] = {"ceiling": 0}
    s.points["nightlight"] = (-1.6, -0.75, 0.64)
    s.points["window"] = (0.0, 1.6, 1.45)
    s.mark("by_bed", -0.3, -0.3, 270)
    s.mark("door", 1.6, -1.2, 270)
    return s


LIBRARY = {
    "harbour": harbour,
    "lighthouse_point": lighthouse_point,
    "keeper_room": keeper_cottage_room,
    "tower_stair": tower_stair,
    "lamp_room": lamp_room,
    "ada_bedroom": ada_bedroom,
}
