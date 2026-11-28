# Retrospective: Biggest Liar

Episode `biggest-liar`, started 2026-11-27. One page, written by the producer when the film is
delivered (and kept up to date while it is made). The point is to measure whether the studio
generalises: **a new film should need fewer engine changes than the one before.** Fill every
`TODO`; write "none" when there was nothing. `python3 scripts/studio.py retro biggest-liar` refreshes
the measured section at the bottom from the gate history, the reviews and git.

## Verdict

Produced without modifying the core engine: no

Engine changes needed: 3, all small and all in behaviour no earlier film had used (sitting down
on camera, walking to a chair, holding hands). The one that mattered most: `sit` from standing
swept straight legs through the seat, so no actor could sit down on camera without failing the
layout gate. Down from 6 changes for Three Words, and none of the three was cast- or
set-specific code (Three Words' main problem).

## Engine modifications and why

- `kit/acting.py` (sit transition): the hips reached the seat (by 70 % of the move) before the
  knees bent (15-100 %), sweeping straight legs through the chair. The hips now follow the bend
  (`q = bend²`). The screenplay could not express it: any `sit` failed layout QC mid-motion.
- `kit/layout.py` (seat approach): a walk to a seat, and a sit, start 0.45 m x body scale in front
  of the seat centre; walking up and turning round there put shins into the chair (0.09 m for an
  adult, 0.12 m for a child). Now 0.35 m + 0.20 m x scale (0.55 m for an adult): the chair does
  not shrink with the actor. Shared by `walk to: SEAT` and `sit` (`_seat_approach`).
- `kit/acting.py` (`hold_hand`): allowed 0.08 m contact with the partner's arm, less than two
  clasped hands overlap, so every real clasp failed; now 0.15 m, as `hold_shoulders`.
- Tests: `Seating` (3 tests; the approach test fails on the old distance), and the film joins
  `FILMS`, so its layout must stay at 0 errors.
- Benchmark harness (not the engine): `bench.py` gained a Command Code (`cmd`) harness.

## New reusable assets and behaviours

- Shown to work: an actor walking to a chair and sitting down on camera; a child holding an adult's
  hand (child reaches, at about 1.3 m between them); a work-uniform wardrobe per scene; three
  counters in one frame; a counter changing because of a spoken line; the same location at two
  times of day in one film.
- Staging lessons (in `notes.md`): a close shot on someone who turns their head toward another
  actor shows a profile unless the camera is `"relative": "face"`; if the person they face is close,
  any camera in front lands inside that person, so come in from the side (`relative: body`, side
  about -70) or use a medium shot; "look at" a character behind the pair turns faces away in the
  last shot.

## Screenplay revisions

- Story gate: 76 s scratch length → cut a close-up (sh06), shortened n01 and n06, trimmed holds.
- Voice gate: Qwen3 "ryan" ran 15 s on an emotional instruct (calm instruct, new seed); "ate" heard
  as "eight" ("I already ate, bug"); "coat" as "code" ("jacket"); "Every one" as "everyone"
  ("Every single one"); "Four thousand" vs ASR's "4,000" (text now "4,000"); "ma'am" tokenised
  as "ma 'am" ("miss").
- Layout QC: 55 errors on the first pass → approach gap for Jay, Maya's walk-past rerouted wide of
  Dad's open arms, nurse off the cart, Dad's turn at the door after his walk, Dad walks to the
  chair's approach point, no turn in front of the chair, hand-hold side and spacing. Plus the three
  engine fixes.
- Storyboard review (3 rounds): profiles in six close shots → face-relative cameras; hook reframed
  on Jay; walk-past made a two-shot; final shot anchored to bodies.
- Picture review (preview): Maya's back to camera on her lie (sh20) and the back of her head on
  her reaction (sh21): the plan-level shot report called sh21 frontal, the render did not → sh20
  medium shot from the side, sh21 three-quarter close-up looking at the nurse. Final image: Dad
  looked back at Jay (behind them) → looks ahead.

## Quality-control failures

- The shot report said "face front" for sh21 when the render showed the back of a tilted-up head:
  looking straight up at your own counter pitches the head past what the report models. Only
  looking at the picture caught it.
- `hold_hand` with the wrong hand passed QC (left arm reaching across her own body at nothing);
  only the board showed that no hands met. QC checks collisions, not whether a contact gesture
  makes contact.
- The first Seating test passed on the old code (an actor standing still was fine); the bug was in
  walking up and turning round. Rewritten to reproduce the real move, it fails on the old distance.

## Manual interventions

None outside the studio commands. No `--unreviewed`. Every fix went through the screenplay or the
three kit changes above. Reviews were recorded by the director (Claude), who viewed images but did
not listen by ear (the ASR listening gate passed every line). The machine crashed once mid-work;
nothing in the episode was lost (the drafting script in the scratchpad was, so later edits were
made to `screenplay.json` directly).

## Production and rendering time

About 4 hours of wall clock for story to approved preview, including the crash, two extra review
rounds and benchmark runs sharing the machine. Preview render about 0.8 s/frame with the
benchmarks running (1,633 frames); only stale frames re-render after a small change. Final:
see the measured section.

## Measured

<!-- measured:start -->
_Generated by `studio.py retro`; edits here are overwritten._

History: 87 stage runs from 2026-11-27 22:39:59 to 2026-11-28 02:36:54.

| Stage | Runs | Passed | Failed | Total time | Last |
| --- | --- | --- | --- | --- | --- |
| story | 14 | 14 | 0 | 2.1 min | pass |
| voice | 3 | 1 | 2 | 8.1 min | pass |
| layout | 45 | 20 | 25 | 26.5 min | pass |
| board | 8 | 8 | 0 | 5.4 min | pass |
| review.board | 3 | 3 | 0 | 0.0 min | pass |
| render.preview | 3 | 3 | 0 | 40.3 min | pass |
| sound.preview | 3 | 3 | 0 | 18.0 min | pass |
| deliver.preview | 3 | 3 | 0 | 3.3 min | pass |
| review.picture.preview | 1 | 1 | 0 | 0.0 min | pass |
| render.final | 1 | 1 | 0 | 40.5 min | pass |
| sound.final | 1 | 1 | 0 | 1.5 min | pass |
| deliver.final | 1 | 1 | 0 | 1.8 min | pass |
| review.picture.final | 1 | 1 | 0 | 0.0 min | pass |

Render times: render.preview 1633 frames in 27.4 min (1.01 s/frame); render.preview 1633 frames in 11.7 min (0.43 s/frame); render.preview 1633 frames in 0.4 min (0.01 s/frame); render.final 1633 frames in 40.2 min (1.48 s/frame)

Quality-control failures: 27
- 2026-11-27 22:54:58 layout: {"errors": 4, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 22:56:05 layout: {"errors": 4, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 22:56:46 layout: {"errors": 7, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 22:57:24 layout: {"errors": 4, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 22:57:58 layout: {"errors": 4, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 22:58:42 layout: {"errors": 12, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 22:59:23 layout: {"errors": 12, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 23:00:13 layout: {"errors": 5, "error_rules": ["collision.actor", "collision.set"]}
- 2026-11-27 23:01:35 layout: {"errors": 2, "error_rules": ["collision.actor"]}
- 2026-11-27 23:06:29 layout: {"errors": 16, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-27 23:06:59 layout: {"errors": 4, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-27 23:07:59 layout: {"errors": 15, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-27 23:08:30 layout: {"errors": 6, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-27 23:11:53 layout: {"errors": 4, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-28 00:40:56 layout: {"errors": 4, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-28 00:41:25 layout: {"errors": 3, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-28 00:42:04 layout: {"errors": 4, "error_rules": ["collision.actor", "feet.slide"]}
- 2026-11-28 00:42:32 layout: {"errors": 1, "error_rules": ["feet.slide"]}
- 2026-11-28 00:42:58 layout: {"errors": 1, "error_rules": ["feet.slide"]}
- 2026-11-28 00:43:32 layout: {"errors": 1, "error_rules": ["feet.slide"]}

Screenplay versions seen by the gates: 37. Engine (kit) versions seen: 17 (the engine changed during production).

Recorded manual interventions (gate overrides): 0

Engine commits since production started:
- none committed

Uncommitted engine changes right now:
- `M scripts/kit/acting.py`
- `M scripts/kit/layout.py`

Reviews recorded: 5
- 2026-11-28 00:51:09 board: approve (Claude (Opus 5.5), director; viewed storyboard.jpg and shots.txt)
- 2026-11-28 01:28:33 board: approve (Claude (Opus 5.5), director; viewed storyboard.jpg and shots.txt)
- 2026-11-28 01:44:08 board: approve (Claude (Opus 5.5), director; viewed storyboard.jpg (sh26 tile enlarged) and shots.txt)
- 2026-11-28 01:48:46 picture.preview: approve (Claude (Opus 5.5), director; viewed frames.jpg and frames pulled from the mp4 at phone size; did NOT listen by ear (ASR listening gate only))
- 2026-11-28 02:36:53 picture.final: approve (Claude (Opus 5.5), director; viewed final frames.jpg and frames pulled from the final mp4; did NOT listen by ear (ASR listening gate only))
<!-- measured:end -->
