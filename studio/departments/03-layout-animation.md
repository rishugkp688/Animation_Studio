# Layout and animation — storyboard, previs, layout, rigger, animator

Animation is **written in the screenplay** as actions with times, and **solved and verified
by the kit**. Nobody keys a pose by hand, so every episode gets the same planted feet,
contact rules and camera logic. The animator's job is choosing actions, timing and acting
beats, then reading the QC report and fixing the cause.

## How motion is produced (`scripts/kit/acting.py`)

- **Walking/running** plants each foot at a world position and aims the rigid R6 leg at
  it; the hip height comes from the leg length (an inverted pendulum). Stance feet cannot
  slide. Routes go around furniture with A* on the set's real geometry.
- **Sitting / standing** travel first, then lower or rise, so legs never sweep through a
  seat or a bed edge. **Turning** in place takes two small steps.
- **Gestures** aim limbs at real targets (a partner's back, a head, a shoulder) every
  frame, so contacts stay on as people move.
- **Eyes lead the head**: on a new look target the pupils jump first, the head follows in
  0.38 s. Blinks happen every 2.6–4.5 s, on expression changes and on big head turns.
- **Idle life**: breathing, a slow weight shift and small head drift. Nobody freezes.
- **Lip-sync** for on-screen dialogue comes from the take's loudness envelope.

## Action vocabulary (inside a shot's `act` list)

Timing: `"t": 1.2` (seconds into the shot), `"t": "line:n04+0.3"`, `"t": "end:g01-0.2"`,
`"t": "+0.3"` (after this actor's previous action). Any action may carry `"expr"` and `"look"`.

| Action | Parameters | Notes |
| --- | --- | --- |
| `walk`, `run` | `to`: mark, seat, actor or `[x, y]`; `face`, `face_offset`, `speed`, `dur`, `backward`, `gap` (from an actor) | Route avoids furniture. Use `dur` to fit a beat. |
| `approach` | `to`: actor; `side` (0 = in front of them), `run`, `offset` | Stops at embrace distance computed from both bodies. |
| `turn` | `to`: actor, mark, point or yaw degrees; `dur` | |
| `sit` / `stand` | `seat` / `to` | Walks to the seat first if needed. |
| `look` | `at`: actor, point name, `[x, y, z]`, `cam`, `none` | Eyes lead, head follows. |
| `face` | `expr` | See `EXPRESSIONS`: neutral, calm, happy, joy, tender, sad, hurt, teary, cry, sob, cry_smile, teary_smile, shock, surprise, worried, scared, angry, grumpy, determined, sleepy, smirk, shy, hopeful, eyes_closed, peaceful |
| `hug` | `with`, `dur`; optional `at`, `lift`, `lean`, `head_turn`, `head_pitch` | **Defaults by height** (from the 14 tuned hugs in both films): the taller actor gets `at: head, lift 0.12, lean 0.04, head_pitch -0.08, head_turn 0.45`, the shorter `at: hips, lift 0.12, head_turn -1.0`. State only what you want different (e.g. `head_turn` to pick the cheek side). Actors within 15 cm of the same height get no defaults yet: tune those by hand. |
| `hold_shoulders` | `with`, `lift`, `head_pitch` | Arm's-length moment after a hug. |
| `release` | `gesture` (optional) | Ends a long gesture now. Release the child first, step back, then the adult. |
| `open_arms` | `spread`, `raise` (≥ 1.4 when someone runs in) | Open before closing a hug. |
| `ruffle`, `hold_hand`, `point`, `reach`, `offer`, `wave` | `with`/`at`/`to`, `hand` | |
| `hands_face`, `sob`, `head_down`, `nod`, `shake_head`, `shrug`, `flinch`, `hand_chest`, `think`, `look_around`, `lean_forward`, `hands_behind`, `blocked_hug`, `crouch` | `dur`, `amount` | |
| `badge` | `text`, `sfx` | Changes an overhead counter with a pop, sparkle and chime. |
| `fx` | `kind`: a library effect (`steam`, `smoke`, `fire`, `sparks`, `confetti`, `magic_orb`, `power_blast`, `fog_bank`, `hearts`...) or `ripple` (invisible wall) / `sparkle`; `at` (a point, actor anchor or prop point such as `pot.steam`: the effect follows it), `to` (beams), `dur`, `scale`, `color`, `opts`, `wait` | List: `studio.py catalog library`. |
| library clips | any id in `library/motions` (`knock`, `cower`, `cheer`, `clap`, `punch`, `power_blast`, `kneel`, `salute`...); `dur`, `at` (where an aiming clip points), `mirror: true` (the other hand) | A looping clip (clap, dance) repeats while `dur` lasts. |
| `pick_up` | `prop`, `spot`, `hands` (`two`, `r`, `l`), `reach`, `lift`, `crouch` | The arms reach for the model's grips; the prop is lifted off in an arc. |
| `put_down` | `prop`, `on` (a set point such as `table.surface`, `{"on": ..., "at": [dx, dy]}` or `[x, y, z]`), `dur`, `let_go`, `yaw` | Tools are laid flat. Step back before `let_go` ends. |
| `give` | `prop`, `to`, `spot`, `to_hands`, `reach`, `swap` | Both reach to a point between them; the prop does not spin. |
| `drink`, `eat` | `prop`, `dur` | Solved: the hold is found so the cup's rim (or the food) reaches the mouth, the cup turned in the hand and the head turned to it. Contact checked every frame. |
| `pour` | `prop`, `into` (a container prop) or `onto` (a spot: the table beside the cup), `dur` | Solved: the spout hangs over `into`'s opening or over the `onto` spot (a miss the story wants, checked like a hit), turned to lead the tilt, arm clear of the table. With neither it just tips forward. |
| `pull` | `prop` (a `lever_arm` standing on its hinge), `angle`, `direction` (`toward`, `away`, or `front`/`back` for a lever side-on to the puller), `reach`, `dur`, `hold` | The hand goes to the grip, then the prop turns about its hinge with the hand staying on it (contact `grip`, checked every frame). Props are placed upright at each scene start. |
| `reach` + `"touch": true` | `to` (a point), `hand`, `dur` | The fist must arrive (an R6 arm only aims): contact `touch`, with a hint from the shoulder ("move ada 0.2 m forward"). |
| `hold`, `show`, `read`, `offer`, `call`, `hug_prop` | `prop`, `spot`, `tilt`, `dur` | Spot + tilt presets. `offer`/`show` without a `prop` are the gestures. |
| `strike` | `target` (a prop such as `ball`, a prop point such as `dummy.chest`, or a performer point such as `vex.chest`), `with` (a held tool, default the fist), `hand`, `windup` (s to the hit), `swing` (`side` bat, `over` chop, `under` golf, `thrust` punch), `arc`, `follow`, `power`, `loft`, `recover` | Solved backwards from the hit: the tool's striking point (`sweet`, `blade`, `tip`) or the fist touches the target's surface on one exact frame, leaning in if the arm is short. The swing eases into the hit and out at the same speed. On that frame a resting prop flies along the swing (bouncing off floor and walls), a prop target rocks away, a person flinches, and the hit is heard. |
| `stir` | `prop` (the pot), `hand`, `radius`, `depth`, `dur`, `lean` | Solved from the spoon's working end: its bowl goes `depth` (0.03 m) under the soup and circles there; the fist slides along the handle and the cook leans over a deep pot if needed. `lift` is refused. |

Props are declared once (`"props": {"pot": {"model": "soup_pot"}}`) and placed per scene
(`"props": {"pot": "stove.burner_fl", "spoon": {"held_by": "mom", "hands": "r", "point": "down"}}`);
a prop a scene does not mention is off stage. Spots: two hands `carry`, `chest`, `out`, `read`,
`up`, `low`, `pour`; one hand `carry`, `low`, `out`, `up`, `read`, `mouth`, `ear`, `pour`. A tool
(`hold: tool` in its model: spoon, sword, wand) follows the fist and takes `point` (`up`, `along`,
`back`, `down`) instead of a spot. Details: [library/README.md](../../library/README.md).

## Camera vocabulary (`cam` on each shot)

`size`: `ecu`, `cu`, `mcu`, `ms`, `fs`, `ws`, `ews`, `two` (frames two actors), `ots`
(over the first actor's shoulder onto the second), `insert` (with `at` a point).
`on`: actor or list. `side`: degrees around the subject from their front (+ = their left).
`relative`: `body` (default), `face` (follow the head's turn) or `world` with `world_yaw`.
`height`: `eye`, `slight_high`, `high`, `top`, `slight_low`, `low`, `worm`.
`move`: `drift` (default), `static`, `push`, `pull`, `push_fast`, `arc`, `rise`, `track`.
`key`: the fraction of the shot the framing is solved for (default 0.6), `lens`,
`dist_mul`, `lead`, `fstop`, `locked` (no automatic angle search).

Sizes are defined in studs of visible frame height because a 9:16 frame is width-limited:
a `cu` shows the head and shoulders. The solver keeps the eyes on the upper third, tries
up to ±65° and +20° of elevation when furniture or another actor blocks the face, keeps
the lens out of solid geometry and removes wild walls and ceilings for that shot only.
Every adjustment is written into the layout report.

## Staging rules learned the hard way

- **Hugs need a height difference** (scales ≥ 0.15 apart) and the receiver must face the
  other actor first (`stand` → `turn` → `open_arms` → `approach`).
- **Routes avoid furniture, not people**: never path between seated actors' knees.
- **A child's face during a hug is hidden.** Show the adult's face over the child's head,
  or break the hug into arm's length (`hold_shoulders`) for the child's reaction.
- **Turn the faces toward the open side** of the set (`head_turn` in hugs).
- **Close-ups need the face to point at the lens.** If the actor looks off at something,
  use `relative: face` or put the camera on that side.
- **Keep the story object in frame**: a counter above a head needs `mcu` or wider.
- **Do not cross the line** within a scene: QC warns `cut.axis` when two actors swap sides.
- **Something moves in every shot**: a push-in, a look, a blink is not enough for 3 s.

## Gate: `python3 scripts/studio.py layout SLUG`

Evaluates every frame exactly as it will render and fails on:

| Rule | Meaning | Usual fix |
| --- | --- | --- |
| `collision.set` | A body part is inside furniture or a wall | Change the mark, route or timing; check seat height |
| `collision.actor` | Two actors interpenetrate outside a declared contact | Use `approach` for embraces; open arms before the partner arrives; release in order |
| `feet.slide` / `feet.sink` | Planted foot moves or sinks | Do not teleport mid-shot; walking handles itself |
| `camera.solve` (error) | A close shot's face is blocked or out of frame | Change `side`, `height`, `size`, or restage |
| `film.variety` | Fewer than 3 shot sizes | Vary sizes |
| `prop.grip` | A hand is more than 7.5 cm off a held prop's grip | Move the holder closer or change the `spot` (a child's `carry` is lower than a table: use `chest`) |
| `prop.collision` | A prop is inside furniture or a person (the holder's arms are allowed), or a tool's end goes through a pot's wall | Restage the walk, raise the spot, or put it down somewhere clear |
| `sync.impact` | A strike out of order: the swing passes through the target before the hit, the target moves before it is hit or does not react on the impact frame, or the hit is silent | Change the swing plane or `arc`; never move the reaction by hand |
| `motion.pop` | Something jumps between two frames far more than on the frames around it (error); a warning when a gesture snaps in on purpose (blend under 2 frames) | Lengthen the blend, slow the walk (or make it `"run": true`, the message says when), fix the look target. A warning needs a note in the picture review |
| `prop.contact` | A use misses what it is for: the spoon's bowl out of the soup, the rim off the mouth, the spout not over the cup | Do what the message says (it names the move, e.g. "move mom 0.15 m to the left (to about [0.75, 1.40])"). Never tune a hand by numbers. |

Warnings (`collision.self` corners of an arm inside its own torso, adjusted cameras,
`cut.axis`) are listed for the director.

`--quick` checks every 2nd frame and skips `feet.slide` (it needs consecutive frames). Use it
while restaging; it is never recorded as the gate.

The full gate also writes the **shot report**, `renders/SLUG/reports/shots.txt` (and
`shots.json`): each shot at its storyboard moment, with who is on screen, how much of the frame
they fill, which way each face points, what blocks it, expressions and lines, and flags for empty
frames, hidden faces and backs of heads in close shots. It is the text twin of the storyboard
for reviewers who cannot see images (`kit/shotreport.py`).

### Repair: `python3 scripts/studio.py repair SLUG [--apply | --undo]`

Searches for small **mechanical** staging fixes for collision, foot and prop errors (`prop.contact`,
`prop.grip`, `prop.collision`; a solver's "to about [x, y]" spot is tried first): it moves a walk
target or a start mark (rings of 0.1-0.8 m, furniture-free spots only), widens an approach `gap`,
or changes a hug's contact point and height together. Each candidate is compiled and checked
over its scene; the smallest change that clears the earliest error group without adding new
kinds of error wins. It never touches lines, timing, expressions, looks, badges, cameras, the shot
list or which action happens. It proposes first (`renders/SLUG/reports/repair.json`), applies
only with `--apply` (logged in `episodes/SLUG/repairs.jsonl` and the history), and `--undo`
reverts the last repair field by field (fields edited by hand since are kept). The layout gate
is still the judge: run it after applying. Bounded by `--max-evals` (240 candidate plans); `--workers` (default 2) sets how many CPU processes check candidates in parallel, and `--max-seconds` (default 240) stops the search and proposes what it found. Each candidate is a full compile, so a search takes minutes: fix errors by hand first and use repair when stuck (in the benchmark, agents that waited on it were slower than agents that did not).

## Storyboard: `python3 scripts/studio.py board SLUG [--animatic]`

Renders each shot's key moment with Workbench in a few seconds and writes
`renders/SLUG/board/storyboard.jpg`, labelled with shot id, size, beat and line.
`--animatic` also renders every frame and cuts a scratch-sound animatic.

Build the board only after `layout` passes: a sheet from staging that has not passed QC is
printed with a WARNING and **cannot be approved** (a benchmark agent once judged such a sheet and
blamed the engine for a blank frame that layout would have flagged).

**Checkpoint.** The director looks at the sheet with the sound off and records it. If you
cannot view images, review from `reports/shots.txt` and say so in `--saw` and `--reviewer`:

```sh
python3 scripts/studio.py review SLUG board --verdict approve|revise \
    --saw "sh01-04 hook reads; sh09 is the back of Ava's head; sh16 crops HE MISSES YOU ..."
```

Look for: can the story be followed muted, are faces turned to camera on the important
lines, do counters read, are there backs of heads, foreground blocks or crops. `--saw` needs
12+ words with shot ids. A full render and `make` stop until an approving review matches the
current sheet; any change that changes the sheet voids it. `render --unreviewed "why"`
bypasses it and is logged as a manual intervention for the retrospective.
