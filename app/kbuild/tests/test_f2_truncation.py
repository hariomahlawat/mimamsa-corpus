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
    for data in (base, base + b"\r\n", base + b"\x00" * 4096, base + b" \n\t\x0c" * 600, _complete_update(base)):
        r = pc.classify(data)
        assert r["class"] == pc.COMPLETE_TAIL and r["follows"] is None, r
    assert pc.classify(_complete_update(base))["eof_markers"] == 2
    # NUL padding pushes %%EOF out of the last 1,024 bytes: the window alone would call this truncated; the rule does not
    assert pc.classify(base + b"\x00" * 4096)["eof_in_last_1024"] is False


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
