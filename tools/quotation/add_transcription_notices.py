"""Give every AI-transcribed page a page notice in a quotation register (owner, 24 Dec 2026: "Clearly identify unverified AI
transcriptions"). Deterministic: same inputs, same bytes. Nothing is authorised. A page of a document the register makes quotable is
also restricted (UNVERIFIED_TRANSCRIPTION), unless its authorisation is pinned to that transcription (derivative_text_sha256): the
general authorisation was given for the text printed in the PDF, not for an unchecked transcription of the page.

usage: add_transcription_notices.py <register.json> <text_corrections.json> <records/derived_text.jsonl> <out.json> [--reviews <reviews.json>] [--pictures <page_pictures.json>]

derived_text.jsonl is the library's own record of the text it serves. A correction the build did not apply leaves the scanner's text
on the page: that page is called scanner text, never an AI transcription.

--reviews: { "format": "mimamsa-transcription-reviews/1", "pages": [ { "doc_id", "page", "corrected_page_text_sha256",
             "ai_review": null | {"outcome","by","date","evidence"}, "human_review": null | {same} } ] }
--pictures: the list scan_page_pictures.py makes of this library. Those pages are called scanner text too. This restricts nothing: the
owner's rule is quotation by default, withheld only for a defect somebody has seen.
The two reviews are separate facts. An AI review never counts as a check by a person: it changes the notice's words, and only a
human review of the exact text with outcome VERIFIED removes the notice. A review of other text than the page's is refused.
Always start from the register as it was before this tool: a passage restriction gives way to the restriction of its whole page.
"""
import hashlib, json, sys
from pathlib import Path

NONE = "Unverified AI transcription. No person has checked this page's text against the original page image."
AI = "AI transcription, checked only by AI. No person has checked this page's text against the original page image."
SCAN = "Unverified scanner text (OCR). It may contain reading errors. No person has checked this page's text against the original page image."
FEW = SCAN + " The text has only a few words of this page: anything else printed there cannot be searched or quoted."
OUTCOMES = {"VERIFIED", "VERIFIED_WITH_CORRECTIONS", "PARTIALLY_VERIFIED", "UNRESOLVED", "SOURCE_DEFECT", "HUMAN_REVIEW_REQUIRED"}


def outcome(review, where):
    if review is None: return None
    if review.get("outcome") not in OUTCOMES or not review.get("by") or not review.get("date") or not review.get("evidence"):
        raise SystemExit(f"REVIEW_INCOMPLETE: {where}")
    return review["outcome"]


def shown(derived_lines):
    """{(doc_id, source copy sha256, page): sha256 of the text the library serves}"""
    return {(d["doc_id"], d["source_copy_sha256"], p["page"]): p["text_sha256"] for d in map(json.loads, derived_lines) for p in d["pages"]}


