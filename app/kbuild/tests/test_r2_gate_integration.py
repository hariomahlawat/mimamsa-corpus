"""R2 gate integration (owner instruction 2026-12-10): the S0 MIML manifest binding, the S2 public-inventory
reconciliation (C4's tool needs the S1 cache), the early S4 disclosure pre-check and its S7 coverage proof. Planted
negatives (a)-(f) and the clean path (g).

The planted reconcile negatives (a)-(d) run C4's REAL tool and eligibility module (tools/legal_audit, c9ec86d0) on
C4's own synthetic fixture (tests/test_miml_public_reconcile.Fixture: synthetic corpus revisions, cache, registers and
store). Builds over the CP-1 fixture use TEST STUBS (tests/miml_reconcile_stub.py, miml_eligibility_stub.py), because
the fixture mirror is not a content-addressed corpus cache. Synthetic data only: never Manual text, never the real store."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from conftest import KBUILD, copy_build, load_spec

from mimamsa_kbuild import engine, miml_integration as miml, product_inputs, stages
from mimamsa_kbuild.cli import make_context, run_build
from mimamsa_kbuild.errors import BuildRefused

import sys  # noqa: E402
if str(miml.REPO / "tests") not in sys.path:
    sys.path.insert(0, str(miml.REPO / "tests"))
import test_miml_public_reconcile as C4T  # noqa: E402  (C4's synthetic fixture, repository tests/)

REV = load_spec()["inputs"]["hf"][0]["revision"]     # the fixture spec's canonical corpus revision
REAL_TOOL = miml.REPO / miml.RECONCILE_TOOL_REL
REAL_ELIGIBILITY = miml.REPO / miml.ELIGIBILITY_REL


@pytest.fixture(autouse=True)
def _env_overrides_only(monkeypatch):
    """These tests exercise the environment-override rules (G5): the in-process TEST_SEAM is off here. Session builds
    made elsewhere (the shared `built` build) used the seam."""
    monkeypatch.setattr(miml, "TEST_SEAM", None)


def _fixture(tmp_path: Path, monkeypatch, fx: dict) -> None:
    p = tmp_path / "reconcile_fixture.json"
    p.write_text(json.dumps(fx), encoding="utf-8")
    monkeypatch.setenv("MIMAMSA_TEST_RECONCILE_FIXTURE", str(p))


def _s0(tmp_path: Path, mirror, dev_key, spec: dict | None = None) -> dict:
    ctx = make_context(spec or load_spec(), tmp_path / "out", mirror, dev_key, None, apply=False)
    work = tmp_path / "S0.work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    stages.s0_spec(ctx, work)
    return json.loads((work / miml.BINDING_FILE).read_text(encoding="utf-8"))


def _s2(tmp_path: Path, binding: dict, cache, spec: dict | None = None) -> dict:
    work = tmp_path / "S2.work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    return miml.s2_reconcile(spec or load_spec(), binding, cache, work, "S2")


def _refusal(tmp_path, mirror, dev_key, binding=None) -> BuildRefused:
    binding = binding or _s0(tmp_path, mirror, dev_key)
    with pytest.raises(BuildRefused) as e:
        _s2(tmp_path, binding, mirror)
    return e.value


def _s0_refusal(tmp_path, mirror, dev_key, spec=None) -> BuildRefused:
    with pytest.raises(BuildRefused) as e:
        _s0(tmp_path, mirror, dev_key, spec)
    return e.value


def _counts(exc: BuildRefused) -> dict:
    return next(d for d in exc.details if d.get("code") == "RECONCILE_COUNTS")["counts"]


def _pinned_spec(sha: str) -> dict:
    spec = load_spec()
    spec["inputs"]["tools"].append({"name": miml.BINDING_TOOL, "version": "1", "commit": None, "config_sha256": sha})
    return spec


# ------------------------------------------------------------------ (a)-(d) with C4's REAL tool and eligibility rule

@pytest.fixture
def real(tmp_path, monkeypatch):
    """C4's synthetic corpus (two eligible acts at REV1), cache, registers and store, indexes built and pinned at REV1;
    kbuild uses C4's COMMITTED tool and module (the test overrides are unset: a build with a pinned real revision
    refuses them) and the fixture's register tree."""
    assert REAL_TOOL.is_file() and REAL_ELIGIBILITY.is_file()
    f = C4T.Fixture(tmp_path / "c4")
    f.add("act-a", 1)
    f.add("act-b", 2)
    f.publish(C4T.REV1)
    f.build_index(C4T.REV1)
    monkeypatch.setenv("MIMAMSA_MIML_STORE", str(f.st["root"]))
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(f.st["pin"]))
    # V3 successor: a real pinned revision refuses an environment pin override unless the in-process seam names the
    # same pin (synthetic real-layout test); the seam carries ONLY the pin, so the tool/module overrides stay unset
    monkeypatch.setattr(miml, "TEST_SEAM", {"MIMAMSA_MIML_PIN": str(f.st["pin"])})
    monkeypatch.delenv(miml.RECONCILE_TOOL_ENV)
    monkeypatch.delenv(miml.ELIGIBILITY_ENV)
    monkeypatch.setattr(miml, "REGISTER_REPO", f.repo)
    return f


def _real_bind(rev: str, spec: dict | None = None) -> dict:
    return miml.s0_bind(spec or load_spec(), {"canonical": {"repo": C4T.REPO_ID, "revision": rev}})


