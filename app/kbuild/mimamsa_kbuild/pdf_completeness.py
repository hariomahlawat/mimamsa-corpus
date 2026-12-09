"""F-2: structural truncation check for PDF originals (S2, `real_corpus.convert_canonical`).

A PDF ends with `startxref`, the byte offset of its last cross-reference section, and the end-of-file marker `%%EOF`.
An incremental update (a digital signature, a linearised file's main section) appends objects, a cross-reference
section, a trailer and another `startxref ... %%EOF` after the first one. A download that stops part-way through such
an appended part still opens in PDFium, MuPDF and Poppler, which read the earlier, complete revision and ignore the
unterminated bytes after it. Such a copy is converted and served, so its page count and text look complete although
the bytes are not.

What this is and is not. The check is deterministic and reads only the bytes (plus, for the structural page check, the
pinned MuPDF runtime). It is NOT a complete-file oracle and NOT evidence that the legal text is complete: a file can be
structurally whole and still be an extract, a partial scan or a wrong document, and a damaged file can defeat every
heuristic here. It therefore never yields v1 `COMPLETE`; the best class, COMPLETE_TAIL, only says "no tail symptom was
found and the final revision parsed" (records keep `NOT_CHECKED`). Where the tail cannot be read either way the answer
is UNDETERMINED, never COMPLETE_TAIL (V3A-07).

Rule (applied only to PDFs PDFium opens; unopenable ones stay `PDF_UNOPENABLE` drops):

    A revision end is `startxref <offset> %%EOF` (whitespace between; the PDF trailer syntax). A `%%EOF` that is not
    preceded by `startxref <offset>` (for example inside an unterminated string) is not a revision end.
    Let E be the end of the last revision end and R the bytes after it, with whitespace/NUL and PDF comments skipped
    (`%...` to end of line; `%%EOF` and `%PDF-` are not skipped as comments).

    TRUNCATED      no `%%EOF` anywhere; or R begins an appended revision that never reached its own revision end:
                   an indirect-object header `<n> <g> obj`, an xref subsection header `xref <n> <m>`, `trailer <<`,
                   `startxref <n>`, or a `%PDF-<digit>` header; or a signature /ByteRange covers bytes beyond the file;
    UNDETERMINED   the tail cannot be classified either way: `%%EOF` markers exist but none is a revision end; R begins
                   a PDF keyword that does not continue as PDF syntax (`xref` followed by prose, ...); R holds a stray
                   `%%EOF`; or R is empty but the final revision does not verify (below);
    TRAILING_DATA  R holds bytes that do not begin PDF syntax (junk after a revision end: reported, record unchanged);
    COMPLETE_TAIL  R is empty and the final revision verifies:
                     - its startxref offset points to an `xref` table whose subsections and in-use entries parse and
                       whose in-use entries point to the matching `<n> <g> obj` header, followed by a trailer with
                       /Root; or to an indirect object whose dictionary is `/Type /XRef`;
                     - every signature /ByteRange [a b c d] ends (c + d) at a revision end (optionally plus its EOL);
                     - MuPDF (accepted runtime only) opens it without repairing the xref, sees at least one page, and
                       loads every page and its content streams.

The 1,024-byte window of the PDF reference is reported as evidence (`eof_in_last_1024`), not used as the test.
"""
from __future__ import annotations

import re

EOF = b"%%EOF"
TAIL_WINDOW = 1024
REASON = "PDF_TRUNCATED_AT_SOURCE"
TRUNCATED, TRAILING_DATA, COMPLETE_TAIL, UNDETERMINED = "TRUNCATED", "TRAILING_DATA", "COMPLETE_TAIL", "UNDETERMINED"
CLASSES = (TRUNCATED, UNDETERMINED, TRAILING_DATA, COMPLETE_TAIL)
EVIDENCE_REF = "app/kbuild/mimamsa_kbuild/pdf_completeness.py (rule F-2; S2 CONVERTED.json report.canonical.completeness_flagged)"
RULE = ("F-2 (V3A-07 conservative): TRUNCATED when the PDF has no %%EOF, or the bytes after its last revision end "
        "(startxref <n> %%EOF; whitespace and comments skipped) begin PDF body syntax (<n> <g> obj, xref <n> <m>, "
        "trailer <<, startxref <n>, %PDF-) that never reaches a revision end, or a signature /ByteRange runs past the "
        "file; UNDETERMINED when the tail or the final revision cannot be verified; COMPLETE_TAIL only when the tail "
        "is empty and the final xref/trailer, signature ranges and MuPDF page/content load verify. Not a legal-"
        "completeness oracle; never sets v1 COMPLETE. Applied to PDFs PDFium opens")
