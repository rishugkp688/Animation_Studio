# Blocky Studio — Roblox-style story shorts

We make short, original, emotional vertical films (50–100 s target, limit 105 s, set in `studio/quality-bar.json`; 1080x1920, 24 fps) in the
Roblox R6 style for Instagram Reels, on Linux with Blender's Python API. The creator uses
local Codex in VS Code on a GTX 1650 (4 GB). Everything runs locally; no stage calls a
language model, so re-rendering costs nothing.

## How to work: you are the whole studio

**Only operating the studio (making a film, not changing the engine)?** [OPERATOR.md](OPERATOR.md)
is the one page you need: the command loop, what each layout error means and what to change,
the screenplay quick reference, and how to review without vision.

New here? Read [Agent_Docs/04-agent-guide.md](Agent_Docs/04-agent-guide.md) first: it explains how the
engine works, the mistakes already made, and how to behave. [Agent_Docs/](Agent_Docs/README.md) also has the
full Blender, sound and production references, and [a plain-language tools guide](Agent_Docs/00-tools-guide.md).

Then read [the studio handbook](studio/departments/00-studio.md). It maps every role
(producer, writer, director, designers, layout, animator, voice, sound, editor, delivery)
to a handbook, a command and a gate. Work through the stages in order and do not skip a
gate. Wear one hat at a time and write the director's notes in `episodes/SLUG/notes.md`.

```sh
python3 scripts/studio.py new SLUG --title "Title"     # producer
python3 scripts/studio.py story SLUG                   # writer + story editor gate
python3 scripts/studio.py voice SLUG                   # casting and recording (offline TTS)
python3 scripts/studio.py board SLUG                   # storyboard sheet (Workbench, seconds)
python3 scripts/studio.py blocking SLUG                # director's floor plans per scene + empty/flat frame flags
python3 scripts/studio.py legibility SLUG              # lit still per shot under its "show" sentence (sound-off check)
python3 scripts/studio.py layout SLUG                  # layout + animation QC on every frame; writes reports/shots.txt
python3 scripts/studio.py repair SLUG [--apply|--undo]  # propose small mechanical fixes for layout errors
python3 scripts/studio.py review SLUG board --verdict approve|revise --saw "..."   # CHECKPOINT: look at the sheet
python3 scripts/studio.py render SLUG --preset preview # ~0.4–0.5 s/frame
python3 scripts/studio.py sound SLUG --preset preview  # ambience, foley, score, mix + listening gate
python3 scripts/studio.py deliver SLUG --preset preview
python3 scripts/studio.py review SLUG picture --preset preview --verdict ... --saw "..." --note CODE="..."  # CHECKPOINT
python3 scripts/studio.py make SLUG --preset final     # everything; stops at a failed gate or the board review
python3 scripts/studio.py status SLUG                  # what is stale and why, reviews, DONE
python3 scripts/studio.py retro SLUG                   # producer: measured half of the retrospective
python3 scripts/studio.py metrics SLUG                 # engine work: effort + blocking + QC numbers as JSON
python3 scripts/regress.py SLUG [--save]              # engine work: diff metrics against episodes/SLUG/baseline.json
python3 scripts/studio.py lab [NAME|all] [--stills]    # engine work: micro screenplays in tests/lab/, compiled + QC'd
```

The two review checkpoints are judgement, kept outside the engine: you look (storyboard;
movie at phone size and `frames.jpg`), then record what you saw. The engine only checks that
the review exists, approves, says enough and matches the current pictures. Hard pacing
defects block delivery; artistic notes (cutting rate, stillness, length) need a written
disposition in the picture review. A shot may freeze on purpose with `"hold": "why"`. See
[gates, reviews and retrospectives](Agent_Docs/05-gates-reviews-retros.md).

When asked for "a story", write a real one: follow the [story method](studio/departments/01-story.md)
(world rule in the first line, the hero as the exception, a person who seems wrong, a turn, a
reveal, a costly choice, a button line that echoes a plant). Three or more locations, 18 or
more shots a minute (about 15–30 shots), six or more expressions on the lead, dialogue used sparingly. Then read it as the
director against the critique checklist before building anything.

## The libraries (`library/`)

Recognisable things come from libraries made once and reused by every film, never from boxes
generated per film: 130 **models** (props, furniture, outdoor, vehicles, creatures, wearable
accessories; the cat is rigged and walks on its own legs), 44 **motion clips** (knock, cower, cheer, jump,
stumble, lie_down, fall_get_up...), 35 **effects** (steam, fire, sparks, confetti, magic, beams, fog banks,
comic marks, trails, speed lines) and 20 **cast presets**. Sets place
models (`kit/library.place_model`), scenes put props on surfaces, actors `pick_up`, `give`,
`put_down`, `drink`, `pour`... (`kit/handling.py`), and effects follow props or people.
`studio.py catalog library` lists everything; [library/README.md](library/README.md) explains
how to use them and how to add one item (build it, render it, look at it, then commit). If a film
needs something simple, build it on the fly in the set; if it must be recognisable, add it to the
library first. Every shot should say what a muted viewer must understand (`"show"`); check it with
`studio.py legibility SLUG`. Worked example: [episodes/soup-test](episodes/soup-test/notes.md).

## The engine (`scripts/kit/`)

