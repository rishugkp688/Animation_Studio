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
from kit import mathx as mx  # noqa: E402

EP = ROOT / "episodes/one-hug-left"
FILMS = ["one-hug-left", "three-words", "biggest-liar", "the-last-slice", "off-my-rocks", "the-last-delivery"]   # every finished film is a regression fixture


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
        from kit.acting import EYES, BROWS, MOUTHS, EXTRAS, PUPILS
        for name in EXPRESSIONS:
            e, b, m, x1, x2, pu, size = face_code(name)
            self.assertTrue(0 <= e < len(EYES) and 0 <= b < len(BROWS) and 0 <= m < len(MOUTHS), name)
            self.assertTrue(0 <= x1 < len(EXTRAS) and 0 <= x2 < len(EXTRAS) and 0 <= pu < len(PUPILS), name)
            self.assertTrue(0.4 <= size <= 1.6, name)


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


class TheLastDelivery(EpisodeChecks, unittest.TestCase):
    slug = "the-last-delivery"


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
            self.assertIn(s.surface, ("concrete", "wood", "vinyl", "grass"))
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

    def _line(self, sp, lid):
        return next(l for l in sp["lines"] if l["id"] == lid)

    def test_picture_check_fails_a_named_thing_that_is_not_staged(self):
        # n01 plays at the school gate; a cake is not there
        sp = json.loads(json.dumps(self.sp))
        self._line(sp, "n01")["text"] = "In my town, everyone gets a cake and a number of hugs."
        errs, _ = story.picture_check(sp, self.plan)
        self.assertTrue([e for e in errs if "n01" in e and "'cake'" in e], errs)
        # ... and passes once a set dressed with one is used (house_kitchen has a cake)
        vocab = {"cake": ["thing:*cake*"], "kitchen": ["set:*kitchen*"]}
        self.assertFalse([e for e in story.picture_check(self.sp, self.plan, vocab)[0] if "cake" in e])

    def test_picture_check_finds_people_places_actions_and_time(self):
        errs, _ = story.picture_check(self.sp, self.plan)
        self.assertEqual(errs, [])           # one-hug-left stages what it names (its one memory line is waived)
        sp = json.loads(json.dumps(self.sp))
        # the hug-counter world: the first scene is at the school gate, in the morning, with Mom
        line = self._line(sp, "n01")
        for text, word, bad in [("At the hospital, everyone hugs.", "hospital", True),
                                ("Every night, everyone hugs.", "night", True),
                                ("My mom hugs everyone.", "mom", False),
                                ("Everyone hugs at school.", "school", False)]:
            line["text"] = text
            hit = [e for e in story.picture_check(sp, self.plan)[0] if f"'{word}'" in e]
            self.assertEqual(bool(hit), bad, (text, hit))

    def test_picture_waiver_needs_the_word_and_a_reason(self):
        sp = json.loads(json.dumps(self.sp))
        line = self._line(sp, "n01")
        line["text"] = "In my town, every night, everyone is born with hugs."
        line["not_shown"] = {"night": "the rule is told over a morning, it applies always"}
        errs, waived = story.picture_check(sp, self.plan)
        self.assertFalse([e for e in errs if "n01" in e], errs)
        self.assertTrue([w for w in waived if "n01" in w and "night" in w])
        line["not_shown"] = {"night": "why"}
        self.assertTrue([e for e in story.picture_check(sp, self.plan)[0] if "must say why" in e])
        line["not_shown"] = {"dragon": "it is not in the line at all"}
        self.assertTrue([e for e in story.picture_check(sp, self.plan)[0] if "does not say" in e])

    def test_picture_vocabulary_names_real_engine_things(self):
        # every set:, model:, expr:, fx: and do: token in studio/picture-words.json must be able to match
        from kit import library as lib
        from kit.acting import GESTURES
        from kit.handling import PROP_ACTIONS
        known = dict(set=set(sets.LIBRARY), model=set(lib.models()), expr=set(EXPRESSIONS), fx=set(lib.effects()),
                     do=set(GESTURES) | set(PROP_ACTIONS) | story.MOVES | {"fx", "badge", "run"})
        vocab = story.load_picture_words()
        import fnmatch
        for word, need in vocab.items():
            for n in need:
                for part in n.split("+"):
                    kind, _, pat = part.partition(":")
                    if kind in known:
                        self.assertTrue(fnmatch.filter(known[kind], pat), f"'{word}': {part} matches nothing")

    def test_unknown_names_list_the_valid_ones(self):
        sp = json.loads(json.dumps(self.sp))
        sp["scenes"][0]["shots"][0]["act"].append({"who": "kai", "t": 0.0, "do": "cartwheel", "expr": "smug"})
        errs = story.lint(sp, self.timing, self.plan)["errors"]
        act = next(e for e in errs if "cartwheel" in e)
        expr = next(e for e in errs if "smug" in e)
        self.assertIn("walk", act)
        self.assertIn("teary", expr)


class HookMotion(unittest.TestCase):
    """hook.motion: something big moves on screen in the first second (quality bar scene.hook)."""

    @classmethod
    def setUpClass(cls):
        cls.sp = json.loads((EP / "screenplay.json").read_text())
        cls.timing = load_timing(EP)
        cls.plan = compile_plan(cls.sp, cls.timing)
        cls.hb = qc.hook_bar()

    def test_off_screen_run_does_not_count(self):
        # Lily runs 2.5 m in one-hug-left's first second, but the hook shot is on Kai and Mom
        m = qc.hook_motion(self.plan, self.hb)
        self.assertNotIn("lily", m["people"])
        self.assertFalse(m["ok"])
        rep = qc.Report()
        qc.hook_check(self.plan, rep, self.hb)
        self.assertEqual([i["rule"] for i in rep.issues], ["hook.motion"])
        self.assertEqual(rep.issues[0]["severity"], "warn")

    def test_on_screen_run_passes(self):
        e = ROOT / "episodes/biggest-liar"
        plan = compile_plan(json.loads((e / "screenplay.json").read_text()), load_timing(e))
        m = qc.hook_motion(plan, self.hb)
        self.assertTrue(m["ok"], m)
        self.assertGreaterEqual(max(m["people"].values()), self.hb["min_travel_body"])

    def test_big_effect_passes_and_the_bar_decides(self):
        sp = json.loads(json.dumps(self.sp))
        first = sp["scenes"][0]["shots"][0]
        first["act"].append({"who": "kai", "t": 0.2, "do": "fx", "kind": "confetti"})
        m = qc.hook_motion(compile_plan(sp, self.timing), self.hb)
        self.assertEqual(m["fx"], ["confetti"])
        self.assertTrue(m["ok"])
        self.assertFalse(qc.hook_motion(compile_plan(sp, self.timing), dict(self.hb, big_fx=[]))["ok"])


class RidingAndMovingProps(unittest.TestCase):
    """Bicycles (mount / ride / dismount) and props that move by themselves (move, onto, in),
    on the-last-delivery's plan."""

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes/the-last-delivery"
        cls.sp = json.loads((e / "screenplay.json").read_text())
        cls.plan = compile_plan(cls.sp, load_timing(e), solve_cameras=False)
        cls.shots = {s["id"]: s for s in cls.plan.shots}
        cls.sam = cls.plan.stage.performers["sam"]
        cls.props = cls.plan.stage.props

    def test_ride_ease_keeps_speed_across_chained_rides(self):
        from kit.acting import ride_ease
        for e in ("both", "in", "out", "none"):
            self.assertAlmostEqual(ride_ease(0.0, e), 0.0)
            self.assertAlmostEqual(ride_ease(1.0, e), 1.0)
        h = 1e-4
        cruise = (ride_ease(0.5, "none") - ride_ease(0.5 - h, "none")) / h
        out_start = (ride_ease(h, "out") - ride_ease(0.0, "out")) / h
        in_end = (ride_ease(1.0, "in") - ride_ease(1.0 - h, "in")) / h
        stop = (ride_ease(1.0, "out") - ride_ease(1.0 - h, "out")) / h
        # per unit time; with the same metres per second the joins match when distances are chosen so
        self.assertAlmostEqual(out_start, in_end, places=3)
        self.assertGreater(out_start, cruise)
        self.assertLess(stop, 0.01)

    def test_rider_sits_on_the_saddle_with_feet_on_the_pedals_and_hands_on_the_bars(self):
        from kit import handling as H
        sh = self.shots["sh03"]
        bike = self.props["bike"]
        for t in (sh["t0"] + 0.2, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - 0.1):
            pose = self.sam.pose(t)
            r, o = bike.xf(t)
            saddle = mx.v_add(o, H._m3vec(r, tuple(c * bike.scale for c in H.SADDLE)))
            hips = pose["points"]["hips"]
            self.assertLess(math.hypot(hips[0] - saddle[0], hips[1] - saddle[1]), 0.06, t)
            bp = self.sam._bike_points(self.sam.base(t)["seat"], self.sam.base(t)["floor"], t)
            for side in ("r", "l"):
                self.assertLess(mx.v_len(mx.v_sub(pose["points"]["foot_" + side], bp["pedal_" + side])), 0.2, (t, side))   # rigid R6 legs point at the pedal
                self.assertLess(mx.v_len(mx.v_sub(pose["points"]["hand_" + side], bp["bar_" + side])), 0.3, (t, side))
        # the pedals turn as it rides: rigid R6 legs swing fore and aft round the crank
        rel = []
        for k in range(12):
            pts = self.sam.pose(sh["t0"] + 0.2 + k * 0.1)["points"]
            rel.append(mx.v_sub(pts["foot_r"], pts["hips"]))
        spread = max(mx.v_len(mx.v_sub(a, b)) for a in rel for b in rel)
        self.assertGreater(spread, 0.15)

    def test_the_bike_goes_where_the_rider_rides_then_stays_parked(self):
        s1, s9 = self.shots["sh01"], self.shots["sh09"]
        x0 = self.props["bike"].xf(s1["t0"] + 0.1)[1]
        x1 = self.props["bike"].xf(s1["t1"] - 0.1)[1]
        self.assertGreater(x1[0] - x0[0], 4.0)
        parked = [self.props["bike"].xf(s9["t0"] + d)[1] for d in (1.0, 1.8, 2.5)]
        self.assertTrue(all(mx.v_len(mx.v_sub(p, parked[0])) < 1e-6 for p in parked))
        self.assertEqual(self.sam.base(s9["t1"] - 0.1)["posture"], "stand")

    def test_parcel_rides_in_the_basket_then_flies_onto_the_truck_and_leaves_with_it(self):
        bike, parcel, truck = self.props["bike"], self.props["parcel"], self.props["truck"]
        t = self.shots["sh02"]["t0"] + 0.5
        basket = bike.point("basket", t)
        self.assertLess(mx.v_len(mx.v_sub(parcel.xf(t)[1], basket)), 0.05)
        flights = [st for (_, _, st) in parcel.segs if st["kind"] == "path"]
        self.assertEqual(len(flights), 1)
        flight = flights[0]
        sh6 = self.shots["sh06"]
        self.assertTrue(sh6["t0"] < flight["t0"] < sh6["t1"])        # launched during the brake
        mid = parcel.xf((flight["t0"] + flight["t1"]) / 2)[1]
        self.assertGreater(mid[2], max(flight["p0"][2], flight["p1"][2]) + 1.0)     # an arc, not a slide
        land = flight["t1"]
        self.assertLess(mx.v_len(mx.v_sub(parcel.xf(land)[1], truck.point("lip", land))), 0.05)
        later = self.shots["sh08"]["t1"]
        self.assertEqual(parcel.state_at(later)["kind"], "on")
        self.assertLess(mx.v_len(mx.v_sub(parcel.xf(later)[1], truck.point("lip", later))), 0.05)
        self.assertGreater(truck.xf(later)[1][0] - truck.xf(land)[1][0], 1.0)

    def test_a_scene_can_start_with_a_prop_inside_another(self):
        # sc3: the parcel starts on the truck's lip and comes with it to the stop line
        sh = self.shots["sh13"]
        for t in (sh["t0"], sh["t1"] - 0.05):
            self.assertLess(mx.v_len(mx.v_sub(self.props["parcel"].xf(t)[1], self.props["truck"].point("lip", t))), 0.05)
        # sc4: the card is inside the parcel the boy carries until she lifts it out
        sh = self.shots["sh18"]
        card, parcel = self.props["card"], self.props["parcel"]
        self.assertEqual(card.state_at(sh["t0"] + 0.5)["kind"], "on")
        self.assertEqual(card.holder(self.shots["sh21"]["t0"] + 0.5), "rose")

    def test_moving_prop_errors_name_the_fix(self):
        from kit.layout import CompileError
        sp = json.loads(json.dumps(self.sp))
        sp["scenes"][1]["shots"][0]["act"].append({"who": "sam", "t": 0.0, "do": "ride", "to": [0, 0]})
        with self.assertRaises(CompileError) as cm:
            compile_plan(sp, None, solve_cameras=False)
        self.assertIn("mount", str(cm.exception))
        sp = json.loads(json.dumps(self.sp))
        sp["scenes"][1]["shots"][0]["act"].append({"who": "truck", "t": 0.0, "do": "move", "to": [0, 0]})
        with self.assertRaises(CompileError) as cm:
            compile_plan(sp, None, solve_cameras=False)
        self.assertIn("not on stage", str(cm.exception))

    def test_town_sets_load_with_their_marks(self):
        for sid, marks in (("town_street", {"cat_bush", "brake_spot"}), ("town_park", {"path_mid"}),
                           ("town_crossing", {"stop_truck"}), ("granny_house", {"door", "doorstep", "gate"})):
            st = sets.load(sid)
            self.assertTrue(marks <= set(st.marks), sid)
            self.assertIn("sunset", st.times)
        cross = sets.load("town_crossing")
        self.assertEqual(cross.times["sunset"]["lights"], {"signal_red": 1, "signal_amber": 0, "signal_green": 0})


