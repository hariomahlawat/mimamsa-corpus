import pytest

from mimamsa_kbuild import REPO, library_fit as fit, product_inputs
from mimamsa_kbuild.errors import BuildRefused

REPAIRS = fit.load((REPO / fit.RULES).read_bytes())
HAS = fit.in_source(REPAIRS, REPO)


def library(change=None, leave_out=None):
    out = []
    for r in REPAIRS:
        for d, pages in r["documents"].items():
            if d != leave_out:
                out.append({"doc_id": d, "source_copy_sha256": "1", "pages": [{"page": 1, "text_sha256": "t"}, *(
                    {"page": int(p), "text_sha256": "scan" if (d, p) == change else t[0]} for p, t in pages.items())]})
    return out + [{"doc_id": "another", "source_copy_sha256": "2", "pages": [{"page": 1, "text_sha256": "x"}]}]


def test_the_program_of_this_commit_has_every_repair_it_lists():
    assert HAS == {r["id"] for r in REPAIRS}   # a repair taken out of the code must be taken out of the list, knowingly
    assert sum(len(p) for r in REPAIRS for p in r["documents"].values()) == 30


def test_repair_and_pages_together_fit():
    assert fit.check(REPAIRS, HAS, library()) == []


def test_every_page_is_needed():
    for d, pages in REPAIRS[0]["documents"].items():
        for p in pages:
            assert fit.check(REPAIRS, HAS, library(change=(d, p))) == [("PAGE_NOT_CORRECTED", d, int(p))]


def test_a_missing_document_and_a_missing_page_are_found():
    d = "rules-aft-procedure-rules-2008"
    assert fit.check(REPAIRS, HAS, library(leave_out=d)) == [("DOCUMENT_NOT_HELD", d, None)]
    lib = library()
    lib[0]["pages"].pop()
    assert [f[0] for f in fit.check(REPAIRS, HAS, lib)] == ["PAGE_NOT_CORRECTED"]


def test_the_pages_without_the_repair_are_found():
    assert {f[0] for f in fit.check(REPAIRS, set(), library())} == {"PROGRAM_LACKS_REPAIR"}
    assert fit.check(REPAIRS, set(), []) == []


def test_the_signed_build_refuses_them_apart():
    product_inputs.require_library_fit(library())
    for lib in (library(change=("rules-aft-procedure-rules-2008", "23")), [], library(leave_out="rules-aft-amendment-procedure-rules-2011")):
        with pytest.raises(BuildRefused, match="LIBRARY_FIT"):
            product_inputs.require_library_fit(lib)


def test_a_made_up_library_may_lack_the_documents_but_not_hold_them_wrongly():
    product_inputs.require_library_fit([], fixture=True)
    with pytest.raises(BuildRefused, match="PAGE_NOT_CORRECTED"):
        product_inputs.require_library_fit(library(change=("rules-aft-procedure-rules-2008", "23")), fixture=True)


def test_an_unreadable_or_absent_list_refuses(tmp_path):
    with pytest.raises(BuildRefused, match="LIBRARY_FIT"):
        product_inputs.require_library_fit(library(), tmp_path)
    for bad in (b"{}", b'{"format": "mimamsa-library-fit/1", "repairs": []}', b'{"format": "mimamsa-library-fit/1", "repairs": [{"id": "a", "documents": {"d": {}}}]}'):
        with pytest.raises(ValueError, match="LIBRARY_FIT"):
            fit.load(bad)
