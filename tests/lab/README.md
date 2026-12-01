# Motion lab

Micro screenplays (a few seconds, one set, one or two actors) that each isolate one behaviour.
They are compiled to a plan and measured by layout QC, with no Blender and no voice:

```sh
python3 scripts/studio.py lab              # list fixtures
python3 scripts/studio.py lab walk         # compile + QC one (report: renders/lab/walk/report.json)
python3 scripts/studio.py lab all          # all of them; exits non-zero if any fails
python3 scripts/studio.py lab walk --stills  # also a Workbench sheet: renders/lab/walk/sheet.jpg
```

A fixture is an ordinary screenplay (cast presets, one scene, a few shots) plus:

- `"_lab"`: one sentence on what it isolates.
- `"_expect": {"rules": ["feet.slide"], "twin": "stumble"}` (optional): an injected fault the
  checks must catch, and the clean twin (the same fixture without the fault, no `_expect`) that
  must not trip that rule. Without `_expect`, the fixture passes only with 0 errors.

Phase 1 fixtures: `clips` (ten whole-body clips: planted feet hold), `stumble`/`stumble_plant`
(feet.slide), `cat`/`cat_sunk`/`cat_collide` (creature.feet, creature.collision),
`prop_rest`/`prop_float`/`prop_sink`, `continuity_place(_ok)`, `continuity_hold(_ok)`,
`cut_direction(_ok)`. `tests/test_studio.py` runs every fixture and its twin.

Phase 2-5 fixtures: `attention_decoy`/`attention_ok` (attention.competes), `moods` (six core moods,
faces hidden: `lab moods` measures body-only legibility, `lab moods --stills` renders the sheet;
a fixture with `"_hide_faces": true` renders blank heads), `carry_swing` (secondary motion and a
swinging lantern), `dress_sparse` (a quiet kitchen stays sparse), `dress_busy` (zone dressing +
background life). `studio.py lab grid` is generated, not a file: 6 locomotion states x 10
gestures x 5 moods (300 cells, ~50 s, bar 95%).

Film-level rules (`film.*`, `hook.*`) are skipped: a lab fixture is not a film.
Tests: `Measurement` in `tests/test_studio.py`. Plan: `Agent_Docs/08-engine-roadmap.md`.
