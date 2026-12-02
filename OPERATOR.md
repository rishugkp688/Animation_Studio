# Operator card

The one page you need to **run** the studio. To change the engine, read
[AGENTS.md](AGENTS.md) and [Agent_Docs/04-agent-guide.md](Agent_Docs/04-agent-guide.md) instead.

## The loop

Every command is `python3 scripts/studio.py COMMAND SLUG`. Exit code 0 = pass, 2 = a gate
failed (read its output), 3 = waiting for a review. Run them in this order; never skip one.

| # | Command | Passes when | When it fails, read |
| --- | --- | --- | --- |
| 1 | `new SLUG --title "..."` | creates `episodes/SLUG/` | — |
| 2 | `story` | structure, length, vocabulary are valid; every pictured word a line says is staged | its FAIL lines (`picture:` → stage it, or `"not_shown"`, below) |
| 3 | `voice` | every line was recorded and understood | `unclear: [ids]` → respell with `"say"` on that line |
| 4 | `layout` | 0 errors on every frame | its `erro` lines; `renders/SLUG/reports/shots.txt` |
| 5 | `board` | the storyboard sheet is built | — |
| — | `blocking` | floor plans per scene + how full each frame is (`renders/SLUG/reports/blocking/`) | `!` lines: empty or flat frames → dress the set, add a `"frame"` cheat, or find an angle with the world behind |
| — | `legibility` | a lit still per shot under its `"show"` sentence (`renders/SLUG/preview/legibility.jpg`) | judge each: pass / weak / fail, restage the weak ones |
| 6 | `review SLUG board --verdict approve\|revise --saw "..."` | you approve; **needs layout to pass first** | — |
| 7 | `render --preset preview` · `sound` · `deliver` | all frames, mix and file QC pass | their FAIL lines |
| 8 | `review SLUG picture --preset preview ...` | you approve, with `--note CODE="..."` per artistic note | — |
| — | `status SLUG` | shows what is stale and why | — |
| — | `metrics SLUG` | authoring effort, blocking and QC numbers as JSON (`renders/SLUG/reports/metrics.json`) | — |

After **any** screenplay edit, run `layout` again before `board`: a sheet built from
staging that has not passed QC is marked with a WARNING and cannot be approved.

## Layout errors: what they mean and what to change