def _s1_listed(f, rev: str, deps: bool = False):
    """Stand-in for S1 on C4's fixture cache: record the reconcile prefix listings of the revision as S1's live
    list_prefix does (prefix records naming exactly the tree's paths) and return the digest S1 records in INVENTORY
    (integrity boundary closure 2: S2 accepts a reconciliation only over S1's authenticated listing)."""
    from mimamsa_kbuild import real_corpus
    tf = f.cache / "trees" / C4T.REPO_ID.replace("/", "--") / f"{rev}.json"
    if not tf.is_file():   # nothing cached for the revision: S1 recorded no listing
        return (None, None) if deps else None
    tree = {k: v for k, v in json.loads(tf.read_text(encoding="utf-8")).items() if not k.startswith("prefix:")}
    listing = {pfx: sorted(p for p in tree if p.startswith(pfx)) for pfx in real_corpus.RECONCILE_PREFIXES}
    tree.update({f"prefix:{pfx}": {"files": files} for pfx, files in listing.items()})
    tf.write_text(json.dumps(tree), encoding="utf-8")
    lsha = real_corpus.reconcile_listing_sha256(listing)
    if not deps:
        return lsha
    paths = real_corpus.reconcile_dependency_paths(listing)
    return lsha, real_corpus.reconcile_dependency_sha256(tree, paths)


def _real_s2(tmp_path, f, rev: str) -> dict:
    work = tmp_path / "S2.work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    lsha, dsha = _s1_listed(f, rev, deps=True)
    return miml.s2_reconcile(load_spec(), _real_bind(rev), f.cache, work, "S2", s1_listing_sha256=lsha, s1_dependency_sha256=dsha)


def _real_refusal(tmp_path, f, rev: str) -> BuildRefused:
    with pytest.raises(BuildRefused) as e:
        _real_s2(tmp_path, f, rev)
    assert e.value.code == miml.NOT_RECONCILED and e.value.stage == "S2"
    return e.value


def _ids(exc: BuildRefused, code: str) -> list:
    return next((d["doc_ids"] for d in exc.details if d.get("code") == code), [])


def test_real_clean_pass_is_recorded(tmp_path, real):
    rec = _real_s2(tmp_path, real, C4T.REV1)
    assert rec["result"] == "PASS" and rec["inventory_source"] == "PINNED_INDEX_MANIFESTS"
    assert rec["counts"]["eligible"] == 2 and rec["tool"]["source"] == "COMMITTED"
    assert rec["report_sha256"] == hashlib.sha256((tmp_path / "S2.work" / miml.RECONCILE_FILE).read_bytes()).hexdigest()


def test_a_document_admitted_after_the_inventory_refuses(tmp_path, real):
    """The 115-finding class: the inventory is pinned at REV1; the build revision REV2 holds a later document ->
    missing -> refused with the counts and doc ids, until the indexes are rebuilt and re-pinned."""
    real.add("aft-new-1", 3)
    real.publish(C4T.REV2)
    exc = _real_refusal(tmp_path, real, C4T.REV2)
    assert exc.message.startswith("FAIL") and _counts(exc)["missing"] == 1 and _ids(exc, "RECONCILE_MISSING") == ["aft-new-1"]
    real.build_index(C4T.REV2)
    assert _real_s2(tmp_path, real, C4T.REV2)["result"] == "PASS"


def test_b_source_correction_is_stale_and_refuses(tmp_path, real):
    real.docs["act-a"]["text"] = C4T.words(41)
    real.publish(C4T.REV2)
    exc = _real_refusal(tmp_path, real, C4T.REV2)
    assert _counts(exc)["stale"] == 1 and _ids(exc, "RECONCILE_STALE") == ["act-a"]
    assert _ids(exc, "RECONCILE_OBSOLETE_SUPERSEDED_VERSION") == ["act-a"]


def test_c_withdrawal_is_obsolete_and_refuses_until_repinned(tmp_path, real):
    del real.docs["act-b"]
    real.publish(C4T.REV2)
    exc = _real_refusal(tmp_path, real, C4T.REV2)
    assert _counts(exc)["obsolete"]["withdrawn"] == 1 and _ids(exc, "RECONCILE_OBSOLETE_WITHDRAWN") == ["act-b"]
    real.build_index(C4T.REV2)
    assert _real_s2(tmp_path, real, C4T.REV2)["result"] == "PASS"


def test_d_provenance_class_change_refuses(tmp_path, real):
    """act-a's raw copy becomes PROVENANCE_UNDOCUMENTED in the C5 register: now ineligible -> obsolete -> refused.
    After a rebuild the ineligible admission is allowed and recorded."""
    real.set_c5([real.raw_sha("act-a")])
    exc = _real_refusal(tmp_path, real, C4T.REV1)
    assert _ids(exc, "RECONCILE_OBSOLETE_NOW_INELIGIBLE") == ["act-a"]
    real.build_index(C4T.REV1)
    rec = _real_s2(tmp_path, real, C4T.REV1)
    assert rec["result"] == "PASS" and rec["counts"]["ineligible"] == {"c5_provenance_undocumented": 1}


