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


# V3 successor (owner directive 2026-12-14, item 2): the MIML pin override is now contained at kbuild like the tool and
# module overrides: refused for a non-DEVELOPMENT release and, whatever the signing mode, for any build whose corpus
# source is not the CP-1 fixture mirror. The only other acceptance is the in-process TEST_SEAM naming the same pin
# file (synthetic real-layout tests). Before (773a689f .. 67f0d147) a real-source DEVELOPMENT build accepted it and only
# recorded it (pin_source); containment then rested on the drivers alone.

def _pin(monkeypatch, tmp_path):
    p = tmp_path / "synthetic.pin.json"
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(p))
    return p


def test_pin_override_on_a_real_pinned_development_build_is_refused(no_seam, monkeypatch, tmp_path):
    _pin(monkeypatch, tmp_path)
    for fixture in (None, False):                                 # spec-only classification and an explicit one
        with pytest.raises(BuildRefused) as e:
            miml.pin_override_refusal(spec(REAL_SPEC), "S0", fixture)
        assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE and e.value.stage == "S0"
        assert e.value.details == [{"code": miml.PIN_OVERRIDE_REAL_SOURCE, "override": "MIMAMSA_MIML_PIN"}]
        assert str(tmp_path) not in e.value.message                # no path in the refusal


def test_pin_override_on_a_real_pinned_non_development_build_is_refused(no_seam, monkeypatch, tmp_path):
    s = spec(REAL_SPEC)
    s["release"]["signing_mode"] = "RELEASE"
    _pin(monkeypatch, tmp_path)
    with pytest.raises(BuildRefused) as e:
        miml.pin_override_refusal(s, "S0")
    assert e.value.code == "BUILD_MIML_PIN_OVERRIDE"


def test_a_fixture_spec_classified_real_by_its_stage_refuses_the_pin_override(no_seam, monkeypatch, tmp_path):
    """A fixture spec built with a content-addressed HF cache (or a loaded plan) is a real source: S0/S2/S4/S8 pass
    their own classification, which wins over the spec."""
    _pin(monkeypatch, tmp_path)
    with pytest.raises(BuildRefused) as e:
        miml.pin_override_refusal(spec(FIXTURE_SPEC), "S8", False)
    assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE and e.value.stage == "S8"


def test_only_the_in_process_seam_naming_the_same_pin_admits_it_for_a_real_source(no_seam, monkeypatch, tmp_path):
    p = _pin(monkeypatch, tmp_path)
    monkeypatch.setattr(miml, "TEST_SEAM", {"MIMAMSA_MIML_PIN": str(tmp_path / "another.pin.json")})
    with pytest.raises(BuildRefused) as e:
        miml.pin_override_refusal(spec(REAL_SPEC), "S0")
    assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE
    monkeypatch.setattr(miml, "TEST_SEAM", {"MIMAMSA_MIML_RECONCILE_TOOL": "stub.py"})   # a seam for another override
    with pytest.raises(BuildRefused):
        miml.pin_override_refusal(spec(REAL_SPEC), "S0")
    monkeypatch.setattr(miml, "TEST_SEAM", {"MIMAMSA_MIML_PIN": str(p)})
    miml.pin_override_refusal(spec(REAL_SPEC), "S0")             # in-process synthetic real-layout test only
    s = spec(REAL_SPEC)
    s["release"]["signing_mode"] = "RELEASE"
    with pytest.raises(BuildRefused) as e:                        # never for a non-development release
        miml.pin_override_refusal(s, "S0")
    assert e.value.code == "BUILD_MIML_PIN_OVERRIDE"


def test_every_pin_consumer_refuses_before_reading_the_store_or_running_a_tool(no_seam, monkeypatch, tmp_path):
    """S0 (authenticated index), S2/S8 (reconcile: the tool child reads the pin from the environment) and S4/S8 (the
    disclosure gate) all refuse a real-source pin override first; no store, cache or tree is touched."""
    from mimamsa_kbuild import stages
    _pin(monkeypatch, tmp_path)
    monkeypatch.setenv("MIMAMSA_MIML_STORE", str(tmp_path / "absent-store"))
    for k in ("MIMAMSA_MIML_RECONCILE_TOOL", "MIMAMSA_MIML_ELIGIBILITY_MODULE"):   # their own refusals come first (tested above)
        monkeypatch.delenv(k, raising=False)
    real = spec(REAL_SPEC)
    with pytest.raises(BuildRefused) as e:
        miml.authenticated_index(real, "S0")
    assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE
    binding = {"corpus_source": "REAL_PINNED", "corpus_revision": "0" * 40}
    with pytest.raises(BuildRefused) as e:
        miml.s2_reconcile(real, binding, tmp_path / "absent-cache", tmp_path / "absent-work", "S2", hf_cache=tmp_path / "absent-cache")
    assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE and e.value.stage == "S2"
    for sid in ("S4", "S8"):
        with pytest.raises(BuildRefused) as e:
            stages.miml_disclosure_gate(real, tmp_path / "absent-tree", sid)
        assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE and e.value.stage == sid
    with pytest.raises(BuildRefused) as e:                        # a fixture spec the stage classified as real
        stages.miml_disclosure_gate(spec(FIXTURE_SPEC), tmp_path / "absent-tree", "S8", fixture=False)
    assert e.value.code == miml.PIN_OVERRIDE_REAL_SOURCE
    assert not any((tmp_path / n).exists() for n in ("absent-store", "absent-cache", "absent-work", "absent-tree"))


@pytest.mark.parametrize("env_name", ["MIMAMSA_MIML_RECONCILE_TOOL", "MIMAMSA_MIML_ELIGIBILITY_MODULE"])
def test_stub_overrides_are_refused_for_a_real_pinned_build(no_seam, monkeypatch, env_name):
    monkeypatch.setenv(env_name, str(KBUILD / "tests" / "miml_reconcile_stub.py"))
    with pytest.raises(BuildRefused) as e:
        miml._override(spec(REAL_SPEC), env_name, "BUILD_MIML_DEV_CODE", False, "S2")
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE


def test_overrides_remain_available_to_a_fixture_mirror_build(no_seam, monkeypatch, tmp_path):
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "synthetic.pin.json"))
    miml.pin_override_refusal(spec(FIXTURE_SPEC), "S0")          # no refusal
    miml.pin_override_refusal(spec(FIXTURE_SPEC), "S0", True)    # nor with the stage's own fixture classification
    monkeypatch.setenv("MIMAMSA_MIML_RECONCILE_TOOL", "stub.py")
    assert miml._override(spec(FIXTURE_SPEC), "MIMAMSA_MIML_RECONCILE_TOOL", "X", True, "S2") == ("stub.py", miml.TEST_OVERRIDE)


def test_a_non_development_release_refuses_the_pin_override_even_for_a_fixture(no_seam, monkeypatch, tmp_path):
    s = spec(FIXTURE_SPEC)
    s["release"]["signing_mode"] = "RELEASE"
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "synthetic.pin.json"))
    with pytest.raises(BuildRefused) as e:
        miml.pin_override_refusal(s, "S0")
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
