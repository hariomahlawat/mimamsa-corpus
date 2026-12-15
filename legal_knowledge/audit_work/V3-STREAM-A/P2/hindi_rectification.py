"""V3 Stream A, P2-4: rectification of the five Hindi lexical gaps in MKR-1 (targeted OCR, five documents).

Diagnosis (recorded in P2/HINDI_GAP_DIAGNOSIS.json):
  * text present in [[page N]] format with every page marker;   extraction: PDF text layer (pdf_text)
  * tokenizer: NOT the cause (Text.Tokenize keeps Devanagari letters and combining marks inside a word)
  * cause: the PDF text layers use a legacy (non-Unicode) Devanagari font, so the extracted Unicode is garbled. The
    shared reliability test (Mimamsa.Core.Generation.TextQuality: share of Devanagari words that begin with a dependent
    sign or virama >= 1%) marks them unreliable and the lexical index leaves them out (SERVED_NO_LEXICAL_PASSAGES).
Repair: re-derive ONLY the text artefact of these five documents by OCR, with the existing local OCR configuration
(generation-v5 OCR_CONFIGURATION: Tesseract 5.3.0, eng+hin, psm 1, TSV word boxes, grayscale + autocontrast, 300 dpi
PyMuPDF rendering, the same model files by sha256). Originals are never modified.

Inputs: the five originals by sha256 from a verified content-addressed cache. Outputs to --out (scratch): per document
<doc_id>.txt ([[page N]] format), <doc_id>.pages.json (per-page mean word confidence, words, low-confidence flag);
a sanitised report (--report) with digests and the before/after reliability signature. No HF write here (P2-6).

    python -I hindi_rectification.py --cas <cas root> --tessdata <dir> --tesseract <exe> --out <dir> --report <json>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

DOCS = {   # doc_id -> original sha256 (MKR-1 OUTCOME_REGISTER, SERVED_NO_LEXICAL_PASSAGES)
    "act-air-force-1950-hi": None, "act-armed-forces-tribunal-2007-hi": None, "act-army-1950-hi": None,
    "act-army-af-disposal-private-property-1950-hi": None, "act-navy-1957-hi": None,
}
DPI = 300
LOW_CONF = 60.0             # per-page mean word confidence below this is flagged for human review
SIGNATURE_THRESHOLD = 0.01  # TextQuality.SignatureThreshold
MIN_DEVA_WORDS = 200        # TextQuality.MinDevanagariWords


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def signature(text: str) -> dict:
    words = re.findall(r"[ऀ-ॿ]+", text)
    start = sum(1 for w in words if unicodedata.category(w[0]) in ("Mn", "Mc"))
    ratio = start / len(words) if words else 0.0
    assessed = len(words) >= MIN_DEVA_WORDS
    return {"devanagari_words": len(words), "signature_ratio": round(ratio, 4),
            "reliable": (not assessed) or ratio < SIGNATURE_THRESHOLD}


def ocr_page(png: bytes, tesseract: str, tessdata: str) -> tuple[str, float | None, int]:
    with tempfile.TemporaryDirectory() as td:
        img = Path(td) / "p.png"
        img.write_bytes(png)
        env = dict(os.environ, OMP_THREAD_LIMIT="1")
        r = subprocess.run([tesseract, str(img), "stdout", "--tessdata-dir", tessdata, "-l", "eng+hin", "--psm", "1", "tsv"],
                           capture_output=True, env=env, timeout=600)
        if r.returncode != 0:
            raise RuntimeError(f"tesseract exit {r.returncode}")
    rows = list(csv.DictReader(io.StringIO(r.stdout.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE))
    lines, confs, key = [], [], None
    cur: list[str] = []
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
    text = unicodedata.normalize("NFC", "\n".join(lines))
    return text, (round(sum(confs) / len(confs), 2) if confs else None), len(confs)


def render(pdf: bytes):
    import fitz
    from PIL import Image, ImageOps
    doc = fitz.open(stream=pdf, filetype="pdf")
    try:
        for i, page in enumerate(doc, 1):
            pix = page.get_pixmap(dpi=DPI)
            im = Image.open(io.BytesIO(pix.tobytes("png")))
            im = ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(im)))
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            yield i, buf.getvalue()
    finally:
        doc.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--cas", required=True, help="verified content-addressed cache root (cas/<xx>/<sha256>)")
    ap.add_argument("--old-text-cas-index", required=True, help="pinned fetch index json (path -> sha256) of the MKR-1 cache")
    ap.add_argument("--tessdata", required=True)
    ap.add_argument("--tesseract", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    a = ap.parse_args()
    reg = json.loads((Path(a.repo) / "app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json").read_text(encoding="utf-8"))
    targets = {d["doc_id"]: d["original_sha256"] for d in reg["documents"] if d["outcome"] == "SERVED_NO_LEXICAL_PASSAGES"}
    if set(targets) != set(DOCS):
        raise SystemExit(f"outcome register names other documents: {sorted(targets)}")
    idx = json.loads(Path(a.old_text_cas_index).read_text(encoding="utf-8"))
    cas = Path(a.cas)
    models = {m: sha_bytes((Path(a.tessdata) / f"{m}.traineddata").read_bytes()) for m in ("eng", "hin")}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {"schema": "mimamsa.v3.streamA.hindi-rectification/1",
              "configuration": {"engine": "tesseract", "languages": ["eng", "hin"], "psm": 1, "dpi": DPI,
                                "preprocessing": ["exif_transpose", "grayscale", "autocontrast"],
                                "language_model_sha256": models, "low_confidence_threshold": LOW_CONF,
                                "basis": "generation-v5 OCR_CONFIGURATION (same engine, languages, psm, preprocessing, models)"},
              "documents": {}}
    report["configuration_sha256"] = sha_bytes(json.dumps(report["configuration"], sort_keys=True).encode())
    for did in sorted(targets):
        sha = targets[did]
        pdf = (cas / sha[:2] / sha).read_bytes()
        if sha_bytes(pdf) != sha:
            raise SystemExit(f"{did}: original does not hash to the register")
        old = idx.get(f"data/text/{did}.txt")
        old_text = (cas / old["sha256"][:2] / old["sha256"]).read_bytes().decode("utf-8") if old else ""
        pages, parts = [], []
        for n, png in render(pdf):
            text, conf, words = ocr_page(png, a.tesseract, a.tessdata)
            pages.append({"page": n, "mean_word_confidence": conf, "words": words,
                          "low_confidence": conf is None or conf < LOW_CONF})
            parts.append(f"[[page {n}]]\n{text}\n")
        new_text = "".join(parts)
        b = new_text.encode("utf-8")
        (out / f"{did}.txt").write_bytes(b)
        (out / f"{did}.pages.json").write_text(json.dumps(pages, indent=1), encoding="utf-8")
        confs = [p["mean_word_confidence"] for p in pages if p["mean_word_confidence"] is not None]
        report["documents"][did] = {
            "original_sha256": sha, "pages": len(pages),
            "previous_text_sha256": old["sha256"] if old else None, "previous_signature": signature(old_text),
            "ocr_text_sha256": sha_bytes(b), "ocr_text_bytes": len(b), "ocr_signature": signature(new_text),
            "mean_page_confidence": round(sum(confs) / len(confs), 2) if confs else None,
            "low_confidence_pages": [p["page"] for p in pages if p["low_confidence"]],
        }
        print(did, report["documents"][did]["ocr_signature"], report["documents"][did]["mean_page_confidence"], flush=True)
    Path(a.report).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
