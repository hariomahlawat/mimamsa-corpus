"""Check that a quotation register was made for the library it is to serve with. Reads only; exit 0 when it fits, 1 when it does not.

  python check_register.py --register R.json --generation <site>/generations/<release> [--uncut] [--checked CHECKED.json]

What is compared, and the words of each finding: app/kbuild/mimamsa_kbuild/register_fit.py. The signed build runs the same check.
--checked: {"pages": [{"doc_id", "page", "text_sha256"}]}, pages whose exact text a person has verified and which so carry no notice.
"""
import argparse
import importlib.util
import json
from collections import Counter
from pathlib import Path

_spec = importlib.util.spec_from_file_location("register_fit", Path(__file__).resolve().parents[2] / "app" / "kbuild" / "mimamsa_kbuild" / "register_fit.py")
fit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fit)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--register", type=Path, required=True)
    ap.add_argument("--generation", type=Path, required=True)
    ap.add_argument("--checked", type=Path)
    ap.add_argument("--uncut", action="store_true", help="pass over entries of documents the library lacks (evaluation builds)")
    a = ap.parse_args()
    with (a.generation / "records" / "derived_text.jsonl").open(encoding="utf-8") as f:
        held = fit.pages_of(json.loads(x) for x in f if x.strip())
    done = json.loads(a.checked.read_text(encoding="utf-8"))["pages"] if a.checked else []
    found = fit.check(json.loads(a.register.read_text(encoding="utf-8")), held, done, a.uncut)
    for f in found[:20]:
        print(*f)
    print(json.dumps({"fits": not found, "found": Counter(f[0] for f in found), "corrected_pages": sum(c for p in held.values() for c, _ in p.values())}))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
