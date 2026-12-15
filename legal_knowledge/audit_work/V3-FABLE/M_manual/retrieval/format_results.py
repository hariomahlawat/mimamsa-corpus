"""Print the result tables of EXPERIMENTS2_RESULTS.json as Markdown (aggregates only).  python -I format_results.py EXPERIMENTS2_RESULTS.json"""
import json, sys

d = json.load(open(sys.argv[1], encoding="utf-8"))


def cell(r, k):
    x = r[k]
    s = f"{x['mean']:.2f} [{x['ci95'][0]:.2f}, {x['ci95'][1]:.2f}]"
    return s


def delta(r, k):
    x = r[k]
    if "delta_vs_LEX[RAW]" not in x:
        return "baseline"
    lo, hi = x["delta_ci95"]
    mark = " **+**" if lo > 0 else (" **-**" if hi < 0 else "")
    return f"{x['delta_vs_LEX[RAW]']:+.2f} [{lo:+.2f}, {hi:+.2f}]{mark}"


for sn in ("SET1", "SET2"):
    T = d[sn]
    print(f"\n### {sn} ({d['sets'][sn]['questions']} questions)\n")
    if sn == "SET1":
        print("| Method | Primary recall@10 [95% interval] | Change against plain lexical [paired interval] | Primary recall@20 | First primary, mean reciprocal rank |")
        print("| --- | --- | --- | --- | --- |")
        for m, r in T.items():
            print(f"| `{m}` | {cell(r, 'primary_recall@10')} | {delta(r, 'primary_recall@10')} | {r['primary_recall@20']['mean']:.2f} | {r['mrr_first_primary']:.2f} |")
    else:
        print("| Method | Primary recall@10 [95% interval] | Change against plain lexical [paired interval] | Consequential recall@20 | Change [paired interval] | Consequential recall@50 | Questions with everything in top 20 |")
        print("| --- | --- | --- | --- | --- | --- | --- |")
        for m, r in T.items():
            print(f"| `{m}` | {cell(r, 'primary_recall@10')} | {delta(r, 'primary_recall@10')} | {r['consequential_recall@20']['mean']:.2f} | {delta(r, 'consequential_recall@20')} | {r['consequential_recall@50']['mean']:.2f} | {r['questions_with_every_primary_and_consequential_in_top20']} |")
print("\n### Graph completion from oracle seeds (SET2)\n")
print("| Edge type | Consequential provisions reachable in one hop | Mean neighbourhood size | Share of neighbourhood that is gold |")
print("| --- | --- | --- | --- |")
for k, v in d["graph_oracle_SET2"].items():
    print(f"| {k} | {v['consequential_reachable_in_one_hop']:.2f} | {v['mean_neighbourhood_size']} | {v['precision_of_neighbourhood']:.2f} |")
print("\n### Expansion sources\n")
print("| Source / set | Mean terms added | Questions with no terms | Share of gold provisions sharing a newly added word |")
print("| --- | --- | --- | --- |")
for k, v in d["expansion_sources"].items():
    print(f"| {k} | {v['mean_terms_added']} | {v['questions_with_no_terms']} | {v['mean_share_of_gold_provisions_sharing_a_new_word']:.2f} |")
print("\nLocal model:", json.dumps(d["local_model"]))
print("Embedding models:", json.dumps(d["embedding_models"]))
