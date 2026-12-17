"""Leak-check indexes, third rebuild: the eligible texts of the 24 pension and disability files (corpus revision 0b5b2384).

Owner decision 2026-12-17: "Proceed with qualification and development corpus ingestion of the 24 pension and disability
files." Build mkr3d was refused at S2 (RECONCILE_MISSING): the eligible new texts had no row in the public comparison
list. This adds exactly those rows, decided by the unchanged rule (miml_public_eligibility); an ineligible file (for
example a host that is not allow-listed) is NOT added and gets no exception. The rule, the allow-list and the 40-word limit
are unchanged. Prints ids, counts and hashes only.

    python -I -X utf8 leak_index_r6.py candidate --repo R --cache C --base-tsv T --out DIR --tsv-out T2
    python -I -X utf8 leak_index_r6.py preserve --store S
"""
import argparse, csv, hashlib, io, json, shutil, sys
from pathlib import Path

REV = "0b5b2384079853918a2793c10bb22dfbdf09d1a4"
BASE_SHA = "d920111632d62c8fb511ffee3e148a0cb44fc8749165410e7d57a3be737531a9"   # the r5 list behind the current pins
ROOT = "PUBLIC_REFRESH_D"
TAG = "2026-12-16-r5"
h = lambda b: hashlib.sha256(b).hexdigest()


def put(p: Path, b: bytes):
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.read_bytes() != b:
        raise SystemExit(f"refusing to overwrite a different file: {p.name}")
    p.write_bytes(b)


def candidate(a):
    sys.path.insert(0, str(Path(a.repo).resolve() / "tools" / "legal_audit"))
    import miml_public_reconcile as R
    pension = set((Path(a.repo) / "app/kbuild/specs/mkr3d-0b5b2384.doc-ids.txt").read_text(encoding="utf-8").split()) \
        - set((Path(a.repo) / "app/kbuild/specs/mkr3c-89fe0f3d.doc-ids.txt").read_text(encoding="utf-8").split())
    if len(pension) != 24:
        raise SystemExit(f"expected the 24 pension files, found {len(pension)}")
    raw = Path(a.base_tsv).read_bytes()
    if h(raw) != BASE_SHA:
        raise SystemExit("base list is not the one behind the current pins")
    base = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t"))
    have = {(m.group(1), r["sha256"].lower()) for r in base if (m := R.ROW_DOC_RE.search(r["path"]))}
    new, seen, out = [], set(), Path(a.out)
    for doc, tp, ts, tb, meta in R.eligible_texts(revision=REV, repo=Path(a.repo), cache=Path(a.cache), extra=[]):
        seen.add((doc, ts))
        if (doc, ts) not in have:
            if doc not in pension:
                raise SystemExit(f"unexpected new eligible document: {doc}")
            put(out / "text" / f"{doc}.txt", tb)
            new.append({"class": "HELD_CORPUS_TEXT_REFRESHED", "path": f"<{ROOT}>/text/{doc}.txt", "sha256": h(tb), "bytes": str(len(tb)),
                        "provenance": json.dumps({"hf_repo": R.DEFAULT_REPO_ID, "hf_revision": REV, "corpus_path": f"data/text/{doc}.txt",
                                                  "raw_sha256": meta["sha256"]}, sort_keys=True)})
    if have - seen:
        raise SystemExit(f"rows of the base list no longer eligible at {REV[:8]}: {len(have - seen)}")
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=["class", "path", "sha256", "bytes", "provenance"], delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows(base + new)
    put(Path(a.tsv_out), s.getvalue().encode("utf-8"))
    print(json.dumps({"revision": REV, "base_rows": len(base), "pension_files": 24,
                      "added": [[r["path"], r["sha256"]] for r in new], "not_added_pension_files": sorted(pension - {d for d, _ in seen}),
                      "total_rows": len(base) + len(new), "tsv_sha256": h(s.getvalue().encode("utf-8"))}, indent=1))


def preserve(a):
    out = []
    names = [f"{b}.json" for b in ("disclosure_index", "fingerprints", "disclosure_index.manifest", "fingerprints.manifest")]
    pairs = [(Path(a.store) / n, Path(a.store) / n.replace(".json", f".{TAG}.json")) for n in names]
    if any(d.exists() for _, d in pairs):
        raise SystemExit("refusing: a preserved copy exists")
    for s, d in pairs:
        shutil.copy2(s, d)
        if h(s.read_bytes()) != h(d.read_bytes()):
            raise SystemExit("copy differs")
        out.append({"from": s.name, "preserved_as": d.name, "sha256": h(d.read_bytes())})
    print(json.dumps(out, indent=1))


ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
c = sub.add_parser("candidate")
for x in ("--repo", "--cache", "--base-tsv", "--out", "--tsv-out"): c.add_argument(x, required=True)
sub.add_parser("preserve").add_argument("--store", required=True)
a = ap.parse_args(); {"candidate": candidate, "preserve": preserve}[a.cmd](a)