# MuPDF runtime whose page/content-load behaviour this rule was tested with (same pin as the producer's PyMuPDF use,
# app/importer/mimamsa_importer/pdf_images.py VERIFIED_EXTRACTION_RUNTIMES). Another runtime gives UNDETERMINED.
ACCEPTED_MUPDF = frozenset({("1.26.6", "1.26.11")})

_WS = rb"\x00\t\n\x0c\r "
_WS_CLASS = rb"[" + _WS + rb"]"
_REV_END = re.compile(rb"startxref" + _WS_CLASS + rb"+(\d{1,20})" + _WS_CLASS + rb"*%%EOF")
# whitespace and comments; a comment is % to end of line, except %%EOF and %PDF- which are significant here
_SKIP = re.compile(rb"(?:" + _WS_CLASS + rb"+|%(?!%EOF)(?!PDF-)[^\r\n]*)*")
_OBJ = re.compile(rb"(\d{1,10})" + _WS_CLASS + rb"+(\d{1,5})" + _WS_CLASS + rb"+obj(?![A-Za-z0-9])")
_KW = re.compile(rb"(xref|trailer|startxref)(?![A-Za-z0-9])")
_XREF_SUB = re.compile(rb"xref" + _WS_CLASS + rb"*(?:\r\n|\r|\n)?" + _WS_CLASS + rb"*(\d{1,10})[ \t]+(\d{1,10})")
_TRAILER_DICT = re.compile(rb"trailer" + _WS_CLASS + rb"*<<")
_STARTXREF_N = re.compile(rb"startxref" + _WS_CLASS + rb"+\d")
_HDR = re.compile(rb"%PDF-\d")
_SUBSECTION = re.compile(rb"[" + _WS + rb"]*(\d{1,10})[ \t]+(\d{1,10})[ \t]*(?:\r\n|\r|\n)")
_ENTRY = re.compile(rb"(\d{10}) (\d{5}) ([nf])(?: \r| \n|\r\n)")
_XREF_STREAM_TYPE = re.compile(rb"/Type" + _WS_CLASS + rb"*/XRef(?![A-Za-z0-9])")
_ROOT = re.compile(rb"/Root(?![A-Za-z0-9])")
_BYTERANGE = re.compile(rb"/ByteRange" + _WS_CLASS + rb"*\[" + _WS_CLASS + rb"*(\d{1,20})" + _WS_CLASS + rb"+(\d{1,20})"
                        + _WS_CLASS + rb"+(\d{1,20})" + _WS_CLASS + rb"+(\d{1,20})" + _WS_CLASS + rb"*\]")
_MAX_XREF_ENTRIES = 5_000_000


def _skip(data: bytes, pos: int) -> int:
    return _SKIP.match(data, pos).end()


def _tail(data: bytes, start: int) -> tuple[str, str | None]:
    """Class of the bytes after a revision end (whitespace and comments skipped)."""
    p = _skip(data, start)
    if p >= len(data):
        return COMPLETE_TAIL, None
    m = _OBJ.match(data, p)
    if m:
        return TRUNCATED, f"INDIRECT_OBJECT {int(m.group(1))} {int(m.group(2))}"
    if _HDR.match(data, p):
        return TRUNCATED, "PDF_HEADER"
    if data.startswith(EOF, p):
        return UNDETERMINED, "STRAY_EOF_MARKER"
    k = _KW.match(data, p)
    if k:
        kw = k.group(1)
        ok = {b"xref": _XREF_SUB, b"trailer": _TRAILER_DICT, b"startxref": _STARTXREF_N}[kw].match(data, p)
        name = kw.decode("ascii").upper()
        return (TRUNCATED, name) if ok else (UNDETERMINED, f"{name}_KEYWORD_NOT_PDF_SYNTAX")
    return TRAILING_DATA, "NON_PDF_BYTES"