class CameraMoves(unittest.TestCase):
    """Orbit, crane, dolly zoom, whip, POV, shakes and focus pulls (kit/camera.py), on One Hug Left."""

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes/one-hug-left"
        sp = json.loads((e / "screenplay.json").read_text())
        cls.moves = {
            "sh02": {"size": "mcu", "on": "lily_dad", "move": "orbit", "arc": 50},
            "sh03": {"size": "cu", "on": "kai", "move": "dolly_zoom", "shake": [{"at": 0.4, "amp": 1.0, "dur": 0.5}]},
            "sh06": {"size": "ms", "on": "kai", "move": "crane_down"},
            "sh05": {"size": "cu", "on": "mom", "move": "whip", "to": "kai"},
            "sh08": {"size": "pov", "on": "grandpa", "at": "kai"},
            "sh01": {"size": "fs", "on": "lily_dad", "move": "push", "rack": {"to": "lily_dad", "at": 0.2}},
        }
        for sc in sp["scenes"]:
            for sh in sc["shots"]:
                if sh["id"] in cls.moves:
                    sh["cam"] = cls.moves[sh["id"]]
        cls.plan = compile_plan(sp, load_timing(e))
        cls.shots = {s["id"]: s for s in cls.plan.shots}

    def test_every_move_is_solved_with_its_kind(self):
        for sid, cam in self.moves.items():
            sol = self.shots[sid]["camera"]
            self.assertEqual(sol["size"], cam["size"], sid)
            if "move" in cam:
                self.assertEqual(sol["move"], cam["move"], sid)

    def test_orbit_circles_at_a_constant_distance(self):
        from kit.camera import at
        sh = self.shots["sh02"]
        sol = sh["camera"]
        ds, angs = [], []
        for k in range(9):
            t = sh["t0"] + (sh["t1"] - sh["t0"]) * k / 8
            loc, aim, _ = at(sol, t)
            ds.append(math.hypot(loc[0] - aim[0], loc[1] - aim[1]))
            angs.append(math.atan2(loc[1] - aim[1], loc[0] - aim[0]))
        self.assertLess(max(ds) - min(ds), 0.02)
        self.assertGreater(abs(mx.wrap(angs[-1] - angs[0])), math.radians(40))

    def test_dolly_zoom_keeps_the_subject_size_while_the_lens_changes(self):
        from kit.camera import at
        sh = self.shots["sh03"]
        a = at(sh["camera"], sh["t0"])
        b = at(sh["camera"], sh["t1"])
        self.assertGreater(b[2] / a[2], 1.4)
        size = lambda c: c[2] / mx.v_len(mx.v_sub(c[0], c[1]))     # noqa: E731  (image size ~ lens / distance)
        self.assertAlmostEqual(size(a), size(b), delta=0.02 * size(a))

    def test_crane_down_starts_high_and_lands_on_the_framing(self):
        from kit.camera import at
        sh = self.shots["sh06"]
        a = at(sh["camera"], sh["t0"])
        b = at(sh["camera"], sh["t1"])
        self.assertGreater(a[0][2] - b[0][2], 2.0)

    def test_whip_pan_ends_on_its_target_with_the_focus(self):
        from kit.camera import at, focus_distance
        sh = self.shots["sh05"]
        loc, aim, _ = at(sh["camera"], sh["t1"] - 0.01)
        kai = self.plan.stage.performers["kai"].pose(sh["t1"] - 0.01)["points"]["eyes"]
        to_k = mx.v_norm(mx.v_sub(kai, loc))
        self.assertGreater(mx.v_dot(to_k, mx.v_norm(mx.v_sub(aim, loc))), 0.99)
        self.assertAlmostEqual(focus_distance(self.plan, sh, sh["t1"] - 0.01, loc), mx.v_len(mx.v_sub(kai, loc)), delta=0.05)

    def test_pov_looks_from_the_eyes_at_the_target(self):
        from kit.camera import at
        sh = self.shots["sh08"]
        t = (sh["t0"] + sh["t1"]) / 2
        loc, aim, _ = at(sh["camera"], t)
        eyes = self.plan.stage.performers["grandpa"].pose(t)["points"]["eyes"]
        self.assertLess(mx.v_len(mx.v_sub(loc, eyes)), 0.35)
        self.assertEqual(sh["camera"]["subjects"], [])

    def test_a_shake_hits_and_dies_away(self):
        from kit.camera import shake_at, view
        sh = self.shots["sh03"]
        sol = sh["camera"]
        hit = sh["t0"] + 0.4
        self.assertEqual(shake_at(sol, hit - 0.05), 0.0)
        self.assertAlmostEqual(shake_at(sol, hit), 1.0)
        self.assertEqual(shake_at(sol, hit + 0.6), 0.0)
        quiet = [view(sol, hit - 0.3 + k / 48, 5)[1] for k in range(6)]
        shaken = [view(sol, hit + k / 48, 5)[1] for k in range(6)]
        jitter = lambda rs: max(abs(a[0] - b[0]) + abs(a[2] - b[2]) for a, b in zip(rs, rs[1:]))   # noqa: E731
        self.assertGreater(jitter(shaken), 3 * jitter(quiet))
        self.assertEqual(view(sol, hit + 0.1, 5), view(sol, hit + 0.1, 5))     # deterministic

    def test_the_renderer_and_qc_read_the_same_camera(self):
        from kit.camera import at
        from kit.shotreport import _cam_at
        sh = self.shots["sh02"]
        t = sh["t0"] + 0.37
        self.assertEqual(_cam_at(sh["camera"], t, sh["t0"], sh["t1"]), at(sh["camera"], t))


class SecondaryMotion(unittest.TestCase):
    """Wheels that turn, a brake that shows, background life (the-last-delivery)."""

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes/the-last-delivery"
        cls.sp = json.loads((e / "screenplay.json").read_text())
        cls.plan = compile_plan(cls.sp, load_timing(e), solve_cameras=False)
        cls.shots = {s["id"]: s for s in cls.plan.shots}

    def test_wheels_turn_with_the_distance_rolled(self):
        bike = self.plan.stage.props["bike"]
        sh = self.shots["sh03"]
        t0, t1 = sh["t0"] + 0.1, sh["t1"] - 0.1
        dist = math.dist(bike.xf(t0)[1][:2], bike.xf(t1)[1][:2])
        turned = bike.spin_angle("spin_f", t1) - bike.spin_angle("spin_f", t0)
        r = 0.33 * bike.scale
        self.assertAlmostEqual(abs(turned), dist / r, delta=0.03 * dist / r)
        # rolling forward turns the top of the wheel forward: a negative angle about +X
        self.assertLess(turned, 0.0)

    def test_the_braked_back_wheel_locks_in_the_skid(self):
        bike = self.plan.stage.props["bike"]
        sh = self.shots["sh06"]
        skid = [t / 48 for t in range(int(sh["t0"] * 48), int(sh["t1"] * 48)) if bike._skidding(t / 48)]
        self.assertGreater(len(skid), 4)
        a, b = skid[0], skid[-1]
        self.assertGreater(math.dist(bike.xf(a)[1][:2], bike.xf(b)[1][:2]), 0.2)        # still sliding
        self.assertAlmostEqual(bike.spin_angle("spin_r", a), bike.spin_angle("spin_r", b), places=6)
        self.assertNotAlmostEqual(bike.spin_angle("spin_f", a), bike.spin_angle("spin_f", b), places=2)

    def test_braking_dips_the_bike_and_throws_the_rider_forward(self):
        sam = self.plan.stage.performers["sam"]
        bike = self.plan.stage.props["bike"]
        cruise = self.shots["sh03"]["t0"] + 0.5
        sh = self.shots["sh06"]
        brake = max((sh["t0"] + k / 24 for k in range(int((sh["t1"] - sh["t0"]) * 24))),
                    key=lambda t: -(sam.base(t)["seat"] or {}).get("acc", 0.0))
        self.assertLess(sam.base(brake)["seat"]["acc"], -1.0)
        pitch = lambda t: math.asin(max(-1.0, min(1.0, bike.xf(t)[0][2][1])))      # noqa: E731  nose up/down
        self.assertAlmostEqual(pitch(cruise), 0.0, places=4)
        self.assertLess(pitch(brake), -0.02)
        self.assertGreater(sam.pose(brake)["pelvis_rot"][0], sam.pose(cruise)["pelvis_rot"][0] + 0.05)
        self.assertTrue(any(f["kind"] == "dust_puff" and f["at"] == "bike.wheel_r" for f in self.plan.fx))

    def test_a_stroll_walks_back_and_forth_until_its_time_is_up(self):
        sp = json.loads(json.dumps(self.sp))
        sh = sp["scenes"][0]["shots"][0]
        sh["act"] = [a for a in sh["act"] if a.get("who") != "passer"]
        sh["act"].append({"who": "passer", "t": 0.0, "do": "stroll", "between": [[-9.0, 4.6], [-4.0, 4.6]], "dur": 16.0, "pause": 0.6})
        plan = compile_plan(sp, None, solve_cameras=False)
        p = plan.stage.performers["passer"]
        xs = [p.base(t / 4)["root"][0] - plan.sets["town_street"].offset[0] for t in range(0, 64)]
        self.assertLess(min(xs), -8.5)
        self.assertGreater(max(xs), -4.5)
        turns = sum(1 for a, b, c in zip(xs, xs[1:], xs[2:]) if (b - a) * (c - b) < -1e-6)
        self.assertGreaterEqual(turns, 1)
        self.assertLessEqual(max(s_.t1 for s_ in p.segments if s_.kind == "walk"), 16.0)     # never past its time

    def test_plants_sway_outdoors_only(self):
        from kit.library import model, sway_for
        self.assertIsNotNone(sway_for(model("tree_oak"), exterior=True))
        self.assertIsNone(sway_for(model("tree_oak"), exterior=False))
        self.assertIsNone(sway_for(model("rock_large"), exterior=True))
        self.assertIsNone(sway_for(model("tree_oak"), exterior=True, override=False))
        self.assertEqual(sway_for(model("trash_can"), exterior=False, override=3)[0], 3.0)

    def test_vehicles_declare_their_wheels(self):
        from kit.library import model
        for mid, n in (("bicycle", 2), ("garbage_truck", 6), ("car", 4)):
            spin = model(mid).get("spin") or {}
            self.assertEqual(len(spin), n, mid)
            self.assertTrue(all(v["axis"] == "x" and v["r"] > 0.1 for v in spin.values()), mid)


