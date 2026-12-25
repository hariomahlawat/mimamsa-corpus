"""R1.1 offline distribution of search by meaning (app/b1/build/r1_package.py): the bge-m3 model is copied only when every
pinned file matches app/b1/hybrid/manifests/bge-m3.json, the provision vector file only when it matches the SHA-256 given,
and never vectors without the model."""
from __future__ import annotations

import hashlib
import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from mimamsa_kbuild import REPO

sys.path.insert(0, str(REPO / "app" / "b1" / "build"))
import r1_package  # noqa: E402


def _args(**kw) -> Namespace:
    base = dict(meaning_model=None, meaning_license=None, meaning_vectors=None, meaning_vectors_sha256=None, meaning_generation=None)
    base.update(kw)
    return Namespace(**base)


def _fake_model(tmp: Path, monkeypatch) -> Path:
    """A model folder and a pin over it (the real pin names 570 MB of files, so the test pins small stand-ins)."""
    model = tmp / "bge"
    files = {"onnx/model_int8.onnx": b"onnx", "sentencepiece.bpe.model": b"spm", "tokenizer.json": b"{}", "config.json": b"{}"}
    for rel, b in files.items():
        (model / rel).parent.mkdir(parents=True, exist_ok=True)
        (model / rel).write_bytes(b)
    pin = tmp / "bge-m3.json"
    pin.write_text(json.dumps({"repo": "Xenova/bge-m3", "revision": "r", "license": "mit",
                               "files": {rel: {"sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)} for rel, b in files.items()}}))
    monkeypatch.setattr(r1_package, "MEANING_PIN", pin)
    return model


def test_no_meaning_inputs_is_allowed():
    assert r1_package.meaning_inputs(_args()) is None


def test_meaning_inputs_come_together(tmp_path):
    with pytest.raises(SystemExit, match="given together"):
        r1_package.meaning_inputs(_args(meaning_model=str(tmp_path)))


def test_the_model_may_come_without_vectors_but_never_the_other_way_round(tmp_path, monkeypatch):
    """Contract 2.2: each knowledge release carries its own vectors, so the package has the model alone."""
    model = _fake_model(tmp_path, monkeypatch)
    lic = tmp_path / "LICENSE"; lic.write_text("MIT")
    ok = r1_package.meaning_inputs(_args(meaning_model=str(model), meaning_license=str(lic)))
    assert ok is not None and ok[0] == model.resolve() and ok[2] is None
    for kw in ({"meaning_vectors": "x"}, {"meaning_vectors": "x", "meaning_vectors_sha256": "0" * 64}, {"meaning_model": str(model), "meaning_license": str(lic), "meaning_vectors": "x"}):
        with pytest.raises(SystemExit, match="given together"):
            r1_package.meaning_inputs(_args(**kw))


def test_model_vectors_and_license_are_checked(tmp_path, monkeypatch):
    model = _fake_model(tmp_path, monkeypatch)
    lic = tmp_path / "LICENSE"; lic.write_text("MIT")
    vec = tmp_path / "meaning-r16.mvs"; vec.write_bytes(b"vectors")
    good = hashlib.sha256(b"vectors").hexdigest()
    ok = r1_package.meaning_inputs(_args(meaning_model=str(model), meaning_license=str(lic), meaning_vectors=str(vec), meaning_vectors_sha256=good.upper()))
    assert ok is not None and ok[2] == vec.resolve()
    with pytest.raises(SystemExit, match="does not match --meaning-vectors-sha256"):
        r1_package.meaning_inputs(_args(meaning_model=str(model), meaning_license=str(lic), meaning_vectors=str(vec), meaning_vectors_sha256="0" * 64))
    (model / "tokenizer.json").write_bytes(b"changed")
    with pytest.raises(SystemExit, match="tokenizer.json is missing or does not match"):
        r1_package.meaning_inputs(_args(meaning_model=str(model), meaning_license=str(lic), meaning_vectors=str(vec), meaning_vectors_sha256=good))


def test_the_committed_pin_matches_what_the_app_pins():
    pin = json.loads(r1_package.MEANING_PIN.read_text(encoding="utf-8"))
    assert pin["files"]["onnx/model_int8.onnx"]["sha256"] == "a206e10e995aa2a833924bcd725ba5dd6c3425cd34bac3cf2b5677cd2a1c51d6"
    assert pin["files"]["sentencepiece.bpe.model"]["sha256"] == "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865"
