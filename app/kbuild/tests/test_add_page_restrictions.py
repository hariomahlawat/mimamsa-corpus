import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("add_page_restrictions", REPO / "tools/quotation/add_page_restrictions.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

OLD = {"doc_id": "a", "sha256": "1", "page": 2, "reason": "NUMBERS_DIFFER_FROM_PAGE_IMAGE", "evidence": "earlier"}
REG = {"format": "f", "document_authorisations": [{"doc_id": "a", "sha256": "1"}], "page_restrictions": [OLD],
       "passage_restrictions": [{"doc_id": "a", "sha256": "1", "page": 3}, {"doc_id": "b", "sha256": "2", "page": 3}], "page_notices": []}


def defects(*docs, reason="TEXT_DIFFERS_FROM_PAGE_IMAGE"):
    return {"format": "mimamsa-page-defects/1", "kinds": {"TORN": {"reason": reason, "evidence": "seen"}},
            "documents": [{"doc_id": d, "sha256": s, "kind": "TORN", "pages": p} for d, s, p in docs]}


def test_only_the_named_pages_are_added():
    out, n = tool.add(REG, defects(("a", "1", [3, 2, 1])))
    assert n == {"named": 3, "added": 2, "already_restricted": 1, "passages_given_way": 1}
    assert out["page_restrictions"] == [OLD] + [{"doc_id": "a", "sha256": "1", "page": p, "reason": "TEXT_DIFFERS_FROM_PAGE_IMAGE", "evidence": "seen"} for p in (1, 3)]
    assert out["passage_restrictions"] == [REG["passage_restrictions"][1]]
    assert all(out[k] == REG[k] for k in ("format", "document_authorisations", "page_notices"))


@pytest.mark.parametrize("bad", [defects(("a", "1", [1]), ("a", "1", [1])), defects(("a", "1", [])), defects(("a", "1", [0])),
                                 defects(("a", "1", [1]), reason="BECAUSE"), {"format": "x"}])
def test_a_wrong_list_is_refused(bad):
    with pytest.raises(SystemExit):
        tool.add(REG, bad)


def test_the_committed_list_is_well_formed():
    d = json.loads((REPO / "config/quotation/judgment_text_defects_2026-12-25.json").read_text(encoding="utf-8"))
    _, n = tool.add({"page_restrictions": []}, d)
    assert n["added"] == 522 and all(len(x["sha256"]) == 64 for x in d["documents"])
