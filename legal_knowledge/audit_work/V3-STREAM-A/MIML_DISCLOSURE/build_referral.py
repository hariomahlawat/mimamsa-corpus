"""C4 referral register: joins the uncapped 12-word fingerprint scan and the strict 40-word disclosure report, file by
file. Locations, counts, hash prefixes and commits only. The four classification columns are left EMPTY for the
authorised C4 reviewer; nothing here classifies a match.

    python -I build_referral.py RESCAN_FINDINGS.jsonl STRICT_DISCLOSURE.json OUT.csv
"""
from __future__ import annotations

import csv
import json
import sys

CATEGORIES = ("VERIFIED_PUBLIC_STATUTORY_OR_JUDICIAL_WORDING", "LEGITIMATE_QUOTATION_ESTABLISHED_REUSE_BASIS",
              "MANUAL_DERIVED_REMOVE_OR_RESTRICT", "UNRESOLVED_PROVENANCE")


def main() -> int:
    fp12, strict = {}, {}
    for l in open(sys.argv[1], encoding="utf-8"):
        if l.strip():
            x = json.loads(l)
            fp12.setdefault(x["path"], []).append(x["line"])
    for f in json.load(open(sys.argv[2], encoding="utf-8"))["files"]:
        strict[f["path"]] = f
    rows = []
    for p in sorted(set(fp12) | set(strict)):
        s = strict.get(p, {})
        parts = p.split("/")
        area = parts[2] if len(parts) > 2 and parts[1] == "audit_work" else "/".join(parts[:2])
        lines = sorted(set(fp12.get(p, [])))
        rows.append({
            "path": p, "area": area, "v3": "yes" if area.startswith("V3-") else "no",
            "fp12_matches": len(fp12.get(p, [])), "fp12_lines": " ".join(map(str, lines[:40])) + (" ..." if len(lines) > 40 else ""),
            "strict_class": s.get("class", ""), "strict_longest_run": s.get("longest_run", ""),
            "strict_words_in_runs": s.get("words_in_runs", ""),
            "region_appendix_forms_words": (s.get("regions") or {}).get("APPENDIX_FORMS", ""),
            "region_general_index_words": (s.get("regions") or {}).get("GENERAL_INDEX", ""),
            "region_body_words": (s.get("regions") or {}).get("BODY", ""),
            "strict_fails_40": "yes" if s.get("class") == "PASSAGE" else "",
            "added_by_commit": s.get("added_by_commit", ""),
            "reviewer_category": "", "reuse_basis": "", "decision_ref": "", "reviewer": "", "reviewed_on": ""})
    order = {"PASSAGE": 0, "SENTENCE": 1, "SHORT": 2, "": 3}
    rows.sort(key=lambda r: (order[r["strict_class"]], -r["fp12_matches"], r["path"]))
    with open(sys.argv[3], "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    cls = {}
    for r in rows:
        cls[r["strict_class"] or "fp12_only"] = cls.get(r["strict_class"] or "fp12_only", 0) + 1
    print(json.dumps({"files": len(rows), "by_strict_class": cls, "with_fp12": sum(1 for r in rows if r["fp12_matches"]),
                      "v3_files": sum(r["v3"] == "yes" for r in rows), "categories_for_reviewer": CATEGORIES}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
