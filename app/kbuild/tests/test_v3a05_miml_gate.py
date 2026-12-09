"""V3A-05: the release path (S8, before signing) runs the strict MIML disclosure gate and fails closed.
Synthetic store and synthetic canary words only (conftest ``miml_synthetic_store``); never the real store."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import zipfile
from pathlib import Path

import pytest
from conftest import copy_build, load_spec

from mimamsa_kbuild import stages
from mimamsa_kbuild.cli import run_build
from mimamsa_kbuild.errors import BuildRefused


def _build(out, mirror, dev_key, accel, **kw):
    return run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel, apply_budget=False, **kw)


def test_signed_build_records_a_verified_gate_pass(built):
    rep = json.loads((built["root"] / "S8" / stages.MIML_GATE_REPORT).read_text(encoding="utf-8"))
    assert rep["gate"] == "PASS"
    for art in ("disclosure_index", "fingerprints"):
        assert rep[art]["verified"] is True and rep[art]["coverage_entries"] > 0 and rep[art]["coverage_renditions"] == 1
        assert rep[art]["pin_source"] == "ENV_MIMAMSA_MIML_PIN"     # recorded: a synthetic pin, development only
    assert rep["units_scanned"] > rep["files"] > 0                   # SQLite text stores were opened and scanned
    assert not any((built["root"] / "S8" / "bundle").rglob(stages.MIML_GATE_REPORT))   # report is not shipped


@pytest.mark.parametrize("unset", ["MIMAMSA_MIML_STORE", "MIMAMSA_MIML_PIN_FILE_MISSING"])
def test_s8_refuses_to_sign_without_a_verified_index(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch, unset):
    out = copy_build(built["out"], tmp_path / "out")
    if unset == "MIMAMSA_MIML_STORE":
        monkeypatch.delenv("MIMAMSA_MIML_STORE")
    else:
        monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "no-pin.json"))
    root = out / load_spec()["output_dir"]
    shutil.rmtree(root / "S8")
    with pytest.raises(BuildRefused) as e:
        _build(out, mirror, dev_key, accel_tool, from_stage="S8")
    assert e.value.code == "BUILD_MIML_GATE_UNVERIFIED" and e.value.stage == "S8"
    assert not (root / "S8" / "bundle").exists()
    rec = json.loads((root / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert rec["outcome"] == "REFUSED" and rec["refusal"]["code"] == "BUILD_MIML_GATE_UNVERIFIED"


def test_empty_index_refuses_signing(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch, miml_synthetic_store):
    store = tmp_path / "store"
    shutil.copytree(miml_synthetic_store["root"], store)
    (store / "disclosure_index.json").write_text(json.dumps({"format": "miml-disclosure-index-1", "n": 9, "key_hex": "",
                                                            "stats": {}, "public_sets": [], "grams_by_region": {}}), encoding="utf-8")
    monkeypatch.setenv("MIMAMSA_MIML_STORE", str(store))
    out = copy_build(built["out"], tmp_path / "out")
    with pytest.raises(BuildRefused) as e:
        _build(out, mirror, dev_key, accel_tool, from_stage="S8")
    assert e.value.code == "BUILD_MIML_GATE_UNVERIFIED"


def _plant(tree: Path, kind: str, text: str) -> None:
    if kind == "jsonl":
        (tree / "data" / "canary.jsonl").write_text(json.dumps({"text": text}) + "\n", encoding="utf-8")
    elif kind == "zip":
        with zipfile.ZipFile(tree / "canary.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("x/notes.md", text)
    elif kind == "sqlite":
        con = sqlite3.connect(tree / "canary.sqlite")
        con.execute("CREATE TABLE t (body TEXT)")
        con.execute("INSERT INTO t VALUES (?)", (text,))
        con.commit()
        con.close()


@pytest.mark.parametrize("kind", ["jsonl", "zip", "sqlite"])
@pytest.mark.parametrize("length,code", [(50, "MIML_GATE_FAILED"), (14, "MIML_GATE_FAILED")])
def test_gate_fails_on_planted_canary(built, tmp_path, miml_synthetic_store, kind, length, code):
    """Gate unit over a copy of the signed release tree: a 50-word canary trips both detectors; a 14-word canary is
    under the 40-word index gate but still trips the 12-word residue (owner: the 40-word gate is no substitute)."""
    tree = tmp_path / "release"
    shutil.copytree(built["root"] / "S7" / "release", tree)
    assert stages.miml_disclosure_gate(load_spec(), tree)["gate"] == "PASS"
    _plant(tree, kind, " ".join(miml_synthetic_store["words"][100:100 + length]))
    with pytest.raises(BuildRefused) as e:
        stages.miml_disclosure_gate(load_spec(), tree)
    assert e.value.code == "BUILD_" + code
    checks = {d["code"] for d in e.value.details}
    assert "MANUAL_SHINGLE" in checks
    assert ("MANUAL_PASSAGE_9GRAM" in checks) == (length >= 40)
    blob = json.dumps(e.value.as_dict())
    assert miml_synthetic_store["words"][105] not in blob        # no words in refusals or records


def test_pin_override_refused_for_non_development_release(tmp_path, miml_synthetic_store):
    spec = load_spec()
    spec["release"]["signing_mode"] = "PRODUCTION"
    assert os.environ.get("MIMAMSA_MIML_PIN")
    with pytest.raises(BuildRefused) as e:
        stages.miml_disclosure_gate(spec, tmp_path)
    assert e.value.code == "BUILD_MIML_PIN_OVERRIDE"
