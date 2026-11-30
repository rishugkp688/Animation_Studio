# Soup Test: notes (library test scene, 2026-11-29)

**Purpose.** Prove the library approach from the creator's brief (NewPrompt.md, no longer in the repo) before building at scale: one location,
two characters, real models, prop interactions, effects, and a legibility check with the sound off.
Not a finished film (no voice, no story gate: 24 s, one scene).

**What it uses.** Set `kitchen_warm` (dressed with library models: stove, sink unit, kitchen table,
chair, stool, dresser, kettle, teapot, bread, jars...). Cast presets `mom_warm` (apron accessory) and
`girl_ada`. Props `pot` (soup_pot) and `spoon` (wooden_spoon). Actions: stir, put_down (tool laid
flat), pick_up, give, put_down; clips sniff, cheer, clap; effect steam anchored to `pot.steam`
(it follows the pot through the hand-over and onto the table).

**Layout.** 0 errors. Warnings: camera nudges, cut.axis on sh05-sh07, one arm-in-own-torso frame.

## Legibility review (stills at each shot's key moment, judged by the director, with the sound off)

| Shot | Show sentence | Verdict (first pass -> now) |
| --- | --- | --- |
| sh01 | Mom stirs a steaming pot of soup on the stove | weak (small, from behind the counter) -> pass (FS from the side: spoon in pot, steam) |
| sh02 | A girl comes into the kitchen, drawn by the smell | pass (the sniff is not readable in a still; motion needed) |
| sh03 | Mom sets down the spoon and lifts the hot pot | fail (camera jammed on the pot) -> pass (Mom's face, soup, steam, her hand on the pot) |
| sh04 | Mom steps back with the pot and turns to the girl | pass |
| sh05 | Mom hands the pot to the girl | weak (pot hidden between them) -> pass-ish (high angle shows it between them) |
| sh06 | She holds the heavy pot carefully, proud | weak (face hidden) -> fail (OTS: Mom's head) -> pass (profile: steaming pot in her hands) |
| sh07 | She carries it to the table and sets it down | pass |
| sh08 | The girl beams; Mom is proud of her | pass (cheer + clap read; Mom's clap is stiff) |

## What the test taught the engine (all fixed in the kit, with tests)

- Arms raised above horizontal flipped Euler representation; blending gestures then swept arms
  through furniture. `rig.aim_euler` now keeps |y| <= 90 deg and gestures blend by direction.
- A pot lerped from the stove to the hands went through the stove's edge: lifts and set-downs arc.
- A hand-over spun the pot 180 degrees in the air: the receiver now takes it as it comes.
- A tool put down stood on its end: tools are laid flat and the hand reaches down for them.
- Walks near furniture were routed sideways by navigation: use `"direct": true` for short moves.
- R6 arms are rigid: a child's `carry` is below a kitchen table's top; use `chest`.
- Staging rule learned: a person's arms span ~0.45 m each side of their path (0.6 m with a carried
  pot); a side-on walk past a table edge needs that clearance.

## 2026-11-29: the spoon was not in the pot

The creator saw it: while Mom stirred, the spoon was not in the pot. The stir aimed her *fist* at
the soup plus a hand-tuned `"lift": 0.32`, but an R6 arm aims a direction, not a point. Measured,
the spoon's tip sat 0.19 m from the pot's centre (the pot is 0.162 m inside: through its wall)
and 13-15 cm under the soup's surface, and on frame 1 it was 0.75 m down, inside the stove. QC
passed it with 0 errors, because it only checked that nothing went through furniture or people.

Fixed in the kit (`kit/contact.py`, rule `prop.contact`): the stir is now solved from the spoon's
bowl (under the soup, circling) back to the fist. The solver showed the real cause: Mom stood
0.5 m to the side of her own right shoulder's reach (an R6 shoulder is 0.5 m off the body's
centre). Restaged: Mom at [0.72, 1.40] (was [0.90, 1.40]), `lift` removed, the stir at full weight
from frame 1 (`blend_in` 0), the spoon put down at `[0.05, -0.3]` on the stove (it was out of reach
from the new mark), the pot lifted in 0.45 s (a slower lift clipped her head for a frame).
Layout: 0 errors. `contacts.jpg` (from `legibility`) shows the spoon going down into the soup.

Rebuild: `blender -b --factory-startup -P scripts/kit/blender_build.py -- episodes/soup-test --preset preview --render`
or `python3 scripts/studio.py legibility soup-test` for the captioned stills.
