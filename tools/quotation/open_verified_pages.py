"""Open the pages of the 2023 Entitlement Rules that passed the independent check, for evaluation builds only (owner, 24 Dec 2026:
"Permit quotation in evaluation builds once Astra has verified the relevant pages, with the appropriate transcription notice and
original-page link. Preserve production admission requirements."). Deterministic: same inputs, same bytes.

usage: open_verified_pages.py <register.json> <reviews.json> <text_corrections.json> <records/derived_text.jsonl> <out.json>

Run it after add_transcription_notices.py, with the same reviews file. A page opens only when all of these hold:
  - its AI review has the outcome VERIFIED (a page with corrections to make is corrected first, then checked again);
  - the review names who accepted the result ("accepted_by"): a returned result is not used until it has been examined;
  - the reviewed text is the text this library serves on that page;
  - the register has a notice on the page.
A defect recorded on a page goes on withholding it unless the review settles that very defect: "settles" lists the sixteen first
characters of the SHA-256 of "<reason>|<evidence>" (the tool prints them). The person accepting the review lists a defect only when it
was found in the scanner's earlier reading, which is no longer served. A defect recorded later is therefore never removed unseen.
No page passed: the register is returned unchanged. An AI review is never recorded as a check by a person.
"""
import hashlib, json, sys
from pathlib import Path

DOC, BASIS = "rules-entitlement-casualty-pension-disability-2023", "OWNER_2026-12-24_ER2023_VERIFIED_PAGES_EVALUATION"


def defect_id(r): return hashlib.sha256(f'{r["reason"]}|{r["evidence"]}'.encode("utf-8")).hexdigest()[:16]


def build(register, reviews, corrections, derived_lines):
    if reviews.get("format") != "mimamsa-transcription-reviews/1": raise SystemExit("REVIEWS_FORMAT")
    served = [d for d in map(json.loads, derived_lines) if d["doc_id"] == DOC]
    if len(served) != 1: raise SystemExit(f"NOT_ONE_TEXT: {DOC}")
    d = served[0]; sha = d["source_copy_sha256"]; text = {p["page"]: p["text_sha256"] for p in d["pages"]}
    ours = {(e["page"], e["corrected_page_text_sha256"]) for e in corrections["entries"] if e["doc_id"] == DOC and e["source_copy_sha256"] == sha}
    noted = {p for n in register.get("page_notices", []) if n["doc_id"] == DOC and n["sha256"] == sha for p in n["pages"]}
    if any(a["doc_id"] == DOC for a in register["document_authorisations"]): raise SystemExit("ALREADY_AUTHORISED")
    recorded = {}
    for r in register["page_restrictions"]:
        if r["doc_id"] == DOC and r["sha256"] == sha: recorded.setdefault(r["page"], set()).add(defect_id(r))
    pages, by, settled, withheld = [], set(), {}, {}
    for r in reviews["pages"]:
        a = r.get("ai_review")
        if r["doc_id"] != DOC or not a or a.get("outcome") != "VERIFIED": continue
        p = r["page"]
        if not all(a.get(k) for k in ("by", "date", "evidence", "accepted_by")): raise SystemExit(f"REVIEW_NOT_ACCEPTED: page {p}")
        if text.get(p) != r["corrected_page_text_sha256"] or (p, text[p]) not in ours: raise SystemExit(f"REVIEW_OF_OTHER_TEXT: page {p}")
        if p not in noted: raise SystemExit(f"NO_NOTICE: page {p}")
        if p in pages: raise SystemExit(f"DUPLICATE_REVIEW: page {p}")
        settled[p] = set(a.get("settles") or [])
        if settled[p] - recorded.get(p, set()): raise SystemExit(f"SETTLES_NO_SUCH_DEFECT: page {p}")
        if recorded.get(p, set()) - settled[p]: withheld[p] = sorted(recorded[p] - settled[p]); continue
        pages.append(p); by.add(f'{a["by"]}, accepted by {a["accepted_by"]}')
    if not pages: return register, [], withheld
    out = dict(register)
    out["page_restrictions"] = []
    for r in register["page_restrictions"]:
        if r["doc_id"] == DOC and r["sha256"] == sha and r["page"] in pages: continue   # every defect of an open page was settled by name
        out["page_restrictions"].append(r)
    out["document_authorisations"] = sorted([*register["document_authorisations"], {
        "doc_id": DOC, "sha256": sha, "basis": BASIS, "derivative_text_sha256": d["text_sha256"], "verified_pages": sorted(pages),
        "evidence": "AI check of the page images: " + "; ".join(sorted(by)) + ". Not checked by a person."}], key=lambda a: a["doc_id"])
    return out, sorted(pages), withheld


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) != 5: raise SystemExit(__doc__)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    r, pages, withheld = build(load(a[0]), load(a[1]), load(a[2]), Path(a[3]).read_text(encoding="utf-8").splitlines())
    Path(a[4]).write_bytes((json.dumps(r, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(f"{len(pages)} pages open: {pages}")
    for p, ids in sorted(withheld.items()): print(f"page {p} stays withheld: the review does not settle the recorded defect {', '.join(ids)}")
