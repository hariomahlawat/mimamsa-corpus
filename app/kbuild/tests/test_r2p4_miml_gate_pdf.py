"""R2-P4: S8 runs the MIML gate with PDF text-layer scanning over the exact release tree.
Synthetic store and synthetic canary words only (conftest ``miml_synthetic_store``); never the real store."""
from __future__ import annotations

import json
import shutil

import pytest
from conftest import load_spec

from mimamsa_kbuild import stages
from mimamsa_kbuild.errors import BuildRefused

fitz = pytest.importorskip("pymupdf")


def _pdf(text: str, **save) -> bytes:
    doc = fitz.open()
    doc.new_page().insert_textbox(fitz.Rect(40, 40, 555, 800), text, fontsize=8)
    out = doc.tobytes(deflate=True, **save)
    doc.close()
    return out


def test_signed_build_scans_the_shipped_original_pdfs(built):
    rep = json.loads((built["root"] / "S8" / stages.MIML_GATE_REPORT).read_text(encoding="utf-8"))
    assert rep["gate"] == "PASS"
    shipped = sum(1 for p in (built["root"] / "S7" / "release").rglob("*.pdf"))
    assert shipped > 0
    assert rep["pdf"]["units"] >= shipped and rep["pdf"]["extracted"] == rep["pdf"]["units"]
    assert rep["pdf"]["failures"] == [] and "binary.pdf" not in rep["unscanned"]


def test_planted_pdf_text_layer_fails_and_unreadable_pdf_is_unverified(built, tmp_path, miml_synthetic_store):
    tree = tmp_path / "release"
    shutil.copytree(built["root"] / "S7" / "release", tree)
    words = miml_synthetic_store["words"]
    enc = tree / "originals" / "locked.pdf"
    enc.write_bytes(_pdf(" ".join(words[200:214]), encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="u-syn", owner_pw="o-syn"))
    with pytest.raises(BuildRefused) as e:
        stages.miml_disclosure_gate(load_spec(), tree)
    assert e.value.code == "BUILD_MIML_GATE_UNVERIFIED"
    assert {"code": "PDF_ENCRYPTED_NEEDS_PASSWORD", "message": "originals/locked.pdf"} in e.value.details
    enc.unlink()
    (tree / "originals" / "canary.pdf").write_bytes(_pdf(" ".join(words[100:114])))
    with pytest.raises(BuildRefused) as e:
        stages.miml_disclosure_gate(load_spec(), tree)
    assert e.value.code == "BUILD_MIML_GATE_FAILED"
    assert any(d["code"] == "MANUAL_SHINGLE" and d["message"].startswith("originals/canary.pdf#p1:") for d in e.value.details)
    assert words[105] not in json.dumps(e.value.as_dict())
