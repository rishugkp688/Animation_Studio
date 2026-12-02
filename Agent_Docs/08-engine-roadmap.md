# Engine roadmap: from a Roblox shorts tool to a directed animation system

Creator's objective (2026-12-01): make **every subsequent film** easier to direct, animate and
produce at a higher quality. The Last Delivery is the regression film, not the goal. We solve the
limitations underneath the critique (rigid, empty, static) instead of adding more clips, models,
camera moves and effects.

Principles that every phase must respect:

- **Intent decides, not quotas.** Motion, density, camera movement and effects serve the shot's
  purpose and emotion. Stillness, an empty frame and a locked camera are legitimate choices when
  the screenplay says why. No check may demand VFX, movement or clutter in every shot.
- **Extend before adding.** A new module only where no existing one owns the concept (listed below).
- **Style-agnostic, model-agnostic.** New code is pure Python on the style seam
  ([06-style-seam.md](06-style-seam.md)): it speaks in `Body`, named points, part boxes and
  vocabulary, never in R6 joint angles; the R6 mapping lives in `acting.py`/`rig.py`. No stage
  calls a language model; any model operating the studio uses the same commands and docs
  ([07-model-independence.md](07-model-independence.md)).
- **Measured.** Each phase has acceptance criteria a script or test can decide, plus an isolated
  lab test and The Last Delivery regression. Judgement (does it *feel* better) stays in the two
  review checkpoints.

## 1. What exists today (inspected 2026-12-01)

| Capability asked for | What already exists | Gap |
| --- | --- | --- |
| Direction | `beats` with `purpose` + `emotion`; per-shot `show` sentence and `beat`; `camera.py` sizes, heights, 13 moves, angle search around blocked faces; `direction.py` cheats (`frame`), film dressing (`dress`), `frame_density` (9×16 ray grid, fg/mid/bg), `blocking_svg`; `legibility` stills; QC `cut.axis`, `cut.jump`, `film.variety`, `hook.motion` | No *shot purpose* or *attention target*: nothing checks that the eye lands where the story needs it. Density flags fire on every shot regardless of intent (6/25 flagged in TLD, some of them deliberate). No screen-direction-of-travel continuity. Camera move is hand-picked per shot, not derived from intent. |
| Composable animation | `Performer` layers already compose: base (walk/run/ride/sit/crouch, walk styles) → gestures and clips blended by weight with acted envelopes → gaze → face → lip-sync → idle (breath, sway, blinks, darts). Clips carry arm, leg, lift, body, lean, crouch, aim channels; held props keep their hands. | No body-part **masks**/priorities (a clip with arms replaces walk arm swing wholesale; no "upper body only"). No parameters for intensity/tempo on clips. No secondary motion (follow-through, overlap, settle) on body or carried props. |
| Choreography | Line-relative times (`line:`, `end:`, `+n`); `strike` lands on one exact frame (`sync.impact`); prop `move` with `onto`; `vfx: auto` and foley read animation events. | No **named events** shared across actors, props, camera, sound and VFX ("when the parcel lands → dust, thump, driver looks, camera shake"). Retiming one action does not move what depends on it. Reactions to impacts are hand-authored. |
| Semantic asset library | 130 models with `tags`, `category`, `hold`, `grip`, `points`, `seats`, `surface`, `collide`, `bbox`, `variants`; 44 clips, 35 effects, 20 cast presets; `library.find`. | No **licence/source** field anywhere. No style tag. No placement constraints (floor/wall/surface/hanging, clearance, indoor/outdoor, plausible neighbours). Interaction anchors exist but are named ad hoc (`points`, `grip`, `seats`), not as typed affordances a dresser or choreographer can query. No schema validation. |
| Environment dressing | Hand-built set functions (`sets*.py`, `props.py`: shelves, clutter, cottages, meadows); `dress` (absolute coordinates per film); per-shot `frame` cheats placed by fit; plant `sway`; `weather` layers; `stroll` extras. | Every populated object is placed by hand. No zone + rule dresser that fills a set plausibly while keeping paths, marks and sightlines clear. Background life is per-film authoring. |
| Full-body emotion | 60+ layered faces (eyes, brows, mouth, extras, pupils); walk styles (`tired`, `sprint`...); clips `sigh`, `cower`, `tremble`; gesture leans (`slump_lean`, `sob_lean`). | Emotion is carried mostly by the face. No persistent **body attitude** (posture, head carriage, arm tension, tempo, amplitude) that colours standing, walking, gestures and idle together. |
| Validation | `collision.actor/self/set`, `feet.slide/sink/hover`, `prop.collision/grip/contact/face`, prop-through-prop, `motion.pop`, `sync.impact`, `camera.solve`, `face.caption`; `repair`. | Feet are not checked during whole-body clips (`feet_planted` is forced off). Creatures (the cat) have no foot or collision QC. Resting props are not checked for floating/sinking. No cross-scene spatial continuity (the abandoned bike must stay where he left it). No held-prop continuity across scene boundaries beyond declaration. No screen-direction check. |

