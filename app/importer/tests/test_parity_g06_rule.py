"""Corrective package 4.4 (V3 successor, 2026-12-14): the versioned G06 expected-difference rule of the S4-02 parity
oracle (mimamsa_importer.parity.G06_RULE). The frozen S3-A reference is unchanged and keeps serving a copy whose served
derivative is not the G06-bound selection; the streaming importer quarantines it (V3A-02). The rule accepts exactly
that difference and nothing else. Synthetic bytes only (app/importer/c16_cases.py)."""
from __future__ import annotations

import copy
import dataclasses
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

import c16_cases as cc  # noqa: E402
from mimamsa_importer import configure_site, import_release, parity, reference_s3a  # noqa: E402
from test_v3a02_g06_binding import _bundle  # noqa: E402


def _pair(tmp_path, substitute=True, pages=None):
    """(reference ImportResult dict, streaming dict, reference tree, streaming tree) for one bundle, imported by both."""
    hn = cc.C16Harness(tmp_path / "work")
    if pages is None:
        b, _ = _bundle(hn, substitute=substitute)
    else:
        cp = hn.cp
        bound = cp.a_text
        files, arts, _, _ = cc.exchange(cp)
        cp.a_pages = cp.a_pages[:1]
        cp.a_text = cc.derivative_text(cp.a_pages)
        b = hn.bundle(exchange_files=files, artefacts=arts, extra={f"text/{cc.h(bound)}.txt": (bound, "text")})
    site, ref_site = tmp_path / "site", tmp_path / "ref-site"
    configure_site(site, exclusion_channel="none")
    shutil.copytree(site, ref_site)
    kw = dict(trusted_public_key=hn.pub, mode="development", register=cc.REGISTER, exclusions=None)
    ref = reference_s3a.import_release(b, ref_site, **kw)
    new = import_release(b, site, **kw)
    ta, tb = parity._tree(ref_site), parity._tree(site)
    for t in (ta, tb):
        if t.get("SITE_OPERATION.lock") == b"":
            del t["SITE_OPERATION.lock"]
    return dataclasses.asdict(ref), dataclasses.asdict(new), ta, tb


def _problems(a, b, ta, tb):
    q, problems = parity._q_copies(a, b)
    if problems:
        return q, problems
    problems = parity._g06_result(a, b, q)
    return q, problems or parity._g06_tree(ta, tb, q)


@pytest.fixture
def substituted(tmp_path):
    return _pair(tmp_path)


def test_the_rule_explains_exactly_the_substituted_ocr_selection(substituted):
    q, problems = _problems(*substituted)
    assert problems == [] and [d for d, _ in q] == [cc.DOC_A]


def test_the_rule_explains_exactly_the_dropped_page_selection(tmp_path):
    q, problems = _problems(*_pair(tmp_path, pages="one page dropped"))
    assert problems == [] and [d for d, _ in q] == [cc.DOC_A]


def test_the_bound_control_needs_no_rule(tmp_path):
    a, b, ta, tb = _pair(tmp_path, substitute=False)
    assert a == b and ta == tb


def test_parity_records_each_application(tmp_path, monkeypatch):
    monkeypatch.setattr(parity, "APPLIED", [])
    monkeypatch.setenv("MIMAMSA_IMPORTER_PARITY", "1")
    hn = cc.C16Harness(tmp_path / "work")
    b, _ = _bundle(hn, substitute=True)
    r = hn.run(b, tmp_path / "site")
    assert r.activated
    assert parity.APPLIED == [{"rule": parity.G06_RULE, "copies": [(cc.DOC_A, cc.h(hn.cp.a))]}]


# ------------------------------------------------------------------ the rule rejects anything else
def _mut(substituted, fn):
    a, b, ta, tb = copy.deepcopy(substituted)
    fn(a, b, ta, tb)
    return _problems(a, b, ta, tb)[1]


def test_an_extra_result_difference_is_rejected(substituted):
    assert _mut(substituted, lambda a, b, ta, tb: b["verified"]["documents"].append("syn-extra-doc"))
    assert _mut(substituted, lambda a, b, ta, tb: b.__setitem__("quarantined", ["syn-extra"]))


def test_a_quarantined_copy_still_served_is_rejected(substituted):
    def served(a, b, ta, tb):
        c = next(c for c in b["c16"]["copies"] if c["doc_id"] == cc.DOC_A)
        c["served"] = True
    assert _mut(substituted, served)


def test_a_g06_code_without_the_transition_is_rejected(substituted):
    def other(a, b, ta, tb):
        c = next(c for c in b["c16"]["copies"] if c["doc_id"] != cc.DOC_A)
        c["codes"] = sorted({*c["codes"], parity.G06_CODE})
    assert _mut(substituted, other)


def _gen_key(t):
    return next(k for k in t if k.endswith("/generation.json"))


def test_a_quarantined_copy_on_a_serving_surface_is_rejected(substituted):
    def serve(a, b, ta, tb):
        k = _gen_key(tb)
        g = json.loads(tb[k])
        g["servable"]["documents"].insert(0, cc.DOC_A)
        tb[k] = json.dumps(g).encode()
    assert _mut(substituted, serve)


def test_a_quarantined_copy_on_a_held_surface_is_rejected(substituted):
    def hold(a, b, ta, tb):
        k = _gen_key(tb)
        g = json.loads(tb[k])
        sha = next(c["sha256"] for c in b["c16"]["copies"] if c["doc_id"] == cc.DOC_A)
        g["held_copies"] = [sha]
        tb[k] = json.dumps(g).encode()
    assert _mut(substituted, hold)


