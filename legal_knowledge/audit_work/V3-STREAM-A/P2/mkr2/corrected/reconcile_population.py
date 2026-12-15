"""Reconcile the selected MKR-2 population with what the corrected build bundles and the site serves. Read-only.

    python -I reconcile_population.py <BUILD_DIR> <DOC_IDS_FILE> <OUT_JSON>

<BUILD_DIR> is the build's B-... directory. Every number is derived from the build's own records:
- S2/CONVERTED.json for dropped, held (held-copies register, owner decision 2026-12-10) and completeness-flagged
  documents;
- S8/bundle/data/documents.jsonl for the bundled documents;
- S5/REF_IMPORT.json and the S5 site's c16/verdicts.json for served C16 copies and verdicts;
- S9/VERIFY.json for the site importer's served-document count.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _verdict_rows(o, out):
    if isinstance(o, dict):
        if "sha256" in o and "gates" in o:
            out.append(o)
            return
        for v in o.values():
            _verdict_rows(v, out)
    elif isinstance(o, list):
        for v in o:
            _verdict_rows(v, out)


def main() -> int:
    b, ids_file, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    selected = sorted({x.strip() for x in ids_file.read_text(encoding="utf-8").splitlines() if x.strip()})
    conv = json.loads((b / "S2/CONVERTED.json").read_text(encoding="utf-8"))["report"]["canonical"]
    dropped = {d["doc_id"]: d for d in conv.get("dropped", [])}
    flagged = {d["doc_id"] for d in conv.get("completeness_flagged", [])}
    held = {d["doc_id"]: d for d in conv.get("held", [])}   # absent in builds without a pinned held-copies register
    bundled = {}
    with open(b / "S8/bundle/data/documents.jsonl", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            bundled[d["doc_id"]] = d
    rows = []
    _verdict_rows(json.loads(next(b.glob("S5/site/generations/*/c16/verdicts.json")).read_text(encoding="utf-8")), rows)
    c16_docs = {}
    for r in rows:
        c16_docs.setdefault(r["doc_id"], []).append(r)
    verify = json.loads((b / "S9/VERIFY.json").read_text(encoding="utf-8"))["checks"]["site_importer"]
    ref = json.loads((b / "S5/REF_IMPORT.json").read_text(encoding="utf-8"))["c16_import"]

    per_doc, not_served = {}, []
    for doc in selected:
        if doc in dropped:
            state = "DROPPED_AT_S2:" + str(dropped[doc].get("reason"))
        elif doc in held:   # a held document, or its held bytes (by any path), must not be bundled: a failing state
            shipped = (b / "S8/bundle/originals" / f"{held[doc].get('sha256')}.pdf").exists()
            state = "HELD_BUT_BUNDLED" if doc in bundled or shipped else "HELD_AT_S2:" + str(held[doc].get("reason"))
        elif doc not in bundled:
            state = "NOT_BUNDLED_UNEXPLAINED"
        elif doc in c16_docs and not any(r.get("served") for r in c16_docs[doc]) and \
                any(r.get("decision", "").startswith("ADMITTED") for r in c16_docs[doc]):
            state = "BUNDLED_C16_QUARANTINED"
        else:
            state = "SERVED"
        per_doc[doc] = state
        if state != "SERVED":
            r = next((x for x in c16_docs.get(doc, []) if not x.get("served")), {})
            not_served.append({"doc_id": doc, "state": state,
                               "sha256": dropped.get(doc, {}).get("sha256") or held.get(doc, {}).get("sha256") or r.get("sha256"),
                               "codes": r.get("codes"), "truncated_at_source": doc in flagged})
    counts = {}
    for s in per_doc.values():
        counts[s] = counts.get(s, 0) + 1
    served = counts.get("SERVED", 0)
    c16_served_docs = sorted({r["doc_id"] for r in rows if r.get("served")})
    rec = {
        "record_kind": "v3_streamA_mkr2_population_reconciliation",
        "build_id": b.name,
        "selected": len(selected),
        "bundled": len(bundled),
        "bundled_not_selected": len(set(bundled) - set(selected)),
        "states": dict(sorted(counts.items())),
        "served_by_reconciliation": served,
        "served_by_site_importer": verify["served_documents"],
        "served_equal": served == verify["served_documents"],
        "served_c16_copies": len(ref["served_copies"]),
        "served_c16_documents": len(c16_served_docs),
        "served_v1_only_documents": served - len(c16_served_docs),
        "truncated_at_source_flagged": len(flagged),
        **({"held_at_s2": len([d for d in held if per_doc.get(d, "").startswith("HELD_AT_S2:")]),
            "held_register": conv.get("held_register")} if "held_register" in conv else {}),
        "truncated_at_source_served": len([d for d in flagged if per_doc.get(d) == "SERVED"]),
        "not_served": not_served,
        "balance": f"{len(selected)} selected = {served} served + {len(not_served)} not served",
    }
    out.write_text(json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(rec["balance"], "| states", rec["states"], "| site importer", rec["served_by_site_importer"], "| equal", rec["served_equal"])
    return 0 if rec["served_equal"] and "NOT_BUNDLED_UNEXPLAINED" not in counts and "HELD_BUT_BUNDLED" not in counts else 1


if __name__ == "__main__":
    raise SystemExit(main())
