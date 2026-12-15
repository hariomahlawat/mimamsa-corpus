"""Preliminary test: is a curated 'associated_with_provision' edge borne out by the judgment text?

Reads the local taxonomy outputs (not in git) and local corpus text (not in git). Prints aggregates only:
no filename, party name or path is written. A 'mention' is a weak signal: the text names the provision
number near the word section/rule/article. It does not show the judgment decides anything about it.

  python -I edge_support_test.py --nomenclature <dir> --meta-index <meta_index.tsv> --text-dir <corpus text dir>
"""
import argparse, json, collections, re, os
ap = argparse.ArgumentParser()
for x in ("nomenclature", "meta-index", "text-dir"): ap.add_argument("--" + x, required=True)
ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "EDGE_SUPPORT_RESULTS.json"))
a = ap.parse_args()
L = lambda f: [json.loads(l) for l in open(os.path.join(a.nomenclature, f + ".jsonl"), encoding="utf-8") if l.strip()]
E, F = L("EDGES"), L("FILES")
have = {x[:-4] for x in os.listdir(a.text_dir)}
rows = [l.rstrip("\n").split("\t") for l in open(a.meta_index, encoding="utf-8")]
bydate = collections.defaultdict(list)
for r in rows[1:]:
    if len(r) > 7: bydate[r[2]].append(r)
STOP = {"union", "india", "state", "others", "versus", "anr", "ors", "singh", "kumar", "another", "through", "secretary"}
tok = lambda s: {w for w in re.findall(r"[a-z]{4,}", (s or "").lower()) if w not in STOP}
per = collections.defaultdict(list)
for e in E:
    if e["source"].startswith("COPY:") and e["edge_kind"] == "associated_with_provision" and e["target"]:
        per[e["source"][5:]].append(e)
WORD = {"s": r"(?:sections?|secs?\.?|ss?\.|u/s)", "r": r"(?:rules?|rr?\.)", "art": r"(?:articles?|arts?\.)"}
st = collections.Counter(); bybasis = collections.defaultdict(collections.Counter); seen = set()
for f in F:
    p = f["parse"]; es = per.get(f["sha256"])
    if not es: continue
    st["files_with_provision_edge"] += 1
    d = p.get("judgment_date")
    if not d: st["filename_has_no_date"] += 1; continue
    c = [r for r in bydate.get(d, []) if tok(p.get("case_name")) & tok(r[6] + " " + r[7])]
    if len(c) != 1: st["no_corpus_match" if not c else "ambiguous_corpus_match"] += 1; continue
    st["matched_to_one_corpus_document"] += 1
    if c[0][0] not in have: st["matched_but_text_not_downloaded"] += 1; continue
    t = open(os.path.join(a.text_dir, c[0][0] + ".txt"), encoding="utf-8", errors="replace").read()
    st["files_tested"] += 1
    for e in es:
        m = re.match(r"PROV:[A-Z]+-\d+:(s|r|art)\.(\w+)", e["target"])
        if not m or (c[0][0], e["target"]) in seen: continue
        seen.add((c[0][0], e["target"]))
        ok = bool(re.search(WORD[m.group(1)] + r"[\s\d,/and&to()A-Z-]{0,40}?\b" + re.escape(m.group(2)) + r"\b", t, re.I))
        bybasis[f"{e.get('basis')}/{e.get('instrument_basis')}"]["mentioned" if ok else "not_mentioned"] += 1
        st["edges_tested"] += 1; st["edges_mentioned"] += ok
out = {"note": "Preliminary. Aggregates only. Matching is by filename date plus one party word; unmatched files are not evidence either way.",
       "counts": dict(st), "by_basis": {k: dict(v) for k, v in sorted(bybasis.items())}}
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1); print(json.dumps(out, indent=1))