def test_an_extra_or_changed_site_file_is_rejected(substituted):
    assert _mut(substituted, lambda a, b, ta, tb: tb.__setitem__("syn-extra.json", b"{}"))
    def change(a, b, ta, tb):
        k = next(k for k in tb if k.endswith(".txt") and k in ta)
        tb[k] = tb[k] + b"x"
    assert _mut(substituted, change)


def test_a_receipt_of_a_still_served_copy_may_not_disappear(substituted):
    def drop(a, b, ta, tb):
        ta["generations/x/registers/receipts/" + "0" * 64 + ".json"] = b"{}"   # not explained by the quarantine
    assert _mut(substituted, drop)


# ------------------------------------------------------------------ residual corrective (rule version 2)
# Independent review 2026-12-14 (b83b8973): the version-1 comparator accepted five adverse modifications of the actual
# paired outputs. Each is replayed here on the genuine streaming site and must now be rejected; the genuine site still
# passes. The sweep tests state the invariant independently of the five cases: the rule accepts exactly ONE site.

def _gen(t):
    return next(k.rsplit("/", 1)[0] + "/" for k in t if k.endswith("/generation.json"))


def _tree_problems(substituted, tb):
    a, b, ta, _ = substituted
    q, problems = parity._q_copies(a, b)
    assert problems == []
    return parity._g06_tree(ta, tb, q)


def test_genuine_site_passes_the_current_rule_version(substituted):
    assert parity.G06_RULE == "c16-g06-expected-difference/3"   # version 3: per-document withdrawal, candidates
    a, b, ta, tb = substituted
    assert _tree_problems(substituted, dict(tb)) == [] and parity._g06_digest(b, tb) == []


@pytest.mark.parametrize("rel", ["C16_DECISION_INDEX.json", "{g}c16/verdicts.json", "{g}c16/resolved_receipts.json",
                                 "{g}registers/source_accounting.site.json"],
                         ids=["restored_decision_eligibility", "unchanged_verdicts", "stale_resolved_receipts",
                              "unchanged_incorrect_accounting"])
def test_codex_adverse_reference_content_kept_is_rejected(substituted, rel):
    _, _, ta, tb = substituted
    k = rel.format(g=_gen(ta))
    assert ta[k] != tb[k]
    tb = dict(tb, **{k: ta[k]})          # the streaming site keeps the reference's (pre-quarantine) content
    assert any(k in p for p in _tree_problems(substituted, tb))


def test_codex_adverse_unchanged_accounting_in_the_result_is_rejected(substituted):
    a, b, _, _ = substituted
    q, _ = parity._q_copies(a, b)
    b = copy.deepcopy(b)
    b["c16"]["accounting"] = copy.deepcopy(a["c16"]["accounting"])
    assert "the C16 accounting is not the reference narrowed by the quarantined copies" in parity._g06_result(a, b, q)


def _share_derivative(ta, tb):
    """Add, to BOTH sites, a surviving document row that references the quarantined copy's derivative text."""
    g = _gen(ta)
    rel = g + "records/derived_text.jsonl"
    removed = sorted(k for k in ta if k.startswith(g + "derived/") and k not in tb)
    assert len(removed) == 1
    sha = removed[0].rsplit("/", 1)[1][:-4]
    row = json.dumps({"doc_id": "zz-synthetic-surviving-doc", "text_sha256": sha}, sort_keys=True).encode() + b"\n"
    return dict(ta, **{rel: ta[rel] + row}), dict(tb, **{rel: tb[rel] + row}), removed[0]


def test_codex_adverse_shared_derivative_removed_is_rejected(substituted):
    a, b, ta, tb = substituted
    ta, tb, k = _share_derivative(ta, tb)
    q, _ = parity._q_copies(a, b)
    problems = parity._g06_tree(ta, tb, q)
    assert any(k in p for p in problems)


def test_shared_derivative_kept_is_the_positive_control(substituted):
    a, b, ta, tb = substituted
    ta, tb, k = _share_derivative(ta, tb)
    tb[k] = ta[k]
    q, _ = parity._q_copies(a, b)
    assert parity._g06_tree(ta, tb, q) == []


def test_invariant_every_single_file_mutation_is_rejected(substituted):
    """Exactly one streaming site satisfies the rule: reverting, deleting or corrupting ANY file of the genuine
    streaming site, or restoring any file the quarantine removed, is rejected."""
    _, _, ta, tb = substituted
    mutations = []
    for k, v in tb.items():
        mutations.append((f"delete {k}", {x: y for x, y in tb.items() if x != k}))
        if v != b"<dir>":
            mutations.append((f"corrupt {k}", dict(tb, **{k: v + b" "})))
        if k in ta and ta[k] != v:
            mutations.append((f"revert {k}", dict(tb, **{k: ta[k]})))
    for k in set(ta) - set(tb):
        mutations.append((f"restore {k}", dict(tb, **{k: ta[k]})))
    assert len(mutations) > 20
    accepted = [name for name, t in mutations if not _tree_problems(substituted, t)]
    assert accepted == []


def test_invariant_result_level_digest_binds_the_streaming_accounting(substituted):
    _, b, _, tb = substituted
    b = copy.deepcopy(b)
    b["c16"]["accounting_digests"]["site_sha256"] = "0" * 64
    assert parity._g06_digest(b, tb) != []
