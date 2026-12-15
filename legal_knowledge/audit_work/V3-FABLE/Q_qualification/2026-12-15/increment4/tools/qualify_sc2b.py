"""SC-2b: consolidated statute print without a closing signature block. Read-only.
Conditions: (1) every page prints its own number, 1..N; (2) the arrangement lists sections 1..K without a gap;
(3) every number 1..K occurs as a heading in the body in non-decreasing page order positions; (4) end anchor: the
last item the arrangement names (section K, or a Schedule named after it) has its heading on the final physical
page, and that page is a short page (under 70% of the median page's text), i.e. the print stops there.
Usage: python -I qualify_sc2b.py <cache_root> probe|run <doc_id>..."""
import sys, json, re, statistics
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
NUMLINE = re.compile(r"(?m)^[ \t]*(\d{1,4})[ \t]*$")
def heads(t):
    out = set()
    for m in re.finditer(r"(?m)^[^\w\n]{0,4}(?:\d{0,3}\*{0,3}\[)?[ \t]*(\d{1,3})[A-Z]{0,3}(?:[ \t]*[\u2014\u2013-][ \t]*(\d{1,3})[A-Z]{0,3})?\.(?=[ \t]|$|[^\d])", t):
        lo = int(m.group(1)); hi = int(m.group(2) or lo)
        out.update(range(lo, hi + 1) if 0 < hi - lo < 40 else [lo])
    return out
def rule(pt):
    n = len(pt)
    for i, t in enumerate(pt, 1):
        m = NUMLINE.search(t[:200])
        if not m or int(m.group(1)) != i: return False, {"reason": "printed page numbers not 1..N", "page": i}
    arr = [i for i, t in enumerate(pt, 1) if re.search(r"ARRANGEMENT OF (SECTIONS|CLAUSES)", t)]
    if not arr or arr[0] != 1: return False, {"reason": "arrangement does not open the print"}
    # body starts on the first page after page 1 where heading 1 recurs
    b0 = next((i for i in range(2, n + 1) if 1 in heads(pt[i - 1]) and not re.search(r"ARRANGEMENT OF", pt[i - 1])
               and re.search(r"(?i)short title|title and extent|enacted|preamble|whereas", pt[i - 1])), None)
    if not b0: return False, {"reason": "start of body not found"}
    in_arr = set().union(*[heads(pt[i - 1]) for i in range(1, b0 + 1)])
    k = max(in_arr); 
    if [s for s in range(1, k + 1) if s not in in_arr]: return False, {"reason": "arrangement has gaps", "missing": [s for s in range(1, k + 1) if s not in in_arr][:10]}
    in_body = set().union(*[heads(pt[i - 1]) for i in range(b0, n + 1)])
    miss = [s for s in range(1, k + 1) if s not in in_body]
    if miss: return False, {"reason": "sections missing in body", "missing": miss[:10], "k": k}
    sched_named = bool(re.search(r"(?m)^[ \t]*(THE )?SCHEDULE", "\n".join(pt[:b0 - 1])))
    last = pt[-1]
    if sched_named: ok_item = bool(re.search(r"(?m)^[ \t]*(THE )?SCHEDULE", last)); item = "schedule"
    else: ok_item = k in heads(last); item = f"section {k}"
    if not ok_item: return False, {"reason": "last named item does not begin on the final page", "item": item, "k": k}
    med = statistics.median(len(t) for t in pt[b0 - 1:-1])
    if len(last) >= 0.7 * med: return False, {"reason": "final page is not a short page", "k": k}
    return True, {"pages": n, "last_section": k, "body_first_page": b0, "end_anchor": f"{item} heading on final page; final page short ({len(last)} of median {int(med)} chars)"}
if __name__ == "__main__":
    c = Cache(sys.argv[1]); mode = sys.argv[2]
    for d in sys.argv[3:]:
        m = json.loads(c.read(f"data/meta/{d}.json")); pt = [p.get_text("text") for p in fitz.open(stream=c.read(m["raw_path"]), filetype="pdf")]
        ok, ev = rule(pt)
        if mode == "run": print(json.dumps({"doc_id": d, "original_sha256": m["sha256"], "accepted": ok, "evidence": ev}))
        else:
            n = len(pt); fa = [p for p in range(1, n) if rule(pt[:p])[0]] + [f"-first" for _ in [0] if rule(pt[1:])[0]] + [f"-mid{j}" for j in (n // 2,) if rule(pt[:j] + pt[j + 1:])[0]]
            print(json.dumps({"doc_id": d, "pages": n, "whole_accepted": ok, "why": ev.get("reason"), "altered_copies_accepted": fa}))
