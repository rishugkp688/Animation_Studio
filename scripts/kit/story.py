"""Story editor's gate: structural checks on a screenplay before production spends time on it.

This does not judge whether the story is moving; the Director and a critic do that with
studio/departments/01-story.md. It blocks the failure modes that made earlier films flat:
no hook, one location, no turn, no payoff, talking heads, unreadable captions.
"""

import fnmatch
import json
import re
from pathlib import Path

from .acting import GESTURES, face_spec, expr_name
from .handling import PROP_ACTIONS
from .sets import LIBRARY

QUALITY_BAR = Path(__file__).resolve().parents[2] / "studio/quality-bar.json"
PICTURE_WORDS = Path(__file__).resolve().parents[2] / "studio/picture-words.json"
MOVES = {"walk", "run", "approach", "turn", "sit", "stand", "crouch", "uncrouch", "stroll"}
RIDE_AND_PROP_VERBS = {"mount", "ride", "dismount", "move", "stop", "react", "rewind", "wear", "place"}   # react: kit/choreo.py
# what an animal (a rigged library model: the cat) does where it is (kit/creature.py)
CREATURE_VERBS = {"sit", "lie", "stand", "groom", "crouch"}


def words(text):
    return len(re.findall(r"[\w']+", text))


def load_bar(path=QUALITY_BAR):
    return json.loads(Path(path).read_text())


