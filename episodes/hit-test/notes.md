# Hit Test: director's notes

Engine test for strikes (2026-11-29), not a film. Asked for by the creator: "someone hitting a ball
and in animation actually hitting the ball and not the grass", with verification that everything is
aligned and smooth.

Set `backyard_day` (library models: fence, oak, bushes, flower beds, bench, a batting tee). Cast
`boy_kai`, `hero_nova`. Props `bat` (baseball_bat), `ball`, `dummy` (training_dummy).

| Shot | Show | What is checked |
| --- | --- | --- |
| sh01 | A boy lines up a ball on a tee | the bat's ready stance stays out of the grass and clear of the tee |
| sh02 | He swings and the bat smacks the ball off the tee | `prop.contact`: the bat's sweet spot touches the ball on the impact frame; `sync.impact` |
| sh03 | The ball sails across the lawn and bounces off the fence | the ball's flight starts on the impact frame, bounces on the lawn, rebounds off the fence |
| sh04 | A superhero squares up to a training dummy | the camera solver now treats big props as face blockers |
| sh05 | Her punch lands on the target and the dummy rocks back | fist on `dummy.chest` on the impact frame (she leans in 2 cm); the dummy rocks away |
| sh06 | She grins as the dummy settles | the camera moved 24 degrees to keep the dummy off her face |

## What the scene taught the engine

- A bat held point-out with the arm hanging is 17 cm into the lawn: QC now checks held tools against
  the floor. Kai's ready stance (arm forward-right) was chosen from five candidates by QC.
- A flat side swing carries a long bat through the batter's own legs: side swings wind up high, come
  down through the hit and finish at shoulder height.
- A right-handed level swing sends the ball to the batter's left: stage the batter so his left faces
  where the ball should go.
- Returning to the ready stance clipped the tee and the batter's head: QC caught both.
- The dummy's bounding box (0.6 m wide, from its base) made false collisions: props now use their
  model's `collide` boxes.
- A punch 2 cm short gave no advice: hints now speak from 1 cm, and the solver leans into the blow.
- The rocking reaction first tipped the dummy towards the hero: fixed and tested.

Layout: 0 errors (1 warning: Nova's arm crosses her torso in the punch, the R6 look). `contacts.jpg`
shows the bat on the ball and the fist on the dummy at their impact frames.

Rebuild: `python3 scripts/studio.py layout hit-test` and `python3 scripts/studio.py legibility hit-test`.
