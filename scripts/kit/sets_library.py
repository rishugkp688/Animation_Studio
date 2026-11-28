"""Sets dressed with library models (kit/library.place_model) instead of boxes.

The test of the library approach: a room whose furniture and objects are real models people
recognise, with honest collision boxes for QC, and named points (a stove's burners, a table's
surface) that props are put on and picked up from.
"""

from . import props as P
from .library import place_model
from .sets import Set, window

EVENING_HOME = dict(sky=("#3A3F6B", "#F0A060"), strength=0.75, sun=dict(elev=6, azim=160, color="#FF9A50", power=4.0),
                    rig=dict(key="#FFC890", rim="#FFB070", fill="#6A7AA8", key_w=85, rim_w=190, fill_w=11, haze=0.008, world=0.6, exposure=0.1))


def kitchen_warm():
    """A family kitchen at supper time: the stove with the soup pot on the back wall, a window
    full of sunset over the sink, a lower kitchen table in the middle of the room, a doorway on
    the left where a child comes in, shelves of crockery and a pendant over the table."""
    s = Set("kitchen_warm", "Family kitchen (supper time)")
    s.surface, s.reverb = "wood", (0.5, 0.1)
    s.bounds = (-2.7, -2.9, 2.7, 1.85)
    s.default_time = "evening"
    s.times = {"evening": dict(EVENING_HOME)}
    H = 2.6
    s.box("floor", -3.0, -3.3, -0.1, 3.0, 2.6, 0.0, "floor_wood:#A0714A", solid=False, nav=False)
    s.box("ceiling", -3.0, -3.3, H, 3.0, 2.6, H + 0.1, "paint:#F0E6D6", solid=False, nav=False, cut=(0, 0, -1))
    s.wall_with_openings("wall_back", "x", 2.4, -3.0, 3.0, H, 0.2, "wallpaper:#E8C9A0", openings=[(-0.95, 0.35, 1.15, 2.05)])
    s.wall_with_openings("wall_left", "y", -2.9, -3.3, 2.6, H, 0.2, "wallpaper:#E8C9A0", openings=[(-1.9, -0.8, 0.0, 2.2)], cut=(1, 0))
    s.wall_with_openings("wall_right", "y", 2.9, -3.3, 2.6, H, 0.2, "wallpaper:#E8C9A0", cut=(-1, 0))
    s.wall_with_openings("wall_front", "x", -3.3, -3.0, 3.0, H, 0.2, "wallpaper:#E8C9A0", cut=(0, 1))
    P.trim(s, "trim_back", "x", 2.4, -2.9, 2.9, -1, H)
    P.trim(s, "trim_l", "y", -2.9, -3.2, 2.3, 1, H, gaps=[(-1.9, -0.8)], cut=(1, 0))
    P.trim(s, "trim_r", "y", 2.9, -3.2, 2.3, -1, H, cut=(-1, 0))
    s.add("door_frame_top", "box", (-2.9, -1.35, 2.23), (0.24, 1.2, 0.08), "paint:#F2EEE6", solid=False)
    for dy in (-0.8, -1.9):
        s.add(f"door_jamb{dy}", "box", (-2.9, dy, 1.1), (0.24, 0.06, 2.2), "paint:#F2EEE6", solid=False)
    s.add("hall_floor", "box", (-3.6, -1.35, -0.05), (1.2, 1.2, 0.1), "floor_wood:#8A5E3C", solid=False, nav=False)
    s.add("hall_wall", "box", (-4.1, -1.35, 1.3), (0.1, 2.0, 2.6), "wallpaper:#B9C9B0", solid=False)

    # back wall: sink under the window, counters, the stove, a dresser of plates
    window(s, "window", "x", 2.4, -0.3, 1.15, 1.3, 0.9, outside="window_dusk:#F2A660", frame="paint:#F2EEE6")
    place_model(s, "sink", "sink_unit", -0.3, 2.0, yaw=0)
    P.counter(s, "counter_l", -2.8, -0.8, 2.3, h=0.9, d=0.6, body="wood:#7FA08A", top="ceramic:#3E3B38")
    place_model(s, "stove", "stove", 1.2, 1.96, yaw=0)
    P.counter(s, "counter_r", 1.6, 2.8, 2.3, h=0.9, d=0.6, body="wood:#7FA08A", top="ceramic:#3E3B38")
    s.add("splash", "box", (0.0, 2.28, 1.25), (5.6, 0.03, 0.62), "tile:#F2EEE6", solid=False)
    s.add("hood", "box", (1.2, 2.1, 2.05), (0.8, 0.45, 0.35), "metal:#B9BEC4", solid=False)
    s.add("hood_flue", "box", (1.2, 2.2, 2.42), (0.3, 0.25, 0.4), "metal:#B9BEC4", solid=False)
    P.shelf(s, "shelf_dishes", -1.8, 2.27, 1.75, length=1.6, yaw=180, items="dishes", seed=3)
    P.shelf(s, "shelf_jars", 2.2, 2.27, 1.7, length=1.0, yaw=180, items="jars", seed=5)
    # things on the worktops, all from the library
    place_model(s, "kettle", "kettle", -2.3, 2.0, z=0.92, yaw=-20)
    place_model(s, "bread", "bread_loaf", -1.55, 1.95, z=0.92, yaw=15)
    place_model(s, "board", "cutting_board", -1.2, 2.0, z=0.92, yaw=-8)
    place_model(s, "jar1", "jar", -2.6, 2.1, z=0.92)
    place_model(s, "jar2", "jar", -2.45, 2.15, z=0.92, variant={"fill": "#E0A23A"})
    place_model(s, "milk", "milk_bottle", 2.1, 2.0, z=0.92)
    place_model(s, "teapot", "teapot", 2.5, 1.95, z=0.92, yaw=200)
    P.plant(s, "sill_plant", -0.75, 2.33, size=0.32, z=1.15, seed=4, solid=False)
    P.plant(s, "sill_plant2", 0.15, 2.33, size=0.28, z=1.15, seed=7, solid=False)

    # right wall: a dresser with a clock and a picture over it
    place_model(s, "dresser", "dresser", 2.55, -0.6, yaw=-90)
    place_model(s, "vase", "flower_vase", 2.55, -0.35, z=0.97, yaw=-90)
    place_model(s, "frame", "photo_frame", 2.6, -0.95, z=0.97, yaw=-100)
    P.wall_clock(s, "clock", 2.78, -0.6, 1.85, yaw=-90)
    P.picture(s, "picture", 2.78, 0.6, 1.55, yaw=-90, w=0.45, h=0.35, img="photo:landscape", frame="wood:#4A3426")

    # the kitchen table in the middle, chairs pushed in round it, a pendant over it
    place_model(s, "table", "kitchen_table", 0.1, -0.55, yaw=0)
    place_model(s, "chair_w", "wooden_chair", -0.85, -0.55, yaw=-90)
    place_model(s, "stool", "stool", 2.2, 0.9)
    place_model(s, "bowl_a", "bowl", -0.3, -0.35, z=0.79)
    place_model(s, "bowl_b", "bowl", 0.5, -0.35, z=0.79, variant={"band": "#C9553F"})
    s.add("mat", "box", (0.1, -0.55, 0.795), (0.7, 0.4, 0.006), "rug:#C9553F:#F2E3C4", solid=False)
    P.pendant(s, "pendant", 0.1, -0.55, H, drop=0.85, shade="#2E5A4A", power=55)
    s.add("rug", "box", (0.1, -0.6, 0.004), (2.6, 1.9, 0.008), "rug:#7A3A2E:#E0B870", solid=False, nav=False)

    s.light(name="sunset", type="area", at=(-0.3, 3.2, 1.8), rot=(70, 0, 180), size=1.2, color="#FFA860", power=300)
    s.light(name="stove_glow", type="point", at=(1.2, 1.5, 0.5), color="#FF8A3A", power=6, radius=0.1)

    # where people stand: Mom at the stove, the table sides, the doorway
    # yaw 0 faces -Y (towards the camera side), 180 faces +Y (the back wall), 90 faces +X
    s.mark("stove", 1.1, 1.4, 180)
    s.mark("door_in", -2.5, -1.35, 90)
    s.mark("table_s", 0.1, -1.38, 180)
    s.mark("table_n", -0.2, 0.06, 0)
    s.mark("middle", 1.1, 0.3, 180)
    s.points["window"] = (-0.3, 2.4, 1.6)
    return s


LIBRARY = {"kitchen_warm": kitchen_warm}
