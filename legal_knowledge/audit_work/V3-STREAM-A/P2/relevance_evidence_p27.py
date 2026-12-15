"""V3 Stream A P2-7: evidence for the independent reassessment of the BORDERLINE relevance items (owner overnight
directive 2026-12-06: "Independently reassess borderline relevance decisions"; item-level review, no keyword shortcut).

Same evidence shape as P2-3 (relevance_evidence.py), with the best readable text for each item:
  * PAGE_OCR   the whole-copy page OCR (image_ocr.py pages) where the text layer is garbled (B3 without images);
  * IMAGE_OCR  the derivative plus the OCR text of every content image, page by page, where the copy is a scan;
  * DERIVATIVE the G06-verified route B derivative otherwise.
More text than P2-3: the first 60 non-empty lines of page 1, the last 25 lines of the last page (outcome), up to
eight signal passages. The earlier P2-3 decision is NOT shown, so the reassessment is independent.
Output goes to scratch only (it carries judgment text).

    python -I relevance_evidence_p27.py --register ROUTE_B_REGISTER.jsonl --stage <route B stage>
        --image-ocr <IMAGE_OCR_REGISTER.jsonl> --image-ocr-dir <dir> --page-ocr-index <page_index.jsonl>
        --page-ocr-dir <dir> --out <dir> [--batch 50] [--only <sha256 list>]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from relevance_evidence import BRIEF_RE, EXTRA_RE, pages_of  # noqa: E402


def lines(t: str) -> list[str]:
    return [ln.strip() for ln in t.splitlines() if ln.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    for k in ("register", "stage", "image-ocr", "image-ocr-dir", "page-ocr-index", "page-ocr-dir", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--only", help="file of sha256 values: restrict to these items (round 2: page OCR for every item)")
    a = ap.parse_args()
    only = set(Path(a.only).read_text(encoding="utf-8").split()) if a.only else None
    reg = [json.loads(x) for x in open(a.register, encoding="utf-8")]
    img = {}
    for x in open(a.image_ocr, encoding="utf-8"):
        d = json.loads(x)
        if d["ocr_derivative_sha256"]:
            img.setdefault(d["copy_sha256"], []).append(d)
    pocr = {}
    for x in open(a.page_ocr_index, encoding="utf-8"):
        d = json.loads(x)
        pocr[d["copy_sha256"]] = d
    items = []
    for r in sorted(reg, key=lambda x: x["doc_id"]):
        rv = r["relevance_review"] or {}
        if rv.get("decision") != "BORDERLINE":
            continue
        h = r["sha256"]
        if only is not None and h not in only:
            continue
        der = (Path(a.stage) / f"derivatives/{h[:2]}/{h}.txt")
        text = der.read_text(encoding="utf-8") if der.is_file() else ""
        pg = pages_of(text)
        source = "DERIVATIVE"
        conf = None
        if h in pocr:
            d = pocr[h]
            pg = pages_of((Path(a.page_ocr_dir) / d["page_ocr_sha256"][:2] / f"{d['page_ocr_sha256']}.txt").read_text(encoding="utf-8"))
            source, conf = "PAGE_OCR", d["mean_page_confidence"]
        elif h in img:
            for d in img[h]:
                o = d["ocr_derivative_sha256"]
                t = (Path(a.image_ocr_dir) / o[:2] / f"{o}.txt").read_text(encoding="utf-8")
                pg[d["page"]] = (pg.get(d["page"]) or "") + "\n" + t
            source = "IMAGE_OCR"
            cs = [d["mean_word_confidence"] for d in img[h] if d["mean_word_confidence"] is not None]
            conf = round(sum(cs) / len(cs), 2) if cs else None
        full = "\n".join(pg[k] for k in sorted(pg))
        last = max(pg) if pg else None
        passages, seen = [], set()
        for k, rx in list(BRIEF_RE.items()) + list(EXTRA_RE.items()):
            for n in sorted(pg):
                m = rx.search(pg[n])
                if m and (n, m.start() // 400) not in seen:
                    seen.add((n, m.start() // 400))
                    s = max(0, m.start() - 300)
                    passages.append({"page": n, "signal": k, "text": re.sub(r"\s+", " ", pg[n][s:m.end() + 300])})
                    break
            if len(passages) >= 8:
                break
        items.append({"doc_id": r["doc_id"], "sha256": h, "pages": r["pages"], "text_source": source,
                      "ocr_mean_confidence": conf,
                      "cover_page1": "\n".join(lines(pg.get(1) or "")[:60])[:3500],
                      "last_page_tail": ("\n".join(lines(pg.get(last) or "")[-25:])[:2000] if last and last != 1 else ""),
                      "last_page": last,
                      "brief_keyword_counts": {k: v for k, v in ((k, len(rx.findall(full))) for k, rx in BRIEF_RE.items()) if v},
                      "other_signal_counts": {k: v for k, v in ((k, len(rx.findall(full))) for k, rx in EXTRA_RE.items()) if v},
                      "passages": passages, "text_chars": len(full)})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "P27_EVIDENCE.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    for b in range(0, len(items), a.batch):
        (out / f"p27_batch_{b // a.batch + 1:02d}.jsonl").write_text(
            "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items[b:b + a.batch]), encoding="utf-8")
    from collections import Counter
    print(json.dumps({"items": len(items), "batches": -(-len(items) // a.batch),
                      "by_source": Counter(i["text_source"] for i in items)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