def lint(sp, timing=None, plan=None, bar=None, vocab=None):
    bar = bar or load_bar()
    errors, warns, facts = [], [], {}
    for k in ("title", "logline", "theme", "cast", "voices", "lines", "beats", "setups", "scenes"):
        if not sp.get(k):
            errors.append(f"missing '{k}'")
    if errors:
        return dict(errors=errors, warns=warns, facts=facts)

    shots = [sh for sc in sp["scenes"] for sh in sc["shots"]]
    ids = [sh["id"] for sh in shots]
    for sh in shots:
        if "hold" in sh and not (isinstance(sh["hold"], str) and len(sh["hold"].split()) >= 3):
            errors.append(f"{sh['id']}: 'hold' must say why the picture is held still (a sentence, not a flag)")
    if len(set(ids)) != len(ids):
        errors.append("shot ids must be unique")
    lines = {l["id"]: l for l in sp["lines"]}
    used = [e if isinstance(e, str) else e["id"] for sh in shots for e in sh.get("lines", [])]
    for lid in lines:
        if lid not in used:
            warns.append(f"line {lid} is never placed in a shot")
    for l in sp["lines"]:
        n = words(l["text"])
        if n > 14:
            errors.append(f"line {l['id']} has {n} words; split it (captions read in 1-3 word chunks, keep lines <= 14 words)")
        voice = l.get("voice", l["who"])
        if voice not in sp["voices"]:
            errors.append(f"line {l['id']}: no voice '{voice}'")

    # Locations and scenes
    sets = [sc["set"] for sc in sp["scenes"]]
    for s in sets:
        if s not in LIBRARY:
            errors.append(f"unknown set '{s}' (library: {sorted(LIBRARY)})")
    facts["locations"] = len(set(sets))
    if len(set(sets)) < 3:
        errors.append(f"only {len(set(sets))} location(s); a one-minute story needs at least 3 places to move through")
    facts["scenes"] = len(sp["scenes"])
    facts["shots"] = len(shots)

    # Beats and arc
    beats = sp["beats"]
    emo = [b.get("emotion", 0) for b in beats]
    facts["beats"] = len(beats)
    if len(beats) < 5:
        errors.append("fewer than 5 beats: a short needs hook, setup, turn, climax and button")
    if max(emo) - min(emo) < 4:
        errors.append("emotional range across beats is under 4 points: nothing changes for the audience")
    signs = [1 if e > 0 else -1 if e < 0 else 0 for e in emo]
    flips = sum(1 for a, b in zip(signs, signs[1:]) if a and b and a != b)
    if flips < 2:
        warns.append("the emotional line flips fewer than twice; consider a reversal before the climax")
    if beats[0]["id"] != "hook" and shots[0].get("beat") != "hook":
        errors.append("the first beat/shot must be the hook")
    beat_ids = {b["id"] for b in beats}
    for sh in shots:
        if sh.get("beat") and sh["beat"] not in beat_ids:
            errors.append(f"{sh['id']}: beat '{sh['beat']}' is not declared")

    # Setups and payoffs
    order = {sid: i for i, sid in enumerate(ids)}
    if len(sp["setups"]) < 2:
        errors.append("declare at least two setups with payoffs (plant and pay off)")
    for s in sp["setups"]:
        a, b = s.get("setup"), s.get("payoff")
        if a not in order or b not in order:
            errors.append(f"setup '{s.get('id')}' points at unknown shots")
        elif order[a] >= order[b]:
            errors.append(f"setup '{s['id']}' pays off before it is planted")

    # Shots: something happens, variety of sizes, cast acting
    sizes = set()
    lead = sp.get("narrator")
    lead_exprs = set()
    static = 0
    for sc in sp["scenes"]:
        for k, v in sc.get("start_expr", {}).items():
            if k == lead:
                lead_exprs.add(v)
        for sh in sc["shots"]:
            cam = sh.get("cam", {})
            size = cam.get("size")
            if size is None and sh.get("intent"):
                from .intent import of as intent_of, size_for
                try:
                    size = size_for(intent_of(sh))     # derived from what the shot is for
                except ValueError as e:
                    errors.append(str(e))
            if size is None:
                errors.append(f"{sh['id']}: camera needs a size (or the shot an \"intent\")")
            sizes.add(size)
            acts = sh.get("act", [])
            for a in acts:
                do = a.get("do")
                verbs = MOVES | set(GESTURES) | set(PROP_ACTIONS) | RIDE_AND_PROP_VERBS | CREATURE_VERBS | {"look", "face", "expr", "badge", "fx", "sfx", "release"}
                if do and do not in verbs:
                    errors.append(f"{sh['id']}: unknown action '{do}' (valid: {', '.join(sorted(verbs))})")
                if "expr" in a:
                    try:
                        face_spec(a["expr"])
                    except ValueError as e:
                        errors.append(f"{sh['id']}: {e}")
                if a.get("who") == lead and "expr" in a:
                    lead_exprs.add(expr_name(a["expr"]))
            moving = any(a.get("do") in MOVES | set(GESTURES) | set(PROP_ACTIONS) | RIDE_AND_PROP_VERBS | CREATURE_VERBS for a in acts)
            if not moving and cam.get("move", "drift") in ("static",):
                static += 1
            if not acts and not sh.get("lines"):
                errors.append(f"{sh['id']}: nothing happens (no action, no line)")
    facts["shot_sizes"] = sorted(x for x in sizes if x)
    facts["lead_expressions"] = sorted(lead_exprs)
    if len(sizes) < 4:
        errors.append(f"only {len(sizes)} shot sizes; use at least 4 (wide, medium, close, insert/over-shoulder)")
    if lead and len(lead_exprs) < 6:
        errors.append(f"the lead shows {len(lead_exprs)} expressions; give them at least 6 across the film")

    # Timing-dependent checks
    if plan is not None:
        dur = plan.duration
        facts["duration"] = round(dur, 2)
        per_min = len(shots) / dur * 60
        facts["shots_per_minute"] = round(per_min, 1)
        longest = max(s["t1"] - s["t0"] for s in plan.shots)
        facts["longest_shot"] = round(longest, 2)
        spoken = sum(words(l["text"]) for l in sp["lines"])
        facts["words_per_minute"] = round(spoken / dur * 60, 1)
        lo, hi = bar["duration_s"]["limit"]
        t_lo, t_hi = bar["duration_s"]["target"]
        if not lo <= dur <= hi:
            errors.append(f"duration {dur:.1f}s is outside {lo}-{hi} s")
        elif not t_lo <= dur <= t_hi:
            warns.append(f"duration {dur:.1f}s is outside the {t_lo}-{t_hi} s target; the picture review must justify it")
        sb = bar["story"]
        if per_min < sb["min_shots_per_minute"]:
            errors.append(f"{per_min:.1f} shots/min; reference reels cut {sb['min_shots_per_minute']}-40 times a minute")
        if longest > sb["max_longest_shot_s"]:
            warns.append(f"longest shot {longest:.1f}s; hold only if the moment earns it")
        if facts["words_per_minute"] > sb["max_words_per_minute"]:
            errors.append(f"{facts['words_per_minute']} words/min is too dense; leave room for the picture")
        first = plan.shots[0]
        first_line = min((l["t0"] for l in plan.lines), default=99)
        if first_line > sb["first_line_by_s"]:
            errors.append(f"no line starts in the first {sb['first_line_by_s']} s: the hook must speak or show the rule immediately")
        if first["t1"] - first["t0"] > sb["hook_seconds"]:
            warns.append(f"hook shot is longer than {sb['hook_seconds']} s")
        if facts["locations"] * 60 / dur < sb["min_scenes_per_minute"] and dur > 40:
            warns.append(f"fewer than {sb['min_scenes_per_minute']} locations per minute; consider another place to move the story")
        # The picture shows what the line says
        problems, waived = picture_check(sp, plan, vocab)
        errors += problems
        warns += waived
        facts["picture_waivers"] = len(waived)
    if timing:
        for lid, info in timing.get("lines", {}).items():
            if info.get("match", 1) < 0.8:
                warns.append(f"take {lid} may be mispronounced (ASR heard '{info.get('heard')}')")
    return dict(errors=errors, warns=warns, facts=facts)


