"""Contract 2.2: the quotation register, research profile and provision-meaning vectors as signed release components."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from mimamsa_contract.c16 import components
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


# ------------------------------------------------------------------ provision-meaning vectors on site
MEANING = components.MEANING
CONTRACTS = {p.stem: json.loads(p.read_text("utf-8")) for d in ("v2_1", "v2_2") for p in (FIX / d / "component_contracts").glob("*.json")}
ALL = {k: "VERIFIED" for k in components.ACCELERATOR_KINDS}


def outcome(results, ships=True, mode="development", **kw):
    return components.activation_outcome(results, CONTRACTS, mode=mode, ships_meaning=ships, **kw)


def test_the_meaning_contract_is_valid_and_belongs_to_2_2():
    c = CONTRACTS[MEANING]
    assert components.contract_issues(c) == []
    assert components.contract_issues(dict(c, contract="mimamsa-corpus-contract/2.1"))
    assert components.contract_issues(dict(c, on_failure="REBUILD_LOCALLY_CHEAP"))
    assert components.contract_issues(dict(c, checks=[x for x in c["checks"] if x["check_id"] != "VECTOR_SPOT_REEMBED"]))


def test_a_release_without_the_pack_is_judged_as_before():
    assert outcome(ALL, ships=False) == components.activation_outcome(ALL, CONTRACTS, mode="development")
    assert outcome(ALL, ships=False)["result"] == "ACTIVE_FULL"
    assert outcome(dict(ALL, **{MEANING: "VERIFIED"}), ships=False)["refusal"] == "INVALID_INPUT"


def test_a_shipped_pack_counts():
    assert outcome(dict(ALL, **{MEANING: "VERIFIED"}))["result"] == "ACTIVE_FULL"
    for state in ({MEANING: "FAILED"}, {MEANING: "MISSING"}, {}):   # an unreported result is a missing one, never a silent pass
        o = outcome(dict(ALL, **state))
        assert (o["result"], o["service_level"], o["site_embedding"]) == ("ACTIVE_DEGRADED", "DEGRADED_LEXICAL_ONLY", "NEVER")
        assert o["components"][MEANING]["state"] == "NOT_USED" and any("by words only" in r for r in o["reasons"])


def test_the_pack_is_never_rebuilt_on_site_and_production_stays_closed_while_uncalibrated():
    assert outcome(dict(ALL, **{MEANING: "FAILED"}), rebuilds={MEANING: {}})["refusal"] == "INVALID_INPUT"
    o = outcome(dict(ALL, **{MEANING: "VERIFIED"}), mode="production")
    assert o["refusal"] == "UNCALIBRATED_IN_PRODUCTION" and MEANING in o["uncalibrated_in_use"]
