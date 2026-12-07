"""F-2: structural truncation check for PDF originals (S2, `real_corpus.convert_canonical`).

A PDF ends with the end-of-file marker `%%EOF`. An incremental update (a digital signature, a linearised file's main
section) appends objects, a cross-reference section, a trailer and another `%%EOF` after the first one. A download
that stops part-way through such an appended part still opens in PDFium, which reads the earlier, complete revision
and ignores the unterminated bytes after it. Such a copy is converted and served, so its page count and text look
complete although the bytes are not.

Rule (deterministic, bytes only; applied only to PDFs PDFium opens, unopenable ones stay `PDF_UNOPENABLE` drops):

    let E be the offset of the last `%%EOF` in the file and R the bytes after it (R is the whole file if there is none);
    TRUNCATED      if there is no `%%EOF` at all, or R (after leading whitespace/NUL) begins PDF body syntax:
                   an indirect-object header `<n> <g> obj`, or `xref`, `trailer`, `startxref` or a `%PDF-<digit>` header;
                   such R is an appended revision that never reached its own `%%EOF`;
    TRAILING_DATA  if R holds non-whitespace bytes that do not begin PDF body syntax (trailing junk after a complete
                   file: reported, the record is not changed);
    COMPLETE_TAIL  if R is empty or only whitespace/NUL padding.

The 1,024-byte window of the PDF reference (a reader looks for `%%EOF` near the end) is reported as evidence
(`eof_in_last_1024`), not used as the test: junk after a complete file is not truncation, and an appended update cut
off within 1,024 bytes of the last `%%EOF` is. COMPLETE_TAIL is not a completeness finding: v1 `COMPLETE` needs
evidence about the whole document and is never set here (records not flagged keep `NOT_CHECKED`).
"""
from __future__ import annotations

import re

EOF = b"%%EOF"
TAIL_WINDOW = 1024
REASON = "PDF_TRUNCATED_AT_SOURCE"
TRUNCATED, TRAILING_DATA, COMPLETE_TAIL = "TRUNCATED", "TRAILING_DATA", "COMPLETE_TAIL"
EVIDENCE_REF = "app/kbuild/mimamsa_kbuild/pdf_completeness.py (rule F-2; S2 CONVERTED.json report.canonical.completeness_flagged)"
RULE = ("F-2: TRUNCATED when the PDF has no %%EOF, or the bytes after its last %%EOF (after whitespace/NUL) begin PDF "
        "body syntax (<n> <g> obj, xref, trailer, startxref, %PDF-) that never reaches a closing %%EOF; applied to PDFs "
        "PDFium opens")

_WS = rb"\x00\t\n\x0c\r "
_NOT_WS = re.compile(rb"[^" + _WS + rb"]")
_BODY = re.compile(rb"[" + _WS + rb"]*(?:(?P<obj>(?P<n>\d{1,10})[" + _WS + rb"]+(?P<g>\d{1,5})[" + _WS + rb"]+obj)(?![A-Za-z0-9])"
                   rb"|(?P<kw>xref|trailer|startxref)(?![A-Za-z0-9])|(?P<hdr>%PDF-\d))")


def classify(data: bytes) -> dict:
    """{"class": TRUNCATED | TRAILING_DATA | COMPLETE_TAIL, plus byte evidence}. Pure function of the bytes."""
    last = data.rfind(EOF)
    start = last + len(EOF) if last >= 0 else 0
    ev = {"bytes": len(data), "eof_markers": data.count(EOF), "last_eof_offset": last if last >= 0 else None,
          "bytes_after_last_eof": len(data) - start,
          "eof_in_last_1024": last >= 0 and data.find(EOF, max(0, len(data) - TAIL_WINDOW)) >= 0}
    if last < 0:
        return {"class": TRUNCATED, "follows": "NO_EOF_MARKER", **ev}
    if _NOT_WS.search(data, start) is None:
        return {"class": COMPLETE_TAIL, "follows": None, **ev}
    m = _BODY.match(data, start)
    if m is None:
        return {"class": TRAILING_DATA, "follows": "NON_PDF_BYTES", **ev}
    if m.group("obj"):
        follows = f"INDIRECT_OBJECT {int(m.group('n'))} {int(m.group('g'))}"
    elif m.group("kw"):
        follows = m.group("kw").decode("ascii").upper()
    else:
        follows = "PDF_HEADER"
    return {"class": TRUNCATED, "follows": follows, **ev}


def flag_record(ev: dict) -> dict:
    """The conversion-record entry for a TRUNCATED copy (deterministic; no doc_id or sha256: the caller adds them)."""
    return {"reason": REASON, "bytes": ev["bytes"], "eof_markers": ev["eof_markers"], "last_eof_offset": ev["last_eof_offset"],
            "bytes_after_last_eof": ev["bytes_after_last_eof"], "eof_in_last_1024": ev["eof_in_last_1024"], "follows": ev["follows"]}


def mark_truncated(doc: dict, ev: dict) -> None:
    """Set the v1 contract values for a copy truncated at source: source_copy.completeness and the source_integrity
    axis. The sha256 still matches the pinned manifest; the bytes are what the source served, and that is incomplete.
    Publication is not changed: the contract allows a PUBLISHED truncated copy with the PUBLISHED_TRUNCATED warning,
    and the site shows a 'Truncated at source' notice."""
    doc["source_copy"]["completeness"] = "TRUNCATED_AT_SOURCE"
    prev = doc["status_axes"]["source_integrity"]
    where = "no %%EOF marker anywhere in the file" if ev["last_eof_offset"] is None else (
        f"the {ev['bytes_after_last_eof']} bytes after the last %%EOF (offset {ev['last_eof_offset']} of {ev['bytes']}) "
        f"begin {ev['follows']} and end without a closing %%EOF")
    doc["status_axes"]["source_integrity"] = {
        "value": "TRUNCATED_AT_SOURCE", "recorded_at": prev.get("recorded_at"),
        "basis": ("SHA-256 matches the pinned canonical manifest, but the copy is truncated at source: " + where +
                  ". PDFium opens only the earlier complete revision; content after it is missing (rule F-2, "
                  f"{REASON}, kbuild S2 conversion)"),
        "evidence_ref": EVIDENCE_REF}
