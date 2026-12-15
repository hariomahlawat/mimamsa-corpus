"""Independent review scan for R11: look on every page of every register original for hidden-text forms that a
render-mode-3 test would not see. Read-only. Usage: python -I r11_review_scan.py <cache_root> <register.json> <out.jsonl>"""
import sys, json, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
c = Cache(sys.argv[1]); E = json.load(open(sys.argv[2], encoding="utf-8"))["entries"]
out = open(sys.argv[3], "w", encoding="utf-8", newline="\n"); T = collections.Counter()
for n, e in enumerate(E):
    m = json.loads(c.read(f"data/meta/{e['doc_id']}.json")); assert m["sha256"] == e["sha256"]
    pdf = fitz.open(stream=c.read(m["raw_path"]), filetype="pdf")
    r = {"doc_id": e["doc_id"], "pages": len(pdf), "types": collections.Counter(), "chars": 0, "inv3": 0, "opacity0": 0, "white": 0, "tiny": 0,
         "bigimg_text_pages": [], "covered_text_pages": [], "img_no_text_pages": [], "trace_lt_gettext_pages": [], "no_text_no_img_pages": 0}
    for i, page in enumerate(pdf, 1):
        area = abs(page.rect) or 1; tot = 0
        for tr in page.get_texttrace():
            k = len(tr.get("chars", ())); tot += k; r["types"][tr.get("type")] += k
            if tr.get("type") == 3: r["inv3"] += k
            if tr.get("opacity", 1) == 0: r["opacity0"] += k
            col = tr.get("color")
            if tr.get("type") != 3 and col is not None and all(abs(x - 1) < 0.02 for x in (col if isinstance(col, (tuple, list)) else (col,))): r["white"] += k
            if tr.get("size", 10) < 1.5: r["tiny"] += k
        r["chars"] += tot
        gt = len("".join(page.get_text("text").split()))
        if gt > tot * 1.2 + 20: r["trace_lt_gettext_pages"].append(i)
        log = page.get_bboxlog()
        big = [j for j, (kind, bb) in enumerate(log) if "image" in kind and abs(fitz.Rect(bb) & page.rect) / area >= 0.6]
        if big and tot >= 100:
            r["bigimg_text_pages"].append(i)
            txt = [j for j, (kind, bb) in enumerate(log) if "text" in kind and kind != "ignore-text"]
            if txt and sum(1 for j in txt if j < max(big)) / len(txt) >= 0.5: r["covered_text_pages"].append(i)
        if tot == 0:
            if page.get_images(): r["img_no_text_pages"].append(i)
            else: r["no_text_no_img_pages"] += 1
    pdf.close(); r["types"] = {str(k): v for k, v in r["types"].items()}
    for k in ("bigimg_text_pages", "covered_text_pages", "img_no_text_pages", "trace_lt_gettext_pages"):
        if r[k]: T[k] += 1
        r[k] = r[k][:12]
    for k in ("inv3", "opacity0", "white", "tiny"):
        if r[k]: T[k] += 1
    out.write(json.dumps(r, sort_keys=True) + "\n")
    if n % 300 == 0: print(n, dict(T), flush=True)
print("DONE", len(E), dict(T))
