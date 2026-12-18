"""PD-EXP-01 (owner, 18 Dec 2026), build side: in an isolated -exp- development build only, EXPERIMENT corrections may be
applied to a C16-governed copy that serves exactly its G06-verified derivative. The corrected record is marked
EXPERIMENT_UNVERIFIED and names the derivative it replaces; S4 and S5 accept it in place of that derivative only for an
experiment build (and S5 only for a development-mode import). The admission, its G06 receipt and the identity are not
changed; every other build refuses or quarantines exactly as before. Synthetic bytes only."""
from __future__ import annotations

import json

import pytest

from mimamsa_contract.restricted import load_register
from mimamsa_kbuild import real_corpus, text_corrections as tc
from mimamsa_kbuild.release import g06_binding, quote_permission_audit
from mimamsa_kbuild.stages import s4_g06_binding, site_g06_binding
from test_r11_text_corrections import _derived, _entry, _reg, corpus  # noqa: F401  (fixture)
from test_v3a02_g06_binding import _adm, _dt, _substitute_on_disk, bound_site, synthetic_register  # noqa: F401  (fixtures)

import c16_cases as cc


def _exp_reg(entries):
    return tc.parse(json.dumps(_reg(entries)).encode(), experiment=True)


def _convert(c, corrections, *, eligible=True, g06=None):
    plan = {"canonical": {"repo": "owner/fixture-corpus", "revision": "008d447011808d3d3f9095b0dbf14125002d1642",
                          "layout": "HF_CANONICAL_V1", "doc_ids": c["ids"], "research": []}}
    local = dict(real_corpus.CONVERSION_LOCAL_INPUTS)
    from mimamsa_kbuild import REPO
    key = (c["did"], c["sha"])
    base_sha = _derived(c["base"][0])[c["did"]]["text_sha256"]
    return real_corpus.convert_canonical(
        plan, c["files"].get, lambda n: str(REPO / local[n]), register=load_register(), v7_shas=set(), corrections=corrections,
        eligible_c16={key} if eligible else set(), c16_g06={key: g06 or base_sha} if eligible else {})


def _mark(t, g06):
    t = dict(t, pipeline={"name": "p", "version": "1", "tools": {tc.C16_EXPERIMENT_TOOL: tc.C16_EXPERIMENT_VALUE,
                                                               tc.C16_EXPERIMENT_G06_TOOL: g06}})
    return t


# ------------------------------------------------------------------------------------------------ S2 (gate A)

