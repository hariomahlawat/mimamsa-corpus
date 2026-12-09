"""Revision 3 (2026-12-09, after the R4 targeted acquisition 7648b444) over revision 2. Rule R1A: an R4 run that aligns >= 0.90 with a
named acquired official text (NOTES stripped; for the India Code TA Rules compilation, only where the Manual heading and the
compilation heading at the aligned position correspond) becomes VERIFIED. Everything else keeps its r2 rule.
Original r2 docstring follows.
Revision 2 of the C4 referral classification (owner decision 2, 2026-12-09) plus the reconciliation counts (decision 4).
India Code editorial NOTES may not count towards VERIFIED. A run is NOTES-affected (reason INDIACODE_EDITORIAL_NOTES_BASIS_PENDING,
rule N1, category UNRESOLVED) if either:
  (a) it was R1 against India Code text and falls below 0.90 once India Code NOTES blocks are removed from the public side, or
  (b) it sits in a Manual NOTES block and its R1 source was the India Code Army Rules text (the 72-run set reported on 408f507a).
Otherwise the r1 rules apply unchanged. Writes the revised register (new file) and a JSON of counts. No wording."""
import collections, csv, hashlib, json, os, re, sys
from pathlib import Path

TOOLS, TREE, REG, OUTCSV, OUTJSON = map(Path, sys.argv[1:6])
RUNSETS = [(Path(a), Path(b), Path(c)) for a, b, c in zip(sys.argv[6::3], sys.argv[7::3], sys.argv[8::3])]  # (runs2, runs3_nonotes, runs4_acq)
sys.path.insert(0, str(TOOLS))
import miml_store as S
store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
fp = json.loads((store.root / "fingerprints.json").read_text(encoding="utf-8"))
KEY, N, FPS = bytes.fromhex(fp["key_hex"]), int(fp["n"]), set(fp["fingerprints"])
f12 = lambda ws: hashlib.blake2b(" ".join(ws).encode(), digest_size=12, key=KEY).hexdigest()
WORD = re.compile(r"[a-z0-9]+")
COMM = {"NOTES_COMMENTARY", "PART_I_COMMENTARY"}
DEC1 = "legal_knowledge/audit_work/V3-C4/MIML_REFERRAL_DECISION_2026-12-09.md"
DEC2 = "legal_knowledge/audit_work/V3-C4/MIML_REFERRAL_DECISION_R3_2026-12-09.md"
REVIEWER = "C4 reviewer (session claude/v3-c4-miml-store; deterministic private alignment, no wording read)"
LAB = {"D06 TA Rules compilation": "India Code Territorial Army Act Rules 1948 compilation (R4 acquisition D06, sha256 a45b0478; identity corroborated by Manual and compilation headings at the aligned positions; r.1 short-title anomaly open)",
       "D02 Indian Tolls Act 1901 (EN)": "India Code Indian Tolls (Army and Air Force) Act 1901, English text (R4 acquisition D02, sha256 e0c8604b)"}
CATN = {"V": "VERIFIED_PUBLIC_STATUTORY_OR_JUDICIAL_WORDING", "U": "UNRESOLVED_PROVENANCE", "M": "MANUAL_DERIVED_REMOVE_OR_RESTRICT"}


def rule_r1(r):
    cov, k = r["fuzzy_token_coverage"], r["manual_kind"]
    if cov >= 0.90:
        return "R1"
    if k in COMM:
        return ("R2" if r["run_words"] >= 12 else "R2s") if cov < 0.60 else "R3"
    return "R4"


CAT = {"R1A": "V", "R1": "V", "R2": "M", "R2s": "U", "R3": "U", "R4": "U", "N1": "U"}
runs = collections.defaultdict(list)
for a, b, c in RUNSETS:
    A, B, Cq = (json.load(open(p, encoding="utf-8")) for p in (a, b, c))
    assert len(A) == len(B) == len(Cq)
    for x, y, z in zip(A, B, Cq):
        assert (x["path"], x["file_line"]) == (y["path"], y["file_line"])
        r1 = rule_r1(x)
        lost = r1 == "R1" and y["fuzzy_token_coverage"] < 0.90
        notes72 = r1 == "R1" and x["manual_kind"] == "NOTES_COMMENTARY" and x["fuzzy_best_doc"] == "text/rules-army-rules-1954.txt"
        r2 = "N1" if (lost or notes72) else r1
        r3 = "R1A" if (r2 == "R4" and z["fuzzy_token_coverage"] >= 0.90) else r2
        runs[x["path"]].append({**x, "rule_r1": r2, "rule_r2": r3, "n1_a": lost, "n1_b": notes72, "acq_doc": z["fuzzy_best_doc"] if r3 == "R1A" else None})

# attribute each 12-word match (scanner semantics: one per hit whose start line differs from the previous hit's) to its run
match_cls = {"r1": collections.Counter(), "r2": collections.Counter()}
match_total = 0
for path, rs in runs.items():
    if rs[0]["run_words"] < 12 and all(r["run_words"] < 12 for r in rs):
        continue
    if not any(True for _ in [0]):
        pass
    text = (TREE / path).read_bytes().decode("utf-8", errors="replace")
    toks, lines = [], []
    for ln, line in enumerate(text.splitlines(), 1):
        for w in WORD.findall(line.lower()):
            toks.append(w); lines.append(ln)
    pos = [i for i in range(len(toks) - N + 1) if f12(toks[i:i + N]) in FPS]
    if not pos:
        continue
    spans = []
    for p in pos:
        if spans and p <= spans[-1][1] - N + 1:
            spans[-1][1] = p + N
        else:
            spans.append([p, p + N])
    assert len(spans) == len(rs), path
    last = -1
    for p in pos:
        if lines[p] == last:
            continue
        last = lines[p]
        ri = next(i for i, (s, e) in enumerate(spans) if s <= p < e)
        match_cls["r1"][CAT[rs[ri]["rule_r1"]]] += 1
        match_cls["r2"][CAT[rs[ri]["rule_r2"]]] += 1
        match_total += 1

