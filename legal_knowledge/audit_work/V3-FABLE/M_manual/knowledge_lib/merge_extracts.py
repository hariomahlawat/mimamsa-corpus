"""Compare two independent extractions of the same stage and merge them into one candidate set.

Two extractors worked from the same source bundle without seeing each other's output. This tool
  1 pairs their candidates (shared evidence AND similar statements; one-to-one, best pairs first),
  2 reports agreement: how many statements both found, how many only one found, and for pairs whether the modality,
    basis and verdict agree,
  3 gives a capture-recapture estimate of how many distinct statements exist (rough: it assumes the extractors are
    independent and every statement is equally easy to find; both are false, so the estimate is a floor),
  4 writes the merged private set. A pair becomes one candidate (the member that passes the deterministic checker and
    carries more evidence); a disagreement on modality, basis or verdict is kept on the candidate as an open review
    item, never resolved here. A candidate that failed the checker and has no passing partner is held back and listed.

Agreement between two AI extractors is not evidence of legal correctness. It measures the extraction process only.

  python -I merge_extracts.py --a A.json --b B.json --va A.verification.json --vb B.verification.json
         --prefix HC --stage NAME --out merged.private.json --report AGREEMENT.json
"""
import argparse, collections, json, re

ap = argparse.ArgumentParser()
for k in ("a", "b", "va", "vb", "prefix", "stage", "out", "report"):
    ap.add_argument("--" + k, required=True)
ap.add_argument("--min-sim", type=float, default=0.30)
a = ap.parse_args()

STOP = set("a an the of to in on at by for and or is are was be been has have had it its this that with as from he his they their which may must shall will not no any such if when where under than then so but also".split())


def toks(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and len(w) > 2}


def evidence(c):
    ev = {x["unit"] for x in c.get("authority") or []}
    ev |= {re.sub(r"\(.*", "", x["unit"]) for x in c.get("authority") or []}
    ev |= {x["doc_id"] for x in c.get("judicial") or []}
    ev |= set(c.get("manual") or [])
    return ev


def load(p, vp):
    d = json.load(open(p, encoding="utf-8"))
    v = json.load(open(vp, encoding="utf-8"))
    fails = collections.defaultdict(list)
    for f in v["failures"]:
        fails[f[0]].append(":".join(str(x) for x in f[1:3]))
    return d, fails


A, FA = load(a.a, a.va)
B, FB = load(a.b, a.vb)
CA, CB = A["candidates"], B["candidates"]
ta, tb = [toks(c["statement"]) for c in CA], [toks(c["statement"]) for c in CB]
ea, eb = [evidence(c) for c in CA], [evidence(c) for c in CB]
pairs = []
for i in range(len(CA)):
    for j in range(len(CB)):
        if not (ea[i] & eb[j]):
            continue
        u = ta[i] | tb[j]
        sim = len(ta[i] & tb[j]) / len(u) if u else 0.0
        if sim >= a.min_sim:
            pairs.append((sim, i, j))
pairs.sort(reverse=True)
ma, mb = {}, {}
for sim, i, j in pairs:
    if i not in ma and j not in mb:
        ma[i], mb[j] = (j, sim), (i, sim)

weight = lambda c: len(c.get("authority") or []) + len(c.get("judicial") or [])
merged, held, n = [], [], 0
agree = collections.Counter()


def emit(c, origin, extra):
    global n
    n += 1
    r = dict(c)
    r["id"] = f"{a.prefix}-{n:03d}"
    r["origin"] = origin
    r.update(extra)
    merged.append(r)


