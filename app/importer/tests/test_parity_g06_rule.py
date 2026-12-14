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
