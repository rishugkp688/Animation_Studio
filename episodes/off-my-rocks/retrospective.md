# Retrospective: Off My Rocks

Episode `off-my-rocks`, started 2026-11-28. One page, written by the producer when the film is
delivered (and kept up to date while it is made). The point is to measure whether the studio
generalises: **a new film should need fewer engine changes than the one before.** Fill every
`TODO`; write "none" when there was nothing. `python3 scripts/studio.py retro off-my-rocks` refreshes
the measured section at the bottom from the gate history, the reviews and git.

## Verdict

Produced without modifying the core engine: no. This was by design: the creator asked for new
environments and a longer, narrated story, and this film was their first user.

Engine changes needed: 9 groups. The one that mattered most was moving fog and the turning
beam (`blender_build.build_fog_and_beams`): the story's rule is a fog held back by a light,
and nothing in the engine could show either.

## Engine modifications and why

- `studio/quality-bar.json`: the length limit raised to 30–105 s (target 50–100 s) at the creator's call, for narrated stories like the reference reels.
- `kit/blender_build.py`:
  - Scene-level `fog` (a soft volume moving along a path) and `beam` (a pair of turning glow cones). The screenplay could not move set elements over time.
  - `glow`: an element's emission follows its named light's level, so the lens, the stove window and the lanterns visibly switch on and off.
  - Fog glows faintly so it reads at night.
  - Volumetric range of 120 m for exteriors.
- `kit/props.py`: `ring` for rails. A `cyl` is a filled disc, and the lamp room's rail had hidden every head above 1 m.
  - The armchair widened to fit an R6 adult (1.72 m).
  - Glow tags on lantern, street lamp, stove, fireplace, candle, pendant and lighthouse.
- `kit/sets_coast.py`:
  - The lamp room enlarged (radius 3.4 m) and its lever moved, because the camera could not frame a child beside the lens.
  - The keeper's room re-furnished for R6 bodies: no footstool, the table widened, the spare chair gone.
  - The bench moved off a fence post.
  - New points: `stove`, `tea_reach`, `rail`, `far_lamp`.
  - A tea spill.
- `kit/sound.py`: ambiences `harbour`, `storm`, `storm_inside`, `tower` and `lamp_room`; effects `thunder`, `lever` and `match`. The storm and wind beds were turned down after the mix check.
- `kit/align.py`, `kit/listen.py`: numbers transcribed as digits ("112") now match spoken words ("one hundred and twelve").

## New reusable assets and behaviours

- The whole coastal library from the previous step, now proven on film: harbour, lighthouse point, keeper's room, tower stair, lamp room and Ada's bedroom.
- Scene `fog` and `beam`, glowing practicals, storm and sea soundscapes, and three new sound effects.
- Wardrobe change by scene (`wardrobe`) used for the epilogue coat.

## Screenplay revisions

- **Story gate (length):**
  - 327 words cut to 245, padding cut to 0.05 s, the narrator's tempo set to 1.17, and two wordless shots dropped.
  - 115.5 s became 103.2 s.
- **Voice gate:** respelled "rowboat" (heard as "rope boat") → "fishing boat"; "lever" (heard as "liver") → "handle"; "my legs shook" → "I kept climbing".
- **Listening check (preview):**
  - "I held the rail" was heard as "howled"; it became "grabbed".
  - "cold stove" was heard as "coat stove"; it became "alone, in the dark".
  - "Ada" was heard as "Anna"; it is respelled "Aida" for the voice only.
- **Layout QC:** 45 errors, then 22, 20, 2 and 0, fixed by re-blocking the cottage, the lamp-room facing, the kids' run speed and Ada's route to the stove. One fix came from `repair`.
- **Storyboard and cinematic stills:**
  - Pointing shots now put the camera on the far side of the arm.
  - Mrs. Pell is shot over her shoulder.
  - The stove insert is angled away from Ada.
  - Brand faces the lighthouse in sh31.
  - The lamp-room cameras were fixed.
  - Brand moved out from behind the hanging lantern.
- **Preview picture:** sh29 is re-shot from Ada's right, because a blurred lens ring covered her.

## Quality-control failures

- **The lamp room looked like a framing bug but was a geometry bug.** A filled disc of a rail hid every head above 1 m. The plan's framing was right; only a red emissive test head proved the occluder.
- **Workbench boards cannot show this kind of problem.** Cinematic stills of every key frame caught it, and the dark exteriors that the boards hid.
- **The voice gate passed takes that the mix check later flagged.** Borderline takes (0.80–0.86) should be re-recorded at the voice stage, not after rendering.

## Manual interventions

- Three lines re-recorded after the preview.
- No `--unreviewed`.
- No files edited by hand outside the screenplay source and the kit.

## Production and rendering time

- **Writing to an approved board:** about 3 hours, most of it on the lamp room and on blocking around R6 widths.
- **Preview render:** about an hour, run twice. The interrupted first run lost its 1,932 frames, because frames are recorded only when Blender exits (a bug noted for fixing).
- **Final render:** about 2 hours.

## Library rebuild (2026-11-29)

The creator found the box-built film hard to read and asked for libraries, then for actions that
really land (the spoon in the pot, the cup at the lips). The film was rebuilt on both.

- **Library models used:** a rowboat (sh04), a lidded soup pot (sh11, sh13), a teapot and a teacup
  (sh19), and four new ones made for this film: `wood_stove`, `fresnel_lens`, `lever_mount` and
  `lever_arm`.
- **Real actions instead of mime:**
  - Mom `give`s Ada the soup, and Ada carries it.
  - Brand and Ada `pull` the lever about its hinge.
  - Ada `reach`es to touch the stove's door, and the fire starts.
  - Brand `pour`s tea `onto` the table beside the cup, a miss the story wants, checked like a hit.
- **Every shot has a "show" sentence** and passes the legibility stills. Of the four inserts that
  failed with the sound off (the rope, the stove, the tea, the lever), all four now read.
- **Engine changes it needed (by design):**
  - `pull`, `reach` with `touch`, `pour` with `onto`, and the contact kinds `grip`, `touch` and `over_pt`.
  - Hints that measure from the shoulder.
  - `repair` handles prop errors and tries the solvers' hints first.
- **Engine bugs it found:**
  - A walk's `face` toward a point was computed from where the walk started.
  - A prop's tilt carried into the next scene, so Ada pulled a lever that was already down.
  - Inserts never checked their sightline (a sleeve filled the stove insert).
  - Contact close-ups sat inside walls and glass.
  - In a corner, the camera solver forced the stove shot behind the stove.
- **Set changes:**
  - The stove stands on a stone hearth, which puts its door within a crouching child's reach.
  - The lever is mounted side-on and low (knob at 0.91 m).
  - The stale points `cup` and `tea_reach` and the static tea spill are gone (the spill was
    visible before the pour).
- **Layout:** 27 errors on the first pass, then 18, 3 and 0. Most were fixed by following the
  solvers' hints in short searches.

## Measured

<!-- measured:start -->
<!-- measured:end -->
