"""R2-B1 (owner decisions B1 and B8, 2026-12-10), build side: S4's audit of the application's quotation gate.
A G06-bound copy whose v1 derived_text flag permits quotation while its identity does not affirmatively permit it
(denies, missing, non-boolean, or no declared derivative for the bound text) is a QUOTE_PERMISSION_CONFLICT; copies
whose completeness is not COMPLETE on every signal are counted as not established. Synthetic records only."""
from __future__ import annotations

import sys
from pathlib import Path

KBUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KBUILD))
import mimamsa_kbuild  # noqa: E402,F401  (sets the contract and importer paths)
from mimamsa_kbuild.release import _identity_quoting, quote_permission_audit  # noqa: E402

G06 = "G06_TEXT_DERIVATIVE_VERIFIED"


def _adm(aid, doc, sha, der):
    return {"admission_id": aid, "subject": {"doc_id": doc, "source_copy_sha256": sha}, "application_eligible": True,
            "supersedes_admission_id": None, "gates": [{"gate_id": G06, "receipt": {"derivative_sha256": der}}]}


def _dt(doc, sha, text_sha, q):
    return {"doc_id": doc, "source_copy_sha256": sha, "text_sha256": text_sha, "quoting_permitted": q}


def _ident(doc, sha, der, *, re_q=True, der_q=True, completeness="COMPLETE"):
    return {"doc_id": doc, "source_copy": {"sha256": sha}, "representation": {"completeness": completeness},
            "research_eligibility": {"quoting_permitted": re_q},
            "text_derivatives": [{"derivative_text_sha256": der, "quoting_permitted": der_q}]}


def _doc(doc, sha, completeness):
    return {"doc_id": doc, "source_copy": {"sha256": sha, "completeness": completeness}}


def test_identity_quoting_rule():
    a = "a" * 64
    assert _identity_quoting(_ident("d", "1" * 64, a), a) == "PERMITTED"
    assert _identity_quoting(_ident("d", "1" * 64, a, der_q=False), a) == "NOT_PERMITTED"     # the 763 shape
    assert _identity_quoting(_ident("d", "1" * 64, a, re_q=False), a) == "NOT_PERMITTED"
    assert _identity_quoting(None, a) == "UNKNOWN"
    assert _identity_quoting(_ident("d", "1" * 64, a, der_q="yes"), a) == "UNKNOWN"
    assert _identity_quoting(_ident("d", "1" * 64, a), "b" * 64) == "UNKNOWN"               # no derivative for the text


def test_audit_counts_conflicts_and_completeness():
    s = [str(i) * 64 for i in range(1, 7)]
    a = "a" * 64
    adms = [_adm(f"A{i}", f"d{i}", s[i - 1], a) for i in range(1, 7)]
    dts = [_dt("d1", s[0], a, True),      # conflict: identity derivative denies (the 763 shape)
           _dt("d2", s[1], a, True),      # conflict: no identity at all (missing)
           _dt("d3", s[2], a, True),      # fully permitted control, completeness established: quotable
           _dt("d4", s[3], a, False),     # OCR: v1 refuses; not a conflict
           _dt("d5", s[4], a, True),      # permitted but completeness NOT_CHECKED (B8)
           _dt("d6", s[5], a, True)]      # permitted; identity completeness undetermined (B8)
    ids = [_ident("d1", s[0], a, der_q=False), _ident("d3", s[2], a), _ident("d4", s[3], a, der_q=False),
           _ident("d5", s[4], a, completeness="NOT_CHECKED"), _ident("d6", s[5], a, completeness="UNDETERMINED")]
    docs = [_doc("d1", s[0], "COMPLETE"), _doc("d2", s[1], "COMPLETE"), _doc("d3", s[2], "COMPLETE"),
            _doc("d4", s[3], "COMPLETE"), _doc("d5", s[4], "NOT_CHECKED"), _doc("d6", s[5], "COMPLETE")]
    out = quote_permission_audit(dts, ids, adms, docs)
    assert out["bound_copies"] == 6
    assert out["quote_permission_conflict"] == 2
    assert [c["doc_id"] for c in out["conflict_copies"]] == ["d1", "d2"]
    assert {c["doc_id"]: c["identity_quoting"] for c in out["conflict_copies"]} == {"d1": "NOT_PERMITTED", "d2": "UNKNOWN"}
    assert out["identity_quoting"] == {"NOT_PERMITTED": 2, "PERMITTED": 3, "UNKNOWN": 1}
    assert out["identity_completeness"] == {"COMPLETE": 3, "NOT_CHECKED": 1, "UNDETERMINED": 1, "UNKNOWN": 1}
    assert out["v1_completeness"] == {"COMPLETE": 5, "NOT_CHECKED": 1}
    assert out["quotable_after_gate"] == 1                     # only the control d3


def test_route_b_shape_refuses_every_pdf_text_copy():
    """The route-B producer (P2/build_route_b.py) declares every identity derivative and research_eligibility
    quoting_permitted=False with completeness NOT_CHECKED; every v1-quotable bound copy is therefore a conflict and
    nothing stays quotable."""
    a = "a" * 64
    n_text, n_ocr = 7, 3
    adms, dts, ids, docs = [], [], [], []
    for i in range(n_text + n_ocr):
        sha = f"{i:064x}"
        adms.append(_adm(f"A{i}", f"d{i}", sha, a))
        dts.append(_dt(f"d{i}", sha, a, i < n_text))
        ids.append(_ident(f"d{i}", sha, a, re_q=False, der_q=False, completeness="NOT_CHECKED"))
        docs.append(_doc(f"d{i}", sha, "NOT_CHECKED"))
    out = quote_permission_audit(dts, ids, adms, docs)
    assert out["quote_permission_conflict"] == n_text
    assert out["quotable_after_gate"] == 0
    assert out["identity_completeness"] == {"NOT_CHECKED": n_text + n_ocr}
