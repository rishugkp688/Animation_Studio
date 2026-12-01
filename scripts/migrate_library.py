"""Give every library model its semantic fields (roadmap Phase 4): licence, style, placement and
affordances, derived from what the model already declares (kit/library.derive_semantics).

    python3 scripts/migrate_library.py          # write the missing fields into library/models/*.json
    python3 scripts/migrate_library.py --check  # list models that do not validate; exit 1 if any

A field already in a model's JSON is kept (hand-written beats derived), and the old keys (seats,
grip, hold, surface, attach, inside) stay. `kit/library_build.py` keeps these fields on a rebuild.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from kit import library as L  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    bad, changed = [], 0
    for path in sorted((L.LIB / "models").glob("*.json")):
        meta = json.loads(path.read_text())
        if not a.check:
            derived = L.derive_semantics(meta)
            new = dict(meta)
            for k, v in derived.items():
                new.setdefault(k, v)
            if new != meta:
                path.write_text(json.dumps(new, indent=1) + "\n")
                changed += 1
            meta = new
        bad += L.validate_model(meta)
    if not a.check:
        print(f"migrated {changed} models")
    for b in bad:
        print("INVALID", b)
    print(f"{'PASS' if not bad else 'FAIL'} library: {len(list((L.LIB / 'models').glob('*.json')))} models, {len(bad)} problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
