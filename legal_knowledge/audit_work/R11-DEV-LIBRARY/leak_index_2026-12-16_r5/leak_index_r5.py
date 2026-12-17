"""Leak-check indexes, second rebuild: the two Regulations volumes also as continuous text.

The disclosure gate reads a PDF as one text. The corpus text carries a [[page N]] marker between pages, so phrases of the
Regulations that run across a page break were not subtracted, and S4 refused the build. The owner's decision of 2026-12-16
covers both volumes; this adds no document and no word, only the same text (same sha256 as listed) without the markers.
Rule, allow-list and 40-word limit are unchanged. Prints ids, counts and hashes only.

    python -I -X utf8 leak_index_r5.py candidate --base-tsv T --base-root DIR --out DIR --tsv-out T2
    python -I -X utf8 leak_index_r5.py preserve --store S
"""
import argparse, csv, hashlib, io, json, re, shutil
from pathlib import Path

BASE_SHA = "d7c4b751fec6fc128f561059d7eef760acbb6aa2d2fc26237c46e8797a20fe03"
CLS, TAG = "OWNER_EXCEPTION_REGULATIONS_ARMY_TEXT", "2026-12-16-r4"
h = lambda b: hashlib.sha256(b).hexdigest()


def candidate(a):
    raw = Path(a.base_tsv).read_bytes()
    if h(raw) != BASE_SHA:
        raise SystemExit("base list is not the one behind the current pins")
    base, new = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t")), []
    for r in [r for r in base if r["class"] == CLS]:
        src = (Path(a.base_root) / r["path"].split("/", 1)[1]).read_bytes()
        if h(src) != r["sha256"]:
            raise SystemExit("listed text has changed")
        t = src.decode("utf-8"); joined = re.sub(r"\[\[page \d+\]\]", "\n", t)
        words = lambda s: re.findall(r"\w+", s.lower())
        if words(joined) != words(re.sub(r"\[\[page \d+\]\]", " ", t)):
            raise SystemExit("words changed")
        name = "owner_exception_text_continuous/" + r["path"].rsplit("/", 1)[1]; b = joined.encode("utf-8"); p = Path(a.out) / name
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
        new.append({"class": CLS, "path": f"<PUBLIC_REFRESH_C>/{name}", "sha256": h(b), "bytes": str(len(b)), "provenance": json.dumps(
            {"derived_from_sha256": r["sha256"], "change": "page markers removed", "basis": "owner decision 2026-12-16", "use": "INTERNAL_SUBTRACTION_ONLY"}, sort_keys=True)})
    if len(new) != 2:
        raise SystemExit("expected two volumes")
    s = io.StringIO(); w = csv.DictWriter(s, fieldnames=["class", "path", "sha256", "bytes", "provenance"], delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows(base + new); Path(a.tsv_out).write_bytes(s.getvalue().encode("utf-8"))
    print(json.dumps({"base_rows": len(base), "added": [[r["path"], r["sha256"]] for r in new], "tsv_sha256": h(s.getvalue().encode("utf-8"))}, indent=1))


def preserve(a):
    out = []; S = Path(a.store)
    pairs = [(S / f"{n}.json", S / f"{n}.{TAG}.json") for n in ("disclosure_index", "fingerprints", "disclosure_index.manifest", "fingerprints.manifest")]
    if any(d.exists() for _, d in pairs):
        raise SystemExit("refusing: a preserved copy exists")
    for s, d in pairs:
        shutil.copy2(s, d)
        if h(s.read_bytes()) != h(d.read_bytes()):
            raise SystemExit("copy differs")
        out.append({"from": s.name, "preserved_as": d.name, "sha256": h(d.read_bytes())})
    print(json.dumps(out, indent=1))


ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True); c = sub.add_parser("candidate")
for x in ("--base-tsv", "--base-root", "--out", "--tsv-out"): c.add_argument(x, required=True)
sub.add_parser("preserve").add_argument("--store", required=True)
a = ap.parse_args(); {"candidate": candidate, "preserve": preserve}[a.cmd](a)
