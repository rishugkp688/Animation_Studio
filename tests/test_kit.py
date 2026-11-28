"""Unit tests for the pure-Python studio kit (no Blender needed).

    python3 tests/test_kit.py
"""

import json
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from kit.acting import Performer, Stage, EXPRESSIONS, face_code  # noqa: E402
from kit.rig import part_boxes, Body  # noqa: E402
from kit.geom import overlap_depth, element_obb, segment_hits_obb  # noqa: E402
from kit.layout import compile_plan, load_timing  # noqa: E402
from kit.camera import project  # noqa: E402
from kit import qc, story, sets, fonts, captions  # noqa: E402

EP = ROOT / "episodes/one-hug-left"
FILMS = ["one-hug-left", "three-words", "biggest-liar", "the-last-slice", "off-my-rocks"]   # every finished film is a regression fixture


class Locomotion(unittest.TestCase):
    def test_walk_keeps_stance_feet_planted(self):
        st = Stage()
        p = st.add(Performer("a", 0.8))
        p.place(0, (0, 0), 0.0)
        end = p.walk(0.2, [(0, -3), (2, -4)], end_yaw=math.pi / 2)
        prev = None
        worst = 0.0
        for f in range(int(end * 24) + 12):
            q = p.pose(f / 24)
            pts = q["points"]
            if prev:
                for s in "rl":
                    if q["feet_planted"][s] and prev[1][s]:
                        worst = max(worst, math.dist(pts["foot_" + s][:2], prev[0][s][:2]))
            prev = ({s: pts["foot_" + s] for s in "rl"}, q["feet_planted"])
        self.assertLess(worst, 0.022)

    def test_feet_never_sink_while_walking(self):
        st = Stage()
        p = st.add(Performer("a", 1.0))
        p.place(0, (0, 0), 0.0)
        end = p.walk(0.0, [(3, 0)], run=True)
        for f in range(int(end * 24)):
            b = part_boxes(p.body, p.pose(f / 24)["mats"])
            self.assertGreater(min(b["leg_r"].lowest(), b["leg_l"].lowest()), -0.03)

    def test_expressions_resolve(self):
        for name in EXPRESSIONS:
            e, m, x = face_code(name)
            self.assertTrue(0 <= e < 16 and 0 <= m < 16 and 0 <= x < 4)


class Geometry(unittest.TestCase):
    def test_route_to_a_blocked_point_beside_the_actor_is_never_empty(self):
        from kit.geom import Nav
        s = sets.load("grandpa_living")
        nav = Nav(s, [b for b in (element_obb(e, s.offset) for e in s.elements if e.get("nav")) if b is not None])
        a, b = (-2.5, -2.5), (-2.6, -2.5)      # free spot; target 10 cm into the wall's clearance
        self.assertTrue(nav.free(a))
        self.assertFalse(nav.free(b))
        self.assertEqual(nav.route(a, b), [b])  # used to be [], which crashed the walk

    def test_overlap_depth(self):
        from kit.rig import OBB
        ax = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
        a = OBB("a", (0, 0, 0), ax, (0.5, 0.5, 0.5))
        b = OBB("b", (0.8, 0, 0), ax, (0.5, 0.5, 0.5))
        c = OBB("c", (1.2, 0, 0), ax, (0.5, 0.5, 0.5))
        self.assertAlmostEqual(overlap_depth(a, b), 0.2, places=6)
        self.assertEqual(overlap_depth(a, c), 0.0)
        self.assertTrue(segment_hits_obb((-2, 0, 0), (2, 0, 0), a))
        self.assertFalse(segment_hits_obb((-2, 1, 0), (2, 1, 0), a))

    def test_sets_are_r6_scale(self):
        """Doors in the library must let a 1.3 m wide R6 adult through."""
        for sid, fn in sets.LIBRARY.items():
            s = fn()
            for e in s.elements:
                if e["name"].endswith(".leaf") and e["shape"] == "box":
                    w = max(e["size"][0], e["size"][1])
                    self.assertGreaterEqual(w, 1.3, f"{sid}: {e['name']} is {w} m wide")


class EpisodeChecks:
    """Run against every film in FILMS (see the subclasses below)."""
    slug = None

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes" / cls.slug
        cls.sp = json.loads((e / "screenplay.json").read_text())
        cls.timing = load_timing(e)
        cls.plan = compile_plan(cls.sp, cls.timing)

    def test_story_gate_passes(self):
        r = story.lint(self.sp, self.timing, self.plan)
        self.assertEqual(r["errors"], [])
        self.assertGreaterEqual(r["facts"]["locations"], 3)

    def test_layout_has_no_errors(self):
        # Every 3rd frame for speed. The foot-slide rule needs consecutive frames, so it is
        # covered by test_walk_keeps_stance_feet_planted and by the layout gate (step 1).
        rep = qc.run(self.plan, step=3)
        errs = [i for i in rep.merged() if i["severity"] == "error"]
        self.assertEqual(errs, [], json.dumps(errs[:5], indent=1))

    def test_close_ups_keep_eyes_in_upper_frame(self):
        for sh in self.plan.shots:
            cam = sh["camera"]
            if cam["size"] not in ("cu", "mcu") or cam["report"]:
                continue
            t = sh["t0"] + (sh["t1"] - sh["t0"]) * sh["cam"].get("key", 0.6)
            fr = min(cam["frames"], key=lambda f: abs(f[0] - t))
            eyes = self.plan.stage.performers[cam["subjects"][0]].pose(t)["points"]["eyes"]
            x, y, _ = project(fr[1], fr[2], fr[3], eyes)
            self.assertTrue(0.15 < x < 0.85 and 0.45 < y < 0.9, f"{sh['id']}: eyes at {x:.2f},{y:.2f}")

    def test_plan_follows_the_screenplay_narrator(self):
        summ = self.plan.summary()
        self.assertEqual(summ["narrator"], self.sp.get("narrator"))
        self.assertTrue(all("reverb" in s for s in summ["shots"]))
        self.assertTrue(captions.build(summ, self.sp.get("narrator"), self.sp.get("cast")).startswith("[Script Info]"))

    def test_duration_is_within_the_hard_limit(self):
        lo, hi = story.load_bar()["duration_s"]["limit"]
        self.assertTrue(lo <= self.plan.duration <= hi, self.plan.duration)


