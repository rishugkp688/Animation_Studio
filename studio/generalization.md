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

Next films should be chosen to stress what has not been tried: a different time of day or
weather, more than two leads in one shot, a chase or physical comedy beat, a location not in
the library, no narrator, a non-human-scale prop as the story device.
