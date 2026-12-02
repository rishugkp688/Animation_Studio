"""What a screenplay can use, read from the engine itself (never a second copy).

    python3 scripts/studio.py catalog [sets|actions|expressions|faces|camera|sound|looks|voices] [--json]
    python3 scripts/studio.py schema          # JSON Schema of screenplay.json, enums from this catalog

Sources: the set library (`sets.py`), the motion vocabulary (`acting.py`, `story.py`), the
camera tables (`camera.py`), and, read from source because those modules need Blender or
the audio tools to import, music moods and ambiences (`sound.py`) and hair and outfit
styles (`blender_build.py`). Parameters for each action are listed as they are used in
the finished films, so every example is known to work.
"""

import ast
import json
from pathlib import Path

KIT = Path(__file__).resolve().parent
ROOT = KIT.parents[1]


def _compares(path, func, var):
    """String constants compared with `var` (== or in) inside `func` of a module, by AST."""
    tree = ast.parse((KIT / path).read_text())
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func:
            for c in ast.walk(node):
                if isinstance(c, ast.Compare) and isinstance(c.left, ast.Name) and c.left.id == var:
                    for comp in c.comparators:
                        for k in ast.walk(comp):
                            if isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value not in out:
                                out.append(k.value)
    return out


def _dict_keys(path, name):
    tree = ast.parse((KIT / path).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets) and isinstance(node.value, ast.Dict):
            return [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
    return []


def films():
    out = {}
    for p in sorted((ROOT / "episodes").glob("*/screenplay.json")):
        try:
            out[p.parent.name] = json.loads(p.read_text())
        except ValueError:
            pass
    return out


def sets_catalog():
    from . import sets as setlib
    out = {}
    for sid in setlib.LIBRARY:
        s = setlib.load(sid)
        out[sid] = dict(title=s.title, kind=getattr(s, "kind", None), times=sorted(getattr(s, "times", {}) or {}),
                        default_time=getattr(s, "default_time", None), bounds=[round(v, 2) for v in s.bounds],
                        marks={k: [round(v[0], 2), round(v[1], 2), round(v[2])] for k, v in s.marks.items()},
                        seats={k: [round(v["x"], 2), round(v["y"], 2)] for k, v in s.seats.items()},
                        points=sorted(s.points))
    return out


def actions_catalog():
    from .story import MOVES
    from .acting import GESTURES, WALK_STYLES
    from .vfx import MARKS
    special = {"look": "turn eyes/head to a target", "face": "turn the body to a target", "expr": "change expression",
               "badge": "set the text/number over a head", "fx": "visual effect (a library effect id: steam, fire, sparks...)",
               "sfx": "sound effect", "release": "end a hug",
               "pick_up": "take a prop resting in the set (prop, spot, hands)", "put_down": "set a held prop on a surface (prop, on, let_go)",
               "give": "hand a held prop to another actor (prop, to, spot)", "hold": "move a held prop to a spot (prop, spot, dur, tilt)",
               "drink": "held cup's rim to the mouth (solved, contact-checked)", "eat": "held food to the mouth (solved, contact-checked)",
               "pour": "tip a held jug/kettle; with into: the spout over that container (solved, contact-checked)",
               "show": "raise a held prop overhead", "read": "hold a book/letter up to read", "offer": "hold a prop out at arm's length",
               "call": "hold a phone to the ear", "hug_prop": "hug a held prop to the chest",
               "pull": "pull a hinged prop (a lever_arm) about its hinge, the hand staying on its grip (prop, angle, direction: toward/away/front/back; contact-checked)",
               "stir": "stir a pot with the tool in one hand (prop = the pot; solved from the spoon's bowl, contact-checked)",
               "strike": "hit a target on one exact frame (with: a held tool or fist; target: a prop, prop point or performer; "
                         "swing: side/over/under/thrust); the target reacts on that frame (solved, contact- and sync-checked)",
               "mount": "get on a parked bicycle prop (prop); walks to its left side first if needed",
               "stroll": "background life: walk back and forth through `between` (points or marks) for `dur` s, pausing and glancing about (speed, pause)",
               "ride": "ride the bicycle to a point or mark (to, via, dur or speed, ease: both/in/out/none to chain across cuts, bell, skid)",
               "dismount": "get off the bicycle; it stays parked where it stopped (to: where to stand)",
               "move": "a prop moves by itself, \"who\" is the prop (to, dur, yaw, ease, arc, hop, spin, onto: ride on another prop, sfx); "
                       "an animal walks, trots or gallops on its own legs by its speed (dur or speed; no hop)",
               "stop": "a moving prop stops where it is (\"who\" is the prop)",
               "lie": "an animal prop (the cat) lies down where it is (\"who\" is the prop; also sit, stand, crouch, groom, look)",
               "groom": "an animal prop sits and licks a raised paw (\"who\" is the prop; dur)",
               "throw": "throw a prop held in the right hand (prop, to: a catcher, who catches it in their hands, or a point "
                        "where it lands; speed, arc, spin, dur); the prop rides in the fist, leaves it on the release frame "
                        "(cues: release, catch or land; sync-checked)",
               "knock": "a person: the door-knock clip. A prop (\"who\" is the prop, by: the person or prop that runs into "
                        "it): still until the first frame the body reaches it, then topples, slides or bounces off to the "
                        "side it was struck on, never back through the body (as, power, dir, within; cues: impact, land)",
               "react": "answer a cue or a near miss (to: \"@cue\" or a moving person/prop): look, flinch, startle, stumble "
                        "or cower, chosen by distance and force and posture (as to choose, dur). Or put \"react\": [names] | "
                        "\"all\" on any action and the others answer its strongest moment",
               "rewind": "selective time reversal (kit/choreo.Clock): everything on stage in the set plays the last `span` s "
                         "(default 10) backwards over `dur` s of screen (default 1.6; effects, the town's sound and the score too), "
                         "then the world re-runs its own past; the presser and anyone in `free` start again where they stood and take "
                         "new actions; `except`: beings outside time, never reversed (cues: start, end)",
               "place": "appear at a point (at, yaw, or a mark) between two frames, or vanish (\"off\": true); for moves the camera does not see",
               "wear": "change into another outfit from the cast's look (outfit); a rewind undoes it",
               "(cues)": "any action may say \"cue\": \"name\" (then @name, @name.start/end/arrive/brake/contact/release/"
                         "land/impact/catch/bounce) or {\"name\": \"moment\"}; any \"t\", a camera shake's \"at\" "
                         "(\"amp\": \"auto\" sizes it by force) or a move's sfx_at may be \"@name+0.2\". Same scene only"}
    params = {}
    for slug, sp in films().items():
        for sc in sp.get("scenes", []):
            for sh in sc.get("shots", []):
                for a in sh.get("act", []):
                    d = params.setdefault(a.get("do", "(none: look/expr only)"), {})
                    for k, v in a.items():
                        if k in ("who", "do"):
                            continue
                        d.setdefault(k, v)
    verbs = {}
    for v in sorted(MOVES):
        verbs[v] = dict(kind="move")
    for v in sorted(GESTURES):
        g = GESTURES[v]
        verbs[v] = dict(kind="clip", what=g.doc) if getattr(g, "clip", False) else dict(kind="gesture")
    for v, what in special.items():
        verbs[v] = dict(kind="special", what=what)
    for v in verbs:
        verbs[v]["params_used_in_films"] = params.get(v, {})
    verbs["(none: look/expr only)"] = dict(kind="special", what="an act with no `do` just sets look/expr",
                                           params_used_in_films=params.get("(none: look/expr only)", {}))
    common = dict(who="actor id (or list)", t="seconds into the shot, '+0.3' after this actor's last act, 'line:ID', 'end:ID'",
                  dur="seconds", to="[x, y] in metres in the set, a mark, a seat, a set point or an actor",
                  style="walk/run style: " + ", ".join(WALK_STYLES) + " (cast \"walk_style\" sets a default)",
                  mark="a comic mark beside the head: " + ", ".join(MARKS),
                  expr="expression name, or a mix of face layers {base, eyes, brows, mouth, extra, pupil, size}", look="target: actor, 'actor.part', set point or [x, y, z]")
    return dict(common_params=common, verbs=verbs)


def camera_catalog():
    from . import camera
    moves = ["static", "push", "pull", "push_fast", "drift", "arc", "rise", "track", "orbit", "crane_down", "crane_up",
             "dolly_zoom", "whip"]
    return dict(sizes=list(camera.SIZE_STUDS) + ["two", "ots", "insert", "pov"], heights=list(camera.HEIGHTS), moves=moves,
                relative=["body", "face", "world"],
                side="degrees around the subject from the front of their face, + = toward their left; "
                     "for 'two', 0 = square-on to the pair on the side they face",
                other_params=["key (0-1: storyboard moment)", "lens (mm)", "dist_mul", "world_yaw", "lead", "arc", "fstop",
                              "orbit: arc (degrees swept, default 40)", "crane_down/crane_up: crane (metres above, default 2.6)",
                              "dolly_zoom: zoom (lens ratio, default 1.6)",
                              "whip: to (actor or point), whip_at (s into the shot), whip_dur (s, default 0.24)",
                              "pov: on = whose eyes, at = what they look at",
                              "insert yaw: degrees, or \"point\": in front of the side the prop point is on (a watch's dial, however it is held)",
                              "shake: seconds into the shot, or {at, amp, dur} or a list of them (an impact)",
                              "rack: {to: actor or point, at: s, dur: s} (focus pull from the subject)"])


def sound_catalog():
    return dict(music_moods=_dict_keys("sound.py", "STYLE"), ambiences=_compares("sound.py", "ambience", "kind"),
                sfx=_dict_keys("sound.py", "SFX"), effect_sounds=_dict_keys("sound.py", "FX_SOUNDS"))


def looks_catalog():
    return dict(hair=_compares("hair.py", "build", "style"), outfit_top=_compares("blender_build.py", "build_outfit", "style"),
                fields_used_in_films=sorted({k for sp in films().values() for c in sp.get("cast", {}).values() for k in c.get("look", {})}),
                cast_fields_used_in_films=sorted({k for sp in films().values() for c in sp.get("cast", {}).values() for k in c}))


def voices_catalog():
    used = {}
    for sp in films().values():
        for vid, v in sp.get("voices", {}).items():
            used.setdefault(v.get("engine"), set()).add(v.get("speaker"))
    return dict(engines={k: sorted(x for x in v if x) for k, v in used.items()},
                note="speakers listed are the ones used in finished films; other speakers of each engine may work but are unproven",
                params=["engine", "speaker", "seed", "speed", "pitch", "instruct (qwen3)"])


def library_catalog():
    """What the libraries hold (library/): models by category, motion clips, effects, cast presets."""
    from . import library as lib
    from .handling import SPOT_NAMES
    models = {}
    for mid, d in lib.models().items():
        models.setdefault(d["category"], {})[mid] = d["desc"] + (f" [hold: {d['hold']}]" if d.get("grip") else "") + \
            (" [wearable]" if d.get("attach") else "") + (" [solid]" if d.get("solid") else "")
    sem = dict(styles=list(lib.STYLES), placed_on=list(lib.PLACE_ON), zones=list(lib.ZONES), affordances=list(lib.AFFORDANCES),
               query="studio.py catalog library --affords sit --zone sidewalk --style blocky")
    return dict(models=models, semantics=sem, motions={k: v["desc"] for k, v in lib.motions().items()},
                effects={k: v["desc"] for k, v in lib.effects().items()},
                characters={k: v["desc"] for k, v in lib.characters().items()}, spots=SPOT_NAMES,
                note="a model's named points are set points 'name.point' once placed (place_model) and prop points 'prop.point' "
                     "when it is a prop; see library/README.md")


def expressions_catalog():
    from .acting import EXPRESSIONS
    return sorted(EXPRESSIONS)


def face_layers_catalog():
    """The layers a face mix can set: {"expr": {"base": "sad", "brows": "angry", "extra": "tears+blush"}}."""
    from .acting import FACE_LAYERS
    return dict(FACE_LAYERS, size="pupil size 0.4..1.6 (shock 0.7, tender 1.1)",
                note="extra takes one or two overlays joined with '+'")


def acting_catalog():
    """Body attitude and layering (kit/attitude.py, kit/acting.py)."""
    from . import attitude
    from .acting import MASKS
    return dict(moods=sorted(attitude.MOODS), walk_styles=sorted(attitude.STYLES), posture=list(attitude.POSTURE),
                gait=list(attitude.GAIT), masks=sorted(MASKS),
                fields=["mood (on an action or a cast member)", "mask", "intensity (0..1.5)", "tempo", "priority"],
                note="a walk with no style walks in the current mood; a whole-body clip played on the move plays on the upper body")


def dressing_catalog():
    """Zone dressing (kit/dressing.py): which sets declare zones, and the densities."""
    from . import sets, dressing
    zones = {}
    for sid in sets.LIBRARY:
        try:
            s = sets.load(sid)
        except Exception:
            continue
        if s.zones:
            zones[sid] = {k: v["kind"] for k, v in s.zones.items()}
    return dict(zones=zones, densities=list(dressing.DENSITY), life=["walkers", "sitters", "seed"],
            example={"town_street": {"density": "busy", "seed": 3, "life": {"walkers": 2}}})


def intent_catalog():
    """Shot intent (kit/intent.py): what a shot is for; the camera derives what "cam" leaves out."""
    from . import intent
    return dict(purposes={k: f"{v['size']}, {v['height']}, {v['move']}" for k, v in intent.PURPOSES.items()},
                feels={k: (f"size {'+' if v['step'] > 0 else ''}{v['step']} step, " if v["step"] else "") + f"handheld {v['handheld']}"
                       + (f", height {v['height']}" if v["height"] else "") for k, v in intent.FEELS.items()},
                spaces=list(intent.SPACES),
                fields=["purpose (required)", "attention: person, [people], prop, 'prop.point', set point or [x, y, z] "
                        "(first is primary; the rest may share the frame)", "feel", "space (negative excuses empty/flat/static notes)",
                        "with: things that may move in frame without competing", "why: a note for the review"],
                checks=["attention.lost", "attention.competes", "frame.lookroom", "frame.headroom"])


SECTIONS = dict(sets=sets_catalog, actions=actions_catalog, expressions=expressions_catalog, faces=face_layers_catalog, camera=camera_catalog,
                sound=sound_catalog, looks=looks_catalog, voices=voices_catalog, library=library_catalog, intent=intent_catalog,
                acting=acting_catalog, dressing=dressing_catalog)


def catalog(section=None):
    if section:
        return SECTIONS[section]()
    return {k: f() for k, f in SECTIONS.items()}


def schema():
    """JSON Schema for screenplay.json. Structure plus enums; the story gate checks the rest."""
    from .sets import WEATHER_KINDS
    c = catalog()
    from .acting import FACE_LAYERS as FACE
    act = dict(type="object", required=["who", "t"], properties=dict(
        who={"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
        t={"oneOf": [{"type": "number"}, {"type": "string"}]},
        do={"enum": [v for v in c["actions"]["verbs"] if not v.startswith("(")]},
        expr={"oneOf": [{"enum": c["expressions"]},
                        dict(type="object", properties=dict(base={"enum": c["expressions"]}, eyes={"enum": FACE["eyes"]},
                                                            brows={"enum": FACE["brows"]}, mouth={"enum": FACE["mouth"]},
                                                            pupil={"enum": FACE["pupil"]}, extra={"type": "string"},
                                                            size={"type": "number"}))]},
        dur={"type": "number"},
        # a whole-body clip's feet that stay on their spots this time (overrides the clip's own "plant")
        plant={"enum": ["rl", "r", "l", ""]},
        # body attitude from this time on (kit/attitude.py): a preset or {"base": preset, param: value}
        mood={"oneOf": [{"enum": __import__("kit.attitude", fromlist=["names"]).names()}, {"type": "object"}]},
        # a layer's mask, how far it goes, how fast it plays, which layer wins where they overlap
        mask={"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
        intensity={"type": "number"}, tempo={"type": "number"}, priority={"type": "number"}))
    cam_props = dict(
        size={"enum": c["camera"]["sizes"]}, height={"enum": c["camera"]["heights"]}, move={"enum": c["camera"]["moves"]},
        relative={"enum": c["camera"]["relative"]}, side={"type": "number"},
        on={"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]})
    # An insert frames a set point ("at": "cake") rather than an actor ("on").
    cam = {"oneOf": [dict(type="object", required=["size", "on"], properties=cam_props),
                     dict(type="object", required=["size", "at"], properties=dict(cam_props, size={"enum": ["insert"]},
                                                                                                      at={"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}]}))]}
    from .direction import PLACES
    models = sorted(__import__("kit.library", fromlist=["models"]).models())
    cheat = dict(type="object", required=["model"], properties=dict(model={"enum": models}, place={"enum": list(PLACES)},
                                                                     dist={"type": "number"}, yaw={"type": "number"}, scale={"type": "number"}))
    dress = dict(type="object", required=["model", "at"], properties=dict(model={"enum": models}, at={"type": "array", "items": {"type": "number"}},
                                                                           yaw={"type": "number"}, scale={"type": "number"}, z={"type": "number"}))
    from . import intent as _it
    att = {"oneOf": [{"type": "string"}, {"type": "array"}]}
    intent = {"oneOf": [{"enum": list(_it.PURPOSES)}, dict(type="object", required=["purpose"], properties=dict(
        purpose={"enum": list(_it.PURPOSES)}, attention=att, feel={"enum": list(_it.FEELS)}, space={"enum": list(_it.SPACES)},
        why={"type": "string"}, **{"with": {"type": "array", "items": {"type": "string"}}}))]}
    # a camera without a size is completed from the shot's intent
    cam = {"oneOf": cam["oneOf"] + [dict(type="object", properties=cam_props)]}
    shot = dict(type="object", required=["id"], properties=dict(
        id={"type": "string"}, beat={"type": "string"}, lines={"type": "array"}, cam=cam, intent=intent,
        frame={"type": "array", "items": cheat},
        act={"type": "array", "items": act}, hold={"type": "string", "minLength": 10}, dur={"type": "number"},
        show={"type": "string", "minLength": 10}))
    wlayer = dict(type="object", required=["kind"], properties=dict(kind={"enum": list(WEATHER_KINDS)}, amount={"type": "number"}))
    scene = dict(type="object", required=["id", "set", "shots"], properties=dict(
        id={"type": "string"}, set={"enum": list(c["sets"])}, time={"type": "string"}, cast={"type": "object"},
        # picks up a little later in the same place: people may have moved and put things down (QC continuity)
        later={"type": "string", "minLength": 10},
        props={"type": "object", "additionalProperties": {"oneOf": [{"type": "string"}, {"type": "null"}, dict(
            type="object", properties=dict(moved={"type": "string", "minLength": 10}))]}},
        weather={"oneOf": [{"enum": list(WEATHER_KINDS)}, wlayer, {"type": "array", "items": {"oneOf": [{"enum": list(WEATHER_KINDS)}, wlayer]}}]},
        shots={"type": "array", "items": shot, "minItems": 1}))
    line = dict(type="object", required=["id", "who", "text"], properties=dict(
        id={"type": "string"}, who={"type": "string"}, text={"type": "string"}, say={"type": "string"},
        kind={"enum": ["vo", "dialogue"]},
        not_shown={"type": "object", "additionalProperties": {"type": "string", "minLength": 10}}))
    voice = dict(type="object", required=["engine"], properties=dict(engine={"enum": list(c["voices"]["engines"])}))
    music = dict(type="object", required=["at", "mood"], properties=dict(at={"type": "string"}, mood={"enum": c["sound"]["music_moods"]}))
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Blocky Studio screenplay",
            "description": "Generated by `studio.py schema` from the engine. Structure and vocabulary only; "
                           "the story gate and layout gate check everything else.",
            "type": "object", "required": ["title", "cast", "voices", "lines", "scenes"],
            "properties": dict(title={"type": "string"}, narrator={"oneOf": [{"type": "string"}, {"type": "null"}]}, style={"type": "string"},
                               cast={"type": "object"}, voices={"type": "object", "additionalProperties": voice},
                               lines={"type": "array", "items": line}, beats={"type": "array"}, setups={"type": "array"},
                               music={"type": "array", "items": music}, scenes={"type": "array", "items": scene, "minItems": 1},
                               dress={"type": "object", "additionalProperties": {"oneOf": [{"type": "array", "items": dress}, dict(
                                   type="object", properties=dict(density={"enum": ["sparse", "normal", "busy"]}, seed={"type": "number"},
                                                                  zones={"type": "array", "items": {"type": "string"}},
                                                                  foreground={"enum": ["auto", "off"]}, items={"type": "array", "items": dress},
                                                                  keep={"type": "array"},
                                                                  life=dict(type="object", properties=dict(walkers={"type": "number"}, sitters={"type": "number"},
                                                                                                           seed={"type": "number"}))))]}},
                               props={"type": "object", "additionalProperties": dict(type="object", required=["model"], properties=dict(
                                   model={"enum": sorted(__import__("kit.library", fromlist=["models"]).models())}, scale={"type": "number"}))})}


_TYPES = dict(object=dict, array=list, string=str, number=(int, float), integer=int, boolean=bool, null=type(None))


def validate(inst, sch, path="$"):
    """Errors for the JSON Schema subset `schema()` uses: type, enum, required, properties,
    additionalProperties, items, minItems, minLength, oneOf. Returns a list of 'path: problem'."""
    errs = []
    if "oneOf" in sch:
        tries = [validate(inst, s, path) for s in sch["oneOf"]]
        if all(tries):
            # Report the closest form's own errors (they name the field and the valid values),
            # not just "matches none": that is what an operator can act on.
            same_type = [t for t, s in zip(tries, sch["oneOf"]) if not any("expected" in e for e in t)]
            errs += min(same_type or tries, key=len)
        return errs
    t = sch.get("type")
    if t and not (isinstance(inst, _TYPES[t]) and not (t == "number" and isinstance(inst, bool))):
        return [f"{path}: expected {t}, got {type(inst).__name__}"]
    if "enum" in sch and inst not in sch["enum"]:
        errs.append(f"{path}: {json.dumps(inst)} is not one of {', '.join(map(str, sch['enum']))}")
    if isinstance(inst, dict):
        errs += [f"{path}: missing '{k}'" for k in sch.get("required", []) if k not in inst]
        for k, v in inst.items():
            if k in sch.get("properties", {}):
                errs += validate(v, sch["properties"][k], f"{path}.{k}")
            elif isinstance(sch.get("additionalProperties"), dict):
                errs += validate(v, sch["additionalProperties"], f"{path}.{k}")
    if isinstance(inst, list):
        if len(inst) < sch.get("minItems", 0):
            errs.append(f"{path}: needs at least {sch['minItems']} items")
        if "items" in sch:
            for i, v in enumerate(inst):
                errs += validate(v, sch["items"], f"{path}[{i}]")
    if isinstance(inst, str) and len(inst) < sch.get("minLength", 0):
        errs.append(f"{path}: too short (at least {sch['minLength']} characters)")
    return errs
