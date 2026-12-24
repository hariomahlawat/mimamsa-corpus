import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/quotation"))
import open_verified_pages as t

SHA = "a" * 64
DERIVED = [json.dumps({"doc_id": t.DOC, "source_copy_sha256": SHA, "text_sha256": "f" * 64, "pages": [{"page": p, "text_sha256": f"{p}" * 64} for p in (1, 2, 3)]})]
CORR = {"entries": [{"doc_id": t.DOC, "source_copy_sha256": SHA, "page": p, "corrected_page_text_sha256": f"{p}" * 64} for p in (1, 2)]}
OK = {"outcome": "VERIFIED", "by": "Reader X", "date": "2026-12-28", "evidence": "return 1", "accepted_by": "Checker Y"}


def reg(pages=(1, 2, 3)):
    return {"format": "mimamsa-quotation-policy/1", "document_authorisations": [],
            "page_restrictions": [{"doc_id": t.DOC, "sha256": SHA, "page": 2, "reason": "NUMBERS_DIFFER_FROM_PAGE_IMAGE", "evidence": "old text"}, {"doc_id": "other", "sha256": SHA, "page": 2, "reason": "TABLE_STRUCTURE_LOST", "evidence": "x"}],
            "page_notices": [{"doc_id": t.DOC, "sha256": SHA, "pages": list(pages), "notice": "n", "evidence": "e"}]}


OLD = t.defect_id({"reason": "NUMBERS_DIFFER_FROM_PAGE_IMAGE", "evidence": "old text"})


def rev(*rows): return {"format": "mimamsa-transcription-reviews/1", "pages": [{"doc_id": t.DOC, "page": p, "corrected_page_text_sha256": s or f"{p}" * 64, "ai_review": a, "human_review": None} for p, s, a in rows]}


def test_only_accepted_verified_pages_open():
    r, pages, withheld = t.build(reg(), rev((1, None, {**OK, "outcome": "VERIFIED_WITH_CORRECTIONS"}), (2, None, {**OK, "settles": [OLD]})), CORR, DERIVED)
    assert pages == [2] and not withheld
    a, = r["document_authorisations"]
    assert a["verified_pages"] == [2] and a["derivative_text_sha256"] == "f" * 64 and a["basis"] == t.BASIS and "Not checked by a person" in a["evidence"]
    assert [x["doc_id"] for x in r["page_restrictions"]] == ["other"]


def test_nothing_passed_changes_nothing():
    g = reg(); assert t.build(g, rev((1, None, None), (2, None, {**OK, "outcome": "UNRESOLVED"})), CORR, DERIVED) == (g, [], {})


def test_a_defect_the_review_does_not_settle_keeps_the_page_withheld():
    g = reg(); later = {"doc_id": t.DOC, "sha256": SHA, "page": 2, "reason": "TABLE_STRUCTURE_LOST", "evidence": "found in the corrected text"}
    g["page_restrictions"].append(later)
    assert t.build(g, rev((2, None, {**OK, "settles": [OLD]})), CORR, DERIVED) == (g, [], {2: [t.defect_id(later)]})
    assert t.build(reg(), rev((2, None, OK)), CORR, DERIVED)[1:] == ([], {2: [OLD]})
    r, pages, _ = t.build(g, rev((1, None, OK), (2, None, OK)), CORR, DERIVED)   # another page opens; both defects stay
    assert pages == [1] and len(r["page_restrictions"]) == 3
    with pytest.raises(SystemExit, match="SETTLES_NO_SUCH_DEFECT"): t.build(reg(), rev((1, None, {**OK, "settles": ["0" * 16]})), CORR, DERIVED)


@pytest.mark.parametrize("row,pages,why", [
    ((2, None, {k: v for k, v in OK.items() if k != "accepted_by"}), (1, 2), "REVIEW_NOT_ACCEPTED"),
    ((2, "9" * 64, OK), (1, 2), "REVIEW_OF_OTHER_TEXT"),
    ((3, None, OK), (1, 2, 3), "REVIEW_OF_OTHER_TEXT"),      # the library serves the scanner's text there
    ((2, None, OK), (1,), "NO_NOTICE")])
def test_refusals(row, pages, why):
    with pytest.raises(SystemExit, match=why): t.build(reg(pages), rev(row), CORR, DERIVED)


def test_the_basis_is_the_applications():
    src = (Path(__file__).resolve().parents[1] / "app/b1/src/Mimamsa.Core/Generation/QuotationPolicy.cs").read_text(encoding="utf-8")
    assert f'VerifiedPagesBasis = "{t.BASIS}"' in src
