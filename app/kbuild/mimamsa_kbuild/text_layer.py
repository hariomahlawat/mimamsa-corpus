"""R11 (Fable qualification correction1, 2026-12-15): decide whether a PDF's text layer is native, from the original's
own text render modes on EVERY page, not from the corpus `text_method` label.

Some originals labelled `pdf_text` carry an OCR overlay: text drawn invisibly (PDF text render mode 3) over a page
image. Their text is OCR output, so a completeness record for them must not make the text quotable. The completeness
register (CQ-1) consults `inspect()` for each listed copy and establishes COMPLETE only when it returns NATIVE_TEXT;
anything else keeps NOT_CHECKED (discovery only) and is reported with the reason.

Per page (MuPDF `Page.get_texttrace()`, the same accepted runtime as F-2):
- OCR_LAYER: at least INVISIBLE_PAGE_SHARE of the page's characters are hidden: drawn in render mode 3, with zero
  fill opacity, or in white (Fable review 3c5c82bf);
- UNDETERMINED (page): get_text yields more than EXTRACT_EXCESS more non-space characters than the drawing trace
  reports (clip-only text, mode 7, reaches the derived text without being traced);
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
EXTRACT_EXCESS = 0.20              # extracted vs traced non-space characters (Fable review, recommendation 2)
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
    ocr, img_only, undetermined, inv_all, tot_all, visible_pages = [], [], [], 0, 0, 0
    try:
        out["pages"] = doc.page_count
        if doc.page_count < 1:
            return {**out, "follows": "MUPDF_NO_PAGES"}
        for i in range(doc.page_count):
            page = doc.load_page(i)
            inv = tot = traced_ns = 0
            for tr in page.get_texttrace():
                chars = tr.get("chars", ())
                k = len(chars)
                tot += k
                traced_ns += sum(1 for c in chars if not chr(c[0]).isspace())
                if tr.get("type") == _INVISIBLE or tr.get("opacity", 1.0) == 0 or tuple(tr.get("color") or ()) == (1.0, 1.0, 1.0):
                    inv += k
            extracted_ns = sum(1 for ch in page.get_text() if not ch.isspace())
            if extracted_ns > traced_ns * (1 + EXTRACT_EXCESS) + 5:
                undetermined.append(i + 1)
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
        return {**out, "class": OCR_LAYER, "follows": f"{len(ocr)} page(s) mostly hidden text (render mode 3, zero opacity or white)"}
    if undetermined:
        return {**out, "class": UNDETERMINED, "follows": f"{len(undetermined)} page(s) extract text the drawing trace does not show (e.g. clip-only)",
                "untraced_text_pages": undetermined[:20]}
    if img_only:
        return {**out, "class": IMAGE_WITHOUT_TEXT, "follows": f"{len(img_only)} page(s) are images with no text"}
    if not visible_pages:
        return {**out, "class": NO_TEXT, "follows": "no visible text on any page"}
    return {**out, "class": NATIVE_TEXT}
