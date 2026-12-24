"""Find the pages of a library that are pictures of a page with a text layer behind them: a scanner's reading, not the printed text,
although the library records them as pdf_text. A page counts when one image covers more than COVER of it and the PDF draws at least half
of its characters invisibly, as a scanner's layer is. The page decides, never a file name. A page with a large image and visible text is
listed apart and does not count: it is a printed page with a watermark, or one with a picture pasted in (seen in Delhi High Court files).

usage: scan_page_pictures.py <site folder> <generation> <out.json> [--workers N]
"""
import hashlib, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

FORMAT = "mimamsa-page-pictures/1"
COVER = 0.6
FEW = 400   # characters: a full printed page holds far more, so most of what is printed is probably not in the text


def of(page):
    """(share of the page the largest image covers, share of the characters drawn invisibly or None without text)"""
    import fitz
    whole = abs(page.rect)   # as shown; image boxes are given before the page is turned, so they are turned too
    cover = max((abs(fitz.Rect(i["bbox"]) * page.rotation_matrix & page.rect) for i in page.get_image_info()), default=0) / whole if whole else 0
    if cover <= COVER: return cover, None
    spans = [(len(s["chars"]), s["type"] == 3) for s in page.get_texttrace()]
    n = sum(k for k, _ in spans)
    return cover, (sum(k for k, hidden in spans if hidden) / n if n else None)


def document(job):
    import fitz
    fitz.TOOLS.mupdf_display_errors(False)
    vault, doc_id, sha, pages = job
    data = (Path(vault) / sha[:2] / sha).read_bytes()
    if hashlib.sha256(data).hexdigest() != sha: raise SystemExit(f"VAULT_HASH: {doc_id}")
    out = {}
    with fitz.open(stream=data, filetype="pdf") as f:
        for p in pages:
            cover, hidden = of(f[p - 1])
            if cover > COVER: out[p] = hidden
    return doc_id, sha, out


def main(site, generation, out, workers):
    site = Path(site); jobs = []; count = {}
    for line in open(site / "generations" / generation / "records/derived_text.jsonl", encoding="utf-8"):
        d = json.loads(line); pages = [p["page"] for p in d["pages"] if p["method"] == "pdf_text" and p["char_count"] > 0]
        count.update({(d["doc_id"], d["source_copy_sha256"], p["page"]): p["char_count"] for p in d["pages"]})
        if pages: jobs.append((str(site / "vault/sha256"), d["doc_id"], d["source_copy_sha256"], pages))
    docs, looked = [], sum(len(j[3]) for j in jobs)
    with ProcessPoolExecutor(workers) as ex:
        for doc_id, sha, found in ex.map(document, jobs, chunksize=8):
            seen = sorted(p for p, h in found.items() if h is not None and h < 0.5)
            hidden = sorted(set(found) - set(seen))
            if found: docs.append({"doc_id": doc_id, "sha256": sha, "pages": hidden, "few_words_pages": [p for p in hidden if count[doc_id, sha, p] <= FEW], "visible_text_pages": seen})
    docs.sort(key=lambda d: (d["doc_id"], d["sha256"]))
    r = {"format": FORMAT, "generation": generation, "rule": f"one image covers more than {COVER:.0%} of a pdf_text page that has text, and at least half of its characters are drawn invisibly", "pages_looked_at": looked, "documents": docs}
    b = (json.dumps(r, indent=1) + "\n").encode(); Path(out).write_bytes(b)
    print(f"{looked} pages looked at; {sum(len(d['pages']) for d in docs)} pictures in {sum(bool(d['pages']) for d in docs)} documents, {sum(len(d['few_words_pages']) for d in docs)} of them with at most {FEW} characters; {sum(len(d['visible_text_pages']) for d in docs)} pages with a large image and visible text left out; sha256 {hashlib.sha256(b).hexdigest()}")


if __name__ == "__main__":
    a = sys.argv[1:]; w = 4
    if "--workers" in a: i = a.index("--workers"); w = int(a[i + 1]); del a[i:i + 2]
    if len(a) != 3: raise SystemExit(__doc__)
    main(*a, w)