rows = list(csv.DictReader(open(REG, encoding="utf-8")))
fields = list(rows[0]) + ["previous_category_r2"]
out, file_cls = [], {"r1": collections.Counter(), "r2": collections.Counter()}
run_cls = {"r1": collections.Counter(), "r2": collections.Counter()}
moved = []
for row in rows:
    rs = runs.get(row["path"], [])
    res = {}
    for rev in ("r1", "r2"):
        c = collections.Counter(CAT[r["rule_" + rev]] for r in rs)
        for r in rs:
            run_cls[rev][CAT[r["rule_" + rev]]] += 1
        res[rev] = "M" if c["M"] else "U" if c["U"] else "V"
        file_cls[rev][res[rev]] += 1
    rules = collections.Counter(r["rule_r2"] for r in rs)
    c2 = collections.Counter(CAT[r["rule_r2"]] for r in rs)
    n1 = [r for r in rs if r["rule_r2"] == "N1"]
    row = dict(row)
    prev = row["reviewer_category"]
    assert CATN[res["r1"]] == prev, (row["path"], prev, res["r1"])
    row["previous_category_r2"] = prev
    row["reviewer_category"] = CATN[res["r2"]]
    a1 = [r for r in rs if r["rule_r2"] == "R1A"]
    if a1:
        srcs = collections.Counter(LAB.get(r["acq_doc"], r["acq_doc"]) for r in a1)
        row["reuse_basis"] = (f"r3: {len(a1)} run(s) at lines {' '.join(str(r['file_line']) for r in a1[:30])} verified against acquired "
                              f"official text ({'; '.join(f'{k} x{v}' for k, v in srcs.items())}); now verified {c2['V']}, "
                              f"manual-derived {c2['M']}, unresolved {c2['U']} | " + row["reuse_basis"])
        row["decision_ref"] = DEC2 + "#" + "+".join(sorted(rules))
    codes = sorted({"INDIACODE_EDITORIAL_NOTES_BASIS_PENDING" if x == "N1" else "R1A_ACQUIRED_OFFICIAL_TEXT" if x == "R1A" else x for x in rules})
    row["reason_codes"] = "+".join(codes)
    row["classification_revision"] = "r3 2026-12-09 (R4 targeted acquisition 7648b444)"
    row["reviewed_on"] = "2026-12-09"
    out.append(row)
    if res["r1"] != res["r2"]:
        moved.append((row["path"], row["v3"], CATN[res["r1"]], CATN[res["r2"]]))
with open(OUTCSV, "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n"); w.writeheader(); w.writerows(out)
allr = [r for rs in runs.values() for r in rs]
summary = {
    "rows": len(rows), "unique_paths": len({r["path"] for r in rows}),
    "rows_with_12word_matches": sum(1 for r in rows if int(r["fp12_matches"] or 0)),
    "rows_strict_only": sum(1 for r in rows if not int(r["fp12_matches"] or 0)),
    "matches_12word_total_register": sum(int(r["fp12_matches"] or 0) for r in rows), "matches_attributed": match_total,
    "matches_by_class": {k: dict(v) for k, v in match_cls.items()},
    "runs_total": len(allr), "runs_12word": sum(1 for r in allr if r["run_words"] >= 12 and r["path"] in {x["path"] for x in rows if int(x["fp12_matches"] or 0)}),
    "runs_by_class": {k: dict(v) for k, v in run_cls.items()},
    "runs_by_rule_r2": dict(collections.Counter(r["rule_r2"] for r in allr)),
    "r1a_runs": sum(r["rule_r2"] == "R1A" for r in allr), "r1a_by_doc": dict(collections.Counter(r["acq_doc"] for r in allr if r["acq_doc"])), "n1_runs": sum(r["rule_r2"] == "N1" for r in allr), "n1_via_a": sum(r["n1_a"] for r in allr), "n1_via_b": sum(r["n1_b"] for r in allr),
    "n1_via_both": sum(r["n1_a"] and r["n1_b"] for r in allr), "n1_files": len({r["path"] for r in allr if r["rule_r2"] == "N1"}),
    "rows_by_class": {k: dict(v) for k, v in file_cls.items()},
    "rows_by_class_v3": {rev: dict(collections.Counter(
        ({"VERIFIED_PUBLIC_STATUTORY_OR_JUDICIAL_WORDING": "V", "UNRESOLVED_PROVENANCE": "U", "MANUAL_DERIVED_REMOVE_OR_RESTRICT": "M"}[
            (x["previous_category_r2"] if rev == "r1" else x["reviewer_category"])]) for x in out if x["v3"] == "yes")) for rev in ("r1", "r2")},
    "rows_moved": moved}
json.dump(summary, open(OUTJSON, "w", encoding="utf-8"), indent=1)
print(json.dumps({k: v for k, v in summary.items() if k != "rows_moved"}, indent=1)); print("moved", len(moved))
for m in moved:
    print(m)
