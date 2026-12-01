# Retrospective: The Last Delivery

Episode `the-last-delivery`, started 2026-11-30. One page, written by the producer when the film is
delivered (and kept up to date while it is made). The point is to measure whether the studio
generalises: **a new film should need fewer engine changes than the one before.** Fill every
`TODO`; write "none" when there was nothing. `python3 scripts/studio.py retro the-last-delivery` refreshes
the measured section at the bottom from the gate history, the reviews and git.

## Verdict

Produced without modifying the core engine: **no.** The creator chose "small generic additions"
before production started: the brief's core beats (riding a bicycle, a truck driving off with a
parcel in it, a cat darting across, a parcel thrown in an arc) had no way to be written in a
screenplay.

Engine changes needed: **5 groups** (moving props, riding, the town sets, street sounds, three library
models + a bench fix). The one that mattered most: **props that move by themselves** (`move` with
`onto`, and `in` at a scene start). The truck, the cat, the parcel's flight and its ride in the
truck all come from it; riding could not have worked without the bike following its rider.

Delivered: preview only (screenplay, storyboard, preview film, this retrospective). **No final
render**, by the creator's decision while the studio is being tested.

## Engine limitations vs screenplay / direction errors

| Problem | Kind | What happened |
| --- | --- | --- |
| No riding, no props moving on their own, no prop-in-prop | engine limitation | added (below) |
| No town / street set, no traffic light | engine (set library) limitation | added `kit/sets_town.py` |
| No street sounds (bell, brakes, tyres, engine, meow, notification, town bed) | engine (sound) limitation | added to `kit/sound.py` |
| `park_bench` had no collision boxes: anyone seated collided with the whole bench | library defect (pre-existing) | added honest `collide` boxes |
| `set_tour.py` crashes on the second set of a run when sets share library models (cached mesh removed with the first set) | tool defect (pre-existing) | **not fixed**: fixing `blender_build.py` mid-render would have invalidated the preview's frames; worked around by touring one set per run |
| A thrown prop aimed at a moving truck missed by 1.2 m (aimed where the target was at launch) | engine bug in the new code | fixed: a prop-point target is met where it will be on arrival (caught by a new test) |
| Runs staged at 3.8 m/s slid the feet (engine run ≈ 2.9 m/s) | screenplay error | slowed every run to ~3 m/s |
| Cat started inside its bush; a street sign stood in its path; dismount too close to the bike; parcel carried at chest height hit a child's head | screenplay / set-dressing errors | moved in the screenplay; sign moved in the set |
| Inserts on the wrong side (truck side instead of rear; card insert inside Mrs. Rose's head) | direction error | insert `yaw` set from where the camera must stand; the card insert was cut (the card reads in sh23) |
| "Whoa!" / "Woah!": the speech recogniser spells it the other way | screenplay (casting) error | line changed to "Watch out!" |
| Doors cannot open; a phone screen cannot show text; wheels do not turn; the cat slides (a hop, no walk cycle); a bike cannot lie on its side | engine limitations, **worked around** | she is already waiting at her (closed) door when the scene starts; the next order is an overhead badge "NEW ORDER" + ding; the bike stays upright where he left it |

## Engine modifications and why

- `kit/handling.py`: prop states `path` (a timed move with ease, arc, trot hop, spin), `on` (rides on
  another prop, relative pose kept), `ridden` (a bicycle follows its rider's saddle); `BIKE` geometry.
  A screenplay could only place, hold or strike props.
- `kit/acting.py`: posture `ride`, `Performer.ride()` along a path with eased ends (`ride_ease`,
  constant speed between ramps so chained rides keep their speed across cuts); legs aim at turning
  pedals, hands at the bars, a forward lean; mount = sit on a seat of kind `ride`, dismount = stand up.
- `kit/layout.py`: verbs `mount`, `ride`, `dismount`; a prop as `who` for `move`/`stop`; scene cast
  `"rides"`; scene prop `"in"`; prop events with durations for sound (`Plan.prop_events`).
- `kit/qc.py`: a rider and their bike may overlap (also while mounting and dismounting).
- `kit/story.py`, `kit/catalog.py`: the new verbs are known to the story gate and the schema.
- `kit/sound.py`: sfx `bell`, `brake`, `meow`, `ding`, `thump`; long sounds `ride` (tyres + freewheel,
  automatic while riding) and `truck` (as long as the move); ambience `town`.
- `kit/sets_town.py` (+ registered in `kit/sets.py`, listed in `studio.KIT_FILES`): four sunset sets.
- Library: `garbage_truck`, `parcel` (new); `bicycle` gained named points; `park_bench` gained collide boxes.
- Tests: `RidingAndMovingProps` (7 tests) in `tests/test_kit.py`; the film joins `FILMS`.

## New reusable assets and behaviours

- Riding (any bicycle prop), props that drive/dart/fly/ride on other props, props inside props.
- A reusable town at sunset: main street with seven shops and a park edge, a park, a junction with
  a switchable traffic light, a cottage street. Shared builders: `road_x`, `sidewalk_x`, `shop`,
  `lamps_x`, `traffic_light`, `park_edge`.
- Sounds: bell, brakes, tyres, truck engine, meow, phone ding, parcel thump, town ambience.
- Models: garbage truck, cardboard parcel.

## Screenplay revisions

- First layout (quick): 23 errors → staging fixes (cat start, dismount spacing, carry spot) and a
  library fix (bench) → 0.
- Full layout with real voice timing: 12 errors (runs too fast: foot slides, a leg snap) → slower runs → 0.
- Storyboard review 1 (revise): sh07 missed the parcel, sh22 blocked, sh03 a shoulder, sh18/sh26 lost
  Mrs. Rose, sh24/sh25 back of head. Review 2: sh22 cut, sh24 became the cat insert, sh18 framed on her.
- Picture review 1 (revise): the cat left frame in 0.3 s and the bush held empty; the pick-up at the
  truck was hidden behind the truck. sh05 cut to 0.8 s (brake lengthened, same speeds), sh16 reframed.
- Voice: "Whoa!" → "Watch out!" (ASR spelling mismatch).

## Quality-control failures

- `prop.collision` cat in bush / sign; bike vs rider's arm after dismount; parcel vs head → staging.
- `collision.set` seated old man inside the bench → the bench model had no collide boxes (library).
- `feet.slide` / `motion.pop` on runs faster than the engine's run → slower runs.
- New test caught the thrown parcel missing the moving truck by 1.2 m → engine fix.

## Manual interventions

- None in the pipeline: no `--unreviewed`, no edited frames, no `.blend` edits. Set tours were run one
  set per Blender call because of the `set_tour` crash.
- Reviews were done by the agent looking at the storyboard sheets, `frames.jpg` and frame strips.
  **The sound was not listened to by ear**: only the ASR intelligibility check and loudness QC.

## Production and rendering time

- About 6 hours of agent time, most of it engine work (riding, moving props, town sets).
- Preview render: 1,356 frames in ~12 minutes (0.53 s/frame), rendered twice (one picture revise).

## Measured

<!-- measured:start -->
_Generated by `studio.py retro`; edits here are overwritten._

History: 34 stage runs from 2026-11-30 23:39:47 to 2026-12-01 00:20:56.

| Stage | Runs | Passed | Failed | Total time | Last |
| --- | --- | --- | --- | --- | --- |
| story | 6 | 6 | 0 | 0.2 min | pass |
| voice | 3 | 1 | 2 | 3.0 min | pass |
| layout | 8 | 6 | 2 | 2.5 min | pass |
| board | 6 | 6 | 0 | 3.4 min | pass |
| review.board | 3 | 2 | 1 | 0.0 min | pass |
| render.preview | 2 | 2 | 0 | 24.8 min | pass |
| sound.preview | 2 | 2 | 0 | 1.3 min | pass |
| deliver.preview | 2 | 2 | 0 | 0.7 min | pass |
| review.picture.preview | 2 | 1 | 1 | 0.0 min | pass |

Render times: render.preview 1356 frames in 12.3 min (0.54 s/frame); render.preview 1356 frames in 12.2 min (0.54 s/frame)

Quality-control failures: 6
- 2026-11-30 23:41:46 voice: {"unclear": ["d01"]}
- 2026-11-30 23:43:03 voice: {"unclear": ["d01"]}
- 2026-11-30 23:44:56 layout: {"errors": 12, "error_rules": ["feet.slide", "motion.pop"]}
- 2026-11-30 23:45:28 layout: {"errors": 1, "error_rules": ["feet.slide"]}
- 2026-11-30 23:48:22 review.board: {"verdict": "revise"}
- 2026-12-01 00:05:36 review.picture.preview: {"verdict": "revise"}

Screenplay versions seen by the gates: 8. Engine (kit) versions seen: 7 (the engine changed during production).

Recorded manual interventions (gate overrides): 0

Engine commits since production started:
- none committed

Uncommitted engine changes right now:
- `M scripts/kit/acting.py`
- `M scripts/kit/catalog.py`
- `M scripts/kit/handling.py`
- `M scripts/kit/layout.py`
- `M scripts/kit/qc.py`
- `M scripts/kit/sets.py`
- `M scripts/kit/sound.py`
- `M scripts/kit/story.py`
- `M scripts/studio.py`
- `?? scripts/kit/sets_town.py`

Reviews recorded: 5
- 2026-11-30 23:48:22 board: revise (Claude (agent))
- 2026-11-30 23:51:16 board: approve (Claude (agent))
- 2026-12-01 00:05:36 picture.preview: revise (Claude (agent))
- 2026-12-01 00:07:18 board: approve (Claude (agent))
- 2026-12-01 00:20:56 picture.preview: approve (Claude (agent))
<!-- measured:end -->