| Message | Cause | Change (in `screenplay.json`) |
| --- | --- | --- |
| `leo.torso inside 'bedside'` (collision.set) | the actor stands or walks to a spot inside furniture | the walk's `to`, or the scene `cast` start `at`, by 0.2-0.6 m away from it |
| `leo.torso inside ava.leg_r` (collision.actor) | two actors overlap | the walk's `to` (stop further away), an approach's `gap`, or a hug's `at`/`lift` |
| `feet.slide`, `feet.sink` | a planted foot moves or sinks | an actor jumps to a new place mid-shot: move them with a `walk` instead (walking plants feet itself). During a whole-body clip (stumble, kneel, jump...) the clip's `plant` says which foot stays: `"plant": "l"` on the action plants the other one |
| `creature.feet` | an animal's paw that is down slides, or its paws are in or over the ground | the animal's `at`/`to` z (leave it out: it stands on the floor), or a slower `speed`; never key paws by hand |
| `creature.collision` | an animal walks through furniture or a person | route its `move` round them (another `to`, or a later `t`) |
| `prop.float`, `prop.sink` | a prop set down hangs in the air or sits in the floor | put it on a set point (`"on": "table.surface"`) or leave out z (it lies on the floor) |
| `continuity.place` | a prop left in a place is somewhere else the next time that place is on screen (error); people jump between back-to-back scenes in one place (warning) | start the scene with the prop where it was left; if it really was moved off screen, say so: `"props": {"parcel": {..., "moved": "she tidied it away"}}`. A scene that picks up a little later says `"later": "why"` |
| `continuity.hold` | someone holds a prop at a cut, and the next scene (same place, straight after) opens with it put down or gone | start that scene with it held (`"held_by"`), or show it put down, or mark the scene `"later": "why"` |
| `cut.direction` (warning) | someone travels left to right before a cut and right to left after it | keep `cam.side` on one side of their path, or cut through a neutral shot (them walking toward or away from the lens); otherwise note it in the picture review |
| `camera.solve: X blocks ava's face` | something is between the lens and the face in a close shot | `cam.side`, `cam.height`, `cam.size`, or move the blocker |
| `face out of frame` | the subject leaves the frame | `cam.size` wider, `cam.side`, or `cam.on` |
| `prop.face: X holds card over their eyes` | a held prop sits in front of the holder's face (a letter read at eye level) | a lower spot (`chest`, `carry`) or `out`; one hand (`"hands": "r"`) for a narrow prop |
| `prop.face: prop P hides X's eyes from the camera` | a held or resting prop is between the lens and a subject's eyes | `cam.side`/`cam.height`, or move the prop or the actor |
| `prop.collision: prop A inside prop B` | two props pass through each other | move one; to carry one in another use scene props `{"in": ...}` or a move's `onto` |
| `attention.lost` (warning) | the shot's `intent.attention` is out of frame, hidden, or far from any composition point at the key moment | `cam.side`/`size`/`key`, or `cam.on` the person the shot is about; check the intent names the right target |
| `attention.competes` (warning) | something larger or faster on screen pulls the eye from the target | if it belongs, add it to the intent's `"with": [...]`; otherwise time it out of the shot or frame tighter |
| `frame.lookroom`, `frame.headroom` (warnings) | a person looks into the near frame edge; a full/wide shot cuts the head | `cam.side` the other way, or `cam.lead`; a wider size or `height` |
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
- `cam.height`: `eye low high top worm slight_high slight_low`. `cam.move`: `push pull drift static arc track rise push_fast`,
  and for motion that reads: `orbit` (`arc`: degrees round the subject, default 40), `crane_down` (a reveal from high:
  opening shots) / `crane_up` (lift away: endings), `dolly_zoom` (the realisation: the world stretches behind a face),
  `whip` (fast pan to `"to"`: an actor or point, at `whip_at` s; focus follows). `cam.size: "pov"` with `on` (whose eyes)
  and `at` (what they look at). `"shake": 1.2` (s into the shot) or `{"at", "amp", "dur"}` for an impact;
  `"rack": {"to": "cat", "at": 0.8}` pulls focus. Show actions where they happen: a brake is a wide side `track`
  of the bike with a `shake`, not a close-up of the face.