class MotionFacesAndEffects(unittest.TestCase):
    """Walk styles, whole-body clips, the cat on its own legs, layered faces, automatic effects."""

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes/the-last-delivery"
        cls.plan = compile_plan(json.loads((e / "screenplay.json").read_text()), load_timing(e), solve_cameras=False)
        cls.shots = {s["id"]: s for s in cls.plan.shots}

    def _walk(self, style, run=False):
        st = Stage()
        p = st.add(Performer("a", 0.85))
        p.place(0, (0, 0), 0, where="x")
        return p, p.walk(0.0, [(6, 0)], run=run, style=style)

    def test_walk_styles_change_the_walk_and_keep_feet_on_the_floor(self):
        from kit.acting import WALK_STYLES
        _, normal = self._walk(None)
        _, tired = self._walk("tired")
        self.assertGreater(tired, normal * 1.2)
        for sty in WALK_STYLES:
            for run in (False, True):
                p, end = self._walk(sty, run)
                low = min(min(part_boxes(p.body, p.pose(f / 24)["mats"])[l].lowest() for l in ("leg_r", "leg_l"))
                          for f in range(int(end * 24)))
                self.assertGreater(low, -0.03, (sty, run))
        with self.assertRaises(ValueError):
            self._walk("moonwalk")

    def test_whole_body_clips_leave_the_ground_and_never_go_through_it(self):
        for clip, want in (("jump", "up"), ("lie_down", "down"), ("sit_ground", "down")):
            st = Stage()
            p = st.add(Performer("a"))
            p.place(0, (0, 0), 0, where="x")
            p.gesture(0.0, 2.4, clip)
            hips = []
            for f in range(60):
                po = p.pose(f / 24)
                self.assertGreater(min(b.lowest() for b in part_boxes(p.body, po["mats"]).values()), -0.01, clip)
                hips.append(po["points"]["hips"][2])
            if want == "up":
                self.assertGreater(max(hips), hips[0] + 0.25, clip)
            else:
                self.assertLess(min(hips), hips[0] - 0.3, clip)

    def test_a_clip_never_takes_a_hand_that_holds_a_prop(self):
        sam = self.plan.stage.performers["sam"]
        sh = self.shots["sh24"]
        self.assertTrue(any(g[2] == "double_take" for g in sam.gestures))
        parcel = self.plan.stage.props["parcel"]
        for k in range(10):
            t = sh["t0"] + 0.1 + k * 0.15
            hands = [sam.pose(t)["points"][h] for h in ("hand_r", "hand_l")]
            self.assertLess(min(math.dist(hh, g) for hh in hands for g in parcel.grip_world(t)), 0.1)

    def test_the_cat_gallops_on_its_legs_then_sits(self):
        cat = self.plan.stage.props["cat"]
        sh = self.shots["sh05"]
        t = sh["t0"] + 0.6
        cycles, v, _ = cat.creature._integrate(t)
        self.assertGreater(v, 2.5)
        a = [cat.part_euler("leg_fl", t + k / 48)[0] for k in range(12)]
        self.assertGreater(max(a) - min(a), 0.6)                 # the legs swing
        sit = self.shots["sh19"]["t0"] + 0.5
        r, _ = cat.xf(sit)
        self.assertLess(math.asin(max(-1, min(1, r[2][1]))), -0.4)   # sat back, nose up
        self.assertAlmostEqual(cat.part_euler("leg_fl", sit)[0], cat.part_euler("leg_fl", sit + 0.5)[0], places=3)

    def test_faces_mix_layers_and_blink_through_a_change(self):
        from kit.acting import face_spec, EYES
        f = face_spec({"base": "sad", "brows": "angry", "extra": "tears+blush"})
        self.assertEqual((f["eyes"], f["brows"], f["extra"]), ("sad", "angry", "tears+blush"))
        for bad in ({"base": "sad", "brows": "nope"}, {"extra": "a+b+c"}, "grinning"):
            with self.assertRaises(ValueError):
                face_spec(bad)
        st = Stage()
        p = st.add(Performer("a"))
        p.place(0, (0, 0), 0, where="x")
        p.face(1.0, "shock")
        self.assertIn(EYES[p.pose(0.99)["face"]["eyes"]], ("closed",))
        self.assertLess(p.pose(1.6)["face"]["size"], 0.8)

    def test_auto_effects_follow_what_happens(self):
        auto = [f for f in self.plan.fx if f.get("auto")]
        kinds = {(f["kind"], f["shot"]) for f in auto}
        self.assertIn(("exclaim", "sh06"), kinds)            # shock at the brake
        self.assertIn(("whoosh_trail", "sh06"), kinds)       # the flung parcel
        self.assertIn(("speed_lines", "sh05"), kinds)        # the cat at a gallop
        self.assertNotIn(("exclaim", "sh08"), kinds)         # "mark": false
        from kit import library as lib
        self.assertTrue(all(f["kind"] in lib.effects() for f in auto))


class PropClearance(unittest.TestCase):
    """QC: a held prop must not sit over its holder's eyes; props must not pass through each other."""

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes/the-last-delivery"
        cls.sp = json.loads((e / "screenplay.json").read_text())
        cls.timing = load_timing(e)

    def _face_errors(self, plan, sid):
        sh = next(s for s in plan.shots if s["id"] == sid)
        rep = qc.run(plan, step=4, window=(sh["t0"], sh["t1"]), shot_checks=False)
        return [i for i in rep.merged() if i["rule"] == "prop.face"]

    def test_a_letter_held_over_the_eyes_is_an_error_and_the_read_spot_is_clear(self):
        from kit import handling as H
        self.assertEqual(self._face_errors(compile_plan(self.sp, self.timing, solve_cameras=False), "sh21"), [])
        saved = H.SPOTS_TWO["read"]
        H.SPOTS_TWO["read"] = (0.0, 2.0, 0.75)       # the old spot: the card at eye level, 4 cm off the face
        try:
            errs = self._face_errors(compile_plan(self.sp, self.timing, solve_cameras=False), "sh21")
        finally:
            H.SPOTS_TWO["read"] = saved
        self.assertTrue(errs)
        self.assertIn("card", errs[0]["msg"])

    def test_props_passing_through_each_other_are_caught(self):
        plan = compile_plan(self.sp, self.timing, solve_cameras=False)
        sh = next(s for s in plan.shots if s["id"] == "sh26")
        t = sh["t0"] + 0.5
        # make two unrelated props overlap on purpose: the parcel set down where the cat sits
        cat, parcel = plan.stage.props["cat"], plan.stage.props["parcel"]
        if cat.xf(t) is None:
            self.skipTest("cat not on stage in sh26")
        parcel.add(t - 0.2, {"kind": "world", "pos": tuple(cat.xf(t)[1]), "yaw": 0.0, "set": cat.where(t)})
        rep = qc.run(plan, step=2, window=(t - 0.1, t + 0.3), shot_checks=False)
        self.assertTrue(any(i["rule"] == "prop.collision" and "inside prop" in i["msg"] for i in rep.merged()))

    def test_a_prop_lifted_out_of_its_parcel_is_allowed(self):
        plan = compile_plan(self.sp, self.timing, solve_cameras=False)
        sh = next(s for s in plan.shots if s["id"] == "sh20")
        rep = qc.run(plan, step=2, window=(sh["t0"], sh["t1"]), shot_checks=False)
        self.assertFalse([i for i in rep.merged() if "inside prop card" in i["msg"] or "card inside prop" in i["msg"]])


class Direction(unittest.TestCase):
    """Set dressing, frame cheats, frame density and the blocking plan (kit/direction.py)."""

    @classmethod
    def setUpClass(cls):
        e = ROOT / "episodes/the-last-delivery"
        cls.sp = json.loads((e / "screenplay.json").read_text())
        cls.timing = load_timing(e)
        sp = json.loads(json.dumps(cls.sp))
        sp["dress"] = {"town_park": [{"model": "trash_can", "at": [3.0, 3.6]}, {"model": "lamp_post", "at": [-4.0, 3.6]}]}
        for sc in sp["scenes"]:
            for sh in sc["shots"]:
                if sh["id"] == "sh12":
                    sh["frame"] = [{"model": "trash_can", "place": "fg_left"}, {"model": "tree_oak", "place": "bg_right"}]
        cls.dressed = compile_plan(sp, cls.timing)
        plain = json.loads(json.dumps(cls.sp))
        for sc in plain["scenes"]:
            for sh in sc["shots"]:
                if sh["id"] == "sh12":
                    sh.pop("frame", None)       # the film's own cheats for this shot, to compare with none
        cls.plain = compile_plan(plain, cls.timing)

    def test_ray_obb(self):
        from kit.geom import ray_obb
        from kit.rig import OBB
        b = OBB("b", (5, 0, 0), [(1, 0, 0), (0, 1, 0), (0, 0, 1)], (1, 1, 1))
        self.assertAlmostEqual(ray_obb((0, 0, 0), (1, 0, 0), b), 4.0)
        self.assertIsNone(ray_obb((0, 0, 0), (0, 1, 0), b))
        self.assertIsNone(ray_obb((0, 0, 0), (1, 0, 0), b, t_max=3.0))
        self.assertEqual(ray_obb((5, 0, 0), (1, 0, 0), b), 0.0)

    def test_film_dressing_becomes_part_of_the_set(self):
        park = self.dressed.sets["town_park"]
        names = {e["name"] for e in park.elements}
        self.assertIn("dress0.trash_can", names)
        self.assertTrue(any(n.startswith("dress0.trash_can.col") for n in names))    # solid: QC and paths see it
        self.assertNotIn("dress0.trash_can", {e["name"] for e in self.plain.sets["town_park"].elements})
        from kit.layout import CompileError
        sp = json.loads(json.dumps(self.sp))
        sp["dress"] = {"no_such_set": [{"model": "trash_can", "at": [0, 0]}]}
        with self.assertRaises(CompileError):
            compile_plan(sp, self.timing, solve_cameras=False)

    def test_cheats_frame_the_shot_without_hiding_the_subject(self):
        from kit.camera import at, project
        from kit.direction import model_box
        from kit.geom import segment_hits_obb
        ds = [d for d in self.dressed.dressing if d["shot"] == "sh12"]
        self.assertEqual({d["place"] for d in ds}, {"fg_left", "bg_right"})
        sh = next(s for s in self.dressed.shots if s["id"] == "sh12")
        subj = sh["camera"]["subjects"][0]
        for k in range(5):
            t = sh["t0"] + (sh["t1"] - sh["t0"]) * (0.05 + 0.9 * k / 4)
            loc, aim, lens = at(sh["camera"], t)
            eyes = self.dressed.stage.performers[subj].pose(t)["points"]["eyes"]
            for d in ds:
                self.assertFalse(segment_hits_obb(loc, mx.v_lerp(eyes, loc, 0.05), model_box(d["model"], d["pos"], d["yaw"], d["scale"]), shrink=0.02))
        fg = next(d for d in ds if d["place"] == "fg_left")
        loc, aim, lens = at(sh["camera"], sh["t0"] + (sh["t1"] - sh["t0"]) * 0.6)
        x = project(loc, aim, lens, (fg["pos"][0], fg["pos"][1], fg["pos"][2] + 0.5))[0]
        self.assertLess(x, 0.3)                       # on the left edge of the frame

    def test_density_sees_the_cheats(self):
        from kit.direction import frame_density
        a = frame_density(self.plain, next(s for s in self.plain.shots if s["id"] == "sh12"))
        b = frame_density(self.dressed, next(s for s in self.dressed.shots if s["id"] == "sh12"))
        self.assertFalse(a["layers"]["fg"])
        self.assertTrue(b["layers"]["fg"])
        self.assertGreater(b["n_things"], a["n_things"])
        for k in ("sky", "surface", "things", "actors"):
            self.assertTrue(0.0 <= b[k] <= 1.0)

    def test_blocking_plan_draws_every_shot_and_person(self):
        from kit.direction import blocking_svg
        svg = blocking_svg(self.dressed, "sc2")
        self.assertTrue(svg.startswith("<svg"))
        for sid in ("sh10", "sh11", "sh12"):
            self.assertTrue(sid in svg, sid)
        self.assertTrue(">sam<" in svg)
        self.assertTrue("(shot 3)" in svg, "the shot's cheats are drawn")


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
    "acting": {"Performer", "Stage", "EXPRESSIONS", "GESTURES", "FACE_LAYERS", "face_spec", "expr_name", "WALK_STYLES",
               "layer_mask", "MASKS"},     # masks name body parts (legs, arms, head), not joints: style-neutral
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

    def test_a_film_told_only_in_dialogue_needs_no_narrator(self):
        from kit import catalog
        sp = json.loads((EP / "screenplay.json").read_text())
        sp["narrator"] = None
        self.assertEqual(catalog.validate(sp, catalog.schema()), [])
        sp["narrator"] = 3
        self.assertTrue(catalog.validate(sp, catalog.schema()))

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
        # markers that carry no sound of their own: a throw's release (its "whoosh" is emitted beside
        # it) and a reaction (the body moves; what it reacts to made the noise)
        emitted = set(re.findall(r'events\.append\(\(t[^,]*, "(\w+)"', src)) - {"cloth", "badge", "sit", "release", "react"}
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
        allowed = {"u", "arm_r", "arm_l", "neck", "neck_set", "gaze", "lean", "crouch", "aim_r", "aim_l", "aim_r_offset", "aim_l_offset",
                   "leg_r", "leg_l", "lift", "body", "plant"}   # whole-body channels and their planted feet (2026-12)
        for cid, c in clips.items():
            self.assertIn(cid, GESTURES)
            us = [k["u"] for k in c["keys"]]
            self.assertEqual(us, sorted(us), cid)
            self.assertTrue(0 <= us[0] and us[-1] <= 1, cid)
            for k in c["keys"]:
                self.assertFalse(set(k) - allowed, f"{cid}: unknown channel {set(k) - allowed}")
                self.assertIn(k.get("plant", "rl"), ("rl", "r", "l", ""), cid)
            # a clip that moves the whole body says which feet stay on their spots (roadmap Phase 1)
            if lib.whole_body(c):
                self.assertTrue(any("plant" in k for k in c["keys"]), f"{cid}: whole-body clip without a \"plant\" channel")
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

    def test_clip_plant_keeps_the_foot_on_its_spot(self):
        # the planted foot of a whole-body clip stays put (the body moves over it), the free one
        # moves, and QC is told which is which
        st = Stage()
        p = st.add(Performer("a", 1.0))
        p.place(0, (0, 0), 0.0, where="x")
        p.gesture(0.3, 1.5, "stumble")
        r0, l0 = p.pose(0.2)["points"]["foot_r"], p.pose(0.2)["points"]["foot_l"]
        moved_l = 0.0
        for f in range(8, 40):
            pose = p.pose(f / 24)
            self.assertEqual(pose["feet_planted"], {"r": True, "l": False})
            r = pose["points"]["foot_r"]
            self.assertLess(math.hypot(r[0] - r0[0], r[1] - r0[1]), 0.002)
            l_ = pose["points"]["foot_l"]
            moved_l = max(moved_l, math.hypot(l_[0] - l0[0], l_[1] - l0[1]))
        self.assertGreater(moved_l, 0.1)
        # the action can plant the other way ("plant": "l"), mirrored clips swap sides
        from kit.acting import GESTURES
        self.assertEqual(GESTURES["stumble"].plant(0.2, 1.2, {"plant": "l"}), {"l"})
        self.assertEqual(GESTURES["stumble"].plant(0.2, 1.2, {"mirror": True}), {"l"})

    def test_crouching_clip_steps_its_free_foot(self):
        # kneeling frees one foot: it lifts off the floor while it travels instead of skating
        st = Stage()
        p = st.add(Performer("a", 1.0))
        p.place(0, (0, 0), 0.0, where="x")
        p.gesture(0.3, 2.1, "kneel")
        lifted = max(min(c[2] for c in part_boxes(p.body, p.pose(f / 24)["mats"])["leg_l"].corners()) for f in range(8, 30))
        self.assertGreater(lifted, 0.08)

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
            if "hair" in look:      # a faceless figure (shadow_tall) is bald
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


