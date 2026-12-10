"""Gate 5 (Codex C2): the S4 pre-check and the S8 gate refuse when a required surface was not fully scanned.

Both build-side entry points call the same library gate (stages.miml_disclosure_gate); a coverage gap is
MIML_GATE_UNVERIFIED there and maps to BUILD_MIML_GATE_UNVERIFIED (S8) and BUILD_MIML_PRECHECK_UNVERIFIED (S4).
Synthetic store and synthetic trees only (conftest ``miml_synthetic_store``); no build, never the real store."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from conftest import load_spec

from mimamsa_kbuild import miml_integration as miml
from mimamsa_kbuild import stages
from mimamsa_kbuild.errors import BuildRefused


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def _tree(base: Path) -> Path:
    tree = base / "tree"
    (tree / "data").mkdir(parents=True)
    (tree / "data" / "documents.jsonl").write_text('{"text": "public synthetic words"}\n', encoding="utf-8")
    return tree


def _cases(base: Path) -> dict[str, tuple[Path, str]]:
    """name -> (tree, expected gap reason). Each tree holds no manual text: only the coverage gap can refuse."""
    out = {}
    t = _tree(base / "damaged")
    good = _zip({"data/x.txt": b"public synthetic words\n"})
    (t / "bundle.zip").write_bytes(good[: len(good) // 2])
    out["damaged_zip"] = (t, "unreadable_zip")
    t = _tree(base / "deep")
    data, name = b"public synthetic words\n", "x.txt"
    for i in range(4, 0, -1):                      # bundle.zip!l2.zip!l3.zip!l4.zip!x.txt: l4.zip is past the limit
        data, name = _zip({name: data}), f"l{i}.zip"
    (t / "bundle.zip").write_bytes(data)
    out["nesting_limit"] = (t, "container_nesting_limit")
    out["missing_root"] = (base / "no-such-tree", "missing_root")
    return out


def test_s8_gate_refuses_on_every_coverage_gap(tmp_path, miml_synthetic_store):
    for case, (tree, reason) in _cases(tmp_path).items():
        with pytest.raises(BuildRefused) as e:
            stages.miml_disclosure_gate(load_spec(), tree, "S8", evidence_dir=tmp_path / f"ev-{case}")
        assert e.value.code == "BUILD_MIML_GATE_UNVERIFIED", case
        first = e.value.details[0]
        assert first["code"] == "MIML_GATE_UNVERIFIED" and "coverage incomplete" in first["message"], case
        assert reason in first["message"], case
        ev = [d for d in e.value.details if d["code"] == "MIML_GATE_REPORT"]
        assert len(ev) == 1, case
        rec = json.loads((tmp_path / f"ev-{case}" / Path(ev[0]["message"]).name).read_text(encoding="utf-8"))
        cov = rec["report"]["coverage"]
        assert cov["complete"] is False and len(cov["not_scanned"]) > 0, case
        assert reason in cov["not_scanned_by_reason"], case
        for w in miml_synthetic_store["words"]:
            assert w not in json.dumps(e.value.as_dict())


def test_s4_precheck_refuses_on_every_coverage_gap(tmp_path):
    for case, (tree, reason) in _cases(tmp_path).items():
        with pytest.raises(BuildRefused) as e:
            miml.precheck(load_spec(), {}, tree, stages.miml_disclosure_gate, "S4")
        assert e.value.code == "BUILD_MIML_PRECHECK_UNVERIFIED" and e.value.stage == "S4", case
        assert any("coverage incomplete" in d.get("message", "") and reason in d.get("message", "")
                   for d in e.value.details), case


def test_clean_synthetic_tree_still_passes_with_complete_coverage(tmp_path):
    tree = _tree(tmp_path)
    (tree / "bundle.zip").write_bytes(_zip({"data/x.txt": b"public synthetic words\n"}))
    rep = stages.miml_disclosure_gate(load_spec(), tree, "S8")
    assert rep["gate"] == "PASS" and rep["findings"] == []
    assert rep["coverage"]["complete"] is True and rep["coverage"]["not_scanned"] == []
    assert rep["coverage"]["files_discovered"] == 2
