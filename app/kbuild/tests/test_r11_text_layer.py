"""R11: completeness is established only for copies whose text layer is native on every page, judged from the
original's own text render modes (mimamsa_kbuild.text_layer), never from the text_method label."""
from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from mimamsa_kbuild import text_layer as tl  # noqa: E402
from test_cq1_completeness_register import _convert, _docs, _entry, _est, corpus  # noqa: E402,F401  (fixture reuse)


def _pdf(pages: list[str]) -> bytes:
    """One page per item: 'native', 'ocr' (render mode 3 text over an image), 'image' (image, no text), 'blank'."""
    doc = pymupdf.open()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
    pix.clear_with(200)
    for kind in pages:
        p = doc.new_page()
        if kind in ("ocr", "image", "white"):
            p.insert_image(p.rect, pixmap=pix)
        if kind == "native":
            p.insert_text((72, 72), "Section 69. Civil offences. Native text on this page.", fontsize=11)
        if kind == "white":
            p.insert_text((72, 72), "Hidden white text over the page image.", fontsize=11, color=(1, 1, 1))
        if kind == "clear":
            p.insert_text((72, 72), "Hidden text with zero fill opacity.", fontsize=11, fill_opacity=0)
        if kind == "ocr":
            p.insert_text((72, 72), "Section 69. Civil offences. OCR text on this page.", fontsize=11, render_mode=3)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.parametrize("pages,cls,flagged", [
    (["native"], tl.NATIVE_TEXT, []),
    (["native", "blank", "native"], tl.NATIVE_TEXT, []),
    (["ocr"], tl.OCR_LAYER, [1]),
    (["native"] * 9 + ["ocr"], tl.OCR_LAYER, [10]),            # every page is read: only the last page is an overlay
    (["native", "image", "native"], tl.IMAGE_WITHOUT_TEXT, [2]),
    (["blank"], tl.NO_TEXT, []),
    (["native", "white"], tl.OCR_LAYER, [2]),                     # white fill counts as hidden (Fable review)
    (["clear", "native"], tl.OCR_LAYER, [1]),                     # zero fill opacity counts as hidden
])
def test_every_page_is_classified_from_render_modes(pages, cls, flagged):
    r = tl.inspect(_pdf(pages))
    assert r["class"] == cls and r["pages"] == len(pages)
    got = r["ocr_layer_pages"] if cls == tl.OCR_LAYER else r["image_without_text_pages"]
    assert got == flagged


def test_unreadable_or_unaccepted_runtime_is_undetermined(monkeypatch):
    assert tl.inspect(b"%PDF-1.7 not a pdf")["class"] == tl.UNDETERMINED
    monkeypatch.setattr(pymupdf, "VersionFitz", "0.0.0")
    r = tl.inspect(_pdf(["native"]))
    assert r["class"] == tl.UNDETERMINED and r["follows"] == "MUPDF_RUNTIME_NOT_ACCEPTED"


def test_fixture_originals_are_native(corpus):  # noqa: F811
    did, sha, _n, _p = corpus["m"]["ok"]
    assert tl.inspect(corpus["files"][f"data/raw/syn/{sha}.pdf"])["class"] == tl.NATIVE_TEXT


@pytest.mark.parametrize("cls", [tl.OCR_LAYER, tl.IMAGE_WITHOUT_TEXT, tl.NO_TEXT, tl.UNDETERMINED])
def test_listed_copy_without_a_native_text_layer_stays_discovery_only(corpus, monkeypatch, cls):  # noqa: F811
    did, sha, n, pages = corpus["m"]["ok"]
    monkeypatch.setattr(tl, "inspect", lambda data: {"class": cls, "follows": "test", "pages": pages, "ocr_layer_pages": [],
                                                    "image_without_text_pages": [], "invisible_chars": 0, "chars": 0})
    out, rep = _convert(corpus["files"], corpus["ids"], _est([_entry(did, sha, n, pages)]))
    assert _docs(out)[did]["source_copy"]["completeness"] == "NOT_CHECKED"
    assert _docs(out) == _docs(corpus["base"][0])                  # the register changes nothing for this copy
    assert rep["completeness_established"] == []
    assert rep["completeness_register_not_applied"] == [{"doc_id": did, "sha256": sha, "reason": f"TEXT_LAYER_{cls}"}]
    assert [x["doc_id"] for x in rep["completeness_register_text_layer"]] == [did]
    assert rep["completeness_register"]["applied"] == 0 and rep["completeness_register"]["not_applied"] == 1


def test_native_listed_copy_is_still_established(corpus):  # noqa: F811
    did, sha, n, pages = corpus["m"]["ok"]
    out, rep = _convert(corpus["files"], corpus["ids"], _est([_entry(did, sha, n, pages)]))
    assert _docs(out)[did]["source_copy"]["completeness"] == "COMPLETE"
    assert rep["completeness_register_text_layer"] == []


def test_clip_only_text_beside_visible_text_is_undetermined():
    """Mode 7 (clip) text is not in the drawing trace but reaches get_text, and so the derived text (Fable review)."""
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((72, 72), "Visible native text on the page.", fontsize=11)
    p.insert_text((72, 100), "Clip-only text that the trace does not report but extraction does.", fontsize=11, render_mode=7)
    r = tl.inspect(doc.tobytes())
    assert r["class"] == tl.UNDETERMINED and r["untraced_text_pages"] == [1]
