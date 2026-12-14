"""Integrity boundary closure (2026-12-14), G06 parity rule version 3: candidates and per-document withdrawal.

Independent review fee5c008 (3.3) showed that rule version 2 rejected the genuine streaming output of a signed bundle
whose G06-quarantined document carries a candidate, and accepted the output with that candidate kept servable. The
governing invariant, stated independently of that case: the quarantine of a copy withdraws a DOCUMENT from service only
when it removes that document's last servable copy, and a withdrawn document's candidates leave every serving surface
(verified/servable candidates, item_document, candidate_evidence, records/candidates.jsonl); candidates, derivatives
and receipts of independently eligible documents and copies are preserved. The rule accepts exactly the one site the
importer produces.

The fixtures are REAL signed synthetic bundles imported by both the frozen S3-A reference and the streaming importer
(app/importer/c16_cases.py), not edited trees:
  - `candidate`: the Fable G3 shape (one served copy, G06-quarantined, carrying a candidate);
  - `multi`: two served governed copies (A quarantined by G06, B served), a candidate on each document, and A's
    served derivative byte-identical to B's (one shared derivative file).
Synthetic invented bytes only."""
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
from test_v3a02_g06_binding import _ocr_pages  # noqa: E402


def _candidate(cid, doc, copy_sha):
    return {"contract_version": "1.0.0", "record_kind": "candidate", "candidate_id": cid, "candidate_type": "graph_edge",
            "source_doc_id": doc, "anchors": [{"source_copy_sha256": copy_sha, "page": 1}],
            "extractor": {"name": "synthetic-extract", "version": "0.0.1", "artefact_commit": "a" * 40, "author_id": "syn-author"},
            "status": "AUTOMATED_CANDIDATE_NOT_VERIFIED", "capability_restriction": "NON_OPERATIONAL_RESEARCH_ONLY",
            "evaluation_ref": None,
            "payload": {"relation": "CITES_JUDGMENT", "source_node": "JUD:synthetic",
                        "target": {"resolved": False, "node_id": None, "raw_reference": "Synthetic v. Invented"},
                        "confidence": "extracted", "has_legal_effect": False, "evidence_text": "synthetic"}}


def _import_both(tmp_path, hn, b):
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


def _build(tmp_path, *, second_served: bool, shared_derivative: bool, candidates_on=("A",)):
    hn = cc.C16Harness(tmp_path / "work")
    cp = hn.cp
    bound = cp.a_text                               # A's G06 receipt binds this; the v1 layer serves a substitute
    sub_pages = _ocr_pages(cp)
    sub = cc.derivative_text(sub_pages)
    b_pages = ["Synthetic held writ petition text."]
    if shared_derivative:                           # B's own (G06-bound) derivative is byte-identical to A's substitute
        cp.b = cc.pdf(2, "b01-second-served")
        cp.b_text, b_pages = sub, sub_pages

    def mutate(ids, pop):
        if shared_derivative:
            ids["B"] = cc.identity(cc.DOC_B, cp.b, mime="application/pdf", fmt="PDF", pages=2, pagination="PHYSICAL_PAGES",
                                   rep=cc.native_rep(), derivs=[cc.deriv(cc.DOC_B, cp.b_text, 2)], images=[],
                                   research=cc._research("ELIGIBLE_FULL", True, True, False, True, ["TEXT_RELIABLE_NATIVE"]),
                                   history_outputs=[cc.h(cp.b_text)])
    files, arts, _, _ = cc.exchange(cp, held=() if second_served else ("B",), mutate=mutate)
    cp.a_pages, cp.a_text = sub_pages, sub
    docs = [cc.v1_doc(cp.a, cc.DOC_A, pages=2), cc.v1_doc(cp.b, cc.DOC_B, pages=2 if shared_derivative else 1),
            cc.v1_doc(cp.c, cc.DOC_C, mime="text/plain"), cc.v1_doc(cp.d, cc.DOC_D, mime="text/plain", hf=False),
            cc.v1_doc(cp.f, cc.DOC_F, mime="text/plain")]
    extra_derived = [cc.v1_derived(cc.DOC_B, cc.h(cp.b), cp.b_text, "text/b.txt", b_pages)] if second_served else []
    owners = {"A": (cc.DOC_A, cc.h(cp.a)), "B": (cc.DOC_B, cc.h(cp.b))}
    cands = [_candidate(f"syn:edge:{k.lower()}-001", *owners[k]) for k in candidates_on]
    b = hn.bundle(exchange_files=files, artefacts=arts, docs=docs, extra={f"text/{cc.h(bound)}.txt": (bound, "text")},
                  extra_derived=extra_derived, candidates=cands)
    return _import_both(tmp_path, hn, b) + (hn,)


@pytest.fixture(scope="module")
def candidate(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("g06c"), second_served=False, shared_derivative=False)


