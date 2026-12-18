"""Draft a PROPOSED TC-1 text correction from a built generation (it is never applied until approved).

usage: propose.py <generation S4 tree> <doc_id> <page> <corrected page text file> <method> <verification> <correction_id>
        [--register app/kbuild/config/text_corrections.json] [--supersedes ID] [--discrepancy TEXT ...]

The original page text and the copy's sha256 are read from the generation's own records, so the entry pins exactly the
text it replaces. The corrected text is read as UTF-8 and kept verbatim (no normalisation). Discrepancies in the
ORIGINAL source (for example a word the source itself omits) are recorded, never corrected silently.
Approving is a separate, attributable edit: approval.state APPROVED with by/date/basis, by someone other than the
producer of the corrected text (an agent's own recheck is not independent verification)."""
import argparse, hashlib, json, sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "app" / p) for p in ("importer", "contract")]
from mimamsa_importer.importer import _split_pages  # noqa: E402

ap = argparse.ArgumentParser()
for a in ("tree", "doc_id", "page", "corrected", "method", "verification", "correction_id"):
    ap.add_argument(a)
ap.add_argument("--register", default="app/kbuild/config/text_corrections.json")
ap.add_argument("--supersedes", default=None)
ap.add_argument("--discrepancy", action="append", default=[])
a = ap.parse_args()
tree, page = Path(a.tree), int(a.page)
der = next(json.loads(l) for l in (tree / "data/derived_text.jsonl").open(encoding="utf8") if f'"doc_id": "{a.doc_id}"' in l)
pages = _split_pages((tree / der["text_path"]).read_text(encoding="utf8")) or {}
# Codex PR 151: a page the extraction omitted is drafted against the empty text (as apply() and the vision importer
# treat it), provided the source copy has that page.
if page not in pages:
    doc = next((json.loads(l) for l in (tree / "data/documents.jsonl").open(encoding="utf8") if f'"doc_id": "{a.doc_id}"' in l), None)
    physical = (doc or {}).get("source_copy", {}).get("page_count")
    if not (isinstance(physical, int) and 1 <= page <= physical):
        sys.exit(f"REFUSED: page {page} is not a page of {a.doc_id} (source copy has {physical} pages)")
orig = pages.get(page, "")
fixed = Path(a.corrected).read_bytes().decode("utf-8")
h = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()  # noqa: E731
reg_p = Path(a.register)
reg = json.loads(reg_p.read_text(encoding="utf8")) if reg_p.is_file() else {
    "record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
    "owner_decision": "2026-12-17 owner standing decision: precompute-first; approved corrections persist in the master corpus",
    "entries": []}
# Codex PR 151: S2 always compares the pin with the canonical extraction, never with an earlier correction. When the
# generation already serves a correction of this page (its text is that correction's output), the new entry must pin
# the extraction hash that correction pinned, and must say which correction it supersedes.
orig_sha = h(orig)
same = [e for e in reg["entries"] if e["doc_id"] == a.doc_id and e["page"] == page and e["source_copy_sha256"] == der["source_copy_sha256"]]
if a.supersedes:
    prev = next((e for e in reg["entries"] if e["correction_id"] == a.supersedes), None)
    if prev is None:
        sys.exit(f"REFUSED: --supersedes {a.supersedes} is not in {reg_p}")
    if (prev["doc_id"], prev["page"], prev["source_copy_sha256"]) == (a.doc_id, page, der["source_copy_sha256"]):
        orig_sha = prev["original_page_text_sha256"]
elif any(e["corrected_page_text_sha256"] == orig_sha for e in same):
    sys.exit("REFUSED: this page of the generation is an existing correction's output; name it with --supersedes")
reg["entries"].append({"correction_id": a.correction_id, "doc_id": a.doc_id, "source_copy_sha256": der["source_copy_sha256"],
                       "page": page, "original_page_text_sha256": orig_sha, "corrected_text": fixed,
                       "corrected_page_text_sha256": h(fixed), "method": a.method, "method_version": "1",
                       "verification": a.verification,
                       "approval": {"state": "PROPOSED", "by": "-", "date": "-", "basis": "-"},
                       "supersedes": a.supersedes, "discrepancies": a.discrepancy})
reg["entries"].sort(key=lambda e: (e["doc_id"], e["page"], e["correction_id"]))
reg_p.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
print(a.correction_id, "PROPOSED", a.doc_id, "p", page, "original", orig_sha[:12], "->", h(fixed)[:12])
