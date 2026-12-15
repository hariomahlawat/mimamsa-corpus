"""R11 (Fable qualification correction1, 2026-12-15): decide whether a PDF's text layer is native, from the original's
own text render modes on EVERY page, not from the corpus `text_method` label.

Some originals labelled `pdf_text` carry an OCR overlay: text drawn invisibly (PDF text render mode 3) over a page
image. Their text is OCR output, so a completeness record for them must not make the text quotable. The completeness
register (CQ-1) consults `inspect()` for each listed copy and establishes COMPLETE only when it returns NATIVE_TEXT;
anything else keeps NOT_CHECKED (discovery only) and is reported with the reason.

Per page (MuPDF `Page.get_texttrace()`, the same accepted runtime as F-2):
- OCR_LAYER: at least INVISIBLE_PAGE_SHARE of the page's characters are drawn in render mode 3;
- IMAGE_WITHOUT_TEXT: the page draws an image and has no text at all (its content is not in the text layer);
- otherwise NATIVE (including a blank page with neither text nor image).

The copy is NATIVE_TEXT only when every page is NATIVE and at least one page has visible text. Any failure to open
or read a page, or a MuPDF runtime other than the accepted one, is UNDETERMINED: never treated as native.
Producer-side only, like F-2 (the importer never uses PyMuPDF).
"""
from __future__ import annotations

from .pdf_completeness import ACCEPTED_MUPDF

NATIVE_TEXT = "NATIVE_TEXT"
OCR_LAYER = "OCR_LAYER"
IMAGE_WITHOUT_TEXT = "IMAGE_WITHOUT_TEXT"
NO_TEXT = "NO_TEXT"
UNDETERMINED = "UNDETERMINED"
INVISIBLE_PAGE_SHARE = 0.05        # Fable's MIXED threshold, applied to each page rather than a sample
_INVISIBLE = 3                     # PDF text render mode 3: neither fill nor stroke


def inspect(data: bytes) -> dict:
    """{"class", "follows", "pages", "ocr_layer_pages", "image_without_text_pages", "invisible_chars", "chars"}.
    Page lists hold 1-based page numbers (first 20)."""
    out = {"class": UNDETERMINED, "follows": None, "pages": None, "ocr_layer_pages": [], "image_without_text_pages": [],
           "invisible_chars": 0, "chars": 0}
    try:
        import pymupdf as fitz  # producer-side only
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            return {**out, "follows": "MUPDF_NOT_AVAILABLE"}
    if (getattr(fitz, "VersionBind", None), getattr(fitz, "VersionFitz", None)) not in ACCEPTED_MUPDF:
        return {**out, "follows": "MUPDF_RUNTIME_NOT_ACCEPTED"}
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001
        return {**out, "follows": "MUPDF_OPEN_FAILED"}
    ocr, img_only, inv_all, tot_all, visible_pages = [], [], 0, 0, 0
    try:
        out["pages"] = doc.page_count
        if doc.page_count < 1:
            return {**out, "follows": "MUPDF_NO_PAGES"}
        for i in range(doc.page_count):
            page = doc.load_page(i)
            inv = tot = 0
            for tr in page.get_texttrace():
                k = len(tr.get("chars", ()))
                tot += k
                if tr.get("type") == _INVISIBLE:
                    inv += k
            inv_all += inv
            tot_all += tot
            if tot and inv / tot >= INVISIBLE_PAGE_SHARE:
                ocr.append(i + 1)
            elif tot == 0 and page.get_images():
                img_only.append(i + 1)
            if tot > inv:
                visible_pages += 1
    except Exception:  # noqa: BLE001
        return {**out, "follows": "MUPDF_PAGE_READ_FAILED"}
    finally:
        doc.close()
    out.update(ocr_layer_pages=ocr[:20], image_without_text_pages=img_only[:20], invisible_chars=inv_all, chars=tot_all)
    if ocr:
        return {**out, "class": OCR_LAYER, "follows": f"{len(ocr)} page(s) mostly invisible (render mode 3) text"}
    if img_only:
        return {**out, "class": IMAGE_WITHOUT_TEXT, "follows": f"{len(img_only)} page(s) are images with no text"}
    if not visible_pages:
        return {**out, "class": NO_TEXT, "follows": "no visible text on any page"}
    return {**out, "class": NATIVE_TEXT}
