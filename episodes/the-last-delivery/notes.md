# The Last Delivery

Director's notes, review decisions and open issues go here.

## Brief (creator, 2026-11-30)

50–60 s, cinematic, sunset, a reusable town. A delivery boy's last parcel before sunset: a cat
crosses, he brakes, the parcel flies into a slow garbage truck, he chases it on foot, catches it
at a traffic light, delivers it to an old woman (her grandson's handmade birthday gift), then gets
another delivery notification. Mostly visual, minimal dialogue. Deliver screenplay, storyboard,
preview, final, retrospective. **Creator's decisions:** small generic engine additions are
allowed; stop at the preview (no final render while the tool is being tested).

## Writer: the story against the method

- Not a "world rule" story (the brief is the creator's own design); the method's other parts
  still apply: a plant ("Last delivery before sunset"), a turn (cat → parcel gone), a person who
  seems wrong is light here (the cat), a reveal (the cat is Mrs. Rose's), a costly choice (he
  leaves his bike in the road to chase the parcel) and a button that echoes the plant
  ("Last delivery." as the next order pings).
- Dialogue: 11 short lines, 29 words a minute. The picture carries the story; every shot has a
  `show` sentence.
- Continuity decisions: the bike is abandoned on the main street (sh09) and never comes back:
  he walks the rest, and walks home in sh26. The cat that darts out in sh05 is the same prop on
  Mrs. Rose's doorstep in sc4/sc5. The parcel travels basket → truck lip (sc1) → truck lip
  (sc3, attached from the scene start) → his hands → hers. The truck keeps the same lane.
- Gift: the library has no "handmade gift"; the handwritten letter (`open_letter`) is the card,
  hidden inside the parcel until she lifts it out.

## Director: staging plan

- sc1 main street, near lane (y = -1.8) heading +X. Sam rides at 2.2 m/s, the truck ahead at
  1.2 m/s; the cat darts across at x = 9.6 from the park bush; Sam brakes to a stop with his
  front wheel 1 m short of its path; the parcel launches mid-brake and lands on the truck's rear
  lip 1 s later (aimed where the lip will be when it lands); the truck then speeds up to 4 m/s.
  Rides are chained with `ease: none` so the speed never jumps at a cut; the brake is `ease: out`.
- sc2 park: one long run along the path; the old man on the bench is the reaction shot.
- sc3 junction: red light (set light `signal_red`), truck rolls to the stop line; Sam runs in and
  takes the parcel off the lip; green light, truck pulls away.
- sc4/sc5 the cottage: she has been waiting at the door (doors cannot open, so she starts there).
  The next order is shown as an overhead badge ("NEW ORDER") with a phone ding: a phone screen
  cannot show text.

## Open issues

- (filled in as the gates and reviews report)

## Director: re-staging pass (2026-12-01, after the creator's notes)

Creator's notes on the preview: rigid motion (wheels still, the brake unreadable, the cat
lacking), empty frames, a static camera, few effects, a letter held in Mrs. Rose's face.
Engine work that answered them (see `studio/departments/03-layout-animation.md`): turning
wheels, a skid that locks the back wheel with dust, nose dip and rider lurch; plants that sway;
`stroll`; camera `orbit`/`crane_*`/`dolly_zoom`/`whip`/`pov`, `shake`, `rack`; frame cheats
and film dressing; `studio.py blocking`; QC `prop.face` and prop-through-prop.

Screenplay changes:
- sh06 (the brake) is now a wide, low side `track` of the bike with a `shake` on the skid: the
  locked wheel, the dust, the parcel leaving the basket and the lurch all read. The shock face is
  carried by sh08, now a `dolly_zoom` (the realisation).
- sh18 opens the cottage with `crane_down`; sh26 ends on `crane_up`.
- Cheats: lamp post (sh01 fg), pine (sh10 bg), flower bed (sh12 fg), trash can + street sign
  (sh15), bush (sh18 fg). Film dressing at the cottage: pine, lamp post, trash can, oak.
- The card (sh21, sh24) is read at chest height (engine `read` spot lowered).

Open: sc4's cameras all stand on the path looking at the door (see `reports/blocking/sc4.png`):
the garden and street are never seen. The cat is still a sliding prop (no walk cycle).
Expressions, more motion clips and VFX layers are the next pass.

## Director: motion, faces and effects pass (2026-12-01, items 3, 5 and 6)

- **The cat walks.** It is now a rigged four-legged model (`kit/creature.py`): in sh05 it gallops
  across the road on its own legs (the old `hop` is gone; speed lines follow it automatically). On
  the doorstep (sc4, sc5) it is placed sitting and watching Sam (`"pose": "sit", "look": "sam"`),
  moved 0.2 m off the cottage wall because its haunches swing back when it sits. In sh24 it grooms;
  the insert now frames `cat.head` (the old centre point put the focus on its belly).
- **Bodies.** The chase runs (sh09, sh10, sh15) use the `sprint` style; the walk up the path
  (sh18) and home (sh26) use `tired`. Sam double-takes at the cat in sh24 (the clip leaves the hands
  on the parcel). sh25: a `sigh` as the new order lands.
- **Faces.** sh07 `gasp`, sh08 `realise` (wet wide eyes, dread lines), sh11 determined with sweat,
  sh17 `relieved`, sh18 `exhausted`, sh21 Mrs. Rose `touched`.
- **Effects.** `"vfx": "auto"`: "!" on the brake (sh06), on the old man (sh12), the officer (sh15) and
  the double take (sh24); a sweat drop on the relief (sh17); a whoosh trail behind the flying parcel
  and dust where it lands. `"mark": false` keeps the "!" off sh07, sh08 and sh25 (one per beat).
- **Air.** Every scene has an atmosphere layer: dust and leaves on the street, leaves in the park,
  dust at the crossing, dust, petals and sun shafts at the cottage, fireflies at the end.

Still weak: the dread lines of `realise` are mostly under Sam's fringe and cap; the grooming cat
reads as "looking down" more than "licking a paw" at phone size. Both seen on stills only; the
film has not been watched in motion.
