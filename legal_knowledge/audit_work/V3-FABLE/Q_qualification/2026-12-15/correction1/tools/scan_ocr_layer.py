"""Detect text layers that are an OCR overlay: text drawn invisibly (render mode 3) over a page image.
Samples up to 6 evenly spaced pages per original. Read-only. Usage: python -I scan_ocr_layer.py <cache_root> <records.jsonl> <out.jsonl>"""
import sys, json, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
cache = Cache(sys.argv[1]); recs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
out = open(sys.argv[3], "w", encoding="utf-8", newline="\n"); tally = collections.Counter()
for r in recs:
    if r["file_integrity"]["state"] not in ("VERIFIED", "ANOMALY"): continue
    m = json.loads(cache.read(f"data/meta/{r['doc_id']}.json"))
    try:
        pdf = fitz.open(stream=cache.read(m["raw_path"]), filetype="pdf"); n = len(pdf)
        pages = sorted(set(int(i * (n - 1) / 5) for i in range(6))) if n > 1 else [0]
        inv = tot = img = 0
        for i in pages:
            if pdf[i].get_images(): img += 1
            for tr in pdf[i].get_texttrace():
                k = len(tr.get("chars", [])); tot += k
                if tr.get("type") == 3: inv += k
        pdf.close()
    except Exception as e:
        tally["error"] += 1; continue
    share = inv / tot if tot else 0.0
    cls = "NO_TEXT" if tot == 0 else "OCR_LAYER" if share >= 0.9 else "MIXED" if share >= 0.05 else "NATIVE_TEXT"
    tally[(r.get("text_method"), cls)] += 1
    out.write(json.dumps({"doc_id": r["doc_id"], "original_sha256": r["original_sha256"], "declared_text_method": r.get("text_method"),
                          "text_layer": cls, "invisible_share": round(share, 3), "pages_sampled": len(pages), "sampled_pages_with_image": img}, sort_keys=True) + "\n")
out.close()
for k, v in sorted(tally.items(), key=lambda kv: -kv[1]): print(v, k)
