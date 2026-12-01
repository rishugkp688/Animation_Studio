# Generalization ledger

One row per film, filled from its `episodes/SLUG/retrospective.md`. The goal: each new,
genuinely different film needs **fewer engine changes** than the one before, until a film
is made by writing only the screenplay. Add the row when the film is delivered.

| Film | What was new about it | Engine changes needed | Without core-engine changes? | Layout errors (first pass → final) | Manual interventions | Retrospective |
| --- | --- | --- | --- | --- | --- | --- |
| One Hug Left | the reference: built with the engine | the engine itself | no (engine built alongside it) | not recorded | not recorded | [retro](../episodes/one-hug-left/retrospective.md) |
| Three Words | new cast of 7, word counters instead of number counters, night hospital visit, a different world rule | 6 (cast-specific code made general: hero chime, caption colours, set sound; gestures at set points crashed; story-gate length estimate recalibrated; 3-location rule enforced) | no | 35 → 0 (six restaging passes) | none recorded (every fix went through the screenplay) | [retro](../episodes/three-words/retrospective.md) |
| Biggest Liar | number counters that count lies and change on a spoken line; three counters in one frame; an actor sits down on camera; a hand-hold ending; work-uniform wardrobe; five speaking parts; same gate at two times of day | 3 (sit transition swept legs through the seat; seat approach point too close; `hold_hand` contact allowance below a real clasp), all in behaviour no film had used | no | 55 → 0 (about 15 layout passes, 3 storyboard rounds, 1 picture revise) | none (no overrides; every fix in the screenplay or the 3 kit changes) | [retro](../episodes/biggest-liar/retrospective.md) |
| The Last Slice | a comedy heist (no counters, no hidden sacrifice); the cinematic look; layered hair; three new night sets; light switching; foley sfx; inserts on props; four characters' motion smoothed | 11 groups: 3 asked for by the creator (hair, cinematic look, smooth motion), 8 found by the film (light switches, one-word captions, sfx/ambience/mood, three sets, insert schema, digit alignment, QC scene reset, nav fallback) plus a frame-fingerprint fix | no (by design) | ~50 → 0 (about 12 layout passes, 2 rounds of cinematic stills) | none | [retro](../episodes/the-last-slice/retrospective.md) |
| The Last Delivery | a creator's brief, not a world-rule story; a bicycle ridden across cuts; a vehicle, an animal and a thrown parcel moving by themselves; a new reusable town (four sunset sets, a traffic light); minimal dialogue (29 words/min); five scenes, 25 shots | 5 groups, chosen up front by the creator ("small generic additions"): moving props (`move`/`onto`/`in`), riding (`mount`/`ride`/`dismount`), town sets, street sounds, library (truck, parcel, bike points, bench collide fix) | no (by design) | 23 → 0 (quick, scratch timing), 12 → 0 (real timing); 2 storyboard rounds, 1 picture revise | none (no overrides; preview only, no final render by the creator's choice) | [retro](../episodes/the-last-delivery/retrospective.md) |
| Second Plate (probe 1) | Phase 7 probe 'Quiet room': one actor, stillness and negative space, grief with the face often hidden, prop handling at a table, declared holds | 2 for the film (board crash on intent-only cameras; `react` missing from story verbs) + 1 found at picture review (tracking camera through a wall corner: solver checks every key, QC `camera.inside` now emitted) | no | not recorded at first pass (earlier session) → 0 | none (one `repair --apply`, 3 changes, accepted through the layout gate) | [retro](../episodes/second-plate/retrospective.md) |
| Hill Street (probe 2) | Phase 7 probe 'Market chase' (town version): a sprint chase, two knocks, a throw, background walkers, busy dressing, a hand-over, screen direction over three sets | 8 groups (dressing vs standing bodies, sphere props, motion.pop across cuts, sprint knocks, compiled screenplay in the Blender build, insert floor clamp, tracking-insert blockers, `choreo.py` staleness); the one that mattered: knocks at a sprint | no | 37 → 0 (about 15 layout passes, 5 board rounds, legibility stills twice, 1 picture fix) | none | [retro](../episodes/hill-street/retrospective.md) |

Next films should be chosen to stress what has not been tried: a different time of day or
weather, more than two leads in one shot, a chase or physical comedy beat, a location not in
the library, no narrator, a non-human-scale prop as the story device.

## Authoring effort (roadmap metric, `studio.py metrics SLUG`)

How much each screenplay spells out by hand, per shot. It should fall phase over phase for the
same quality ([08-engine-roadmap](../Agent_Docs/08-engine-roadmap.md); Phase 7 target: ≤ 60% of
TLD's baseline). Absolute times count numeric `"t"` only; `line:`/`end:`/`+n` times are relative.

| Film | Measured | Engine phase | Coordinates/shot | Absolute times/shot | Hand-placed objects | Fields/shot | Layout (errors / warnings) | Blocking (fg / flagged) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| The Last Delivery (baseline) | 2026-12-01 | 0 | 1.16 | 1.8 | 4 | 21.6 | 0 / 7 | 5/25 / 6 |
| Second Plate (probe 1) | 2026-12-01 | 2–6 | 1.2 | 1.27 | 0 | 16.6 (77%) | 0 / 5 | 6/15 / 0 (3 excused) |
| Hill Street (probe 2) | 2026-12-01 | 2–6 | 1.29 | 1.14 | 0 | 18.57 (86%) | 0 / 6 | 4/14 / 2 |
