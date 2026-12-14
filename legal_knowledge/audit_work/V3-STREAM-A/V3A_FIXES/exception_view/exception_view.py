"""Read-only federated exception view of one finished kbuild build (proposal tool; enforces nothing).

Builds one row per effective exclusion from the build's own enforcing records, then reconciles every row against the
delivered release surfaces (S7 release tree). Restricted wording never enters the view: rows carry identifiers, hashes,
reason codes and record references only.

Rows (source record -> reason class):
  S2/CONVERTED.json report.canonical.held[]         -> HELD_COPY (doc_id + source sha256; disposition, complete copy)
  S2/MIML_PUBLIC_RECONCILE.json ineligible{reason}   -> INELIGIBLE:<reason> (doc_id)
  S2/MIML_PUBLIC_RECONCILE.json restricted[]         -> RESTRICTED (doc_id)
Aggregate-only (the build records a count, not identities):
  S1/INVENTORY.json layout.reconcile_inputs.restricted_skipped_before_download, layout.restricted_skipped_before_download
  S5/REF_IMPORT.json g06_binding.s4_declared_unbound_not_served

Cross-record checks:
  CONVERTED.held == VALIDATION.held; S8 signing reconcile ineligible/restricted == S2 (when both present).
Delivered-surface checks (per row):
  data/documents.jsonl doc_id; corpus-v2/identities.jsonl doc_id; corpus-v2/admissions.jsonl doc_id (+ decision);
  originals/<sha256>.* for held source bytes; complete copy present for COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS.
Result: PASS only when every row reconciles (absent from serving surfaces, or present only as an authorised reference
such as a non-admitting admission decision), and the cross-record checks agree; otherwise FAIL with reasons.

Usage: python exception_view.py <build_dir> <private_out.json>
Prints the aggregate (counts, result, sha256 of the private view) to stdout.
"""
import hashlib, json, os, sys, collections

# Owner decision 2026-12-14 ("Keep, note the limit"): documents that are public-comparison ineligible for these
# reasons stay served, with the limitation recorded on each row. Access-marked documents are not covered.
SERVED_WITH_RECORDED_LIMITATION = {
    "c5_provenance_undocumented": "source copy is a C5 copy of undocumented provenance; not usable as a public comparison witness",
    "host_not_allow_listed": "source host is not on the allow-list; not usable as a public comparison witness",
}

def load(b, p):
    fp = os.path.join(b, p)
    return json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else None

