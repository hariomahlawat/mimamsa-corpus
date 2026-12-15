"""Increment 3. Judgments and orders with running page numbers but no printed total. Read-only, single process.

Usage: python -I qualify3.py <cache_root> <increment1 QUALIFICATION_RECORDS.jsonl> <fetch_plan.json> <out_dir> <already_qualified.jsonl>...

SC-5   page 1 opens with the court's title block; every later physical page i prints its own number i in the same
       place (all at the head, or all at the foot); the last page closes with the signing block; and no earlier page
       does. Both ends anchored, no gap between. There is no declared total, so this is weaker evidence than SC-1.
       The signing block must be the court's terminal block (reportability lines, or the order-date line), not a
       bare "JUDGE"/"MEMBER": version 1 accepted truncated copies on those words and was withdrawn. A single-page
       variant (SC-5s) was also withdrawn: page 1 alone of a longer judgment passed it in 102 of 2,220 known-complete copies.
"""
import sys, re, json, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
TOOL = "fable-qualify3/2"
START = re.compile(r"HIGH\s+COURT|ARMED\s+FORCES\s+TRIBUNAL|SUPREME\s+COURT|Court\s+No\.?\s*-|Case\s*:-", re.I)
# The court's own terminal block, not merely a signature word: a ground-truth probe showed that "JUDGE", "J." and
# "MEMBER" also close earlier pages (and page 1), so those words alone accepted truncated copies.
END = re.compile(r"Whether\s+(the\s+)?(order|judgment)?\s*(is\s+)?(speaking|reportable|approved)[\s\S]{0,160}Whether|Order\s+Date\s*:-", re.I)
STAMP = re.compile(r"(?s)\n[^\n]{0,40}\n\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}\nI (attest|am the author)[^\n]*\n[^\n]*\n?[^\n]*\n?\s*$|Digitally signed by.*$|Signature Not Verified.*$")
def strip(t): return STAMP.sub("\n", t)
def has_num(seg, i):
    return bool(re.search(rf"(?m)^[ \t]*[\[\(\-\u2013:. ]{{0,3}}{i}[ \t]*[\]\)\-\u2013:. ]{{0,3}}[ \t]*$", seg) or
                re.search(rf"\b{i}\s*\|\s*P\s*a\s*g\s*e", seg) or re.search(rf"(?i)\bPage\s*(No\.?)?\s*[-:]?\s*{i}\b(?!\s*of)", seg))
def tail_of(t, k=450): return strip(t).rstrip()[-k:]

def rule_sc5(pt):
    n = len(pt)
    if not START.search(pt[0][:700]): return False, {"reason": "page 1 does not open with a court title block"}
    if not END.search(tail_of(pt[-1])): return False, {"reason": "last page does not close with a signing block"}
    if n < 2: return False, {"reason": "single page: no page sequence to test (the single-page variant was withdrawn after the ground-truth probe)"}
    early = [i for i in range(1, n) if END.search(tail_of(pt[i - 1]))]
    if early: return False, {"reason": "an earlier page also closes with a signing block", "page": early[0]}
    head = all(has_num(pt[i - 1][:220], i) for i in range(2, n + 1))
    foot = all(has_num(strip(pt[i - 1]).rstrip()[-160:], i) for i in range(2, n + 1))
    if not (head or foot): return False, {"reason": "pages do not each print their own running number in one place"}
    if n >= 3 and START.search(pt[1][:120]) and not has_num(pt[1][:220], 2):
        return False, {"reason": "page 2 opens like a first page"}
    return True, {"pages": n, "running_numbers": f"2..{n}", "number_position": "head" if head else "foot"}

def main():
    cache = Cache(sys.argv[1]); recs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
    plan = set(json.load(open(sys.argv[3], encoding="utf-8"))["canonical"]["doc_ids"])
    out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
    done = set()
    for f in sys.argv[5:]: done |= {json.loads(l)["doc_id"] for l in open(f, encoding="utf-8")}
    q, tally = [], collections.Counter()
    for r in recs:
        d = r["doc_id"]
        if d in done or d not in plan or r["file_integrity"]["state"] != "VERIFIED": continue
        if not (d.startswith(("hc-", "aft-", "sc-")) or r.get("doc_type") in ("judgment", "order")): continue
        if r["text_fidelity"]["state"] not in ("REDERIVED_IDENTICAL", "REDERIVED_NEAR"): continue
        g = re.match(r"(aft-[a-z]+|hc-[a-z]+|sc|[a-z0-9]+)", d).group(1)
        m = json.loads(cache.read(f"data/meta/{d}.json"))
        pdf = fitz.open(stream=cache.read(m["raw_path"]), filetype="pdf"); pt = [p.get_text("text") for p in pdf]; pdf.close()
        good, ev = rule_sc5(pt)
        if good:
            rid = "SC-5"; tally[(g, rid)] += 1
            q.append({"doc_id": d, "original_sha256": r["original_sha256"], "derived_text_sha256": r["derived_text_sha256"],
                      "corpus_revision": r["corpus_revision"], "pages": len(pt), "bytes": r["file_integrity"]["bytes"],
                      "completeness_rule": rid, "completeness_evidence": ev, "text_fidelity": r["text_fidelity"]["state"],
                      "legal_validity": "NOT_ASSESSED", "tool": TOOL})
        else: tally[(g, "no: " + ev["reason"][:48])] += 1
    with open(out / "QUALIFIED_SUBSET_INCREMENT3.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for x in q: f.write(json.dumps(x, sort_keys=True, ensure_ascii=True) + "\n")
    for k, v in sorted(tally.items()): print(v, k)
    print("TOTAL", len(q), collections.Counter(x["completeness_rule"] for x in q))
if __name__ == "__main__": main()
