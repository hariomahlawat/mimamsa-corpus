"""Copy links (schema/copy_link.schema.json, RECOVERY/build_copy_links.py): schema shape, byte and identity
re-verification, and negatives (non-prefix complete copy, hash mismatch, missing identity basis)."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RECOVERY = ROOT / "legal_knowledge" / "audit_work" / "V3-STREAM-A" / "RECOVERY"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from pipeline.schemas import errors  # noqa: E402


def _load():
    spec = importlib.util.spec_from_file_location("build_copy_links", RECOVERY / "build_copy_links.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bcl = _load()


def _rule():
    ns: dict = {"__name__": "pdf_completeness_test"}
    src = (ROOT / "app" / "kbuild" / "mimamsa_kbuild" / "pdf_completeness.py").read_bytes()
    exec(compile(src, "pdf_completeness.py", "exec"), ns)
    return ns["classify"]


CLASSIFY = _rule()
# Fixtures satisfy the conservative V3A-07 F-2 classifier (replacement r1 integration): a revision end is
# `startxref <n> %%EOF`, and COMPLETE_TAIL needs a verified final xref/trailer and a MuPDF page/content load.
# COMPLETE = a valid one-page PDF plus a complete incremental update; TRUNC = cut 10 bytes into that update.


def _base_pdf() -> bytes:
    content = b"BT /F1 12 Tf 72 720 Td (copy-link synthetic page) Tj ET"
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


def _with_update(base: bytes, obj: bytes) -> bytes:
    start = len(base)
    upd = b"6 0 obj\n" + obj + b"\nendobj\n"
    x = start + len(upd)
    prev = int(base[base.rfind(b"startxref") + 9:base.rfind(b"%%EOF")].strip())
    return base + upd + b"xref\n6 1\n%010d 00000 n \ntrailer\n<</Size 7/Root 1 0 R/Prev %d>>\nstartxref\n%d\n%%%%EOF\n" % (
        start, prev, x)


BASE = _base_pdf()
COMPLETE = _with_update(BASE, b"<</Type/Annot/Subtype/Text/Rect[0 0 10 10]>>")
TRUNC = COMPLETE[:len(BASE) + 10]                            # cut inside the appended update
H = lambda b: hashlib.sha256(b).hexdigest()                  # noqa: E731
PAGES = lambda b: 1                                          # noqa: E731  stands in for PDFium


def verify(t=TRUNC, c=COMPLETE, **kw):
    args = dict(t_sha=H(t), t_bytes=len(t), c_sha=H(c), c_bytes=len(c), classify=CLASSIFY, pdf_pages=PAGES)
    args.update(kw)
    return bcl.verify_bytes(t, c, **args)


def test_fixture_classes():
    assert CLASSIFY(TRUNC)["class"] == "TRUNCATED" and CLASSIFY(COMPLETE)["class"] == "COMPLETE_TAIL"


def test_verify_bytes_ok():
    ev = verify()
    assert ev["byte_prefix"] is True and ev["complete_copy_f2"]["class"] == "COMPLETE_TAIL"
    assert ev["signature_byterange"]["agrees_with_complete_bytes"] is None


def test_non_prefix_complete_copy_fails():
    other = COMPLETE.replace(b"Catalog", b"Catalox")
    with pytest.raises(bcl.LinkError, match="byte prefix"):
        verify(c=other)


def test_equal_length_is_not_a_strict_prefix():
    with pytest.raises(bcl.LinkError):
        verify(t=COMPLETE)


def test_hash_mismatch_fails():
    with pytest.raises(bcl.LinkError, match="sha256"):
        verify(c_sha="0" * 64)
    with pytest.raises(bcl.LinkError, match="sha256"):
        verify(t_sha="f" * 64)


def test_incomplete_tail_fails():
    with pytest.raises(bcl.LinkError, match="COMPLETE_TAIL"):
        verify(t=COMPLETE[:20], c=COMPLETE[:-8])         # complete candidate itself cut off


def test_unopenable_complete_copy_fails():
    with pytest.raises(bcl.LinkError, match="PDFium"):
        verify(pdf_pages=lambda b: None)


def test_byterange_disagreement_fails():
    # A signed update whose /ByteRange ends at the revision end without its EOL: F-2 accepts it (COMPLETE_TAIL), but
    # the declared size (c + d) is one byte short of the complete copy, which the link check refuses.
    upd = b"<</Type/Sig/Filter/Adobe.PPKLite/ByteRange[0 0000000010 0000000020 XXXXXXXXXX]/Contents<00>>>"
    c = _with_update(BASE, upd)
    c = c.replace(b"XXXXXXXXXX", b"%010d" % (len(c) - 20 - 1))
    assert CLASSIFY(c)["class"] == "COMPLETE_TAIL"
    t = c[:len(BASE) + 10]
    with pytest.raises(bcl.LinkError, match="ByteRange"):
        verify(t=t, c=c)


DOC = {"doc_id": "hc-delhi-2025-w-p-c-1-2025-x", "copy_tie": "v1_meta_sha256", "issue_date": "2025-08-05",
       "text": "Through: + W.P.(C) 990/2025, CM APPL. 4935/2025 UNION OF INDIA"}


def test_identity_ok():
    out = bcl.identity_basis(["W.P.(C)/990/2025"], "2025-08-05", [DOC])
    assert out[0]["case_number_source"] == "text" and out[0]["date_source"] == "metadata"


def test_missing_identity_basis_fails():
    with pytest.raises(bcl.LinkError, match="case number"):
        bcl.identity_basis(["W.P.(C)/991/2025"], "2025-08-05", [DOC])          # case number not in the text
    with pytest.raises(bcl.LinkError, match="date"):
        bcl.identity_basis(["W.P.(C)/990/2025"], "2025-08-06", [DOC])          # date differs in metadata
    with pytest.raises(bcl.LinkError, match="tied"):
        bcl.identity_basis(["W.P.(C)/990/2025"], "2025-08-05", [{**DOC, "copy_tie": None}])
    with pytest.raises(bcl.LinkError):
        bcl.identity_basis([], "2025-08-05", [DOC])


def test_identity_never_uses_filenames():
    doc = {**DOC, "doc_id": "hc-delhi-2025-w-p-c-990-2025-x", "text": "no case number here"}
    with pytest.raises(bcl.LinkError):
        bcl.identity_basis(["W.P.(C)/990/2025"], "2025-08-05", [doc])


# ---------------------------------------------------------------- schema, against the committed output

OUTPUTS = sorted(RECOVERY.glob("*_copy_links.jsonl"))


def _records():
    return [json.loads(l) for p in OUTPUTS for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.mark.skipif(not OUTPUTS, reason="no generated copy-links file")
def test_committed_output_valid_and_complete():
    recs = _records()
    reg = [json.loads(l) for l in (RECOVERY / "TRUNCATED_RECOVERY_REGISTER.jsonl").read_text(encoding="utf-8").splitlines()]
    want = {r["doc_id"]: r for r in reg if r["disposition"] == "RECOVERED_IN_CORPUS"}
    assert len(recs) == len(want) == 9
    for r in recs:
        assert errors("copy_link", r) == []
        w = want[r["truncated_copy"]["doc_id"]]
        assert r["truncated_copy"]["sha256"] == w["sha256"] and r["truncated_copy"]["bytes"] == w["bytes"]
        assert r["complete_copy"] | {"raw_path": None} == w["recovered_by"] | {"raw_path": None}
        assert r["verification"] != "human_verified" and r["relation"] == "COMPLETE_COPY_OF_SAME_WORK"
        assert r["truncated_copy_history"]["register_row"]["_provenance"] == w["_provenance"]
        text = json.dumps(r)
        assert not re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text)          # no e-mail addresses
        assert ":\\\\" not in text and "C:/" not in text and "E:/" not in text


@pytest.mark.skipif(not OUTPUTS, reason="no generated copy-links file")
def test_schema_negatives():
    good = _records()[0]
    assert errors("copy_link", good) == []

    def bad(mut):
        r = copy.deepcopy(good)
        mut(r)
        return errors("copy_link", r)
    assert bad(lambda r: r["evidence"].__setitem__("byte_prefix", False))
    assert bad(lambda r: r.__setitem__("verification", "human_verified"))
    assert bad(lambda r: r.__setitem__("relation", "supersedes"))
    assert bad(lambda r: r["truncated_copy"].__setitem__("completeness", "COMPLETE"))
    assert bad(lambda r: r["truncated_copy"].__setitem__("sha256", "xyz"))
    assert bad(lambda r: r["evidence"]["complete_copy_f2"].__setitem__("class", "LOOKS_FINE"))
    assert bad(lambda r: r["evidence"]["signature_byterange"].__setitem__("agrees_with_complete_bytes", False))
    assert bad(lambda r: r["evidence"].__setitem__("identity_basis", [
        {**e, "case_number_source": None} for e in r["evidence"]["identity_basis"]]))
    assert bad(lambda r: r["evidence"].__setitem__("identity_basis", []))
    assert bad(lambda r: r.__setitem__("extra", 1))
    assert bad(lambda r: r["c16_alternate_copy"].__setitem__("verification", "LEGAL_REVIEWED"))
