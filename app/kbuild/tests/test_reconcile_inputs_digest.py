"""Corrective package 4.2 (V3 successor, 2026-12-14): revision identities of a real-source reconcile PASS.

The rejected proposal (d45d804f) recorded corpus_inputs_sha256 and compared S2 with S8, but accepted a missing or
malformed value on both sides (reviewer digest_consumer_probe: missing / malformed / well-formed all PASS). Now every
real-source PASS must carry a 64-hex corpus_tree_sha256 and corpus_inputs_sha256 and a count; absent and malformed refuse
with different codes; the S2 record is checked before any S2/S8 comparison, so two absent or identically malformed
values can never pass; register, inventory and tool are bound separately. Synthetic values only."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from mimamsa_kbuild import miml_integration as miml
from mimamsa_kbuild.errors import BuildRefused

H = lambda c: c * 64   # noqa: E731
BINDING = {"corpus_source": "REAL_PINNED", "corpus_revision": "1" * 40, "corpus_repo": "fixture/digest",
           "binding_sha256": H("b"), "provenance_register_revisions": {"synthetic_register": "2" * 40},
           "comparison_index": {"disclosure_index": {"manifest_sha256": H("c"), "public_inventory_sha256": H("e")},
                                "fingerprints": {"manifest_sha256": H("d"), "public_inventory_sha256": H("e")},
                                "pin_file_sha256": H("f")}}
REPORT = {"record_kind": miml.RECONCILE_KIND, "result": "PASS", "corpus_revision": "1" * 40, "repo_id": "fixture/digest",
          "inventory_source": "PINNED_INDEX_MANIFESTS", "tool_sha256": {"miml_public_reconcile.py": H("0")},
          "provenance_register_revisions": {"synthetic_register": "2" * 40},
          "index_pins": {"disclosure_index": H("c"), "fingerprints": H("d"), "pin_file_sha256": H("f")},
          "public_inventory_sha256": H("e"), "fail_codes": [],
          "missing": [], "stale": [], "obsolete": {"withdrawn": []}, "restricted_in_inventory": [], "unresolved": {},
          "ineligible": {}, "restricted": [],
          "counts": {"missing": 0, "stale": 0, "obsolete": {"withdrawn": 0}, "restricted_in_inventory": 0,
                     "unresolved": {}, "ineligible": {}},
          "corpus_tree_sha256": H("7"), "corpus_inputs_sha256": H("8"), "corpus_inputs_count": 3,
          "corpus_listing_sha256": H("6"), "corpus_dependency_sha256": H("5")}


def codes(rep, binding=BINDING):
    return sorted({i["code"] for i in miml.reconcile_issues(rep, 0, binding)})


def test_a_well_formed_real_source_pass_is_accepted():
    assert codes(REPORT) == []


@pytest.mark.parametrize("field", ["corpus_tree_sha256", "corpus_inputs_sha256", "corpus_inputs_count"])
def test_absent_and_malformed_identities_refuse_with_distinct_codes(field):
    absent = {k: v for k, v in REPORT.items() if k != field}
    assert codes(absent) == ["RECONCILE_DIGEST_ABSENT"]
    assert codes(dict(REPORT, **{field: None})) == ["RECONCILE_DIGEST_ABSENT"]
    malformed = ("not-a-sha256", H("G"), H("a")[:63], 7, -1, True, "")   # "" is present, so malformed, not absent
    for bad in (malformed if field != "corpus_inputs_count" else (-1, "3", True, 1.5)):
        assert codes(dict(REPORT, **{field: bad})) == ["RECONCILE_DIGEST_MALFORMED"], bad


def test_a_fixture_mirror_pass_is_not_required_to_carry_cache_identities():
    fixture = dict(BINDING, corpus_source="FIXTURE_MIRROR")
    assert codes({k: v for k, v in REPORT.items() if not k.startswith("corpus_inputs") and k != "corpus_tree_sha256"},
                 fixture) == []


def test_anything_not_a_fixture_is_treated_as_real():
    for source in ("REAL_PINNED", None, "UNKNOWN"):
        assert codes({k: v for k, v in REPORT.items() if k != "corpus_inputs_sha256"},
                     dict(BINDING, corpus_source=source)) == ["RECONCILE_DIGEST_ABSENT"]


def test_register_and_inventory_bindings_are_checked_separately():
    assert codes(dict(REPORT, provenance_register_revisions={"synthetic_register": "3" * 40})) == ["RECONCILE_PROVENANCE_REGISTERS"]
    assert codes(dict(REPORT, public_inventory_sha256=H("9"))) == ["RECONCILE_INDEX_MISMATCH"]


# ------------------------------------------------------------------ S2 and the fresh S8 reconcile
def _boundary(monkeypatch, reports: list[dict]):
    """Replace only the tool run: each call returns the next synthetic report, as written by the tool."""
    seq = iter(reports)

    def run(spec, binding, cache, out, sid, fixture):
        rep = next(seq)
        raw = json.dumps(rep, sort_keys=True).encode()
        out.write_bytes(raw)
        return rep, raw, {"path": miml.RECONCILE_TOOL_REL, "source": "COMMITTED", "exit_code": 0, "sha256": H("0")}
    monkeypatch.setattr(miml, "run_reconcile", run)


def _s2_s8(tmp_path, monkeypatch, s2_rep, s8_rep):
    _boundary(monkeypatch, [s2_rep, s8_rep])
    spec = {"inputs": {"hf": []}}
    s2 = miml.s2_reconcile(spec, BINDING, None, tmp_path, s1_listing_sha256=H("6"), s1_dependency_sha256=H("5"))
    return s2, miml.signing_reconcile(spec, BINDING, s2, s2["report_sha256"], None, tmp_path, s1_listing_sha256=H("6"),
                                      s1_dependency_sha256=H("5"))


def test_fresh_s2_s8_equality_holds_for_identical_well_formed_identities(tmp_path, monkeypatch):
    s2, s8 = _s2_s8(tmp_path, monkeypatch, REPORT, REPORT)
    for k in ("corpus_tree_sha256", "corpus_inputs_sha256", "corpus_inputs_count", "provenance_register_revisions",
              "public_inventory_sha256", "tool", "tool_sha256"):
        assert s2[k] == s8[k] == ({"path": miml.RECONCILE_TOOL_REL, "source": "COMMITTED", "exit_code": 0, "sha256": H("0")}
                                  if k == "tool" else REPORT[k])


@pytest.mark.parametrize("value", [None, "not-a-sha256"])
def test_two_absent_or_identically_malformed_values_never_pass(tmp_path, monkeypatch, value):
    rep = dict(REPORT, corpus_inputs_sha256=value) if value else {k: v for k, v in REPORT.items() if k != "corpus_inputs_sha256"}
    with pytest.raises(BuildRefused) as e:
        _s2_s8(tmp_path, monkeypatch, rep, deepcopy(rep))
    assert e.value.code == miml.NOT_RECONCILED and e.value.stage == "S2"


def test_s8_with_a_different_inputs_digest_is_not_fresh(tmp_path, monkeypatch):
    with pytest.raises(BuildRefused) as e:
        _s2_s8(tmp_path, monkeypatch, REPORT, dict(REPORT, corpus_inputs_sha256=H("9")))
    assert e.value.code == miml.RECONCILE_NOT_FRESH


def test_a_retained_s2_record_without_identities_is_never_compared(tmp_path, monkeypatch):
    """A resumed signing run reusing an S2 record written before 4.2 (no identities) refuses before reconciling."""
    _boundary(monkeypatch, [REPORT])
    old = {"record_kind": "kbuild_miml_reconcile", "result": "PASS", "binding_sha256": BINDING["binding_sha256"],
           "corpus_revision": BINDING["corpus_revision"], "corpus_repo": BINDING["corpus_repo"], "report_sha256": H("5"),
           "corpus_tree_sha256": H("7")}
    with pytest.raises(BuildRefused) as e:
        miml.signing_reconcile({"inputs": {"hf": []}}, BINDING, old, H("5"), None, tmp_path)
    assert e.value.code == miml.RECONCILE_NOT_FRESH
    assert {"RECONCILE_DIGEST_ABSENT"} <= {d["code"] for d in e.value.details}
    assert not (Path(tmp_path) / ".signing-reconcile").exists()


# ---- residual corrective (independent review 2026-12-14, b83b8973): producer and consumer agree on malformed identities
def _real_tool():
    import importlib
    import sys
    tools = Path(__file__).resolve().parents[3] / "tools" / "legal_audit"
    sys.path.insert(0, str(tools))
    return importlib.import_module("miml_public_reconcile")


def _cache_with(tmp_path, meta_entry):
    rev = "3" * 40
    tree = {"data/text/syn-doc.txt": {"size": 4, "blob_id": "a" * 40, "lfs_sha256": None}}
    if meta_entry is not _ABSENT:
        tree["data/meta/syn-doc.json"] = meta_entry
    tp = tmp_path / "cache" / "trees" / "fixture--digest" / f"{rev}.json"
    tp.parent.mkdir(parents=True)
    tp.write_text(json.dumps(tree), encoding="utf-8")
    return rev, tmp_path / "cache"


_ABSENT = object()


@pytest.mark.parametrize("bad", ["not-an-object", [], {"size": 4}, {"size": 4, "blob_id": "Z" * 40}])
def test_producer_refuses_a_malformed_identity_and_the_consumer_refuses_its_report(tmp_path, bad):
    R = _real_tool()
    rev, cache = _cache_with(tmp_path, bad)
    rep = R.reconcile(revision=rev, repo=Path(R.__file__).resolve().parents[2], cache=cache, extra=[], store_root=None,
                      repo_id="fixture/digest")
    assert (rep["result"], rep["code"]) == ("UNVERIFIED", "CORPUS_TREE_MALFORMED")
    assert "corpus_inputs_sha256" not in rep
    binding = dict(BINDING, corpus_revision=rev)
    assert codes(rep, binding), "the consumer must refuse a producer report that carries no verified identity"


def test_producer_projects_a_genuine_absence_and_continues(tmp_path):
    R = _real_tool()
    rev, cache = _cache_with(tmp_path, _ABSENT)
    rep = R.reconcile(revision=rev, repo=Path(R.__file__).resolve().parents[2], cache=cache, extra=[], store_root=None,
                      repo_id="fixture/digest")
    assert rep.get("code") != "CORPUS_TREE_MALFORMED"
    assert len(rep["corpus_inputs_sha256"]) == 64 and rep["corpus_inputs_count"] == 2   # text + absent meta
