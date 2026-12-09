"""Consolidated manual recovery list: the OFFICIAL_SOURCE_MANUAL rows of TRUNCATED_RECOVERY_REGISTER.jsonl grouped
into distinct judgments. Two rows are one judgment when one's bytes are a strict prefix of the other's, on the same date
(common judgments, as the register established). Read-only apart from the two outputs.

    python -I build_manual_list.py <REGISTER_JSONL> <OUT_DIR> <CAS_DIR> [<CAS_DIR> ...]

The "metadata hint" column is NOT a relevance decision: HC/SC relevance needs item-level review (owner rule 2026-12-06).
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from pathlib import Path

# a party with a service rank, or an AFT link (the register's basis); organisation names alone (e.g. a supplier v.
# "HQ of MoD (Army)") are not a hint
HINT = re.compile(r"\b(EX[ .-]|SEP\b|SEPOY|NAIK|HAVILDAR|HAV\b|SUBEDAR|SUB\b|LT\b|COL\b|MAJ\b|MAJOR\b|CAPT\b|CPL\b|"
                  r"SGT\b|GNR\b|NK\b|L/NK|RFN|SWR|CFN|JWO|MWO|PO\b|WG CDR|SQN LDR|FLT LT|BRIG\b|GEN\b|AFT\b|"
                  r"ARMED FORCES TRIBUNAL)\b", re.I)


def blob(sha, cas_dirs):
    for c in cas_dirs:
        p = c / sha[:2] / sha
        if p.is_file():
            return p.read_bytes()
    return None


def main() -> int:
    reg, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    cas = [Path(x) for x in sys.argv[3:]]
    rows = [json.loads(l) for l in reg.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r["disposition"] == "OFFICIAL_SOURCE_MANUAL"]
    data = {r["sha256"]: blob(r["sha256"], cas) for r in rows}
    parent = {r["sha256"]: r["sha256"] for r in rows}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for a in rows:
        for b in rows:
            da, db = data[a["sha256"]], data[b["sha256"]]
            if a is not b and a["issue_date"] == b["issue_date"] and da and db and len(da) < len(db) and db.startswith(da):
                parent[find(a["sha256"])] = find(b["sha256"])
    groups = {}
    for r in rows:
        groups.setdefault(find(r["sha256"]), []).append(r)
    items = []
    for members in groups.values():
        members.sort(key=lambda r: -r["bytes"])
        lead = members[0]
        cases = sorted({c for m in members for c in m.get("case_numbers") or []})
        cnrs = sorted({m.get("cnr") for m in members if m.get("cnr")})
        exp = lead.get("signature_byterange_complete_bytes")
        hint = any(HINT.search(m.get("title") or "") for m in members)
        items.append({"case_numbers": cases, "cnrs": cnrs, "decision_date": lead["issue_date"],
                      "title": lead.get("title"), "judges": lead.get("judges"),
                      "expected_complete_bytes": exp, "corpus_rows": len(members),
                      "corpus_doc_ids": [m["doc_id"] for m in members],
                      "truncated_sha256": [m["sha256"] for m in members], "truncated_bytes": [m["bytes"] for m in members],
                      "build_state": sorted({m.get("build_reason") for m in members}),
                      "metadata_hint_armed_forces": hint,
                      "official_lookup": (lead.get("official_source") or {}).get("lookup_keys")})
    items.sort(key=lambda i: (not i["metadata_hint_armed_forces"], i["decision_date"], i["case_numbers"]))
    for n, i in enumerate(items, 1):
        i["item"] = n
    (out_dir / "MANUAL_RECOVERY_LIST.json").write_text(json.dumps({"record_kind": "v3_streamA_manual_recovery_list",
        "distinct_judgments": len(items), "corpus_rows": len(rows), "items": items}, indent=1, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["item", "case_numbers", "cnrs", "decision_date", "expected_complete_bytes", "metadata_hint_armed_forces", "title"])
    for i in items:
        w.writerow([i["item"], "; ".join(i["case_numbers"]), "; ".join(i["cnrs"]), i["decision_date"],
                    i["expected_complete_bytes"] or "", "yes" if i["metadata_hint_armed_forces"] else "review", i["title"]])
    (out_dir / "MANUAL_RECOVERY_LIST.csv").write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    print(len(items), "distinct judgments from", len(rows), "rows;", sum(i["metadata_hint_armed_forces"] for i in items), "with an armed-forces metadata hint")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