- **Fill the frame.** Film-wide set dressing: top-level `"dress": {"granny_house": [{"model": "lamp_post", "at": [2.4, -3.4],
  "yaw": 0}]}` (it becomes part of the set: paths and QC see it). Per-shot cheats a director adds for one angle:
  shot `"frame": [{"model": "bush_round", "place": "fg_left"}]`, places `fg_left fg_right` (near the lens at the frame's
  edge: depth) and `bg_left bg_right bg_centre` (behind the subject: life). A cheat is placed where it fits (never in a
  path, a wall or between the lens and a subject's eyes); one that cannot is left out with a note in `blocking`.
- Background life: `{"who": "passer", "do": "stroll", "between": [[x, y], "mark"], "dur": 12, "pause": 0.8}` walks back
  and forth, glancing about, and never starts a leg it cannot finish in `dur`. Trees, bushes and flowers outdoors sway
  by themselves (a set element or `dress` item may set `"sway": false` or degrees).
- **Walk styles**: `"style"` on a walk or run (`tired sad happy proud hurried sneak limp heavy sprint`), or a
  default for a character with cast `"walk_style"`. A run never takes a longer stride than normal.
- **Whole-body moves** (library clips): `jump`, `startle`, `stumble`, `double_take`, `pant`, `head_scratch`,
  `lean_wall`, `sit_ground`, `lie_down`, `fall_get_up`, `skid_stop`, `sigh`, `peek`, `fist_pump`.
- **Faces** mix layers: `"expr": {"base": "sad", "brows": "angry", "extra": "tears+blush", "size": 0.8}`
  (`studio.py catalog faces` lists eyes, brows, mouths, extras, pupils). New named faces include `ugly_cry`,
  `gasp`, `horror`, `realise`, `nervous`, `embarrassed`, `furious`, `confused`, `excited`, `in_love`,
  `exhausted`, `relieved`, `touched`. Eyes dart, a change of face happens inside a blink.
- **Effects that follow the action**: top-level `"vfx": "auto"` adds a comic mark on a change of face (! ? sweat
  drop, anger mark, hearts), a trail behind anything flung, dust where it lands and speed lines on fast movers
  (`{"auto": true, "off": ["marks"]}` turns kinds off). `"mark": "!"` on an act adds one by hand; `"mark": false`
  keeps the automatic one off that act.
- **Animals**: the `cat` prop walks, trots and gallops by its speed (`move` with `dur` or `speed`, no `hop`);
  `{"who": "cat", "do": "sit"|"lie"|"groom"|"crouch"|"stand"|"look", "at": ...}`; place it with `"pose": "sit"`.
  Frame an insert on `"at": "cat.head"`.
- Actions and expressions must be known names; the story gate lists the valid ones when one is not.
  `studio.py catalog [sets|actions|expressions|faces|camera|sound|looks|voices|library]` prints everything a
  screenplay can use (with parameters as used in the finished films); `studio.py schema SLUG`
  checks a screenplay's structure.
- Hugs: give `with` and `dur`; contact point, lift and head turn default by the actors' heights.
- Bicycles (prop with `"model": "bicycle"`): start a scene riding with cast `{"at": [x, y], "yaw": 90, "rides": "bike"}`,
  or `{"do": "mount", "prop": "bike"}` beside a parked one. `{"do": "ride", "to": [x, y], "dur": 2.6, "ease": "none"}`:
  `ease` is `both` (start and stop), `in`, `out` (brake; `"skid": true` adds the squeal) or `none` (cruise). Chain
  rides across cuts with `none`, ending on `out`, and keep metres/second equal so the speed never jumps. `"bell": 0.3`
  rings the bell. `{"do": "dismount", "to": [x, y]}` leaves the bike parked upright where it stopped. Legs pedal and
  hands hold the bars by themselves; wheels turn with the distance rolled. A `skid` brake locks the back wheel, kicks
  up dust, dips the bike's nose and throws the rider forward (`"dust": false` to leave the dust out).
- Props that move by themselves: the prop is the `who`: `{"who": "truck", "t": 0.0, "do": "move", "to": [x, y], "dur": 4,
  "ease": "none", "sfx": "truck"}`. `arc` (metres up mid-flight), `spin` (degrees), `hop`/`hop_hz` (a trot bounce for a
  sliding animal), `yaw` (end heading), `onto: "truck"` (rides on that prop afterwards). A `to` naming a prop point
  (`"truck.lip"`) is met where it will be on arrival. `{"who": "truck", "do": "stop"}` freezes it.
- A prop inside or on another from a scene's start: scene props `{"parcel": {"in": "bike", "at": "basket"}}`. Without
  `at` it sits at the carrier's centre (hidden inside a box, ready to be lifted out with `pick_up`).
- Sounds added: sfx `bell`, `brake`, `meow`, `ding`, `thump`; `truck` as a prop move's `sfx` (lasts the move);
  ambience `town`. Riding makes its own tyre noise.
- The town (all `sunset`): `town_street` (shops, park across the road, near lane y = -1.8 heading +X, mark
  `cat_bush`), `town_park` (path along X, benches with seats `bench0.seat0`...), `town_crossing` (traffic light:
  `"lights": {"signal_red": 0, "signal_green": 1}` per shot; stop line at x = -5.4), `granny_house` (marks `door`,
  `doorstep`, `gate`, `kerb`). Doors do not open: start the person at the door.

### Cues, knocks, throws and reactions (engine roadmap phase 6)

- Time a sequence from one event, never from absolute times: give the action that starts it
  `"cue": "skid"`; then `"t": "@skid.brake-0.05"`, a shake `{"at": "@parcel.land", "amp": "auto"}`
  or a move's `"sfx_at"` hang off it. Moments: `start end arrive brake contact release land impact
  catch bounce` (`@skid` alone is the start). `{"cue": {"lands": "land"}}` names one moment. Cues
  live in one scene; using one before it is emitted (or a typo) is a compile error that lists the
  known cues. Retiming the cueing action moves everything hung off it.
- `{"who": "kid", "do": "throw", "prop": "ball", "to": "dad", "cue": "toss"}`: thrown from the
  right hand; caught in the catcher's hands (`to` a person) or landing at a point. `speed`, `arc`.
- `{"who": "bucket", "do": "knock", "by": "kid", "cue": "crash"}`: the prop stays put until the
  first frame `kid` reaches it, then topples, slides or bounces (`"as"` to choose) off to the side
  it was struck on. Route the runner's path through it; "never touches it" means it misses.
- `{"who": "oldman", "do": "react", "to": "@crash"}` (or `"to": "cat"` for a near miss): the
  reaction (look, flinch, startle, stumble, cower) is chosen from distance, force and posture
  (seated people never stumble); `"as"` overrides. Or `"react": ["oldman", "vendor"]` on the
  action itself. Worked example: `tests/lab/chase.json` (`studio.py lab chase`).

### Time: rewinds, costume changes, appearances (The Man Who Could Rewind Time)

- `{"who": "ethan", "t": 0.9, "do": "rewind", "span": 10, "dur": 1.6, "except": ["shadow"], "cue": "rw1"}`:
  everything on stage in the set plays the last `span` s backwards over `dur` s of screen (people,
  props, vehicles, extras, effects, outfits, clockwork, the town's sound, the score), then the world
  re-runs its own past. The presser (and what he holds, and anyone in `"free"`) starts again where he
  stood: give him new actions from `"@rw1.end"`. `except`: beings outside time (never reversed, never
  reset). A re-running extra given a new action is a compile error (list it in `free`). History before
  the scene's first frame is the scene's start (the plan notes it). The picture drains to a cold grey
  in the window by itself.
- `{"who": "ethan", "do": "wear", "outfit": "stained"}`: change into another outfit from the cast's look
  mid-scene (a rewind undoes it). `{"who": "shadow", "do": "place", "at": [x, y], "yaw": 90}` or
  `"off": true`: appear or vanish between two frames (use it where the camera does not see the move).
- Library: `pocket_watch` (its hands run backwards in world time; `"variant": {"cracks": 3}`),
  `coffee_cup`, `city_bus`, `market_stall` (`stall.surface`), `wooden_crate`, `puddle`, `fountain`;
  effect `splash` (set `color`); cast preset `shadow_tall` (faceless). A model's `spin` part with
  `"rate"` (deg/s) turns in world time (clock hands, fans).
- Sets: `town_square` (fountain plaza, road along the south), `town_alley` (narrow, lamps
  `alley_lamp0..2`), and every town set now has `afternoon`, `sunset`, `dusk`, `night`.
- Shot/scene `"grade": {"exposure": -0.2, "saturation": 0.5}` (`-12` exposure is a cut to black).
  Light levels per shot may be timed `[[0.3, 0], [1.1, 1]]` or `"flicker"`.
- Sound: sfx `tick`, `ticking`/`ticking_fast`/`heartbeat` (with `"dur"`), `whisper`, `rewind_click`,
  `clang`, `lamp_off`, `sting`, `heavy_step`; ambiences `town_dread`, `alley`, `silence`; music moods
  `playful`, `distort`, `dread`, `chase`.

### Intent, mood and dressing (engine roadmap phases 2, 3, 5)

- Shot `"intent": {"purpose": "react", "attention": "rose", "feel": "intimate", "space": "dense"}`:
  purposes `establish follow reveal react insert isolate connect transition climax`; feels `calm
  tense intimate lonely chaotic joyful epic`; space `dense open negative`. With an intent, `cam`
  is optional: whatever `cam` leaves out (size, height, side, lens, move, key, an insert's `at`,
  `yaw`, `dist`) is derived; anything written wins. `"with": [...]` names things that may move in
  frame. `space: negative` (or purpose `isolate`, or `"hold"`) excuses empty/flat/still notes.
  `python3 scripts/studio.py catalog intent`.
- `"mood"` on an action (from its time) or a cast member (from the start): `joy grief dread anger
  shame pride exhausted determined shy neutral` (+ every old walk style). It colours posture,
  later walks (a walk with no `style` walks in the mood), gesture size and breathing.
  `{"base": "grief", "head": 0.5}` adjusts one. `catalog acting`.
- On a gesture or clip: `"mask": "upper" | "arms" | "arm_r" | "head" | ["arms", "head"]`,
  `"intensity": 0.6`, `"tempo": 1.5`, `"priority": 2`. A whole-body clip played while walking,
  running or riding plays on the upper body by itself.
- `"dress": {"town_street": {"density": "sparse|normal|busy", "seed": 3}}` dresses the set's
  zones from the library's placement rules (no coordinates), keeps paths and sightlines clear and
  adds a foreground piece where the intent allows (`"foreground": "off"` to stop it).
  `"life": {"walkers": 2, "sitters": 1}` adds background extras (off by default). The old list
  form still works. `catalog dressing` lists zoned sets; `catalog library --affords sit --zone sidewalk`
  queries models.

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
`props` (`{"held_by": "ada", "spot": "chest"}` to start it in someone's hands); a prop left
somewhere stays there for the next scene in that place (QC `continuity.*`), and a scene that
picks up a little later in the same place says `"later": "why"`. Clips take
`"mirror": true` to use the other hand, and whole-body clips `"plant": "r"|"l"|"rl"` to choose
the foot that stays down. Every shot should carry `"show"`: one sentence a muted
viewer must understand.

Short moves next to furniture: add `"direct": true` to the walk (navigation otherwise routes sideways).

**`picture:` (story gate).** A line names something (`studio/picture-words.json`: people,
places, objects, time of day, weather, actions, effects) that none of its shots stage. Stage it:
put the person in the scene's `cast`, use the set or time that has it, add the prop, the action
(`run`, `eat`, `pour`...) or the effect. If the miss is on purpose, waive it on the line:
`{"id": "n07", "who": "leo", "text": "She never smiled.", "not_shown": {"smiled": "Negation: her cold face is the picture."}}`.
A waiver never makes the voice, layout or render stale.

**`hook.motion` (layout warning).** Nothing big moves on screen in the first second: nobody in
frame travels half their height, no prop flies 0.7 m, no big effect fires (thresholds:
`studio/quality-bar.json` `scene.hook`). A face change or a camera push on a still person does
not count. Start the hook mid-action (someone runs into frame, falls, a thing crashes), or
answer the warning in the picture review.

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
- Weather and atmosphere (scene field): `"rain"|"storm"|"snow"|"dust"|"embers"|"leaves"|"petals"|"ash"|
  "fireflies"|"shafts"`, `{"kind": "snow", "amount": 0.5}`, or a list of layers: `["dust", "leaves", "shafts"]`
  (`shafts` are soft light beams along the scene's sun). Give every scene at least one layer. Outdoors it fills the camera area; indoors it falls only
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
