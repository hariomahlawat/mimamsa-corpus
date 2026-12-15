"""R2 P1 (owner decisions 2026-12-10): candidate public comparison set for corpus revision 2a9eeef4, built with the
shared eligibility rule (tools/legal_audit/miml_public_eligibility.py via miml_public_reconcile.eligible_texts), so a
rebuild from it reconciles. Read-only on every input; never touches the private store; prints counts and hashes only.

Output TSV = the base TSV's rows that are not corpus-text rows (sections, OCR overlays, acquired non-corpus bodies;
byte-identical values, same order), then one corpus-text row per eligible text at the revision:
  * if the base already holds that exact text (same doc_id and sha256), its row is kept as it was;
  * otherwise the text is written to <PUBLIC_REFRESH>/text/<doc_id>.txt (refusing to overwrite a different file) and
    gets class HELD_CORPUS_TEXT_REFRESHED with provenance {hf_repo, hf_revision, corpus_path, raw_sha256, source_host}.
Base corpus-text rows for documents that are withdrawn, now ineligible or superseded are dropped (counted).

``--documented-copies <dir>/R2_ACQn/RESULTS_ACQn.csv`` (repeatable) with ``--documented-copies-commit <sha>`` (owner
decisions 2026-12-10: R2-ACQ3 and R2-ACQ4 copies OBTAINED_FOR_COMPARISON_USE; internal subtraction only, not a reuse
determination) adds one row per documented official copy that is byte-identical to the corpus raw file. Every row must
show outcome OBTAINED_FOR_COMPARISON_USE, official sha == the recorded release/corpus raw sha == the revision's metadata
sha256, byte identity (ACQ3 byte_identical_to_release True; ACQ4 fidelity BYTE_IDENTICAL and fidelity_established True),
https URL on an allowed host, a retrieval time, and no restricted-register match. The row's text is the corpus text
derived from those same bytes, written to <PUBLIC_REFRESH>/documented_copy_text/<doc_id>.txt (outside the corpus-text
scope of the reconcile, which still reports the corpus record itself as c5_provenance_undocumented), class
<R2_ACQn>_DOCUMENTED_OFFICIAL_COPY_TEXT (the record's folder name). Any row failing a check stops the run.

    python -I r2_p1_public_refresh.py --repo <REPO> --cache <CACHE> [--extra-blobs DIR] --base-tsv <TSV>
        --out <PUBLIC_REFRESH_DIR> --tsv-out <TSV_OUT> --report <JSON> [--dry-run]
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

REV = "2a9eeef413b85f845af8b34748a2db59d4754906"
CLASS = "HELD_CORPUS_TEXT_REFRESHED"
ROOT = "PUBLIC_REFRESH"
FIELDS = ["class", "path", "sha256", "bytes", "provenance"]


COLS = {  # record format -> (url, official sha, recorded corpus/release sha, retrieved_at)
    "ACQ3": ("official_url", "official_sha256", "release_sha256", "official_retrieved_at"),
    "ACQ4": ("url", "refetch_sha256", "corpus_raw_sha256", "refetch_retrieved_at"),
}


def byte_identical(r: dict) -> bool:
    if "byte_identical_to_release" in r:
        return r["byte_identical_to_release"] == "True"
    return r.get("fidelity") == "BYTE_IDENTICAL" and r.get("fidelity_established") == "True"


def documented_copy_rows(a, R, out: Path) -> list[dict]:
    E = R.E
    if not a.documented_copies_commit:
        raise SystemExit("--documented-copies needs --documented-copies-commit")
    basis = E.load_basis(Path(a.repo))
    rev = R.Revision(Path(a.cache), REV, R.DEFAULT_REPO_ID, [Path(x) for x in a.extra_blobs])
    records = []
    for rec in a.documented_copies:
        label = Path(rec).parent.name
        for r in csv.DictReader(io.StringIO(Path(rec).read_bytes().decode("utf-8"))):
            records.append((rec, label, COLS["ACQ4" if label.endswith("ACQ4") else "ACQ3"], r))
    rows, seen = [], set()
    for rec, label, (cu, cs, cr, ct), r in records:
        doc, sha = r["doc_id"], r[cs].lower()
        meta = json.loads(rev.read(f"data/meta/{doc}.json").decode("utf-8"))
        u = urlparse(r[cu])
        checks = {"obtained_for_comparison_use": r.get("outcome") == "OBTAINED_FOR_COMPARISON_USE",
                  "byte_identical": byte_identical(r), "sha_equal": sha == r[cr].lower() == (meta.get("sha256") or "").lower(),
                  "https_allowed_host": u.scheme == "https" and u.hostname in basis["hosts"],
                  "not_restricted": not E.is_restricted(doc, None, meta, basis), "retrieved_at": bool(r[ct]),
                  "single_row_per_doc": doc not in seen}
        seen.add(doc)
        if not all(checks.values()):
            raise SystemExit(f"documented copy row fails {sorted(k for k, v in checks.items() if not v)}: {doc}")
        tp = f"data/text/{doc}.txt"
        tb = rev.read(tp)
        ts = hashlib.sha256(tb).hexdigest()
        if E.is_restricted(doc, ts, meta, basis):
            raise SystemExit(f"documented copy text is restricted: {doc}")
        dst = out / "documented_copy_text" / f"{doc}.txt"
        if not a.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() != ts:
                raise SystemExit(f"refusing to overwrite a different file: <{ROOT}>/documented_copy_text/{doc}.txt")
            if not dst.exists():
                dst.write_bytes(tb)
        rows.append({"class": f"{label}_DOCUMENTED_OFFICIAL_COPY_TEXT", "path": f"<{ROOT}>/documented_copy_text/{doc}.txt",
                     "sha256": ts, "bytes": str(len(tb)),
                     "provenance": json.dumps({"acquisition_record": f"{label}/{Path(rec).name}",
                                               "acquisition_commit": a.documented_copies_commit, "official_host": u.hostname,
                                               "official_retrieved_at": r[ct], "official_sha256": sha,
                                               "text_from": {"hf_revision": REV, "corpus_path": tp},
                                               "use": "INTERNAL_SUBTRACTION_ONLY_NOT_A_REUSE_DETERMINATION"}, sort_keys=True)})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for x in ("--repo", "--cache", "--base-tsv", "--out", "--report"):
        ap.add_argument(x, required=True)
    ap.add_argument("--extra-blobs", action="append", default=[])
    ap.add_argument("--tsv-out")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--documented-copies", action="append", default=[])
    ap.add_argument("--documented-copies-commit")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path(a.repo).resolve() / "tools" / "legal_audit"))
    import miml_public_reconcile as R  # noqa: E402
    out = Path(a.out)
    base_bytes = Path(a.base_tsv).read_bytes()
    base = list(csv.DictReader(io.StringIO(base_bytes.decode("utf-8")), delimiter="\t"))
    keep, corpus_rows = [], {}
    for r in base:
        m = R.ROW_DOC_RE.search(r["path"])
        if m:
            corpus_rows[(m.group(1), r["sha256"].lower())] = r
        else:
            keep.append(r)
    rows, used, by_host, new_bytes = [], set(), collections.Counter(), 0
    for doc, tp, ts, tb, meta in R.eligible_texts(revision=REV, repo=Path(a.repo), cache=Path(a.cache),
                                                  extra=[Path(x) for x in a.extra_blobs]):
        host = urlparse(meta["source_url"]).hostname
        if (doc, ts) in corpus_rows:
            rows.append(corpus_rows[(doc, ts)])
            used.add((doc, ts))
            continue
        by_host[host] += 1
        new_bytes += len(tb)
        dst = out / "text" / f"{doc}.txt"
        if not a.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() != ts:
                raise SystemExit(f"refusing to overwrite a different file: <{ROOT}>/text/{doc}.txt")
            if not dst.exists():
                dst.write_bytes(tb)
        rows.append({"class": CLASS, "path": f"<{ROOT}>/text/{doc}.txt", "sha256": ts, "bytes": str(len(tb)),
                     "provenance": json.dumps({"hf_repo": "hariomahlawat/mimamsa-corpus", "hf_revision": REV, "corpus_path": tp,
                                               "raw_sha256": meta.get("sha256"), "source_host": host}, sort_keys=True)})
    dropped = len(corpus_rows) - len(used)
    doc_rows = documented_copy_rows(a, R, out) if a.documented_copies else []
    rows += doc_rows
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=FIELDS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(keep + rows)
    data = s.getvalue().encode("utf-8")
    if not a.dry_run and a.tsv_out:
        Path(a.tsv_out).write_bytes(data)
    rep = {"revision": REV, "base_tsv_sha256": hashlib.sha256(base_bytes).hexdigest(), "base_rows": len(base),
           "kept_not_in_scope_rows": len(keep), "base_corpus_text_rows": len(corpus_rows),
           "base_corpus_text_rows_kept": len(used), "base_corpus_text_rows_dropped": dropped,
           "new_corpus_text_rows": sum(by_host.values()), "new_rows_by_host": dict(sorted(by_host.items())),
           "new_bytes": new_bytes, "total_rows": len(keep) + len(rows), "documented_copy_rows": len(doc_rows),
           "documented_copies_sha256": {f"{Path(x).parent.name}/{Path(x).name}": hashlib.sha256(Path(x).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                                        for x in a.documented_copies}, "documented_copies_commit": a.documented_copies_commit,
           "tsv_sha256": hashlib.sha256(data).hexdigest(), "dry_run": a.dry_run}
    Path(a.report).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
