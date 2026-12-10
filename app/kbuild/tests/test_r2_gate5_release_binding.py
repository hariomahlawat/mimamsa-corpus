"""R2 gate-5, Codex finding C4 (release binding).

* Every signing run performs a FRESH pinned reconciliation inside S8 (the S2 consumer, the S0 binding, the same cache),
  before anything is signed, whatever stages the invocation reused; it must equal the PASS S2 accepted, else
  BUILD_RECONCILE_NOT_FRESH (a FAIL / UNVERIFIED refuses BUILD_PUBLIC_INVENTORY_NOT_RECONCILED at S8).
* The S4 pre-check and the S8 gate record the identity of the gate implementation actually imported (sha256 of every
  tools/legal_audit module in the gate's import closure, from the imported __file__, plus GATE_VERSION); S8 (before
  and after the gate) and S9 refuse BUILD_GATE_IMPL_MISMATCH if they differ. SIGNING.json and BUILD_RECORD bind them.
* BUILD_MIML_OVERRIDE_REAL_SOURCE and the decided_without_text cross-list rule are unchanged and still refuse.

Synthetic store and stubs only (conftest); never Manual text, never the real store."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from conftest import copy_build, load_spec

from mimamsa_contract.c16 import canonical
from mimamsa_kbuild import miml_integration as miml, stages
from mimamsa_kbuild.cli import run_build
from mimamsa_kbuild.errors import BuildRefused


def _build(out, mirror, dev_key, accel, **kw):
    return run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel, apply_budget=False, **kw)


def _j(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _codes(details) -> list:
    return [d.get("code") for d in details or []]


# ------------------------------------------------------------------ positive: one implementation, bound and recorded
def test_signed_build_binds_one_gate_implementation(built):
    root = built["root"]
    s4 = _j(root / "S4" / miml.PRECHECK_FILE)["gate_implementation"]
    s8 = _j(root / "S8" / stages.MIML_GATE_REPORT)["gate_implementation"]
    assert s4 == s8 and s4["format"] == miml.GATE_IMPL_FORMAT
    paths = {m["path"] for m in s4["modules"]}
    assert {"tools/legal_audit/miml_release_gate.py", "tools/legal_audit/miml_surfaces.py"} <= paths
    # digests come from the files of the modules actually imported (sys.modules[...].__file__)
    gate = stages._import_gate()
    assert s4["gate_version"] == gate.GATE_VERSION
    for m in s4["modules"]:
        f = Path(sys.modules[m["module"]].__file__).resolve()
        assert f.relative_to(miml.REPO.resolve()).as_posix() == m["path"]
        assert hashlib.sha256(f.read_bytes()).hexdigest() == m["sha256"]
    want = hashlib.sha256(canonical.canonical_bytes([s4["gate_version"], [[m["module"], m["path"], m["sha256"]]
                                                                          for m in s4["modules"]]])).hexdigest()
    assert s4["implementation_sha256"] == want
    # the signing record binds both gate runs, the pre-checked tree, the gate report and the fresh reconcile
    sig = _j(root / "S8" / "SIGNING.json")["miml_release_binding"]
    s2 = _j(root / "S2" / miml.RECONCILE_RECORD)
    fresh = _j(root / "S8" / miml.SIGNING_RECONCILE_RECORD)
    assert sig["gate_implementation_sha256"] == sig["s4_precheck_gate_implementation_sha256"] == want
    assert sig["binding_sha256"] == _j(root / "S0" / miml.BINDING_FILE)["binding_sha256"]
    assert sig["precheck_tree_digest"] == _j(root / "S4" / miml.PRECHECK_FILE)["tree_digest"]
    assert sig["s8_gate_report_sha256"] == hashlib.sha256((root / "S8" / stages.MIML_GATE_REPORT).read_bytes()).hexdigest()
    assert sig["s2_reconcile_report_sha256"] == s2["report_sha256"] == fresh["report_sha256"] == sig["signing_reconcile_report_sha256"]
    assert fresh["record_kind"] == "kbuild_miml_signing_reconcile" and fresh["stage"] == "S8" and fresh["result"] == "PASS"
    assert hashlib.sha256((root / "S8" / miml.SIGNING_RECONCILE_FILE).read_bytes()).hexdigest() == fresh["report_sha256"]
    for n in (miml.SIGNING_RECONCILE_FILE, miml.SIGNING_RECONCILE_RECORD, "SIGNING.json"):
        assert not (root / "S8" / "bundle" / n).exists()                  # build records, never shipped
    rec = _j(root / "BUILD_RECORD.json")
    assert rec["miml"]["s8_gate_implementation"] == s8 and rec["miml"]["precheck"]["gate_implementation"] == s4
    assert rec["miml"]["signing_reconcile"]["report_sha256"] == s2["report_sha256"]


def test_resumed_signing_run_reconciles_fresh_and_reproduces(built, tmp_path, mirror, dev_key, accel_tool):
    """A resume that reuses S2 still reconciles in the signing run (S8), and the stage outputs are unchanged."""
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    before = (root / "S8" / miml.SIGNING_RECONCILE_RECORD).read_bytes()
    res = _build(out, mirror, dev_key, accel_tool, from_stage="S8")
    assert res["ran"] == ["S8", "S9"] and "S2" in res["reused"]
    assert (root / "S8" / miml.SIGNING_RECONCILE_RECORD).read_bytes() == before
    rec = _j(root / "BUILD_RECORD.json")
    assert rec["stages_ran_this_run"] == ["S8", "S9"] and rec["miml"]["signing_reconcile"]["stage"] == "S8"


# ------------------------------------------------------------------ adverse: stale reconcile
@pytest.mark.parametrize("fx,code", [
    ({"inventory": ["d-1"], "corpus": None}, miml.RECONCILE_NOT_FRESH),           # still PASS, but not S2's PASS
    ({"inventory": [], "corpus": "missing-doc"}, miml.NOT_RECONCILED),             # FAIL at signing time
])
def test_stale_reconcile_refuses_signing(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch, fx, code):
    rev = load_spec()["inputs"]["hf"][0]["revision"]
    fixture = {"inventory": fx["inventory"], "corpus": {rev: ["d-1"] if fx["corpus"] is None else ["d-1", "d-2"]}}
    p = tmp_path / "fx.json"
    p.write_text(json.dumps(fixture), encoding="utf-8")
    monkeypatch.setenv("MIMAMSA_TEST_RECONCILE_FIXTURE", str(p))   # the corpus/inventory changed after S2 accepted
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    with pytest.raises(BuildRefused) as e:
        _build(out, mirror, dev_key, accel_tool, from_stage="S8")
    assert e.value.code == code and e.value.stage == "S8"
    assert not (root / "S8.partial" / "bundle").exists() and not (root / "S8.partial" / "SIGNING.json").exists()   # nothing signed
    rec = _j(root / "BUILD_RECORD.json")
    assert rec["outcome"] == "REFUSED" and rec["refusal"]["code"] == code


def test_s2_record_not_bound_to_s0_is_not_fresh(built, tmp_path):
    root = built["root"]
    binding = _j(root / "S0" / miml.BINDING_FILE)
    s2 = _j(root / "S2" / miml.RECONCILE_RECORD)
    sha = s2["report_sha256"]
    assert miml.s2_record_issues(binding, s2, sha) == []
    assert _codes(miml.s2_record_issues(dict(binding, binding_sha256="0" * 64), s2, sha)) == ["RECONCILE_S2_BINDING"]
    assert _codes(miml.s2_record_issues(dict(binding, corpus_revision="f" * 40), s2, sha)) == ["RECONCILE_S2_BINDING"]
    assert _codes(miml.s2_record_issues(binding, s2, "1" * 64)) == ["RECONCILE_S2_REPORT"]
    assert _codes(miml.s2_record_issues(binding, dict(s2, result="FAIL"), sha)) == ["RECONCILE_S2_RECORD"]
    with pytest.raises(BuildRefused) as e:
        miml.signing_reconcile(load_spec(), dict(binding, binding_sha256="0" * 64), s2, sha, None, tmp_path, "S8")
    assert e.value.code == miml.RECONCILE_NOT_FRESH and not any(tmp_path.iterdir())   # refused before any reconcile


# ------------------------------------------------------------------ adverse: gate implementation mismatch
def _altered(ident: dict) -> dict:
    mods = [dict(m) for m in ident["modules"]]
    mods[0]["sha256"] = "0" * 64
    return dict(ident, modules=mods, implementation_sha256="e" * 64)


def test_s8_refuses_a_gate_implementation_other_than_s4s(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch):
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    real = miml.gate_implementation
    monkeypatch.setattr(miml, "gate_implementation", lambda gate, sid="S8": _altered(real(gate, sid)))
    with pytest.raises(BuildRefused) as e:
        _build(out, mirror, dev_key, accel_tool, from_stage="S8")
    assert e.value.code == miml.GATE_IMPL_MISMATCH and e.value.stage == "S8"
    assert "GATE_IMPL_DIGEST" in _codes(e.value.details) and "GATE_IMPL_MODULE" in _codes(e.value.details)
    assert not (root / "S8.partial" / stages.MIML_GATE_REPORT).exists()   # refused before the gate ran


def test_s9_refuses_a_gate_implementation_other_than_s4s(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch):
    out = copy_build(built["out"], tmp_path / "out")
    real = stages._s4_gate_implementation
    monkeypatch.setattr(stages, "_s4_gate_implementation",
                        lambda ctx, sid: _altered(real(ctx, sid)) if sid == "S9" else real(ctx, sid))
    with pytest.raises(BuildRefused) as e:
        _build(out, mirror, dev_key, accel_tool, from_stage="S9")
    assert e.value.code == miml.GATE_IMPL_MISMATCH and e.value.stage == "S9"


def test_gate_impl_issues_rules(built):
    ident = _j(built["root"] / "S4" / miml.PRECHECK_FILE)["gate_implementation"]
    assert miml.gate_impl_issues(ident, json.loads(json.dumps(ident))) == []               # matched passes
    assert _codes(miml.gate_impl_issues(ident, None)) == ["GATE_IMPL_MISSING"]
    assert _codes(miml.gate_impl_issues(None, ident)) == ["GATE_IMPL_MISSING"]
    assert _codes(miml.gate_impl_issues(ident, dict(ident, format="x"))) == ["GATE_IMPL_MISSING"]
    issues = miml.gate_impl_issues(ident, dict(_altered(ident), gate_version="other"))
    assert _codes(issues) == ["GATE_IMPL_DIGEST", "GATE_IMPL_VERSION", "GATE_IMPL_MODULE"]


def test_precheck_without_an_implementation_identity_refuses(built):
    root = built["root"]
    rep = {k: v for k, v in _j(root / "S8" / stages.MIML_GATE_REPORT).items() if k != "gate_implementation"}
    with pytest.raises(BuildRefused) as e:
        miml.precheck(load_spec(), _j(root / "S0" / miml.BINDING_FILE), root / "S4" / "tree", lambda *a: rep, "S4")
    assert e.value.code == miml.GATE_IMPL_MISMATCH


def test_changed_gate_files_after_import_refuse(monkeypatch):
    gate = stages._import_gate()
    ident = miml.gate_implementation(gate, "S8")
    monkeypatch.setitem(miml._GATE_IMPL_FIRST, str(Path(gate.__file__).resolve()), _altered(ident))
    with pytest.raises(BuildRefused) as e:
        miml.gate_implementation(gate, "S8")
    assert e.value.code == miml.GATE_IMPL_MISMATCH


# ------------------------------------------------------------------ preserved controls
def test_override_real_source_still_refuses_including_at_signing(built, tmp_path, monkeypatch):
    monkeypatch.setattr(miml, "TEST_SEAM", None)
    monkeypatch.setenv(miml.RECONCILE_TOOL_ENV, str(miml.REPO / miml.RECONCILE_TOOL_REL))
    with pytest.raises(BuildRefused) as e:
        miml.reconcile_tool(load_spec(), "S2", fixture=False)
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE == "BUILD_MIML_OVERRIDE_REAL_SOURCE"
    root = built["root"]
    s2 = _j(root / "S2" / miml.RECONCILE_RECORD)
    with pytest.raises(BuildRefused) as e:   # the signing-run reconcile with an HF cache refuses the override too
        miml.signing_reconcile(load_spec(), _j(root / "S0" / miml.BINDING_FILE), s2, s2["report_sha256"], tmp_path,
                               tmp_path / "w", "S8", hf_cache=tmp_path)
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE and e.value.stage == "S8"


def test_decided_without_text_cross_list_rule_unchanged(built):
    binding = _j(built["root"] / "S0" / miml.BINDING_FILE)
    base = {"record_kind": miml.RECONCILE_KIND, "result": "PASS", "corpus_revision": binding["corpus_revision"],
            "repo_id": binding["corpus_repo"], "inventory_source": "PINNED_INDEX_MANIFESTS",
            "missing": [], "stale": [], "obsolete": {"withdrawn": []}, "restricted_in_inventory": [], "unresolved": {},
            "ineligible": {"r": ["d-1"]}, "restricted": [],
            "counts": {"missing": 0, "stale": 0, "obsolete": {"withdrawn": 0}, "restricted_in_inventory": 0,
                       "unresolved": {}, "ineligible": {"r": 1}, "decided_without_text": 1}}
    msgs = lambda rep: [i["message"] for i in miml.reconcile_issues(rep, 0, binding)]  # noqa: E731
    assert not any("decided without its text" in m or "decided_without_text" in m
                   for m in msgs(dict(base, decided_without_text={"r": ["d-1"]})))       # listed as ineligible: accepted
    assert any("is not listed as ineligible, unresolved or restricted" in m
               for m in msgs(dict(base, decided_without_text={"r": ["d-9"]})))
    assert any("decided_without_text lists do not match its count" in m
               for m in msgs(dict(base, decided_without_text={"r": []})))
