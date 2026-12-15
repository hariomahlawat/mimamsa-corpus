"""Adverse probe: take copies a rule ESTABLISHED, remove one physical page (first, a middle one, last) in memory,
and re-apply the same rule. A sound rule must refuse every altered copy. Nothing is written back to the corpus."""
import sys, json, random, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
import qualify as q
RULES = {"SC-1": q.rule_sc1, "SC-2": q.rule_sc2, "SC-3": q.rule_sc3}
cache = Cache(sys.argv[1]); recs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
per = int(sys.argv[4]) if len(sys.argv) > 4 else 40
random.seed(20261215); out = []; tally = collections.Counter()
for rid, fn in RULES.items():
    pool = [r for r in recs if r["source_completeness"].get("rule") == rid and r["file_integrity"]["pages"] >= 3]
    for r in random.sample(pool, min(per, len(pool))):
        m = json.loads(cache.read(f"data/meta/{r['doc_id']}.json")); b = cache.read(m["raw_path"])
        n = r["file_integrity"]["pages"]
        for where, k in (("first", 0), ("middle", n // 2), ("last", n - 1)):
            pdf = fitz.open(stream=b, filetype="pdf"); pdf.delete_page(k)
            good, ev = fn([p.get_text("text") for p in pdf]); pdf.close()
            tally[(rid, where, "FALSE_ACCEPTANCE" if good else "refused")] += 1
            out.append({"doc_id": r["doc_id"], "original_sha256": r["original_sha256"], "rule": rid, "removed": where,
                        "removed_page": k + 1, "pages": n, "result": "FALSE_ACCEPTANCE" if good else "REFUSED",
                        "reason": None if good else ev.get("reason", "page label or total does not match")})
with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as f:
    for o in out: f.write(json.dumps(o, sort_keys=True) + "\n")
for k, v in sorted(tally.items()): print(v, k)
