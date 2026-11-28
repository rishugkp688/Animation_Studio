"""Look at a set before a film uses it: establishing stills with the cinematic look.

    blender -b --factory-startup -P scripts/kit/set_tour.py -- OUTDIR SET[:TIME] [SET[:TIME] ...]
    blender -b --factory-startup -P scripts/kit/set_tour.py -- OUTDIR --views VIEWS.json

Builds each set with its own lights, sky, sun and haze, the film's key/fill/rim rig and the film
grade, stands a child for scale, and renders two wide views at preview size (540x960). Default
views stand in two opposite corners of an interior at eye height, or look across an exterior
from in front of it. VIEWS.json gives hand-placed ones:
    [{"set": id, "time": t, "views": [[cx, cy, cz, tx, ty, tz, lens], ...], "ada": [x, y, yaw]}]

The camera solver frames people, not places, so a storyboard is a poor test of a set. Judge a
set from these stills: patterned surfaces, things at eye level, a light source in frame.
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "kit"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import blender_build as B  # noqa: E402
from kit import sets as setlib  # noqa: E402
from kit.acting import Performer  # noqa: E402

CHILD = {"skin": "#E9BE95", "hair": {"style": "pigtails", "color": "#6B3A1E"},
         "outfits": {"default": {"top": {"style": "hoodie", "color": "#E0B83A", "trim": "#F4EEE4"}, "pants": "#2C3E50", "shoes": "#C23B30"}}}


def default_job(sid, time):
    st = setlib.load(sid)
    x0, y0, x1, y1 = st.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if st.kind == "exterior":
        views = [[cx - (x1 - x0) * 0.1, y0 - 6, 2.4, cx, y1, 2.0, 24], [x0 + 0.5, y0 + 0.5, 1.7, x1, y1, 1.8, 24]]
    else:
        views = [[x0 + 0.15, y0 + 0.15, 1.6, x1, y1, 1.0, 17], [x1 - 0.15, y0 + 0.15, 1.6, x0, y1, 1.0, 17]]
    return {"set": sid, "time": time or st.default_time, "views": views, "ada": [cx, cy, 0]}


def render_job(out, ji, job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B._MATS.clear()
    B.SET_LIGHTS.clear()
    sc = bpy.context.scene
    tex = out / "tex"
    tex.mkdir(exist_ok=True)
    st = setlib.load(job["set"])
    coll = bpy.data.collections.new("SET")
    sc.collection.children.link(coll)
    B.build_set(st, coll, B.draw_photos(tex))
    tod = st.times.get(job["time"]) or st.times[st.default_time]
    r = B.rig_for(st, job["time"])
    for (_, name), (ld, base) in B.SET_LIGHTS.items():
        ld.energy = base * float(tod.get("lights", {}).get(name, 1.0))
    if job.get("ada"):
        cast = bpy.data.collections.new("CAST")
        sc.collection.children.link(cast)
        ch = B.build_character("ada", {"look": CHILD}, Performer("ada", 0.76), B.faces.build_atlases(tex), tex, cast)
        x, y, yaw = job["ada"]
        ch["root"].location = (x, y, 0)
        ch["root"].rotation_euler = (0, 0, math.radians(yaw))
    # sky, sun and haze as the film builds them
    world = bpy.data.worlds.new("World")
    sc.world = world
    world.use_nodes = True
    wn, ln = world.node_tree.nodes, world.node_tree.links.new
    bg = wn["Background"]
    tc, sep, wr = wn.new("ShaderNodeTexCoord"), wn.new("ShaderNodeSeparateXYZ"), wn.new("ShaderNodeValToRGB")
    ln(tc.outputs["Generated"], sep.inputs[0])
    ln(sep.outputs["Z"], wr.inputs["Fac"])
    ln(wr.outputs["Color"], bg.inputs["Color"])
    hi, lo = tod["sky"]
    wr.color_ramp.elements[0].color = (*B.rgb(lo), 1)
    wr.color_ramp.elements[1].color = (*B.rgb(hi), 1)
    wr.color_ramp.elements[1].position = 0.6
    wr.color_ramp.interpolation = "EASE"
    bg.inputs["Strength"].default_value = tod["strength"] * r["world"]
    if tod.get("sun"):
        s_ = tod["sun"]
        sd = bpy.data.lights.new("Sun", "SUN")
        sd.energy, sd.color, sd.angle = s_["power"], B.rgb(s_["color"]), math.radians(3)
        B.new_obj("Sun", sd).rotation_euler = (math.pi / 2 - math.radians(s_["elev"]), 0, math.radians(s_["azim"]))
    if r["haze"] >= 0.003:
        x0, y0, x1, y1 = st.bounds
        hb = B.new_obj("HAZE", B.box_mesh("haze", (x1 - x0 + 2, y1 - y0 + 2, 4.0)))
        hb.location = ((x0 + x1) / 2, (y0 + y1) / 2, 2.0)
        vm = bpy.data.materials.new("haze")
        vm.use_nodes = True
        vn = vm.node_tree.nodes
        vn.remove(vn["Principled BSDF"])
        vol = vn.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = r["haze"]
        vm.node_tree.links.new(vol.outputs[0], vn["Material Output"].inputs["Volume"])
        hb.data.materials.append(vm)
    e = sc.eevee
    e.taa_render_samples = 24
    e.volumetric_end = 120 if st.kind == "exterior" else 30
    if hasattr(e, "use_fast_gi"):
        e.use_fast_gi = True
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 540, 960
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.view_settings.exposure = r.get("exposure", 0.0)
    B.film_grade(sc)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cd.clip_end = 600
    # the film's light rig, placed for each view the way blender_build.cinematic places it per shot
    rig = {}
    for name, size in (("key", 1.4), ("rim", 0.7), ("fill", 2.5)):
        ld = bpy.data.lights.new("RIG " + name, "AREA")
        ld.size, ld.shape, ld.use_shadow = size, "DISK", False
        ld.use_custom_distance, ld.cutoff_distance = True, 6
        ld.volume_factor, ld.spread = 0.0, math.radians(75)
        ld.color, ld.energy = B.rgb(r[name]), r[name + "_w"]
        ob = B.new_obj("RIG " + name, ld)
        if name == "rim" and bpy.data.collections.get("CAST"):
            ob.light_linking.receiver_collection = bpy.data.collections["CAST"]
        rig[name] = ob
    ceil = B._ceiling_z(st)
    paths = []
    for vi, (cx, cy, cz, tx, ty, tz, lens) in enumerate(job["views"]):
        S = Vector(list(job["ada"][:2]) + [1.0]) if job.get("ada") else Vector((tx, ty, tz))
        h = S - Vector((cx, cy, cz))
        h.z = 0
        h.normalize()
        right = Vector((h.y, -h.x, 0))
        for name, pos in (("key", S - h * 1.5 + right * 1.7 + Vector((0, 0, 1.0))),
                          ("rim", S + h * 1.6 - right * 0.9 + Vector((0, 0, 1.3))),
                          ("fill", S - h * 2.4 - right * 1.2 + Vector((0, 0, 0.2)))):
            if ceil is not None and name != "fill":
                pos.z = min(pos.z, ceil - (1.05 if name == "key" else 0.75))
            rig[name].location = pos
            rig[name].rotation_euler = (S - pos).to_track_quat("-Z", "Y").to_euler()
        cam.location, cd.lens = (cx, cy, cz), lens
        cam.rotation_euler = (Vector((tx, ty, tz)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        p = out / f"{ji:02d}_{job['set']}_{job['time']}_{vi}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    return paths


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out = Path(argv[0]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if argv[1] == "--views":
        jobs = json.loads(Path(argv[2]).read_text())
    else:
        jobs = [default_job(*(a.split(":") + [None])[:2]) for a in argv[1:]]
    for ji, job in enumerate(jobs):
        for p in render_job(out, ji, job):
            print(f"[tour] {p}", flush=True)


if __name__ == "__main__":
    main()
