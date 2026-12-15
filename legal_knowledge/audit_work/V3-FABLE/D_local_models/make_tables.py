"""Print markdown tables from LOCAL_MODEL_RESULTS.json.   python -I make_tables.py [LOCAL_MODEL_RESULTS.json]"""
import json, sys

R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "LOCAL_MODEL_RESULTS.json", encoding="utf-8"))["models"]
g = lambda d, *ks: (g(d.get(ks[0]) or {}, *ks[1:]) if len(ks) > 1 else d.get(ks[0])) if isinstance(d, dict) else None
f = lambda x, n=2: "" if x is None else (f"{x:.{n}f}" if isinstance(x, float) else str(x))
ci = lambda d: "" if not d else f"{d['mean']:+.2f} ({d['ci95'][0]:.2f} to {d['ci95'][1]:.2f})"
names = list(R)
print("ANSWER keys:", sorted((R[names[0]].get("ANSWER") or {}).keys()))
print("ABSTAIN keys:", sorted((R[names[0]].get("ABSTAIN") or {}).keys()))
rows = [
    ("File size, GB", lambda m: f(m.get("size_gb"))),
    ("GPU layers (-1 = all)", lambda m: f(m.get("gpu_layers"))),
    ("Questions run", lambda m: f(m.get("questions"))),
    ("Load time, s", lambda m: f(m.get("load_seconds"), 1)),
    ("Peak RAM, MB", lambda m: f(m.get("peak_ram_mb"))),
    ("Peak VRAM, MB", lambda m: f(m.get("peak_vram_mb"))),
    ("Seconds per call: stage label", lambda m: f(g(m, "latency", "STAGE", "mean_seconds"), 1)),
    ("Seconds per call: terms", lambda m: f(g(m, "latency", "TERMS", "mean_seconds"), 1)),
    ("Seconds per call: issue extraction", lambda m: f(g(m, "latency", "ISSUES", "mean_seconds"), 1)),
    ("Seconds per call: provision selection (4,400-token contents)", lambda m: f(g(m, "latency", "SELECT", "mean_seconds"), 1)),
    ("Seconds per call: answer draft", lambda m: f(g(m, "latency", "ANSWER", "mean_seconds"), 1)),
    ("Stage classification accuracy", lambda m: f(g(m, "STAGE", "accuracy"))),
    ("Terms: retrieval recall@10, plain query (no model)", lambda m: f(g(m, "TERMS_SET2", "primary_recall@10", "plain"))),
    ("Terms: with glossary (no model)", lambda m: f(g(m, "TERMS_SET2", "primary_recall@10", "glossary"))),
    ("Terms: with model terms", lambda m: f(g(m, "TERMS_SET2", "primary_recall@10", "model_terms"))),
    ("Terms: glossary + model terms", lambda m: f(g(m, "TERMS_SET2", "primary_recall@10", "glossary_plus_model_terms"))),
    ("Terms: gain of model terms over glossary alone", lambda m: ci(g(m, "TERMS_SET2", "glossary_plus_model_minus_glossary"))),
    ("Terms: questions with no terms returned", lambda m: f(g(m, "TERMS_SET2", "questions_with_no_terms"))),
    ("Issues: valid JSON with all fields", lambda m: f(g(m, "ISSUES", "all_keys_and_types"))),
    ("Issues: recall@10 when issues are added to the query", lambda m: f(g(m, "ISSUES", "primary_recall@10_with_issues"))),
    ("Issues: gain over plain query", lambda m: ci(g(m, "ISSUES", "issues_minus_plain"))),
    ("Selection from contents: primary recall@8", lambda m: f(g(m, "SELECT", "primary_recall@8"))),
    ("Selection: returned items outside the author's lists (of about 8)", lambda m: f(g(m, "SELECT", "mean_returned_outside_authors_lists"), 1)),
    ("Consequential requirements: recall@8", lambda m: f(g(m, "CONSEQ", "consequential_recall@8"))),
    ("Consequential: returned items outside the author's lists", lambda m: f(g(m, "CONSEQ", "mean_returned_outside_authors_lists"), 1)),
]
for k in sorted((R[names[0]].get("ANSWER") or {}).keys()):
    rows.append(("Answer: " + k, lambda m, k=k: f(g(m, "ANSWER", k))))
for k in sorted((R[names[0]].get("ABSTAIN") or {}).keys()):
    rows.append(("No-evidence test: " + k, lambda m, k=k: f(g(m, "ABSTAIN", k))))
print("| Measure | " + " | ".join(names) + " |")
print("| --- |" + " --- |" * len(names))
for label, fn in rows:
    print(f"| {label} | " + " | ".join(fn(R[n]) for n in names) + " |")