class Contacts(unittest.TestCase):
    """Uses solved from the prop's working end and checked every frame (kit/contact.py)."""

    def _soup(self, edit=None):
        sp = json.loads((ROOT / "episodes/soup-test/screenplay.json").read_text())
        if edit:
            edit(sp)
        return compile_plan(sp, None, solve_cameras=False)

    def _use(self, props, scene_props, acts, cast):
        sp = {"title": "t", "fps": 24, "narrator": None, "voices": {}, "lines": [], "beats": [], "setups": [], "music": [],
              "cast": {"mom": {"preset": "mom_warm"}, "ada": {"preset": "girl_ada"}}, "props": props,
              "scenes": [{"id": "s", "set": "kitchen_warm", "cast": cast, "props": scene_props,
                          "shots": [{"id": "a", "dur": 6.0, "cam": {"size": "ws", "on": list(cast)[0]}, "act": acts}]}]}
        return compile_plan(sp, None, solve_cameras=False)

    def _misses(self, plan):
        from kit import contact as C
        out = []
        for c in plan.contacts:
            for k in range(int(c["t0"] * 24) + 1, int(c["t1"] * 24)):
                out.append(C.measure(plan, c, k / 24))
        return out

    def test_the_spoons_bowl_is_in_the_soup_on_every_frame(self):
        from kit import contact as C
        plan = self._soup()
        stir = [c for c in plan.contacts if c["what"] == "stir"]
        self.assertEqual(len(stir), 1)
        self.assertTrue(stir[0]["wet"])
        self.assertLessEqual(max(self._misses(plan)), C.TOL)
        pot, spoon = plan.stage.props["pot"], plan.stage.props["spoon"]
        t = (stir[0]["t0"] + stir[0]["t1"]) / 2
        self.assertEqual(C.miss_in(pot, spoon.point("bowl", t), t, wet=True), 0.0)

    def test_a_cook_out_of_reach_is_a_contact_error_that_says_where_to_stand(self):
        def far(sp):
            sp["scenes"][0]["cast"]["mom"]["at"] = [0.2, 1.4]
        plan = self._soup(far)
        self.assertIn("move mom", plan.contacts[0]["hint"])
        errs = [m for m in qc.run(plan, step=6, window=(0, 3), shot_checks=False).merged() if m["rule"] == "prop.contact"]
        self.assertTrue(errs)
        self.assertIn("move mom", errs[0]["msg"])
        self.assertIn("to about [", errs[0]["msg"])

    def test_a_pot_moved_away_after_the_solve_is_caught(self):
        plan = self._soup()
        st = plan.stage.props["pot"].segs[0][2]
        st["pos"] = (st["pos"][0] + 0.45, st["pos"][1], st["pos"][2])
        plan.stage.props["pot"]._cache.clear()
        rules = {m["rule"] for m in qc.run(plan, step=6, window=(0.5, 3), shot_checks=False).merged()}
        self.assertIn("prop.contact", rules)

    def test_hand_tuned_lift_and_toolless_stirs_are_refused(self):
        from kit.layout import CompileError

        def lift(sp):
            sp["scenes"][0]["shots"][0]["act"][1]["lift"] = 0.32
        with self.assertRaises(CompileError) as e:
            self._soup(lift)
        self.assertIn("lift", str(e.exception))

        def no_spoon(sp):
            sp["scenes"][0]["props"].pop("spoon")
            sh = sp["scenes"][0]["shots"][2]
            sh["act"] = [a for a in sh["act"] if a.get("prop") != "spoon"]
        with self.assertRaises(CompileError) as e:
            self._soup(no_spoon)
        self.assertIn("holds no tool", str(e.exception))

    def test_a_tool_through_a_pot_wall_is_a_collision(self):
        from kit import contact as C
        plan = self._soup()
        pot = plan.stage.props["pot"]
        r, o = pot.xf(1.0)
        ins = C.hollow(pot)
        wall = (o[0] + ins["r"] + ins["wall"] / 2, o[1], o[2] + 0.1)        # in the wall, half way up
        inside = (o[0], o[1], o[2] + 0.1)
        self.assertGreater(C.wall_depth(pot, wall, 1.0), 0.0)
        self.assertEqual(C.wall_depth(pot, inside, 1.0), 0.0)
        self.assertGreater(C.wall_depth(pot, (o[0], o[1], o[2] + 0.008), 1.0), 0.0)   # in the floor

    def test_a_drink_brings_the_rim_to_the_mouth(self):
        from kit import contact as C
        for model in ("mug", "teacup"):
            for who, at in (("ada", [1.35, 0.23]), ("mom", [0.9, 1.0])):
                plan = self._use({"cup": {"model": model}}, {"cup": {"held_by": who, "hands": "r", "spot": "carry"}},
                                 [{"who": who, "t": 0.5, "do": "drink", "prop": "cup", "dur": 2.0}], {who: {"at": at, "yaw": 180}})
                self.assertEqual([c["kind"] for c in plan.contacts], ["rim_at"])
                self.assertLessEqual(max(self._misses(plan)), C.TOL, f"{who} drinking from a {model}")
                errs = [m for m in qc.run(plan, step=3, shot_checks=False).merged() if m["severity"] == "error"]
                self.assertEqual(errs, [], f"{who} drinking from a {model}")

    def test_a_pour_into_a_cup_puts_the_spout_over_it(self):
        from kit import contact as C
        plan = self._use({"pot": {"model": "teapot"}, "cup": {"model": "teacup"}},
                         {"pot": {"held_by": "mom", "hands": "r", "spot": "read"}, "cup": "table.surface"},
                         [{"who": "mom", "t": 0.5, "do": "pour", "prop": "pot", "into": "cup", "dur": 2.2}], {"mom": {"at": [0.4, 0.05], "yaw": 0}})
        self.assertEqual(plan.contacts[0]["kind"], "over")
        self.assertLessEqual(max(self._misses(plan)), C.TOL)
        self.assertEqual([m for m in qc.run(plan, step=3, shot_checks=False).merged() if m["severity"] == "error"], [])
        # a cup out of reach across the table: an error with a move
        far = self._use({"pot": {"model": "kettle"}, "cup": {"model": "teacup"}},
                        {"pot": {"held_by": "ada", "hands": "r", "spot": "read"}, "cup": "table.surface"},
                        [{"who": "ada", "t": 0.5, "do": "pour", "prop": "pot", "into": "cup", "dur": 2.2}], {"ada": {"at": [0.4, 0.05], "yaw": 0}})
        self.assertIn("move ada", far.contacts[0]["hint"])
        with self.assertRaises(Exception):
            self._use({"pot": {"model": "teapot"}, "cup": {"model": "plate"}},
                      {"pot": {"held_by": "mom", "hands": "r", "spot": "read"}, "cup": "table.surface"},
                      [{"who": "mom", "t": 0.5, "do": "pour", "prop": "pot", "into": "cup", "dur": 2.2}], {"mom": {"at": [0.4, 0.05], "yaw": 0}})

    def test_a_held_prop_starts_in_the_hand(self):
        plan = self._use({"cup": {"model": "mug"}}, {"cup": {"held_by": "ada", "hands": "r", "spot": "carry"}}, [],
                         {"ada": {"at": [1.35, 0.23], "yaw": 180}})
        self.assertFalse([m for m in qc.run(plan, step=1, window=(0, 0.5), shot_checks=False).merged() if m["rule"] == "prop.grip"])

    def test_a_strike_lands_on_its_frame_and_the_target_reacts_then(self):
        from kit import contact as C
        sp = json.loads((ROOT / "episodes/hit-test/screenplay.json").read_text())
        plan = compile_plan(sp, None, solve_cameras=False)
        self.assertEqual(len(plan.impacts), 2)
        dt = 1 / plan.fps
        for im, c in zip(plan.impacts, [c for c in plan.contacts if c["kind"] == "hit"]):
            self.assertAlmostEqual(im["t"] * plan.fps, round(im["t"] * plan.fps), places=6)     # on a frame
            self.assertLessEqual(C.measure(plan, c, im["t"]), C.TOL, im)
        ball = plan.stage.props["ball"]
        th = plan.impacts[0]["t"]
        self.assertEqual(ball.xf(th - dt)[1], ball.xf(th - 0.5)[1])           # still until the hit
        self.assertGreater(math.dist(ball.xf(th + 3 * dt)[1], ball.xf(th - dt)[1]), 0.05)
        self.assertTrue(ball.bounces())
        ys = [ball.xf(th + k * dt)[1][1] for k in range(int(3 / dt))]
        self.assertGreater(min(ys), -5.1)                                       # off the fence, not through it
        dummy = plan.stage.props["dummy"]
        tp = plan.impacts[1]["t"]
        self.assertEqual(dummy._tilt_at(tp - dt), 0.0)
        before, after = dummy.point("top", tp - dt), dummy.point("top", tp + 3 * dt)
        nova = plan.stage.performers["nova"].base(tp)["root"]
        self.assertGreater(math.dist(after[:2], nova[:2]), math.dist(before[:2], nova[:2]))   # rocks away from her
        rep = qc.run(plan, shot_checks=False)
        self.assertEqual([m for m in rep.merged() if m["severity"] == "error"], [])

    def test_impact_sync_catches_a_target_that_moves_early_or_a_silent_hit(self):
        sp = json.loads((ROOT / "episodes/hit-test/screenplay.json").read_text())
        plan = compile_plan(sp, None, solve_cameras=False)
        ball = plan.stage.props["ball"]
        segs = [list(s) for s in ball.segs]
        for sg in segs:
            if sg[2]["kind"] == "flight":
                sg[0] -= 3 / plan.fps                                           # the ball leaves 3 frames early
                sg[2] = dict(sg[2], t0=sg[0])
        ball.segs = [tuple(s) for s in segs]
        ball._cache.clear()
        kai = plan.stage.performers["kai"]
        kai.events = [e for e in kai.events if not e[1].startswith("hit")]
        msgs = [m["msg"] for m in qc.run(plan, step=1, shot_checks=False).merged() if m["rule"] == "sync.impact"]
        self.assertTrue(any("moves before it is hit" in m for m in msgs), msgs)
        self.assertTrue(any("no sound" in m for m in msgs), msgs)

    def test_a_punch_on_a_person_makes_them_flinch_on_the_frame(self):
        sp = {"title": "t", "fps": 24, "narrator": None, "voices": {}, "lines": [], "beats": [], "setups": [], "music": [],
              "cast": {"nova": {"preset": "hero_nova"}, "vex": {"preset": "villain_vex"}}, "props": {},
              "scenes": [{"id": "s", "set": "backyard_day", "cast": {"nova": {"at": [-1.5, -2.0], "yaw": 180}, "vex": {"at": [-1.5, -1.25], "yaw": 0}},
                          "shots": [{"id": "a", "dur": 3.0, "cam": {"size": "two", "on": ["nova", "vex"]},
                                     "act": [{"who": "nova", "t": 0.4, "do": "strike", "target": "vex.chest", "windup": 0.5}]}]}]}
        plan = compile_plan(sp, None, solve_cameras=False)
        th = plan.impacts[0]["t"]
        self.assertTrue(any(n == "flinch" and abs(g0 - th) < 1e-6 for g0, _, n, _ in plan.stage.performers["vex"].gestures))
        rules = {m["rule"] for m in qc.run(plan, step=1, shot_checks=False).merged() if m["severity"] == "error"}
        self.assertNotIn("sync.impact", rules)
        if plan.contacts[0]["hint"] == "":
            self.assertNotIn("prop.contact", rules)
        else:
            self.assertIn("move nova", plan.contacts[0]["hint"])

    def test_a_bat_in_the_grass_is_caught(self):
        sp = json.loads((ROOT / "episodes/hit-test/screenplay.json").read_text())
        sp["scenes"][0]["props"]["bat"].pop("ready")                              # arm hanging: the bat points into the lawn
        plan = compile_plan(sp, None, solve_cameras=False)
        msgs = [m["msg"] for m in qc.run(plan, step=4, window=(0, 1.5), shot_checks=False).merged() if m["rule"] == "prop.collision"]
        self.assertTrue(any("into the floor" in m for m in msgs), msgs)

    def test_motion_pop_flags_a_jump_and_lets_an_authored_snap_through_as_a_warning(self):
        sp = json.loads((ROOT / "episodes/hit-test/screenplay.json").read_text())
        plan = compile_plan(sp, None, solve_cameras=False)
        ball = plan.stage.props["ball"]
        rest = [s for s in ball.segs if s[2]["kind"] == "world"][0][2]
        ball.add(0.5, dict(rest, pos=(rest["pos"][0] + 0.4, rest["pos"][1], rest["pos"][2])))      # a teleport
        ball.add(0.55, dict(rest))
        kai = plan.stage.performers["kai"]
        kai.gesture(1.6, 1.9, "flinch", blend_in=0.0)                                              # a snap on purpose
        pops = [m for m in qc.run(plan, step=1, window=(0, 2.2), shot_checks=False).merged() if m["rule"] == "motion.pop"]
        self.assertTrue(any(m["severity"] == "error" and m["msg"].startswith("ball jumps") for m in pops), pops)
        self.assertTrue(any(m["severity"] == "warn" and "on purpose" in m["msg"] for m in pops), pops)

    def test_walking_over_a_spot_you_look_at_does_not_snap_the_head(self):
        from kit import mathx as mx
        sp = {"title": "t", "fps": 24, "narrator": None, "voices": {}, "lines": [], "beats": [], "setups": [], "music": [],
              "cast": {"kai": {"preset": "boy_kai"}}, "props": {},
              "scenes": [{"id": "s", "set": "backyard_day", "cast": {"kai": {"at": [-2.0, -2.0], "yaw": 90}},
                          "shots": [{"id": "a", "dur": 4.0, "cam": {"size": "ws", "on": "kai"},
                                     "act": [{"who": "kai", "t": 0.0, "look": [-1.0, -2.0, 0.05]},
                                             {"who": "kai", "t": 0.3, "do": "walk", "to": [0.5, -2.0], "direct": True}]}]}]}
        plan = compile_plan(sp, None, solve_cameras=False)
        p = plan.stage.performers["kai"]
        prev, worst = None, 0.0
        for f in range(0, 96):
            v = mx.rotate(p.pose(f / 24)["mats"]["neck"], (0, -1, 0))
            if prev:
                worst = max(worst, math.degrees(math.acos(max(-1, min(1, mx.v_dot(prev, v))))))
            prev = v
        self.assertLess(worst, 12.0)

    def _omr(self):
        return json.loads((ROOT / "episodes/off-my-rocks/screenplay.json").read_text())

    def test_a_lever_is_pulled_about_its_hinge_with_the_hand_on_it(self):
        from kit import contact as C
        plan = compile_plan(self._omr(), load_timing(ROOT / "episodes/off-my-rocks"), solve_cameras=False)
        pulls = [c for c in plan.contacts if c["kind"] == "grip"]
        self.assertEqual(len(pulls), 2)
        lever = plan.stage.props["lever"]
        for c in pulls:
            for k in range(int(c["t0"] * 24) + 1, int(c["t1"] * 24)):
                self.assertLessEqual(C.measure(plan, c, k / 24), C.TOL, (c["who"], k / 24))
            # it turned: the knob moved, the hinge did not
            a, b = c["t0"] - 0.05, c["t1"]
            self.assertGreater(math.dist(lever.grip_world(a)[0], lever.grip_world(b)[0]), 0.1)
            self.assertLess(math.dist(lever.xf(a)[1], lever.xf(b)[1]), 1e-9)

    def test_a_reach_that_must_touch_is_checked_and_hinted_from_the_shoulder(self):
        sp = self._omr()
        T = {sh["id"]: sh for s in sp["scenes"] for sh in s["shots"]}
        for a in T["sh17"]["act"]:
            if a.get("who") == "ada" and a.get("do") == "walk" and a.get("to") == [1.72, 1.0]:
                a["to"] = [1.2, 0.5]                               # stops well short of the stove
        plan = compile_plan(sp, load_timing(ROOT / "episodes/off-my-rocks"), solve_cameras=False)
        c = [c for c in plan.contacts if c["kind"] == "touch" and c["shot"] == "sh18"][0]
        self.assertIn("move ada", c["hint"])
        self.assertNotIn("moving cannot fix", c["hint"])           # a reach is fixed by standing closer

    def test_a_pour_onto_a_spot_beside_the_cup_is_a_checked_miss(self):
        from kit import contact as C
        plan = compile_plan(self._omr(), load_timing(ROOT / "episodes/off-my-rocks"), solve_cameras=False)
        c = [c for c in plan.contacts if c["kind"] == "over_pt"][0]
        tm = (c["t0"] + c["t1"]) / 2
        self.assertLessEqual(C.measure(plan, c, tm), C.TOL)
        cup = plan.stage.props["cup"]
        spout = plan.stage.props["teapot"].point("spout", tm)
        self.assertGreater(C.miss_over(cup, spout, tm), 0.05)       # and it really is not over the cup

    def test_a_walk_that_faces_a_point_faces_it_from_where_it_ends(self):
        sp = {"title": "t", "fps": 24, "narrator": None, "voices": {}, "lines": [], "beats": [], "setups": [], "music": [],
              "cast": {"kai": {"preset": "boy_kai"}}, "props": {},
              "scenes": [{"id": "s", "set": "backyard_day", "cast": {"kai": {"at": [-3.0, -2.0], "yaw": 0}},
                          "shots": [{"id": "a", "dur": 4.0, "cam": {"size": "ws", "on": "kai"},
                                     "act": [{"who": "kai", "t": 0.0, "do": "walk", "to": [0.5, -1.0], "direct": True, "face": "tee.top"}]}]}]}
        plan = compile_plan(sp, None, solve_cameras=False)
        b = plan.stage.performers["kai"].base(3.9)
        fwd = (math.sin(b["yaw"]), -math.cos(b["yaw"]))
        to_tee = (0.0 - b["root"][0], 0.0 - b["root"][1])
        n = math.hypot(*to_tee)
        self.assertGreater((fwd[0] * to_tee[0] + fwd[1] * to_tee[1]) / n, 0.99)

    def test_repair_reads_prop_errors_and_the_solvers_hint(self):
        from kit import repair
        self.assertEqual(repair._actor("pull: ada's hand must stay on lever's grip; it misses by 0.3 m: move ada 0.2 m forward (to about [0.1, -1.0])"), "ada")
        self.assertEqual(repair._actor("prop lever inside brand.torso"), "brand")
        self.assertEqual(repair._actor("ada's hand is 0.32 m off soup's grip (out of reach)"), "ada")
        self.assertEqual(repair._actor("stir: spoon.bowl must be inside pot; it misses by 0.04 m: move mom 0.19 m forward (to about [0.75, 1.59])"), "mom")
        self.assertEqual(repair._hint_point(["x: move mom 0.19 m forward and 0.15 m to the left (to about [0.75, 1.59])"], "mom"), [0.75, 1.59])
        self.assertIsNone(repair._other("prop lever inside brand.torso"))

    def test_containers_and_tools_say_how_they_are_used(self):
        from kit import library as lib
        for mid in ("soup_pot", "bowl", "mug", "teacup", "bucket"):
            ins = lib.model(mid)["inside"]
            self.assertTrue(ins and 0 < ins["bottom"] < ins["rim"], mid)
            self.assertLess(ins["r"], lib.model(mid)["size"][0] / 2, mid)
            if ins["fill"] is not None:
                self.assertTrue(ins["bottom"] < ins["fill"] < ins["rim"], mid)
        for mid in ("wooden_spoon", "ladle"):
            m = lib.model(mid)
            lo, hi = m["handle"]
            self.assertTrue(m["bbox"][0][2] <= lo < hi < max(p[2] for p in m["points"].values()), mid)
        for mid in ("kettle", "teapot", "milk_bottle", "watering_can"):
            self.assertIn("spout", lib.model(mid)["points"], mid)
        bat = lib.model("baseball_bat")
        self.assertEqual(bat["hold"], "tool")
        self.assertIn("sweet", bat["points"])
        self.assertTrue(bat["handle"][1] < bat["points"]["sweet"][2])
        self.assertEqual(len(lib.model("training_dummy")["collide"]), 4)
        self.assertTrue(lib.model("batting_tee")["solid"])