def jsonl_index(fp, key="doc_id"):
    """Index JSONL rows by a dotted key path (e.g. subject.doc_id)."""
    out = collections.defaultdict(list)
    if os.path.exists(fp):
        with open(fp, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    o = json.loads(line); v = o
                    for part in key.split('.'): v = v.get(part) if isinstance(v, dict) else None
                    out[v].append(o)
    return out

def main(b, out_path):
    rel = os.path.join(b, "S7", "release")
    conv = load(b, "S2/CONVERTED.json"); val = load(b, "S2/VALIDATION.json")
    rec = load(b, "S2/MIML_PUBLIC_RECONCILE.json"); sig = load(b, "S8/MIML_SIGNING_PUBLIC_RECONCILE.json")
    inv = load(b, "S1/INVENTORY.json"); ref = load(b, "S5/REF_IMPORT.json")
    docs = jsonl_index(os.path.join(rel, "data", "documents.jsonl"))
    idents = jsonl_index(os.path.join(rel, "corpus-v2", "identities.jsonl"))
    adms = jsonl_index(os.path.join(rel, "corpus-v2", "admissions.jsonl"), "subject.doc_id")
    originals = {n.split(".")[0] for n in os.listdir(os.path.join(rel, "originals"))} if os.path.isdir(os.path.join(rel, "originals")) else set()
    problems, rows = [], []

    held = conv["report"]["canonical"]["held"] if conv else []
    if val is not None and val["conversion"]["canonical"]["held"] != held:
        problems.append("CROSS_RECORD: S2 CONVERTED.held != VALIDATION.held")
    for h in held:
        rows.append({"level": "copy", "doc_id": h["doc_id"], "sha256": h["sha256"], "reason": "HELD_COPY:" + h["reason"],
                     "disposition": h["disposition"], "complete_copy_sha256": h.get("complete_copy_sha256"),
                     "enforcing_record": "S2/CONVERTED.json report.canonical.held",
                     "register_sha256": conv["report"]["canonical"]["held_register"]["sha256"]})
    for reason, ids in (rec or {}).get("ineligible", {}).items():
        for d in ids:
            rows.append({"level": "public_comparison", "doc_id": d, "sha256": None, "reason": "PUBLIC_COMPARISON_INELIGIBLE:" + reason,
                         "enforcing_record": "S2/MIML_PUBLIC_RECONCILE.json ineligible (public comparison set only)"})
    for d in (rec or {}).get("restricted", []):
        rows.append({"level": "document", "doc_id": d, "sha256": None, "reason": "RESTRICTED",
                     "enforcing_record": "S2/MIML_PUBLIC_RECONCILE.json restricted"})
    if rec and sig:
        for k in ("ineligible", "restricted"):
            if rec.get(k) != sig.get(k): problems.append(f"CROSS_RECORD: S8 signing reconcile {k} differs from S2")

    for r in rows:
        d = r["doc_id"]; surf = {}
        surf["documents"] = len(docs.get(d, []))
        surf["identities"] = len(idents.get(d, []))
        decisions = sorted({a.get("decision") for a in adms.get(d, [])})
        surf["admission_decisions"] = decisions
        if r["sha256"]: surf["original_bytes_served"] = r["sha256"] in originals
        if r.get("disposition") == "COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS":
            surf["complete_copy_served"] = (r.get("complete_copy_sha256") in originals) if r.get("complete_copy_sha256") else None
        r["surfaces"] = surf
        issues = []
        if surf["documents"]: issues.append("SERVED_IN_documents.jsonl")
        if surf.get("original_bytes_served"): issues.append("HELD_BYTES_IN_originals")
        if any(x and x.startswith("ADMITTED") for x in decisions): issues.append("ADMITTED_DECISION_PRESENT")
        if surf.get("complete_copy_served") is False: issues.append("COMPLETE_COPY_NOT_SERVED")
        if r["level"] == "public_comparison":
            # public-witness eligibility only. Served documents under an owner-decided reason carry the limitation;
            # any other served public-comparison-ineligible document has no decision and is reported as such
            reason = r["reason"].split(":", 1)[1]
            if surf["documents"] and reason in SERVED_WITH_RECORDED_LIMITATION:
                r["reconciliation"] = "SERVED_WITH_RECORDED_LIMITATION"; r["limitation"] = SERVED_WITH_RECORDED_LIMITATION[reason]
            elif surf["documents"]:
                r["reconciliation"] = "SERVED_WITHOUT_DECISION"; problems.append(f"{r['reason']} {d}: SERVED_WITHOUT_DECISION")
            else:
                r["reconciliation"] = "NOT_SERVED"
            r["issues"] = issues
        else:
            r["reconciliation"] = "PASS" if not issues else "FAIL"
            r["issues"] = issues
            if issues: problems.append(f"{r['reason']} {d}: {','.join(issues)}")

    aggregates = {
        "s1_restricted_skipped_before_download": (inv or {}).get("layout", {}).get("restricted_skipped_before_download"),
        "s1_reconcile_inputs_restricted_skipped_before_download": (inv or {}).get("layout", {}).get("reconcile_inputs", {}).get("restricted_skipped_before_download"),
        "s5_g06_declared_unbound_not_served": ((ref or {}).get("g06_binding") or {}).get("s4_declared_unbound_not_served"),
    }
    view = {"record_kind": "mimamsa_exception_view_proposal/0", "build": os.path.basename(os.path.normpath(b)),
            "rows": sorted(rows, key=lambda r: (r["reason"], r["doc_id"], r["sha256"] or "")), "aggregates": aggregates,
            "problems": problems, "result": "PASS" if not problems else "FAIL"}
    data = json.dumps(view, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    with open(out_path, "wb") as f: f.write(data)
    summary = {"build": view["build"], "rows": len(rows),
               "by_reason": dict(sorted(collections.Counter(r["reason"] for r in rows).items())),
               "release_exclusion_rows": sum(r["level"] != "public_comparison" for r in rows),
               "release_exclusion_rows_reconciled": sum(r["reconciliation"] == "PASS" for r in rows),
               "public_comparison_rows": sum(r["level"] == "public_comparison" for r in rows),
               "public_comparison_rows_served_in_documents": sum(r["level"] == "public_comparison" and r["surfaces"]["documents"] > 0 for r in rows),
               "public_comparison_by_reconciliation": dict(collections.Counter(r["reconciliation"] for r in rows if r["level"] == "public_comparison")),
               "admission_decisions_of_excluded_identities": dict(collections.Counter(x for r in rows for x in r["surfaces"]["admission_decisions"])),
               "rows_with_identity_in_identities_jsonl": sum(bool(r["surfaces"]["identities"]) for r in rows),
               "aggregates": aggregates, "problems": len(problems), "result": view["result"],
               "private_view_sha256": hashlib.sha256(data).hexdigest()}
    print(json.dumps(summary, indent=1))
    return 0 if view["result"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
