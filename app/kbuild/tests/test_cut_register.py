import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("cut_register", Path(__file__).resolve().parents[3] / "tools" / "quotation" / "cut_register.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

HELD = tool.held_copies([json.dumps({"doc_id": "a", "source_copy": {"sha256": "1"}}), ""])


def test_only_entries_of_documents_not_held_are_left_out():
    reg = {"format": "f", "document_authorisations": [{"doc_id": "a", "sha256": "1"}, {"doc_id": "b", "sha256": "2"}],
           "page_restrictions": [{"doc_id": "a", "sha256": "1", "page": 1}], "page_notices": [{"doc_id": "b", "sha256": "2", "pages": [1]}]}
    out, left = tool.cut(reg, HELD)
    assert left == {"document_authorisations": 1, "page_restrictions": 0, "page_notices": 1}
    assert out["document_authorisations"] == [{"doc_id": "a", "sha256": "1"}] and out["page_restrictions"] == reg["page_restrictions"]
    assert "passage_restrictions" not in out and out["format"] == "f" and len(reg["document_authorisations"]) == 2


def test_an_entry_for_another_copy_of_a_held_document_stops_the_cut():
    with pytest.raises(SystemExit, match="another copy"):
        tool.cut({"page_restrictions": [{"doc_id": "a", "sha256": "9", "page": 1}]}, HELD)
