import importlib.util
from pathlib import Path

import pytest

from mimamsa_kbuild import product_inputs, register_fit as tool
from mimamsa_kbuild.errors import BuildRefused

spec = importlib.util.spec_from_file_location("add_transcription_notices", Path(__file__).resolve().parents[3] / "tools" / "quotation" / "add_transcription_notices.py")
notices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notices)

RECORDS = [{"doc_id": "a", "source_copy_sha256": "1", "pages": [
    {"page": 1, "ocr_engine": "tc1-corrected", "text_sha256": "t1"}, {"page": 2, "ocr_engine": None, "text_sha256": "t2"}]}]
HELD = tool.pages_of(RECORDS)
AI, SCAN = tool.NONE, tool.SCAN


def reg(*notices, **more):
    return {"document_authorisations": [{"doc_id": "a", "sha256": "1"}],
            "page_notices": [{"doc_id": "a", "sha256": "1", "pages": p, "notice": n} for n, p in notices], **more}


def test_a_register_made_for_this_library_fits():
    assert tool.check(reg((AI, [1]), (SCAN, [2])), HELD) == []
    assert tool.check(reg((tool.AI, [1])), HELD) == []


def test_labels_of_an_earlier_library_are_found():
    assert tool.check(reg((SCAN, [1])), HELD) == [("CORRECTION_CALLED_SCAN", "a", 1)]
    assert tool.check(reg((AI, [1, 2])), HELD) == [("SCAN_CALLED_CORRECTION", "a", 2)]


def test_an_unlabelled_correction_needs_a_check_of_the_exact_text():
    assert tool.check(reg(("Another notice.", [1])), HELD) == [("CORRECTION_NOT_LABELLED", "a", 1)]
    assert tool.check(reg(), HELD, [{"doc_id": "a", "page": 1, "text_sha256": "t1"}]) == []
    assert tool.check(reg(), HELD, [{"doc_id": "a", "page": 1, "text_sha256": "older"}]) == [("CORRECTION_NOT_LABELLED", "a", 1)]


def test_other_copies_and_pages_are_found():
    r = reg((AI, [1]), page_restrictions=[{"doc_id": "a", "sha256": "9", "page": 1}, {"doc_id": "a", "sha256": "1", "page": 3}, {"doc_id": "b", "sha256": "1", "page": 1}])
    assert tool.check(r, HELD) == [("OTHER_COPY", "a", None), ("OTHER_COPY", "b", None), ("PAGE_NOT_IN_LIBRARY", "a", 3)]
    assert ("OTHER_COPY", "b", None) not in tool.check(r, HELD, uncut=True) and ("OTHER_COPY", "a", None) in tool.check(r, HELD, uncut=True)


def test_the_words_are_those_the_notices_are_written_with():
    assert (tool.NONE, tool.AI, tool.SCAN, tool.FEW) == (notices.NONE, notices.AI, notices.SCAN, notices.FEW)


def test_the_build_refuses_a_register_of_an_earlier_library():
    product_inputs.require_true_labels(reg((AI, [1]), (SCAN, [2])), RECORDS)
    for r in (reg((SCAN, [1])), reg((AI, [1, 2])), reg()):
        with pytest.raises(BuildRefused, match="REGISTER_LABELS"):
            product_inputs.require_true_labels(r, RECORDS)


def test_two_texts_of_one_copy_are_refused_and_not_guessed():
    with pytest.raises(ValueError, match="SEVERAL_TEXTS"):
        tool.pages_of(RECORDS * 2)
    with pytest.raises(BuildRefused, match="SEVERAL_TEXTS"):
        product_inputs.require_true_labels(reg((AI, [1])), RECORDS * 2)


def test_a_page_record_without_its_own_hash_is_read_and_never_excused():
    held = tool.pages_of([{"doc_id": "a", "source_copy_sha256": "1", "pages": [{"page": 1, "ocr_engine": "tc1-corrected"}, {"page": 2}]}])
    assert tool.check(reg((AI, [1])), held) == []
    assert tool.check(reg(), held, [{"doc_id": "a", "page": 1, "text_sha256": None}]) == [("CORRECTION_NOT_LABELLED", "a", 1)]
