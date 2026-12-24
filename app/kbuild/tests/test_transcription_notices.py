"""An AI-transcribed page always says so; an AI review and a person's check stay separate facts."""
import contextlib
import importlib.util
import json
from pathlib import Path

import pytest

_s = importlib.util.spec_from_file_location("atn", Path(__file__).resolve().parents[3] / "tools/quotation/add_transcription_notices.py")
atn = importlib.util.module_from_spec(_s); _s.loader.exec_module(atn)

REG = {"format": "mimamsa-quotation-policy/1", "document_authorisations": [{"doc_id": "d"}], "page_restrictions": [], "page_notices": [{"doc_id": "d", "sha256": "a" * 64, "pages": [1], "notice": "A sheet is missing."}]}
COR = {"entries": [{"doc_id": "d", "page": p, "source_copy_sha256": "a" * 64, "corrected_page_text_sha256": str(p) * 64, "correction_id": f"c{p}", "supersedes": None, "approval": {"state": "EXPERIMENT"}} for p in (1, 2, 3)]}
SRV = {("d", "a" * 64, p): str(p) * 64 for p in (1, 2, 3)}
OK = {"outcome": "VERIFIED", "by": "x", "date": "2026-12-24", "evidence": "e"}


def rev(page, ai=None, person=None, text=None):
    return {"format": "mimamsa-transcription-reviews/1", "pages": [{"doc_id": "d", "page": page, "corrected_page_text_sha256": text or str(page) * 64, "ai_review": ai, "human_review": person}]}


def told(out):
    return {p: n["notice"] for n in out["page_notices"] if n["notice"] in (atn.NONE, atn.AI) for p in n["pages"]}


def test_every_page_is_marked_and_the_rest_is_unchanged():
    out = atn.build(REG, COR, SRV)
    assert told(out) == dict.fromkeys((1, 2, 3), atn.NONE)
    assert out["page_notices"][0] == REG["page_notices"][0]
    assert out["document_authorisations"] == REG["document_authorisations"] and out["format"] == REG["format"]
    assert atn.build(out, COR, SRV) == out


def test_a_general_authorisation_does_not_make_a_transcription_quotable():
    held = lambda o: sorted(r["page"] for r in o["page_restrictions"])
    assert held(atn.build(REG, COR, SRV)) == [1, 2, 3]
    assert held(atn.build(REG, COR, SRV, rev(2, ai=OK))) == [1, 2, 3]          # an AI review does not lift it
    assert held(atn.build(REG, COR, SRV, rev(2, person=OK))) == [1, 3]
    pinned = {**REG, "document_authorisations": [{"doc_id": "d", "derivative_text_sha256": "b" * 64}]}
    assert held(atn.build(pinned, COR, SRV)) == []


def test_an_ai_review_is_never_a_persons_check():
    assert told(atn.build(REG, COR, SRV, rev(2, ai=OK)))[2] == atn.AI
    assert 2 not in told(atn.build(REG, COR, SRV, rev(2, person=OK)))


@pytest.mark.parametrize("o", sorted(atn.OUTCOMES - {"VERIFIED"}))
def test_any_other_outcome_leaves_the_page_unverified(o):
    r = {**OK, "outcome": o}
    assert told(atn.build(REG, COR, SRV, rev(2, ai=r, person=r)))[2] == atn.NONE


def test_a_review_of_other_text_or_without_its_evidence_is_refused():
    with pytest.raises(SystemExit, match="REVIEW_OF_OTHER_TEXT"): atn.build(REG, COR, SRV, rev(2, person=OK, text="f" * 64))
    with pytest.raises(SystemExit, match="REVIEW_INCOMPLETE"): atn.build(REG, COR, SRV, rev(2, person={**OK, "evidence": ""}))


def test_only_the_live_correction_of_a_page_counts():
    new = {**COR["entries"][1], "correction_id": "c2b", "corrected_page_text_sha256": "e" * 64, "supersedes": "c2", "approval": {"state": "APPROVED"}}
    hist = {"entries": COR["entries"] + [new]}
    assert 2 not in told(atn.build(REG, hist, {**SRV, ("d", "a" * 64, 2): "e" * 64}, rev(2, person=OK, text="e" * 64)))
    with pytest.raises(SystemExit, match="REVIEW_OF_OTHER_TEXT"): atn.build(REG, hist, SRV, rev(2, person=OK))
    waiting = {"entries": COR["entries"] + [{**new, "approval": {"state": "PROPOSED"}}]}
    assert atn.build(REG, waiting, SRV) == atn.build(REG, COR, SRV)


def test_a_whole_page_restriction_replaces_the_pages_passage_entries():
    row = lambda p: {"doc_id": "d", "sha256": "a" * 64, "page": p}
    out = atn.build({**REG, "passage_restrictions": [row(2), row(9)]}, COR, SRV)
    assert [r["page"] for r in out["passage_restrictions"]] == [9]


def test_notices_fit_the_application_limit():
    assert max(len(atn.NONE), len(atn.AI), len(atn.SCAN)) <= 300


