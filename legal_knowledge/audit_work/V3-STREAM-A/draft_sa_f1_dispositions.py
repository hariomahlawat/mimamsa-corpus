"""V3 Stream A, P0: DRAFT observations and proposed dispositions for the SA-F1 binaries (owner decision 5, 2026-12-06).

The pinned canonical tree's preservation area holds c5_working_store and c12_acquired_not_ingested, which Codex's
handover union does not name. Owner: add them as observations with explicit dispositions; inventory inclusion is
not admission. This script only joins existing repository registers (C11 preservation inventory, C13 recovery
population) with the handover manifest and MKR-1; it writes a DRAFT table for the P1 inventory. Nothing is admitted.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--handover", required=True, help="C16_CORPUS_ENGINEERING_HANDOVER.json")
    ap.add_argument("--tree", required=True, help="pinned canonical tree cache JSON (f8a46dfa)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    repo = Path(a.repo)
    union = {r["original_sha256"] for r in json.loads(Path(a.handover).read_bytes())["document_records"]}
    mkr1 = json.loads((repo / "app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json").read_bytes())
    mkr1_ids = {d["doc_id"] for d in mkr1["documents"]}
    tree = json.loads(Path(a.tree).read_bytes())
    sets: dict[str, dict[str, int]] = {"c5_working_store": {}, "c12_acquired_not_ingested": {}}
    for p, v in tree.items():
        parts = p.split("/")
        if len(parts) > 4 and parts[0:2] == ["legal_knowledge", "preservation"] and parts[2] in sets and parts[-1].lower().endswith(".pdf"):
            sets[parts[2]][parts[-2]] = v.get("size")
    c11 = {r["sha256"]: r for r in csv.DictReader(open(repo / "legal_knowledge/audit_work/C11-JUDICIAL-QUALITY/preservation/PRESERVATION_INVENTORY.csv", encoding="utf-8"))}
    c13 = {r["sha256"]: r for r in csv.DictReader(open(repo / "legal_knowledge/audit_work/C13-A1-OCR/RECOVERY_POPULATION.csv", encoding="utf-8"))}
    rows = []
    for coll, shas in sets.items():
        for s, size in sorted(shas.items()):
            in_union = s in union
            if coll == "c5_working_store":
                r = c11.get(s, {})
                anchors = r.get("kb_exact_anchor_rows") or "0"
                src = r.get("source_id")
                kind = ("statute_or_gazette" if "-P0-" in (src or "") or "GAZ" in (src or "").upper() else
                        "judgment" if "-J-" in (src or "") else "other")
                disp = ("DUPLICATE_OF_HANDOVER_IDENTITY" if in_union else
                        "OBSERVED_PRESERVED_ANCHOR_SOURCE_ADMISSION_CANDIDATE" if anchors not in ("", "0") else
                        "OBSERVED_PRESERVED_ADMISSION_CANDIDATE_PENDING_IDENTITY_AND_RELEVANCE")
                rows.append({"collection": coll, "sha256": s, "bytes": size, "register": "C11 PRESERVATION_INVENTORY",
                             "source_id": src, "kind": kind, "kb_exact_anchor_rows": anchors,
                             "marking_scan": r.get("printed_marking_scan"), "pages_without_text_layer": r.get("pages_without_text_layer"),
                             "in_handover_union": in_union, "proposed_disposition": disp, "proposed_release": None if in_union else "MKR-3 candidate"})
            else:
                r = c13.get(s, {})
                rows.append({"collection": coll, "sha256": s, "bytes": size, "register": "C13 RECOVERY_POPULATION",
                             "source_id": r.get("doc_id"), "kind": "judgment", "court": r.get("court"), "decided": r.get("decided"),
                             "prior_state": r.get("prior_state"), "text_layer_verdict": r.get("text_layer_verdict"),
                             "doc_id_in_mkr1": r.get("doc_id") in mkr1_ids, "in_handover_union": in_union,
                             "proposed_disposition": "OBSERVED_PRESERVED_RELEVANCE_REVIEW_REQUIRED (earlier keyword deletion; C11 T1 signal)",
                             "proposed_release": "MKR-3 candidate after relevance review"})
    out = {"schema": "mimamsa.v3.streamA.sa-f1-draft-dispositions/1", "status": "DRAFT_FOR_P1_NOT_ADMISSION",
           "counts": {c: len(s) for c, s in sets.items()}, "outside_union": sum(1 for r in rows if not r["in_handover_union"]),
           "unmatched_in_registers": sum(1 for r in rows if not r["source_id"]), "rows": rows}
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}))
    for r in rows:
        print(r["collection"][:3], r["sha256"][:8], r["source_id"], r["kind"], r.get("kb_exact_anchor_rows", ""), r["in_handover_union"], r["proposed_disposition"][:40])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
