# Hill Street

Director's notes, review decisions and open issues go here.

Roadmap Phase 7 probe "Market chase" (town version). Stresses choreography, reactions,
background life, dressing density and screen direction.

## Layout (2026-12-01): 37 errors -> 0

Screenplay changes (staging, no engine needed):
- sc1: the chase runs in the gutter lane (y 3.0, ball 3.5). The pavement lane (y 4.4) ran
  through the set's own lamp posts, bin and hydrant (y 4.1-4.4). Bucket at y 2.75, in his lane.
- sc2: the bin sits 0.35 m off the runner's line (y -1.0) so the arm *clips* it, as the
  sentence says; dead centre in the arm's lane, no push direction could clear it.
- sc3: Grimes, the ball's stop and Kai's stop moved east of the crossing's built-in bin
  (-6.5, -4.4); Kai stops 1.4 m from Grimes so the hand-over is in reach.
- sh10/sh12: `pant` bends him over with hands on knees, which cannot hold a ball (grip off
  0.29 m). Now: he stops the ball with his foot (sh10), pants, picks it up and hands it over
  (sh12, 3.6 s). Left hands for both: the other person stands front-left of each, so a right
  hand reached across the torso (collision.self).
- sh07 ws -> fs side -25 (was the same size and angle as sh06: cut.jump).

Engine changes the probe forced (so the "no engine changes" goal is missed; listed in the roadmap):
- dressing.keep_paths_clear tests body parts, not only the root (a bench stood in Grimes's arm).
- PropTrack._path spins a model about the middle of its box, not its base (the ball sank).
- library model `"shape": "sphere"` (ball): its collision box stays upright as it rolls
  (a spun box dipped 4.5 cm into the floor: prop.sink).
- qc motion.pop reads the neighbouring step across a cut inside one set, and two frames along
  when one side ends: a sprint's 8-frame arm cycle was a "pop" on the last frame of a shot.
- layout._knock: a hit starts the frame before the body would be inside the prop; the clash
  check runs every frame from the frame after the hit (it started 0.15 s late, every 2nd
  frame); when every escape direction clashes, the shallowest is kept (was: straight ahead).
- blender_build uses the compiled screenplay (cast presets + background extras): a film with
  `life` crashed the board build (KeyError 'look') and extras were never built.
- camera: an insert on something on the floor keeps the lens 8 cm over the floor ("low"
  inserts sat under the floor: black frames in sh02, sh09).

## Legibility (lit stills, 2026-12-01)

pass: sh02 sh03 sh04 sh05 sh08 sh10 sh11 sh12 sh13 sh14
weak: sh01 (the throw is too quick for the still; reads in motion), sh06 (a bush covers the
ball in the still), sh07 (the still is before the topple; the dozing man is off frame),
sh09 (fixed: the tracking insert now has the truck behind the ball). Open for the picture review.

Remaining warnings: cut.axis with a background walker (not a lead); camera.solve nudges.
