# Operator card

The one page you need to **run** the studio. To change the engine, read
[AGENTS.md](AGENTS.md) and [Agent_Docs/04-agent-guide.md](Agent_Docs/04-agent-guide.md) instead.

## The loop

Every command is `python3 scripts/studio.py COMMAND SLUG`. Exit code 0 = pass, 2 = a gate
failed (read its output), 3 = waiting for a review. Run them in this order; never skip one.

| # | Command | Passes when | When it fails, read |
| --- | --- | --- | --- |
| 1 | `new SLUG --title "..."` | creates `episodes/SLUG/` | — |
| 2 | `story` | structure, length, vocabulary are valid | its FAIL lines |
| 3 | `voice` | every line was recorded and understood | `unclear: [ids]` → respell with `"say"` on that line |
| 4 | `layout` | 0 errors on every frame | its `erro` lines; `renders/SLUG/reports/shots.txt` |
| 5 | `board` | the storyboard sheet is built | — |
| — | `legibility` | a lit still per shot under its `"show"` sentence (`renders/SLUG/preview/legibility.jpg`) | judge each: pass / weak / fail, restage the weak ones |
| 6 | `review SLUG board --verdict approve\|revise --saw "..."` | you approve; **needs layout to pass first** | — |
| 7 | `render --preset preview` · `sound` · `deliver` | all frames, mix and file QC pass | their FAIL lines |
| 8 | `review SLUG picture --preset preview ...` | you approve, with `--note CODE="..."` per artistic note | — |
| — | `status SLUG` | shows what is stale and why | — |

After **any** screenplay edit, run `layout` again before `board`: a sheet built from
staging that has not passed QC is marked with a WARNING and cannot be approved.

## Layout errors: what they mean and what to change

| Message | Cause | Change (in `screenplay.json`) |
| --- | --- | --- |
| `leo.torso inside 'bedside'` (collision.set) | the actor stands or walks to a spot inside furniture | the walk's `to`, or the scene `cast` start `at`, by 0.2-0.6 m away from it |
| `leo.torso inside ava.leg_r` (collision.actor) | two actors overlap | the walk's `to` (stop further away), an approach's `gap`, or a hug's `at`/`lift` |
| `feet.slide`, `feet.sink` | a planted foot moves or sinks | an actor jumps to a new place mid-shot: move them with a `walk` instead (walking plants feet itself) |
| `camera.solve: X blocks ava's face` | something is between the lens and the face in a close shot | `cam.side`, `cam.height`, `cam.size`, or move the blocker |
| `face out of frame` | the subject leaves the frame | `cam.size` wider, `cam.side`, or `cam.on` |
| shots.txt `subject X seen profile in a cu/mcu` | X turns their head to look at someone; the camera follows the body | `"relative": "face"` on that `cam`; if the person they look at is close, any front camera lands inside them: use `"relative": "body"` with `side` about ±70, or a wider size |

Fix errors by hand first: read the message, change the field, rerun `layout`. Most faults
take one edit each. If you are stuck, the studio can search for small mechanical fixes:
`studio.py repair SLUG` (proposes, changes nothing; **takes up to 4 minutes**, so give your
shell command at least 5) → `repair SLUG --apply` → `layout SLUG`. It only moves positions,
approach gaps and hug contact, fixes independent faults but not ones that depend on each
other, and can be undone with `repair SLUG --undo`.

## Screenplay quick reference

- Coordinates `[x, y]` are metres in the scene's set. A set's named marks and seats can be used
  instead of coordinates (list them with `python3 -c "import sys; sys.path.insert(0,'scripts'); from kit import sets; s=sets.load('SET'); print(s.marks, list(s.seats))"`).
- `cam.size`: `ecu cu mcu ms fs ws ews two ots insert`. `cam.on`: an actor, or two for `two`/`ots`.
- `cam.side`: degrees around the subject from the front of their face, + = toward the subject's left.
  For a `two`, 0 = square-on to the pair, on the side they face. Values near ±180 show the back of a head.
- `cam.height`: `eye low high top worm slight_high slight_low`. `cam.move`: `push pull drift static arc track rise push_fast`.
- Actions and expressions must be known names; the story gate lists the valid ones when one is not.
  `studio.py catalog [sets|actions|expressions|camera|sound|looks|voices|library]` prints everything a
  screenplay can use (with parameters as used in the finished films); `studio.py schema SLUG`
  checks a screenplay's structure.
- Hugs: give `with` and `dur`; contact point, lift and head turn default by the actors' heights.

## Props, clips, effects and presets (library)

`python3 scripts/studio.py catalog library` lists every model, clip, effect and cast preset.

```json
"cast": {"mom": {"preset": "mom_warm", "name": "Mom"}},
"props": {"pot": {"model": "soup_pot"}},
"scenes": [{"set": "kitchen_warm", "props": {"pot": "stove.burner_fl"}, "shots": [{"id": "sh04",
  "show": "Mom lifts the heavy pot off the stove.",
  "act": [{"who": "mom", "t": 0.0, "do": "pick_up", "prop": "pot", "spot": "chest"},
          {"who": "mom", "t": "+0.2", "do": "give", "prop": "pot", "to": "ada"},
          {"who": "mom", "t": 0.0, "do": "fx", "kind": "steam", "at": "pot.steam", "dur": 8},
          {"who": "ada", "t": 3.0, "do": "cheer", "dur": 1.6}]}]}]
```

