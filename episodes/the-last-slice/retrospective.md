# Retrospective: The Last Slice

Episode `the-last-slice`, started 2026-11-28. One page, written by the producer when the film is
delivered (and kept up to date while it is made). The point is to measure whether the studio
generalises: **a new film should need fewer engine changes than the one before.** Fill every
`TODO`; write "none" when there was nothing. `python3 scripts/studio.py retro the-last-slice` refreshes
the measured section at the bottom from the gate history, the reviews and git.

## Verdict

Produced without modifying the core engine: no (by design: the creator asked for a new look,
better hair and smoother motion before this film)

Engine changes needed: 11 groups. Three were asked for (hair, cinematic look, smooth motion); the
rest were found by making a film unlike the first three. The one that mattered most: the
cinematic look, which changes what every future film looks like.

## Engine modifications and why

Asked for by the creator (studied from guides/My Dad Came Back From The Dead.mp4):
- `kit/hair.py` (new, pure Python) + `blender_build.build_hair`: hair is now layered, tapered locks
  that follow a shell around the head and hang past the hairline (messy fringe, swept, spiky,
  short, long, wavy, bob, pigtails, bun, bald_sides), replacing a helmet with cone spikes. Tests:
  `Hair` (fringe never covers the eyes, shell outside the head, every style builds).
- `blender_build.cinematic`: per-shot key/rim/fill rig placed from camera and subject (shadowless,
  like film lights beyond the walls), shallow DOF multipliers, haze volume boxes per set (a world
  volume swallowed exterior skies), motion blur, compositor grade (glow, lift/gain split, S-curve,
  vignette). Switched on by `"look": "cinematic"`; older films render as before.
