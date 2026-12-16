"""Development library leak-check indexes: extend the public comparison list for corpus revision 89fe0f3d.

Owner decision 2026-12-16 ("Yes, rebuild"): add the five official files that the build reported missing, and both
Regulations for the Army volumes. The Regulations are NOT eligible under miml_public_eligibility (host not allow-listed);
they enter by the owner's exception, as their own class, outside the reconcile's corpus-text scope. That rule, the
allow-list and the 40-word limit are unchanged. Prints ids, counts and hashes only.

    python -I -X utf8 leak_index_refresh.py candidate --repo R --cache C --base-tsv T --out DIR --tsv-out T2
    python -I -X utf8 leak_index_refresh.py preserve --store S
"""
import argparse, csv, hashlib, io, json, shutil, sys
from pathlib import Path

REV = "89fe0f3d87ee905699a652b9703b5541405feb81"
BASE_SHA = "c90a18fe28704234995d5fd1d8b15290071f013205478f6cfe65d3e93438b310"
ROOT = "PUBLIC_REFRESH_B"
FIVE = {"act-inter-services-organisations-2023", "notification-iso-act-2023-commencement-sro-13e-2024",
        "rules-entitlement-casualty-pension-disability-2023", "rules-entitlement-casualty-pensionary-awards-2008",
        "rules-inter-services-organisations-2025"}
REGS = ("regulations-army-1987-vol-1", "regulations-army-1987-vol-2")
TAG = "2026-12-10-r3"
h = lambda b: hashlib.sha256(b).hexdigest()


def put(p: Path, b: bytes):
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.read_bytes() != b:
        raise SystemExit(f"refusing to overwrite a different file: {p.name}")
    p.write_bytes(b)


def candidate(a):
    sys.path.insert(0, str(Path(a.repo).resolve() / "tools" / "legal_audit"))
    import miml_public_reconcile as R
    raw = Path(a.base_tsv).read_bytes()
    if h(raw) != BASE_SHA:
        raise SystemExit("base list is not the one behind the current pins")
    base = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t"))
    have = {(m.group(1), r["sha256"].lower()) for r in base if (m := R.ROW_DOC_RE.search(r["path"]))}
    new, seen, out = [], set(), Path(a.out)
    def row(cls, folder, doc, tb, prov):
        put(out / folder / f"{doc}.txt", tb)
        new.append({"class": cls, "path": f"<{ROOT}>/{folder}/{doc}.txt", "sha256": h(tb), "bytes": str(len(tb)),
                    "provenance": json.dumps({"hf_repo": R.DEFAULT_REPO_ID, "hf_revision": REV, "corpus_path": f"data/text/{doc}.txt", **prov}, sort_keys=True)})
    for doc, tp, ts, tb, meta in R.eligible_texts(revision=REV, repo=Path(a.repo), cache=Path(a.cache), extra=[]):
        seen.add((doc, ts))
        if (doc, ts) not in have:
            if doc not in FIVE:
                raise SystemExit(f"unexpected new eligible document: {doc}")
            row("HELD_CORPUS_TEXT_REFRESHED", "text", doc, tb, {"raw_sha256": meta["sha256"]})
    if have - seen or len(new) != len(FIVE):
        raise SystemExit(f"list differs from the decision: dropped {len(have - seen)}, added {len(new)}")
    E, basis = R.E, R.E.load_basis(Path(a.repo))
    rev = R.Revision(Path(a.cache), REV, R.DEFAULT_REPO_ID, [])
    for doc in REGS:
        tb, meta = rev.read(f"data/text/{doc}.txt"), json.loads(rev.read(f"data/meta/{doc}.json"))
        if E.is_restricted(doc, h(tb), meta, basis) or meta.get("access_marking"):
            raise SystemExit(f"restricted or marked: {doc}")
        row("OWNER_EXCEPTION_REGULATIONS_ARMY_TEXT", "owner_exception_text", doc, tb, {"raw_sha256": meta["sha256"],
            "rule_result": "host_not_allow_listed", "basis": "owner decision 2026-12-16", "use": "INTERNAL_SUBTRACTION_ONLY"})
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=["class", "path", "sha256", "bytes", "provenance"], delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows(base + new)
    put(Path(a.tsv_out), s.getvalue().encode("utf-8"))
    print(json.dumps({"revision": REV, "base_rows": len(base), "added": [[r["class"], r["path"], r["sha256"]] for r in new],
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
