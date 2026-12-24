"""Score Astra's returned Batch 005 results. Usage: score_astra_returns.py <returns folder> <B texts folder> <key.json> <out.csv>

Astra's status is accepted for a page only when its own whole reading is present and covers the page; otherwise the page
stays AI_PARTLY_READ. Differences are recomputed here from the two texts, not taken from Astra's list alone.
Control items are scored for detection and never enter the page results. The human review status is never set here.
"""
import csv, difflib, hashlib, json, re, sys
from pathlib import Path

W = lambda s: re.findall(r"[a-z0-9]+", re.sub(r"\[(handwriting|signature|stamp|illegible)[^\]]*\]", " ", s.lower()))
MODAL = {"not", "no", "shall", "may", "must", "will", "should", "unless", "except", "provided", "or", "and", "only"}

def compare(ours, theirs):
    a, b = W(ours), W(theirs); sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    diff = [(" ".join(a[i:j]), " ".join(b[k:l])) for t, i, j, k, l in sm.get_opcodes() if t != "equal"]
    cover = sum(m.size for m in sm.get_matching_blocks()) / max(1, len(a))
    crit = [d for d in diff if any(x.isdigit() or any(c.isdigit() for c in x) or x in MODAL for x in " ".join(d).split())]
    return cover, diff, crit

def main(ret, texts, key, out):
    ret, texts = Path(ret), Path(texts); K = {k["item_id"]: k for k in json.loads(Path(key).read_text(encoding="utf-8"))}
    res = {r["item_id"]: r for f in ret.rglob("page_results.csv") for r in csv.DictReader(f.open(encoding="utf-8-sig"))}
    find = {}
    for f in ret.rglob("findings.jsonl"):
        for l in f.read_text(encoding="utf-8-sig").splitlines():
            if l.strip(): r = json.loads(l); find.setdefault(r["item_id"], []).append(r)
    read = {f.stem: f.read_text(encoding="utf-8-sig") for f in ret.rglob("readings/*.txt")}
    rows, hit, tot, copied = [], 0, 0, 0
    for f in sorted(texts.rglob("*.txt")):
        it, ours = f.stem, f.read_text(encoding="utf-8"); th = read.get(it, ""); cover, diff, crit = compare(ours, th) if th else (0, [], [])
        if it in K:
            for p in K[it]["planted"]:
                tot += 1; hit += any(p["was"].lower() in x["printed_text"].lower() and p["now"].lower() in x["transcribed_text"].lower() for x in find.get(it, []))
            copied += bool(th) and cover > .999; continue
        h = hashlib.sha256(f.read_bytes()).hexdigest(); r = res.get(it, {})
        st = "AI_NOT_REVIEWED" if not th and not r else "AI_PARTLY_READ" if cover < .9 or r.get("transcription_sha256") != h else "AI_DIFFERENCES_FOUND" if diff or find.get(it) else "AI_MATCHES_PAGE"
        rows.append({"item_id": it, "transcription_sha256": h, "ai_review_status": st, "reader_status": r.get("ai_review_status", ""), "words_covered": round(cover, 4), "differences": len(diff), "with_number_or_modal": len(crit), "findings_reported": len(find.get(it, [])), "human_review_status": "NOT_REVIEWED"})
    with open(out, "w", encoding="utf-8", newline="") as o: w = csv.DictWriter(o, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(f"pages {len(rows)}; planted errors reported {hit} of {tot}; control readings identical to the planted text {copied}")
    for s in sorted({r["ai_review_status"] for r in rows}): print(s, sum(r["ai_review_status"] == s for r in rows))

if __name__ == "__main__": main(*sys.argv[1:5])