# ===================================================================== picture words
def load_picture_words(path=PICTURE_WORDS):
    """{word: [need, ...]} from studio/picture-words.json (see its _doc)."""
    out = {}
    for e in json.loads(Path(path).read_text())["entries"]:
        for w in e["words"]:
            out[w.lower()] = e["need"]
    return out


def _names(name):
    """'stove.burner_fl' -> stove.burner_fl, stove; 'book0_' -> book0_, book; lowercased."""
    name = str(name).lower()
    base = name.split(".")[0]
    return {name, base, re.sub(r"[\d_\-]+$", "", base)} - {""}


def _scene_evidence(sp, sc, set_):
    ev = {f"set:{sc['set']}", f"time:{sc.get('time', set_.default_time if set_ else '')}"}
    w = sc.get("weather")
    for layer in (w if isinstance(w, list) else [w] if w else []):
        ev.add(f"weather:{layer if isinstance(layer, str) else layer.get('kind')}")
    for k in ("fog", "beam", "lights"):
        if sc.get(k):
            ev.add(f"scene:{k}")
    if sc.get("start_badge"):
        ev.add("badge")
    ev |= {f"expr:{e}" for e in sc.get("start_expr", {}).values()}
    if set_ is not None:
        for e in set_.elements:
            ev |= {f"thing:{n}" for n in _names(e["name"])}
            if e.get("model"):
                ev.add(f"model:{e['model']}")
        for n in list(set_.points) + list(set_.seats) + list(set_.marks):
            ev |= {f"thing:{x}" for x in _names(n)}
    for pid in sc.get("props", {}):
        ev |= {f"thing:{x}" for x in _names(pid)}
        pr = sp.get("props", {}).get(pid)
        if isinstance(pr, dict) and pr.get("model"):
            ev.add(f"model:{pr['model']}")
    for cid in sc.get("cast", {}):
        c = sp.get("cast", {}).get(cid, {})
        ev.add(f"cast:{cid.lower()}")
        if c.get("name"):
            ev.add(f"cast:{c['name'].lower()}")
        if c.get("preset"):
            ev.add(f"cast:{c['preset'].lower()}")
        ev |= {f"role:{w}" for w in re.findall(r"[a-z]+", str(c.get("role", "")).lower())}
    return ev


