"""C6-01 v1 r3 re-read (review F-08 / A5): render the identity regions of the 32 held copies at 150 dpi or more.

Usage (PyMuPDF 1.26 and Pillow needed; not in requirements.txt):
    python -I -B c6_v1_r3_render.py <out_dir> c6_v1_r3_render_plan.json <cas_root> <hf_fetch_dir>
<cas_root> holds <sha[:2]>/<sha256>; <hf_fetch_dir> holds <sha256>.pdf (the HF corpus revision 5524c3d9 fetch).
Writes one grayscale PNG per entry (<sha8>_r150.png, regions stacked top to bottom) and render_log.json with the
PNG sha256, the regions and dpi, and the re-hash of the held file. The PNGs are NOT committed (not preserved);
their hashes are recorded in the r3 recheck register so that a re-run can be compared byte for byte.
Plan item kinds: mast (page-1 top fraction, 150 dpi); sro (running head 170 dpi, then the S.R.O. located through the
text layer, 170 dpi); band (page fraction y0-y1 at a stated dpi); text (around a text-layer hit); sheet (contact
sheet of all pages at 22 dpi, for page structure only, not for reading)."""
import sys, os, re, json, hashlib, io
import fitz
from PIL import Image
CAS = sys.argv[3]
HF = sys.argv[4]
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
def held(sha):
    for p in (os.path.join(CAS, sha[:2], sha), os.path.join(HF, sha + ".pdf")):
        if os.path.isfile(p): return p
    raise SystemExit("missing " + sha)
def pix(page, clip, dpi):
    pm = page.get_pixmap(dpi=dpi, clip=clip, colorspace=fitz.csGRAY)
    return Image.open(io.BytesIO(pm.tobytes("png")))
def find_sro(page, n):
    words = page.get_text("words")
    num = n.split("(")[0]
    for i, w in enumerate(words):
        t = w[4]
        if re.fullmatch(r"S\.?R\.?O\.?", t) or re.match(r"S\.?R\.?O\.?\d", t):
            nxt = " ".join(x[4] for x in words[i:i+3])
            if re.search(r"S\.?R\.?O\.?\s*" + re.escape(num) + r"\b", nxt):
                return fitz.Rect(w[:4])
    return None
plan = json.load(open(sys.argv[2], encoding="utf-8"))
log = {}
for sha, spec in plan.items():
    doc = fitz.open(held(sha))
    imgs, notes = [], []
    for item in spec:
        kind, pno = item[0], item[1]
        page = doc[pno - 1]; r = page.rect
        if kind == "mast":
            imgs.append(pix(page, fitz.Rect(r.x0, r.y0, r.x1, r.y0 + r.height * item[2]), 150)); notes.append(f"p{pno} top {item[2]} @150")
        elif kind == "sro":
            imgs.append(pix(page, fitz.Rect(r.x0, r.y0, r.x1, r.y0 + r.height * 0.07), 170)); notes.append(f"p{pno} running head @170")
            b = find_sro(page, item[2])
            if b:
                clip = fitz.Rect(r.x0, max(r.y0, b.y0 - 70), r.x1, min(r.y1, b.y0 + 200))
                imgs.append(pix(page, clip, 170)); notes.append(f"p{pno} S.R.O. {item[2]} located by text layer @170")
            else:
                imgs.append(pix(page, r, 150)); notes.append(f"p{pno} full @150 (S.R.O. {item[2]} not located in text layer)")
        elif kind == "band":
            y0, y1, dpi = item[2], item[3], item[4]
            imgs.append(pix(page, fitz.Rect(r.x0, r.y0 + r.height * y0, r.x1, r.y0 + r.height * y1), dpi)); notes.append(f"p{pno} band {y0}-{y1} @{dpi}")
        elif kind == "text":
            q = item[2]; hits = page.search_for(q)
            if hits:
                b = hits[0]; clip = fitz.Rect(max(r.x0, b.x0 - 40), max(r.y0, b.y0 - 25), min(r.x1, b.x1 + 160), min(r.y1, b.y1 + 60))
                imgs.append(pix(page, clip, item[3])); notes.append(f"p{pno} around '{q}' @{item[3]}")
            else:
                notes.append(f"p{pno} '{q}' NOT FOUND in text layer")
        elif kind == "sheet":
            th = [pix(doc[i], doc[i].rect, 22) for i in range(len(doc))]
            w, h = max(t.width for t in th), max(t.height for t in th); cols = 7
            sheet = Image.new("L", (w * cols, h * ((len(th) + cols - 1) // cols)), 255)
            for i, t in enumerate(th): sheet.paste(t, ((i % cols) * w, (i // cols) * h))
            imgs.append(sheet); notes.append(f"contact sheet of all {len(doc)} pages @22")
    W = max(i.width for i in imgs); H = sum(i.height for i in imgs) + 8 * len(imgs)
    out = Image.new("L", (W, H), 255); y = 0
    for i in imgs: out.paste(i, (0, y)); y += i.height + 8
    fn = os.path.join(OUT, sha[:8] + "_r150.png"); out.save(fn, optimize=False)
    log[sha] = {"file": os.path.basename(fn), "png_sha256": hashlib.sha256(open(fn, "rb").read()).hexdigest(), "regions": notes,
                "held_sha256": hashlib.sha256(open(held(sha), "rb").read()).hexdigest(), "size": [W, H]}
json.dump(log, open(os.path.join(OUT, "render_log.json"), "w", encoding="utf-8"), indent=1)
print(len(log), "rendered")
