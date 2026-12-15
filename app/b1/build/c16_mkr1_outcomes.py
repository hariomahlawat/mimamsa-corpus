"""C16 MKR-1 document outcome register: every selected document reconciled to exactly one outcome (S4-03, owner §7).

    <build venv>/python -I app/b1/build/c16_mkr1_outcomes.py --build <build dir> --out-json <f> --out-md <f>

Inputs (read-only): the selected population (`eligible_doc_ids` of DRY_RUN_POPULATION.json, the fetch plan's selection
basis), the build's S2 VALIDATION.json (conversion drops), and the signed S8 bundle: data/documents.jsonl,
data/derived_text.jsonl, originals/, the search index docs table and the graph nodes. Nothing is changed.

Outcome per document (first matching rule):
  EXCLUDED_SOURCE_DEFECT          dropped in S2 (e.g. PDF_UNOPENABLE: truncated preserved original); not served
  MISSING_FROM_RELEASE            selected and not dropped, but absent from the release (a build defect: must be 0)
  SERVED_NO_LEXICAL_PASSAGES      shipped and servable, but contributes no lexical passage (no indexable text)
  SERVED                          shipped, text derivative present, original present, in the lexical index
Every document also records whether it appears in the graph.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
POP = REPO / "app" / "b1" / "evidence" / "c16_s4_corpus" / "DRY_RUN_POPULATION.json"


def _jsonl(p: Path):
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def build_register(build: Path) -> dict:
    pop = json.loads(POP.read_text(encoding="utf-8"))
    selected = list(pop["eligible_doc_ids"])
    if len(selected) != len(set(selected)):
        raise SystemExit("duplicate doc_id in the selected population")
    s2 = json.loads((build / "S2" / "VALIDATION.json").read_text(encoding="utf-8"))["conversion"]["canonical"]
    dropped = {d["doc_id"]: d["reason"] for d in s2["dropped"]}
    b = build / "S8" / "bundle"
    docs = {}
    for r in _jsonl(b / "data" / "documents.jsonl"):
        docs[r["doc_id"]] = r
    derived = collections.Counter(r.get("doc_id") for r in _jsonl(b / "data" / "derived_text.jsonl"))
    originals = {p.name.split(".")[0] for p in (b / "originals").rglob("*") if p.is_file()}
    con = sqlite3.connect(f"file:{b / 'accelerators' / 'search-index' / 'search.sqlite'}?mode=ro", uri=True)
    lexical = {row[0] for row in con.execute("select doc_id from docs")}
    con.close()
    graph_docs = set()
    for n in _jsonl(b / "accelerators" / "graph" / "graph_nodes.jsonl"):
        for k in ("doc_id", "source_doc_id"):
            if n.get(k):
                graph_docs.add(n[k])
    rows, counts = [], collections.Counter()
    for d in selected:
        rec = docs.get(d)
        sha = (rec or {}).get("source_copy", {}).get("sha256")
        has_orig = bool(sha) and sha in originals
        if d in dropped:
            outcome, reason = "EXCLUDED_SOURCE_DEFECT", dropped[d]
        elif rec is None:
            outcome, reason = "MISSING_FROM_RELEASE", "selected, not dropped, absent from data/documents.jsonl"
        elif d not in lexical:
            outcome, reason = "SERVED_NO_LEXICAL_PASSAGES", "shipped; no lexical passage indexed (no indexable text)"
        else:
            outcome, reason = "SERVED", None
        counts[outcome] += 1
        rows.append({"doc_id": d, "outcome": outcome, "reason": reason,
                     "doc_type": (rec or {}).get("doc_type"), "original_sha256": sha,
                     "shipped_record": rec is not None, "original_in_bundle": has_orig,
                     "derived_text_records": derived.get(d, 0), "lexical_indexed": d in lexical, "in_graph": d in graph_docs,
                     "legal_approval": (rec or {}).get("status_axes", {}).get("legal_approval", {}).get("value")})
    extra = sorted(set(docs) - set(selected))
    shipped = [r for r in rows if r["shipped_record"]]
    checks = {
        "every_selected_document_has_one_outcome": len(rows) == len(selected) == sum(counts.values()),
        "no_document_missing_from_release": counts["MISSING_FROM_RELEASE"] == 0,
        "no_unselected_document_shipped": not extra,
        "every_shipped_document_has_its_original": all(r["original_in_bundle"] for r in shipped),
        "every_shipped_document_has_derived_text": all(r["derived_text_records"] > 0 for r in shipped),
        "no_shipped_document_legally_approved": all(r["legal_approval"] in (None, "T0_RESEARCH_ONLY") for r in shipped),
    }
    by_type = collections.Counter((r["doc_type"] or "not_shipped", r["outcome"]) for r in rows)
    body = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "record_kind": "c16_mkr1_outcome_register", "level": "FULL-CORPUS (development build 1)",
        "build": str(build), "release_id": json.loads((b / "RELEASE.json").read_text(encoding="utf-8")).get("release_id"),
        "selected": len(selected), "outcomes": dict(sorted(counts.items())),
        "by_type": {f"{t}/{o}": n for (t, o), n in sorted(by_type.items())},
        "unselected_shipped": extra, "checks": checks, "ok": all(checks.values()),
        "documents_sha256": hashlib.sha256(body).hexdigest(), "documents": rows,
    }


def render_md(reg: dict) -> str:
    lines = ["# MKR-1 document outcome register (build 1)", "",
             f"Release `{reg['release_id']}`. Level: {reg['level']}. Machine-readable: `OUTCOME_REGISTER.json` "
             f"(documents digest `{reg['documents_sha256'][:16]}…`).", "",
             "| Outcome | Documents |", "| --- | --- |"]
    lines += [f"| `{k}` | {v:,} |" for k, v in reg["outcomes"].items()]
    lines += [f"| **Selected** | **{reg['selected']:,}** |", "", "## Checks", "", "| Check | Result |", "| --- | --- |"]
    lines += [f"| {k.replace('_', ' ')} | {'PASS' if v else 'FAIL'} |" for k, v in reg["checks"].items()]
    lines += ["", "## Documents not plainly SERVED", "", "| doc_id | Outcome | Reason | Graph |", "| --- | --- | --- | --- |"]
    lines += [f"| `{r['doc_id']}` | `{r['outcome']}` | {r['reason']} | {'yes' if r['in_graph'] else 'no'} |"
              for r in reg["documents"] if r["outcome"] != "SERVED"]
    lines += ["", "## By document type", "", "| Type / outcome | Documents |", "| --- | --- |"]
    lines += [f"| {k} | {v:,} |" for k, v in reg["by_type"].items()]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", type=Path, required=True)
    ap.add_argument("--out-json", type=Path, required=True)
    ap.add_argument("--out-md", type=Path, required=True)
    a = ap.parse_args(argv)
    reg = build_register(a.build)
    a.out_json.write_text(json.dumps(reg, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    a.out_md.write_text(render_md(reg), encoding="utf-8")
    print(json.dumps({"ok": reg["ok"], "outcomes": reg["outcomes"], "checks": reg["checks"]}, indent=1))
    return 0 if reg["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
