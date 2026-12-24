"""tools/quotation/add_page_notices.py and the notices kept in config/quotation."""
from __future__ import annotations

import importlib.util
import json

import pytest

from mimamsa_kbuild import REPO

_s = importlib.util.spec_from_file_location("add_page_notices", REPO / "tools" / "quotation" / "add_page_notices.py")
tool = importlib.util.module_from_spec(_s)
_s.loader.exec_module(tool)

SHA = "a" * 64
REG = {"format": "x", "document_authorisations": [{"doc_id": "d", "sha256": SHA}], "page_restrictions": [],
       "page_notices": [{"doc_id": "d", "sha256": SHA, "pages": [1, 2], "notice": "Scanner text.", "evidence": "e"}]}


def _n(**kw):
    return {"format": "mimamsa-page-notices/1", "page_notices": [{"doc_id": "d", "sha256": SHA, "page_ranges": [[1, 2], [6, 6]],
                                                                  "notice": "Hindi text.", "evidence": "e", **kw}]}


def test_a_notice_is_added_before_the_others_and_nothing_else_changes():
    out = tool.build(REG, _n())
    assert out["page_notices"][0]["pages"] == [1, 2, 6] and out["page_notices"][1:] == REG["page_notices"]
    assert {k: v for k, v in out.items() if k != "page_notices"} == {k: v for k, v in REG.items() if k != "page_notices"}


@pytest.mark.parametrize("change, code", [({"sha256": "b" * 64}, "COPY_NOT_IN_REGISTER"), ({"notice": "x" * 301}, "NOTICE_LENGTH"),
                                          ({"page_ranges": [[1, 3], [2, 4]]}, "PAGES"), ({"page_ranges": [[0, 1]]}, "PAGES"),
                                          ({"notice": "Scanner text."}, "ALREADY_THERE")])
def test_faulty_notices_are_refused(change, code):
    with pytest.raises(SystemExit) as e:
        tool.build(REG, _n(**change))
    assert str(e.value).startswith(code)


def test_the_kept_notices_are_well_formed():
    n = json.loads((REPO / "config" / "quotation" / "two_language_page_notices.json").read_bytes())
    reg = {"document_authorisations": [{"doc_id": x["doc_id"], "sha256": x["sha256"]} for x in n["page_notices"]], "page_notices": []}
    assert [len(x["pages"]) for x in tool.build(reg, n)["page_notices"]] == [22, 2, 1, 1]


def test_a_register_without_notices_gets_its_first():
    reg = {k: v for k, v in REG.items() if k != "page_notices"}
    assert [x["pages"] for x in tool.build(reg, _n())["page_notices"]] == [[1, 2, 6]]
