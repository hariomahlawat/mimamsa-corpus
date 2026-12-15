"""V3A-02 (P1): G06 must bind the derivative the site actually serves, end to end through a SIGNED bundle.

Adverse case: a producer issues a correctly signed development bundle whose C16 exchange, receipts and G06 receipt are
all valid (G06 verified the native text, and those bytes are shipped and re-verified by the site), while the v1 layer
selects a different, page-OCR-style text for the same copy. That is the WP-2 shape of 95dfc4c6 (113 copies). The
import must quarantine the copy (C16_SERVED_TEXT_NOT_G06_BOUND, IR-1) and nothing about it may become servable:
document, derived text, held copy or citation target. Positive controls: the same construction with the bound text
selected is served.

Synthetic bytes only (app/importer/c16_cases.py).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import pytest  # noqa: E402

import c16_cases as cc  # noqa: E402
from mimamsa_importer import active_generation, held_copies, servable  # noqa: E402


def _ocr_pages(cp: cc.Corpus) -> list[str]:
    # same page count and layout, OCR-style character errors: a plausible "other OCR file" for the same copy
    return [p.replace("section", "sect1on").replace("Army", "Arrny") for p in cp.a_pages]


def _bundle(hn: cc.C16Harness, *, substitute: bool):
    """Exchange first (its G06 receipt binds cp.a_text), then the v1 layer's selection. The G06-verified derivative
    is shipped as a C16 derivative (text/<sha256>.txt, as the build ships it) so every receipt resolves."""
    cp = hn.cp
    bound = cp.a_text
    files, arts, _, adms = cc.exchange(cp)
    g06 = next(g for a in adms if a["subject"]["doc_id"] == cc.DOC_A for g in a["gates"]
               if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED")["receipt"]["derivative_sha256"]
    assert g06 == cc.h(bound)
    if substitute:
        cp.a_pages = _ocr_pages(cp)
        cp.a_text = cc.derivative_text(cp.a_pages)
        assert cc.h(cp.a_text) != g06
    return hn.bundle(exchange_files=files, artefacts=arts, extra={f"text/{g06}.txt": (bound, "text")}), g06


def _copy(r, doc_id):
    return next(c for c in r.c16["copies"] if c["doc_id"] == doc_id)


def test_signed_bundle_with_substituted_ocr_selection_is_quarantined(tmp_path):
    hn = cc.C16Harness(tmp_path / "work")
    site = tmp_path / "site"
    b, g06 = _bundle(hn, substitute=True)
    served_sha = cc.h(hn.cp.a_text)
    r = hn.run(b, site)
    assert r.activated, r.refused_reasons                 # the signature and every receipt are valid: not a refusal
    a = _copy(r, cc.DOC_A)
    assert a["outcome"] == "QUARANTINED" and not a["served"]
    assert "C16_SERVED_TEXT_NOT_G06_BOUND" in a["codes"]
    assert cc.DOC_A not in r.verified["documents"]
    assert not any(d.startswith(cc.DOC_A + "@") for d in r.verified["derived_text"])
    # nothing about the copy is servable, held or citable on the site
    assert not servable(site, "documents", cc.DOC_A, exclusions=None)
    gen = active_generation(site)
    assert [cc.DOC_A, cc.h(hn.cp.a)] in gen["c16"]["denied"]
    assert [cc.DOC_A, cc.h(hn.cp.a)] not in gen["c16"]["served_copies"]
    assert cc.h(hn.cp.a) not in set(held_copies(site))
    assert all(not k.startswith(cc.DOC_A + "@") for k in gen["item_document"]["derived_text"])
    # the unverified bytes are never named as a served/verified derivative anywhere in the generation record
    assert served_sha not in json.dumps(gen["servable"]) and served_sha not in json.dumps(gen["item_document"])
    # the site's own accounting narrows the declaration (declared served, site quarantined)
    gdir = site / "generations" / gen["release_id"]
    acct = json.loads((gdir / "registers" / "source_accounting.site.json").read_text(encoding="utf-8"))
    c16src = next(s for s in acct["sources"] if s["path"] == "C16")
    assert c16src["served"] == 0 and c16src["not_served_reasons"].get("SITE_QUARANTINED") == 1


def test_positive_the_bound_selection_is_served(tmp_path):
    hn = cc.C16Harness(tmp_path / "work")
    site = tmp_path / "site"
    b, g06 = _bundle(hn, substitute=False)
    r = hn.run(b, site)
    assert r.activated, r.refused_reasons
    a = _copy(r, cc.DOC_A)
    assert a["outcome"] == "ELIGIBLE" and a["served"] and "C16_SERVED_TEXT_NOT_G06_BOUND" not in a["codes"]
    assert servable(site, "documents", cc.DOC_A, exclusions=None)
    gen = active_generation(site)
    gdir = site / "generations" / gen["release_id"]
    dt = [json.loads(x) for x in (gdir / "records" / "derived_text.jsonl").read_text(encoding="utf-8").splitlines() if x]
    a_dt = [t for t in dt if t["doc_id"] == cc.DOC_A]
    assert [t["text_sha256"] for t in a_dt] == [g06]
    assert hashlib.sha256((gdir / "derived" / f"{g06}.txt").read_bytes()).hexdigest() == g06


@pytest.mark.parametrize("pages", ["one page dropped", "extra page"])
def test_substituted_selection_with_other_page_layout_is_never_served(tmp_path, pages):
    """Other substitutions of the selected text (different unit structure): the substituted text is never served.
    A dropped page is a well-formed v1 text, so the copy is quarantined (IR-1). An extra page is not a physical page of
    the original, so the v1 text check already refuses that derivative; the copy then serves no text at all (nothing
    to bind), never the substituted one."""
    hn = cc.C16Harness(tmp_path / "work")
    cp = hn.cp
    bound = cp.a_text
    files, arts, _, _ = cc.exchange(cp)
    cp.a_pages = cp.a_pages[:1] if pages == "one page dropped" else cp.a_pages + ["Synthetic extra page."]
    cp.a_text = cc.derivative_text(cp.a_pages)
    b = hn.bundle(exchange_files=files, artefacts=arts, extra={f"text/{cc.h(bound)}.txt": (bound, "text")})
    r = hn.run(b, tmp_path / "site")
    assert r.activated, r.refused_reasons
    assert not any(d.startswith(cc.DOC_A + "@") for d in r.verified["derived_text"])
    if pages == "one page dropped":
        assert cc.DOC_A not in r.verified["documents"]
        assert "C16_SERVED_TEXT_NOT_G06_BOUND" in _copy(r, cc.DOC_A)["codes"] and not _copy(r, cc.DOC_A)["served"]
    else:
        assert any(u["kind"] == "derived_text" and u["id"].startswith(cc.DOC_A + "@") for u in r.unresolved)