def test_d_register_change_after_s0_refuses(tmp_path, real):
    """A register file changes between the S0 binding and the S2 reconcile (eligibility unaffected): the report's
    register revisions differ from the bound ones -> refused; a spec pinned to the old binding refuses at S0."""
    b = _real_bind(C4T.REV1)
    p = real.repo / "config" / "sources.yaml"
    p.write_text(p.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
    with pytest.raises(BuildRefused) as e:
        _s2(tmp_path, b, real.cache)
    assert any(d.get("code") == "RECONCILE_PROVENANCE_REGISTERS" for d in e.value.details)
    with pytest.raises(BuildRefused) as e:
        _real_bind(C4T.REV1, _pinned_spec(b["binding_sha256"]))
    assert e.value.code == "BUILD_MIML_BINDING_MISMATCH"


def test_real_tool_without_the_revision_cached_is_unverified(tmp_path, real):
    exc = _real_refusal(tmp_path, real, C4T.REV2)
    assert exc.message.startswith("UNVERIFIED") and "CORPUS_TREE_MISSING" in exc.message


def test_a_full_build_stops_at_s2(tmp_path, mirror, dev_key, monkeypatch):
    """End to end over the CP-1 fixture (stub tool): an unreconciled inventory stops the build at the start of S2,
    after S1 filled the cache and before any conversion; BUILD_RECORD carries the counts and the S0 binding."""
    _fixture(tmp_path, monkeypatch, {"inventory": ["doc-a"], "corpus": {REV: ["doc-a", "doc-b-admitted-later"]}})
    out = tmp_path / "build"
    with pytest.raises(BuildRefused) as e:
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, apply_budget=False)
    assert e.value.code == miml.NOT_RECONCILED and e.value.stage == "S2" and e.value.message.startswith("FAIL")
    assert _ids(e.value, "RECONCILE_MISSING") == ["doc-b-admitted-later"]
    root = out / load_spec()["output_dir"]
    assert (root / "S1" / engine.STAGE_FILE).is_file()
    assert not (root / "S2").exists() and not (root / "S3").exists()
    rec = json.loads((root / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert rec["outcome"] == "REFUSED" and rec["refusal"]["code"] == miml.NOT_RECONCILED
    assert rec["refusal"]["details"][0]["counts"]["missing"] == 1
    assert rec["miml"]["binding"]["corpus_revision"] == REV and rec["miml"]["reconcile"] is None


# ------------------------------------------------------------------ consumer hardening (stub reports)

@pytest.mark.parametrize("fx,code", [
    ({"corpus": {"f" * 40: []}}, "UNVERIFIED"),                                           # revision not cached
    ({"override": {"counts": {"missing": 0, "stale": 0, "obsolete": {}, "restricted_in_inventory": 0, "unresolved": {},
                              "ineligible": {}, "reclassified": 2}}}, "RECONCILE_PASS_WITH_COUNTS"),   # unknown count, PASS
    ({"override": {"fail_codes": ["INDEX_PUBLIC_INVENTORIES_DIFFER"]}}, "RECONCILE_PASS_WITH_COUNTS"),
    ({"override": {"inventory_source": "CANDIDATE_TSV"}}, "RECONCILE_NOT_PINNED"),        # a dry run never clears
    ({"override": {"corpus_revision": "f" * 40}}, "RECONCILE_REVISION"),
    ({"override": {"repo_id": "other/repo"}}, "RECONCILE_REVISION"),
    ({"override": {"index_pins": {"disclosure_index": "0" * 64, "fingerprints": "0" * 64, "pin_file_sha256": "0" * 64}}},
     "RECONCILE_INDEX_MISMATCH"),                                                         # reconciled against another index
    ({"override": {"index_pins": None}}, "RECONCILE_INDEX_MISMATCH"),
    ({"override": {"public_inventory_sha256": "0" * 64}}, "RECONCILE_INDEX_MISMATCH"),
    ({"override": {"provenance_register_revisions": {"restricted_register": "0" * 64}}}, "RECONCILE_PROVENANCE_REGISTERS"),
    ({"override": {"unresolved": {"no_metadata_record": ["x"]}}}, "RECONCILE_COUNTS_INVALID"),   # lists vs counts
    ({"override": {"counts": {"missing": 0}}}, "RECONCILE_COUNTS_MISSING"),
    ({"exit": 1}, "RECONCILE_EXIT_MISMATCH"),
    ({"exit": 3}, "RECONCILE_TOOL_ERROR"),
    ({"override": {"record_kind": "other"}}, "RECONCILE_REPORT_KIND"),
])
def test_consumer_refuses_what_it_cannot_prove(tmp_path, mirror, dev_key, monkeypatch, fx, code):
    _fixture(tmp_path, monkeypatch, fx)
    exc = _refusal(tmp_path, mirror, dev_key)
    assert exc.code == miml.NOT_RECONCILED and exc.stage == "S2"
    assert code in exc.message or any(d.get("code") == code for d in exc.details)


def test_missing_tool_or_cache_is_unverified(tmp_path, mirror, dev_key, monkeypatch):
    b = _s0(tmp_path, mirror, dev_key)
    with pytest.raises(BuildRefused) as e:
        _s2(tmp_path, b, None)
    assert e.value.code == miml.NOT_RECONCILED and e.value.details[0]["code"] == "RECONCILE_NO_CACHE"
    monkeypatch.setenv(miml.RECONCILE_TOOL_ENV, str(tmp_path / "absent.py"))
    exc = _refusal(tmp_path, mirror, dev_key, binding=b)
    assert exc.code == miml.NOT_RECONCILED and exc.message.startswith("UNVERIFIED")


def test_committed_paths_are_c4s(monkeypatch):
    """Without the overrides the consumer uses C4's committed tool and module."""
    monkeypatch.delenv(miml.RECONCILE_TOOL_ENV)
    path, source = miml.reconcile_tool(load_spec())
    assert source == "COMMITTED" and path == REAL_TOOL and path.is_file() and REAL_ELIGIBILITY.is_file()


@pytest.mark.parametrize("fn,code", [(lambda s: miml.reconcile_tool(s), "BUILD_MIML_RECONCILE_OVERRIDE"),
                                     (lambda s: miml.eligibility_module(s, "S0"), "BUILD_MIML_ELIGIBILITY_OVERRIDE")])
def test_overrides_refused_for_non_development_release(fn, code):
    spec = load_spec()
    spec["release"]["signing_mode"] = "PRODUCTION"
    with pytest.raises(BuildRefused) as e:
        fn(spec)
    assert e.value.code == code


def test_s0_refuses_without_an_authenticated_index_or_basis(tmp_path, mirror, dev_key, monkeypatch):
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(tmp_path / "no-pin.json"))
    exc = _s0_refusal(tmp_path / "1", mirror, dev_key)
    assert exc.code == "BUILD_MIML_BINDING_UNVERIFIED" and exc.stage == "S0"
    monkeypatch.undo()
    monkeypatch.setattr(miml, "TEST_SEAM", None)   # undo() also restored the session seam
    monkeypatch.setenv(miml.ELIGIBILITY_ENV, str(tmp_path / "absent.py"))
    exc = _s0_refusal(tmp_path / "2", mirror, dev_key)
    assert exc.code == "BUILD_MIML_BINDING_UNVERIFIED" and exc.stage == "S0"


def test_committed_eligibility_basis_binds_c4s_registers():
    """With no override, S0 binds C4's real load_basis over this repository's registers (no corpus or store read)."""
    import os
    saved = os.environ.pop(miml.ELIGIBILITY_ENV)
    try:
        revs, mod = miml.eligibility_basis(load_spec(), "S0")
    finally:
        os.environ[miml.ELIGIBILITY_ENV] = saved
    assert mod["source"] == "COMMITTED" and set(revs) == {"sources_yaml", "restricted_register", "c5_source_copy_register"}


# ------------------------------------------------------------------ (f) manifest binding and spec pin

def test_f_spec_pin_mismatch_refuses_and_match_passes(tmp_path, mirror, dev_key):
    b = _s0(tmp_path / "1", mirror, dev_key)
    assert b["spec_pin"]["status"] == "NOT_PINNED"
    assert b["binding_sha256"] == hashlib.sha256(miml.canonical.canonical_bytes(miml.binding_core(b))).hexdigest()
    exc = _s0_refusal(tmp_path / "2", mirror, dev_key, _pinned_spec("0" * 64))
    assert exc.code == "BUILD_MIML_BINDING_MISMATCH" and exc.stage == "S0"
    assert exc.details[0]["binding_sha256"] == b["binding_sha256"]
    ok = _s0(tmp_path / "3", mirror, dev_key, _pinned_spec(b["binding_sha256"]))
    assert ok["spec_pin"]["status"] == "MATCH" and ok["binding_sha256"] == b["binding_sha256"]


def test_f_pin_file_change_changes_the_binding(tmp_path, mirror, dev_key, monkeypatch, miml_synthetic_store):
    """A different (re-written) pin file is a different binding: a spec pinned to the old one refuses."""
    b = _s0(tmp_path / "1", mirror, dev_key)
    pin2 = tmp_path / "pin2.json"
    pin2.write_bytes(Path(miml_synthetic_store["pin"]).read_bytes() + b"\n")
    monkeypatch.setenv("MIMAMSA_MIML_PIN", str(pin2))
    exc = _s0_refusal(tmp_path / "2", mirror, dev_key, _pinned_spec(b["binding_sha256"]))
    assert exc.code == "BUILD_MIML_BINDING_MISMATCH"


def test_f_drift_between_s0_and_a_gate_run_refuses(built, tmp_path):
    binding = json.loads((built["root"] / "S0" / miml.BINDING_FILE).read_text(encoding="utf-8"))
    s8 = json.loads((built["root"] / "S8" / stages.MIML_GATE_REPORT).read_text(encoding="utf-8"))
    assert miml.drift_issues(binding, s8) == []
    other = json.loads(json.dumps(binding))
    other["comparison_index"]["fingerprints"]["manifest_sha256"] = "0" * 64
    assert [i["code"] for i in miml.drift_issues(other, s8)] == ["MIML_BINDING_DRIFT"]
    tree = tmp_path / "tree"
    shutil.copytree(built["root"] / "S4" / "tree", tree)
    with pytest.raises(BuildRefused) as e:
        miml.precheck(load_spec(), other, tree, stages.miml_disclosure_gate, "S4")
    assert e.value.code == "BUILD_MIML_BINDING_DRIFT"


def test_s0_without_a_binding_is_not_fresh(built, tmp_path):
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    assert miml.binding_fresh(root / "S0")
    (root / "S0" / miml.BINDING_FILE).unlink()
    assert not miml.binding_fresh(root / "S0")


# ------------------------------------------------------------------ (e) early pre-check stops the build at S4

def test_e_precheck_catches_a_planted_shingle_before_s5(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch, miml_synthetic_store):
    out = copy_build(built["out"], tmp_path / "out")
    canary = " ".join(miml_synthetic_store["words"][100:114])          # 14 synthetic words: trips the 12-word residue
    planted = tmp_path / "planted.txt"
    planted.write_text("[[page 1]]\n" + canary + "\n", encoding="utf-8")
    sha = hashlib.sha256(planted.read_bytes()).hexdigest()
    real = stages._c16_derivative_texts
    monkeypatch.setattr(stages, "_c16_derivative_texts", lambda *a: {**real(*a), f"text/{sha}.txt": planted})
    later = []
    for sid in ("S5", "S6", "S7", "S8", "S9"):
        monkeypatch.setitem(stages.STAGES, sid, lambda ctx, work, _s=sid: later.append(_s))
    with pytest.raises(BuildRefused) as e:
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, from_stage="S4")
    assert e.value.code == "BUILD_MIML_PRECHECK_FAILED" and e.value.stage == "S4"
    assert later == []                                                  # S5 and later never started
    assert any(d.get("code") == "MANUAL_SHINGLE" and f"text/{sha}.txt" in d.get("message", "") for d in e.value.details)
    assert miml_synthetic_store["words"][105] not in json.dumps(e.value.as_dict())   # no words in refusals
    rec = json.loads((out / load_spec()["output_dir"] / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert rec["refusal"]["code"] == "BUILD_MIML_PRECHECK_FAILED" and rec["miml"]["precheck"] is None


def test_e_precheck_unverified_index_refuses_at_s4(built, tmp_path, monkeypatch):
    tree = tmp_path / "tree"
    shutil.copytree(built["root"] / "S4" / "tree", tree)
    binding = json.loads((built["root"] / "S0" / miml.BINDING_FILE).read_text(encoding="utf-8"))
    monkeypatch.delenv("MIMAMSA_MIML_STORE")
    with pytest.raises(BuildRefused) as e:
        miml.precheck(load_spec(), binding, tree, stages.miml_disclosure_gate, "S4")
    assert e.value.code == "BUILD_MIML_PRECHECK_UNVERIFIED" and e.value.stage == "S4"


# ------------------------------------------------------------------ coverage proof (S7)

def _s4_outputs(root: Path) -> dict[str, str]:
    m = engine.read_manifest(root / "S4" / engine.STAGE_FILE)
    prefix = f"{load_spec()['output_dir']}/S4/tree/"
    return {o["path"][len(prefix):]: o["sha256"] for o in m["outputs"] if o["path"].startswith(prefix)}


@pytest.mark.parametrize("change", ["extra_text_unit", "modified_unit", "unscanned_tree"])
def test_coverage_refuses_a_unit_the_precheck_did_not_scan(built, tmp_path, change):
    rel = tmp_path / "release"
    shutil.copytree(built["root"] / "S7" / "release", rel)
    pre = json.loads((built["root"] / "S4" / miml.PRECHECK_FILE).read_text(encoding="utf-8"))
    outs = _s4_outputs(built["root"])
    if change == "extra_text_unit":
        (rel / "text" / "added-after-s4.txt").write_text("synthetic", encoding="utf-8")
    elif change == "modified_unit":
        p = rel / next(r for r in sorted(outs) if r.startswith("text/"))
        p.write_bytes(p.read_bytes() + b"x")
    else:
        outs = dict(outs, **{"text/not-scanned.txt": "0" * 64})
    with pytest.raises(BuildRefused) as e:
        miml.coverage(rel, outs, pre, "S7")
    assert e.value.code == "BUILD_MIML_PRECHECK_COVERAGE"


# ------------------------------------------------------------------ (g) clean path

def test_g_clean_build_binds_prechecks_and_proves_coverage(built):
    root = built["root"]
    b = json.loads((root / "S0" / miml.BINDING_FILE).read_text(encoding="utf-8"))
    assert b["corpus_revision"] == REV and b["corpus_revision_source"] == "SPEC_SINGLE_HF_INPUT"
    assert b["provenance_register_revisions"] and b["eligibility_module"]["source"] == miml.TEST_OVERRIDE   # the shared build
    s0 = engine.read_manifest(root / "S0" / engine.STAGE_FILE)              # the binding is a chained S0 output
    assert any(o["path"].endswith("/S0/" + miml.BINDING_FILE) for o in s0["outputs"])
    s1 = engine.read_manifest(root / "S1" / engine.STAGE_FILE)
    assert s1["previous_stage_manifest_sha256"] == miml.canonical.record_sha256(s0)
    r = json.loads((root / "S2" / miml.RECONCILE_RECORD).read_text(encoding="utf-8"))   # S2 reconcile, chained S2 output
    assert r["result"] == "PASS" and r["binding_sha256"] == b["binding_sha256"] and r["cache"] == "FIXTURE_MIRROR"
    assert r["report_sha256"] == hashlib.sha256((root / "S2" / miml.RECONCILE_FILE).read_bytes()).hexdigest()
    s2 = engine.read_manifest(root / "S2" / engine.STAGE_FILE)
    assert {o["path"].rsplit("/", 1)[-1] for o in s2["outputs"]} >= {miml.RECONCILE_RECORD, miml.RECONCILE_FILE}
    spec_rep = json.loads((root / "S0" / "SPEC_REPORT.json").read_text(encoding="utf-8"))
    assert spec_rep["miml_binding"]["binding_sha256"] == b["binding_sha256"]
    pre = json.loads((root / "S4" / miml.PRECHECK_FILE).read_text(encoding="utf-8"))
    s8 = json.loads((root / "S8" / stages.MIML_GATE_REPORT).read_text(encoding="utf-8"))
    assert pre["gate"] == "PASS" and pre["findings"] == 0 and pre["units_scanned"] > 0
    assert pre["fail_at_words"] == s8["fail_at_words"] and pre["gate_version"] == s8["gate_version"]   # same gate, same threshold
    for art in ("disclosure_index", "fingerprints"):                          # same pins at S0, S4 and S8
        assert pre[art]["manifest_sha256"] == s8[art]["manifest_sha256"] == b["comparison_index"][art]["manifest_sha256"]
    cov = json.loads((root / "S7" / miml.COVERAGE_FILE).read_text(encoding="utf-8"))
    assert cov["uncovered"] == 0 and cov["covered_by_precheck_byte_identical"] > 0
    assert set(cov["s8_only"]) == {"accelerators/*", "KNOWLEDGE_RELEASE.json", "SHA256SUMS"}
    assert cov["release_files"] == sum(1 for p in (root / "S7" / "release").rglob("*") if p.is_file())
    assert not (root / "S8" / "bundle" / miml.PRECHECK_FILE).exists() and not (root / "S8" / "bundle" / miml.BINDING_FILE).exists()
    rec = json.loads((root / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert rec["miml"]["binding"]["binding_sha256"] == b["binding_sha256"] and rec["miml"]["precheck"]["gate"] == "PASS"
    assert rec["miml"]["precheck_coverage"]["uncovered"] == 0 and rec["miml"]["reconcile"]["result"] == "PASS"


def test_stub_is_not_the_committed_tool():
    assert (KBUILD / "tests" / "miml_reconcile_stub.py").is_file()
    assert "tests" not in Path(miml.RECONCILE_TOOL_REL).parts


# ------------------------------------------------------------------ program and corrected pages belong together: S4 asks

def test_s4_refuses_a_library_whose_pages_are_not_the_ones_this_program_needs(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch):
    """Fails when S4 no longer calls require_library_fit. The fixture has no quotation register: the check must not depend on one."""
    out = copy_build(built["out"], tmp_path / "out")
    doc = json.loads(next((built["root"] / "S4" / "tree").rglob("derived_text.jsonl")).read_text(encoding="utf-8").splitlines()[0])["doc_id"]
    monkeypatch.setattr(product_inputs.library_fit, "load", lambda b: [
        {"id": "x", "code": product_inputs.library_fit.RULES, "marker": '"format"', "documents": {doc: {"1": ["0" * 64]}}}])
    later = []
    for sid in ("S5", "S6", "S7", "S8", "S9"):
        monkeypatch.setitem(stages.STAGES, sid, lambda ctx, work, _s=sid: later.append(_s))
    with pytest.raises(BuildRefused, match="PAGE_NOT_CORRECTED") as e:
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, from_stage="S4")
    assert e.value.stage == "S4" and later == []


# ------------------------------------------------------------------ G5: test overrides only on a CP-1 fixture-mirror build

def test_g5_fixture_source_classification(tmp_path):
    spec = load_spec()
    assert miml.fixture_source(spec, None, None)
    assert not miml.fixture_source(spec, {"canonical": {}}, None)            # a loaded fetch plan
    assert not miml.fixture_source(spec, None, tmp_path)                     # a content-addressed HF cache
    pinned = load_spec()
    pinned["inputs"]["tools"].append({"name": "mimamsa_kbuild.fetch_plan", "version": "1", "commit": None, "config_sha256": "0" * 64})
    assert not miml.fixture_source(pinned, None, None)                       # the spec pins a fetch plan
    other = load_spec()
    other["inputs"]["hf"][0]["repo"] = "hariomahlawat/mimamsa-corpus"
    assert not miml.fixture_source(other, None, None)                        # a non-fixture repository


@pytest.mark.parametrize("env", [miml.ELIGIBILITY_ENV, miml.RECONCILE_TOOL_ENV])
def test_g5_real_revision_with_an_override_refuses_even_when_development(tmp_path, real, monkeypatch, env):
    """A spec with a pinned real revision (fetch plan canonical repo@revision), DEVELOPMENT-signed like Stage 1, refuses
    either override with BUILD_MIML_OVERRIDE_REAL_SOURCE: at S0 (eligibility module) or S2 (reconcile tool)."""
    assert load_spec()["release"]["signing_mode"] == "DEVELOPMENT"
    monkeypatch.setenv(env, str(REAL_TOOL if env == miml.RECONCILE_TOOL_ENV else REAL_ELIGIBILITY))
    with pytest.raises(BuildRefused) as e:
        _real_s2(tmp_path, real, C4T.REV1)
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE and e.value.stage == ("S0" if env == miml.ELIGIBILITY_ENV else "S2")


def test_g5_reconcile_override_refused_when_s2_sees_an_hf_cache(tmp_path, mirror, dev_key):
    """Even with a FIXTURE_MIRROR binding, an S2 that runs with an HF cache refuses the reconcile override."""
    b = _s0(tmp_path, mirror, dev_key)
    assert b["corpus_source"] == "FIXTURE_MIRROR"
    work = tmp_path / "S2.work"
    work.mkdir()
    with pytest.raises(BuildRefused) as e:
        miml.s2_reconcile(load_spec(), b, mirror, work, "S2", hf_cache=tmp_path)
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE


def test_g5_whole_build_with_an_hf_cache_refuses_overrides_at_s0(tmp_path, mirror, dev_key):
    out = tmp_path / "build"
    with pytest.raises(BuildRefused) as e:
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, hf_cache=tmp_path / "hf-cache", apply_budget=False)
    assert e.value.code == miml.OVERRIDE_REAL_SOURCE and e.value.stage == "S0"


def test_g5_fixture_build_allows_overrides_and_records_them(tmp_path, mirror, dev_key):
    b = _s0(tmp_path, mirror, dev_key)
    assert b["corpus_source"] == "FIXTURE_MIRROR" and b["eligibility_module"]["source"] == miml.TEST_OVERRIDE
    rec = _s2(tmp_path, b, mirror)
    assert rec["result"] == "PASS" and rec["tool"]["source"] == miml.TEST_OVERRIDE


def test_g5_real_revision_without_overrides_records_committed(tmp_path, real):
    b = _real_bind(C4T.REV1)
    assert b["corpus_source"] == "REAL_PINNED" and b["eligibility_module"]["source"] == "COMMITTED"
    work = tmp_path / "S2.work"
    work.mkdir(parents=True)
    lsha, dsha = _s1_listed(real, C4T.REV1, deps=True)
    rec = miml.s2_reconcile(load_spec(), b, real.cache, work, "S2", s1_listing_sha256=lsha, s1_dependency_sha256=dsha)
    assert rec["tool"]["source"] == "COMMITTED"


def test_g4_cache_coverage_counts(real):
    """Read-only G4 check on C4's synthetic cache: complete at a published revision; a removed cas blob is counted."""
    cov = miml.cache_coverage(real.cache, C4T.REPO_ID, C4T.REV1)
    assert cov["complete"] and cov["text"] == {"listed": 2, "held": 2, "not_held": 0}
    assert miml.cache_coverage(real.cache, C4T.REPO_ID, C4T.REV2) == {"tree_listing": False}
    idx = json.loads((real.cache / "index" / C4T.REPO_ID.replace("/", "--") / f"{C4T.REV1}.json").read_text(encoding="utf-8"))
    sha = idx["data/text/act-a.txt"]["sha256"]
    (real.cache / "cas" / sha[:2] / sha).unlink()
    cov = miml.cache_coverage(real.cache, C4T.REPO_ID, C4T.REV1)
    assert not cov["complete"] and cov["text"]["not_held"] == 1


def test_g5_test_seam_is_in_process_only_and_development_only(monkeypatch):
    """The seam is a module attribute (None by default, no CLI/env/spec path sets it), and refuses a non-DEVELOPMENT
    release like the environment overrides."""
    pkg = Path(miml.__file__).parent
    assert "\nTEST_SEAM: dict | None = None\n" in (pkg / "miml_integration.py").read_text(encoding="utf-8")
    for f in pkg.glob("*.py"):   # nothing in the package (CLI, engine, stages) ever sets it
        assert "TEST_SEAM =" not in f.read_text(encoding="utf-8").replace("TEST_SEAM: dict | None = None", "")
    monkeypatch.setattr(miml, "TEST_SEAM", {miml.RECONCILE_TOOL_ENV: str(REAL_TOOL)})
    spec = load_spec()
    assert miml.reconcile_tool(spec) == (REAL_TOOL, miml.TEST_OVERRIDE)
    spec["release"]["signing_mode"] = "PRODUCTION"
    with pytest.raises(BuildRefused) as e:
        miml.reconcile_tool(spec)
    assert e.value.code == "BUILD_MIML_RECONCILE_OVERRIDE"


@pytest.mark.parametrize("override", [
    {"counts": None, "decided_without_text": {"x": ["not-listed-anywhere"]}},
    {"counts": None, "decided_without_text": {"x": []}},
])
def test_decided_without_text_must_be_listed_in_a_non_eligible_bucket(tmp_path, mirror, dev_key, monkeypatch, override):
    """C4's decided_without_text (G4 reads) is informational only when its lists match its count and every id is also
    ineligible, unresolved or restricted: it can never stand in for an eligible document."""
    counts = {"missing": 0, "stale": 0, "obsolete": {"withdrawn": 0, "now_ineligible": 0, "superseded_version": 0},
              "restricted_in_inventory": 0, "unresolved": {}, "ineligible": {}, "decided_without_text": 1}
    _fixture(tmp_path, monkeypatch, {"override": dict(override, counts=counts)})
    exc = _refusal(tmp_path, mirror, dev_key)
    assert any(d.get("code") == "RECONCILE_COUNTS_INVALID" for d in exc.details)


def test_g4_a_missing_reconcile_input_still_refuses_at_s2(tmp_path, real):
    """A reconcile input that S1 did not deliver (its cas blob is absent) is UNVERIFIED -> refused at S2, never skipped."""
    idx = json.loads((real.cache / "index" / C4T.REPO_ID.replace("/", "--") / f"{C4T.REV1}.json").read_text(encoding="utf-8"))
    sha = idx["data/text/act-b.txt"]["sha256"]
    (real.cache / "cas" / sha[:2] / sha).unlink()
    exc = _real_refusal(tmp_path, real, C4T.REV1)
    assert exc.message.startswith("UNVERIFIED") and "CORPUS_BLOB_NOT_CACHED" in exc.message


def test_closure_real_s2_refuses_without_or_against_the_s1_listing(tmp_path, real):
    """Integrity boundary closure 2: the reconciliation's dependency set (including legitimate absence) is bound to
    the listing S1 authenticated live. No S1 listing, or a different one, refuses before the PASS is accepted."""
    good, deps = _s1_listed(real, C4T.REV1, deps=True)
    for s1, d1, code in ((None, deps, "RECONCILE_LISTING_UNBOUND"), ("0" * 64, deps, "RECONCILE_LISTING_MISMATCH"),
                         (good, None, "RECONCILE_DEPENDENCIES_UNBOUND"), (good, "0" * 64, "RECONCILE_DEPENDENCIES_MISMATCH")):
        work = tmp_path / f"S2-{code}"
        work.mkdir()
        with pytest.raises(BuildRefused) as e:
            miml.s2_reconcile(load_spec(), _real_bind(C4T.REV1), real.cache, work, "S2", s1_listing_sha256=s1,
                              s1_dependency_sha256=d1)
        assert e.value.code == miml.NOT_RECONCILED and any(d.get("code") == code for d in e.value.details), code
    work = tmp_path / "S2-ok"
    work.mkdir()
    rec = miml.s2_reconcile(load_spec(), _real_bind(C4T.REV1), real.cache, work, "S2", s1_listing_sha256=good,
                            s1_dependency_sha256=deps)
    assert rec["result"] == "PASS" and rec["corpus_listing_sha256"] == good and rec["corpus_dependency_sha256"] == deps



def _substitute(f, rev: str, target: str, forged: bytes) -> None:
    """Rewrite one listed dependency consistently (tree entry, index entry, CAS object): the tool's byte verification
    passes and the prefix listing is unchanged."""
    key = C4T.REPO_ID.replace("/", "--")
    tf, xf = (f.cache / sub / key / f"{rev}.json" for sub in ("trees", "index"))
    tree, idx = json.loads(tf.read_text(encoding="utf-8")), json.loads(xf.read_text(encoding="utf-8"))
    h = hashlib.sha256(forged).hexdigest()
    tree[target] = {"blob_id": C4T.R.git_blob_id(forged), "lfs_sha256": None, "size": len(forged)}
    idx[target] = {"bytes": len(forged), "sha256": h}
    (f.cache / "cas" / h[:2]).mkdir(parents=True, exist_ok=True)
    (f.cache / "cas" / h[:2] / h).write_bytes(forged)
    tf.write_text(json.dumps(tree), encoding="utf-8")
    xf.write_text(json.dumps(idx), encoding="utf-8")


def _cas(f, rev: str, path: str) -> bytes:
    idx = json.loads((f.cache / "index" / C4T.REPO_ID.replace("/", "--") / f"{rev}.json").read_text(encoding="utf-8"))
    return (f.cache / "cas" / idx[path]["sha256"][:2] / idx[path]["sha256"]).read_bytes()


def test_closure_substituted_identity_that_turns_fail_into_pass_refuses(tmp_path, real):
    """Review of 71f3480c, the decisive case. The inventory is pinned at REV1; REV2 admits a new eligible document, so
    the AUTHENTIC REV2 reconciles FAIL (missing). After S1 authenticated REV2, the new document's metadata identity is
    substituted consistently with a copy carrying an access marking: C4's committed tool verifies the substituted bytes,
    finds the document ineligible and reconciles PASS with the unchanged listing digest. 71f3480c accepted that PASS;
    now S2 refuses RECONCILE_DEPENDENCIES_MISMATCH."""
    real.add("aft-new-1", 3)
    real.publish(C4T.REV2)
    good, deps = _s1_listed(real, C4T.REV2, deps=True)
    work = tmp_path / "S2-authentic"
    work.mkdir()
    with pytest.raises(BuildRefused) as e:
        miml.s2_reconcile(load_spec(), _real_bind(C4T.REV2), real.cache, work, "S2", s1_listing_sha256=good, s1_dependency_sha256=deps)
    assert e.value.message.startswith("FAIL") and _ids(e.value, "RECONCILE_MISSING") == ["aft-new-1"]   # authentic: FAIL
    meta = "data/meta/aft-new-1.json"
    _substitute(real, C4T.REV2, meta, json.dumps(dict(json.loads(_cas(real, C4T.REV2, meta)), access_marking="For Official Use Only")).encode())
    work = tmp_path / "S2-substituted"
    work.mkdir()
    with pytest.raises(BuildRefused) as e:
        miml.s2_reconcile(load_spec(), _real_bind(C4T.REV2), real.cache, work, "S2", s1_listing_sha256=good, s1_dependency_sha256=deps)
    rep = json.loads((work / miml.RECONCILE_FILE).read_text(encoding="utf-8"))
    assert rep["result"] == "PASS" and rep["ineligible"] == {"access_marking": ["aft-new-1"]}   # the tool was influenced
    assert rep["corpus_listing_sha256"] == good and rep["corpus_dependency_sha256"] != deps       # listing preserved
    codes = [d.get("code") for d in e.value.details]
    assert e.value.code == miml.NOT_RECONCILED and codes[0] == "RECONCILE_DEPENDENCIES_MISMATCH"
    # the same report against the pre-closure consumer check alone (listing only) would have been accepted
    assert miml.listing_issues(rep, {"corpus_source": "REAL_PINNED"}, good) == []


@pytest.mark.parametrize("target", ["data/meta/act-a.json", "data/text/act-b.txt", "data/manifest.csv"])
def test_closure_listed_identity_substituted_after_s1_never_passes(tmp_path, real, target):
    """Every kind of listed dependency (metadata, text, admission manifest), substituted consistently after S1, is
    refused, by the tool (changed eligibility or fingerprints) or by the identity binding, never accepted; the listing
    digest is unchanged throughout. Positive control: the unsubstituted cache passes with the same S1 values."""
    good, deps = _s1_listed(real, C4T.REV1, deps=True)
    work = tmp_path / "S2-ok"
    work.mkdir()
    assert miml.s2_reconcile(load_spec(), _real_bind(C4T.REV1), real.cache, work, "S2", s1_listing_sha256=good,
                             s1_dependency_sha256=deps)["result"] == "PASS"
    old = _cas(real, C4T.REV1, target)
    forged = json.dumps(dict(json.loads(old), access_marking="SYNTHETIC SUBSTITUTE")).encode() if target.endswith(".json") else old + b"\n"
    _substitute(real, C4T.REV1, target, forged)
    work = tmp_path / "S2-sub"
    work.mkdir()
    with pytest.raises(BuildRefused) as e:
        miml.s2_reconcile(load_spec(), _real_bind(C4T.REV1), real.cache, work, "S2", s1_listing_sha256=good,
                          s1_dependency_sha256=deps)
    rep = json.loads((work / miml.RECONCILE_FILE).read_text(encoding="utf-8"))
    codes = {d.get("code") for d in e.value.details}
    assert e.value.code == miml.NOT_RECONCILED and rep.get("corpus_listing_sha256") in (good, None)
    assert "RECONCILE_LISTING_MISMATCH" not in codes
    if rep["result"] == "PASS":
        assert "RECONCILE_DEPENDENCIES_MISMATCH" in codes
