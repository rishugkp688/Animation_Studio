# Retrospective: The Man Who Could Rewind Time

Episode `rewind-time`, started 2026-12-01. One page, written by the producer when the film is
delivered (and kept up to date while it is made). The point is to measure whether the studio
generalises: **a new film should need fewer engine changes than the one before.** Fill every
`TODO`; write "none" when there was nothing. `python3 scripts/studio.py retro rewind-time` refreshes
the measured section at the bottom from the gate history, the reviews and git.

## Verdict

Produced without modifying the core engine: no (by design: the creator's brief asked for selective
time reversal as a reusable engine capability)

Engine changes needed: 1 capability (world clocks and `"do": "rewind"`, carried through layout,
QC, Blender, effects, outfits, clockwork, sound and grade) plus 9 smaller groups. The one that
mattered most: the world clock, because everything else (reversed effects, sound, QC) reads it.

## Engine modifications and why

- `kit/choreo.py` `Clock` + `warped`: per-performer/prop world time (reverse window, replay, free
  restart, composition, display times for foley; nested calls map to each thing's own world time).
- `kit/acting.py`, `kit/handling.py`: timeline methods evaluate through the clock; `outfit_at`;
  clockwork `spin` with `"rate"` turns in world time.
- `kit/layout.py`: `rewind` (free/replay/except, restore of the free, holds kept, gestures cut,
  outfits restored, a re-running extra given new actions is a compile error), `wear`, `place`,
  cast `start_expr`, sfx `dur`, a touch on a person declares the arm contact, plan `rewinds` in
  `plan.json`, foley re-spotted at each forward showing.
- `kit/qc.py`: re-run history is not re-checked (only new interactions), reversed steps are not
  pops/slides, `place` is not a pop, a thrower's arm is excused for the frames after release.
- `kit/fx_build.py` `rewind`: effects play backwards in the window from their baked curves.
- `kit/blender_build.py`: `grade_keys` (per shot/scene `"grade"`, the cold rewind look), timed and
  flickering light levels, outfit visibility from world time, spin axis from the model.
- `kit/sound.py`: the town's sound reversed and squeezed into the window, score pulled backwards,
  10 sfx, 3 ambiences, 4 music moods.
- `kit/camera.py`: pov at a point crashed the solver (`list` as a dict key); insert `"yaw": "point"`.
- `kit/sets_town.py`: afternoon/dusk/night for every town set, `town_square`, `town_alley`.
- `kit/catalog.py`, `kit/story.py`: the new verbs in the schema and the story gate.

## New reusable assets and behaviours

- Verbs `rewind` (span, dur, except, free), `wear`, `place`; shot/scene `grade`; timed and
  `"flicker"` light levels; cast `start_expr`.
- Library: `pocket_watch` (clockwork hands, `cracks` variant), `coffee_cup`, `city_bus`,
  `market_stall`, `wooden_crate`, `puddle`, `fountain`; effect `splash`; preset `shadow_tall`.
- Sets: `town_square`, `town_alley`; every town set at afternoon, sunset, dusk, night.
- Sound: `tick`, `ticking`, `ticking_fast`, `heartbeat`, `whisper`, `rewind_click`, `clang`,
  `lamp_off`, `sting`, `heavy_step`; ambiences `town_dread`, `alley`, `silence`; moods `playful`,
  `distort`, `dread`, `chase`.

## Screenplay revisions

- Story gate: a VO cold open added (no line in the first 0.6 s otherwise); expression names
  mapped to the vocabulary; two waivers.
- Voice: the merchant's first take was 5.5 s for 8 words (re-recorded with a natural-pace
  instruction): the film went from 104 s to 97 s.
- Layout QC (158 errors at first): the bike's near miss moved to the gutter lane; reactions while
  holding props made `look` (flinch/startle take the hands off the grips); the Shadow placed off
  behind the bus and on Ethan's side during the reversal; chase steps replaced by placements on
  each click; the hand on the shoulder from the side with the left hand free; crates side by side.
- Storyboard and lit stills: every watch insert was a fist or a sleeve. The watch now lies flat on
  the palm (tilt 90) filmed from above, is scaled 1.9 (an R6 fist is bigger than the real-size
  model), stays outside time in the rewinds (`except`) so the dial is always in his hand; the bus
  pass and the alley wide re-angled; the shadow under the stall filmed from above.
- First preview: dusk and night too dark (the Shadow vanished into the background), the dust
  layer read as stars, the chase press was blurred by the watch being raised mid-insert.

## Quality-control failures

- Rewound frames first read as foot slides and pops (fixed in QC: a rewound step is not motion).
- A held prop outside time and its holder's hand disagreed by up to 0.7 m (nested evaluation
  used the outer world time): fixed in `choreo.warped`.
- The restored hold blended in over 0.25 s after a rewind (grip 0.36 m off): restored at once.

## Manual interventions

- One re-render after the library metadata migration changed the dressing (a walker was routed
  into Ethan in sh02); the board review was recorded twice.
- None of the gates were overridden.

## Production and rendering time

About 3 hours of engine work, 2 hours of staging; preview render ~35-45 min per pass with the test
suites running alongside.

## Measured

<!-- measured:start -->
<!-- measured:end -->
