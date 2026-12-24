"""Score Astra's returned Batch 005 results. Usage: score_astra_returns.py <returns folder> <B texts folder> <key.json> <PAGE_INDEX.csv> <out.csv> <reviews.json>

Astra's status is accepted for a page only when its own whole reading is present and covers the page; otherwise the page
stays AI_PARTLY_READ. Differences are recomputed here from the two texts, not taken from Astra's list alone.
A control page is scored twice: its planted errors for detection, and the reader's own reading against the true text for the
page result. A reading that repeats a planted error was copied, not read. The human review is never set here.
The reviews file (mimamsa-transcription-reviews/1) uses the hash of the true text. VERIFIED needs a whole reading and no
difference; anything else that was read stays UNRESOLVED for a decision.
"""
import csv, difflib, hashlib, json, re, sys, time
from pathlib import Path

W = lambda s: re.findall(r"[a-z0-9]+", re.sub(r"\[(handwriting|signature|stamp|illegible)[^\]]*\]", " ", s.lower()))
MODAL = {"not", "no", "shall", "may", "must", "will", "should", "unless", "except", "provided", "or", "and", "only"}

def compare(ours, theirs):
    a, b = W(ours), W(theirs); sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    diff = [(" ".join(a[i:j]), " ".join(b[k:l])) for t, i, j, k, l in sm.get_opcodes() if t != "equal"]
    cover = sum(m.size for m in sm.get_matching_blocks()) / max(1, len(a))
    crit = [d for d in diff if any(x.isdigit() or any(c.isdigit() for c in x) or x in MODAL for x in " ".join(d).split())]
    return cover, diff, crit

def main(ret, texts, key, index, out, reviews):
    ret, texts = Path(ret), Path(texts); K = {k["item_id"]: k for k in json.loads(Path(key).read_text(encoding="utf-8"))}
    res = {r["item_id"]: r for f in ret.rglob("page_results.csv") for r in csv.DictReader(f.open(encoding="utf-8-sig"))}
    find = {}
    for f in ret.rglob("findings.jsonl"):
        for l in f.read_text(encoding="utf-8-sig").splitlines():
            if l.strip(): r = json.loads(l); find.setdefault(r["item_id"], []).append(r)
    read = {f.stem: f.read_text(encoding="utf-8-sig") for f in ret.rglob("readings/*.txt")}
    rows, hit, tot, copied, pages = [], 0, 0, 0, []; idx = {r["item_id"]: r for r in csv.DictReader(open(index, encoding="utf-8"))}
    for f in sorted(texts.rglob("*.txt")):
        it, shown = f.stem, f.read_text(encoding="utf-8"); th, k = read.get(it, ""), K.get(it); ours = k["true_text"] if k else shown
        cover, diff, crit = compare(ours, th) if th else (0, [], []); F = find.get(it, []); rep = False
        if k:
            for p in k["planted"]:
                got = [x for x in F if p["was"].lower() in x["printed_text"].lower() and p["now"].lower() in x["transcribed_text"].lower()]
                tot += 1; hit += bool(got); F = [x for x in F if x not in got]
            d2 = compare(shown, th)[1] if th else [1] * 9; rep = bool(th) and len(d2) < len(diff); copied += rep
        r = res.get(it, {}); h = hashlib.sha256(ours.encode()).hexdigest(); same_file = r.get("transcription_sha256") == hashlib.sha256(f.read_bytes()).hexdigest()
        st = "AI_NOT_REVIEWED" if not th and not r else "AI_PARTLY_READ" if cover < .9 or not same_file or rep else "AI_DIFFERENCES_FOUND" if diff or F else "AI_MATCHES_PAGE"
        rows.append({"item_id": it, "document_id": idx[it]["document_id"], "pdf_page": idx[it]["pdf_page"], "transcription_sha256": h, "ai_review_status": st, "reader_status": r.get("ai_review_status", ""), "words_covered": round(cover, 4), "differences": len(diff), "with_number_or_modal": len(crit), "findings_reported": len(F), "human_review_status": "NOT_REVIEWED"})
        oc = {"AI_MATCHES_PAGE": "VERIFIED", "AI_DIFFERENCES_FOUND": "UNRESOLVED", "AI_PARTLY_READ": "PARTIALLY_VERIFIED"}.get(st)
        if oc: pages.append({"doc_id": idx[it]["document_id"], "page": int(idx[it]["pdf_page"]), "corrected_page_text_sha256": h, "human_review": None,
                             "ai_review": {"outcome": oc, "by": "Astra (OpenAI ChatGPT)", "date": r.get("review_date") or time.strftime("%Y-%m-%d"), "evidence": f"Batch 005 v2 item {it}: whole-page reading compared by script"}})
    Path(reviews).write_text(json.dumps({"format": "mimamsa-transcription-reviews/1", "pages": pages}, indent=1), encoding="utf-8")
    with open(out, "w", encoding="utf-8", newline="") as o: w = csv.DictWriter(o, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(f"pages {len(rows)}; planted errors reported {hit} of {tot}; control pages where the reading repeats a planted error {copied}")
    for s in sorted({r["ai_review_status"] for r in rows}): print(s, sum(r["ai_review_status"] == s for r in rows))

if __name__ == "__main__": main(*sys.argv[1:7])
