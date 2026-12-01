# Reference reels

Third-party Roblox story reels the studio's format was studied from. The videos stay local
(git-ignored) and are never reused in our films; only the lessons are.

What we took from them is written into the handbooks. All ten were transcribed and broken down
in Nov 2026, one card per reel: [reel-breakdowns](../studio/reel-breakdowns.md).

- story shape (two-sentence hook, nine story engines, catalogue/ladder/clue/mentor line in the
  middle, six ending types, the send/argue/rewatch test): [01-story](../studio/departments/01-story.md)
- pacing numbers (13–41 cuts/min, median shot 1.3–4.2 s, no frozen seconds):
  [`studio/quality-bar.json`](../studio/quality-bar.json), checked by `scripts/video_audit.py`
- captions (1–3 bold outlined words, highlighted active word, lower middle):
  [05-post](../studio/departments/05-post.md)

To measure a reel against the bar: `python3 scripts/video_audit.py "guides/<file>.mp4"`.