def _xref_table(data: bytes, pos: int, limit: int) -> str | None:
    """Parse the xref table at `pos`; None when it verifies, else a reason code."""
    p = pos + 4
    entries = 0
    subsections = 0
    while True:
        m = _SUBSECTION.match(data, p)
        if not m:
            break
        first, count = int(m.group(1)), int(m.group(2))
        p = m.end()
        subsections += 1
        entries += count
        if entries > _MAX_XREF_ENTRIES:
            return "XREF_TOO_LARGE"
        for i in range(count):
            e = _ENTRY.match(data, p)
            if not e:
                return "XREF_ENTRY_UNPARSED"
            p = e.end()
            if e.group(3) == b"n":
                off, gen = int(e.group(1)), int(e.group(2))
                if off >= limit:
                    return "XREF_ENTRY_BEYOND_REVISION"
                o = _OBJ.match(data, off)
                if not o or int(o.group(1)) != first + i or int(o.group(2)) != gen:
                    return "XREF_ENTRY_NOT_AT_OBJECT"
    if subsections == 0:
        return "XREF_NO_SUBSECTION"
    t = _TRAILER_DICT.match(data, _skip(data, p))
    if not t:
        return "TRAILER_MISSING"
    end = data.find(b"startxref", t.end())
    if end < 0 or not _ROOT.search(data, t.end(), end):
        return "TRAILER_WITHOUT_ROOT"
    return None


def _final_revision(data: bytes, offset: int, limit: int) -> str | None:
    """None when the cross-reference section named by the last startxref verifies, else a reason code."""
    if offset >= limit:
        return "STARTXREF_BEYOND_REVISION"
    p = _skip(data, offset)
    if p != offset and data[offset:p].strip(b"\x00\t\n\x0c\r "):
        return "STARTXREF_NOT_AT_XREF"
    if data.startswith(b"xref", p):
        return _xref_table(data, p, limit)
    o = _OBJ.match(data, p)
    if o:
        head = data[o.end():min(limit, o.end() + 4096)]
        dict_end = head.find(b"stream")
        if _XREF_STREAM_TYPE.search(head, 0, dict_end if dict_end >= 0 else len(head)) and _ROOT.search(head):
            return None
        return "STARTXREF_OBJECT_NOT_XREF_STREAM"
    return "STARTXREF_NOT_AT_XREF"


def _byte_ranges(data: bytes, limit: int, rev_ends: list[int]) -> tuple[str, str] | None:
    """(class, reason) when a signature /ByteRange contradicts the revision ends, else None."""
    ok = set()
    for e in rev_ends:
        ok.add(e)
        for eol in (b"\r\n", b"\n", b"\r"):
            if data.startswith(eol, e):
                ok.add(e + len(eol))
                break
    worst = None
    for m in _BYTERANGE.finditer(data, 0, limit):
        a, b, c, d = (int(x) for x in m.groups())
        cover = c + d
        if cover > len(data):
            return TRUNCATED, "SIGNATURE_BYTERANGE_BEYOND_FILE"
        if a != 0 or cover not in ok or c < a + b:
            worst = (UNDETERMINED, "SIGNATURE_BYTERANGE_NOT_AT_REVISION_END")
    return worst


def _mupdf(data: bytes) -> tuple[str | None, dict]:
    """None when MuPDF (accepted runtime) opens without repair and loads every page and content stream."""
    try:
        import pymupdf as fitz  # producer-side only; the importer never uses PyMuPDF (AGPL)
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            return "MUPDF_NOT_AVAILABLE", {"runtime": None}
    runtime = (getattr(fitz, "VersionBind", None), getattr(fitz, "VersionFitz", None))
    info = {"runtime": list(runtime)}
    if runtime not in ACCEPTED_MUPDF:
        return "MUPDF_RUNTIME_NOT_ACCEPTED", info
    try:
        fitz.TOOLS.mupdf_display_errors(False)
        fitz.TOOLS.mupdf_display_warnings(False)
    except Exception:  # noqa: BLE001 - display switches are cosmetic
        pass
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001
        return "MUPDF_OPEN_FAILED", info
    try:
        info["pages"] = doc.page_count
        if doc.is_repaired:
            return "MUPDF_REPAIRED_XREF", info
        if doc.page_count < 1:
            return "MUPDF_NO_PAGES", info
        for i in range(doc.page_count):
            page = doc.load_page(i)
            for x in page.get_contents():
                if doc.xref_stream(x) is None:
                    return "MUPDF_CONTENT_STREAM_UNREADABLE", info
        if doc.is_repaired:
            return "MUPDF_REPAIRED_XREF", info
        return None, info
    except Exception:  # noqa: BLE001
        return "MUPDF_PAGE_OR_CONTENT_LOAD_FAILED", info
    finally:
        doc.close()


