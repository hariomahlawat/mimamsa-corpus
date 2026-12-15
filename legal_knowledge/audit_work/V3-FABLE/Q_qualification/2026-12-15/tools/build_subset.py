"""Derive the qualified subset and the review queue from QUALIFICATION_RECORDS.jsonl. Pure function of its inputs.

Usage: python -I build_subset.py <records.jsonl> <fetch_plan.json> <signature_coverage.jsonl> <out_dir>

A copy enters the subset only when ALL hold: it is in the build's fetch plan; file_integrity VERIFIED;
source_completeness ESTABLISHED under a named rule; text is not OCR-derived; text_fidelity REDERIVED_IDENTICAL or
REDERIVED_NEAR. legal_validity is NOT_ASSESSED for every record and is not a condition: it is a different question.
"""
import sys, json, re, collections
from pathlib import Path
recs = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
plan = set(json.load(open(sys.argv[2], encoding="utf-8"))["canonical"]["doc_ids"])
sig = {json.loads(l)["doc_id"]: json.loads(l) for l in open(sys.argv[3], encoding="utf-8")}
out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
def group(d):
    for pat, name in ((r"^act-", "statute"), (r"^(rules|regs|xorder)-", "rules_regulations"), (r"^notif", "notification"),
                      (r"^aft-", "aft"), (r"^sc-", "supreme_court"), (r"^hc-delhi", "hc_delhi"), (r"^hc-ph", "hc_punjab_haryana"),
                      (r"^hc-jkl", "hc_jkl"), (r"^hc-allahabad", "hc_allahabad")):
        if re.search(pat, d): return name
    return "other"
sub, queue, stats = [], [], collections.defaultdict(collections.Counter)
for r in recs:
    d = r["doc_id"]; g = group(d); sc = r["source_completeness"]; stats[g]["records"] += 1
    if d not in plan: stats[g]["not_in_fetch_plan"] += 1; continue
    stats[g]["in_fetch_plan"] += 1
    ok = (r["file_integrity"]["state"] == "VERIFIED" and sc["state"] == "ESTABLISHED"
          and r["text_fidelity"]["state"] in ("REDERIVED_IDENTICAL", "REDERIVED_NEAR"))
    if ok:
        stats[g]["qualified"] += 1; stats[g]["qualified_" + sc["rule"]] += 1
        sub.append({"doc_id": d, "original_sha256": r["original_sha256"], "derived_text_sha256": r["derived_text_sha256"],
                    "corpus_revision": r["corpus_revision"], "pages": r["file_integrity"]["pages"], "bytes": r["file_integrity"]["bytes"],
                    "completeness_rule": sc["rule"], "completeness_evidence": sc["evidence"],
                    "text_fidelity": r["text_fidelity"]["state"], "legal_validity": "NOT_ASSESSED", "tool": r["tool"]})
        continue
    why = ("FILE_INTEGRITY_" + r["file_integrity"]["state"] if r["file_integrity"]["state"] != "VERIFIED" else
           "OCR_DERIVED_TEXT" if r["text_fidelity"]["state"] == "OCR_DERIVED" else
           "COMPLETE_BUT_TEXT_DIVERGENT" if sc["state"] == "ESTABLISHED" else
           "STATUTE_SECTIONS_VERIFIED_END_NOT_ANCHORED" if (sc.get("rules_not_met", {}).get("SC-2") or {}).get("sections_verified") else
           "PAGE_LABELS_PRESENT_BUT_NOT_MATCHING" if sc.get("review_hint") else
           "SIGNED_WHOLE_FILE_AWAITING_SIGNATURE_VALIDATION" if (sig.get(d) or {}).get("a_signature_byte_range_covers_whole_file") else
           "NO_AUTOMATED_EVIDENCE")
    stats[g][why] += 1
    queue.append({"doc_id": d, "original_sha256": r["original_sha256"], "group": g, "reason": why,
                  "detail": sc.get("review_hint") or sc.get("rules_not_met") or r["file_integrity"].get("detail")})
for name, rows in (("QUALIFIED_SUBSET.jsonl", sub), ("NOT_QUALIFIED_REGISTER.jsonl", queue)):
    with open(out / name, "w", encoding="utf-8", newline="\n") as f:
        for x in rows: f.write(json.dumps(x, sort_keys=True) + "\n")
json.dump({g: dict(v) for g, v in sorted(stats.items())}, open(out / "SUMMARY.json", "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
tot = collections.Counter()
for g, v in sorted(stats.items()):
    print(g, dict(v)); tot.update(v)
print("TOTAL", dict(tot))