class OneHugLeft(EpisodeChecks, unittest.TestCase):
    slug = "one-hug-left"


class ThreeWords(EpisodeChecks, unittest.TestCase):
    slug = "three-words"


class BiggestLiar(EpisodeChecks, unittest.TestCase):
    slug = "biggest-liar"


class TheLastSlice(EpisodeChecks, unittest.TestCase):
    slug = "the-last-slice"


class OffMyRocks(EpisodeChecks, unittest.TestCase):
    slug = "off-my-rocks"


class Generality(unittest.TestCase):
    """Nothing in the engine may depend on one episode's cast or sets."""

    def test_gestures_can_target_set_points(self):
        sp = json.loads((EP / "screenplay.json").read_text())
        sh = sp["scenes"][1]["shots"][0]          # living room: has the 'photo' point
        sh["act"].append({"who": "kai", "t": 0.5, "do": "point", "at": "photo", "dur": 0.8})
        plan = compile_plan(sp, load_timing(EP), solve_cameras=False)
        t = plan.shots[6]["t0"] + 0.9
        self.assertIsNotNone(plan.stage.performers["kai"].pose(t))

    def test_sound_and_captions_follow_the_narrator(self):
        from kit import captions
        sp = json.loads((EP / "screenplay.json").read_text())
        plan = compile_plan(sp, load_timing(EP), solve_cameras=False).summary()
        self.assertEqual(plan["narrator"], "kai")
        self.assertTrue(all("reverb" in s for s in plan["shots"]))
        tints = captions.speaker_tints(plan, sp["cast"])
        self.assertEqual(list(tints)[0], "kai")
        self.assertIn("grandpa", tints)

    def test_a_camera_only_change_changes_the_plan_fingerprint(self):
        """Rendered frames are kept by plan fingerprint; a change that moves no shot, line or
        event (a camera side, a glance) must still change it, or stale frames are delivered."""
        sp = json.loads((EP / "screenplay.json").read_text())
        a = compile_plan(sp, load_timing(EP), solve_cameras=False).summary()
        sp["scenes"][0]["shots"][0]["cam"]["side"] = sp["scenes"][0]["shots"][0]["cam"].get("side", 0) + 15
        b = compile_plan(sp, load_timing(EP), solve_cameras=False).summary()
        self.assertNotEqual(json.dumps(a, indent=1), json.dumps(b, indent=1))

    def test_every_library_set_declares_sound(self):
        for sid in sets.LIBRARY:
            s = sets.load(sid)
            self.assertIn(s.surface, ("concrete", "wood", "vinyl"))
            self.assertEqual(len(s.reverb), 2)


class StoryGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sp = json.loads((EP / "screenplay.json").read_text())
        cls.timing = load_timing(EP)
        cls.plan = compile_plan(cls.sp, cls.timing, solve_cameras=False)
        cls.bar = story.load_bar()

    def bar_with(self, target, limit):
        bar = json.loads(json.dumps(self.bar))
        bar["duration_s"].update(target=target, limit=limit)
        return bar

    def test_duration_comes_from_the_quality_bar(self):
        d = self.plan.duration
        inside = story.lint(self.sp, self.timing, self.plan, self.bar_with([d - 5, d + 5], [d - 10, d + 10]))
        self.assertFalse([w for w in inside["warns"] if "duration" in w])
        long_ = story.lint(self.sp, self.timing, self.plan, self.bar_with([d - 20, d - 10], [d - 30, d + 10]))
        self.assertTrue([w for w in long_["warns"] if "target" in w])
        self.assertFalse([e for e in long_["errors"] if "duration" in e])
        too_long = story.lint(self.sp, self.timing, self.plan, self.bar_with([d - 20, d - 10], [d - 30, d - 5]))
        self.assertTrue([e for e in too_long["errors"] if "duration" in e])

    def test_prop_verbs_are_known_actions(self):
        # a film that picks things up must not fail the story gate on "unknown action 'pick_up'"
        from kit.handling import PROP_ACTIONS
        sp = json.loads(json.dumps(self.sp))
        acts = sp["scenes"][0]["shots"][0].setdefault("act", [])
        acts += [{"who": acts[0]["who"] if acts else "x", "t": 0.0, "do": do, "prop": "p"} for do in PROP_ACTIONS]
        errs = story.lint(sp, self.timing, self.plan)["errors"]
        self.assertFalse([e for e in errs if "unknown action" in e], errs)

    def test_story_limits_come_from_the_quality_bar(self):
        # the bar's "story" block is the one source: tighten it and the gate follows
        wpm = story.lint(self.sp, self.timing, self.plan)["facts"]["words_per_minute"]
        bar = self.bar_with(*[self.bar["duration_s"][k] for k in ("target", "limit")])
        self.assertFalse([e for e in story.lint(self.sp, self.timing, self.plan, bar)["errors"] if "words/min" in e])
        bar["story"]["max_words_per_minute"] = wpm - 1
        self.assertTrue([e for e in story.lint(self.sp, self.timing, self.plan, bar)["errors"] if "words/min" in e])

    def test_hold_must_say_why(self):
        sp = json.loads(json.dumps(self.sp))
        sh = sp["scenes"][0]["shots"][0]
        sh["hold"] = True
        self.assertTrue([e for e in story.lint(sp, self.timing, self.plan)["errors"] if "hold" in e])
        sh["hold"] = "the silence after the news lands"
        self.assertFalse([e for e in story.lint(sp, self.timing, self.plan)["errors"] if "hold" in e])

    def test_unknown_names_list_the_valid_ones(self):
        sp = json.loads(json.dumps(self.sp))
        sp["scenes"][0]["shots"][0]["act"].append({"who": "kai", "t": 0.0, "do": "cartwheel", "expr": "smug"})
        errs = story.lint(sp, self.timing, self.plan)["errors"]
        act = next(e for e in errs if "cartwheel" in e)
        expr = next(e for e in errs if "smug" in e)
        self.assertIn("walk", act)
        self.assertIn("teary", expr)


