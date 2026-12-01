# The studio libraries

Films are made from things people recognise in a fraction of a second: a soup pot, a gravestone,
a crib, a dragon. Boxes and cylinders generated per film could not do that, so the studio keeps
four libraries that every film draws from and that grow one item at a time.

| Library | What | Where | How a film uses it |
| --- | --- | --- | --- |
| Models | 130 in 12 categories: kitchen, home, furniture, outdoor, nature, vehicle, fantasy, horror, creature, accessory, school, hero | `builders/*.py` → `models/<id>.json`, `previews/<id>.png` | sets place them (`place_model`), scenes put props on surfaces, actors pick them up |
| Motions | 44 keyframed R6 clips (knock, cower, cheer, clap, punch, kneel, jump, stumble, startle, double_take, pant, sit_ground, lie_down, fall_get_up, sigh, peek, fist_pump...) | `motions/<id>.json` | any action: `{"who": "ada", "do": "cheer", "dur": 1.6}`; `"mirror": true` uses the other hand |
| Effects | 35 presets (steam, smoke, fire, sparks, confetti, magic_orb, power_blast, fog_bank, hearts, exclaim, question, sweat_drop, anger_mark, impact_star, whoosh_trail, speed_lines...) | `effects/<id>.json`, built by `scripts/kit/fx_build.py` | `{"do": "fx", "kind": "steam", "at": "pot.steam", "dur": 8}` |
| Characters | 20 cast presets (mom, dad, grandparents, kids, teen, chef, nurse, officer, knight, wizard, witch, pirate, hero, villain, ghost...) | `characters/<id>.json` | cast entry `{"preset": "mom_warm", "name": "Mom"}` (any key overrides) |

`python3 scripts/studio.py catalog library` lists everything with a one-line description. The
contact sheets `previews/sheet_<category>.jpg` show every model with its size.

## Using models in a film

**In a set** (`scripts/kit/sets_library.py` is the worked example):

```python
from .library import place_model
place_model(s, "stove", "stove", 1.2, 1.96, yaw=0)            # solid: adds honest collision boxes
place_model(s, "kettle", "kettle", -2.3, 2.0, z=0.92, yaw=-20)  # on a worktop
place_model(s, "jar2", "jar", -2.45, 2.15, z=0.92, variant={"fill": "#E0A23A"})
```

A placed model's named points become set points: `stove.burner_fl`, `stove.surface`,
`table.surface`, `chair_w.seat` (a real seat), `kettle.spout`. Solid models collide through boxes
the model declares (a table is its top and four legs, not one block), so people stand at it.

**As a prop** that moves (screenplay):

```json
"props": {"pot": {"model": "soup_pot"}, "spoon": {"model": "wooden_spoon"}},
"scenes": [{ "props": {"pot": "stove.burner_fl",
                       "spoon": {"held_by": "mom", "hands": "r", "point": "down", "ready": [-1.3, -0.1, 0]}}, ...
```

| Action | What happens |
| --- | --- |
| `pick_up` (prop, spot, hands) | arms reach for the grips, the prop is lifted in an arc to the spot |
| `put_down` (prop, on, let_go, yaw) | the prop is lowered onto a surface point; tools are laid flat |
| `give` (prop, to, spot) | both reach to a point between them, the prop changes hands without spinning |
| `hold` (prop, spot, dur, tilt) | move the held prop to a spot for a while |
| `drink`, `eat` (prop) | solved so the cup's rim (food) reaches the mouth; contact checked every frame |
| `pour` (prop, into) | solved so the spout hangs over the container `into`; contact checked every frame |
| `show`, `read`, `offer`, `call`, `hug_prop` | spot + tilt presets |
| `stir` (prop = the pot, hand, depth, radius) | solved from the spoon's working end: its bowl circles under the soup |
| `pull` (prop, angle, direction) | a hinged prop (lever_arm) turned about its hinge, the hand on its grip all the way |
| `reach` with `"touch": true` | the fist must arrive at the point (contact-checked, hinted from the shoulder) |
| `strike` (target, with, swing, windup, power) | a hit on one exact frame: bat on ball, fist on dummy or person; the target reacts on that frame |

**Moving by itself**: a prop can be the `who` of `move` (a truck driving, a cat darting, a parcel
flung in an arc `onto` another prop it then rides on) and a scene can start a prop `in` another
(`{"in": "bike", "at": "basket"}`). A `bicycle` prop is ridden (`mount`, `ride`, `dismount`); its
`saddle`, `crank`, `bar_r`/`bar_l` and `basket` points (and `kit/handling.BIKE`) pose the rider.