@pytest.fixture(scope="module")
def multi(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("g06m"), second_served=True, shared_derivative=True, candidates_on=("A", "B"))


def _gen(t):
    return next(k.rsplit("/", 1)[0] + "/" for k in t if k.endswith("/generation.json"))


def _check(pair, *, b=None, tb=None):
    a, b0, ta, tb0, _ = pair
    return parity.g06_problems(a, b0 if b is None else b, ta, tb0 if tb is None else tb)[1]


# ------------------------------------------------------------------ the fixtures are what they claim (importer facts)

def test_fixture_candidate_quarantined_document_carries_a_candidate(candidate):
    a, b, ta, tb, _ = candidate
    assert a["verified"]["candidates"] == ["syn:edge:a-001"] and b["verified"]["candidates"] == []
    assert parity.withdrawn_documents(a, parity._q_copies(a, b)[0]) == {cc.DOC_A}


def test_fixture_multi_has_two_served_copies_a_shared_derivative_and_two_candidates(multi):
    a, b, ta, tb, hn = multi
    served = {c["doc_id"] for c in a["c16"]["copies"] if c["served"]}
    assert {cc.DOC_A, cc.DOC_B} <= served                                    # reference serves both governed copies
    q, problems = parity._q_copies(a, b)
    assert problems == [] and q == {(cc.DOC_A, cc.h(hn.cp.a))}               # the streaming importer quarantines A only
    assert sorted(a["verified"]["candidates"]) == ["syn:edge:a-001", "syn:edge:b-001"]
    assert b["verified"]["candidates"] == ["syn:edge:b-001"]                 # B's candidate is preserved by the importer
    g = _gen(ta)
    shared = f"{g}derived/{cc.h(hn.cp.a_text)}.txt"
    assert shared in ta and shared in tb                                     # A's served text == B's: the file stays
    rows = [r for r in parity._jsonl(ta[g + "records/derived_text.jsonl"]) if r["text_sha256"] == cc.h(hn.cp.a_text)]
    assert {r["doc_id"] for r in rows} == {cc.DOC_A, cc.DOC_B}


# ------------------------------------------------------------------ positive controls (the genuine output is accepted)

def test_genuine_candidate_withdrawal_is_accepted(candidate):
    assert _check(candidate) == []


def test_genuine_multi_copy_output_is_accepted(multi):
    assert _check(multi) == []


def test_checked_hook_applies_version_3_on_the_real_bundle(tmp_path, monkeypatch):
    """End to end through the MIMAMSA_IMPORTER_PARITY hook (the importer's own call of `parity.checked`)."""
    monkeypatch.setenv("MIMAMSA_IMPORTER_PARITY", "1")
    before = len(parity.APPLIED)
    pair = _build(tmp_path, second_served=True, shared_derivative=True, candidates_on=("A", "B"))
    assert pair[1]["activated"]                                   # the streaming import (under the hook) was accepted
    assert len(parity.APPLIED) == before + 1
    assert parity.APPLIED[-1] == {"rule": "c16-g06-expected-difference/3", "copies": [(cc.DOC_A, cc.h(pair[4].cp.a))]}


# ------------------------------------------------------------------ adverse controls

def _keep_candidate_servable(a, b, ta, tb, cid):
    """The streaming site keeps the withdrawn candidate on every serving surface (Fable G3 adverse)."""
    g = _gen(ta)
    b2, tb2 = copy.deepcopy(b), dict(tb)
    b2["verified"]["candidates"] = sorted({*b["verified"]["candidates"], cid})
    tb2[g + "records/candidates.jsonl"] = ta[g + "records/candidates.jsonl"]
    ga, j = json.loads(ta[g + "generation.json"]), json.loads(tb[g + "generation.json"])
    j["servable"]["candidates"] = ga["servable"]["candidates"]
    j["item_document"]["candidates"] = ga["item_document"]["candidates"]
    j["candidate_evidence"] = ga["candidate_evidence"]
    tb2[g + "generation.json"] = parity._serializer(tb[g + "generation.json"], "json")(j)
    return b2, tb2


def test_fable_g3_adverse_candidate_kept_servable_is_rejected(candidate):
    a, b, ta, tb, _ = candidate
    b2, tb2 = _keep_candidate_servable(a, b, ta, tb, "syn:edge:a-001")
    assert _check(candidate, b=b2, tb=tb2)