class Validation(unittest.TestCase):
    """Roadmap Phase 1: animals' paws, props at rest, continuity across cuts (the lab fixtures
    in tests/lab/ carry the injected faults; tests/test_studio.py runs them)."""

    @staticmethod
    def _lab(name):
        return compile_plan(json.loads((ROOT / "tests/lab" / f"{name}.json").read_text()), None)

    def test_gait_keeps_a_down_paw_still_on_the_ground(self):
        from kit.creature import _gait_offset
        duty, reach = 0.5, 0.2
        # on the ground the paw goes back as far as the body goes forward, at an even rate
        xs = [_gait_offset(u / 100 * duty, duty, reach) for u in range(101)]
        steps = [b - a for a, b in zip(xs, xs[1:])]
        self.assertAlmostEqual(max(steps), min(steps), places=9)
        self.assertAlmostEqual(xs[-1] - xs[0], reach, places=9)
        # and the cycle closes: back at the front where the next stance starts
        self.assertAlmostEqual(_gait_offset(0.999999, duty, reach), _gait_offset(0.0, duty, reach), places=4)

    def test_cat_paws_hold_at_every_speed(self):
        from kit.creature import paws
        for speed in (0.4, 1.5, 4.5):
            sp = json.loads((ROOT / "tests/lab/cat.json").read_text())
            sh = sp["scenes"][0]["shots"][0]
            sh["act"] = [{"who": "cat", "t": 0.3, "do": "move", "to": [3.0, 0.0], "speed": speed}]
            plan = compile_plan(sp, None)
            tr = plan.stage.props["cat"]
            prev = None
            for f in range(int(plan.duration * 24)):
                t = f / 24
                P, down = paws(tr, t), tr.creature.stance(t)
                if prev:
                    for n in P:
                        if down[n] and prev[1][n]:
                            self.assertLess(math.hypot(P[n][0] - prev[0][n][0], P[n][1] - prev[0][n][1]), qc.PAW_SLIDE, (speed, t, n))
                prev = (P, down)

    def test_a_paw_that_skates_is_caught(self):
        # mutation: legs that sweep further than the body travels make every down paw skate
        from unittest import mock
        from kit import creature
        real = creature._gait_offset
        with mock.patch.object(creature, "_gait_offset", lambda ph, duty, reach: real(ph, duty, 1.6 * reach)):
            plan = self._lab("cat")
            rep = qc.run(plan, window=(0.0, 3.0), shot_checks=False)
        self.assertTrue(any(i["rule"] == "creature.feet" and "slides" in i["msg"] for i in rep.merged()))

    def test_a_hand_over_is_not_a_prop_at_rest(self):
        # give: between two people's hands for a moment, not resting in the air
        e = ROOT / "episodes/soup-test"
        plan = compile_plan(json.loads((e / "screenplay.json").read_text()), load_timing(e), solve_cameras=False)
        passes = [st for _, _, st in plan.stage.props["pot"].segs if st.get("pass")]
        self.assertTrue(passes)
        self.assertFalse([ts for ts, st in qc._rests(plan.stage.props["pot"], plan) if st.get("pass")])

    def test_paving_is_flush_with_the_floor(self):
        # a sidewalk 10 cm up hid every foot and paw on it (found by creature.feet)
        for sid in ("school_gate", "town_street", "town_crossing", "granny_house"):
            s = sets.load(sid)
            for e in s.elements:
                if e.get("solid") or not any(w in e["name"] for w in ("sidewalk", "walk", "corner")) or ".kerb" in e["name"]:
                    continue
                b = element_obb(e)
                if b is not None and b.aabb()[1][2] > 0.01 and b.aabb()[0][2] < 0.01:
                    self.assertLessEqual(b.aabb()[1][2], qc.GROUND_COVER, f"{sid}: {e['name']}")

    def test_a_hold_ends_on_the_cut(self):
        # a prop held at the end of one scene and placed fresh in the next: the old hold does not
        # blend out across the cut (an arm sweeping through the body in the new scene's first frames)
        plan = self._lab("continuity_hold")
        t0 = plan.shots[1]["t0"]
        hero = plan.stage.performers["hero"]
        holds = [g for g in hero.gestures if g[2] == "handle" and g[0] < t0]
        self.assertTrue(holds and all(g[1] < t0 and g[3].get("blend_out") == 0.0 for g in holds))