Baseline numbers (TLD, 2026-12-01): 25 shots, 1,356 frames, **0 errors, 7 warnings**
(1 `collision.self`, 5 `camera.solve`, 1 `cut.axis`); blocking: 5/25 shots with a foreground layer,
6 flagged empty/flat, 5/5 scenes with atmosphere, 8 auto effects. Tests: 207 pass (~7 min).

### New subsystems, and only these

1. `kit/intent.py`: shot intent and attention (purpose → defaults and checks). Uses
   `direction.py`, `camera.py`; replaces nothing.
2. `kit/attitude.py`: body attitude (emotion → abstract posture parameters). Pure, style-neutral;
   `acting.py` maps it onto R6.
3. `kit/choreo.py`: named events and their subscribers. Small; it resolves times for `layout.py`.
4. `kit/dressing.py`: zone + rule set dressing. Generalises `direction.dress_sets`.

Everything else (masks, secondary motion, library schema, validation) extends existing modules.

## 2. Test strategy

- **Motion lab** (`tests/lab/*.json`, run by `studio.py lab` and `tests/test_studio.py`): one-actor or two-actor micro
  screenplays (a few seconds, one set) that isolate one behaviour: walk+carry+wave, sad walk vs
  happy walk, catch-on-cue, sit while holding, cat trot, dress a zone. Compiled to a plan and
  measured by QC, no Blender. `studio.py lab NAME --stills` renders Workbench contact sheets for
  eyes when wanted.
- **Mutation tests**: each new check gets a fixture with an injected defect it must catch, and a
  clean twin it must pass.
- **TLD regression** (`tests/test_kit.py` FILMS + `scripts/regress.py the-last-delivery`): duration,
  shot count and story beats unchanged; 0 layout errors; warnings no worse than baseline except
  new codes, each listed in the phase's notes with its disposition; blocking numbers recorded per phase.
  All other films in FILMS keep 0 errors.
- **Probe stories** (generalisation, see §4): new micro-films written *after* each phase lands,
  made without changing the engine.
- **Authoring effort metric** (`studio.py metrics SLUG`): absolute coordinates per shot, absolute
  times per shot, hand-placed objects, number of fields per shot. Should fall phase over phase for
  the same quality; recorded in `studio/generalization.md`.

## 3. Phases

Each phase ends with: tests green, TLD regression recorded, docs updated (department handbook,
OPERATOR.md quick reference, `catalog`/`schema`), and one probe story made with no engine change.

### Phase 0: measurement harness (small)

- `studio.py metrics SLUG` (authoring effort + blocking + QC summary as JSON); `scripts/regress.py`
  that diffs it against a saved baseline (`episodes/SLUG/baseline.json`).
- `tests/lab/` scaffold and `studio.py lab`.
- **Accept:** TLD baseline file committed with the numbers above; `regress.py` exits non-zero on a
  new error or a lost shot; lab runs a trivial walk in < 5 s.
- **Status (2026-12-01): done.** `studio.py metrics` and `lab` (in `scripts/studio.py`),
  `scripts/regress.py`, `tests/lab/walk.json` (0 errors, 0 warnings, ~0.7 s),
  `episodes/the-last-delivery/baseline.json` (25 shots, 1,356 frames, 0 errors, 7 warnings:
  camera.solve 5, collision.self 1, cut.axis 1; blocking 5/25 fg, 6 flagged, 5/5 atmosphere,
  8 auto fx; effort 1.16 coordinates/shot, 1.8 absolute times/shot, 4 hand-placed objects,
  21.6 fields/shot). Tests: `Measurement` and `Regression` in `tests/test_studio.py`.
  A fixture can declare `"_expect": {"rules": [...]}` (a mutation test: the injected fault must
  be caught); without it, a fixture must pass with 0 errors. Film-level rules (`film.*`,
  `hook.*`) are skipped in the lab. `regress.py` fails on: a new error or more of an error
  rule, a lost/added/reordered shot, duration moved > 1 frame, beats changed, an existing
  warning rule getting more frequent; it reports (without failing) new warning rules and
  every blocking/effort change.

### Phase 1: validation first (it protects every later phase)

Extend `qc.py`, `creature.py`:
- Feet during whole-body clips: a clip declares which feet are planted per key (`plant` channel);
  QC checks slide/sink on those. `feet.slide` coverage, not new codes.