def build(register, corrections, served, reviews=None, pictures=None):
    pages = {}
    # the entries a build may apply, chosen as text_corrections.CorrectionRegister chooses them: history and proposals are not in the text
    replaced = {e["supersedes"] for e in corrections["entries"] if e["supersedes"] and e["approval"]["state"] == "APPROVED"}
    for e in corrections["entries"]:
        if e["correction_id"] in replaced or e["approval"]["state"] == "PROPOSED": continue
        k = (e["doc_id"], e["page"])
        if k in pages: raise SystemExit(f"DUPLICATE_CORRECTION: {k}")
        pages[k] = e
    said = {}
    if reviews is not None:
        if reviews.get("format") != "mimamsa-transcription-reviews/1": raise SystemExit("REVIEWS_FORMAT")
        for r in reviews["pages"]:
            k = (r["doc_id"], r["page"])
            if k in said: raise SystemExit(f"DUPLICATE_REVIEW: {k}")
            if k not in pages or pages[k]["corrected_page_text_sha256"] != r["corrected_page_text_sha256"]: raise SystemExit(f"REVIEW_OF_OTHER_TEXT: {k}")
            said[k] = (outcome(r["ai_review"], k), outcome(r["human_review"], k))
    # every transcription ever recorded for a page: a library may still serve one that has since been replaced
    ever = {(e["doc_id"], e["source_copy_sha256"], e["page"], e["corrected_page_text_sha256"]) for e in corrections["entries"]}
    groups = {}
    for k, e in pages.items():
        ai, person = said.get(k, (None, None))
        text = served.get((e["doc_id"], e["source_copy_sha256"], e["page"]))
        if text is None: raise SystemExit(f"PAGE_NOT_IN_LIBRARY: {k}")
        if text != e["corrected_page_text_sha256"]:
            n = NONE if (e["doc_id"], e["source_copy_sha256"], e["page"], text) in ever else SCAN   # a review of the live text says nothing of this one
            groups.setdefault((e["doc_id"], e["source_copy_sha256"], n), []).append(e["page"]); continue
        if person == "VERIFIED": continue
        groups.setdefault((e["doc_id"], e["source_copy_sha256"], AI if ai == "VERIFIED" else NONE), []).append(e["page"])
    held_back = {k: list(v) for k, v in groups.items()}   # the pages of pictures below are labelled, never withheld
    if pictures is not None:
        if pictures.get("format") != "mimamsa-page-pictures/1": raise SystemExit("PICTURES_FORMAT")
        for d in pictures["documents"]:
            for p in d["pages"]:
                if (d["doc_id"], d["sha256"], p) not in served: raise SystemExit(f"PAGE_NOT_IN_LIBRARY: {(d['doc_id'], p)}")
                if (d["doc_id"], p) in pages: continue        # its text was dealt with above
                groups.setdefault((d["doc_id"], d["sha256"], FEW if p in d.get("few_words_pages", []) else SCAN), []).append(p)
    new = [{"doc_id": d, "sha256": sha, "pages": sorted(ps), "notice": n, "evidence": "the page is a picture and the served text is a scanner's reading of it (derived_text.jsonl, page_pictures.json)" if n in (SCAN, FEW) else "text_corrections.json: transcribed by an AI model from the page image"}
           for (d, sha, n), ps in sorted(groups.items())]
    general = {d["doc_id"] for d in register["document_authorisations"] if "derivative_text_sha256" not in d}
    kept = [r for r in register["page_restrictions"] if r["reason"] != "UNVERIFIED_TRANSCRIPTION"]
    have = {(r["doc_id"], r["sha256"], r["page"]) for r in kept}
    out = dict(register)
    out["page_restrictions"] = kept + [{"doc_id": d, "sha256": sha, "page": p, "reason": "UNVERIFIED_TRANSCRIPTION", "evidence": "derived_text.jsonl: the correction of this page is not in the served text" if n == SCAN else "text_corrections.json: transcribed by an AI model from the page image; not checked by a person"}
                                       for (d, sha, n), ps in sorted(held_back.items()) if d in general for p in sorted(ps) if (d, sha, p) not in have]
    # the application refuses a passage entry on a page restricted whole; the page restriction withholds more, so it stands alone
    whole = {(r["doc_id"], r["sha256"], r["page"]) for r in out["page_restrictions"]}
    if "passage_restrictions" in register:
        out["passage_restrictions"] = [r for r in register["passage_restrictions"] if (r["doc_id"], r["sha256"], r["page"]) not in whole]
    out["page_notices"] = [n for n in register.get("page_notices", []) if n["notice"] not in (NONE, AI, SCAN, FEW)] + new
    return out


if __name__ == "__main__":
    a = sys.argv[1:]; reviews = pictures = None
    if "--pictures" in a:
        i = a.index("--pictures"); pictures = json.loads(Path(a[i + 1]).read_text(encoding="utf-8")); del a[i:i + 2]
    if "--reviews" in a:
        i = a.index("--reviews"); reviews = json.loads(Path(a[i + 1]).read_text(encoding="utf-8")); del a[i:i + 2]
    if len(a) != 4: raise SystemExit(__doc__)
    r = build(json.loads(Path(a[0]).read_text(encoding="utf-8")), json.loads(Path(a[1]).read_text(encoding="utf-8")), shown(Path(a[2]).read_text(encoding="utf-8").splitlines()), reviews, pictures)
    b = (json.dumps(r, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    Path(a[3]).write_bytes(b)
    q = sum(x["reason"] == "UNVERIFIED_TRANSCRIPTION" for x in r["page_restrictions"])
    t = [n for n in r["page_notices"] if n["notice"] in (NONE, AI)]
    print(f"{sum(len(n['pages']) for n in t)} pages in {len({n['doc_id'] for n in t})} documents; {sum(len(n['pages']) for n in r['page_notices'] if n['notice'] in (SCAN, FEW))} more show scanner text; {q} pages not for quotation; sha256 {hashlib.sha256(b).hexdigest()}")