class ShotIntent(unittest.TestCase):
    """Roadmap Phase 2: a shot says what it is for; the camera, attention checks and density notes follow."""

    @staticmethod
    def _lab(name):
        return json.loads((ROOT / "tests/lab" / f"{name}.json").read_text())

    def test_intent_fills_only_what_the_camera_leaves_out(self):
        from kit import intent
        sp = self._lab("attention_ok")
        sh = sp["scenes"][0]["shots"][0]
        sh.pop("cam")
        sh["intent"] = {"purpose": "react", "attention": "hero", "feel": "intimate"}
        plan = compile_plan(json.loads(json.dumps(sp)), None)
        cam = plan.shots[0]["cam"]
        self.assertEqual(cam["size"], "cu")                 # react is an mcu; intimate steps one closer
        self.assertEqual(cam["on"], "hero")
        self.assertIn(cam["move"], ("push", "drift"))
        self.assertEqual(intent.measure(plan, plan.shots[0])["on_target"], True)
        sh["cam"] = {"size": "ws", "height": "high"}
        plan = compile_plan(json.loads(json.dumps(sp)), None)
        cam = plan.shots[0]["cam"]
        self.assertEqual((cam["size"], cam["height"], cam["on"]), ("ws", "high", "hero"))   # what is written wins

    def test_a_thing_gets_an_insert_seen_from_the_audience_side(self):
        sp = self._lab("attention_ok")
        sc = sp["scenes"][0]
        sc["shots"].append({"id": "sh2", "dur": 1.5, "show": "The parked car behind him.",
                            "intent": {"purpose": "insert", "attention": "car"}, "act": [{"who": "hero", "t": 0.1, "look": "car"}]})
        plan = compile_plan(sp, None)
        a, b = plan.shots
        self.assertEqual(b["cam"]["size"], "insert")
        self.assertEqual(b["cam"]["at"], "car")
        from kit.camera import at
        car = plan.stage.props["car"].xf(b["t0"])[1]
        prev = at(a["camera"], a["t1"])[0]
        now = at(b["camera"], b["t0"])[0]
        # the insert camera stands on the same side of the car as the shot before it
        self.assertGreater((prev[0] - car[0]) * (now[0] - car[0]) + (prev[1] - car[1]) * (now[1] - car[1]), 0.0)

    def test_unknown_intent_words_fail_by_name(self):
        from kit.layout import CompileError
        sp = self._lab("attention_ok")
        sp["scenes"][0]["shots"][0]["intent"] = {"purpose": "wander", "attention": "hero"}
        with self.assertRaisesRegex(CompileError, "purpose 'wander'"):
            compile_plan(sp, None)

    def test_decoy_competes_and_the_parked_twin_does_not(self):
        from kit import intent
        bad = compile_plan(self._lab("attention_decoy"), None)
        ok = compile_plan(self._lab("attention_ok"), None)
        m = intent.measure(bad, bad.shots[0])
        self.assertEqual([c["id"] for c in m["competes"]], ["car"])
        self.assertTrue(intent.measure(ok, ok.shots[0])["on_target"])
        # naming the car as company excuses it
        sp = self._lab("attention_decoy")
        sp["scenes"][0]["shots"][0]["intent"]["with"] = ["car"]
        plan = compile_plan(sp, None)
        self.assertTrue(intent.measure(plan, plan.shots[0])["on_target"])

    def test_negative_space_or_a_hold_excuses_density_notes(self):
        from kit import direction
        shot = {"spec": {"id": "x"}, "camera": {"size": "ws"}}
        dens = dict(bare=0.9, n_things=1, layers={"fg": [], "mid": ["a"], "bg": []})
        flags, exc = direction.judge_density(shot, dens)
        self.assertEqual(len(flags), 2)
        self.assertEqual(exc, [])
        for spec in ({"intent": {"purpose": "react", "attention": "a", "space": "negative"}},
                     {"intent": {"purpose": "isolate", "attention": "a"}}, {"hold": "the silence is the point"}):
            flags, exc = direction.judge_density(dict(shot, spec=spec), dens)
            self.assertEqual(flags, [])
            self.assertEqual(len(exc), 2)

    def test_story_gate_counts_sizes_from_intent(self):
        from kit.intent import size_for, of
        self.assertEqual(size_for(of({"intent": {"purpose": "isolate", "attention": "a", "feel": "lonely"}})), "ews")
        self.assertEqual(size_for(of({"intent": "insert", "cam": {"at": "cup"}})), "insert")

    def test_the_last_delivery_lands_attention_and_compiles_from_intent_alone(self):
        from kit import intent
        e = ROOT / "episodes/the-last-delivery"
        sp = json.loads((e / "screenplay.json").read_text())
        plan = compile_plan(json.loads(json.dumps(sp)), load_timing(e))
        summ = intent.film_summary(plan)
        self.assertEqual(summ["shots"], len(plan.shots))
        self.assertGreaterEqual(summ["share"], 0.95, [m["shot"] for m in summ["per_shot"] if not m["on_target"]])
        # the same film with every "cam" and "frame" removed: intent alone gives cameras that solve clean
        for sc in sp["scenes"]:
            for sh in sc["shots"]:
                sh.pop("cam", None)
                sh.pop("frame", None)
        plan = compile_plan(sp, load_timing(e))
        good = [sh["id"] for sh in plan.shots
                if not [r for r in sh["camera"]["report"] if not r.startswith("camera adjusted")] and intent.measure(plan, sh)["on_target"]]
        self.assertGreaterEqual(len(good) / len(plan.shots), 0.9, sorted(set(s["id"] for s in plan.shots) - set(good)))


class Attitude(unittest.TestCase):
    """Roadmap Phase 3: body attitude, layer masks, intensity/tempo, secondary motion."""

    @staticmethod
    def _lab(name):
        return json.loads((ROOT / "tests/lab" / f"{name}.json").read_text())

    def test_walk_styles_are_attitude_presets_with_their_old_numbers(self):
        from kit import attitude
        from kit.acting import walk_style, WALK_STYLES
        self.assertEqual(walk_style("tired")["stride"], 0.78)
        self.assertEqual(walk_style("sprint")["arm_fwd"], -0.3)
        for m in attitude.MOODS:
            self.assertIn(m, WALK_STYLES)          # every mood walks its own way
        with self.assertRaisesRegex(ValueError, "unknown walk style"):
            walk_style("moonwalk")

    def test_a_mood_sinks_in_over_its_settle_time(self):
        from kit import attitude
        tl = [(1.0, "grief")]
        self.assertEqual(attitude.blend(tl, 0.5)["head"], 0.0)
        mid = attitude.blend(tl, 1.0 + attitude.posture("grief")["settle"] / 2)["head"]
        self.assertTrue(0.0 < mid < attitude.posture("grief")["head"])
        self.assertAlmostEqual(attitude.blend(tl, 5.0)["head"], attitude.posture("grief")["head"])
        self.assertEqual(attitude.posture({"base": "joy", "head": 0.3})["head"], 0.3)

    def test_core_moods_read_with_the_face_hidden(self):
        import studio
        feats, pairs = studio.mood_legibility()
        self.assertEqual(set(feats), set(__import__("kit.attitude", fromlist=["CORE"]).CORE))
        self.assertGreaterEqual(pairs[0][0], studio.MOOD_DISTINCT, pairs[:3])

    def test_a_walk_in_a_mood_walks_like_it(self):
        sp = self._lab("walk")
        sp["scenes"][0]["shots"][0]["act"][0]["mood"] = "grief"
        sad = compile_plan(json.loads(json.dumps(sp)), None).stage.performers["hero"]
        sp["scenes"][0]["shots"][0]["act"][0]["mood"] = "joy"
        glad = compile_plan(sp, None).stage.performers["hero"]
        w = lambda p: next(s for s in p.segments if s.kind == "walk")     # noqa: E731
        self.assertGreater(w(sad).t1 - w(sad).t0, w(glad).t1 - w(glad).t0)   # grief walks slower
        self.assertGreater(sad.pose(1.5)["neck"][0], glad.pose(1.5)["neck"][0])   # and hangs its head

    def test_masks_keep_a_clip_off_the_parts_it_is_not_given(self):
        from kit.acting import layer_mask
        self.assertEqual(layer_mask("upper"), frozenset(("spine", "arm_r", "arm_l", "head", "face")))
        with self.assertRaises(ValueError):
            layer_mask("tail")
        sp = self._lab("walk")
        acts = sp["scenes"][0]["shots"][0]["act"]
        acts.append({"who": "hero", "t": 0.2, "do": "cheer", "dur": 1.6, "mask": "arm_r"})
        p = compile_plan(json.loads(json.dumps(sp)), None).stage.performers["hero"]
        acts[-1].pop("mask")
        q = compile_plan(sp, None).stage.performers["hero"]
        t = 0.9
        self.assertAlmostEqual(p.pose(t)["arm_l"][0], p.pose(t, gestures=False)["arm_l"][0], places=6)  # left arm keeps swinging
        self.assertNotAlmostEqual(q.pose(t)["arm_l"][0], q.pose(t, gestures=False)["arm_l"][0], places=2)
        self.assertLess(p.pose(t)["arm_r"][0], -1.5)                                                     # right arm up

    def test_a_whole_body_clip_on_the_move_plays_on_the_upper_body(self):
        sp = self._lab("walk")
        sp["scenes"][0]["shots"][0]["act"].append({"who": "hero", "t": 0.6, "do": "jump", "dur": 1.0})
        plan = compile_plan(sp, None)
        rep = qc.run(plan)
        self.assertFalse([i for i in rep.merged() if i["rule"] == "feet.slide"])

    def test_intensity_and_tempo(self):
        sp = self._lab("walk")
        sh = sp["scenes"][0]["shots"][0]
        sh["act"] = [{"who": "hero", "t": 0.2, "do": "cheer", "dur": 1.6}]
        full = compile_plan(json.loads(json.dumps(sp)), None).stage.performers["hero"]
        sh["act"][0]["intensity"] = 0.5
        half = compile_plan(json.loads(json.dumps(sp)), None).stage.performers["hero"]
        from kit.rig import limb_dir
        ang = lambda a, b: math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(limb_dir(a), limb_dir(b))))))   # noqa: E731
        rest = full.pose(1.0, gestures=False)["arm_r"]
        self.assertAlmostEqual(ang(rest, half.pose(1.0)["arm_r"]), 0.5 * ang(rest, full.pose(1.0)["arm_r"]), delta=0.12)
        sh["act"][0].pop("intensity")
        sh["act"][0]["tempo"] = 2.0
        fast = compile_plan(sp, None).stage.performers["hero"]
        # at twice the tempo the clip is where the normal one is twice as late
        self.assertAlmostEqual(fast.pose(0.2 + 0.3)["arm_r"][0], full.pose(0.2 + 0.6)["arm_r"][0], delta=0.15)

    def test_arms_overlap_a_stop_and_settle(self):
        sp = self._lab("walk")
        sp["scenes"][0]["shots"][0]["dur"] = 6.0
        sp["scenes"][0]["shots"][0]["act"][0]["to"] = [-1.0, 0.0]
        plan = compile_plan(sp, None)
        p = plan.stage.performers["hero"]
        stop = next(s for s in p.segments if s.kind == "walk").t1
        after = [p._secondary(stop + k / 24) for k in range(36)]
        swing = [s[0] for s in after if s]
        self.assertLess(min(swing), -0.08)          # forward (negative) as the body stops
        self.assertTrue(after[-1] is None or abs(after[-1][0]) < 0.02)   # and settled within 1.5 s
        p.secondary = False
        self.assertIsNone(p._secondary(stop + 0.1) if p.secondary else None)

    def test_a_hanging_lantern_swings_and_a_basket_parcel_rocks_on_the_brakes(self):
        from kit import handling as H
        plan = compile_plan(self._lab("carry_swing"), None)
        p = plan.stage.performers["hero"]
        a = [H._holder_swing(p, k / 24) for k in range(120)]
        self.assertGreater(max(abs(x) for x in a), 0.08)
        self.assertEqual([i for i in qc.run(plan).errors if not i["rule"].startswith("film.")], [])
        e = ROOT / "episodes/the-last-delivery"
        plan = compile_plan(json.loads((e / "screenplay.json").read_text()), load_timing(e), solve_cameras=False)
        sh = next(s for s in plan.shots if s["id"] == "sh06")
        rock = max(abs(H._follow_through(plan.stage.props["bike"], sh["t0"] + k / 24)[0]) for k in range(int((sh["t1"] - sh["t0"]) * 24)))
        self.assertGreater(rock, 0.01)

    def test_the_last_delivery_lead_carries_four_moods(self):
        sp = json.loads((ROOT / "episodes/the-last-delivery/screenplay.json").read_text())
        moods = {a["mood"] for sc in sp["scenes"] for sh in sc["shots"] for a in sh.get("act", []) if a.get("who") == "sam" and "mood" in a}
        self.assertGreaterEqual(len(moods), 4, moods)

    def test_acting_grid_sample_composes(self):
        import studio
        cells = [(l, g, m) for l in studio.GRID_LOCOMOTION for g in studio.GRID_GESTURES for m in studio.GRID_MOODS][::7]
        bad = []
        for l, g, m in cells:
            mm, _ = studio.measure(studio.grid_fixture(l, g, m), None, blocking=False, skip=studio.FILM_RULES)
            if mm["qc"]["errors"]:
                bad.append(f"{l}/{g}/{m}: {mm['qc']['error_rules']}")
        self.assertLessEqual(len(bad), len(cells) * 0.05, bad)