One shared engine replaces per-episode builders. The screenplay (`episodes/SLUG/screenplay.json`)
is the single source of truth: cast and looks, voices, lines, beats, setups, music cues,
scenes, shots, actions and cameras. [Worked example: One Hug Left](episodes/one-hug-left/screenplay.json).

- `layout.py` compiles the screenplay into a timed, staged, camera-solved plan; `choreo.py` named
  cues shared by actors, props, camera, sound and effects; `direction.py` what is in each frame
  and where it stands (blocking, foreground cheats); `handling.py`/`contact.py` props in the hands
  and what each use must achieve, measured every frame; `library.py` the libraries without Blender.
- `intent.py` shot purpose and attention (camera defaults from intent, `attention.*` checks);
  `attitude.py` moods as posture + gait (walk styles live here); `dressing.py` zone + rule set
  dressing, keep-clear passes and background life (roadmap phases 2, 3, 5).
- `creature.py` four-legged animals (gait from speed, sit/lie/groom, looks, tail); `vfx.py` effects that
  follow from what happens (`"vfx": "auto"`: marks on faces, trails, landings, speed lines).
- `rig.py` true R6 proportions and forward kinematics; `acting.py` planted-foot walking (walk styles),
  sitting, gestures that aim at real targets, eyes-lead-head looks, blinks, lip-sync, idle life.
- `sets.py` the location library as data (geometry, marks, seats, lights, times of day);
  `sets_coast.py` the coastal village, `sets_town.py` the sunset town, `sets_library.py` sets
  dressed with library models; `props.py` set dressing (furniture, crowded shelves,
  practical lights, cottages, boats, rocks); `set_tour.py` renders establishing stills of a set.
- `camera.py` shot sizes for 9:16, angle search around blocked faces, wild-wall hiding.
- `qc.py` per-frame collision, foot, framing and continuity checks; `story.py` the story gate;
  `shotreport.py` a text description of every shot; `repair.py` bounded mechanical staging fixes;
  `catalog.py` the catalog and screenplay schema, read from the engine.
- `blender_build.py` builds characters, faces, sets, lights, cameras, counters and FX in Blender.
- `voice.py`/`align.py` offline TTS (Qwen3-TTS, Kokoro) with word timing; `sound.py` ambience,
  foley from animation events, procedural score, −14 LUFS master; `captions.py` word-timed captions.

Rules: fix problems in the screenplay or the kit, never in a saved `.blend`. Pure-Python
modules must not import `bpy`. Add a test to `tests/test_kit.py` for new kit behaviour and to
`tests/test_studio.py` for pipeline behaviour; run both. Every finished film joins `FILMS` in
`tests/test_kit.py`. Find fonts with `kit/fonts.py`, never a hard-coded path.
Run Blender scripts headless (`blender -b --factory-startup -P ...`). Use the
`.audio-tools/venv` Python for voice and sound, `.audio-tools/asr` for listening checks.

## What "done" means

All gates pass: story, voice intelligibility, zero layout errors, all frames rendered from the
current plan, every line understood through the mix, and delivery QC on the actual file
(H.264/AAC, 1080x1920, 24 fps, −14 LUFS, true peak ≤ −1 dBTP, decodes to the end, no hard pacing
failure). Both review checkpoints approve the current pictures (`status` prints `DONE` for the
final). Then fill `episodes/SLUG/retrospective.md` (was the film made without changing the
engine?), run `studio.py retro SLUG`, and add the film's row to `studio/generalization.md`.
## Development objective (creator, 2026-12-01)

Grow the studio into a **general-purpose automated animation production system**: strong
direction, full-body character acting, physical interactions and cinematic storytelling, so that
every new film is easier to direct, animate and produce well. The plan, phases and acceptance
criteria are in [Agent_Docs/08-engine-roadmap.md](Agent_Docs/08-engine-roadmap.md). In short:

- Solve the underlying limitations (direction by shot intent and attention, composable layered
  acting, full-body emotion, event-driven choreography, a semantic library with licences and
  placement rules, rule-based environment dressing, contact and continuity validation) rather
  than adding more clips, models, camera moves or effects. Extend existing modules first.
- Motion, density, camera movement and effects serve the narrative. Stillness, negative space and
  a locked camera are valid choices when the shot's intent says so; never force them into every shot.
- Stay art-style-agnostic (Roblox R6 is the current style, not an architectural constraint; respect
  the style seam, `Agent_Docs/06-style-seam.md`) and model-agnostic (no stage calls a language model).
- Measure every phase: isolated lab tests, The Last Delivery as the regression film, and new probe
  stories made without engine changes, so we improve the engine rather than overfit one film.

Still no new agents, model calls or render backends. Run `studio.py blocking SLUG` while staging: it
draws every scene from above and flags empty or flat frames (judge them against the shot's intent).
Report the movie path and the rebuild command. If something
could not be verified (for example, listening by ear), say so plainly. Posting to Instagram
needs the creator's explicit go-ahead.

## Repository

Only the studio lives here: `scripts/studio.py`, `scripts/kit/`, `scripts/video_audit.py`, `library/`,
`studio/`, `tests/`, and `episodes/` + `renders/` per film. The reference reels
are in `guides/` (videos git-ignored). `archive/legacy-films/` holds cuts of films made before
the studio, for comparison only; their builders were removed and must not be revived.