A prop a scene does not mention is off stage in that scene, so list a carried prop again in the
next scene (`{"held_by": "ada", "spot": "chest"}`). A scene that names an undeclared prop, a spot
the hold cannot take (`mouth` is one-handed) or a tool `point` other than `up`, `along`, `back`,
`down` is a compile error that names the problem. Pick-ups, hand-overs and put-downs make their
own foley.

Spots: `carry`, `chest`, `out`, `read`, `up`, `low`, `pour` (two hands) and `carry`, `low`, `out`,
`up`, `read`, `mouth`, `ear`, `pour` (one hand). R6 arms are rigid, so a spot is a *direction*:
the arm's length decides the distance. A child's `carry` is lower than an adult's table; use
`chest` when a child carries something to a table.

Props are QC'd like bodies: `prop.grip` (a hand more than 7.5 cm off its grip once held: out of
reach) and `prop.collision` (through furniture or a person; the holder's arms are allowed, a
carried pot may rest 5 cm into the holder's belly; a tool's end through a pot's wall). Effects
anchored to a prop point follow it.

**Uses are contacts, not poses.** `stir`, `drink`, `eat` and `pour into` are solved from the
prop's working end and record what they must achieve (`kit/contact.py`): the spoon's bowl inside
the pot under the soup, the cup's rim at the mouth, the spout over the cup. QC measures that on
every frame (`prop.contact`) and the message says what to move. `studio.py legibility` also
renders one close-up per contact (`contacts.jpg`). For this to work a model must say how it is
used: a container needs `inside` (its hollow: `r`, `bottom`, `rim`, `fill`, `wall`), a tool a
working-end point (`bowl`, `tip`, `blade`) and a `handle` range, a pourer a `spout`. A use whose
prop lacks them is a compile error or a note, never a silent guess.

**Strikes are impacts, checked in order.** A striking tool needs a striking point (`sweet`,
`blade` or `tip`; the bat's is mid-barrel); a target prop's `collide` boxes are its honest shape
(the training dummy is a post and a padded body, not the box round its base). QC checks each hit
(`prop.contact` on the impact frame), its order (`sync.impact`: nothing touches early, the target
is still until the hit and reacts on it, the hit is heard), that a held tool never goes into the
floor, and smoothness everywhere (`motion.pop`).

Vehicles have moving parts: `bicycle`, `car` and `garbage_truck` declare their wheels as `spin`
parts (model metadata `spin`, drawn inside `with m.part(name):`), and the renderer turns each by
the distance the prop has rolled (`PropTrack.spin_angle`). A part with `"lock": true` (the
bicycle's back wheel) stops turning while its rider skids. New vehicles: declare `spin` and draw
the wheel inside `m.part`, with something on it that shows the turn (spokes, a valve, wheel nuts).

Animals walk on their own legs: a model with a `rig` (the `cat`: four legs, head and tail as
parts at pivots, see `builders/__init__.py`) is animated by `kit/creature.py`. A `move` makes it
walk, trot or gallop by its speed (its legs swing from the distance covered, so paws do not
skate; never give it `hop`), and it faces where it goes. Where it is, it can `sit`, `lie`,
`groom` (sit and lick a raised paw), `crouch`, `stand` and `look` (`"at"` a person or point);
a scene can place it in a pose: `{"at": [x, y], "yaw": 0, "pose": "sit", "look": "sam"}`.

## Adding to a library (the library builder's job)

One item at a time, made once, used by every later film:

1. **Model**: add a function to the right `builders/<category>.py` with `@model(...)`: id,
   category, description, tags, and what layout needs (`grip` + `hold`, `points`, `solid`,
   `surface`, `seats`, `collide`, `attach` for wearables; `inside` for an open container, a
   working-end point and `handle` for a tool, `spout` for a pourer, so uses can be solved). Model it with `builders/mk.py` (lathe,
   tube, extrude, bevelled boxes, blobs; materials are the set material specs). Conventions:
   metres, origin at the footprint centre on the floor, front faces -Y, hand props about 1.3x
   real size so they read on a phone.
2. Build, measure and look:
   `blender -b --factory-startup -P scripts/kit/library_build.py -- --only ID --sheet`
   writes `models/ID.json` and `previews/ID.png`. Look at the picture. Would a stranger name it?
   If not, fix it and build again. Add `--scale` to stand a child beside it.
3. **Motion**: add `motions/<id>.json` (keys at normalised time `u` with `arm_r`/`arm_l` Euler
   radians, `neck`, `lean` [forward, sideways], `crouch`, `aim_r`/`aim_l` weights that point an arm
   at the action's `at` target, optional `loop`, `contacts`). Whole-body moves add `leg_r`/`leg_l`
   (Euler offsets from where the feet put the legs), `lift` (hips up in metres at scale 1;
   negative sits down) and `body` ([forward, sideways] tilt about the feet); a body that would
   go through the floor is raised. A clip that uses any of these (or `crouch`) must say which
   feet stay on their spots with a `plant` channel (`"rl"`, `"r"`, `"l"` or `""`, held from its
   key to the next): the engine moves the body over the planted feet and QC checks them for
   `feet.slide`; a free foot steps (while a crouch changes it swings off the floor). Keep one
   value through the clip where you can: switching mid-clip snaps the body to the new pin. Clips without aims or contacts are *acted*: a small wind-up,
   an overshoot and a settle (`"acting": false` turns it off). A clip never takes a hand that
   holds a prop. Render the key poses:
   `blender -b --factory-startup -P scripts/kit/library_build.py -- --poses` and look at
   `previews/motion_<id>.jpg`.
4. **Effect**: add `effects/<id>.json` naming one of the types in `kit/library.EFFECT_TYPES`
   (puffs, flame, sparks, glow, beam, fog_move, ring, flash, symbols, combo, trail, speed_lines,
   pop) with its settings. `pop` is a comic mark beside a head (`shape`: `!`, `?`, `drop`, `vein`,
   `burst`); `trail` follows its anchor while it moves; `speed_lines` stream past a fast mover.
   A genuinely new kind of effect is a new function in `scripts/kit/fx_build.py`.
5. **Character**: add `characters/<id>.json`: a cast entry (scale, build, look with hair,
   outfits, accessories, `ghost: true` for spirits) plus a description and a voice hint.
6. Run `python3 tests/test_kit.py` (the `Library` and `Handling` tests check every item).

### What a model means: licence, style, placement, affordances

Every `models/<id>.json` also says (roadmap Phase 4, `kit/library.py`):

- `license`: `{"source": "own" | where it came from, "spdx": "own" | "CC0-1.0" | "CC-BY-4.0"...,
  "author", "url"}`. Our procedural models are `own`. A model without one is refused.
- `style`: `"blocky"` (or `"any"`).
- `placement`: `{"on": floor | wall | surface | ceiling | hang | worn | held, "clearance": m,
  "indoor", "outdoor", "zones": [sidewalk, lawn, yard, kitchen, counter, table, room...],
  "near": [tags], "avoid": [tags], "scale": [lo, hi]}`: what the zone dresser
  (`kit/dressing.py`) reads.
- `affordances`: `sit`/`lie` (anchors from `seats`), `hold`/`carry` (grip), `put_on` (surface),
  `ride`, `drive`, `open`, `lean`, `wear`, `contain`, `pour`, `drink`, `strike`, `pull`, `read`,
  `eat`, `light`. The old keys (`seats`, `grip`, `surface`...) stay and are still read.
- `swing: true` for something that hangs from the hand (it swings when its holder stops).

New builder models get these from `python3 scripts/migrate_library.py` (derived from what the
builder declares; a hand-written field is kept, and `library_build.py` keeps them on a rebuild).
`python3 scripts/studio.py library check` validates all of them (a test does too). Query:
`studio.py catalog library --affords sit --zone sidewalk --style blocky`.

Models from free CC0 packs (Kenney, Quaternius, Poly Haven) or bought ones join through the
import gate: `python3 scripts/studio.py library add DESCRIPTOR.json --mesh FILE.glb` where the
descriptor gives `id`, `category`, `desc`, `tags`, `bbox` (metres, origin at the footprint centre
on the floor, front -Y) and the semantic fields above with its real `license` (source, SPDX id,
author, url). It is refused without them; the mesh is copied to `library/assets/` and the Blender
build imports it (`builders._import_mesh`). Render a preview and look at it before a film uses it.
Never edit a model inside a film's `.blend`.

## The legibility check

Every shot can say what a muted viewer must understand (`"show": "Mom hands the pot to the
girl."`). Render the key frame of each shot (`blender_build.py --stills`), put the sentence under
each picture and judge each one honestly: pass, weak or fail, then restage the weak and failed
shots. `episodes/soup-test` was made this way (see its notes).
