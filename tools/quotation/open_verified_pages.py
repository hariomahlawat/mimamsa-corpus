"""Open the pages of the 2023 Entitlement Rules that passed the independent check, for evaluation builds only (owner, 24 Dec 2026:
"Permit quotation in evaluation builds once Astra has verified the relevant pages, with the appropriate transcription notice and
original-page link. Preserve production admission requirements."). Deterministic: same inputs, same bytes.

usage: open_verified_pages.py <register.json> <reviews.json> <text_corrections.json> <records/derived_text.jsonl> <out.json>

Run it after add_transcription_notices.py, with the same reviews file. A page opens only when all of these hold:
  - its AI review has the outcome VERIFIED (a page with corrections to make is corrected first, then checked again);
  - the review names who accepted the result ("accepted_by"): a returned result is not used until it has been examined;
  - the reviewed text is the text this library serves on that page;
  - the register has a notice on the page.
A page whose defect was recorded on the scanner's earlier reading opens too: that text is no longer served. Such pages are listed.
No page passed: the register is returned unchanged. An AI review is never recorded as a check by a person.
"""
import json, sys
from pathlib import Path

DOC, BASIS = "rules-entitlement-casualty-pension-disability-2023", "OWNER_2026-12-24_ER2023_VERIFIED_PAGES_EVALUATION"


def build(register, reviews, corrections, derived_lines):
    if reviews.get("format") != "mimamsa-transcription-reviews/1": raise SystemExit("REVIEWS_FORMAT")
    served = [d for d in map(json.loads, derived_lines) if d["doc_id"] == DOC]
    if len(served) != 1: raise SystemExit(f"NOT_ONE_TEXT: {DOC}")
    d = served[0]; sha = d["source_copy_sha256"]; text = {p["page"]: p["text_sha256"] for p in d["pages"]}
    ours = {(e["page"], e["corrected_page_text_sha256"]) for e in corrections["entries"] if e["doc_id"] == DOC and e["source_copy_sha256"] == sha}
    noted = {p for n in register.get("page_notices", []) if n["doc_id"] == DOC and n["sha256"] == sha for p in n["pages"]}
    if any(a["doc_id"] == DOC for a in register["document_authorisations"]): raise SystemExit("ALREADY_AUTHORISED")
    pages, by = [], set()
    for r in reviews["pages"]:
        a = r.get("ai_review")
        if r["doc_id"] != DOC or not a or a.get("outcome") != "VERIFIED": continue
        p = r["page"]
        if not all(a.get(k) for k in ("by", "date", "evidence", "accepted_by")): raise SystemExit(f"REVIEW_NOT_ACCEPTED: page {p}")
        if text.get(p) != r["corrected_page_text_sha256"] or (p, text[p]) not in ours: raise SystemExit(f"REVIEW_OF_OTHER_TEXT: page {p}")
        if p not in noted: raise SystemExit(f"NO_NOTICE: page {p}")
        if p in pages: raise SystemExit(f"DUPLICATE_REVIEW: page {p}")
        pages.append(p); by.add(f'{a["by"]}, accepted by {a["accepted_by"]}')
    if not pages: return register, [], []
    out = dict(register); earlier = []
    out["page_restrictions"] = []
    for r in register["page_restrictions"]:
        if r["doc_id"] == DOC and r["sha256"] == sha and r["page"] in pages: earlier.append(r["page"])
        else: out["page_restrictions"].append(r)
    out["document_authorisations"] = sorted([*register["document_authorisations"], {
        "doc_id": DOC, "sha256": sha, "basis": BASIS, "derivative_text_sha256": d["text_sha256"], "verified_pages": sorted(pages),
        "evidence": "AI check of the page images: " + "; ".join(sorted(by)) + ". Not checked by a person."}], key=lambda a: a["doc_id"])
    return out, sorted(pages), sorted(earlier)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) != 5: raise SystemExit(__doc__)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    r, pages, earlier = build(load(a[0]), load(a[1]), load(a[2]), Path(a[3]).read_text(encoding="utf-8").splitlines())
    Path(a[4]).write_bytes((json.dumps(r, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(f"{len(pages)} pages open: {pages}; of these, {earlier} had a defect recorded on the earlier scanner text")
