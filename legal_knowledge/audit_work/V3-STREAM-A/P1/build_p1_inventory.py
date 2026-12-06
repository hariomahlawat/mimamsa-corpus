"""V3 Stream A, P1: the definitive inventory (Directive H2) and the SA-F2 local disposition reconciliation.

Owner direction after WP-0 acceptance (2026-12-06) and Codex's final verification (`ada59274`, conditions 7 and 8):
  * all 55 SA-F1 physical preservation observations are added; the one C5 binary already in the handover union is
    linked, not double-counted (population + 54 unique binaries);
  * SA-F2: identity/provenance and the conservative baseline from LEGAL_IDENTITY_ASSESSMENT (28 Nov), access status
    overlaid from the final access-screening r2 register, LOCAL_INVENTORY (27 Nov) kept as earlier-disposition
    provenance and restoration source only for the individually reviewed, r2-cleared candidates; all holds kept.

Outputs (deterministic; no local paths, file names, titles or text; local items are identified by digest and opaque
inventory id only):
  BINARY_REGISTER.jsonl                one row per unique binary: memberships, custody, P1 outcome, target release
  OBSERVATION_REGISTER.jsonl           one row per physical observation (register + pinned locator)
  LOCAL_DISPOSITION_RECONCILIATION.jsonl  1,965 rows: both generations, r2 overlay, reason codes, item-level review
  P1_INVENTORY_SUMMARY.json            cross-tabs, input digests, output digests, named exceptions
Admission is NOT decided here: MKR-2 candidates go to P2 (H-G2). Nothing is fetched, moved or reprocessed.

    python -I build_p1_inventory.py --paths <paths.json outside the repo> --repo <repo root> --out <P1 folder> [--check]
--check rebuilds in memory and fails if any committed output differs (reproducibility, governance rule 4).
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = "mimamsa.v3.streamA.p1-inventory/1"
CANONICAL = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
HEX64 = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
REVIEWER = "claude-stream-a-engineering-review"   # recorded engineering review; not legal review, not admission

# the MKR-2 C5 statutory subset (owner direction 2, item 1): the primary Army Rules Gazette, the Army Rules amendment
# S.R.O.s and the Army Act amendment Acts. Matched on the C5 source id prefix; everything else in C5 stays in the plan.
C5_MKR2_PREFIXES = ("C5-SRC-P0-ARMY-RULES-1954", "C5-SRC-P0-AR-AMD-", "C5-SRC-P0-AA-AMD-")


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jl(p: Path, key: str) -> dict:
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out[r[key]] = r
    return out


def dumps(r) -> str:
    return json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


# ------------------------------------------------------------------------------------------- SA-F2 item review

def review_restoration(a27: dict, a28: dict, r2: dict) -> tuple[str, list[dict]]:
    """Item-level review of one r2-cleared candidate. Restore the 27 Nov disposition only if every criterion holds."""
    crit = []

    def c(code, ok, detail):
        crit.append({"criterion": code, "result": "PASS" if ok else "FAIL", "detail": detail})

    c("R1_R2_SCREENED_NO_MARKING", r2.get("document_access_disposition") == "SCREENED_NO_MARKING_DETECTED"
      and not r2.get("hold_reasons"), {"r2": r2.get("document_access_disposition"), "hold_reasons": r2.get("hold_reasons")})
    flags27, flags28 = a27.get("secondary_flags") or [], a28.get("secondary_flags") or []
    added = sorted(set(flags28) - set(flags27))
    c("R2_ONLY_ACCESS_INCOMPLETE_FLAG_ADDED", added == ["ACCESS_SCREENING_INCOMPLETE"] and set(flags27) <= set(flags28),
      {"added_flags": added})
    other = sorted(f for f in set(a27) | set(a28)
                   if f not in ("disposition", "secondary_flags", "access_disposition") and a27.get(f) != a28.get(f))
    c("R3_NO_OTHER_EVIDENCE_CHANGED", not other, {"changed_fields": other})
    c("R4_27NOV_RECORD_PROCESSED_WITHOUT_ERROR", a27.get("parsing_error") in (None, "") and
      a27.get("processing_status") == "INVENTORIED", {"processing_status": a27.get("processing_status"),
                                                       "parsing_error_present": a27.get("parsing_error") not in (None, "")})
    c("R5_NOT_MARKED_RESTRICTED", not a27.get("restricted") and not a28.get("restricted"), {})
    ok = all(x["result"] == "PASS" for x in crit)
    return ("RESTORE_27NOV_DISPOSITION" if ok else "KEEP_28NOV_DISPOSITION"), crit


def local_reconciliation(gen: Path) -> tuple[list[dict], dict]:
    f27, f28 = gen / "reports/LOCAL_INVENTORY.jsonl", gen / "LEGAL_IDENTITY_ASSESSMENT.jsonl"
    fr2 = gen / "access-screening-r2/DOCUMENT_ACCESS_REGISTER.jsonl"
    inv, la, r2 = jl(f27, "sha256"), jl(f28, "sha256"), jl(fr2, "source_sha256")
    if set(inv) != set(la) or set(la) != set(r2):
        raise SystemExit("SA-F2 inputs do not hold the same identity set")
    pins = {"local_inventory_27nov_sha256": sha_file(f27), "legal_identity_assessment_28nov_sha256": sha_file(f28),
            "access_screening_r2_sha256": sha_file(fr2)}
    rows = []
    for k in sorted(la):
        a27, a28, s = inv[k], la[k], r2[k]
        differs = a27["disposition"] != a28["disposition"]
        r2d = s.get("document_access_disposition")
        held = bool(r2d and r2d.startswith("HELD"))
        review, crit, reason = None, None, []
        if not differs:
            final = a28["disposition"]
            reason.append("NO_GENERATION_DIFFERENCE")
        elif held:
            final = a28["disposition"]
            reason.append("HELD_UNDER_R2")
        elif "ACCESS_SCREENING_INCOMPLETE" in (a28.get("secondary_flags") or []) and r2d == "SCREENED_NO_MARKING_DETECTED":
            review, crit = review_restoration(a27, a28, s)
            final = a27["disposition"] if review == "RESTORE_27NOV_DISPOSITION" else a28["disposition"]
            reason.append("R2_CLEARED_RESTORATION_CANDIDATE")
        else:
            final = a28["disposition"]
            reason.append("UNEXPLAINED_DIFFERENCE_KEPT_CONSERVATIVE")
        rows.append({
            "sha256": k, "inventory_id": a28.get("inventory_id"), "bytes": a28.get("size_bytes"),
            "disposition_27nov": a27["disposition"], "disposition_28nov": a28["disposition"],
            "access_28nov": a28.get("access_disposition"),
            "access_r2": r2d, "derivative_access_r2": s.get("derivative_access_disposition"),
            "r2_hold_reasons": s.get("hold_reasons") or [],
            "held": held, "reason_codes": reason,
            "review": None if review is None else {"decision": review, "criteria": crit, "reviewer": REVIEWER,
                                                   "basis": "Codex final verification §6 rule; owner direction 2026-12-06",
                                                   "status": "RECORDED_ENGINEERING_REVIEW_NOT_ADMISSION"},
            "reconciled_disposition": final,
            "custody": "LOCAL_OFFLINE_ONLY", "target_release": "MKR-4+ (local tranche; item authorisation and custody route)",
        })
    return rows, pins


# ------------------------------------------------------------------------------------------- definitive inventory

def tree_index(tree: dict) -> tuple[dict, dict]:
    """sha256 -> [paths] (LFS digest or a 64-hex path segment), sha256 -> size."""
    paths, size = collections.defaultdict(list), {}
    for p, e in tree.items():
        shas = set()
        if e.get("lfs_sha256"):
            shas.add(e["lfs_sha256"])
        if p.startswith("legal_knowledge/preservation/") or p.startswith("data/raw/"):
            shas.update(HEX64.findall(p))
        for s in shas:
            paths[s].append(p)
            if e.get("lfs_sha256") == s or s not in size:
                size[s] = e.get("size")
    return paths, size


def build(paths_cfg: dict, repo: Path) -> dict:
    handover = Path(paths_cfg["HANDOVER_MANIFEST"])
    tree = json.loads(Path(paths_cfg["TREE"]).read_text(encoding="utf-8"))
    tpaths, tsize = tree_index(tree)
    hv = json.loads(handover.read_text(encoding="utf-8"))
    f1 = json.loads((repo / "legal_knowledge/audit_work/V3-STREAM-A/SA_F1_DRAFT_DISPOSITIONS.json").read_text(encoding="utf-8"))
    outcome = json.loads((repo / "app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json").read_text(encoding="utf-8"))
    c13 = list(csv.DictReader(open(repo / "legal_knowledge/audit_work/C13-A7-ACQUISITION/acquisition/ACQUISITION_MANIFEST_C13.csv",
                                   encoding="utf-8")))
    c13_by_sha = {r["sha256"]: r for r in c13 if r["status"] == "DOWNLOADED"}
    local_rows, local_pins = local_reconciliation(Path(paths_cfg["GEN_V5"]))
    local_by_sha = {r["sha256"]: r for r in local_rows}

    mkr1_doc = {}
    for d in outcome.get("documents", outcome.get("records", [])):
        mkr1_doc[d["doc_id"]] = d.get("outcome")

    binaries: dict[str, dict] = {}
    observations: list[dict] = []
    exceptions: list[dict] = []

    def binrow(s):
        return binaries.setdefault(s, {"sha256": s, "memberships": set(), "doc_ids": set(), "sources": set()})

    for rec in hv["document_records"]:
        s = rec["original_sha256"]
        b = binrow(s)
        b["memberships"].update(rec["memberships"])
        local = "LOCAL_ORIGINAL_COLLECTION" in rec["memberships"]
        if not local:
            b["doc_ids"].update(rec.get("document_ids") or [])
        for m in rec["memberships"]:
            if m in ("MKR1_SERVED_ORIGINAL", "MKR1_EXCLUDED_SOURCE_DEFECT", "C15_V7_CANDIDATE"):
                continue   # a second label of the same physical observation (outcome label, or candidate record)
            if local:
                loc = {"inventory_id": local_by_sha.get(s, {}).get("inventory_id")}
                pin = "generation-v5 LEGAL_IDENTITY_ASSESSMENT (sha in summary)"
            elif m.startswith("MKR1"):
                loc = {"doc_ids": sorted(rec.get("document_ids") or [])}
                pin = f"hf:{CANONICAL} data/meta"
            else:
                hp = sorted(p for p in tpaths.get(s, []) if p.startswith("legal_knowledge/preservation/"))
                loc = {"hf_paths": hp}
                pin = f"hf:{CANONICAL}"
            observations.append({"sha256": s, "observation_source": m, "source_pin": pin, "locator": loc,
                                 "register": "C16_CORPUS_ENGINEERING_HANDOVER"})

    # SA-F1: 55 physical observations
    for r in f1["rows"]:
        s = r["sha256"]
        member = {"c5_working_store": "C5_WORKING_STORE_PRESERVATION", "c12_acquired_not_ingested": "C12_ACQUIRED_NOT_INGESTED"}[r["collection"]]
        new = s not in binaries
        b = binrow(s)
        b["memberships"].add(member)
        b["sources"].add(r["source_id"])
        b.setdefault("sa_f1", []).append({"source_id": r["source_id"], "kind": r["kind"], "marking_scan": r.get("marking_scan"),
                                          "kb_exact_anchor_rows": r.get("kb_exact_anchor_rows"),
                                          "draft_disposition": r["proposed_disposition"]})
        hp = sorted(p for p in tpaths.get(s, []) if p.startswith("legal_knowledge/preservation/"))
        observations.append({"sha256": s, "observation_source": member, "source_pin": f"hf:{CANONICAL}",
                             "locator": {"hf_paths": hp, "source_id": r["source_id"]}, "register": r["register"],
                             "linked_existing_identity": not new})
        if not hp:
            exceptions.append({"code": "SA_F1_NOT_IN_PINNED_TREE", "sha256": s})

    # outcomes
    for s, b in binaries.items():
        m = b["memberships"]
        b["bytes"] = tsize.get(s) if s in tsize else (local_by_sha.get(s, {}).get("bytes")
                                                      or (int(c13_by_sha[s]["bytes"]) if s in c13_by_sha else None))
        if m == {"LOCAL_ORIGINAL_COLLECTION"}:
            lr = local_by_sha[s]
            b["custody"] = "LOCAL_OFFLINE_ONLY"
            b["p1_outcome"] = "LOCAL_HELD" if lr["held"] else "LOCAL_" + lr["reconciled_disposition"]
            b["target_release"] = lr["target_release"]
            b["reason"] = ",".join(lr["reason_codes"])
            continue
        b["custody"] = "HF_CANONICAL_PRIVATE"
        if "LOCAL_ORIGINAL_COLLECTION" in m:   # an HF-held binary with a local copy: HF rule decides, copy recorded
            b["custody"] = "HF_CANONICAL_PRIVATE+LOCAL_COPY"
            exceptions.append({"code": "LOCAL_COPY_OF_HF_HELD_BINARY", "sha256": s, "memberships": sorted(m),
                               "note": "SA-F6: the local copy is an alternate copy observation; the HF copy's rule applies"})
        if "MKR1_SELECTED" in m:
            outs = sorted({mkr1_doc.get(d) for d in b["doc_ids"]} - {None})
            if "MKR1_EXCLUDED_SOURCE_DEFECT" in m:
                b["p1_outcome"], b["target_release"], b["reason"] = "MKR1_EXCLUDED_SOURCE_DEFECT", "MKR-3 (DHC re-acquisition approved)", "TRUNCATED_ORIGINAL"
            elif "SERVED_NO_LEXICAL_PASSAGES" in outs:
                b["p1_outcome"], b["target_release"], b["reason"] = "MKR1_SERVED_NO_LEXICAL_PASSAGES", "MKR-2 (Hindi-gap rectification)", "HINDI_LEXICAL_GAP"
            else:
                b["p1_outcome"], b["target_release"], b["reason"] = "MKR1_SERVED", "MKR-1 (carried into MKR-2 FULL)", "IN_RELEASE_OF_RECORD"
            if m & {"C5_WORKING_STORE_PRESERVATION", "C12_ACQUIRED_NOT_INGESTED"}:
                b["reason"] += ",SA_F1_COPY_OF_MKR1_BINARY"
        elif "C14_PRESERVATION" in m:
            b["p1_outcome"], b["target_release"], b["reason"] = "MKR2_ADMISSION_CANDIDATE", "MKR-2 (subject to H-G2)", "C14_CORE"
        elif "C13_PUBLIC_SOURCE_ACQUISITION" in m:
            row = c13_by_sha.get(s, {})
            if row.get("access_eligibility", "").startswith("HOLD"):
                b["p1_outcome"], b["target_release"], b["reason"] = "HELD_ACCESS_MARKING_REVIEW", "after human marking check", "C13_HOLD_MARKING_TERM_FOUND"
            else:
                b["p1_outcome"], b["target_release"], b["reason"] = "MKR2_ADMISSION_CANDIDATE", "MKR-2 (subject to H-G2)", "C13_PUBLIC_OFFICIAL"
            if row.get("integrity", "").startswith("PIN_MISMATCH"):
                b["reason"] += ",C13_PIN_MISMATCH_RECORDED"
                exceptions.append({"code": "C13_DOWNLOAD_PIN_MISMATCH", "sha256": s, "target_id": row.get("target_id"),
                                   "note": "downloaded bytes differ from the locator's md5/size pin; identity check in P2"})
        elif "C5_WORKING_STORE_PRESERVATION" in m:
            ids = sorted(b["sources"])
            if any("HELD" in i for i in ids):
                b["p1_outcome"], b["target_release"], b["reason"] = "HELD_PENDING_HOLD_REASON_REVIEW", "none until reviewed", "C5_ER_2023_HELD"
            elif any(i.startswith(C5_MKR2_PREFIXES) for i in ids):
                b["p1_outcome"], b["target_release"], b["reason"] = "MKR2_ADMISSION_CANDIDATE", "MKR-2 (subject to H-G1/H-G2)", "C5_STATUTORY_SUBSET"
            else:
                b["p1_outcome"], b["target_release"], b["reason"] = "PENDING_IDENTITY_RELEVANCE_RENDITION_LINK", "reconciliation plan (MKR-3 candidate)", "C5_OTHER"
        elif "C12_ACQUIRED_NOT_INGESTED" in m:
            b["p1_outcome"], b["target_release"], b["reason"] = "RELEVANCE_REVIEW_REQUIRED", "after relevance review", "C12_EARLIER_KEYWORD_DELETION_T1_SIGNAL"
        else:
            b["p1_outcome"], b["target_release"], b["reason"] = "UNCLASSIFIED", None, "NO_RULE"
            exceptions.append({"code": "UNCLASSIFIED_BINARY", "sha256": s})
        if b["bytes"] is None:
            exceptions.append({"code": "SIZE_UNKNOWN", "sha256": s})

    brows = []
    for s in sorted(binaries):
        b = binaries[s]
        brows.append({"sha256": s, "bytes": b["bytes"], "memberships": sorted(b["memberships"]),
                      "doc_ids": sorted(b["doc_ids"]), "c5_c12_source_ids": sorted(b["sources"]),
                      "sa_f1": sorted(b.get("sa_f1", []), key=dumps), "custody": b["custody"],
                      "p1_outcome": b["p1_outcome"], "reason": b["reason"], "target_release": b["target_release"],
                      "observations": sum(1 for o in observations if o["sha256"] == s) if False else None})
    obs_count = collections.Counter(o["sha256"] for o in observations)
    for r in brows:
        r["observations"] = obs_count[r["sha256"]]
    observations.sort(key=lambda o: (o["sha256"], o["observation_source"], dumps(o["locator"])))

    # cross-tabs (H-G1: balanced)
    by_outcome = collections.Counter(r["p1_outcome"] for r in brows)
    by_member_outcome = collections.Counter((",".join(r["memberships"]), r["p1_outcome"]) for r in brows)
    lrec = collections.Counter((r["disposition_27nov"], r["disposition_28nov"], r["access_r2"], r["review"]["decision"] if r["review"] else None,
                                r["reconciled_disposition"]) for r in local_rows if r["disposition_27nov"] != r["disposition_28nov"])
    crit_fail = collections.Counter(c["criterion"] for r in local_rows if r["review"] for c in r["review"]["criteria"] if c["result"] == "FAIL")
    sa_f1_new = sum(1 for r in brows if (set(r["memberships"]) & {"C5_WORKING_STORE_PRESERVATION", "C12_ACQUIRED_NOT_INGESTED"})
                    and not (set(r["memberships"]) - {"C5_WORKING_STORE_PRESERVATION", "C12_ACQUIRED_NOT_INGESTED"}))
    summary = {
        "schema": SCHEMA,
        "inputs": {"handover_manifest_sha256": sha_file(handover), "canonical_tree_revision": CANONICAL,
                   "canonical_tree_cache_sha256": sha_file(Path(paths_cfg["TREE"])),
                   "sa_f1_draft_sha256": sha_file(repo / "legal_knowledge/audit_work/V3-STREAM-A/SA_F1_DRAFT_DISPOSITIONS.json"),
                   "mkr1_outcome_register_sha256": sha_file(repo / "app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json"),
                   "c13_acquisition_manifest_sha256": sha_file(repo / "legal_knowledge/audit_work/C13-A7-ACQUISITION/acquisition/ACQUISITION_MANIFEST_C13.csv"),
                   **local_pins},
        "population": {"handover_identities": len(hv["document_records"]), "sa_f1_physical_observations": len(f1["rows"]),
                       "sa_f1_new_unique_binaries": sa_f1_new, "unique_binaries": len(brows), "observations": len(observations)},
        "balance": {"handover_plus_new_equals_unique": len(hv["document_records"]) + sa_f1_new == len(brows),
                    "every_binary_has_one_outcome": all(r["p1_outcome"] for r in brows),
                    "every_binary_observed": all(r["observations"] >= 1 for r in brows)},
        "binaries_by_p1_outcome": dict(sorted(by_outcome.items())),
        "binaries_by_membership_and_outcome": {f"{k[0]} | {k[1]}": v for k, v in sorted(by_member_outcome.items())},
        "local_sa_f2": {
            "identities": len(local_rows), "generation_differences": sum(1 for r in local_rows if r["disposition_27nov"] != r["disposition_28nov"]),
            "held_under_r2_among_differences": sum(1 for r in local_rows if r["disposition_27nov"] != r["disposition_28nov"] and r["held"]),
            "restoration_candidates_reviewed": sum(1 for r in local_rows if r["review"]),
            "restored": sum(1 for r in local_rows if r["review"] and r["review"]["decision"] == "RESTORE_27NOV_DISPOSITION"),
            "kept_after_review": sum(1 for r in local_rows if r["review"] and r["review"]["decision"] == "KEEP_28NOV_DISPOSITION"),
            "criterion_failures": dict(crit_fail),
            "transitions(27nov | 28nov | r2 | review | reconciled)": {" | ".join(map(str, k)): v for k, v in sorted(lrec.items(), key=str)},
            "reconciled_dispositions": dict(sorted(collections.Counter(r["reconciled_disposition"] for r in local_rows).items())),
            "held_total_under_r2": sum(1 for r in local_rows if r["held"]),
        },
        "named_exceptions": sorted(exceptions, key=dumps),
        "not_decided_here": "admission (P2 / H-G2), legal identity, legal authority; all records remain T0_RESEARCH_ONLY",
    }
    return {"BINARY_REGISTER.jsonl": brows, "OBSERVATION_REGISTER.jsonl": observations,
            "LOCAL_DISPOSITION_RECONCILIATION.jsonl": local_rows, "summary": summary}


def render(out: dict) -> dict[str, bytes]:
    files = {}
    for name in ("BINARY_REGISTER.jsonl", "OBSERVATION_REGISTER.jsonl", "LOCAL_DISPOSITION_RECONCILIATION.jsonl"):
        files[name] = ("".join(dumps(r) + "\n" for r in out[name])).encode("utf-8")
    s = dict(out["summary"])
    s["outputs"] = {n: {"sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b), "rows": b.count(b"\n")} for n, b in files.items()}
    files["P1_INVENTORY_SUMMARY.json"] = (json.dumps(s, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    home = Path(os.path.expanduser("~")).name
    for n, b in files.items():
        t = b.decode("utf-8")
        if re.search(r"[A-Za-z]:\\\\|[A-Za-z]:/", t) or (home and home in t) or "relative_path" in t or "filename" in t:
            raise SystemExit(f"leak check failed in {n}")
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    files = render(build(json.loads(Path(a.paths).read_text(encoding="utf-8")), Path(a.repo)))
    out = Path(a.out)
    if a.check:
        bad = [n for n, b in files.items() if not (out / n).is_file() or (out / n).read_bytes() != b]
        print("CHECK", "FAIL " + ",".join(bad) if bad else "OK")
        return 1 if bad else 0
    out.mkdir(parents=True, exist_ok=True)
    for n, b in files.items():
        (out / n).write_bytes(b)
    print(files["P1_INVENTORY_SUMMARY.json"].decode()[:6000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
