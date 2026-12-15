"""Ground-truth probe for SC-5 / SC-5s. Copies whose completeness is already established by a declared total or an
issuing body's signature (SC-1, SC-1b, SC-4) are cut to every proper prefix (pages 1..k, k < n) in memory. Each
prefix is an incomplete copy by construction; the rule must refuse it. Also removes the first and a middle page."""
import sys, json, re, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
import qualify3 as q
cache = Cache(sys.argv[1]); out = sys.argv[2]
truth = []
for f in sys.argv[3:]:
    truth += [json.loads(l) for l in open(f, encoding="utf-8")]
truth = [t for t in truth if t["completeness_rule"] in ("SC-1", "SC-1b", "SC-4") and t["doc_id"].startswith(("hc-", "aft-"))]
tally = collections.Counter(); rows = []
for t in truth:
    g = re.match(r"(aft-[a-z]+|hc-[a-z]+)", t["doc_id"]).group(1)
    m = json.loads(cache.read(f"data/meta/{t['doc_id']}.json"))
    pdf = fitz.open(stream=cache.read(m["raw_path"]), filetype="pdf"); pt = [p.get_text("text") for p in pdf]; pdf.close()
    n = len(pt); full, _ = q.rule_sc5(pt)
    tally[(g, "complete copy accepted" if full else "complete copy not accepted")] += 1
    bad = [k for k in range(1, n) if q.rule_sc5(pt[:k])[0]]
    tally[(g, "copies tested")] += 1; tally[(g, "prefixes tested")] += n - 1; tally[(g, "prefixes FALSELY ACCEPTED")] += len(bad)
    if bad: tally[(g, "copies with a falsely accepted prefix")] += 1
    if 1 in bad: tally[(g, "page-1-only falsely accepted")] += 1
    other = 0
    if full and n >= 3:
        for k in (0, n // 2):
            if q.rule_sc5(pt[:k] + pt[k + 1:])[0]: other += 1
        tally[(g, "first/middle removals FALSELY ACCEPTED")] += other; tally[(g, "first/middle removals tested")] += 2
    rows.append({"doc_id": t["doc_id"], "original_sha256": t["original_sha256"], "ground_truth_rule": t["completeness_rule"], "pages": n,
                 "complete_copy_accepted": full, "falsely_accepted_prefix_lengths": bad, "falsely_accepted_first_or_middle_removals": other})
with open(out, "w", encoding="utf-8", newline="\n") as f:
    for r in rows: f.write(json.dumps(r, sort_keys=True) + "\n")
for k, v in sorted(tally.items()): print(v, k)
