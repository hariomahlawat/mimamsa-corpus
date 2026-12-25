"""Does a quotation register fit the library it is to serve with?

A register names pages by document and copy, so one written for an earlier library still loads when the text of a page has been
replaced since: the page is then shown with the wrong origin. The library's own record (records/derived_text.jsonl) says for every
page whether its text is a correction. This compares the two:

  OTHER_COPY               an entry names a copy the library does not hold (a missing document, or another file of a held one)
  PAGE_NOT_IN_LIBRARY      an entry names a page the copy does not have
  CORRECTION_CALLED_SCAN   the page serves a corrected text and is labelled scanner text
  SCAN_CALLED_CORRECTION   the page serves the text of the file and is labelled an AI transcription
  CORRECTION_NOT_LABELLED  the page serves a corrected text and has no label of its origin unless `checked` names
                           the page with this exact text (a person has verified it)

With `uncut`, entries of documents the library lacks are passed over: an evaluation build may use a register that was not cut to it.
"""
# the words tools/quotation/add_transcription_notices.py writes; a test keeps the two equal
NONE = "Unverified AI transcription. No person has checked this page's text against the original page image."
AI = "AI transcription, checked only by AI. No person has checked this page's text against the original page image."
SCAN = "Unverified scanner text (OCR). It may contain reading errors. No person has checked this page's text against the original page image."
FEW = SCAN + " The text has only a few words of this page: anything else printed there cannot be searched or quoted."
TRANSCRIPTION, SCANNER = {NONE, AI}, {SCAN, FEW}
CORRECTED = "tc1-corrected"


def pages_of(records) -> dict:
    """{(doc_id, copy sha256): {page: (is a correction, sha256 of the text)}} from the records of derived_text.jsonl"""
    out: dict = {}
    for d in records:
        k = (d["doc_id"], d["source_copy_sha256"])
        if k in out:   # the application would serve one of them by its own rules; the label must not depend on a guess which
            raise ValueError(f"SEVERAL_TEXTS: {k[0]} has more than one derived text for one copy")
        out[k] = {p["page"]: (p.get("ocr_engine") == CORRECTED, p.get("text_sha256")) for p in d["pages"]}
    return out


def check(reg: dict, held: dict, checked=(), uncut: bool = False) -> list[tuple[str, str, int | None]]:
    known = {d for d, _ in held}
    found = [("OTHER_COPY", e["doc_id"], None) for part in ("document_authorisations", "page_restrictions", "passage_restrictions", "page_notices")
             for e in reg.get(part, []) if (e["doc_id"], e["sha256"]) not in held and (not uncut or e["doc_id"] in known)]
    labels: dict = {}
    for part in ("page_restrictions", "passage_restrictions", "page_notices"):
        for e in reg.get(part, []):
            pages = held.get((e["doc_id"], e["sha256"]))
            if pages is None:
                continue
            for p in e["pages"] if "pages" in e else [e["page"]]:
                if p not in pages:
                    found.append(("PAGE_NOT_IN_LIBRARY", e["doc_id"], p))
                elif part == "page_notices":
                    labels.setdefault((e["doc_id"], e["sha256"], p), set()).add(e["notice"])
    done = {(c["doc_id"], c["page"], c["text_sha256"]) for c in checked}
    for (doc, sha), pages in held.items():
        for p, (corrected, text) in pages.items():
            said = labels.get((doc, sha, p), set())
            if corrected and said & SCANNER:
                found.append(("CORRECTION_CALLED_SCAN", doc, p))
            elif not corrected and said & TRANSCRIPTION:
                found.append(("SCAN_CALLED_CORRECTION", doc, p))
            elif corrected and not said & TRANSCRIPTION and (text is None or (doc, p, text) not in done):
                found.append(("CORRECTION_NOT_LABELLED", doc, p))
    return sorted(set(found), key=lambda f: (f[0], f[1], f[2] or 0))


LABELS = ("CORRECTION_CALLED_SCAN", "SCAN_CALLED_CORRECTION", "CORRECTION_NOT_LABELLED")