class Fonts(unittest.TestCase):
    def test_prefers_fira_then_falls_back(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(fonts.find("bold", dirs=[d], env={}), (None, None))
            (Path(d) / "DejaVuSans-Bold.ttf").write_bytes(b"x")
            self.assertEqual(fonts.find("bold", dirs=[d], env={})[1], "DejaVu Sans")
            (Path(d) / "FiraSans-Bold.otf").write_bytes(b"x")
            self.assertEqual(fonts.find("bold", dirs=[d], env={}), (str(Path(d) / "FiraSans-Bold.otf"), "Fira Sans"))
            own = Path(d) / "Mine-Bold.ttf"
            own.write_bytes(b"x")
            self.assertEqual(fonts.find("bold", dirs=[d], env={"BLOCKY_FONT_BOLD": str(own), "BLOCKY_FONT_FAMILY": "Mine"}),
                             (str(own), "Mine"))

    def test_captions_use_the_font_found(self):
        plan = {"lines": [], "shots": []}
        self.assertIn("Style: VO,Noto Sans,", captions.build(plan, font="Noto Sans"))


# The style seam (Agent_Docs/06-style-seam.md). Modules that are not part of the R6 style
# implementation may reach it only through these names: dimensions, posed geometry, named
# points and the expression/gesture vocabulary. Raw tables, atlas layouts and stud constants
# stay inside the style modules.
STYLE_MODULES = {"rig", "acting", "faces", "hair", "blender_build", "set_tour", "library_build", "fx_build"}
SEAM = {
    "rig": {"Body", "part_boxes", "points", "joint_matrices", "OBB"},
    "acting": {"Performer", "Stage", "EXPRESSIONS", "GESTURES"},
    "faces": set(),
    "blender_build": set(),
}


class StyleSeam(unittest.TestCase):
    def test_body_dimensions_come_only_from_the_rig_tables(self):
        from kit import rig
        old = dict(rig.PARTS), dict(rig.JOINTS)
        try:
            for k in ("leg_r", "leg_l"):
                j, c, sz = rig.PARTS[k]
                rig.PARTS[k] = (j, (0, 0, -1.3), (sz[0], sz[1], 2.6))
            rig.JOINTS["pelvis"] = ("root", (0, 0, 2.6))
            b = Body()
            self.assertAlmostEqual(b.leg / b.s, 2.6)
            self.assertAlmostEqual(b.hip_height / b.s, 2.6)
            self.assertAlmostEqual(b.height / b.s, 2.6 + 2.0 + rig.NECK_GAP + rig.HEAD_HEIGHT)
        finally:
            rig.PARTS.clear(); rig.PARTS.update(old[0])
            rig.JOINTS.clear(); rig.JOINTS.update(old[1])

    def test_r6_dimensions_are_unchanged(self):
        b = Body()
        self.assertEqual([round(v / b.s, 4) for v in (b.leg, b.arm, b.hip_height, b.height, b.eye_height, b.lateral, b.half_depth)],
                         [2.0, 1.55, 2.0, 5.26, 4.66, 0.5, 0.5])

    def test_shared_modules_use_only_the_seam(self):
        import ast
        kit = ROOT / "scripts" / "kit"
        leaks = []
        for f in sorted(kit.glob("*.py")):
            if f.stem in STYLE_MODULES or f.stem == "__init__":
                continue
            for node in ast.walk(ast.parse(f.read_text())):
                if isinstance(node, ast.ImportFrom) and node.module:
                    mod = node.module.split(".")[-1]
                    if mod in SEAM:
                        leaks += [f"{f.stem} imports {mod}.{a.name}" for a in node.names if a.name not in SEAM[mod]]
                elif isinstance(node, ast.Import):
                    leaks += [f"{f.stem} imports {a.name}" for a in node.names if a.name.split(".")[-1] in SEAM]
        self.assertEqual(leaks, [], "shared modules reaching past the style seam")


class Catalog(unittest.TestCase):
    """The catalog and schema are read from the engine; both films must validate."""

    def test_both_films_validate_against_the_schema(self):
        from kit import catalog
        sch = catalog.schema()
        for film in FILMS:
            sp = json.loads((ROOT / "episodes" / film / "screenplay.json").read_text())
            self.assertEqual(catalog.validate(sp, sch), [], film)

    def test_schema_errors_name_the_path_and_the_valid_values(self):
        from kit import catalog
        sp = json.loads((EP / "screenplay.json").read_text())
        sp["scenes"][0]["set"] = "moon_base"
        sp["scenes"][0]["shots"][0]["cam"]["size"] = "closeup"
        errs = catalog.validate(sp, catalog.schema())
        self.assertTrue(any(e.startswith("$.scenes[0].set") and "school_gate" in e for e in errs), errs)
        self.assertTrue(any(e.startswith("$.scenes[0].shots[0].cam.size") and "mcu" in e for e in errs), errs)

    def test_catalog_comes_from_the_engine(self):
        from kit import catalog, camera
        c = catalog.catalog()
        self.assertEqual(set(c["sets"]), set(sets.LIBRARY))
        self.assertEqual(set(c["expressions"]), set(EXPRESSIONS))
        self.assertTrue(set(camera.SIZE_STUDS) <= set(c["camera"]["sizes"]))
        used = {cm["look"]["hair"]["style"] for film in FILMS
                for cm in json.loads((ROOT / "episodes" / film / "screenplay.json").read_text())["cast"].values()
                if isinstance(cm.get("look", {}).get("hair"), dict)}
        self.assertTrue(used <= set(c["looks"]["hair"]), used - set(c["looks"]["hair"]))
        self.assertIn("warm", c["sound"]["music_moods"])


class ShotReport(unittest.TestCase):
    """Text review for models without vision (kit/shotreport.py)."""

    @classmethod
    def setUpClass(cls):
        from kit import shotreport
        sp = json.loads((EP / "screenplay.json").read_text())
        # The camera a benchmark agent tried on sh16 (Sonnet, 2026-11-27): Grandpa's back fills the frame.
        for sc in sp["scenes"]:
            for sh in sc["shots"]:
                if sh["id"] == "sh16":
                    sh["cam"].update(side=30, height="eye")
        cls.shots = {s["id"]: s for s in shotreport.describe(compile_plan(sp, load_timing(EP)), sp)}
        cls.text = shotreport.to_text(list(cls.shots.values()))

    def test_a_face_hidden_behind_another_actor_is_flagged(self):
        flags = self.shots["sh16"]["flags"]
        self.assertTrue(any("kai's face is behind grandpa" in f for f in flags), flags)

    def test_a_clean_close_up_reads_front_on_and_unflagged(self):
        sh = self.shots["sh03"]
        kai = next(a for a in sh["actors"] if a["id"] == "kai")
        self.assertEqual(kai["facing"], "front")
        self.assertTrue(kai["face_in_frame"])
        self.assertEqual(sh["flags"], [])

    def test_text_lists_lines_and_flags(self):
        self.assertIn('says  kai: "I got zero."', self.text)
        self.assertIn("!  subject kai's face is behind grandpa", self.text)


class Repair(unittest.TestCase):
    """Deterministic staging repair (kit/repair.py): bounded, minimal, reversible."""

    def test_knobs_are_mechanical_staging_fields_only(self):
        from kit import repair
        sp = json.loads((ROOT / "episodes/three-words/screenplay.json").read_text())
        for g in (dict(scene="sc4", actor="leo", other="ava", shot="sh20"), dict(scene="sc2", actor="ava", other=None, shot="sh08")):
            for k in repair.knobs(sp, g, at_scene_start=True):
                self.assertIn(k["kind"], ("point", "gap", "hug_contact"))
                if k["kind"] == "hug_contact":
                    self.assertEqual(repair.get(sp, k["path"])["do"], "hug")
                    vals = [v for v, _ in repair.candidates(sp, k)]
                    self.assertTrue(all(set(v) == {"at", "lift"} for v in vals))
                else:
                    self.assertIn(k["path"][-1], ("to", "at", "gap"), k)

    def test_candidates_are_bounded_and_nearest_first(self):
        from kit import repair
        sp = {"scenes": [{"id": "s", "cast": {"a": {"at": [0.0, 0.0]}}, "shots": []}]}
        c = list(repair.candidates(sp, dict(kind="point", path=["scenes", 0, "cast", "a", "at"])))
        self.assertEqual(len(c), len(repair.RINGS) * repair.DIRS)
        self.assertEqual([r for _, r in c], sorted(r for _, r in c))

    def test_apply_and_undo_are_exact_and_refuse_a_changed_screenplay(self):
        from kit import repair
        sp = json.loads((ROOT / "episodes/three-words/screenplay.json").read_text())
        path = ["scenes", 3, "cast", "leo", "at"]
        prop = dict(base=repair.sp_hash(sp), changes=[dict(path=path, old=repair.get(sp, path), new=[1.0, -1.0], absent=False),
                                                      dict(path=["scenes", 3, "shots", 6, "act", 3, "gap"], old=None, new=0.2, absent=True)])
        new, rec = repair.apply(sp, prop)
        self.assertEqual(repair.get(new, path), [1.0, -1.0])
        back, kept = repair.undo(new, rec)
        self.assertEqual(back, sp)
        self.assertEqual(kept, [])
        edited = json.loads(json.dumps(new))
        edited["scenes"][3]["cast"]["leo"]["at"] = [2.0, 2.0]     # a hand edit after the repair is kept
        back, kept = repair.undo(edited, rec)
        self.assertEqual(kept, [path])
        with self.assertRaises(ValueError):
            repair.apply(edited, prop)

    def test_a_start_mark_inside_furniture_is_repaired(self):
        from kit import repair
        sp = json.loads((ROOT / "episodes/three-words/screenplay.json").read_text())
        sp["scenes"][3]["cast"]["leo"] = {"at": [1.6, 1.1], "yaw": -90}    # inside the bedside cabinet
        timing = json.loads((ROOT / "episodes/three-words/voice/timing.json").read_text())
        p = repair.propose(sp, timing, max_evals=48, log=lambda m: None)
        self.assertTrue(p["ok"], p)
        self.assertEqual([c["path"] for c in p["changes"]], [["scenes", 3, "cast", "leo", "at"]])
        self.assertLessEqual(p["changes"][0]["size"], 0.8)


class HugDefaults(unittest.TestCase):
    """Hug contact defaults by height (kit/layout.py); stated values always win."""

    def test_taller_holds_high_shorter_holds_low_equal_is_left_to_the_screenplay(self):
        from kit.layout import hug_defaults, HUG_TALLER, HUG_SHORTER
        adult, child, twin = (Performer(n, scale=k) for n, k in (("a", 1.0), ("c", 0.76), ("t", 0.98)))
        self.assertEqual(hug_defaults(adult, child), HUG_TALLER)
        self.assertEqual(hug_defaults(child, adult), HUG_SHORTER)
        self.assertEqual(hug_defaults(adult, twin), {})

    def test_three_words_passes_with_every_hug_value_removed(self):
        sp = json.loads((ROOT / "episodes/three-words/screenplay.json").read_text())
        for sc in sp["scenes"]:
            for sh in sc["shots"]:
                for a in sh.get("act", []):
                    if a.get("do") == "hug":
                        for k in ("at", "lift", "lean", "head_pitch", "head_turn"):
                            a.pop(k, None)
        plan = compile_plan(sp, load_timing(ROOT / "episodes/three-words"), solve_cameras=False)
        errs = [i for i in qc.run(plan, step=2, shot_checks=False).merged() if i["severity"] == "error"]
        self.assertEqual(errs, [])


class Hair(unittest.TestCase):
    """Layered-lock hair (kit/hair.py): every style builds, clears the eyes, and sits outside the head."""

    def test_every_style_builds_a_closed_mesh(self):
        from kit import hair
        for style in hair.STYLES:
            v, f, _ = hair.build(style, 0.3, 0.565, seed=3)
            self.assertGreater(len(f), 200, style)
            self.assertTrue(all(max(face) < len(v) for face in f), style)

    def test_the_fringe_never_covers_the_eyes(self):
        from kit import hair
        from kit.rig import HEAD_RADIUS, HEAD_HEIGHT
        s, cv = 0.3, 0.565
        R, H = HEAD_RADIUS * s, HEAD_HEIGHT * s
        eye_z = (cv - 0.5) * H
        for style in hair.STYLES:
            v, _, _ = hair.build(style, s, cv, seed=3)
            # In front of the face (within 40 degrees of straight ahead) nothing hangs below the brow.
            front = [p for p in v if p[1] < -0.6 * R and abs(math.atan2(p[0], -p[1])) < math.radians(40)]
            low = min((p[2] for p in front), default=1.0)
            self.assertGreater(low, eye_z + 0.12 * H, f"{style}: hair at z={low:.3f} over the eyes (eyes at {eye_z:.3f})")

    def test_the_hair_shell_stays_outside_the_head(self):
        from kit.hair import Shell
        from kit.rig import HEAD_RADIUS, HEAD_HEIGHT
        R, H = HEAD_RADIUS, HEAD_HEIGHT
        bev = 0.2 * R
        # (offsets, highest point the style covers): bald_sides' tight band starts at 0.12 H.
        for (o_top, o_side), z_max in (((0.2, 0.08), 9.0), ((0.2, 0.035), 0.16 * H)):
            sh = Shell(R, H, o_top * R, o_side * R)
            for k in range(200):
                r, z, _, _ = sh.prof(k / 199 * (sh.a1 + sh.a2 + H / 2))
                if z > z_max:
                    continue
                # head: cylinder of radius R, height H, top edge bevelled by `bev`
                inside = r < R and z < H / 2 and not (r > R - bev and z > H / 2 - bev and (r - (R - bev)) + (z - (H / 2 - bev)) > bev)
                self.assertFalse(inside, f"offsets {o_top},{o_side}: shell point r={r:.3f} z={z:.3f} inside the head")


class SmoothMotion(unittest.TestCase):
    """Motion continuity fixes: no teleport into a new scene, no head whip, no leg flip mid-sit."""

    def test_a_scene_placement_cuts_off_a_walk_still_running_from_the_previous_scene(self):
        st = Stage()
        p = st.add(Performer("a", 1.0))
        p.place(0, (0, 0), 0.0, where="A")
        p.walk(0.0, [(0, -20)])                       # a long walk, still going at t=3
        p.place(3.0, (50, 50), 0.0, where="B")       # next scene starts
        self.assertEqual(p.base(3.5)["where"], "B")
        self.assertAlmostEqual(p.base(3.5)["root"][0], 50.0)

    def test_the_head_never_whips_when_a_look_target_passes_behind(self):
        st = Stage()
        p = st.add(Performer("a", 1.0))
        q = st.add(Performer("b", 1.0))
        p.place(0, (0, 0), 0.0)
        q.place(0, (0, -2), 0.0)
        p.look(0.0, "b")
        p.turn(0.5, math.pi, 1.0)                     # b ends up straight behind
        worst, prev = 0.0, None
        for f in range(0, 48):
            yaw = p.pose(f / 24)["neck"][2]
            if prev is not None:
                worst = max(worst, abs(yaw - prev))
            prev = yaw
        # Body spins 180 degrees in 1 s, so the neck counter-turns fast; the bug was a 2.3 rad jump.
        self.assertLess(worst, 0.5)

    def test_sitting_down_moves_the_legs_continuously(self):
        from kit.layout import _seat_approach, _seat_world
        s = sets.load("hospital_corridor")
        seat = _seat_world(s, "wait1")
        st = Stage()
        p = st.add(Performer("a", 1.0))
        p.place(0, _seat_approach(seat, p), seat["yaw"])
        end = p.sit(0.1, seat, 0.9)
        # Measured on the feet (what the eye sees), not Euler angles: a seated leg points straight
        # ahead, where its twist about its own long axis is free and invisible on a square block.
        feet = [p.pose(f / 24)["points"]["foot_l"] for f in range(0, int((end + 0.2) * 24))]
        # Change in per-frame foot velocity (a pop shows as a spike); a smooth sit peaks ~0.07 m.
        worst = max(math.dist((a[0] - 2 * b[0] + c[0], a[1] - 2 * b[1] + c[1], a[2] - 2 * b[2] + c[2]), (0, 0, 0))
                    for a, b, c in zip(feet, feet[1:], feet[2:]))
        self.assertLess(worst, 0.12)                  # the old flip threw the foot ~0.4 m in one frame

    def test_smooth_track_keeps_cuts_sharp(self):
        from kit.acting import smooth_track
        v = [(0.0,)] * 6 + [(5.0,)] * 6
        out = smooth_track(v, [6])
        self.assertEqual(out[5], (0.0,))
        self.assertEqual(out[6], (5.0,))
        spike = smooth_track([(0.0,)] * 5 + [(1.0,)] + [(0.0,)] * 5)
        self.assertLess(max(x[0] for x in spike), 0.4)


class Seating(unittest.TestCase):
    """Sitting down on camera (first used by Biggest Liar): the approach point clears the chair
    and the sit never sweeps legs through it."""

    def _chair(self, name="wait1"):
        from kit.layout import _seat_world
        s = sets.load("hospital_corridor")
        parts = [(e["name"], element_obb(e, s.offset)) for e in s.elements if e["name"].startswith(name + ".")]
        return _seat_world(s, name), [(n, b) for n, b in parts if b is not None]

    def test_walking_to_a_chair_and_sitting_never_passes_through_it(self):
        """Walk up facing the chair, turn round at the approach point, sit: the layout gate's own
        tolerances (0.025 m; 0.06 m against the seat once sitting) for a child, an adult and a
        large adult. The old 0.45 m x scale approach failed this by 0.09-0.12 m."""
        from kit.layout import _seat_approach
        from kit.qc import BODY_TOL
        seat, parts = self._chair()
        for scale in (0.76, 1.0, 1.1):
            st = Stage()
            p = st.add(Performer("a", scale))
            ap = _seat_approach(seat, p)
            p.place(0, (ap[0] + 0.3, ap[1] - 1.5), 0.0)
            t = p.walk(0.0, [ap], end_yaw=seat["yaw"])
            end = p.sit(t, seat, 0.9)
            for f in range(int((end + 0.3) * 24)):
                q = p.pose(f / 24)
                boxes = part_boxes(p.body, q["mats"], shrink=0.004)
                for name in ("leg_r", "leg_l", "torso"):
                    for cname, c in parts:
                        tol = 0.06 if q["sit"] > 0 and cname.endswith(".seat") else BODY_TOL
                        self.assertLess(overlap_depth(boxes[name], c), tol, f"scale {scale} {name} in {cname} at {f / 24:.2f}s")

    def test_hold_hand_allows_a_clasp(self):
        from kit.acting import GESTURES
        (part, other, depth), = GESTURES["hold_hand"].contacts({"who": "dad", "hand": "r"})
        self.assertEqual((part, other), ("arm_r", "dad:arm_*"))
        self.assertGreaterEqual(depth, 0.15)


class Environment(unittest.TestCase):
    """Set dressing (kit/props.py), the coastal sets, materials, weather and new shapes."""

    def test_every_material_kind_is_built(self):
        src = (ROOT / "scripts" / "kit" / "blender_build.py").read_text()
        for k in sets.MATERIAL_KINDS:
            if not k.startswith("window_") or k in ("window_storm", "window_dusk", "window_night", "window_class"):
                self.assertIn(f'"{k}"', src, f"material kind {k} has no branch in blender_build.material")
        for sid in sets.LIBRARY:
            for e in sets.load(sid).elements:
                kind = e["mat"].split(":")[0]
                self.assertIn(kind, sets.MATERIAL_KINDS, f"{sid}: {e['name']} uses unknown material '{e['mat']}'")

    def test_weather_kinds_match_the_builder(self):
        import re
        src = (ROOT / "scripts" / "kit" / "blender_build.py").read_text()
        block = src[src.index("WEATHER = {"):src.index("def build_weather")]
        self.assertEqual(set(re.findall(r'^    "([a-z]+)": dict', block, re.M)), set(sets.WEATHER_KINDS))

    def test_schema_accepts_scene_weather(self):
        from kit import catalog
        sch = catalog.schema()["properties"]["scenes"]["items"]
        base = {"id": "a", "set": "harbour", "shots": [{"id": "s", "cam": {"size": "ms", "on": "x"}}]}
        self.assertEqual(catalog.validate(dict(base, weather="storm"), sch), [])
        self.assertEqual(catalog.validate(dict(base, weather={"kind": "snow", "amount": 0.5}), sch), [])
        self.assertTrue(catalog.validate(dict(base, weather="hail"), sch))

    def test_marks_and_seats_stand_clear_of_solids(self):
        """Every mark in the coastal sets is inside the walkable bounds and not inside furniture."""
        from kit import sets_coast
        for sid in sets_coast.LIBRARY:
            s = sets.load(sid)
            x0, y0, x1, y1 = s.bounds
            for name, (x, y, _) in s.marks.items():
                self.assertTrue(x0 <= x <= x1 and y0 <= y <= y1, f"{sid}: mark {name} outside bounds")
                for e in s.solids():
                    ob = element_obb(e)
                    if ob is None or ob.centre[2] - ob.half[2] > 1.0:
                        continue
                    local = [sum((p - c) * a for p, c, a in zip((x, y, ob.centre[2]), ob.centre, ax)) for ax in ob.axes]
                    inside = all(abs(local[i]) < ob.half[i] + 0.12 for i in range(2))
                    self.assertFalse(inside, f"{sid}: mark {name} is inside '{e['name']}'")

    def test_prism_collides_as_its_box(self):
        ob = element_obb(dict(name="roof", shape="prism", at=(0, 0, 1), size=(4, 2, 1)))
        self.assertEqual(tuple(round(h, 6) for h in ob.half), (2.0, 1.0, 0.5))

    def test_clutter_never_blocks_a_walk(self):
        """Small dressing (shelf items, flowers, tufts, books, cups) is never solid."""
        small = (".plates", ".cup", ".jar", ".book", ".tin", ".bottle", ".tuft", ".flower", ".stem", ".fruit")
        for sid in sets.LIBRARY:
            for e in sets.load(sid).elements:
                if any(k in e["name"] for k in small):
                    self.assertFalse(e["solid"], f"{sid}: {e['name']} is solid")

    def test_dressed_rooms_are_dense(self):
        """The 'lived in' bar: a dressed interior has dozens of objects, not a dozen boxes."""
        for sid in ("keeper_room", "ada_bedroom", "house_kitchen", "house_living"):
            self.assertGreaterEqual(len(sets.load(sid).elements), 90, sid)


class Voice(unittest.TestCase):
    def test_spoken_numbers_match_digits(self):
        """ASR writes "112" for "one hundred and twelve"; the voice and listening checks spell it out."""
        for name in ("align.py", "listen.py"):
            src = (ROOT / "scripts" / "kit" / name).read_text()
            ns = {}
            exec(src[src.index("_ONES"):src.index("def norm")], ns)
            self.assertEqual(ns["number_words"](112), ["one", "hundred", "and", "twelve"], name)
            self.assertEqual(ns["number_words"](40), ["forty"], name)

    def test_sound_effects_and_ambiences_exist_for_the_coast(self):
        src = (ROOT / "scripts" / "kit" / "sound.py").read_text()
        for k in ("thunder", "lever", "match"):
            self.assertIn(f'"{k}": ({k},', src)
        for k in ("harbour", "storm", "storm_inside", "tower", "lamp_room"):
            self.assertIn(f'kind == "{k}"', src)

    def test_prop_events_make_a_sound(self):
        # layout emits pickup / handover / putdown; the mix must not drop them silently
        from kit import catalog
        src = (ROOT / "scripts" / "kit" / "layout.py").read_text()
        emitted = set(re.findall(r'events\.append\(\(t[^,]*, "(\w+)"', src)) - {"cloth", "badge", "sit"}
        self.assertTrue({"pickup", "putdown", "handover"} <= emitted, emitted)
        self.assertFalse(emitted - set(catalog._dict_keys("sound.py", "SFX")))


class Library(unittest.TestCase):
    """The model, motion, effect and character libraries (library/), read without Blender."""

    def test_models_are_described_and_built(self):
        from kit import library as lib
        ms = lib.models()
        self.assertGreaterEqual(len(ms), 100)
        src = "\n".join(p.read_text() for p in (ROOT / "library/builders").glob("*.py"))
        for mid, d in ms.items():
            self.assertIn(f'"{mid}"', src, f"{mid}: no builder")
            self.assertTrue(all(v > 0 for v in d["size"]), mid)
            if d.get("grip"):
                self.assertIn(d["hold"], ("upright", "tool"), mid)
            if d.get("attach"):
                self.assertIn(d["attach"]["anchor"], lib.ANCHORS, mid)
            self.assertTrue((ROOT / "library/previews" / f"{mid}.png").exists(), f"{mid}: no preview still")

    def test_place_model_adds_honest_collision(self):
        from kit import library as lib
        s = sets.Set("t", "t")
        lib.place_model(s, "table", "kitchen_table", 1.0, 2.0, yaw=90)
        cols = [e for e in s.elements if e.get("hidden")]
        self.assertEqual(len(cols), 5)                       # top + four legs, not one block
        self.assertTrue(all(e["solid"] for e in cols))
        self.assertIn("table.surface", s.points)
        self.assertAlmostEqual(s.points["table.surface"][2], 0.79, places=2)
        lib.place_model(s, "chair", "wooden_chair", 0, 0)
        self.assertIn("chair.seat", s.seats)
        self.assertTrue(any(e.get("tag") == "seat" for e in s.elements if e["name"].startswith("chair.col")))

    def test_motion_clips_are_gestures(self):
        from kit import library as lib
        from kit.acting import GESTURES
        clips = lib.motions()
        self.assertGreaterEqual(len(clips), 25)
        allowed = {"u", "arm_r", "arm_l", "neck", "neck_set", "gaze", "lean", "crouch", "aim_r", "aim_l", "aim_r_offset", "aim_l_offset"}
        for cid, c in clips.items():
            self.assertIn(cid, GESTURES)
            us = [k["u"] for k in c["keys"]]
            self.assertEqual(us, sorted(us), cid)
            self.assertTrue(0 <= us[0] and us[-1] <= 1, cid)
            for k in c["keys"]:
                self.assertFalse(set(k) - allowed, f"{cid}: unknown channel {set(k) - allowed}")
        loop = clips["clap"]
        # a looping clip held longer than its length keeps cycling inside its loop, then plays its outro
        mid = [lib.clip_time(loop, t, 5.0) for t in (1.0, 2.0, 3.0)]
        self.assertTrue(all(loop["loop"][0] <= u <= loop["loop"][1] for u in mid))
        self.assertAlmostEqual(lib.clip_time(loop, 5.0, 5.0), 1.0, places=3)

    def test_clip_plays_on_a_performer(self):
        st = Stage()
        p = st.add(Performer("a", 1.0))
        p.place(0, (0, 0), 0.0, where="x")
        rest = p.pose(1.0)["arm_r"]
        p.gesture(0.5, 2.1, "cheer")
        up = p.pose(1.2)["arm_r"]
        self.assertLess(up[0], rest[0] - 2.0)      # arm swung up overhead

    def test_mirrored_clip_is_the_reflection(self):
        # "mirror": true plays a clip with the other hand, aim and lean included
        def pose(**params):
            st = Stage()
            p = st.add(Performer("a", 1.0))
            p.place(0, (0, 0), 0.0, where="x")
            p.gesture(0.5, 1.5, "throw", at=(0.0, -3.0, 1.5), **params)
            return p.pose(1.1), p.pose(0.2)
        (plain, rest), (mirrored, _) = pose(), pose(mirror=True)
        self.assertGreater(abs(plain["arm_r"][0] - rest["arm_r"][0]), 0.3)     # the throwing arm moves
        for side, other in (("r", "l"), ("l", "r")):
            a, b = plain["arm_" + side], mirrored["arm_" + other]
            for x, y in zip(a, (b[0], -b[1], -b[2])):
                self.assertAlmostEqual(x, y, delta=0.08)
        self.assertAlmostEqual(plain["pelvis_rot"][1], -mirrored["pelvis_rot"][1], delta=0.02)

    def test_effects_name_known_types(self):
        from kit import library as lib
        fx_src = (ROOT / "scripts/kit/fx_build.py").read_text()
        for t in lib.EFFECT_TYPES:
            if t != "combo":
                self.assertIn(f'"{t}": fx_', fx_src)
        for eid, e in lib.effects().items():
            self.assertIn(e["type"], lib.EFFECT_TYPES, eid)
            for part in e.get("parts", []):
                self.assertIn(part, lib.effects())

    def test_character_presets_resolve(self):
        from kit import library as lib
        from kit import hair
        for cid, c in lib.characters().items():
            look = c["look"]
            self.assertIn(look["hair"]["style"], hair.STYLES, cid)
            for acc in look.get("accessories", []):
                mid = acc if isinstance(acc, str) else acc["model"]
                self.assertTrue(lib.model(mid).get("attach"), f"{cid}: {mid} is not wearable")
        sp = {"cast": {"m": {"preset": "mom_warm", "name": "Mum", "look": {"hair": {"color": "#111111"}}}}}
        lib.resolve_cast(sp)
        m = sp["cast"]["m"]
        self.assertEqual(m["name"], "Mum")
        self.assertEqual(m["look"]["hair"], {"style": "bun", "color": "#111111"})    # merged one level deep
        self.assertIn("outfits", m["look"])
        with self.assertRaises(KeyError):
            lib.resolve_cast({"cast": {"x": {"preset": "nobody"}}})

    def test_raised_arm_blends_along_the_short_way(self):
        # an aimed raised arm (Y near 180 deg) blended with a hand-keyed hanging pose must pass
        # through "forward", not swing down and back through the body
        from kit.rig import aim_euler, limb_dir
        from kit.acting import blend_limb
        up = aim_euler((0.0, -0.6, 0.8))           # forward and up
        self.assertGreater(abs(up[1]), math.pi / 2)
        hang = (-0.12, -0.08, 0.0)
        for w in (0.25, 0.5, 0.75):
            d = limb_dir(blend_limb(hang, up, w))
            self.assertLess(d[1], 0.0)             # always in front of the body (-Y)
        for k in range(31):                        # round trip of the direction helper
            ang = math.radians(-80 + k * 5)
            dv = (0.0, -math.cos(ang), math.sin(ang))
            self.assertLess(sum((x - y) ** 2 for x, y in zip(limb_dir(aim_euler(dv)), dv)), 1e-9)


class Handling(unittest.TestCase):
    """Props in hands: pick up, carry, hand over and put down (kit/handling.py)."""

    def _plan(self, acts, cast=None):
        sp = {"title": "t", "fps": 24, "narrator": None, "voices": {}, "lines": [], "beats": [], "setups": [], "music": [],
              "cast": {"mom": {"preset": "mom_warm"}, "ada": {"preset": "girl_ada"}},
              "props": {"pot": {"model": "soup_pot"}},
              "scenes": [{"id": "s", "set": "kitchen_warm", "cast": cast or {"mom": {"at": [0.9, 1.4], "yaw": 180}, "ada": {"at": [1.35, 0.23], "yaw": 180}},
                          "props": {"pot": "stove.burner_fl"}, "shots": [{"id": "a", "dur": 6.0, "cam": {"size": "ws", "on": "mom"}, "act": acts}]}]}
        return compile_plan(sp, None, solve_cameras=False)

    def test_pick_up_puts_the_hands_on_the_grips(self):
        from kit import handling as H
        plan = self._plan([{"who": "mom", "t": 0.2, "do": "pick_up", "prop": "pot", "spot": "chest"}])
        tr = plan.stage.props["pot"]
        self.assertEqual(tr.holder(0.1), None)
        self.assertEqual(tr.holder(2.0), "mom")
        p = plan.stage.performers["mom"]
        pose = p.pose(2.0)
        fists = [H.fist_world(p, pose["mats"], s) for s in ("r", "l")]
        miss = max(min(math.dist(f, g) for g in tr.grip_world(2.0)) for f in fists) - H.FIST_IN * p.body.s
        self.assertLess(miss, H.GRIP_TOL)
        self.assertGreater(tr.xf(2.0)[1][2], 0.93)     # lifted clear of the stove top

    def test_give_and_put_down(self):
        plan = self._plan([{"who": "mom", "t": 0.0, "do": "pick_up", "prop": "pot", "spot": "chest"},
                           {"who": "mom", "t": 1.2, "do": "walk", "to": [1.35, 1.04], "direct": True, "face": 0},
                           {"who": "mom", "t": "+0.2", "do": "give", "prop": "pot", "to": "ada", "spot": "chest"},
                           {"who": "ada", "t": 5.0, "do": "put_down", "prop": "pot", "on": [1.35, -0.3, 0.0]}])
        tr = plan.stage.props["pot"]
        self.assertEqual(tr.holder(4.8), "ada")
        self.assertIsNone(tr.holder(5.9))
        self.assertLess(math.dist(tr.xf(5.95)[1], (1.35, -0.3, 0.0)), 1e-6)

    def test_bad_handling_is_a_compile_error(self):
        from kit.layout import CompileError
        with self.assertRaises(CompileError):
            self._plan([{"who": "ada", "t": 0.5, "do": "put_down", "prop": "pot", "on": "table.surface"}])
        with self.assertRaises(CompileError):
            self._plan([{"who": "mom", "t": 0.5, "do": "pick_up", "prop": "kettle"}])

    def test_a_hold_the_prop_cannot_take_is_an_error(self):
        # a typo or a one-hand spot on a two-handed pot is named, never silently turned into "carry"
        from kit.layout import CompileError
        for bad in ({"spot": "chset"}, {"spot": "mouth"}, {"hands": "both"}):
            with self.assertRaises(CompileError) as e:
                self._plan([dict({"who": "mom", "t": 0.5, "do": "pick_up", "prop": "pot"}, **bad)])
            self.assertIn(str(list(bad.values())[0]), str(e.exception))
        self._plan([{"who": "mom", "t": 0.5, "do": "pick_up", "prop": "pot", "hands": "r", "spot": "mouth"}])   # one hand: fine

    def test_a_scene_prop_the_film_does_not_declare_is_an_error(self):
        from kit.layout import CompileError
        sp = json.loads((ROOT / "episodes/soup-test/screenplay.json").read_text())
        sp["scenes"][0]["props"]["spon"] = sp["scenes"][0]["props"].pop("spoon")     # a typo
        with self.assertRaises(CompileError) as e:
            compile_plan(sp, None, solve_cameras=False)
        self.assertIn("spon", str(e.exception))

    def test_qc_catches_an_unreachable_hold(self):
        # the pot stays "held" after Mom's arms have dropped: QC must see the hands off the grips
        plan = self._plan([{"who": "mom", "t": 0.0, "do": "pick_up", "prop": "pot", "spot": "chest"}])
        p = plan.stage.performers["mom"]
        p.gestures = [(g0, min(g1, 2.5) if n == "handle" else g1, n, gp) for g0, g1, n, gp in p.gestures]
        rep = qc.run(plan, step=6, shot_checks=False)
        self.assertTrue(any(m["rule"] == "prop.grip" for m in rep.merged()))

    def test_soup_test_scene_is_clean(self):
        sp = json.loads((ROOT / "episodes/soup-test/screenplay.json").read_text())
        plan = compile_plan(sp, None)
        errs = [m for m in qc.run(plan).merged() if m["severity"] == "error"]
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
