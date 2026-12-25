"""Check that the program of this checkout and a library belong together. Reads only; exit 0 when they do, 1 when they do not.

  python check_library_fit.py --generation <site>/generations/<release>

What is compared, and the words of each finding: app/kbuild/mimamsa_kbuild/library_fit.py. The signed build and the offline bundle
run the same check.
"""
import argparse
import importlib.util
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("library_fit", REPO / "app" / "kbuild" / "mimamsa_kbuild" / "library_fit.py")
fit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fit)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--generation", type=Path, required=True)
    a = ap.parse_args()
    repairs = fit.load((REPO / fit.RULES).read_bytes())
    with (a.generation / "records" / "derived_text.jsonl").open(encoding="utf-8") as f:
        found = fit.check(repairs, fit.in_source(repairs, REPO), (json.loads(x) for x in f if x.strip()))
    for x in found[:20]:
        print(*x)
    print(json.dumps({"fits": not found, "found": Counter(x[0] for x in found)}))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