class SemanticLibrary(unittest.TestCase):
    """Roadmap Phase 4: licence, style, placement and affordances on every model."""

    def test_every_model_validates_and_procedural_ones_are_our_own(self):
        from kit import library as L
        bad = [p for m in L.models().values() for p in L.validate_model(m)]
        self.assertEqual(bad, [])
        for mid, m in L.models().items():
            if m.get("builder") != "imported":
                self.assertEqual((m["license"]["source"], m["license"]["spdx"]), ("own", "own"), mid)

    def test_a_model_without_a_licence_or_with_an_unknown_one_is_refused(self):
        from kit import library as L
        m = dict(L.model("trash_can"))
        m.pop("license")
        self.assertIn("no license", L.validate_model(m)[0])
        m["license"] = {"source": "a pack", "spdx": "CC0-1.0", "author": "x", "url": None}
        self.assertTrue(any("url" in p for p in L.validate_model(m)))
        m["license"] = {"source": "a pack", "spdx": "WTFPL-9", "author": "x", "url": "https://example.org"}
        self.assertTrue(any("spdx" in p for p in L.validate_model(m)))

    def test_queries_return_the_right_sets(self):
        from kit import library as L
        self.assertEqual(L.query(affords="sit", zone="sidewalk", style="blocky"), ["park_bench"])
        seats = L.query(affords="sit")
        for mid in ("armchair", "sofa", "wooden_chair", "stool", "park_bench"):
            self.assertIn(mid, seats)
        self.assertNotIn("bed", seats)
        self.assertIn("bed", L.query(affords="lie"))
        self.assertEqual(L.query(affords="ride"), ["bicycle", "rowboat"])
        self.assertTrue(set(L.query(on="worn")) >= {"chef_hat", "cape", "scarf"})
        self.assertTrue(all(L.model(m)["placement"]["outdoor"] for m in L.query(zone="sidewalk")))
        put = L.query(affords="put_on")
        self.assertTrue(all(L.model(m)["surface"] is not None for m in put) and "dining_table" in put)

    def test_affordances_carry_the_old_anchors(self):
        from kit import library as L
        bench = L.model("park_bench")
        self.assertEqual([s["at"] for s in L.affordance(bench, "sit")], [list(s[:3]) for s in bench["seats"]])
        self.assertEqual(L.affordance(L.model("mug"), "hold")["grip"], L.model("mug")["grip"])
        self.assertEqual(L.affordance(L.model("dining_table"), "put_on")["z"], L.model("dining_table")["surface"])

    def test_semantic_fields_do_not_move_the_film(self):
        """The metadata is for dressers and queries: The Last Delivery's plan is identical with or without it."""
        from kit import library as L
        e = ROOT / "episodes/the-last-delivery"
        sp = json.loads((e / "screenplay.json").read_text())
        with_meta = compile_plan(json.loads(json.dumps(sp)), load_timing(e)).digest(step=8)
        saved = L._CACHE.get("models")
        try:
            L._CACHE["models"] = {k: {f: v for f, v in m.items() if f not in L.SEMANTIC_KEYS} for k, m in L.models().items()}
            without = compile_plan(json.loads(json.dumps(sp)), load_timing(e)).digest(step=8)
        finally:
            L._CACHE["models"] = saved
        self.assertEqual(with_meta, without)


class Dressing(unittest.TestCase):
    """Roadmap Phase 5: zones + rules dress a set, keep the film's paths and sightlines clear, seeded."""

    @staticmethod
    def _lab(name):
        return json.loads((ROOT / "tests/lab" / f"{name}.json").read_text())

    def test_sets_declare_zones_of_known_kinds(self):
        from kit import library as L
        for sid in ("town_street", "town_park", "town_crossing", "granny_house", "house_kitchen"):
            s = sets.load(sid)
            self.assertTrue(s.zones, sid)
            self.assertTrue(all(z["kind"] in L.ZONES for z in s.zones.values()))
        with self.assertRaises(ValueError):
            sets.load("town_park").zone("x", "moon", (0, 0, 1, 1))

    def test_dressing_follows_the_library_rules(self):
        from kit import library as L, dressing
        plan = compile_plan(self._lab("dress_busy"), None)
        s = plan.sets["town_street"]
        items = plan.dressed["town_street"]["items"]
        self.assertGreater(len(items), 10)
        kinds = {z["kind"] for z in s.zones.values()}
        ox, oy, _ = s.offset
        for it in items:
            m = L.model(it["model"])
            self.assertTrue(m["placement"]["outdoor"] and m["placement"]["on"] == "floor", it)
            self.assertTrue(set(m["placement"]["zones"]) & kinds, it)
            e = next(e for e in s.elements if e["name"] == it["name"])
            x, y = e["origin"][:2]
            self.assertFalse(any(k[0] <= x <= k[2] and k[1] <= y <= k[3] for k in s.keep_clear), it)   # off the road
            for mk in s.marks.values():
                self.assertGreater(math.dist((x, y), mk[:2]), dressing.MARK_CLEAR - 0.01, it)
        # nothing dressed where anyone walks, nothing between a camera and its target
        for name, box in dressing._items(plan, s):
            for p in plan.stage.performers.values():
                for f in range(0, int(plan.duration * 24), 3):
                    b = p.base(f / 24)
                    if b and b.get("where") == "town_street":
                        self.assertFalse(abs(b["root"][0] - box.centre[0]) < box.half[0] and abs(b["root"][1] - box.centre[1]) < box.half[1])
        self.assertEqual(sum(len(dressing.sightline_hits(plan, sh)) for sh in plan.shots), 0)

    def test_same_seed_same_set_other_seed_other_set(self):
        a = compile_plan(self._lab("dress_busy"), None).digest(step=6)
        b = compile_plan(self._lab("dress_busy"), None).digest(step=6)
        sp = self._lab("dress_busy")
        sp["dress"]["town_street"]["seed"] = 9
        c = compile_plan(sp, None).digest(step=6)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_a_quiet_room_asked_for_sparse_stays_sparse(self):
        plan = compile_plan(self._lab("dress_sparse"), None)
        items = plan.dressed["house_kitchen"]["items"]
        self.assertLessEqual(len(items), 2)
        self.assertFalse([d for d in plan.dressing if d.get("auto")])
        sp = self._lab("dress_sparse")
        sp["dress"]["house_kitchen"]["density"] = "busy"
        self.assertGreaterEqual(len(compile_plan(sp, None).dressed["house_kitchen"]["items"]), len(items))
        self.assertEqual([i for i in qc.run(plan).errors if not i["rule"].startswith("film.")], [])

    def test_background_life_keeps_out_of_the_leads_way(self):
        plan = compile_plan(self._lab("dress_busy"), None)
        extras = [c for c in plan.stage.performers if c.startswith("life_")]
        self.assertTrue(extras)
        self.assertTrue(any(s.kind == "walk" for c in extras for s in plan.stage.performers[c].segments))
        errs = [i for i in qc.run(plan).errors if not i["rule"].startswith("film.")]
        self.assertEqual(errs, [])
        sp = self._lab("dress_busy")
        sp["dress"]["town_street"].pop("life")
        self.assertEqual([c for c in compile_plan(sp, None).stage.performers if c.startswith("life_")], [])   # off by default

    def test_face_and_axis_rules_skip_background_extras(self):
        """An extra strolling behind a bin, or crossing behind the lead between cuts, is not a
        story problem: prop.face and cut.axis only speak about people the audience follows."""
        plan = compile_plan(json.loads((ROOT / "episodes/hill-street/screenplay.json").read_text()), load_timing(ROOT / "episodes/hill-street"))
        extras = qc._extras(plan)
        self.assertTrue(extras and all(c.startswith("life_") for c in extras))
        for i in qc.run(plan).issues:
            if i["rule"] in ("prop.face", "cut.axis"):
                self.assertFalse(any(c in i["msg"] for c in extras), i)

    def test_the_last_delivery_dressed_by_zones(self):
        """TLD with its hand-placed dressing replaced by zone dressing (seed 1): no unexcused empty or
        flat frame, a foreground in at least 60% of the shots whose intent allows one, no layout error,
        nothing hiding an attention target."""
        import studio
        from kit import direction, intent, dressing
        e = ROOT / "episodes/the-last-delivery"
        sp = json.loads((e / "screenplay.json").read_text())
        sp["dress"] = {k: {"density": "normal", "seed": 1} for k in ("town_street", "town_park", "town_crossing", "granny_house")}
        m, plan = studio.measure(sp, load_timing(e))
        self.assertEqual(m["qc"]["errors"], 0, m["qc"]["error_rules"])
        self.assertEqual(m["blocking"]["flagged"], 0, m["blocking"]["flagged_shots"])
        elig = [sh for sh in plan.shots if sh["camera"]["size"] not in direction.NO_DENSITY and not intent.excuses(sh["spec"])]
        fg = [sh for sh in elig if m["blocking"]["per_shot"][sh["id"]]["fg"]]
        self.assertGreaterEqual(len(fg) / len(elig), 0.6)
        self.assertEqual(sum(len(dressing.sightline_hits(plan, sh)) for sh in plan.shots), 0)
        self.assertEqual(m["effort"]["hand_placed"], 0)


class Choreography(unittest.TestCase):
    """Roadmap Phase 6: named cues on one timeline per scene, knocks, throws and catches, reactions."""

    TLD = ROOT / "episodes/the-last-delivery"

    def _tld(self, delay=0.0):
        sp = json.loads((self.TLD / "screenplay.json").read_text())
        for sc in sp["scenes"]:
            for sh in sc["shots"]:
                for a in sh.get("act", []):
                    if a.get("cue") == "skid" and delay:
                        a["t"] = a.get("t", 0.0) + delay
        return compile_plan(sp, load_timing(self.TLD))

    @staticmethod
    def _sequence(plan):
        cu = {c["name"]: c["t"] for c in plan.cues.cues}
        sh = {x["id"]: x for x in plan.shots}["sh06"]
        return dict(brake=cu["skid.brake"], launch=cu["parcel"],
                    dust=[f["t"] for f in plan.fx if f["kind"] == "dust_puff" and f.get("at") == "bike.wheel_r"],
                    thump=[e[0] for e in plan.prop_events if e[2].get("prop") == "parcel" and e[1] == "thump"],
                    shake=[sh["t0"] + s["at"] for s in sh["cam"]["shake"]])

    def test_delaying_the_brake_moves_the_whole_sequence(self):
        """TLD: brake -> launch -> dust -> thump -> shake hang off one cue, so 0.3 s later on the
        brake moves every one of them by exactly 0.3 s."""
        a, b = self._sequence(self._tld()), self._sequence(self._tld(0.3))
        self.assertAlmostEqual(b["brake"] - a["brake"], 0.3, places=6)
        for k in ("launch", "dust", "thump", "shake"):
            av, bv = (a[k], b[k]) if isinstance(a[k], list) else ([a[k]], [b[k]])
            self.assertEqual(len(av), len(bv), k)
            self.assertTrue(av, k)
            for x, y in zip(av, bv):
                self.assertAlmostEqual(y - x, 0.3, places=6, msg=k)

    def test_the_tld_sequence_has_no_absolute_times(self):
        sp = json.loads((self.TLD / "screenplay.json").read_text())
        shots = {sh["id"]: sh for sc in sp["scenes"] for sh in sc["shots"]}
        for sid in ("sh06", "sh07", "sh08"):
            for a in shots[sid].get("act", []):
                if a.get("cue") == "skid":
                    continue
                self.assertTrue(isinstance(a.get("t"), str) and a["t"].startswith("@"), (sid, a))
        for s in shots["sh06"]["cam"]["shake"]:
            self.assertTrue(str(s["at"]).startswith("@"))

    def _chase(self):
        return compile_plan(json.loads((ROOT / "tests/lab/chase.json").read_text()), None)

    def test_a_throw_is_caught_on_its_cue(self):
        plan = self._chase()
        cu = {c["name"]: c["t"] for c in plan.cues.cues}
        (c,) = plan.catches
        self.assertEqual((c["who"], c["catcher"]), ("kid", "dad"))
        self.assertAlmostEqual(cu["toss.release"], c["t_release"], places=6)
        self.assertAlmostEqual(cu["toss.catch"], c["t"], places=6)
        ball = plan.stage.props["ball"]
        self.assertEqual(ball.state_at(c["t"] + 0.2)["who"], "dad")
        # the ball rides in the thrower's fist through the wind-up and never jumps a frame
        prev = None
        for f in range(int(0.2 * 24), int(c["t"] * 24) + 6):
            o = ball.xf(f / 24)[1]
            if prev is not None:
                self.assertLess(math.dist(o, prev), 0.45, f)
            prev = o
        # the dad's smile is timed from the catch
        dad = plan.stage.performers["dad"]
        self.assertTrue(any(abs(t - c["t"]) < 1e-6 and e == "happy" for (t, e) in dad.faces), dad.faces)

    def test_a_knocked_prop_is_still_until_the_body_reaches_it_then_clears_the_body(self):
        plan = self._chase()
        (k,) = plan.knocks
        bucket = plan.stage.props["bucket"]
        o_before = bucket.xf(k["t"] - 0.1)[1]
        self.assertLess(math.dist(o_before, bucket.xf(0.0)[1]), 1e-6)
        self.assertGreater(math.dist(bucket.xf(k["t"] + 0.3)[1], o_before), 0.2)
        cu = {c["name"]: c["t"] for c in plan.cues.cues}
        self.assertAlmostEqual(cu["crash"], k["t"], places=6)          # a knock's cue is the hit, not when it was asked
        self.assertAlmostEqual(cu["crash.land"], k["t_land"], places=6)
        errs = [i for i in qc.run(plan).errors if i["rule"] == "prop.collision" and "bucket" in i["msg"]]
        self.assertEqual(errs, [])

    def test_reactions_are_sized_by_distance_and_force(self):
        from kit import choreo
        self.assertEqual(choreo.choose_reaction(0.5, 6.0)[0], "stumble")
        self.assertEqual(choreo.choose_reaction(0.5, 6.0, posture="sit")[0], "flinch")
        self.assertEqual(choreo.choose_reaction(6.0, 1.0)[0], "look")
        near, far = choreo.choose_reaction(1.0, 3.0), choreo.choose_reaction(4.0, 3.0)
        self.assertGreaterEqual(near[1], far[1])
        plan = self._chase()
        (r,) = plan.reactions
        self.assertEqual(r["who"], "oldman")
        self.assertGreater(r["t"], r["cue_t"])                         # a beat after the crash, never before
        self.assertLess(r["t"] - r["cue_t"], 0.3)
        self.assertGreater(choreo.shake_amp(6.0), choreo.shake_amp(2.0))

    def test_an_unknown_or_late_cue_is_a_clear_error(self):
        sp = json.loads((ROOT / "tests/lab/chase.json").read_text())
        sp["scenes"][0]["shots"][0]["act"][1]["t"] = "@nope"
        with self.assertRaises(ValueError) as cm:
            compile_plan(sp, None)
        self.assertIn("nope", str(cm.exception))



