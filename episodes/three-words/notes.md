# Three Words — production notes

**Logline.** In a town where your last words float above your head, a boy who stopped
talking after telling his sister he hates her follows her one night and learns where she goes.

Made on 2026-11-26 as the studio's second film, to test that the setup makes different
films and not just One Hug Left. Brief: 60 s ± 5, 4 locations (all from the existing set
library), 3 leads + 4 extras, narrated by Leo as an adult, 5 spoken lines.

## Gates (recorded by the tools)

- Story: 0 errors; 4 locations, 22 shots (19.8/min), 7 beats, 10 lead expressions, 111 wpm, 66.7 s.
- Voice: 17 takes (Qwen3 Aiden for Leo, child Leo +2.5 st; Kokoro af_heart for Ava, af_sarah for Mom).
  n03 was heard as "Mindset, I hate you" → `say: "Mine said... I hate you."`; then all 1.00.
- Layout: 0 errors over 1,604 frames after six restaging passes (35 → 0): Leo's legs through the
  armchair on stand-up, Leo walking through the bed foot and between seated knees, the final hug
  interpenetrating (heights too close, Ava not facing Leo), Ava's body blocking Leo's face in sh04.
- Preview: every line understood through the mix (1.00); −14.2 LUFS; 18.8 cuts/min, median shot
  2.9 s, mean motion 3.38, no frozen seconds, first-second motion 0.74 (below the 1.0 target).

## Director's review (agent, from the storyboard, contact sheet and single frames)

Fixed during production from the storyboard: the reveal shot (sh16) originally framed Ava's
bowed head from above and cut off "HE MISSES YOU"; sh04 and sh20 were shot from behind Ava
(long hair, no faces); sh09 showed the side of Leo's head.

Open notes for the next pass:

- sh18 0:51–0:53 — Leo says "I love you, Ava" with his back to the camera. Layout: camera on
  Leo's face side (side ≈ 140 on the two-shot or a CU on Leo), retest.
- sh16 0:46–0:48 — a blurred bed fills the lower half of the frame. Layout: raise the camera
  (`height: slight_high`) or move it off the bed's side.
- Ava's long hair has a lock tip that pokes up through her counter. Design: shorten the top locks.
- The hook opens on a slow push: first-second motion 0.74 < 1.0. Start Sam already running.
- sh22 the final hug is small in the wide; consider an MS before the pull-out.
- Nobody has listened to the mix by ear or watched it on a phone yet.

## 2026-11-28: engine motion fixes

The walk's opening turn now takes longer for bigger turns (a 180 used to take 0.35 s). Ava turns
round more naturally at the start of her walk to the door in sh10, so at the old camera key
moment the door hid her face. `sh10.cam.key` = 0.4 (one field) clears it; the layout gate passes.