def classify(data: bytes, structure: bool = True) -> dict:
    """{"class": TRUNCATED | UNDETERMINED | TRAILING_DATA | COMPLETE_TAIL, "follows": reason or None, plus byte
    evidence}. Deterministic for given bytes and runtime. `structure=False` skips the final-revision, signature and
    MuPDF checks; an empty tail is then UNDETERMINED (never COMPLETE_TAIL)."""
    last = data.rfind(EOF)
    ends = list(_REV_END.finditer(data))
    rev = ends[-1] if ends else None
    start = rev.end() if rev else (last + len(EOF) if last >= 0 else 0)
    ev = {"bytes": len(data), "eof_markers": data.count(EOF), "last_eof_offset": last if last >= 0 else None,
          "revision_ends": len(ends), "last_revision_end": rev.end() if rev else None,
          "bytes_after_last_eof": len(data) - (last + len(EOF)) if last >= 0 else len(data),
          "bytes_after_last_revision_end": len(data) - rev.end() if rev else None,
          "eof_in_last_1024": last >= 0 and data.find(EOF, max(0, len(data) - TAIL_WINDOW)) >= 0,
          "structure": None}
    if last < 0:
        return {"class": TRUNCATED, "follows": "NO_EOF_MARKER", **ev}
    if rev is None:
        return {"class": UNDETERMINED, "follows": "EOF_MARKER_WITHOUT_STARTXREF", **ev}
    cls, follows = _tail(data, rev.end())
    if cls != COMPLETE_TAIL:
        return {"class": cls, "follows": follows, **ev}
    if not structure:
        return {"class": UNDETERMINED, "follows": "STRUCTURE_NOT_CHECKED", **ev}
    limit = rev.start()
    why = _final_revision(data, int(rev.group(1)), limit)
    st = {"final_xref": why or "VERIFIED"}
    ev["structure"] = st
    if why:
        return {"class": UNDETERMINED, "follows": why, **ev}
    br = _byte_ranges(data, len(data), [m.end() for m in ends])
    st["signature_byteranges"] = br[1] if br else "CONSISTENT_OR_NONE"
    if br:
        return {"class": br[0], "follows": br[1], **ev}
    mu, info = _mupdf(data)
    st["mupdf"] = {"result": mu or "VERIFIED", **info}
    if mu:
        return {"class": UNDETERMINED, "follows": mu, **ev}
    return {"class": COMPLETE_TAIL, "follows": None, **ev}


def flag_record(ev: dict) -> dict:
    """The conversion-record entry for a TRUNCATED copy (deterministic; no doc_id or sha256: the caller adds them)."""
    return {"reason": REASON, "bytes": ev["bytes"], "eof_markers": ev["eof_markers"], "last_eof_offset": ev["last_eof_offset"],
            "bytes_after_last_eof": ev["bytes_after_last_eof"], "eof_in_last_1024": ev["eof_in_last_1024"], "follows": ev["follows"]}


def mark_truncated(doc: dict, ev: dict) -> None:
    """Set the v1 contract values for a copy truncated at source: source_copy.completeness and the source_integrity
    axis. The sha256 still matches the pinned manifest; the bytes are what the source served, and that is incomplete.
    Publication is not changed: the contract allows a PUBLISHED truncated copy with the PUBLISHED_TRUNCATED warning;
    the site shows it for discovery only (no quotation, no whole-work inference: V3A-03)."""
    doc["source_copy"]["completeness"] = "TRUNCATED_AT_SOURCE"
    prev = doc["status_axes"]["source_integrity"]
    if ev["last_eof_offset"] is None:
        where = "no %%EOF marker anywhere in the file"
    elif ev["follows"] and ev["follows"].startswith("SIGNATURE_BYTERANGE"):
        where = f"a signature /ByteRange covers more bytes than the file holds ({ev['bytes']})"
    else:
        where = (f"the bytes after the last revision end (offset {ev['last_revision_end']} of {ev['bytes']}) "
                 f"begin {ev['follows']} and end without a closing startxref/%%EOF")
    doc["status_axes"]["source_integrity"] = {
        "value": "TRUNCATED_AT_SOURCE", "recorded_at": prev.get("recorded_at"),
        "basis": ("SHA-256 matches the pinned canonical manifest, but the copy is truncated at source: " + where +
                  ". PDFium opens only the earlier complete revision; content after it is missing (rule F-2, "
                  f"{REASON}, kbuild S2 conversion)"),
        "evidence_ref": EVIDENCE_REF}
