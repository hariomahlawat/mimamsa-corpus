"""R2 P1 (owner decisions 2026-12-10): candidate public comparison set for corpus revision 2a9eeef4, built with the
shared eligibility rule (tools/legal_audit/miml_public_eligibility.py via miml_public_reconcile.eligible_texts), so a
rebuild from it reconciles. Read-only on every input; never touches the private store; prints counts and hashes only.

Output TSV = the base TSV's rows that are not corpus-text rows (sections, OCR overlays, acquired non-corpus bodies;
byte-identical values, same order), then one corpus-text row per eligible text at the revision:
  * if the base already holds that exact text (same doc_id and sha256), its row is kept as it was;
  * otherwise the text is written to <PUBLIC_REFRESH>/text/<doc_id>.txt (refusing to overwrite a different file) and
    gets class HELD_CORPUS_TEXT_REFRESHED with provenance {hf_repo, hf_revision, corpus_path, raw_sha256, source_host}.
Base corpus-text rows for documents that are withdrawn, now ineligible or superseded are dropped (counted).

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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for x in ("--repo", "--cache", "--base-tsv", "--out", "--report"):
        ap.add_argument(x, required=True)
    ap.add_argument("--extra-blobs", action="append", default=[])
    ap.add_argument("--tsv-out")
    ap.add_argument("--dry-run", action="store_true")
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
           "new_bytes": new_bytes, "total_rows": len(keep) + len(rows),
           "tsv_sha256": hashlib.sha256(data).hexdigest(), "dry_run": a.dry_run}
    Path(a.report).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
