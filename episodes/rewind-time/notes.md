# The Man Who Could Rewind Time

Director's notes, review decisions and open issues go here.

Engine: **the curse is knowing** / "the good choice is the disaster" hybrid, from the creator's
brief (2026-12-01), adapted faithfully. Hook (two sentences): a VO cold open, "Ten seconds.
That's all it ever gave me back." (added: the story gate needs a line in the first 0.6 s, and the
brief's first line comes at ~4 s), over a crane down into a sunny market square.

Ending: **loop / repeat the first line with a new meaning**: the next customer asks "Does this
thing even work?" and gets the same answer; Ethan is a writhing shadow under the stall.

Business test:
1. Send: "never take the free trial" / the curse passed on; the reveal that every rewind made
   the thing closer.
2. Comments: was the merchant the Shadow's partner, or its prisoner too? Could Ethan have stopped?
3. Rewatch: the figure is in the background of the first rewind (sh17) and across the road in sh25.
4. Title: "He found a watch that gives you 10 seconds back… ⏱️ Watch what follows him 👀"

## Capability built for this film (engine, reusable)

**Selective time reversal** (`"do": "rewind"`, `kit/choreo.Clock`): every performer and prop has
a world clock; a rewind plays the last `span` seconds backwards over `dur` seconds of screen, then
the world re-runs its own past (extras, the cyclist, the car, the bus), while the presser (and
anything he holds) starts again where he stood and is directed anew. `except` names things
outside time (the Shadow): never reversed, never reset, free to move during a rewind. Effects
(the coffee splash) play backwards in the window, outfits change back (the stain), clockwork
spins backwards (the watch's hands), the town's sound is reversed and squeezed into the window
and the score is pulled backwards, the picture drains to a cold grey during the window. QC knows
re-run history was checked when it first happened and checks only new interactions.

Scenes: sc1 market (town_square, afternoon) · sc2 cafe street (town_street, afternoon) ·
sc3/sc4 square again (puddle, bin) · sc5 the crossing at dusk (bus) · sc6 the alley at dusk
(chase) · sc7 the main street at night, empty · sc8 the market again, afternoon.

"Ten seconds" rule: every rewind takes back `span` = 10 s of world time. Where a scene shows
less than 10 s before the press, the history before its first frame is the scene's starting
state (the plan notes say so per rewind); the two quick chase clicks after the first use `span` 1.5: a longer span would reach back past the first click (rewinds compose) and throw Ethan back to the far end of the alley.

## Staging decisions

- The bike "bump" is a near miss in the gutter lane with a splash and a stain (`wear`): a real
  collision would be an error the QC is right to call; the splash sells it.
- The Shadow vanishes behind the bus with `place` (off) and reappears on Ethan's side during the
  reversal; in the chase it is placed closer on each click (it never walks back), plus one slow
  step on camera.
- Ethan's shadow under the stall is a second performer, all black, lying on the paving beside
  the merchant's feet, filmed from above so it reads as a shadow on the ground.

## Preview picture review (2026-12-02)

- First full preview: the button shot sh56 read as a person in a navy hoodie seen from above (the
  ghost's hoodie was #0E1420), and the night dust in sc7 still read as stars in front of walls.
  Fixed in write_screenplay.py: ghost hoodie #0A0A0D, sh56 `ms` -> `fs`, sc7 weather none.
  Re-rendered; picture review approved. sh56 still does not show the stall itself (a bench is in
  frame): a possible polish for the final.
- d07 "Best burgers ever!" is heard as "Burgess" by the listening check (0.67, passes).
- Nobody has listened to the mix by ear.
