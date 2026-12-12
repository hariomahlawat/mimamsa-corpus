"""Containment of the FIXTURE-ONLY MIML arrangement (app/b1/build/fixture_miml.py): the synthetic store's pin override
and the development-only reconcile/eligibility stubs must never be usable by a build with a real pinned corpus source,
even though real Stage 1 builds are DEVELOPMENT-signed. Adverse cases only; no build is run."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from mimamsa_kbuild import miml_integration as miml
from mimamsa_kbuild.errors import BuildRefused

KBUILD = Path(__file__).resolve().parents[1]
REPO = KBUILD.parents[1]
REAL_SPEC = KBUILD / "specs" / "mkr2e-0be2b74d.spec.json"     # the signed candidate's real pinned spec (DEVELOPMENT)
FIXTURE_SPEC = KBUILD / "specs" / "cp1-fixture.spec.json"
sys.path.insert(0, str(REPO / "app" / "b1" / "build"))
import fixture_miml  # noqa: E402


def spec(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture
def no_seam(monkeypatch):
    """Operator conditions: the in-process test seam (set session-wide by conftest) is absent."""
    monkeypatch.setattr(miml, "TEST_SEAM", None)


def test_the_real_candidate_spec_is_development_signed_so_signing_mode_alone_cannot_contain_overrides():
    assert spec(REAL_SPEC)["release"]["signing_mode"] == "DEVELOPMENT"


def test_pin_override_is_refused_for_a_real_pinned_build(no_seam, monkeypatch, tmp_path):
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "synthetic.pin.json"))
    with pytest.raises(BuildRefused) as e:
        miml.pin_override_refusal(spec(REAL_SPEC), "S0", fixture=False)
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE


def test_s0_bind_refuses_the_pin_override_for_a_real_pinned_build_before_reading_any_store(no_seam, monkeypatch, tmp_path):
    s = spec(REAL_SPEC)
    plan = json.loads((KBUILD / "specs" / "mkr2e-0be2b74d.fetch.json").read_text(encoding="utf-8"))
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "synthetic.pin.json"))
    monkeypatch.setenv("MIMAMSA_MIML_STORE", str(tmp_path / "synthetic-store"))
    with pytest.raises(BuildRefused) as e:
        miml.s0_bind(s, plan, hf_cache=tmp_path / "cache")
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE


@pytest.mark.parametrize("env_name", ["MIMAMSA_MIML_RECONCILE_TOOL", "MIMAMSA_MIML_ELIGIBILITY_MODULE"])
def test_stub_overrides_are_refused_for_a_real_pinned_build(no_seam, monkeypatch, env_name):
    monkeypatch.setenv(env_name, str(KBUILD / "tests" / "miml_reconcile_stub.py"))
    with pytest.raises(BuildRefused) as e:
        miml._override(spec(REAL_SPEC), env_name, "BUILD_MIML_DEV_CODE", False, "S2")
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE


def test_overrides_remain_available_to_a_fixture_mirror_build(no_seam, monkeypatch, tmp_path):
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "synthetic.pin.json"))
    miml.pin_override_refusal(spec(FIXTURE_SPEC), "S0", fixture=True)          # no refusal
    monkeypatch.setenv("MIMAMSA_MIML_RECONCILE_TOOL", "stub.py")
    assert miml._override(spec(FIXTURE_SPEC), "MIMAMSA_MIML_RECONCILE_TOOL", "X", True, "S2") == ("stub.py", miml.TEST_OVERRIDE)


def test_a_non_development_release_refuses_the_pin_override_even_for_a_fixture(no_seam, monkeypatch, tmp_path):
    s = spec(FIXTURE_SPEC)
    s["release"]["signing_mode"] = "RELEASE"
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "synthetic.pin.json"))
    with pytest.raises(BuildRefused) as e:
        miml.pin_override_refusal(s, "S0", fixture=True)
    assert e.value.code == "BUILD_MIML_PIN_OVERRIDE"


# ------------------------------------------------------------------ the driver-side helper

def test_fixture_arrangement_refuses_when_an_override_is_already_set(monkeypatch, tmp_path):
    monkeypatch.setenv("MIMAMSA_MIML_RECONCILE_TOOL", "something-else.py")
    with pytest.raises(fixture_miml.FixtureMimlRefused):
        with fixture_miml.fixture_miml(tmp_path):
            pass


def test_fixture_arrangement_is_labelled_and_restores_the_environment(monkeypatch, tmp_path):
    for k in fixture_miml.KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("MIMAMSA_MIML_STORE", "C:/real/store/marker")
    with fixture_miml.fixture_miml(tmp_path) as rec:
        assert rec["miml_arrangement"].startswith("FIXTURE:")
        assert os.environ["MIMAMSA_MIML_STORE"] != "C:/real/store/marker"
        assert Path(os.environ["MIMAMSA_MIML_STORE"]).resolve().is_relative_to(tmp_path.resolve())
        assert os.environ["MIMAMSA_MIML_RECONCILE_TOOL"].endswith("miml_reconcile_stub.py")
    assert os.environ["MIMAMSA_MIML_STORE"] == "C:/real/store/marker"
    assert not any(os.environ.get(k) for k in fixture_miml.OVERRIDES)


def test_real_release_driver_guard_refuses_any_fixture_override(monkeypatch):
    monkeypatch.setenv("MIMAMSA_MIML_PIN", "synthetic.pin.json")
    with pytest.raises(fixture_miml.FixtureMimlRefused):
        fixture_miml.refuse_fixture_overrides("real-sample")
