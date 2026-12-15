"""V3 Stream A, P0 (read-only evidence review): reconcile the two local disposition generations (owner decision 5, 2026-12-06).

Generation 27 Nov: generation-v5/reports/LOCAL_INVENTORY.jsonl (the one the Codex handover used).
Generation 28 Nov: generation-v5/LEGAL_IDENTITY_ASSESSMENT.jsonl (provisionally adopted by the owner as binding).
Cross-checked against the access screening registers (interim, v2, r2) and the R6 local-quarantine outcome.

This is a review of existing evidence, not the P1 definitive inventory: it writes a per-identity difference register
to --out-local (stays local; contains no paths or titles but is kept local anyway) and a sanitised summary to --out-summary.
Nothing is reprocessed. Paths come from --gen (the generation-v5 folder), which is not recorded in the summary.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
from pathlib import Path


def jl(p: Path, key: str) -> dict:
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out[r[key]] = r
    return out


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", required=True)
    ap.add_argument("--out-local", required=True)
    ap.add_argument("--out-summary", required=True)
    a = ap.parse_args()
    g = Path(a.gen)
    f27, f28 = g / "reports/LOCAL_INVENTORY.jsonl", g / "LEGAL_IDENTITY_ASSESSMENT.jsonl"
    inv, la = jl(f27, "sha256"), jl(f28, "sha256")
    screens = {}
    for d in ("access-screening-interim", "access-screening-v2", "access-screening-r2"):
        p = g / d / "DOCUMENT_ACCESS_REGISTER.jsonl"
        if p.is_file():
            first = json.loads(p.open(encoding="utf-8").readline())
            key = next(k for k in ("source_sha256", "sha256", "original_sha256") if k in first)
            screens[d] = {"rows": jl(p, key), "sha256": sha(p), "mtime_utc": os.path.getmtime(p)}
    gens = {"27nov_local_inventory": {"sha256": sha(f27), "mtime_utc": os.path.getmtime(f27)},
            "28nov_legal_identity_assessment": {"sha256": sha(f28), "mtime_utc": os.path.getmtime(f28)}}
    # which screening generation does 28 Nov reflect? compare its access_disposition with each screen
    agree = {}
    for d, s in screens.items():
        rows = s["rows"]
        agree[d] = sum(1 for k in la if rows.get(k, {}).get("document_access_disposition") == la[k].get("access_disposition"))
    diff = sorted(k for k in inv if inv[k]["disposition"] != la[k]["disposition"])
    fields = collections.Counter()
    for k in diff:
        for f in set(inv[k]) | set(la[k]):
            if inv[k].get(f) != la[k].get(f):
                fields[f] += 1
    r2 = screens.get("access-screening-r2", {}).get("rows", {})
    trans = collections.Counter()
    rows = []
    for k in diff:
        a27, a28 = inv[k], la[k]
        r2d = r2.get(k, {}).get("document_access_disposition")
        cause = ("ACCESS_SCREENING_INCOMPLETE_AT_28NOV" if "ACCESS_SCREENING_INCOMPLETE" in (a28.get("secondary_flags") or [])
                 else "ACCESS_RESTRICTED" if a28["disposition"] == "ACCESS_RESTRICTED" else "OTHER")
        resolved_by_r2 = r2d == "SCREENED_NO_MARKING_DETECTED"
        proposed = ("REVERT_TO_27NOV_DISPOSITION_AFTER_R2_CLEARANCE_CANDIDATE" if cause.startswith("ACCESS_SCREENING") and resolved_by_r2
                    else "KEEP_28NOV_HELD" if r2d and r2d.startswith("HELD") else "KEEP_28NOV_REVIEW")
        trans[(a27["disposition"], a28["disposition"], a28.get("access_disposition"), r2d, proposed)] += 1
        rows.append({"sha256": k, "disposition_27nov": a27["disposition"], "disposition_28nov": a28["disposition"],
                     "access_28nov": a28.get("access_disposition"), "secondary_flags_28nov": a28.get("secondary_flags"),
                     "access_r2": r2d, "cause": cause, "proposed_reconciliation": proposed,
                     "candidate_document_type": a28.get("candidate_document_type")})
    out_local = Path(a.out_local)
    out_local.mkdir(parents=True, exist_ok=True)
    with open(out_local / "LOCAL_GENERATION_DIFFERENCES.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    non_diff_changes = collections.Counter()
    for k in inv:
        if k in diff:
            continue
        for f in set(inv[k]) | set(la[k]):
            if inv[k].get(f) != la[k].get(f):
                non_diff_changes[f] += 1
    summary = {
        "schema": "mimamsa.v3.streamA.local-generation-reconciliation/1", "mode": "READ_ONLY_EVIDENCE_REVIEW",
        "generations": gens, "identities": len(inv), "same_identity_set": set(inv) == set(la),
        "disposition_differences": len(diff), "fields_differing_on_those": dict(fields),
        "field_changes_on_non_differing_records": dict(non_diff_changes),
        "screening_registers": {d: {"sha256": s["sha256"], "mtime_utc": s["mtime_utc"], "rows": len(s["rows"]),
                                    "agreement_with_28nov_access_disposition": agree[d]} for d, s in screens.items()},
        "transitions(27nov | 28nov | access_28nov | access_r2 | proposed)": {" | ".join(map(str, k)): v for k, v in sorted(trans.items(), key=str)},
        "dispositions_27nov": dict(collections.Counter(r["disposition"] for r in inv.values())),
        "dispositions_28nov": dict(collections.Counter(r["disposition"] for r in la.values())),
    }
    text = json.dumps(summary, indent=1, sort_keys=True)
    home = Path(os.path.expanduser("~")).name
    assert not re.search(r"\b[A-Za-z]:\\\\", text) and (not home or home not in text)
    Path(a.out_summary).write_text(text + "\n", encoding="utf-8")
    print(text[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
