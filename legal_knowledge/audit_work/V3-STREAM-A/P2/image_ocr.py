"""V3 Stream A, P2: targeted OCR of the content images that hold route B copies (G07), one OCR derivative per image
occurrence, with per-image confidence. Nothing else is OCR'd (no bulk OCR): only images that are not in the
reviewed decorative register, in copies selected by --select.

Configuration: the P2-4 / generation-v5 Tesseract configuration (Tesseract 5.3.0, psm 1, TSV word boxes, grayscale +
autocontrast, 300 dpi), English model only (these are English judgments; the eng model is the pinned one).
  * A page whose content images are one image covering more than 60% of the page is OCR'd as the page rendered at
    300 dpi (the image as placed; an invisible OCR layer, render mode 3, does not render).
  * Otherwise each content image is OCR'd from its own pixels.
Each occurrence gets `image_ocr/<sha[:2]>/<sha>.txt` (content-addressed, UTF-8 NFC). Confidence is the mean Tesseract
word confidence; below 60 the image is flagged for human review (not silently kept). Checkpointed: a copy whose rows
are already in the work index is skipped, so the run can be killed and resumed.

    python -I image_ocr.py --register ROUTE_B_REGISTER.jsonl --cas <dir> --decorative DECORATIVE_IMAGES.json
        --tesseract <exe> --tessdata <dir> --work <dir> --select aft-image-only|ocr-held|<file of sha256> [--jobs N]
    python -I image_ocr.py report --work <dir> --out IMAGE_OCR_REGISTER.jsonl --summary IMAGE_OCR_SUMMARY.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unicodedata
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

DPI = 300
LOW_CONF = 60.0
PSM = 1
LANG = "eng"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def tess(png: bytes, exe: str, tessdata: str) -> tuple[str, float | None, int]:
    with tempfile.TemporaryDirectory() as td:
        img = Path(td) / "p.png"
        img.write_bytes(png)
        env = dict(os.environ, OMP_THREAD_LIMIT="1")
        r = subprocess.run([exe, str(img), "stdout", "--tessdata-dir", tessdata, "-l", LANG, "--psm", str(PSM), "tsv"],
                           capture_output=True, env=env, timeout=900)
        if r.returncode != 0:
            raise RuntimeError(f"tesseract exit {r.returncode}")
    rows = list(csv.DictReader(io.StringIO(r.stdout.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE))
    lines, confs, key, cur = [], [], None, []
    for row in rows:
        if row.get("level") != "5":
            continue
        word = (row.get("text") or "").strip()
        if not word:
            continue
        k = (row["block_num"], row["par_num"], row["line_num"])
        if k != key and cur:
            lines.append(" ".join(cur))
            cur = []
        key = k
        cur.append(word)
        try:
            c = float(row["conf"])
            if c >= 0:
                confs.append(c)
        except ValueError:
            pass
    if cur:
        lines.append(" ".join(cur))
    return unicodedata.normalize("NFC", "\n".join(lines)), (round(sum(confs) / len(confs), 2) if confs else None), len(confs)


def prep(png: bytes) -> bytes:
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(png))
    im = ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(im)))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def do_copy(h: str, doc_id: str, cas: list[str], decorative: set[str], exe: str, tessdata: str, work: str) -> list[dict]:
    """Per-copy wrapper: an exception that escapes is reported as plain text (pymupdf exceptions may not pickle)."""
    try:
        return _do_copy(h, doc_id, cas, decorative, exe, tessdata, work)
    except Exception as exc:   # noqa: BLE001
        raise RuntimeError(f"{type(exc).__name__}: {exc}"[:500]) from None


def _do_copy(h: str, doc_id: str, cas: list[str], decorative: set[str], exe: str, tessdata: str, work: str) -> list[dict]:
    import pymupdf
    src = next(Path(c) / h[:2] / h for c in cas if (Path(c) / h[:2] / h).is_file())
    out = []
    seq = 0
    with pymupdf.open(stream=src.read_bytes(), filetype="pdf") as pdf:
        for pno, pg in enumerate(pdf, 1):
            occ = []
            for x in pg.get_images(full=True):
                seq += 1
                try:
                    ib = pdf.extract_image(x[0])["image"]
                except Exception:   # noqa: BLE001
                    ib = b""
                s = sha(ib)
                rects = pg.get_image_rects(x[0])
                share = max((abs(rc & pg.rect) for rc in rects), default=0) / abs(pg.rect) if abs(pg.rect) else 0
                occ.append((seq, s, x[0], share))
            content = [o for o in occ if o[1] not in decorative]
            if not content:
                continue
            page_mode = len(content) == 1 and content[0][3] > 0.6
            for sq, s, xref, share in content:
                basis = "PAGE_RENDER_300DPI" if page_mode else "IMAGE_PIXELS"
                try:
                    if page_mode:
                        png = pg.get_pixmap(dpi=DPI).tobytes("png")
                    else:
                        try:
                            pix = pymupdf.Pixmap(pdf, xref)
                            if pix.alpha or (pix.colorspace and pix.colorspace.n not in (1, 3)):
                                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                            png = pix.tobytes("png")
                        except Exception:   # noqa: BLE001 - undecodable image pixels: render the image's area instead
                            rect = max(pg.get_image_rects(xref), key=lambda rc: abs(rc & pg.rect))
                            png = pg.get_pixmap(dpi=DPI, clip=rect & pg.rect).tobytes("png")
                            basis = "IMAGE_AREA_RENDER_300DPI"
                    text, conf, words = tess(prep(png), exe, tessdata)
                    tb = text.encode("utf-8")
                    osha = sha(tb)
                    p = Path(work) / "image_ocr" / osha[:2] / f"{osha}.txt"
                    p.parent.mkdir(parents=True, exist_ok=True)
                    if not p.exists():
                        p.write_bytes(tb)
                    out.append({"copy_sha256": h, "doc_id": doc_id, "image_sequence": sq, "image_sequence_id": f"IMG:{h}:{sq}",
                                "image_sha256": s, "page": pno, "page_area_share": round(share, 4), "ocr_basis": basis,
                                "ocr_derivative_sha256": osha, "chars": len(text), "words": words,
                                "mean_word_confidence": conf, "low_confidence": conf is None or conf < LOW_CONF, "error": None})
                except Exception as exc:   # noqa: BLE001 - recorded, the image stays unread (FAILED)
                    out.append({"copy_sha256": h, "doc_id": doc_id, "image_sequence": sq, "image_sequence_id": f"IMG:{h}:{sq}",
                                "image_sha256": s, "page": pno, "page_area_share": round(share, 4), "ocr_basis": basis,
                                "ocr_derivative_sha256": None, "chars": 0, "words": 0, "mean_word_confidence": None,
                                "low_confidence": True, "error": type(exc).__name__})
    return out


def config(exe: str, tessdata: str) -> dict:
    ver = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.splitlines()[0].strip()
    c = {"engine": "tesseract", "engine_version": ver, "languages": [LANG], "psm": PSM, "dpi": DPI,
         "preprocessing": ["exif_transpose", "grayscale", "autocontrast"], "output": "TSV word boxes, lines joined",
         "language_model_sha256": {LANG: sha((Path(tessdata) / f"{LANG}.traineddata").read_bytes())},
         "low_confidence_threshold": LOW_CONF, "page_mode_rule": "one content image covering >60% of the page -> page "
         "rendered at 300 dpi; otherwise the image's own pixels",
         "basis": "generation-v5 / P2-4 OCR configuration (same engine, psm, preprocessing, dpi), English model only"}
    c["configuration_sha256"] = sha(json.dumps(c, sort_keys=True).encode())
    return c


def run(a) -> int:
    rows = [json.loads(l) for l in open(a.register, encoding="utf-8")]
    decorative = {e["image_sha256"] for e in json.loads(Path(a.decorative).read_text(encoding="utf-8"))["images"]}
    if a.select == "aft-image-only":
        sel = [r for r in rows if r["holds"] == ["HELD_OCR_REQUIRED"] and r["doc_id"].startswith("aft-")]
    elif a.select == "ocr-held":
        sel = [r for r in rows if "HELD_OCR_REQUIRED" in r["holds"] and r["final_decision"] != "REJECTED_NON_RELEVANT"]
    else:
        want = set(Path(a.select).read_text(encoding="utf-8").split())
        sel = [r for r in rows if r["sha256"] in want]
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    cfg = config(a.tesseract, a.tessdata)
    cf = work / "config.json"
    if cf.exists() and json.loads(cf.read_text(encoding="utf-8"))["configuration_sha256"] != cfg["configuration_sha256"]:
        raise SystemExit("work dir was produced with another OCR configuration")
    cf.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    idx = work / "index.jsonl"
    done = set()
    if idx.exists():
        for l in open(idx, encoding="utf-8"):
            done.add(json.loads(l)["copy_sha256"])
        for l in open(work / "copies_done.txt", encoding="utf-8") if (work / "copies_done.txt").exists() else []:
            done.add(l.strip())
    if a.redo_failed and idx.exists():       # copies with a FAILED image are redone; the report keeps the latest row
        failed = {json.loads(l)["copy_sha256"] for l in open(idx, encoding="utf-8") if json.loads(l)["error"]}
        done -= failed
    todo = [r for r in sel if r["sha256"] not in done]
    print(json.dumps({"selected": len(sel), "already_done": len(sel) - len(todo), "todo": len(todo)}), flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex, open(idx, "a", encoding="utf-8") as fh, \
            open(work / "copies_done.txt", "a", encoding="utf-8") as dfh:
        futs = {ex.submit(do_copy, r["sha256"], r["doc_id"], a.cas, decorative, a.tesseract, a.tessdata, str(work)): r
                for r in todo}
        for n, f in enumerate(as_completed(futs), 1):
            r = futs[f]
            try:
                res = f.result()
            except Exception as exc:   # noqa: BLE001 - logged; the copy is not marked done and stays unread
                with open(work / "copy_errors.jsonl", "a", encoding="utf-8") as eh:
                    eh.write(json.dumps({"copy_sha256": r["sha256"], "doc_id": r["doc_id"], "error": str(exc)[:500]}) + "\n")
                print(json.dumps({"copy_error": r["doc_id"], "error": str(exc)[:200]}), flush=True)
                continue
            for row in res:
                fh.write(json.dumps(row) + "\n")
            dfh.write(r["sha256"] + "\n")
            fh.flush()
            dfh.flush()
            if n % 10 == 0:
                print(json.dumps({"done": n, "of": len(todo)}), flush=True)
    return 0


REVIEW_RULE = (
    "OK: mean word confidence >= threshold. FAILED: OCR error (the image stays unread). HOLD_LOW_CONFIDENCE_TEXT: below "
    "threshold and either a page render (a scanned page) or >= 5 recognised words, so wrong text could be kept; the "
    "copy stays HELD_OCR_REQUIRED and the image is listed for review. REVIEW_NO_LEGIBLE_TEXT: below threshold, an "
    "embedded image (not a page scan) in which OCR recognised < 5 words: court-emblem watermarks, signature-verification "
    "badges and neutral-citation QR stamps on the sample checked visually (2026-12-06: 8 small images and 3 pages with large ones). OCR was run (DONE); no "
    "body text is at stake, so the copy is not held; the image is listed in the review queue.")


def review_class(d: dict) -> str:
    if d["error"]:
        return "FAILED"
    if not d["low_confidence"]:
        return "OK"
    if d["ocr_basis"] == "PAGE_RENDER_300DPI" or d["words"] >= 5:
        return "HOLD_LOW_CONFIDENCE_TEXT"
    return "REVIEW_NO_LEGIBLE_TEXT"


def report(a) -> int:
    work = Path(a.work)
    cfg = json.loads((work / "config.json").read_text(encoding="utf-8"))
    rows = {}
    for l in open(work / "index.jsonl", encoding="utf-8"):
        d = json.loads(l)
        rows[(d["copy_sha256"], d["image_sequence"])] = d
    rows = [rows[k] for k in sorted(rows)]
    for d in rows:
        d["review_class"] = review_class(d)
    for d in rows:                                         # every derivative re-hashes
        if d["ocr_derivative_sha256"]:
            p = work / "image_ocr" / d["ocr_derivative_sha256"][:2] / f"{d['ocr_derivative_sha256']}.txt"
            if sha(p.read_bytes()) != d["ocr_derivative_sha256"]:
                raise SystemExit(f"{p}: derivative does not re-hash")
    Path(a.out).write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in rows), encoding="utf-8")
    copies = {}
    for d in rows:
        copies.setdefault(d["copy_sha256"], []).append(d)
    s = {"record_kind": "v3_streamA_image_ocr_summary", "configuration": cfg, "images": len(rows),
         "copies": len(copies), "failed": sum(1 for d in rows if d["error"]),
         "low_confidence_images": sum(1 for d in rows if d["low_confidence"]),
         "copies_with_low_confidence": sum(1 for v in copies.values() if any(d["low_confidence"] for d in v)),
         "empty_text_images": sum(1 for d in rows if not d["chars"]),
         "review_class_rule": REVIEW_RULE,
         "fallback_rule": "IMAGE_AREA_RENDER_300DPI: where an embedded image's pixels cannot be decoded, the image's "
                          "area of the page is rendered at 300 dpi and OCR'd with the same configuration",
         "review_classes": {c: sum(1 for d in rows if d["review_class"] == c) for c in sorted({d["review_class"] for d in rows})},
         "copies_held_low_confidence_text": sum(1 for v in copies.values()
                                                if any(d["review_class"] == "HOLD_LOW_CONFIDENCE_TEXT" for d in v)),
         "copies_with_review_queue_images": sum(1 for v in copies.values()
                                                if any(d["review_class"] == "REVIEW_NO_LEGIBLE_TEXT" for d in v)),
         "by_basis": {b: sum(1 for d in rows if d["ocr_basis"] == b) for b in sorted({d["ocr_basis"] for d in rows})},
         "register_sha256": sha(Path(a.out).read_bytes())}
    Path(a.summary).write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in s.items() if k != "configuration"}, indent=1))
    return 0


def do_pages(h: str, doc_id: str, cas: list[str], exe: str, tessdata: str, work: str) -> dict:
    """Whole-copy page OCR for a copy whose text layer is unreadable (garbled font encoding): every page rendered at
    300 dpi with the same configuration; [[page N]] text with per-page confidence. A research text for relevance and
    for a later OCR derivative; it never replaces the original or the existing derivative."""
    import pymupdf
    src = next(Path(c) / h[:2] / h for c in cas if (Path(c) / h[:2] / h).is_file())
    parts, pages = [], []
    with pymupdf.open(stream=src.read_bytes(), filetype="pdf") as pdf:
        for pno, pg in enumerate(pdf, 1):
            try:
                text, conf, words = tess(prep(pg.get_pixmap(dpi=DPI).tobytes("png")), exe, tessdata)
                err = None
            except Exception as exc:   # noqa: BLE001
                text, conf, words, err = "", None, 0, type(exc).__name__
            parts.append(f"[[page {pno}]]\n{text}\n")
            pages.append({"page": pno, "mean_word_confidence": conf, "words": words,
                          "low_confidence": conf is None or conf < LOW_CONF, "error": err})
    tb = "".join(parts).encode("utf-8")
    osha = sha(tb)
    p = Path(work) / "page_ocr" / osha[:2] / f"{osha}.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(tb)
    confs = [x["mean_word_confidence"] for x in pages if x["mean_word_confidence"] is not None]
    return {"copy_sha256": h, "doc_id": doc_id, "page_ocr_sha256": osha, "pages": len(pages),
            "mean_page_confidence": round(sum(confs) / len(confs), 2) if confs else None,
            "low_confidence_pages": [x["page"] for x in pages if x["low_confidence"]],
            "failed_pages": [x["page"] for x in pages if x["error"]], "page_detail": pages}


def run_pages(a) -> int:
    rows = {json.loads(l)["sha256"]: json.loads(l) for l in open(a.register, encoding="utf-8")}
    want = [w for w in Path(a.select).read_text(encoding="utf-8").split() if w in rows]
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    cfg = config(a.tesseract, a.tessdata)
    cf = work / "config.json"
    if cf.exists() and json.loads(cf.read_text(encoding="utf-8"))["configuration_sha256"] != cfg["configuration_sha256"]:
        raise SystemExit("work dir was produced with another OCR configuration")
    cf.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    idx = work / "page_index.jsonl"
    done = {json.loads(l)["copy_sha256"] for l in open(idx, encoding="utf-8")} if idx.exists() else set()
    todo = [h for h in want if h not in done]
    print(json.dumps({"selected": len(want), "todo": len(todo)}), flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex, open(idx, "a", encoding="utf-8") as fh:
        futs = {ex.submit(do_pages, h, rows[h]["doc_id"], a.cas, a.tesseract, a.tessdata, str(work)): h for h in todo}
        for n, f in enumerate(as_completed(futs), 1):
            fh.write(json.dumps(f.result()) + "\n")
            fh.flush()
            if n % 20 == 0:
                print(json.dumps({"done": n, "of": len(todo)}), flush=True)
    return 0


def pages_report(a) -> int:
    """PAGE_OCR_REGISTER.jsonl (one row per copy, per-page confidence kept) and PAGE_OCR_SUMMARY.json; every page-OCR
    text is re-hashed. A later row for the same copy replaces an earlier one."""
    work = Path(a.work)
    cfg = json.loads((work / "config.json").read_text(encoding="utf-8"))
    rows = {}
    for l in open(work / "page_index.jsonl", encoding="utf-8"):
        d = json.loads(l)
        rows[d["copy_sha256"]] = d
    rows = [rows[k] for k in sorted(rows)]
    for d in rows:
        p = work / "page_ocr" / d["page_ocr_sha256"][:2] / f"{d['page_ocr_sha256']}.txt"
        if sha(p.read_bytes()) != d["page_ocr_sha256"]:
            raise SystemExit(f"{p}: page OCR text does not re-hash")
    body = "".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n" for d in rows).encode("utf-8")
    Path(a.out).write_bytes(body)
    s = {"record_kind": "v3_streamA_page_ocr_summary", "configuration": cfg, "copies": len(rows),
         "pages": sum(d["pages"] for d in rows),
         "copies_with_low_confidence_pages": sum(1 for d in rows if d["low_confidence_pages"]),
         "low_confidence_pages": sum(len(d["low_confidence_pages"]) for d in rows),
         "copies_with_failed_pages": sum(1 for d in rows if d["failed_pages"]),
         "purpose": "whole-copy page OCR (300 dpi page render) for copies whose text layer is unreadable or absent: "
                    "relevance evidence, and the OCR derivative where the native layer is unreadable",
         "register_sha256": sha(body)}
    Path(a.summary).write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in s.items() if k != "configuration"}, indent=1))
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "pages-report":
        ap = argparse.ArgumentParser()
        for k in ("work", "out", "summary"):
            ap.add_argument(f"--{k}", required=True)
        return pages_report(ap.parse_args(argv[1:]))
    if argv and argv[0] == "pages":
        ap = argparse.ArgumentParser()
        for k in ("register", "tesseract", "tessdata", "work", "select"):
            ap.add_argument(f"--{k}", required=True)
        ap.add_argument("--cas", action="append", required=True)
        ap.add_argument("--jobs", type=int, default=6)
        return run_pages(ap.parse_args(argv[1:]))
    if argv and argv[0] == "report":
        ap = argparse.ArgumentParser()
        for k in ("work", "out", "summary"):
            ap.add_argument(f"--{k}", required=True)
        return report(ap.parse_args(argv[1:]))
    ap = argparse.ArgumentParser()
    for k in ("register", "decorative", "tesseract", "tessdata", "work", "select"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--cas", action="append", required=True)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--redo-failed", action="store_true")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