- Motion (`kit/acting.py`): a scene placement now cuts off a walk still running from the previous
  scene (Biggest Liar's living-room shot showed Maya still at the school gate); gaze resets at a
  scene start; the neck no longer flips 2.3 rad when a target passes behind (soft clamp); a new
  look blends from where the head actually is; a walk's opening turn takes longer for bigger
  turns; sitting blends leg directions (an Euler flip threw the legs mid-sit) and the foot-corner
  fix no longer overrides a sit; upper-body channels are low-passed at bake within each shot
  (`smooth_track`). Tests: `SmoothMotion` (4). Three Words needed one camera key moved (sh10) as a
  consequence; its layout passes.

Found by this film:
- `blender_build.switch_lights` + set light names: lights can be switched per scene/shot and per
  time-of-day preset (the kitchen light snaps on).
- `kit/captions.py`: one-word italic caption style (the reference reels' look).
- `kit/sound.py`: `creak`, `click`, `door` effects (sfx kinds were silently dropped before), a
  `house_night` ambience, a `sneak` mood.
- `kit/sets.py`: three night sets (`house_hall`, `house_living`, `house_kitchen`) with named lights.
- `kit/catalog.py`: insert cameras (`at`, no `on`) were rejected by the schema; `oneOf` errors now
  name the field and valid values instead of "matches none".
- `kit/align.py`: the voice gate failed "Two in the morning" because ASR writes "2".
- `kit/qc.py`: foot-slide tracking resets at a scene change (two scenes in one set re-place everyone).
- `kit/geom.Nav.route`: an unreachable destination now routes as close as possible, then steps,
  instead of a straight line through the furniture.

## New reusable assets and behaviours

The cinematic look; ten hair styles; light switching; three house sets at night; creak/click/door
foley; `house_night`; `sneak` music; one-word captions; inserts on set points; motion smoothing.

## Screenplay revisions

- Story gate: insert shot with no action (sh10) → Milo looks at the cake off screen.
- Voice: none after the alignment fix.
- Layout QC: 50+ errors on the first pass → chairs faced away from the table (yaw convention),
  tiptoe walks outlasted their shots (now timed), hiding spot inside the sofa, standing spot inside
  a chair, no sitting at a table (approach point under the top), table raised and chairs pulled
  back, kitchen deepened for R6 clearance, Mom's path rerouted.
- Cinematic stills (two rounds): orange frame (Milo faced into his bedroom), black hallway (rig
  lights behind walls → shadowless rig), black floor insert (camera under the floor), cropped
  close-up, final wide reframed over Milo's shoulder.

## Quality-control failures

- The plan-level QC passes shots that render black (camera under a floor, lights behind walls).
  Only rendered stills caught them; a per-shot cinematic still sheet was the most useful review.
- Biggest Liar's scene-boundary walk bug was invisible to QC and only showed in the render.

## Manual interventions

None outside the studio commands; no overrides. Director's reviews by Claude, who viewed images
but did not listen by ear.

## Production and rendering time

See the measured section. The cinematic look costs about 2-3x the flat preview per frame
(volumes and motion blur).

## Measured

<!-- measured:start -->
_Generated by `studio.py retro`; edits here are overwritten._

History: 60 stage runs from 2026-11-28 05:07:54 to 2026-11-28 06:55:47.

| Stage | Runs | Passed | Failed | Total time | Last |
| --- | --- | --- | --- | --- | --- |
| story | 19 | 17 | 2 | 0.1 min | pass |
| voice | 2 | 1 | 1 | 1.5 min | pass |
| layout | 16 | 7 | 9 | 3.0 min | pass |
| board | 5 | 5 | 0 | 1.0 min | pass |
| review.board | 3 | 3 | 0 | 0.0 min | pass |
| render.preview | 3 | 3 | 0 | 24.2 min | pass |
| sound.preview | 4 | 4 | 0 | 2.4 min | pass |
| deliver.preview | 3 | 3 | 0 | 1.1 min | pass |
| review.picture.preview | 1 | 1 | 0 | 0.0 min | pass |
| render.final | 1 | 1 | 0 | 57.6 min | pass |
| sound.final | 1 | 1 | 0 | 0.6 min | pass |
| deliver.final | 1 | 1 | 0 | 1.5 min | pass |
| review.picture.final | 1 | 1 | 0 | 0.0 min | pass |

Render times: render.preview 1478 frames in 11.9 min (0.48 s/frame); render.preview 1478 frames in 0.2 min (0.01 s/frame); render.preview 1478 frames in 11.8 min (0.48 s/frame); render.final 1478 frames in 57.5 min (2.33 s/frame)

Quality-control failures: 12
- 2026-11-28 05:07:54 story: {"n_errors": 3}
- 2026-11-28 05:08:12 story: {"n_errors": 1}
- 2026-11-28 05:09:28 voice: {"unclear": ["u01"]}
- 2026-11-28 05:10:13 layout: {"errors": 83, "error_rules": ["collision.actor", "collision.set", "feet.slide"]}
- 2026-11-28 05:10:52 layout: {"errors": 117, "error_rules": ["collision.actor", "collision.set", "feet.slide"]}
- 2026-11-28 05:11:50 layout: {"errors": 51, "error_rules": ["collision.actor", "collision.set", "feet.slide"]}
- 2026-11-28 05:12:27 layout: {"errors": 24, "error_rules": ["collision.actor", "collision.set", "feet.slide"]}
- 2026-11-28 05:13:01 layout: {"errors": 7, "error_rules": ["collision.actor", "collision.set", "feet.slide"]}
- 2026-11-28 05:13:48 layout: {"errors": 2, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-28 05:14:10 layout: {"errors": 1, "error_rules": ["collision.actor"]}
- 2026-11-28 05:14:34 layout: {"errors": 12, "error_rules": ["collision.set"]}
- 2026-11-28 05:15:44 layout: {"errors": 2, "error_rules": ["collision.set"]}

Screenplay versions seen by the gates: 14. Engine (kit) versions seen: 25 (the engine changed during production).

Recorded manual interventions (gate overrides): 0

Engine commits since production started:
- none committed

Uncommitted engine changes right now:
- `M scripts/kit/acting.py`
- `M scripts/kit/align.py`
- `M scripts/kit/blender_build.py`
- `M scripts/kit/captions.py`
- `M scripts/kit/catalog.py`
- `M scripts/kit/geom.py`
- `M scripts/kit/layout.py`
- `M scripts/kit/qc.py`
- `M scripts/kit/sets.py`
- `M scripts/kit/sound.py`
- `M scripts/studio.py`
- `?? scripts/kit/hair.py`

Reviews recorded: 5
- 2026-11-28 05:24:05 board: approve (Claude (Opus 5.5), director; viewed storyboard.jpg, shots.txt and 25 cinematic preview stills (one per shot))
- 2026-11-28 05:38:07 board: approve (Claude (Opus 5.5), director; viewed storyboard.jpg, shots.txt and per-shot cinematic stills)
- 2026-11-28 05:42:04 board: approve (Claude (Opus 5.5), director; viewed storyboard.jpg, shots.txt and per-shot cinematic stills)
- 2026-11-28 05:55:27 picture.preview: approve (Claude (Opus 5.5), director; viewed frames.jpg and frames pulled from the mp4; did NOT listen by ear (ASR listening gate only))
- 2026-11-28 06:55:47 picture.final: approve (director)
<!-- measured:end -->