@pytest.mark.parametrize("surface", ["result", "records", "servable", "item_document", "candidate_evidence"])
def test_withdrawn_candidate_kept_on_any_single_surface_is_rejected(multi, surface):
    a, b, ta, tb, _ = multi
    g = _gen(ta)
    b2, tb2 = copy.deepcopy(b), dict(tb)
    if surface == "result":
        b2["verified"]["candidates"] = sorted(a["verified"]["candidates"])
    elif surface == "records":
        tb2[g + "records/candidates.jsonl"] = ta[g + "records/candidates.jsonl"]
    else:
        ga, j = json.loads(ta[g + "generation.json"]), json.loads(tb[g + "generation.json"])
        if surface == "candidate_evidence":
            j["candidate_evidence"] = ga["candidate_evidence"]
        else:
            j[surface]["candidates"] = ga[surface]["candidates"]
        tb2[g + "generation.json"] = parity._serializer(tb[g + "generation.json"], "json")(j)
    assert _check(multi, b=b2, tb=tb2)


@pytest.mark.parametrize("surface", ["result", "records", "servable", "item_document", "candidate_evidence"])
def test_preserved_candidate_of_the_eligible_document_may_not_be_withdrawn(multi, surface):
    a, b, ta, tb, _ = multi
    g = _gen(ta)
    b2, tb2 = copy.deepcopy(b), dict(tb)
    if surface == "result":
        b2["verified"]["candidates"] = []
    elif surface == "records":
        ser = parity._serializer(tb[g + "records/candidates.jsonl"], "jsonl")
        tb2[g + "records/candidates.jsonl"] = ser([])
    else:
        j = json.loads(tb[g + "generation.json"])
        if surface == "candidate_evidence":
            j["candidate_evidence"] = {}
        elif surface == "servable":
            j["servable"]["candidates"] = []
        else:
            j["item_document"]["candidates"] = {}
        tb2[g + "generation.json"] = parity._serializer(tb[g + "generation.json"], "json")(j)
    assert _check(multi, b=b2, tb=tb2)


def test_shared_derivative_removed_while_the_eligible_copy_references_it_is_rejected(multi):
    a, b, ta, tb, hn = multi
    g = _gen(ta)
    tb2 = dict(tb)
    tb2.pop(f"{g}derived/{cc.h(hn.cp.a_text)}.txt")
    assert _check(multi, tb=tb2)


def test_eligible_document_withdrawn_with_the_quarantined_one_is_rejected(multi):
    a, b, ta, tb, _ = multi
    b2 = copy.deepcopy(b)
    b2["verified"]["documents"] = [d for d in b["verified"]["documents"] if d != cc.DOC_B]
    assert _check(multi, b=b2)


def test_eligible_copy_receipts_must_stay(multi):
    a, b, ta, tb, _ = multi
    g = _gen(ta)
    rr = json.loads(tb[g + "c16/resolved_receipts.json"])
    lst = rr["receipts"] if isinstance(rr, dict) else rr
    keep = [r for r in lst if r["doc_id"] != cc.DOC_B]
    assert len(keep) < len(lst)
    tb2 = dict(tb)
    tb2[g + "c16/resolved_receipts.json"] = parity._serializer(tb[g + "c16/resolved_receipts.json"], "json")(
        dict(rr, receipts=keep) if isinstance(rr, dict) else keep)
    assert _check(multi, tb=tb2)


def test_unexpected_accounting_digest_key_is_rejected(multi):
    a, b, ta, tb, _ = multi
    b2 = copy.deepcopy(b)
    b2["c16"]["accounting_digests"]["syn_extra"] = "0" * 64
    assert _check(multi, b=b2) == ["c16.accounting_digests does not carry exactly the reference's keys"]
    b3 = copy.deepcopy(b)
    b3["c16"]["accounting_digests"].pop("declared_sha256")
    assert _check(multi, b=b3)


@pytest.mark.parametrize("bad", [None, "x", [1], [{"doc_id": 1, "sha256": "s", "codes": []}], {"a": 1}])
def test_malformed_copies_are_reported_not_raised(multi, bad):
    a, b, ta, tb, _ = multi
    b2 = copy.deepcopy(b)
    b2["c16"]["copies"] = bad
    assert _check(multi, b=b2) == ["a c16.copies value is malformed"]


# ------------------------------------------------------------------ invariant: the rule accepts exactly one site

def _variants(ta, tb):
    for k in sorted(tb):
        t = dict(tb)
        t.pop(k)
        yield f"delete {k}", t
        if tb[k] != b"<dir>":
            t = dict(tb)
            t[k] = (tb[k][:-1] + bytes([tb[k][-1] ^ 1])) if tb[k] else b"x"
            yield f"flip {k}", t
            if k in ta and ta[k] != tb[k]:
                t = dict(tb)
                t[k] = ta[k]
                yield f"revert {k}", t


@pytest.mark.parametrize("which", ["candidate", "multi"])
def test_invariant_every_single_file_change_of_the_genuine_site_is_rejected(which, candidate, multi):
    pair = {"candidate": candidate, "multi": multi}[which]
    a, b, ta, tb, _ = pair
    accepted = [name for name, t in _variants(ta, tb) if not _check(pair, tb=t)]
    assert accepted == []