def test_a_page_whose_correction_the_library_does_not_serve_is_not_called_a_transcription():
    lines = ['{"doc_id": "d", "source_copy_sha256": "%s", "pages": [{"page": 1, "text_sha256": "%s"}, {"page": 2, "text_sha256": "%s"}, {"page": 3, "text_sha256": "%s"}]}' % ("a" * 64, "1" * 64, "0" * 64, "3" * 64)]
    out = atn.build(REG, COR, atn.shown(lines), rev(2, ai=OK, person=OK))
    assert told(out) == {1: atn.NONE, 3: atn.NONE}
    assert [n["pages"] for n in out["page_notices"] if n["notice"] == atn.SCAN] == [[2]]
    assert sorted(r["page"] for r in out["page_restrictions"]) == [1, 2, 3]      # a review of the correction does not free the scanner text
    assert atn.build(out, COR, atn.shown(lines), rev(2, ai=OK, person=OK)) == out
    with pytest.raises(SystemExit, match="PAGE_NOT_IN_LIBRARY"): atn.build(REG, COR, {})


def test_an_earlier_transcription_still_served_is_a_transcription_and_unreviewed():
    new = {**COR["entries"][1], "correction_id": "c2b", "corrected_page_text_sha256": "e" * 64, "supersedes": "c2", "approval": {"state": "APPROVED"}}
    out = atn.build(REG, {"entries": COR["entries"] + [new]}, SRV, rev(2, ai=OK, person=OK, text="e" * 64))
    assert told(out)[2] == atn.NONE
    assert not [n for n in out["page_notices"] if n["notice"] == atn.SCAN]


def test_a_picture_with_a_scanners_text_layer_is_labelled_but_stays_quotable():
    served = {**SRV, ("d", "a" * 64, 7): "7" * 64, ("d", "a" * 64, 8): "8" * 64}
    pics = {"format": "mimamsa-page-pictures/1", "documents": [{"doc_id": "d", "sha256": "a" * 64, "pages": [2, 7, 8], "few_words_pages": [8]}]}
    out = atn.build(REG, COR, served, None, pics)
    assert [n["pages"] for n in out["page_notices"] if n["notice"] == atn.SCAN] == [[7]]          # page 2 shows the transcription
    assert [n["pages"] for n in out["page_notices"] if n["notice"] == atn.FEW] == [[8]] and atn.FEW.startswith(atn.SCAN)
    assert out["page_restrictions"] == atn.build(REG, COR, served)["page_restrictions"]
    assert atn.build(out, COR, served, None, pics) == out
    with pytest.raises(SystemExit, match="PAGE_NOT_IN_LIBRARY"): atn.build(REG, COR, SRV, None, pics)


def test_a_page_picture_is_told_from_a_printed_page_with_a_small_image(tmp_path, monkeypatch):
    fitz = pytest.importorskip("fitz")
    s = importlib.util.spec_from_file_location("spp", Path(__file__).resolve().parents[3] / "tools/quotation/scan_page_pictures.py")
    spp = importlib.util.module_from_spec(s); s.loader.exec_module(spp)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 20, 20)); pix.clear_with(200)
    f = fitz.open()
    for box, mode in (((0, 0, 595, 842), 3), ((0, 0, 100, 100), 0), ((0, 0, 595, 842), 0)):
        p = f.new_page(); p.insert_image(fitz.Rect(box), pixmap=pix, keep_proportion=False); p.insert_text((72, 200), "Words on the page", render_mode=mode)
    a, b, c = (spp.of(p) for p in f)
    assert a[0] > spp.COVER and a[1] == 1.0
    turned = fitz.open(); p = turned.new_page(width=500, height=1000); p.insert_image(p.rect, pixmap=pix, keep_proportion=False)
    p.insert_text((72, 200), "Words on the page", render_mode=3); p.set_rotation(90)
    assert spp.of(p)[0] > 0.99 and spp.of(p)[1] == 1.0      # a turned page is measured as it is shown
    data = f.tobytes(); sha = __import__("hashlib").sha256(data).hexdigest(); v = tmp_path / "vault/sha256" / sha[:2]; v.mkdir(parents=True); (v / sha).write_bytes(data)
    r = tmp_path / "generations/g/records"; r.mkdir(parents=True)
    (r / "derived_text.jsonl").write_text(json.dumps({"doc_id": "d", "source_copy_sha256": sha, "pages": [{"page": n, "method": "pdf_text", "char_count": 17} for n in (1, 2, 3)]}) + "\n", encoding="utf-8")
    monkeypatch.setattr(spp, "ProcessPoolExecutor", lambda n: contextlib.nullcontext(type("Here", (), {"map": staticmethod(lambda fn, jobs, chunksize: map(fn, jobs))})))
    spp.main(tmp_path, "g", tmp_path / "out.json", 1)
    assert json.loads((tmp_path / "out.json").read_text())["documents"] == [{"doc_id": "d", "sha256": sha, "pages": [1], "few_words_pages": [1], "visible_text_pages": [3]}]
    assert b == (b[0], None) and b[0] < spp.COVER
    assert c[0] > spp.COVER and c[1] == 0.0      # a watermark behind printed text: listed apart, not counted
