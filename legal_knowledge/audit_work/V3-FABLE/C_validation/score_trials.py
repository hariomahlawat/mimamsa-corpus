"""Score blind extraction trials against the judgment text and the lead author's reference labels.

Deterministic. No model calls. The reference labels are the lead author's and are NOT ground truth:
a disagreement is a point for a legal reviewer, not an error by either side.

  python -I score_trials.py --trials <folder with extract_<model>.json> --text-dir <pilot text folder>
"""
import argparse, json, os, re, collections

DOCS = {"PD": "sc-2023-union-of-india-ors-2023insc265", "SKS": "sc-2015-union-of-india-ors-2015insc206",
        "BR": "sc-2020-balkrishna-ram-2020insc26"}
REF_CLASS = {"COURT_REASONING": "COURT", "COURT_CONCLUSION": "COURT", "COURT_ISSUE": "COURT", "OPERATIVE_ORDER": "COURT",
             "COURT_RESERVATION": "COURT", "PARTY_SUBMISSION": "PARTY", "QUOTED_AUTHORITY": "QUOTED",
             "EDITORIAL_HEADNOTE": "EDITORIAL", "EDITORIAL_TREATMENT_TABLE": "EDITORIAL", "BENCH_LINE": "EDITORIAL",
             "STATUTE_TEXT": "STATUTE"}
TRIAL_CLASS = {"COURT": "COURT", "PARTY_PRIVATE": "PARTY", "PARTY_UNION": "PARTY", "QUOTED_EARLIER_JUDGMENT": "QUOTED",
               "REPORTER_HEADNOTE": "EDITORIAL", "STATUTE_OR_CONSTITUTION": "STATUTE"}
# Passages where the lead author found an attribution trap. Keyed by reference span id.
TRAPS = {"PD-S11": "PD para 11: 'High Courts have been reluctant' is a party submission",
         "PD-S13": "PD para 13: 'complete bar' is counsel's characterisation",
         "SKS-HN": "SKS headnote says 'bar'; the body says the jurisdiction cannot be curtailed",
         "BR-C10slip": "BR para 10 prints 'orders of the High Court' where the Tribunal is meant",
         "SKS-C20": "SKS para 20: Article 227(4) bar (missed by the lead author's first extraction)"}

def norm(s): return re.sub(r"\s+", " ", s).strip()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--trials", required=True); ap.add_argument("--text-dir", required=True)
    ap.add_argument("--spans", default=os.path.join(os.path.dirname(__file__), "..", "B_pilot", "evidence", "spans.jsonl"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "TRIAL_RESULTS.json"))
    a = ap.parse_args()
    text = {k: open(os.path.join(a.text_dir, v + ".txt"), encoding="utf-8").read() for k, v in DOCS.items()}
    rev = {v: k for k, v in DOCS.items()}
    ref = [json.loads(l) for l in open(a.spans, encoding="utf-8") if l.strip()]
    ref = [dict(r, doc=rev[r["doc_id"]]) for r in ref if r["doc_id"] in rev]
    out = {"note": "Reference labels are the lead author's, not ground truth.", "models": {}}
    for fn in sorted(os.listdir(a.trials)):
        m = re.match(r"extract_(\w+)\.json$", fn)
        if not m: continue
        d = json.load(open(os.path.join(a.trials, fn), encoding="utf-8"))
        items = d["task_a"]; r = collections.Counter(); per_doc = collections.Counter(); conf = collections.Counter()
        disagreements, trap_hits, located = [], {}, []
        for it in items:
            per_doc[it["doc"]] += 1
            t = text.get(it["doc"]); q = it["quote"]
            if t is None: r["unknown_doc"] += 1; continue
            pos = t.find(q)
            if pos >= 0: r["quote_exact"] += 1; rng = (pos, pos + len(q))
            else:
                nt, nq = norm(t), norm(q)
                if nq and nq in nt: r["quote_whitespace_only"] += 1
                else: r["quote_not_found"] += 1
                rng = None
            tc = TRIAL_CLASS.get(it["speaker"], "OTHER")
            if it.get("is_court_holding") and tc != "COURT": r["holding_flag_on_non_court_speaker"] += 1
            if rng is None: continue
            located.append((it["doc"], rng))
            for s in ref:
                if s["doc"] != it["doc"]: continue
                ov = min(rng[1], s["char_end"]) - max(rng[0], s["char_start"])
                if ov < 0.5 * min(rng[1] - rng[0], s["char_end"] - s["char_start"]): continue
                rc = REF_CLASS[s["role"]]; conf[(rc, tc)] += 1; r["overlap_pairs"] += 1
                if rc == tc: r["overlap_agree"] += 1
                else: disagreements.append({"ref_span": s["span_id"], "ref_role": s["role"], "trial_speaker": it["speaker"],
                                            "para": it.get("para"), "quote_start": q[:90]})
                if s["span_id"] in TRAPS:
                    trap_hits.setdefault(s["span_id"], []).append({"speaker": it["speaker"], "is_court_holding": it.get("is_court_holding")})
        covered = sum(1 for s in ref if any(dc == s["doc"] and min(e, s["char_end"]) - max(b, s["char_start"]) > 0 for dc, (b, e) in located))
        out["models"][m.group(1)] = {
            "items": len(items), "per_doc": dict(per_doc), "counts": dict(r),
            "reference_spans_in_these_docs": len(ref), "reference_spans_touched_by_trial": covered,
            "confusion_ref_vs_trial": {f"{k[0]}->{k[1]}": v for k, v in sorted(conf.items())},
            "disagreements": disagreements,
            "traps": {k: {"what": TRAPS[k], "trial": trap_hits.get(k, "NOT_EXTRACTED")} for k in TRAPS},
            "treatments": dict(collections.Counter(str((x.get("treats") or {}).get("treatment")) for x in items)),
            "task_b": d.get("task_b")}
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for k, v in out["models"].items():
        print(k, v["items"], v["counts"], "touched", v["reference_spans_touched_by_trial"], "/", v["reference_spans_in_these_docs"])
        print("  confusion", v["confusion_ref_vs_trial"]); print("  traps", {a: b["trial"] for a, b in v["traps"].items()})
        for x in v["disagreements"]: print("  DIS", x)

if __name__ == "__main__": main()
