#!/usr/bin/env python3
"""Regression check: measure a film now and compare it with its saved baseline.

    python3 scripts/regress.py SLUG [SLUG ...]     compare with episodes/SLUG/baseline.json
    python3 scripts/regress.py SLUG --save         (re)write the baseline from the current film

Exits non-zero (a regression) when, against the baseline:
  - a layout error appears (any error, or more of a rule than before),
  - a shot is lost or added, or the shot order changes,
  - the duration moves by more than one frame, or the story beats change,
  - a warning rule that existed gets more frequent.
Reported without failing: warning rules the baseline never had (new checks; give each a
disposition in the phase notes), warnings that went away, and every change in the blocking
and authoring-effort numbers. Measurement is `studio.py metrics` (no Blender, no model calls).
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import studio  # noqa: E402


def baseline_path(slug):
    return studio.ep_dir(slug) / "baseline.json"


def current(slug):
    sp, timing = studio.load(slug)
    m, _ = studio.measure(sp, timing)
    m["slug"] = slug
    return m


def compare(base, now):
    """(failures, notes): failures make the run fail; notes are reported only."""
    fail, note = [], []
    bp, np_ = base["plan"], now["plan"]
    lost = [s for s in bp["shots"] if s not in np_["shots"]]
    added = [s for s in np_["shots"] if s not in bp["shots"]]
    if lost:
        fail.append(f"lost shots: {lost}")
    if added:
        fail.append(f"added shots: {added}")
    if not lost and not added and bp["shots"] != np_["shots"]:
        fail.append("shot order changed")
    fps = 24
    if abs(np_["duration"] - bp["duration"]) > 1.0 / fps + 1e-6:
        fail.append(f"duration {bp['duration']} s -> {np_['duration']} s")
    if bp["beats"] != np_["beats"]:
        fail.append(f"story beats {bp['beats']} -> {np_['beats']}")
    moved = {s: (bp["shot_beats"][s], np_["shot_beats"].get(s)) for s in bp["shot_beats"]
             if s in np_["shot_beats"] and bp["shot_beats"][s] != np_["shot_beats"][s]}
    if moved:
        fail.append(f"shots changed beat: {moved}")

    bq, nq = base["qc"], now["qc"]
    for rule, n in nq["error_rules"].items():
        was = bq["error_rules"].get(rule, 0)
        if n > was:
            fail.append(f"layout error {rule}: {was} -> {n}")
    for rule, n in nq["warn_rules"].items():
        was = bq["warn_rules"].get(rule)
        if was is None:
            note.append(f"NEW warning rule {rule} x{n} (new check? record its disposition in the phase notes)")
        elif n > was:
            fail.append(f"warning {rule}: {was} -> {n}")
        elif n < was:
            note.append(f"warning {rule}: {was} -> {n} (better)")
    for rule, was in bq["warn_rules"].items():
        if rule not in nq["warn_rules"]:
            note.append(f"warning {rule}: {was} -> 0 (better)")

    for sect, keys in (("blocking", ("shots_with_fg", "flagged", "scenes_with_atmosphere", "auto_fx")),
                       ("effort", ("coords_per_shot", "abs_times_per_shot", "hand_placed", "fields_per_shot"))):
        b, n = base.get(sect, {}), now.get(sect, {})
        for k in keys:
            if k in b and k in n and b[k] != n[k]:
                note.append(f"{sect}.{k}: {b[k]} -> {n[k]}")
    return fail, note


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--save", action="store_true", help="write episodes/SLUG/baseline.json from the current film")
    a = ap.parse_args(argv)
    bad = 0
    for slug in a.slugs:
        if not (studio.ep_dir(slug) / "screenplay.json").exists():
            print(f"ERROR {slug}: no episodes/{slug}/screenplay.json")
            bad += 1
            continue
        now = current(slug)
        if a.save:
            import time
            now["measured"] = time.strftime("%Y-%m-%d")
            baseline_path(slug).write_text(json.dumps(now, indent=1) + "\n")
            print(f"saved {baseline_path(slug)}: {len(now['plan']['shots'])} shots, {now['qc']['errors']} errors, "
                  f"{now['qc']['warns']} warnings")
            continue
        if not baseline_path(slug).exists():
            print(f"ERROR {slug}: no baseline; run `scripts/regress.py {slug} --save` on a known-good version first")
            bad += 1
            continue
        base = json.loads(baseline_path(slug).read_text())
        fail, note = compare(base, now)
        print(f"{'FAIL' if fail else 'PASS'} regress {slug} (baseline {base.get('measured', '?')}): "
              f"{now['qc']['errors']} errors, {now['qc']['warns']} warnings, {len(now['plan']['shots'])} shots")
        for f in fail:
            print("  REGRESSION", f)
        for n in note:
            print("  note", n)
        bad += bool(fail)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