def _shot_evidence(sh):
    ev = set()
    cam = sh.get("cam", {})
    it = sh.get("intent") if isinstance(sh.get("intent"), dict) else {}
    for k, src in (("on", cam), ("at", cam), ("attention", it)):
        for v in (src.get(k) if isinstance(src.get(k), list) else [src.get(k)]):
            if isinstance(v, str):
                ev |= {f"cam:{x}" for x in _names(v)} | {f"thing:{x}" for x in _names(v)}
    for a in sh.get("act", []):
        do = a.get("do")
        if do:
            ev.add(f"do:{do}")
        if a.get("run") and do in ("walk", "approach"):
            ev.add("do:run")
        if do == "fx" and a.get("kind"):
            ev.add(f"fx:{a['kind']}")
        if do == "badge":
            ev.add("badge")
        if a.get("expr"):
            ev.add(f"expr:{expr_name(a['expr'])}")
    return ev


def _satisfied(need, ev):
    return any(all(any(fnmatch.fnmatchcase(e, part) for e in ev) for part in n.split("+")) for n in need)


def picture_check(sp, plan, vocab=None, head=0.5, tail=0.5):
    """Every word of a line that is in the picture vocabulary must be staged in the shots the
    line plays over (from `head` seconds before it to `tail` after): the place, a named object, the person, the
    action, the effect. Returns (errors, waiver notes). A line waives a word with
    "not_shown": {"word": "why"}; every waiver is printed so the director sees it."""
    vocab = load_picture_words() if vocab is None else vocab
    scenes = {sc["id"]: sc for sc in sp["scenes"]}
    specs = {sh["id"]: sh for sc in sp["scenes"] for sh in sc["shots"]}
    texts = {l["id"]: l for l in sp["lines"]}
    scene_ev = {}
    errors, waived = [], []
    for ln in plan.lines:
        spec = texts.get(ln["id"], {})
        notes = {k.lower(): v for k, v in spec.get("not_shown", {}).items()}
        shots = [s for s in plan.shots if s["t0"] < ln["t1"] + tail and s["t1"] > ln["t0"] - head]
        ev = set()
        for s in shots:
            if s["scene"] not in scene_ev:
                sc = scenes[s["scene"]]
                scene_ev[s["scene"]] = _scene_evidence(sp, sc, plan.sets.get(sc["set"]))
            ev |= scene_ev[s["scene"]] | _shot_evidence(specs.get(s["id"], {}))
        said = {re.sub(r"'s$|'$", "", w) for w in re.findall(r"[a-z]+(?:'[a-z]+)?", spec.get("text", ln["text"]).lower())}
        for word, why in notes.items():
            if word not in said:
                errors.append(f"line {ln['id']}: \"not_shown\" names '{word}', which the line does not say")
            elif not (isinstance(why, str) and len(why.split()) >= 3):
                errors.append(f"line {ln['id']}: \"not_shown\" for '{word}' must say why in a sentence")
            else:
                waived.append(f"picture: line {ln['id']} names '{word}' but does not show it on purpose: {why}")
        ids = ", ".join(s["id"] for s in shots)
        for word in sorted(w for w in said if w in vocab and w not in notes):
            if not _satisfied(vocab[word], ev):
                errors.append(f"picture: line {ln['id']} says '{word}' but its shots ({ids}) stage none of "
                              f"{', '.join(vocab[word][:6])}{' ...' if len(vocab[word]) > 6 else ''}; stage it, or waive it "
                              f"with \"not_shown\": {{\"{word}\": \"why\"}} on the line")
    return errors, waived