- Creature QC: paw plant/slide, body vs set and actors (`creature.feet`, `creature.collision`).
- Resting props: a prop at rest must touch a surface or the floor within tolerance (`prop.float`,
  `prop.sink`).
- Spatial continuity: a prop or person left in a set keeps its pose into the next scene in that set
  unless something moves it (`continuity.place`); a held prop at a scene cut must still be held
  (`continuity.hold`).
- Screen direction: travel direction on screen flips across a cut without a neutral shot
  (`cut.direction`, warning).
- **Accept:** each new check catches its injected-fault fixture and passes its twin; TLD and all
  FILMS: 0 errors (any real defect found is fixed in the screenplay and listed); lab: 10 whole-body
  clips run with no unreported foot slide > 2 cm.
- **Status (2026-12-01): done, with the open items below.**
  - *Clip feet.* Clips with whole-body channels (`leg_*`, `lift`, `body`, `crouch`) carry a
    `plant` channel (`library.clip_plant`, all 13 declared; a test requires it); an action may
    override it (`"plant": "l"`). `acting.Performer.pose` moves the body over the planted feet
    (a pin, so the declaration is true) and reports exactly those feet to QC, which checks them
    for `feet.slide`/`sink` as for walking. A crouching clip's free foot swings off the floor
    while the crouch changes (`CROUCH_STEP*`) instead of skating. Kneel/cower/pant/pull_lever
    used to slide both feet 3-10 cm a frame (reported as errors in any film that used them).
  - *Animals.* `creature.paws` (world paw points), `Creature.stance` (which paws are down). The
    gait was rebuilt so a down paw is still on the ground: stance travel equals body travel
    (`_gait_offset`), one gait and stride per movement (`_run_speed`, `GAIT_WINDOW`) so starting
    and stopping no longer slide paws through gait changes, legs ease into the stride before the
    body moves (`GAIT_LEAD`), stride capped by leg reach. Paws reposition (not checked) only
    while setting off, pulling up or turning fast. QC `creature.feet` (slide > 1.5 cm/frame,
    under/over the ground > 2.5 cm) and `creature.collision` (the body against sets and people,
    formerly reported as `prop.collision`).
  - *Props at rest.* `prop.float` (nothing within 3 cm under it and it touches nothing) and
    `prop.sink` (under the floor), once per rest: placed, put down, stopped, end of a move.
    A `give` hand-over is marked `"pass"` and skipped. Thin ground cover (non-solid, top
    ≤ 6 cm: grass, rugs, paths) counts as floor.
  - *Continuity.* `continuity.place` (error: a prop left at rest moved when its set is next on
    screen, excused by `"moved": "why"` on that scene's prop; warning: it vanished, or people
    jump between back-to-back scenes in one set with the same `time`), `continuity.hold` (error:
    held at a cut, put down or gone at the start of the next scene in the same place). A scene
    that picks up later says `"later": "why"` (schema: `later`, scene-prop `moved`, act `plant`).
  - *Screen direction.* `cut.direction` (warning): lateral travel (|v·camera right| > 0.5 of
    speed, > 0.5 m/s, on screen) flips across a cut within a scene, or into the next scene while
    still travelling; a neutral shot (toward/away) between resets it; a cutaway does not.
  - *Real defects found and fixed.* (1) Sidewalks, kerbs and crossing corners were 10-12 cm
    above the floor people and props stand on (school_gate, town_street, town_crossing,
    granny_house): every foot and paw on them was hidden; paving is now flush (`sets_town.PAVING`
    0.02, kerb lip 0.06). Found by `creature.feet` on TLD's cat. (2) TLD sc4 → sc5: Rose hugged
    the card at the cut and it vanished, Sam's parcel left his hands: sc5 now starts with the
    card in Rose's right hand (she waves with the left) and is marked `"later"` (he has set the
    box down). (3) A hold that ended at a scene cut blended out across it (an arm sweeping
    through the body in the new scene's first frames, `collision.self`): `layout._close_handle`
    ends it on the cut.
  - *Measured.* Lab: 16 fixtures, 8 injected faults each caught, 8 clean twins pass
    (`Measurement.test_every_lab_fixture_passes_and_every_fault_has_a_clean_twin`); `clips` runs 10
    whole-body clips with 0 errors and no slide > 2 cm on a planted foot that QC does not report.
    Cat lab: down-paw slip ≤ 0.5 cm/frame from 0.3 to 4.5 m/s. TLD: 0 errors, 7 warnings
    (camera.solve 5, collision.self 1, cut.axis 1: unchanged), blocking unchanged (5/25 fg,
    6 flagged, 5/5 atmosphere, 8 auto fx), effort 1.16 coords/shot, 1.8 abs times/shot,
    4 hand-placed, 21.68 fields/shot (+0.04: the `later` note and the card's hold); baseline re-saved.
    FILMS at the layout gate's step 1: the-last-slice, off-my-rocks, soup-test, hit-test 0 errors.
    New warnings: the-last-slice `cut.direction` ×3 (Milo crosses the kitchen in sh04/06/08/09
    filmed from alternating sides; disposition: judge at its next picture review, not changed here).
  - *Open (pre-existing, not caused by Phase 1; the film tests run QC at step 3, which skips
    consecutive-frame rules, so they were never seen).* At step 1: one-hug-left `feet.slide`
    sh01 (Lily's first run step, 2.4 cm vs 2.2) and two single-frame `collision.actor` in hugs
    (sh04 10.54 s, sh22 53.67 s); three-words `feet.slide` sh01 and 7 `motion.pop` (Leo walks
    3.1 m/s in sh12-13: the message says `"run": true`); biggest-liar `feet.slide` sh01. All
    three run-start slides are the same engine case (first step of a run). Not fixed here: they
    change approved films; decide with the creator.
  - *Known limits.* Rigid R6 legs cannot lift a near-upright foot, so a crouch's free foot still
    slides its last few centimetres home as the clip blends out (declared free, not checked).
    A prop leaning on or hung from something counts as touching it (`_touches`); hanging and
    wall placement get real metadata in Phase 4. People are still not checked against raised
    ground (mounds, plinths): only animals and props are measured against what is under them.

### Phase 2: direction by intent

New `intent.py`, extend `direction.py`, `camera.py`, `story.py`:
- Shot `"intent"`: `purpose` (establish, follow, reveal, react, insert, isolate, connect, transition,
  climax), `attention` (a person, a point or a prop), optional `feel` (calm, tense, intimate, lonely,
  chaotic...), and `space` (`"dense"`, `"open"`, `"negative"`: deliberate emptiness). Old screenplays
  without intent keep working.
- Defaults derived from intent when the screenplay leaves them out: size, height, side, lens,
  move (`still` is a valid answer), density expectation, cheat suggestions. The screenplay can
  always override.
- Attention check (measured at the shot's key moment): the attention target is in frame,
  unoccluded, near a composition point, and not out-competed by a larger or faster-moving thing
  (`attention.lost`, `attention.competes`). Headroom/look-room rules (`frame.lookroom`).
- Density and motion warnings become intent-aware: `space: "negative"` or `hold` excuse empty,
  flat and static flags; `film.variety` and `hook.motion` stay film-level, not per shot.
- `blocking` prints intent, attention result and what was excused and why.
- **Accept:** TLD with intents added (no other change) reports attention on target in ≥ 95% of
  shots; every empty/flat flag is either fixed or excused by a declared intent; a lab fixture
  with a bright moving decoy behind the subject raises `attention.competes`; a shot written with
  only `intent` and `show` (no `cam`) compiles to a camera that passes QC in ≥ 90% of TLD shots.
- **Status (2026-12-01): done.** `kit/intent.py` (purposes, feels, spaces; `camera()` fills what
  `cam` leaves out, called by `layout.compile_plan` per shot before solving; inserts look from the
  previous shot's side of the action; a travelling subject is tracked; `measure()`), QC
  `attention.lost`, `attention.competes`, `frame.lookroom`, `frame.headroom` (warnings, only for
  shots with an intent), `direction.judge_density` (notes excused by `space: negative`,
  `isolate` or `hold`, printed as excused), `video_audit.holds_from` (negative-space shots count as
  holds for frozen/static notes), story gate counts sizes from intent, schema/catalog `intent`,
  `blocking` prints intent + attention per shot.
  - *Measured.* TLD with intents only: attention on target 24/25 (96%; sh18's crane looked at Rose
    while Sam, the subject of its `show`, was below the frame at the key moment, a real finding).
    Then the 5 unexcused density flags were fixed in the screenplay (sh09 eye height + hydrant fg,
    sh12/sh13/sh20 cheats that fit, sh18 `on: sam`); sh26 is excused (`isolate`, lonely). Now:
    attention 25/25, 0 unexcused flags (1 excused), 9/25 shots with a foreground. Intent alone (every
    `cam` and `frame` removed): 24/25 cameras solve clean and land on target (96%; sh20's two-shot
    loses Sam's face at one sample, the same warning the hand camera has). Salience = screen area
    (a person: the head, doubled) x (1 + 4 x screen speed); the decoy fixture (a car crossing
    behind a reaction shot) fires `attention.competes`, its twin (the car parked) does not.
    Tests: `ShotIntent` (7). No probe film yet (§4 probes are still to be made).


### Phase 3: composable, full-body acting

New `attitude.py`, extend `acting.py`, `library.py` (clips), `handling.py`:
- **Layers with masks.** Every gesture/clip declares (or is given) a mask: `legs`, `hips`,
  `spine`, `arms`, `arm_r`, `arm_l`, `head`, `face`. A layer stack resolves by priority and
  weight, so walk + carry + wave + look + talk combine without a dedicated clip; clips take
  `intensity` and `tempo`.
- **Body attitude** (`"mood"` on a performer or an action, timed like expressions): abstract
  parameters (spine curve, chest lift, head carriage, shoulder raise, arm tension/spread, step
  length, tempo, idle amplitude, settle time) that colour standing, walking, sitting, gestures
  and idle together. Presets: neutral, joy, grief, dread, anger, shame, pride, exhausted,
  determined, shy. Walk styles become attitude presets (no duplication).
- **Secondary motion:** overlap and settle after stops and turns (head, arms), follow-through on
  carried props (a basket parcel bounces, a held bag swings) as a damped spring in pure Python,
  QC-visible.
- **Accept:** lab grid of 6 locomotion states × 10 gestures × 5 moods: ≥ 95% compile with 0
  errors and no foot slide; body-only legibility: with faces hidden, the pose feature vectors of
  the 6 core moods are pairwise distinct beyond a threshold (measured), and a face-masked
  contact sheet goes into the review; TLD's lead carries ≥ 4 distinct moods across its beats with
  no new clips; no clip in the library is deleted or rewritten to pass.
- **Status (2026-12-01): done, with the open items below.** `kit/attitude.py` (posture params,
  10 mood presets each with its gait; the 10 old walk styles are presets in the same table, their
  numbers unchanged; `acting.WALK_STYLES`/`walk_style` read it). `Performer.mood/mood_at`; `"mood"`
  on actions and cast; a walk without a style walks in the current mood. In `Performer.pose`: the
  posture while still (fading out as the walk's gait takes over), gesture energy and idle
  amplitude. Layers: `MASKS`/`layer_mask` (`"mask"`), `"intensity"` and mood energy applied by
  `scale_limb` (direction space), `"tempo"`, `"priority"`; a whole-body clip on the move plays on
  the upper body (and no longer crouches or steps the legs). Secondary motion: `_secondary` (a
  damped spring on the base layer's acceleration: arms overlap stops/turns, head nods and lags),
  `handling._follow_through` (a prop riding in or on another rocks and jiggles),
  `handling._holder_swing` (`"swing": true` models swing from the hand). Faces-hidden renders:
  `"_hide_faces": true` in a screenplay (Blender build).
  - *Measured.* `studio.py lab grid`: 296/300 cells with 0 errors and no foot slide (99%). The
    grid found two real engine defects, fixed: a run faster than normal with a full-length stride
    slid the planted foot (`RUN_FAST_STRIDE`), and a held gesture at a weight other than 1 flipped
    arms aimed straight ahead (`scale_limb`). Body-only legibility: the six core moods are at
    least 2.72 just-noticeable steps apart (bar 1.5; closest grief/shame); sheet at
    `renders/lab/moods/sheet.jpg` (three-quarter view, faces blank). TLD: Sam carries joy,
    determined, exhausted, shy, dread (5) with no new clip; QC unchanged (0 errors, 7 warnings).
    Every film in FILMS still passes (`tests/test_kit.py`). Tests: `Attitude` (11).
  - *Open.* The 4 grid failures are `motion.pop` while running in joy/pride with a wave or cheer:
    `blend_limb` switches between its Euler and direction branches mid-blend (pre-existing, only
    reached at a weight that is not 0 or 1). The posture `crouch` splits the legs, so its feet are
    declared free while it changes (they reposition; known limit of rigid legs, as in Phase 1).
    Pride with a held parcel at eye level put the parcel over Sam's eyes (`prop.face`), so sh20
    uses `shy`. No probe film yet.


### Phase 4: semantic asset library

Extend `library.py`, `library_build.py`, `catalog.py`, model JSON:
- Schema (validated by a test): `license` {`source`, `spdx` or `"own"`, `author`, `url`},
  `style` (e.g. `"blocky"`, `"any"`), `placement` {`on`: floor | wall | surface | ceiling | hang,
  `clearance`, `indoor`/`outdoor`, `zones`, `near`/`avoid` tags, `scale` range},
  `affordances` {`sit`, `hold`, `carry`, `ride`, `open`, `lean`, `put_on`, `climb`...} each with
  its anchor point(s). Existing `seats`, `grip`, `points`, `surface` migrate into it by script;
  old keys stay readable until every caller moves.
- An import gate: `studio.py library add` refuses a model without a licence; CC0 packs can be added
  with their source recorded.
- `catalog library --affords sit --zone sidewalk --style blocky` queries.
- **Accept:** 100% of models validate; every procedural model is `license.source = "own"`;
  catalog queries return the right sets in tests; TLD unchanged (byte-identical plan digest).
- **Status (2026-12-01): done.** `kit/library.py`: `derive_semantics`, `validate_model`,
  `affordance`, `query`, vocabularies (`STYLES`, `PLACE_ON`, `ZONES`, `AFFORDANCES`, `SPDX_OK`).
  `scripts/migrate_library.py` wrote the fields into all 130 models (hand-written fields win;
  `library_build.py` keeps them on a rebuild). `studio.py library check`, `studio.py library add
  DESCRIPTOR.json --mesh FILE` (refused without a licence naming its source; the mesh goes to
  `library/assets/`; `builders._import_mesh` imports glTF/OBJ in Blender: checked with a test cube,
  which was then removed), `catalog library --affords/--zone/--style/--on`. `Plan.digest()`.
  - *Measured.* 130/130 validate, all `own`. TLD digest before and after the migration:
    `8154ba67b03a249f` both; a test compiles TLD with and without the semantic keys and compares.
    Queries: `--affords sit --zone sidewalk` -> park_bench; `--affords ride` -> bicycle, rowboat.
    Tests: `SemanticLibrary` (5).


### Phase 5: environment dressing

New `dressing.py` (absorbs `direction.dress_sets`), extend `sets*.py` to declare zones:
- Sets declare **zones** (sidewalk strip, front yard, kitchen counter, shop window, park lawn)
  with their surface and walkable/keep-clear areas; a screenplay asks
  `"dress": {"town_street": {"density": "busy", "seed": 3, "theme": "evening"}}` or names zones.
- Rules from library metadata pick and place models (placement, clearance, near/avoid, style),
  keep paths, marks, seats and every shot's sightlines to its attention target clear, and are
  seeded (same seed, same set).
- **Background life:** ambient walkers, sitters, birds, traffic on loops along zone paths, at a
  density the scene asks for, avoided by QC like any actor; off by default.
- **Accept:** TLD with its hand coordinates removed and zone dressing on: empty/flat flags not
  excused by intent go to 0, foreground layer in ≥ 60% of shots where intent allows it, 0 new
  layout errors, sightline violations 0; same seed gives an identical plan; a quiet interior
  probe asked for `"sparse"` stays sparse.
- **Status (2026-12-01): done.** `kit/dressing.py` (absorbs `direction.dress_sets`, kept as an
  alias): `Set.zone()` + `Set.keep_clear` declared for town_street, town_park, town_crossing,
  granny_house, house_kitchen; `"dress": {set: {"density", "seed", "zones", "foreground", "life",
  "items"}}` beside the old list form; rules from `placement` (zone kind, floor/surface,
  indoor/outdoor, style, clearance, near/avoid scoring, scale range; set-designer furniture with a
  surface is never scattered); seeded. After staging `keep_paths_clear` (people and moving props),
  after cameras `keep_sightlines` (intent targets) and `auto_foreground` (one zone-appropriate
  fg cheat where the intent allows, via `direction.solve_cheat`). `add_life`: walkers on lanes and
  sitters on free seats, kept 1.4 m from where the leads go (the film is staged once without
  extras to find out). `metrics` reports foreground where intent allows it and items per set.
  - *Measured.* TLD with its 4 hand-placed objects replaced by `normal` zone dressing (seed 1;
    test `Dressing.test_the_last_delivery_dressed_by_zones`): 0 errors, 8 warnings (one more
    `camera.solve` "adjusted" on sh06: a dressed thing where the lens was), 0 unexcused empty/flat
    frames, foreground in 13 of 20 shots that allow one (65%), 0 sightline hits, 0 hand-placed.
    Same seed: identical digest; seed 2: a different one. Quiet kitchen `sparse`: one stool, no
    auto foreground (`busy`: stool + candle holder; the kitchen is small). Busy street with life:
    24 items, 2 walkers, 0 errors. The first life run put a sitter on the bench the boy walked
    past: QC caught 13 `collision.actor` errors, which is why life now keeps clear of the leads.
    The film itself keeps its hand dressing for now (adopting zones changes the cottage's look:
    the creator's call). sh18 passes by a hair (77.8% bare vs the 78% limit). Tests: `Dressing` (6).


### Phase 6: choreography

New `choreo.py`, extend `layout._time`, `vfx.py`, `sound.py`, `camera.py`:
- Named events: any action can emit `"cue": "parcel_lands"` (start, end, contact, impact, land,
  catch); any action, camera `shake`, effect or sound can be timed `"t": "@parcel_lands+0.1"`,
  across actors and props, within a scene.
- Reactions: an impact or near miss can drive a `react` (flinch, stumble, look, startle) sized by
  distance and force; props hit by a moving body get a simple kinematic response (topple, slide,
  bounce) solved forward, QC-checked.
- Subscribers: `vfx: auto`, foley and camera shake read the same event list, so a sequence has one
  timeline.
- **Accept:** TLD's brake → launch → land → drive-off sequence rewritten with cues has no
  absolute times inside the sequence; delaying the brake by 0.3 s in a test shifts launch, dust,
  thump and shake by exactly 0.3 s (0-frame error); a lab chase (two actors, a thrown object, a
  catch on cue) passes `sync.impact` and contact checks.
- **Status (2026-12-01): done.** `kit/choreo.py` (cues per scene, `@name[.moment][+/-s]`
  references, dependency ordering of a shot's actions, moments of every action on
  `plan.moments`, reaction choice, near-miss search, force and shake size). `layout.py`: cue
  times anywhere a `t` is read, camera shake `at` / `"amp": "auto"`, a move's `sfx_at`; new
  actions `throw` (the prop rides in the fist; caught in hands or lands), `knock` (who = a prop,
  `by` = the body; solved forward from the first touching frame; topple / slide / bounce, steered
  to the side it was struck on and checked clear of the body that keeps going), `react` (cue or
  near miss; look / flinch / startle / stumble / cower by distance, force and posture) and
  `"react": [...]` on any action. `vfx.py` landing dust reads `plan.moments`; foley reads the same
  events (new `catch` sound); `qc._choreo_checks` adds `sync.impact` for knocks, throws, catches
  and reactions.
  - *Measured.* TLD's skid → parcel launch → landing → gasp → face fall → truck leaving now hang
    off two cues (`skid`, `parcel`); the only absolute time left in sh06–sh08 is the ride itself.
    Test `Choreography.test_delaying_the_brake_moves_the_whole_sequence`: +0.3 s on the brake moves
    launch, wheel dust, thump and shake by 0.3 s (to 1e-6 s). `regress.py the-last-delivery`: PASS,
    0 errors, 7 warnings, absolute times per shot 1.8 → 1.6, digest otherwise unchanged (float
    noise only). Lab `chase` (throw caught on cue, a run that knocks a bucket, a seated bystander
    flinching, a shake on the landing; no absolute time after the first): 0 errors, 2 warnings
    (the boy leaves frame at the end of sh1; the dad's catching arm grazes his torso).
  - *Fixed on the way.* A clip never moves a hand that holds a prop, so a throw started inside a
    hold froze the arm, then snapped it 45° in one frame (`motion.pop`): the hold now lets go on the
    throw's first frame and blends towards the plain carry (`grip_world(plain=True)`, no loop
    through the arm). The first bounce solve sent the bucket along the runner's line, and he ran
    through it (`prop.collision`, 2 errors): hence the side steer and clash check.
  - *Open.* Reactions are gestures (no step-away footwork); a knocked prop does not hit a second
    one (no chains); `knock` by a prop moving fast (a car) is untested beyond a lab.

### Phase 7: generalisation proof

- Three probe stories (20–40 s each), written by the story method, chosen to stress opposite
  things (§4); one full new film (50–100 s) to board + preview.
- **Accept:** each made with **zero engine changes** (retrospective verdict "yes"); authoring
  effort per shot ≤ 60% of TLD's baseline; 0 layout errors; both review checkpoints approve at
  preview; `studio/generalization.md` rows added. Re-run benchmark `b3-brief` with one cheaper
  model to confirm the new vocabulary is usable without Opus.
- **Status (2026-12-01): in progress; the zero-engine-change bar is missed.** Probe 1
  `second-plate` (quiet room) and probe 2 `hill-street` (chase, town version: no market set or
  balloon in the library) are at 0 layout errors, delivered at preview, with both review
  checkpoints approved and rows in `studio/generalization.md`;
  probe 3 (dinner argument) and the 50–100 s film are not started. Effort per shot (fields):
  second-plate 16.6, hill-street 18.6 vs TLD 21.6 (77% / 86%, target ≤ 60%).
  - *Engine changes the probes forced* (each has a test in `test_kit.ProbeFindings` or the
    gate tests): storyboard crash on intent-only cameras and `react` missing from the story
    verbs (second-plate); dressing tested only the root point, not a standing body's arms;
    a spun prop turned about its base (balls sank) and a spun box dipped into the floor
    (library `"shape": "sphere"`, a semantic key); `motion.pop` judged the last frame of a shot
    without its next neighbour (a sprint's 8-frame arm swing read as a snap); a sprinting knock
    started a frame late and its clash check skipped the first 0.15 s and every second frame,
    falling back to "straight ahead" when every way clashed; the Blender build used the raw
    screenplay (a film with `life` crashed; extras were never built); a "low" insert on a floor
    prop put the lens under the floor; `choreo.py` was missing from `studio.KIT_FILES`; a
    tracking camera crossed a wall corner between the solver's 7 samples (a black frame in
    second-plate sh10): every key is now checked, and QC `camera.inside` (listed, never emitted
    before) flags the lens inside a solid on any frame.
  - *Found, not fixed.* `"do": "face"` is a no-op (use `turn`); the camera solver ignores
    non-solid window panes; `pant` cannot be played while holding a prop (grip drifts 0.3 m);
    the camera solver may swap an mcu to the side that puts the other actor in the foreground
    (hill-street sh11/sh13, pinned by hand); `cut.axis` counts background walkers.

### The 50-100 s film: The Man Who Could Rewind Time (2026-12-02, creator's brief)

Made with engine changes on purpose: the brief asked for **selective time reversal as a reusable
timeline capability**. What was added (each with a test in `test_kit.TimeReversal` or the lab):

- *World clocks* (`choreo.Clock`, `choreo.warped`): every performer and prop evaluates its timeline
  at w(t), piecewise linear in film time. `"do": "rewind"` (`layout._rewind`) adds a reversed window
  and then a replay (the world re-runs its past) or a free restart (the presser, what he holds,
  `free`); `except` keeps things outside time. Rewinds compose (a second reverses what the first
  put on screen). Nested evaluation maps each thing to its own world time for the same frame, so a
  watch outside time stays in the hand of a man whose body runs backwards. Lab: `tests/lab/rewind.json`.
- Everything downstream reads the clocks: Blender bakes poses through them; effects are played
  backwards in the window from their baked curves (`fx_build.rewind`); outfits (`"do": "wear"`,
  `Performer.outfit_at`) and clockwork (`spin` with `"rate"`) follow world time; foley events are
  re-spotted at every forward showing (`Clock.display_times`); `sound.py` reverses and squeezes the
  town's sound into the window and pulls the score backwards; the picture drains to a cold grey in
  the window (`blender_build.grade_keys`). QC treats re-run history as already checked
  (`qc._reruns`) and checks only new interactions (the Shadow against the reversed world, Ethan
  against a replaying cyclist); reversed steps are not called pops or slides.
- Also general: `"do": "place"` (appear/vanish unseen), per-shot/scene `"grade"`, timed and
  flickering light levels, a cast `start_expr`, insert `"yaw": "point"`, a hand that touches a
  person declares the contact, a thrower's arm is excused for the frames after release, pov with
  a point target no longer crashes the solver, town sets at afternoon/dusk/night, `town_square`
  and `town_alley`, 7 library models, a `splash` effect, the `shadow_tall` preset, 10 sound effects,
  3 ambiences, 4 music moods.
- *Found, not fixed.* `life` walkers can be given the same lane (two collided; the film uses 2);
  a rigid R6 fist is bigger than a hand prop (the watch is scaled 1.9 to read); the 10-second rule
  is clamped to the scene's first frame (the history before it is the start pose).

## 4. Probe stories (not TLD)

| Probe | Stresses | Must prove |
| --- | --- | --- |
| **Quiet room**: a grandmother lays a second plate at the table out of habit, then puts it away. Interior, one actor, mostly still. | stillness, negative space, full-body grief, prop handling at a table | intent excuses emptiness and stillness without warnings; mood reads with faces hidden; no forced VFX/camera moves |
| **Market chase**: a kid chases a runaway balloon through a crowded market, knocking crates, caught by a stranger. | choreography, reactions, background life, dressing density, screen direction | cue-timed sequence, prop reactions, crowds avoided, `cut.direction` clean |
| **Dinner argument**: three people at a kitchen table, one leaves. | multi-character staging, attention, continuity of held props and seats, body language under dialogue | attention follows the speaker/listener as intended; continuity checks across cuts; moods distinct per character |

## 5. Order and why

0 → 1 first because measurement and validation make the rest safe. 2 (intent) before 5
(dressing) because dressing must know what to keep clear and how dense a shot wants to be. 3
(acting) before 6 (choreography) because reactions are acting layers. 4 (library) before 5
because the dresser reads placement metadata. Phases 2, 3 and 4 do not depend on each other and
can be done in any order after 1.

## 6. Out of scope

No new render backends, no language-model calls in any stage, no second art style built (only
kept possible), no new agents. Bigger libraries come after the systems that use them: a new
clip, model or effect is added only when a probe story shows the system cannot express it.
