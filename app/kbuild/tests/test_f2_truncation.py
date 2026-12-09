"""F-2: PDF originals truncated at source (an appended revision cut off before its own %%EOF) are converted with
source_copy.completeness and source_integrity TRUNCATED_AT_SOURCE and listed with reason PDF_TRUNCATED_AT_SOURCE;
complete PDFs and trailing junk after a complete file are left unchanged."""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

import fake_hf
from mimamsa_contract.restricted import load_register
from mimamsa_contract.rules import record_issues
from mimamsa_kbuild import REPO, pdf_completeness as pc, real_corpus
from mimamsa_kbuild.fixture_mirror import revision_root


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _pdf(text: str = "F-2 synthetic page") -> bytes:
    """A minimal, valid one-page PDF with a correct xref table and a final %%EOF."""
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 5 0 R>>>>/Contents 4 0 R>>",
            b"<</Length %d>>stream\n" % len(content) + content + b"\nendstream",
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offs = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(out)


def _signed_update_cut(base: bytes, hex_bytes: int) -> bytes:
    """`base` plus the start of an incremental signature update, cut inside the /Contents hex string (the shape of the
    22 baseline cases): no xref, trailer or closing %%EOF."""
    return base + b"6 0 obj\n<</Type/Annot/Subtype/Widget/FT/Sig/Rect[30 30 116 80]/V 7 0 R>>\nendobj\n" \
                  b"7 0 obj\n<</Type/Sig/Filter/Adobe.PPKLite/ByteRange[0 0 0 0]/Contents <" + b"3082" * (hex_bytes // 4)


def _complete_update(base: bytes) -> bytes:
    """`base` plus a complete incremental update (own xref, trailer and %%EOF)."""
    start = len(base)
    upd = b"6 0 obj\n<</Type/Annot/Subtype/Text/Rect[0 0 10 10]>>\nendobj\n"
    x = start + len(upd)
    prev = int(base[base.rfind(b"startxref") + 9:base.rfind(b"%%EOF")].strip())
    return base + upd + b"xref\n6 1\n%010d 00000 n \ntrailer\n<</Size 7/Root 1 0 R/Prev %d>>\nstartxref\n%d\n%%%%EOF\n" % (start, prev, x)


def _pages(data: bytes):
    import pypdfium2 as pdfium
    try:
        doc = pdfium.PdfDocument(data)
    except Exception:
        return None
    try:
        return len(doc)
    finally:
        doc.close()


# ------------------------------------------------------------------------------------------------ rule (bytes only)

def test_complete_pdf_and_padding_are_not_flagged():
    base = _pdf()
    assert _pages(base) == 1
    for data in (base, base + b"\r\n", base + b"\x00" * 900, base + b" \n\t\x0c" * 200, base + b"% producer comment\n",
                 _complete_update(base)):
        r = pc.classify(data)
        assert r["class"] == pc.COMPLETE_TAIL and r["follows"] is None, r
        assert r["structure"]["final_xref"] == "VERIFIED" and r["structure"]["mupdf"]["result"] == "VERIFIED"
    assert pc.classify(_complete_update(base))["eof_markers"] == 2


def test_padding_that_hides_startxref_from_readers_is_undetermined():
    # V3A-07: padding that pushes startxref out of the 1,024-byte reader window makes MuPDF repair the file. That is not
    # a verified tail, so the answer is UNDETERMINED (never COMPLETE_TAIL); it is not called truncated either.
    base = _pdf()
    for data in (base + b"\x00" * 4096, base + b" \n\t\x0c" * 600):
        r = pc.classify(data)
        assert r["class"] == pc.UNDETERMINED and r["follows"] == "MUPDF_REPAIRED_XREF", r
        assert r["eof_in_last_1024"] is False


def test_truncated_incremental_update_is_flagged_and_still_opens():
    base = _pdf()
    data = _signed_update_cut(base, 8192)
    assert _pages(data) == 1                  # PDFium reads the earlier revision: the defect is invisible to the opener
    r = pc.classify(data)
    assert r["class"] == pc.TRUNCATED and r["follows"] == "INDIRECT_OBJECT 6 0"
    assert r["last_eof_offset"] == len(base) - 6 and r["bytes_after_last_eof"] == len(data) - len(base) + 1
    assert r["eof_markers"] == 1 and r["eof_in_last_1024"] is False
    # a cut within 1,024 bytes of the last %%EOF is still truncation (the window alone would miss it)
    short = _signed_update_cut(base, 64)
    rs = pc.classify(short)
    assert rs["class"] == pc.TRUNCATED and rs["eof_in_last_1024"] is True
    # other body syntax after the last %%EOF, and no %%EOF at all
    assert pc.classify(base + b"xref\n0 1\n")["follows"] == "XREF"
    assert pc.classify(base + b"\n  trailer\n<<")["follows"] == "TRAILER"
    assert pc.classify(base[:base.find(b"xref")])["follows"] == "NO_EOF_MARKER"
    assert pc.classify(base + b"%PDF-1.4\n1 0 obj")["follows"] == "PDF_HEADER"


def test_trailing_junk_after_a_complete_file_is_not_truncation():
    base = _pdf()
    for junk in (b"<html><body>mirror error page</body></html>\n" * 100, b"\nGarbage 12 bytes", b"\n12 objects follow"):
        r = pc.classify(base + junk)
        assert r["class"] == pc.TRAILING_DATA and r["follows"] == "NON_PDF_BYTES", junk[:20]
    assert pc.classify(base + b"<html>x</html>" * 200)["eof_in_last_1024"] is False


def test_classification_is_a_pure_function_of_the_bytes():
    data = _signed_update_cut(_pdf(), 4096)
    assert pc.classify(data) == pc.classify(bytes(bytearray(data))) and pc.flag_record(pc.classify(data))["reason"] == pc.REASON


# ------------------------------------------------------------------------------------------------ conversion (S2)

def _canonical(mirror):
    v1 = revision_root(mirror, "owner/fixture-corpus", "008d447011808d3d3f9095b0dbf14125002d1642") / "v1"
    files = fake_hf.canonical_from_mirror(v1)
    rows = [json.loads(x) for x in (v1 / "data" / "documents.jsonl").read_text(encoding="utf-8").splitlines() if x]
    return files, sorted(rows, key=lambda r: r["doc_id"])


def _replace_original(files: dict, old: str, new_bytes: bytes) -> dict:
    new = _sha(new_bytes)
    out = {}
    for k, v in files.items():
        k2 = k.replace(old, new)
        if k2 == f"data/raw/syn/{new}.pdf":
            out[k2] = new_bytes
        elif k.endswith(".csv") or k.startswith("data/meta/"):
            out[k2] = v.replace(old.encode(), new.encode())
        else:
            out[k2] = v
    return out


def _convert(files: dict, doc_ids: list[str]):
    plan = {"canonical": {"repo": fake_hf.REPO, "revision": fake_hf.CANON_REV, "layout": "HF_CANONICAL_V1", "doc_ids": doc_ids,
                          "research": []}}
    local = dict(real_corpus.CONVERSION_LOCAL_INPUTS)
    return real_corpus.convert_canonical(plan, files.get, lambda n: str(REPO / local[n]), register=load_register(), v7_shas=set())


@pytest.fixture(scope="module")
def converted(mirror):
    files, rows = _canonical(mirror)
    ids = [r["doc_id"] for r in rows]
    base_out, base_rep = _convert(files, ids)
    t_doc, j_doc = rows[0], rows[1]
    t_old, j_old = t_doc["source_copy"]["sha256"], j_doc["source_copy"]["sha256"]
    t_bytes = _signed_update_cut(files[f"data/raw/syn/{t_old}.pdf"], 6000)
    j_bytes = files[f"data/raw/syn/{j_old}.pdf"] + b"\r\n<html>proxy notice</html>\n" * 80
    mod = _replace_original(_replace_original(files, t_old, t_bytes), j_old, j_bytes)
    out, rep = _convert(mod, ids)
    out2, rep2 = _convert(mod, ids)
    return {"base": (base_out, base_rep), "mod": (out, rep), "again": (out2, rep2), "t": (t_doc["doc_id"], _sha(t_bytes), t_bytes),
            "j": (j_doc["doc_id"], _sha(j_bytes)), "ids": ids}


def _docs(out) -> dict:
    return {d["doc_id"]: d for d in (json.loads(x) for x in out["v1/data/documents.jsonl"].decode().splitlines() if x)}


def test_fixture_originals_are_complete_and_nothing_is_flagged(converted):
    out, rep = converted["base"]
    assert rep["dropped"] == [] and rep["completeness_flagged"] == [] and rep["completeness_flagged_by_reason"] == {}
    assert rep["pdf_trailing_data_not_flagged"] == [] and rep["completeness_rule"] == pc.RULE
    assert rep["pdf_completeness_undetermined_not_flagged"] == []
    assert {d["source_copy"]["completeness"] for d in _docs(out).values()} == {"NOT_CHECKED"}


def test_truncated_original_is_converted_with_truncated_at_source(converted):
    out, rep = converted["mod"]
    did, h, data = converted["t"]
    assert rep["converted"] == len(converted["ids"]) and rep["dropped"] == []      # still converted, not dropped
    assert rep["completeness_flagged_by_reason"] == {"PDF_TRUNCATED_AT_SOURCE": 1}
    (f,) = rep["completeness_flagged"]
    assert f["doc_id"] == did and f["sha256"] == h and f["reason"] == "PDF_TRUNCATED_AT_SOURCE"
    assert f["follows"] == "INDIRECT_OBJECT 6 0" and f["bytes"] == len(data) and f["pages_opened"] >= 1
    d = _docs(out)[did]
    assert d["source_copy"]["completeness"] == "TRUNCATED_AT_SOURCE" and d["source_copy"]["sha256"] == h
    si = d["status_axes"]["source_integrity"]
    assert si["value"] == "TRUNCATED_AT_SOURCE" and "PDF_TRUNCATED_AT_SOURCE" in si["basis"] and si["evidence_ref"] == pc.EVIDENCE_REF
    assert d["status_axes"]["publication"]["value"] == "PUBLISHED"
    # the contract accepts it: schema valid, and the only finding is the PUBLISHED_TRUNCATED warning the site acts on
    issues = record_issues("document", d, load_register(), "f2")
    assert [i.code for i in issues if i.severity == "error"] == []
    assert "PUBLISHED_TRUNCATED" in {i.code for i in issues}


def test_trailing_junk_original_is_reported_but_not_changed(converted):
    out, rep = converted["mod"]
    did, h = converted["j"]
    (t,) = rep["pdf_trailing_data_not_flagged"]
    assert t["doc_id"] == did and t["sha256"] == h
    d = _docs(out)[did]
    assert d["source_copy"]["completeness"] == "NOT_CHECKED" and d["status_axes"]["source_integrity"]["value"] == "BYTE_VERIFIED"


def test_no_other_document_changes(converted):
    base, mod = _docs(converted["base"][0]), _docs(converted["mod"][0])
    changed = {converted["t"][0], converted["j"][0]}
    assert set(base) == set(mod)
    for did in set(base) - changed:
        assert base[did] == mod[did], did
    # the junk copy differs only by its new bytes (sha256, size, vault path)
    j0, j1 = copy.deepcopy(base[converted["j"][0]]), copy.deepcopy(mod[converted["j"][0]])
    for d in (j0, j1):
        d.pop("source_copy")
        d["provenance"].pop("hf")
    assert j0 == j1


def test_conversion_is_deterministic(converted):
    (o1, r1), (o2, r2) = converted["mod"], converted["again"]
    assert o1["v1/data/documents.jsonl"] == o2["v1/data/documents.jsonl"] and r1 == r2


def test_unopenable_pdf_is_still_dropped_not_flagged(mirror):
    files, rows = _canonical(mirror)
    doc = rows[0]
    old = doc["source_copy"]["sha256"]
    cut = files[f"data/raw/syn/{old}.pdf"][:40]       # header and a fragment: PDFium refuses it
    assert _pages(cut) is None
    _, rep = _convert(_replace_original(files, old, cut), [r["doc_id"] for r in rows])
    assert rep["dropped"] == [{"doc_id": doc["doc_id"], "reason": "PDF_UNOPENABLE"}] and rep["completeness_flagged"] == []


# ------------------------------------------------------------------------------------------------ V3A-07 (conservative rule)

def _codex_valid() -> bytes:
    """The independent assurance's synthetic valid PDF shape (one page drawing one Flate image twice; V3A-07)."""
    import zlib
    img = zlib.compress(b"\xff\x00\x00\x00\xff\x00\x00\x00\xff\xff\xff\xff")
    stream = b"q 16 0 0 16 0 0 cm /Im0 Do Q q 8 0 0 8 24 0 cm /Im0 Do Q"
    bodies = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 40 40] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>",
              b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /BitsPerComponent 8 /ColorSpace /DeviceRGB /Filter /FlateDecode /Length "
              + str(len(img)).encode() + b" >>\nstream\n" + img + b"\nendstream",
              b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out, offsets = b"%PDF-1.4\n%\xb5\xb6\xb7\xb8\n", []
    for i, body in enumerate(bodies, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    return out + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" + str(x).encode() + b"\n%%EOF\n"


def test_codex_valid_pdf_is_complete_tail():
    valid = _codex_valid()
    assert _pages(valid) == 1
    assert pc.classify(valid)["class"] == pc.COMPLETE_TAIL


def test_codex_case_truncated_update_after_comment_is_truncated():
    # was TRAILING_DATA: a comment before the cut update hid it from the tail rule
    r = pc.classify(_codex_valid() + b"% first comment\n6 0 obj\n<< /Example")
    assert r["class"] == pc.TRUNCATED and r["follows"] == "INDIRECT_OBJECT 6 0"


def test_codex_case_eof_inside_unterminated_literal_is_not_complete():
    # was COMPLETE_TAIL: the last %%EOF sits inside an unterminated string, not after startxref
    data = _codex_valid() + b"6 0 obj\n(%%EOF"
    r = pc.classify(data)
    assert r["class"] != pc.COMPLETE_TAIL
    assert r["class"] == pc.TRUNCATED and r["follows"] == "INDIRECT_OBJECT 6 0" and r["revision_ends"] == 1
    assert r["last_eof_offset"] == len(data) - 5 and r["last_revision_end"] < r["last_eof_offset"]


def test_codex_case_trailing_data_beginning_xref_is_undetermined():
    # was TRUNCATED: `xref` followed by prose is not an xref section; the tail cannot be classified either way
    r = pc.classify(_codex_valid() + b"xref optional sidecar metadata")
    assert r["class"] == pc.UNDETERMINED and r["follows"] == "XREF_KEYWORD_NOT_PDF_SYNTAX"


def test_codex_cases_all_still_open_in_pdfium():
    # the three adverse files open in PDFium (Poppler in the assurance run): opening is not completeness evidence
    v = _codex_valid()
    for tail in (b"% first comment\n6 0 obj\n<< /Example", b"6 0 obj\n(%%EOF", b"xref optional sidecar metadata"):
        assert _pages(v + tail) == 1


def test_eof_markers_without_any_revision_end_are_undetermined():
    base = _pdf()
    no_startxref = base[:base.rfind(b"startxref")] + b"%%EOF\n"
    r = pc.classify(no_startxref)
    assert r["class"] == pc.UNDETERMINED and r["follows"] == "EOF_MARKER_WITHOUT_STARTXREF"


def test_stray_eof_and_keyword_tails_are_not_complete():
    base = _pdf()
    assert pc.classify(base + b"%%EOF\n")["follows"] == "STRAY_EOF_MARKER"
    assert pc.classify(base + b"trailer of the film")["class"] == pc.UNDETERMINED
    assert pc.classify(base + b"startxref later")["class"] == pc.UNDETERMINED
    assert pc.classify(base + b"startxref\n123\n")["class"] == pc.TRUNCATED


def test_final_revision_that_does_not_verify_is_undetermined():
    base = _pdf()
    x = base.rfind(b"startxref")
    off = int(base[x + 9:base.rfind(b"%%EOF")].strip())
    # startxref names an offset that is not an xref section
    bad_off = base[:x] + b"startxref\n%d\n%%%%EOF\n" % (off - 7)
    r = pc.classify(bad_off)
    assert r["class"] == pc.UNDETERMINED and r["follows"] == "STARTXREF_NOT_AT_XREF"
    # an in-use xref entry that does not point to its object header
    first = base.find(b"0000000000 65535 f \n") + 20
    wrong = base[:first] + b"0000000001" + base[first + 10:]
    r = pc.classify(wrong)
    assert r["class"] == pc.UNDETERMINED and r["follows"] == "XREF_ENTRY_NOT_AT_OBJECT"
    # trailer without /Root
    assert pc.classify(base.replace(b"/Root 1 0 R", b"/Info 1 0 R"))["follows"] == "TRAILER_WITHOUT_ROOT"
    # structure=False never yields COMPLETE_TAIL
    assert pc.classify(base, structure=False)["class"] == pc.UNDETERMINED


def _signed_complete(base: bytes, cover_delta: int = 0) -> bytes:
    """`base` plus a complete incremental update holding a signature dictionary whose /ByteRange ends at the update's
    %%EOF plus its EOL (shifted by cover_delta)."""
    start = len(base)
    upd = b"6 0 obj\n<</Type/Sig/Filter/Adobe.PPKLite/ByteRange[0 0000000010 0000000020 XXXXXXXXXX]/Contents<00>>>\nendobj\n"
    x = start + len(upd)
    prev = int(base[base.rfind(b"startxref") + 9:base.rfind(b"%%EOF")].strip())
    out = base + upd + b"xref\n6 1\n%010d 00000 n \ntrailer\n<</Size 7/Root 1 0 R/Prev %d>>\nstartxref\n%d\n%%%%EOF\n" % (start, prev, x)
    return out.replace(b"XXXXXXXXXX", b"%010d" % (len(out) - 20 + cover_delta))


def test_signature_byterange_is_checked_against_revision_ends():
    base = _pdf()
    assert pc.classify(_signed_complete(base))["class"] == pc.COMPLETE_TAIL
    r = pc.classify(_signed_complete(base, 500))
    assert r["class"] == pc.TRUNCATED and r["follows"] == "SIGNATURE_BYTERANGE_BEYOND_FILE"
    short = pc.classify(_signed_complete(base, -30))
    assert short["class"] == pc.UNDETERMINED and short["follows"] == "SIGNATURE_BYTERANGE_NOT_AT_REVISION_END"
    doc = {"source_copy": {}, "status_axes": {"source_integrity": {"value": "BYTE_VERIFIED", "recorded_at": None}}}
    pc.mark_truncated(doc, r)
    assert "ByteRange" in doc["status_axes"]["source_integrity"]["basis"]


def test_mupdf_runtime_outside_the_accepted_pin_is_undetermined(monkeypatch):
    monkeypatch.setattr(pc, "ACCEPTED_MUPDF", frozenset())
    r = pc.classify(_pdf())
    assert r["class"] == pc.UNDETERMINED and r["follows"] == "MUPDF_RUNTIME_NOT_ACCEPTED"


def test_complete_tail_only_when_structure_verified_under_mutation():
    # property over single-byte deletions and substitutions of a valid file: COMPLETE_TAIL only with verified structure
    base = _codex_valid()
    seen = set()
    for i in range(0, len(base), max(1, len(base) // 60)):
        for mutated in (base[:i] + base[i + 1:], base[:i] + b"#" + base[i + 1:]):
            r = pc.classify(mutated)
            seen.add(r["class"])
            assert r["class"] in pc.CLASSES
            if r["class"] == pc.COMPLETE_TAIL:
                assert r["structure"]["final_xref"] == "VERIFIED" and r["structure"]["mupdf"]["result"] == "VERIFIED"
    assert pc.UNDETERMINED in seen


def test_truncated_derivative_is_not_quotable(converted):
    # V3A-03 at build time: the derivative of a copy truncated at source carries quoting_permitted false
    def der(out):
        return {d["doc_id"]: d for d in (json.loads(x) for x in out["v1/data/derived_text.jsonl"].decode().splitlines() if x)}
    mod, base = der(converted["mod"][0]), der(converted["base"][0])
    did = converted["t"][0]
    assert mod[did]["quoting_permitted"] is False and base[did]["quoting_permitted"] is True
    assert all(mod[k]["quoting_permitted"] == base[k]["quoting_permitted"] for k in mod if k != did)