for i, c in enumerate(CA):
    if i in ma:
        j, sim = ma[i]
        d = CB[j]
        pa, pb = c["id"] not in FA, d["id"] not in FB
        for f in ("modality", "modality_basis", "verdict", "kind"):
            agree[f] += c[f] == d[f]
        agree["pairs"] += 1
        if not pa and not pb:
            held.append({"origin": [c["id"], d["id"]], "checks_failed": sorted(set(FA[c["id"]] + FB[d["id"]]))})
            continue
        keep, other = (c, d) if (pa and (not pb or weight(c) >= weight(d))) else (d, c)
        dis = {f: [c[f], d[f]] for f in ("modality", "modality_basis", "verdict") if c[f] != d[f]}
        # links: keep the union, and record how many each extractor alone proposed (a link both proposed is marked both=True)
        keep_is_c = keep is c
        lk = {}
        for src_c in (c, d):
            for l in src_c.get("links") or []:
                if isinstance(l, dict) and l.get("type") and l.get("target"):
                    lk.setdefault((l["type"], l["target"]), set()).add("A" if src_c is c else "B")
        if c.get("links") is not None or d.get("links") is not None:
            keep = dict(keep); keep["links"] = [{"type": t, "target": g, "both": len(w) == 2} for (t, g), w in sorted(lk.items())]
        emit(keep, [c["id"], d["id"]], {"extractors": 2, "pair_similarity": round(sim, 2), "extractor_disagreement": dis or None,
                                        "partner_failed_checks": (FB[d["id"]] if keep_is_c else FA[c["id"]]) or None})
    elif c["id"] in FA:
        held.append({"origin": [c["id"]], "checks_failed": FA[c["id"]]})
    else:
        emit(c, [c["id"]], {"extractors": 1, "extractor_disagreement": None})
for j, d in enumerate(CB):
    if j in mb:
        continue
    if d["id"] in FB:
        held.append({"origin": [d["id"]], "checks_failed": FB[d["id"]]})
    else:
        emit(d, [d["id"]], {"extractors": 1, "extractor_disagreement": None})

m = agree["pairs"]
units_a = {re.sub(r"\(.*", "", x["unit"]) for c in CA for x in c.get("authority") or []}
units_b = {re.sub(r"\(.*", "", x["unit"]) for c in CB for x in c.get("authority") or []}
docs_a = {x["doc_id"] for c in CA for x in c.get("judicial") or []}
docs_b = {x["doc_id"] for c in CB for x in c.get("judicial") or []}
rep = {
    "note": "Process measurement only. Agreement between two AI extractors is not evidence of legal correctness.",
    "stage": a.stage, "pairing": f"shared evidence item and statement word overlap >= {a.min_sim} (Jaccard), one-to-one",
    "extractor_A": len(CA), "extractor_B": len(CB), "paired": m, "only_A": len(CA) - m, "only_B": len(CB) - m,
    "share_of_A_also_found_by_B": round(m / len(CA), 3), "share_of_B_also_found_by_A": round(m / len(CB), 3),
    "capture_recapture_estimate_of_distinct_statements": round(len(CA) * len(CB) / m) if m else None,
    "capture_recapture_caveat": "Assumes independent extractors and equal difficulty; both false. Pairing misses reworded duplicates, which inflates the estimate; shared blind spots deflate it. Use as an indication that neither extraction is complete, not as a count.",
    "within_pairs_agreement": {f: round(agree[f] / m, 3) for f in ("kind", "modality", "modality_basis", "verdict")} if m else {},
    "provisions_cited": {"A": len(units_a), "B": len(units_b), "both": len(units_a & units_b), "only_A": sorted(units_a - units_b), "only_B": sorted(units_b - units_a)},
    "judgments_cited": {"A": len(docs_a), "B": len(docs_b), "both": len(docs_a & docs_b), "only_A": sorted(docs_a - docs_b), "only_B": sorted(docs_b - docs_a)},
    "merged_candidates": len(merged), "merged_from_two_extractors": sum(1 for c in merged if c["extractors"] == 2),
    "merged_with_open_disagreement": sum(1 for c in merged if c.get("extractor_disagreement")),
    "held_back_failed_deterministic_checks": held,
}
json.dump({"stage": a.stage, "format": 2, "revision": 1, "merged_from": [A.get("extractor"), B.get("extractor")], "candidates": merged,
           "not_extracted": {"A": A.get("not_extracted"), "B": B.get("not_extracted")}, "revision_log": []},
          open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
json.dump(rep, open(a.report, "w", encoding="utf-8"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k not in ("note", "pairing", "capture_recapture_caveat", "held_back_failed_deterministic_checks", "provisions_cited", "judgments_cited")}, indent=1))
print("held back", len(held), "| provisions A/B/both", len(units_a), len(units_b), len(units_a & units_b), "| judgments", len(docs_a), len(docs_b), len(docs_a & docs_b))
