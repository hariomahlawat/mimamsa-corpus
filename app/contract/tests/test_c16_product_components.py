"""Contract 2.2: the quotation register, research profile and provision-meaning vectors as signed release components."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from mimamsa_contract.c16.rules import record_issues
from mimamsa_contract.c16.schemas import registry, schema

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "c16"
V22 = FIX / "v2_2"
NEGATIVES = json.loads((V22 / "NEGATIVES.json").read_text("utf-8"))


def codes(path):
    return {i.code for i in record_issues(json.loads(path.read_text("utf-8")))}


def test_fixtures_match_their_builder():
    r = subprocess.run([sys.executable, "-I", str(FIX / "build_fixtures_2_2.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("name", ["release_with_product", "release_without_product"])
def test_a_release_is_valid_with_or_without_the_product(name):
    assert codes(V22 / "positive" / f"{name}.json") == set()


@pytest.mark.parametrize("name", sorted(NEGATIVES))
def test_each_fault_is_refused_for_its_own_reason_only(name):
    assert codes(V22 / "negative" / f"{name}.json") == set(NEGATIVES[name])


def test_an_earlier_verifier_refuses_the_new_kinds():
    # the 2.1 component list was closed: a site that has not been updated refuses such a release instead of ignoring the parts it does not know
    old = copy.deepcopy(schema("KNOWLEDGE_RELEASE_MANIFEST_SCHEMA.json"))
    old["$defs"]["component_kind"]["enum"] = old["$defs"]["component_kind"]["enum"][:13]
    old["$id"] = old["$id"].replace("KNOWLEDGE_RELEASE_MANIFEST_SCHEMA", "KNOWLEDGE_RELEASE_MANIFEST_SCHEMA_2_1")
    check = lambda name: list(Draft202012Validator(old, registry=registry()).iter_errors(json.loads((V22 / "positive" / name).read_text("utf-8"))))
    assert "RULE_PACK" == old["$defs"]["component_kind"]["enum"][-1]
    assert any("QUOTATION_REGISTER" in e.message for e in check("release_with_product.json"))


def test_earlier_releases_are_unaffected():
    for f in ("knowledge_release_full", "knowledge_release_delta", "knowledge_release_degraded_lexical_only", "intelligence_release_model_change"):
        assert codes(FIX / "positive" / f"{f}.json") == set()