| Error | Means | Change |
| --- | --- | --- |
| `prop.grip` | a hand is off the prop's handle: out of reach | stand closer (an R6 arm reaches ~0.4 m), or use spot `chest` |
| `prop.collision` with furniture | the carried or moving prop goes through it | lift with spot `chest`, approach square-on, step back before turning |
| `prop.collision` with a person | someone walks into the carried prop | route around it: people plus a held pot are ~0.6 m wide each side |
| `prop.contact` that names a spot ("to about [x, y]") | the solver's own answer | run `studio.py repair SLUG`: it tries that spot first, then rings round it, and proposes the change; `--apply` takes it |
| `sync.impact` | a strike is out of order (touches early, target moves early or not at all, silent) | change `swing`/`arc` or the striker's mark; reactions are automatic, never key them by hand |
| `motion.pop` (error) | a limb, head or prop jumps in one frame | do what the message says (a too-fast walk becomes `"run": true` or a longer `dur`); a warning means a gesture snaps on purpose: note it in the picture review |
| `prop.contact` | a use misses its target: spoon not in the soup, cup not at the mouth, spout not over the cup | do what the message says (it names how far to move whom, and to where); an R6 shoulder is ~0.5 m off the body's centre, so a pot in front of the chest is *across* the body from the right hand. Then look at `contacts.jpg` from `legibility` |
| CompileError "is not holding it" | put_down/give before pick_up | order the actions; check the prop's scene placement |
| CompileError "has no spot" / "hands must be" / "point must be" | a spot the hold cannot take (`mouth` is one-handed) or a typo | use a spot from the list in the message; tools take `point`, not `spot` |
| CompileError "props [...] are not declared" | a scene places a prop missing from the top-level `"props"` | declare it with a `model`, or fix the name |

A prop a scene does not mention is off stage in that scene: list it again in the next scene's
`props` (`{"held_by": "ada", "spot": "chest"}` to start it in someone's hands). Clips take
`"mirror": true` to use the other hand. Every shot should carry `"show"`: one sentence a muted
viewer must understand.

Short moves next to furniture: add `"direct": true` to the walk (navigation otherwise routes sideways).

## Look, light and sound (screenplay fields)

- `"look": "cinematic"` (top level): motivated key/rim/fill light on the faces per shot, shallow
  depth of field, haze in night and interior sets, motion blur, a film grade (warm highlights, cool
  shadows, glow, vignette) and one-word italic captions. Without it, films render flat as before.
  `"captions": "chunks"|"word"` overrides the caption style.
- Light switches: a set's named lights (`studio.py catalog sets` lists them) follow
  `"lights": {"ceiling": 1, "lamp": 0}` on a scene or a shot (0 = off, 1 = as built). Night
  presets start some lights off (the kitchen's `ceiling`).
- Sound effects: `{"who": "milo", "t": 0.1, "do": "sfx", "kind": "creak"}`; kinds (`studio.py catalog sound`):
  `creak`, `click` (light switch), `door`, `thunder`, `lever`, `match`. Prop pick-ups, hand-overs and put-downs make their own sound. Ambiences include `house_night`; moods include `sneak`.
- Inserts frame a set point, not an actor: `{"size": "insert", "at": "cake", "yaw": 0,
  "dist": 0.55, "height": "slight_high"}`. A floor point needs `height` high; "low" is under the floor.
- Hair styles: `messy swept spiky short long wavy bob pigtails bun bald_sides` (layered locks).
- Seats at a table: nobody can sit down at one on camera (the approach point is under the top);
  place the actor on the seat at the scene start, or keep them standing.
- Weather (scene field): `"weather": "rain"|"storm"|"snow"|"dust"|"embers"` or
  `{"kind": "snow", "amount": 0.5}`. Outdoors it fills the camera area; indoors it falls only
  outside the room, so it shows through the windows. Dust motes in a sunbeam, embers by a fire.
- Fog and beams (scene fields): `"fog": {"size": [70, 16, 7], "density": 0.12, "path": [[0, x, y, z],
  [1, x, y, z]]}` moves a soft fog bank along the path over the scene (times are fractions of the
  scene; add a middle point to make it stop, then roll back). `"beam": {"at": "lamp", "speed": 40}`
  turns a lighthouse beam round a set point (`lamp` on `lighthouse_point`, `far_lamp` on `harbour`).
- Practicals glow with their light: switching `"lights": {"lens": 1}` on a shot also lights the lens
  glass; `{"lighthouse": 0}` darkens the lighthouse. Sound effects added: `thunder`, `lever`,
  `match`; ambiences `harbour`, `storm`, `storm_inside`, `tower`, `lamp_room`.
- Places: `studio.py catalog sets` lists every set with its times of day, marks, seats and points.
  The coast: `harbour` (village quay, pier, boats, Mom's house nearest the water, Mrs. Pell's
  empty garden), `lighthouse_point` (the tower, the keeper's cottage, Brand's rocks, the village
  across the bay), `keeper_room`, `tower_stair`, `lamp_room`, `ada_bedroom`; times `dusk`,
  `storm`, `night`, `dawn`. The houses: `house_hall`, `house_living`, `house_kitchen` (night).
  Named practicals you can switch include `stove`, `lantern`, `nightlight`, `lens`, `wall_lantern`,
  `lamp0..4` (harbour street lamps), `pier_lamp0..3`.

## Reviews

Look at `renders/SLUG/board/storyboard.jpg` (and the movie and `frames.jpg` for the picture
review). **If you cannot view images**, read `renders/SLUG/reports/shots.txt`, which lists every
shot's framing, who is visible and facing where, and flags empty frames, hidden faces and
backs of heads. Review from it, and say so in `--saw` and `--reviewer`. It measures the plan,
not the picture: it cannot judge lighting, composition or emotion.

## Never

- Edit `scripts/`, `studio/`, docs, tests, other episodes, `reports/status.json` or any
  `.blend`. Fix things in `episodes/SLUG/screenplay.json`.
- Pass `--unreviewed` or `layout --quick` off as the gate.
- Claim you looked at, or listened to, something you did not.
- Post anything anywhere.
