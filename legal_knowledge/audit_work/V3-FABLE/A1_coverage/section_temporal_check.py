"""Section-level and temporal coverage check for a SOURCE_CITATION_SET (complements Stream A's source_coverage_report.py).

Stream A's tool reports section citations as INSTRUMENT_ONLY. This check goes one level down, using the corpus
section records (data/sections/<doc_id>/*.json), and answers two questions per section citation:
  1. Is there a section record for this number?
  2. If the citation carries required_as_of, can the corpus show the text AS IT STOOD on that date?

Statuses
  SECTION_PRESENT                 record found; no date asked
  CURRENT_TEXT_APPLIES            date asked; every recorded amendment took effect on or before it
  NO_RECORDED_AMENDMENT           date asked; the record lists no amendment (weak: absence of a footnote is not proof)
  HISTORICAL_TEXT_NOT_HELD        date asked; an amendment took effect after it, and only the current text is held
  VERSION_BOUNDARY_UNDATED        date asked; an amendment has no usable effective date, so the boundary cannot be placed
  SECTION_NOT_FOUND               instrument sections are held but not this number
  INSTRUMENT_NOT_SPLIT            the instrument has no section records
  NO_DOC_ID                       the citation names no corpus doc_id

It reads no protected set (same refusal rule as Stream A), states no law, and writes no local paths.

  python -I section_temporal_check.py --set <citations.json> --sections <data/sections dir> --out-json <f> --out-md <f>
"""
from __future__ import annotations
import argparse, collections, json, re
from pathlib import Path

PROTECTED_WORDS = ("holdout", "hold-out", "blind", "sealed", "protected")


def norm(n: str) -> str:
    return re.sub(r"[^0-9a-z]", "", (n or "").lower())


def load_sections(root: Path) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for d in root.iterdir():
        if d.is_dir():
            recs = {}
            for f in d.glob("*.json"):
                r = json.loads(f.read_bytes())
                recs[norm(str(r.get("number")))] = r
            out[d.name] = recs
    return out


def check(c: dict, secs: dict) -> tuple[str, str]:
    doc = c.get("doc_id")
    if not doc:
        return "NO_DOC_ID", ""
    if doc not in secs or not secs[doc]:
        return "INSTRUMENT_NOT_SPLIT", ""
    r = secs[doc].get(norm(c.get("section", "")))
    if r is None:
        return "SECTION_NOT_FOUND", ""
    hist = r.get("amendment_history") or []
    note = f"record status={r.get('status')}; amendments recorded={len(hist)}"
    asof = c.get("required_as_of")
    if not asof:
        return "SECTION_PRESENT", note
    if not hist:
        return "NO_RECORDED_AMENDMENT", note
    undated = [h for h in hist if not h.get("effective_date")]
    later = [h for h in hist if h.get("effective_date") and h["effective_date"] > asof]
    if later:
        return "HISTORICAL_TEXT_NOT_HELD", note + "; later change: " + "; ".join(f"{h.get('action')} w.e.f. {h['effective_date']}" for h in later)
    if undated:
        return "VERSION_BOUNDARY_UNDATED", note + "; undated: " + "; ".join(f"{h.get('action')} by {h.get('by_ref_raw')} (printed date: {h.get('effective_date_raw')})" for h in undated)
    return "CURRENT_TEXT_APPLIES", note


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, type=Path)
    ap.add_argument("--sections", required=True, type=Path)
    ap.add_argument("--out-json", required=True, type=Path)
    ap.add_argument("--out-md", type=Path)
    a = ap.parse_args()
    if any(w in str(a.set).lower() for w in PROTECTED_WORDS):
        print("PROTECTED_SET_REFUSED")
        return 3
    s = json.loads(a.set.read_bytes())
    if s.get("protected") is not False or s.get("purpose") != "CORPUS_COVERAGE":
        print("SET_REFUSED")
        return 3
    secs = load_sections(a.sections)
    rows = []
    for it in s["items"]:
        for c in it["citations"]:
            if c["citation_type"] == "section":
                st, note = check(c, secs)
                rows.append({"question_id": it["question_id"], "raw": c["raw"], "doc_id": c.get("doc_id"), "section": c.get("section"),
                             "required_as_of": c.get("required_as_of"), "status": st, "note": note})
    rep = {"schema": "mimamsa.v3.fable.section-temporal-check/1", "set_id": s["set_id"],
           "note": "Record presence and version reachability only. Not a statement of law.",
           "instruments_with_section_records": sorted(k for k, v in secs.items() if v),
           "by_status": dict(collections.Counter(r["status"] for r in rows)), "rows": rows}
    a.out_json.write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if a.out_md:
        md = [f"# Section and version coverage: {s['set_id']}", "", rep["note"], "",
              "By status: " + ", ".join(f"{k} {v}" for k, v in sorted(rep["by_status"].items())) + ".", "",
              "| Bundle | Provision | As of | Status | Note |", "| --- | --- | --- | --- | --- |"]
        md += [f"| {r['question_id']} | {r['raw']} | {r['required_as_of'] or '-'} | {r['status']} | {r['note']} |" for r in rows]
        a.out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(rep["by_status"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