def test_an_experiment_build_corrects_a_c16_copy_and_marks_it(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    base = _derived(corpus["base"][0])[did]
    files, rep = _convert(corpus, _exp_reg([_entry("TC-X", did, sha, page, orig, orig + " exp", state="EXPERIMENT")]))
    d = _derived(files)[did]
    assert d["text_sha256"] != base["text_sha256"]
    tools = d["pipeline"]["tools"]
    assert tools[tc.C16_EXPERIMENT_TOOL] == "EXPERIMENT_UNVERIFIED" and tools[tc.C16_EXPERIMENT_G06_TOOL] == base["text_sha256"]
    assert d["quoting_permitted"] is False and d["evidence_fidelity"] == "AUTOMATED_CANDIDATE_NOT_VERIFIED"
    assert tc.c16_experiment_g06(d) == base["text_sha256"]
    assert rep["c16_experiment_rebound"] == [{"doc_id": did, "sha256": sha, "g06_derivative_sha256": base["text_sha256"],
                                              "served_text_sha256": d["text_sha256"], "pages": [page]}]
    assert all(len(v) <= 64 for v in tools.values())          # within the v1 derived_text contract


def test_an_approved_entry_on_a_c16_copy_still_needs_a_new_admission(corpus):
    """Only EXPERIMENT entries are applied to a C16 copy, even in an experiment build."""
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    files, rep = _convert(corpus, _exp_reg([_entry("TC-A", did, sha, page, orig, orig + " a")]))
    assert rep["text_corrections_not_applied"][0]["reason"] == "C16_GOVERNED_NEEDS_NEW_ADMISSION"
    assert _derived(files) == _derived(corpus["base"][0]) and "c16_experiment_rebound" not in rep


def test_a_copy_not_serving_its_g06_derivative_is_not_corrected(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    files, rep = _convert(corpus, _exp_reg([_entry("TC-X", did, sha, page, orig, orig + " exp", state="EXPERIMENT")]), g06="e" * 64)
    assert rep["text_corrections_not_applied"][0]["reason"] == "C16_GOVERNED_NEEDS_NEW_ADMISSION"
    assert _derived(files) == _derived(corpus["base"][0])


def test_an_ordinary_build_refuses_experiment_entries():
    from mimamsa_kbuild.errors import BuildRefused
    with pytest.raises(BuildRefused):
        tc.parse(json.dumps(_reg([_entry("TC-X", "d", "1" * 64, 1, "a", "b", state="EXPERIMENT")])).encode())


# ------------------------------------------------------------------------------------------------ S4 (gate B)

def test_g06_binding_accepts_the_marker_only_in_an_experiment_build():
    s1, s2 = "1" * 64, "2" * 64
    a, x, y = "a" * 64, "c" * 64, "d" * 64
    adms = [_adm("A1", "d1", s1, a), _adm("A2", "d2", s2, a)]
    dts = [_mark(_dt("d1", s1, x), a),              # names its own G06 derivative
           _mark(_dt("d2", s2, y), "b" * 64)]        # names another derivative
    out = g06_binding(dts, adms, experiment=True)
    assert [r[:2] for r in out["bound"]] == [["d1", s1]] and [r[:2] for r in out["unbound"]] == [["d2", s2]]
    assert out["experiment_rebound"] == [["d1", s1, [x], a]]
    plain = g06_binding(dts, adms)
    assert [r[:2] for r in plain["unbound"]] == [["d1", s1], ["d2", s2]] and "experiment_rebound" not in plain


def test_an_experiment_build_without_producer_generations_binds_nothing():
    """Codex PR 161: S4 of a -exp- build with no pinned producer generation must not fail on experiment_rebound."""
    assert s4_g06_binding([], [], False, True) == {"bound": [], "unbound": [], "experiment_rebound": []}
    assert s4_g06_binding([], [], False, False) == {"bound": [], "unbound": []}


def test_the_quote_audit_never_counts_an_experiment_copy_quotable():
    s1, a, x = "1" * 64, "a" * 64, "c" * 64
    t = dict(_mark(_dt("d1", s1, x), a), quoting_permitted=False)
    out = quote_permission_audit([t], [], [_adm("A1", "d1", s1, a)], None, experiment=True)
    assert out["bound_copies"] == 1 and out["v1_quoting"] == {"NOT_PERMITTED": 1} and out["quote_permission_conflict"] == 0


# ------------------------------------------------------------------------------------------------ S5 (gate C)

def _mark_on_disk(gdir, g06):
    p = gdir / "records" / "derived_text.jsonl"
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x]
    a = next(t for t in rows if t["doc_id"] == cc.DOC_A)
    a["pipeline"]["tools"] = {tc.C16_EXPERIMENT_TOOL: tc.C16_EXPERIMENT_VALUE, tc.C16_EXPERIMENT_G06_TOOL: g06}
    p.write_text("".join(json.dumps(t) + "\n" for t in rows), encoding="utf-8")


def test_s5_accepts_a_marked_correction_only_for_an_experiment_development_import(bound_site):
    hn, gdir = bound_site
    g06 = cc.h(hn.cp.a_text)
    _substitute_on_disk(hn, gdir)
    _mark_on_disk(gdir, g06)
    assert site_g06_binding(gdir, True) == {"checked": 1, "issues": [], "experiment_rebound": 1}
    assert [i["doc_id"] for i in site_g06_binding(gdir)["issues"]] == [cc.DOC_A]          # not an experiment build
    gen = json.loads((gdir / "generation.json").read_text(encoding="utf-8"))
    (gdir / "generation.json").write_text(json.dumps(dict(gen, import_mode="production")), encoding="utf-8")
    assert [i["doc_id"] for i in site_g06_binding(gdir, True)["issues"]] == [cc.DOC_A]    # production import


def test_s5_refuses_a_marker_naming_another_derivative_or_a_swapped_file(bound_site):
    hn, gdir = bound_site
    sha = _substitute_on_disk(hn, gdir)
    _mark_on_disk(gdir, "b" * 64)
    assert [i["doc_id"] for i in site_g06_binding(gdir, True)["issues"]] == [cc.DOC_A]
    _mark_on_disk(gdir, cc.h(hn.cp.a_text))
    f = gdir / "derived" / f"{sha}.txt"
    f.write_bytes(b"[[page 1]]\nother\n")
    assert [i["doc_id"] for i in site_g06_binding(gdir, True)["issues"]] == [cc.DOC_A]


def test_build_and_importer_markers_agree():
    from mimamsa_importer import c16
    assert (c16.C16_EXPERIMENT_TOOL, c16.C16_EXPERIMENT_G06_TOOL, c16.C16_EXPERIMENT_VALUE, c16.EXPERIMENT_MARK) == \
        (tc.C16_EXPERIMENT_TOOL, tc.C16_EXPERIMENT_G06_TOOL, tc.C16_EXPERIMENT_VALUE, tc.EXPERIMENT_MARK)