class ProbeFindings(unittest.TestCase):
    """Roadmap Phase 7: engine limits the probe films found (hill-street), each fixed in the kit."""

    HS = ROOT / "episodes/hill-street"

    @classmethod
    def setUpClass(cls):
        cls.plan = compile_plan(json.loads((cls.HS / "screenplay.json").read_text()), load_timing(cls.HS))

    def _qc(self, t0, t1):
        return qc.run(self.plan, step=1, window=(t0, t1), shot_checks=False).merged()

    def test_dressing_keeps_clear_of_a_body_standing_still(self):
        """A dressed bench once stood where Mr. Grimes's arm hangs: the dresser now tests body parts,
        not only where the feet are."""
        from kit import dressing
        from kit.geom import overlap_depth
        from kit.rig import part_boxes
        s = self.plan.sets["town_street"]
        g = self.plan.stage.performers["grimes"]
        for f in range(0, int(12.5 * 24), 6):
            po = g.pose(f / 24)
            parts = list(part_boxes(g.body, po["mats"]).values())
            for name, box in dressing._items(self.plan, s):
                self.assertFalse(any(overlap_depth(pb, box) > 0.0 for pb in parts), (name, f))
        self.assertTrue(any("stands there" in d.get("why", "") for d in self.plan.dressed["town_street"].get("removed", [])))

    def test_a_rolling_ball_turns_about_its_middle_and_its_box_stays_upright(self):
        sp = {"title": "t", "fps": 24, "narrator": None, "voices": {}, "lines": [], "beats": [], "setups": [], "music": [],
              "cast": {"kai": {"preset": "boy_kai"}}, "props": {"ball": {"model": "ball"}},
              "scenes": [{"id": "s", "set": "backyard_day", "cast": {"kai": {"at": [-2.0, -2.0], "yaw": 90}},
                          "props": {"ball": {"at": [0.0, 0.0]}},
                          "shots": [{"id": "a", "dur": 2.0, "cam": {"size": "ws", "on": "kai"},
                                     "act": [{"who": "ball", "t": 0.0, "do": "move", "to": [3.0, 0.0], "dur": 1.5,
                                              "ease": "none", "spin": 1400}]}]}]}
        plan = compile_plan(sp, None, solve_cameras=False)
        ball = plan.stage.props["ball"]
        z0 = ball.obb(0.0, 0.0).centre[2]
        for f in range(0, 48):
            b = ball.obb(f / 24, 0.0)
            self.assertAlmostEqual(b.centre[2], z0, places=6)
            self.assertGreater(min(c[2] for c in b.corners()), -0.01, f)
        self.assertEqual([i for i in qc.run(plan, step=1, shot_checks=False).errors if i["rule"] == "prop.sink"], [])

    def test_a_sprint_across_a_cut_in_one_set_is_not_a_pop(self):
        """sh06 -> sh07 are one run in the park: the arm's next step is read across the cut."""
        pops = [m for m in self._qc(18.8, 20.0) if m["rule"] == "motion.pop" and m["severity"] == "error"]
        self.assertEqual(pops, [])

    def test_a_sprinting_knock_moves_the_prop_before_the_arm_arrives(self):
        k = next(k for k in self.plan.knocks if k["prop"] == "bin")
        errs = [m for m in self._qc(k["t"] - 0.2, k["t"] + 2.0) if m["rule"] == "prop.collision" and "bin" in m["msg"]]
        self.assertEqual(errs, [])


    def test_a_tracking_camera_never_passes_through_a_wall(self):
        """second-plate sh10: a tracking cu crossed a wall corner for one frame (a black frame)
        between the solver's 7 samples. The solver checks every key; QC catches the lens inside."""
        sp = ROOT / "episodes/second-plate"
        plan = compile_plan(json.loads((sp / "screenplay.json").read_text()), load_timing(sp))
        sh = next(s for s in plan.shots if s["id"] == "sh10")
        inside = [m for m in qc.run(plan, step=1, window=(sh["t0"], sh["t1"]), shot_checks=False).merged()
                  if m["rule"] == "camera.inside"]
        self.assertEqual(inside, [])
        wall = next(e for e in plan.sets[sh["set"]].elements if e["name"] == "wall_back.0")
        from kit.geom import element_obb
        c = element_obb(wall, plan.sets[sh["set"]].offset).centre
        sh["camera"]["frames"] = [(sh["t0"], c, (c[0], c[1] - 1.0, c[2]), 35), (sh["t1"], c, (c[0], c[1] - 1.0, c[2]), 35)]
        sh["camera"]["move"] = "static"
        inside = [m for m in qc.run(plan, step=2, window=(sh["t0"], sh["t1"]), shot_checks=False).merged()
                  if m["rule"] == "camera.inside"]
        self.assertTrue(inside)


class TimeReversal(unittest.TestCase):
    """Selective time reversal ("do": "rewind", kit/choreo.Clock): the world plays backwards, then
    re-runs its own past; the presser starts again where he stood; a thing outside time never moves back."""

    @classmethod
    def setUpClass(cls):
        cls.plan = compile_plan(json.loads((ROOT / "tests/lab/rewind.json").read_text()))
        cls.rw = cls.plan.rewinds[0]

    def test_clock_reverses_then_replays_and_composes(self):
        from kit.choreo import Clock
        c = Clock()
        c.rewind(10.0, 2.0, 4.0, mode="replay")
        self.assertAlmostEqual(c(9.0), 9.0)
        self.assertAlmostEqual(c(10.0), 10.0)
        self.assertAlmostEqual(c(11.0), 7.0)        # halfway back: 6 s taken back over 2 s
        self.assertAlmostEqual(c(12.0), 4.0)        # the world re-runs from where it was
        self.assertAlmostEqual(c(13.5), 5.5)
        self.assertEqual(c.display_times(5.5), [5.5, 13.5])
        c.rewind(14.0, 1.0, 11.0, mode="replay")    # a second rewind reverses what the first put on screen
        self.assertAlmostEqual(c(14.0), 6.0)
        self.assertAlmostEqual(c(15.0), c(11.0))
        f = Clock()
        f.rewind(10.0, 2.0, 4.0, mode="free")
        self.assertAlmostEqual(f(12.5), 12.5)       # the one who remembers runs on in film time
        f.close(11.0)
        self.assertAlmostEqual(f(11.5), 11.5)

    def test_everyone_is_back_where_they_were_and_the_figure_is_not(self):
        P, R, rw = self.plan.stage.performers, self.plan.stage.props, self.rw
        t0, t1, s0 = rw["t0"], rw["t1"], rw["s0"]
        for who in ("kid", "passer"):
            a, b = P[who].pose(s0)["root"], P[who].pose(t1 + 1e-3)["root"]
            self.assertLess(math.dist(a[:2], b[:2]), 0.05, who)
        self.assertLess(math.dist(R["car"].xf(s0)[1], R["car"].xf(t1 + 1e-3)[1]), 0.05)
        # halfway through the window things are where they were halfway back in time
        mid = (t0 + t1) / 2
        self.assertLess(math.dist(P["passer"].pose(mid)["root"], P["passer"].pose((t0 + s0) / 2)["root"]), 0.05)
        # the figure keeps its own time: it never goes back to where it stood earlier
        f = P["figure"]
        self.assertFalse(f.clock)
        self.assertLess(f.pose(t1)["root"][0], f.pose(s0)["root"][0] - 1.0)
        # the world replays (the passer walks the same walk again), the kid is free and stands still here
        self.assertLess(math.dist(P["passer"].pose(t1 + 2.0)["root"], P["passer"].pose(s0 + 2.0)["root"]), 0.05)
        self.assertIn("kid", rw["free"])
        self.assertIn("cup", rw["free"])            # what he holds goes with him

    def test_qc_does_not_call_the_reversal_a_snap_or_a_slide(self):
        rep = qc.run(self.plan, step=1, window=(self.rw["t0"] - 0.5, self.rw["t1"] + 0.5), shot_checks=False).merged()
        bad = [m for m in rep if m["rule"] in ("motion.pop", "feet.slide") and m["severity"] == "error"]
        self.assertEqual(bad, [])

    def test_a_rewind_undoes_a_costume_change_and_runs_clockwork_backwards(self):
        sp = json.loads((ROOT / "tests/lab/rewind.json").read_text())
        sp["cast"]["kid"]["look"] = {"outfits": {"default": {"top": {"style": "hoodie", "color": "#2F6FB5"}},
                                                 "stained": {"top": {"style": "hoodie", "color": "#6E5A44"}}}}
        sp["props"]["watch"] = {"model": "pocket_watch"}
        sp["scenes"][0]["props"]["watch"] = {"held_by": "kid", "hands": "l"}
        sp["scenes"][0]["shots"][0]["act"].append({"who": "kid", "t": 3.0, "do": "wear", "outfit": "stained"})
        plan = compile_plan(sp)
        kid, w, rw = plan.stage.performers["kid"], plan.stage.props["watch"], plan.rewinds[0]
        self.assertEqual(kid.outfit_at(4.0), "stained")
        self.assertEqual(kid.outfit_at(rw["t1"] + 0.5), "default")       # the stain is undone
        a0 = w.spin_angle("hand_min", rw["t0"] - 0.1)
        a1 = w.spin_angle("hand_min", (rw["t0"] + rw["t1"]) / 2)
        self.assertGreater(w.spin_angle("hand_min", rw["t0"] - 0.1), w.spin_angle("hand_min", rw["t0"] - 1.0))
        self.assertLess(a1, a0)             # clockwork turns in world time: a rewind turns it back

    def test_place_makes_a_figure_vanish_and_appear_without_a_pop(self):
        sp = json.loads((ROOT / "tests/lab/rewind.json").read_text())
        sp["scenes"][0]["shots"][0]["act"] += [{"who": "figure", "t": 4.0, "do": "place", "off": True}]
        sp["scenes"][0]["shots"][1]["act"] = [a for a in sp["scenes"][0]["shots"][1]["act"] if a["who"] != "figure"]
        sp["scenes"][0]["shots"][1]["act"].append({"who": "figure", "t": 2.5, "do": "place", "at": [0.0, 4.6], "yaw": 180})
        plan = compile_plan(sp)
        f = plan.stage.performers["figure"]
        self.assertIsNone(f.pose(4.5)["where"])
        self.assertLess(math.dist(f.pose(8.0)["root"][:2], plan.sets["town_street"].world((0.0, 4.6))), 0.05)
        rep = qc.run(plan, step=1, window=(3.5, 8.5), shot_checks=False).merged()
        self.assertEqual([m for m in rep if m["rule"] == "motion.pop" and m["severity"] == "error"], [])

    def test_directing_a_replaying_extra_is_an_error(self):
        from kit.layout import CompileError
        sp = json.loads((ROOT / "tests/lab/rewind.json").read_text())
        sp["scenes"][0]["shots"][1]["act"].append({"who": "passer", "t": "@rw.end+0.5", "do": "walk", "to": [0.0, 1.5]})
        with self.assertRaises(CompileError) as e:
            compile_plan(sp)
        self.assertIn("free", str(e.exception))
        sp["scenes"][0]["shots"][1]["act"][0]["free"] = ["passer"]
        compile_plan(sp)

if __name__ == "__main__":
    unittest.main(verbosity=2)
