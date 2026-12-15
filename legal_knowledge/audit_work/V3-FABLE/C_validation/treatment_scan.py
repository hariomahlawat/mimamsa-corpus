"""Preliminary trial: find candidate later-treatment passages for ten judgment families.

Deterministic. For each anchor case, counts corpus judgments whose text names it, and lists those where a
treatment cue stands within 250 characters of the name. A hit is a CANDIDATE for a reader: the cue may refer
to another case, may be a party's submission, or may be a quotation. Nothing here is a finding.

  python -I treatment_scan.py --text-dir <corpus text dir> [--out TREATMENT_SCAN.json]
"""
import argparse, json, os, re, collections
FAMILIES = {
 "F01 High Court writ over Tribunal orders": [r"Shri\s+Kant\s+Sharma", r"Parashotam\s+Dass", r"Balkrishna\s+Ram"],
 "F02 Disability pension, entitlement rules": [r"Dharamvir\s+Singh", r"Rajbir\s+Singh", r"Sukhvinder\s+Singh"],
 "F03 Judicial review of court-martial": [r"S\.?\s?N\.?\s+Mukherjee", r"Ranjit\s+Thakur"],
 "F04 Criminal court or court-martial (ss.125-126)": [r"Som\s+Datt\s+Datta", r"Jasbir\s+Singh", r"Joginder\s+Singh"],
 "F05 Limitation for trial (s.122)": [r"V\.?\s?N\.?\s+Singh", r"Rajvir\s+Singh"],
 "F06 Summary court-martial": [r"Vishav\s+Priya\s+Singh"],
 "F07 Article 33 and fundamental rights": [r"Ram\s+Sarup", r"Prithi\s+Pal\s+Singh"],
 "F08 Armed Forces (Special Powers) Act": [r"Naga\s+People", r"Extra\s+Judicial\s+Execution"],
 "F09 Women officers, permanent commission": [r"Babita\s+Puniya", r"Nitisha"],
 "F10 Pension parity": [r"D\.?\s?S\.?\s+Nakara", r"Ex-?\s?Servicemen\s+Movement", r"S\.?\s?P\.?\s?S\.?\s+Vains"],
}
CUES = {"OVERRULED": r"overrul", "NOT_CORRECT_LAW": r"(?:does|do|did)\s+not\s+lay\s+down\s+(?:the\s+)?correct\s+law|not\s+(?:a\s+)?good\s+law|no\s+longer\s+good\s+law",
        "PER_INCURIAM": r"per\s+incuriam", "DOUBTED": r"\bdoubt(?:ed|s|ing)?\s+the\s+correctness|\bdoubted\b",
        "REFERRED_LARGER_BENCH": r"larger\s+bench", "DISTINGUISHED": r"distinguish", "EXPLAINED": r"\bexplained\b", "FOLLOWED": r"\bfollow(?:ed|ing)\b|\brelied\s+(?:up)?on\b"}
ap = argparse.ArgumentParser(); ap.add_argument("--text-dir", required=True)
ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "TREATMENT_SCAN.json")); a = ap.parse_args()
files = sorted(f for f in os.listdir(a.text_dir) if f.startswith(("sc-", "hc-")))
res = {k: {"anchors": {p: {"citing_documents": 0, "by_court": collections.Counter(), "cue_documents": collections.Counter(), "negative_candidates": []} for p in v}} for k, v in FAMILIES.items()}
comp = {p: re.compile(p, re.I) for v in FAMILIES.values() for p in v}; cue = {k: re.compile(v, re.I) for k, v in CUES.items()}
NEG = ("OVERRULED", "NOT_CORRECT_LAW", "PER_INCURIAM", "DOUBTED", "REFERRED_LARGER_BENCH")
for fn in files:
    t = open(os.path.join(a.text_dir, fn), encoding="utf-8", errors="replace").read(); doc = fn[:-4]
    for fam, v in FAMILIES.items():
        for p in v:
            ms = list(comp[p].finditer(t))
            if not ms: continue
            r = res[fam]["anchors"][p]; r["citing_documents"] += 1; r["by_court"][doc[:2]] += 1
            found = set()
            for m in ms:
                w = t[max(0, m.start() - 250): m.end() + 250]
                found |= {k for k, c in cue.items() if c.search(w)}
            for k in found: r["cue_documents"][k] += 1
            neg = sorted(found & set(NEG))
            if neg: r["negative_candidates"].append({"doc_id": doc, "cues": neg})
for fam in res.values():
    for r in fam["anchors"].values(): r["by_court"] = dict(r["by_court"]); r["cue_documents"] = dict(r["cue_documents"])
json.dump({"note": "Candidates only. Name collisions are expected for common names. Not findings.", "documents_scanned": len(files), "families": res},
          open(a.out, "w", encoding="utf-8"), indent=1)
print("scanned", len(files))
for fam, v in res.items():
    print(fam)
    for p, r in v["anchors"].items(): print("   ", p, r["citing_documents"], r["by_court"], r["cue_documents"], "neg:", len(r["negative_candidates"]))
