"""Compare V3-S1 runs (baseline, s2, s3, s3notes) and list per-query movements. Counts only; no document text.

  python -I compare_runs.py <runs dir>
"""
import json, sys
from pathlib import Path

d = Path(sys.argv[1])
runs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json")) if p.stem in ("baseline", "s2", "s3", "s3notes")}
order = [k for k in ("baseline", "s2", "s3", "s3notes") if k in runs]
out = []
for cls in ("situation", "name"):
    out.append(f"\n{cls}: " + " | ".join(f"{k}: at1 {runs[k]['judgments']['summary'][cls]['first_relevant_at_1']}, top10 {runs[k]['judgments']['summary'][cls]['any_relevant_in_top_10']}, top20 {runs[k]['judgments']['summary'][cls]['any_relevant_in_top_20']}, MRR {runs[k]['judgments']['summary'][cls]['mrr']}" for k in order))
b = {r["id"]: r for r in runs["baseline"]["judgments"]["rows"]}
for k in order[1:]:
    for r in runs[k]["judgments"]["rows"]:
        x, y = b[r["id"]]["first_relevant_rank"], r["first_relevant_rank"]
        if x != y:
            out.append(f"  {k} {r['id']}: first relevant rank {x} -> {y}")
for k in order:
    for m, s in runs[k]["provisions"]["summary"].items():
        out.append(f"provisions {k} {m}: found@5 {s['gold_found_at_5']}, @10 {s['gold_found_at_10']}, @20 {s['gold_found_at_20']} of {s['gold_elements']}; first@1 {s['first_gold_at_1']}/{s['questions']}; recall {s['mean_recall_at_5']}/{s['mean_recall_at_10']}/{s['mean_recall_at_20']}; MRR {s['mrr']}")
    out.append(f"lookups {k}: {json.dumps(runs[k]['lookups']['summary'])}")
    out.append(f"latency {k}: judgments {runs[k]['judgments']['latency_ms']} provisions {runs[k]['provisions']['latency_ms']}")
print("\n".join(out))
