"""Score a seeded-error experiment and carry the reviewers' flags on unseeded candidates into the private candidate set.

Inputs (all private): the seed key, the deterministic checker's result on the seeded set, and one or more blind
reviewers' findings on the seeded set. Reviewers were not told how many errors were planted or of what kind.

Detection, two readings
  LENIENT  the reviewer raised any finding on the seeded candidate
  STRICT   the reviewer raised a finding of the defect class that matches the planted error
A flag on an UNSEEDED candidate is either a real defect in the extraction or a false alarm. This tool does not decide
which: it reports the count as an upper bound on false alarms and writes each flag onto the candidate as an open AI
review flag for competent human review. Nothing is corrected automatically.

Writes aggregates only to --report (safe for Git). With --apply, adds `ai_review_flags` to the private candidate file.

  python -I score_seeded_review.py --key SEED_KEY.json --checker seeded.verification.json --reviews R1.json R2.json
         --names R1 R2 --candidates candidates.private.json --report SEEDED_ERROR_RESULTS.json [--apply]
"""
import argparse, collections, hashlib, json

MATCH = {"T1": {"ACTOR"}, "T2": {"NUMBER_OR_TIME"}, "T3": {"POLARITY"}, "T4": {"CONDITION_OR_SCOPE", "CONTRADICTING_LAW_IGNORED"},
         "T5": {"MODALITY", "BASIS"}, "T6": {"UNIT", "QUOTE_TEXT"}, "T7": {"QUOTE_TEXT"}, "T8": {"JUDGMENT_EFFECT"}, "T9": {"VERDICT", "BASIS"}}
NAMES = {"T1": "actor changed", "T2": "number or period changed", "T3": "polarity flipped", "T4": "condition dropped or scope widened",
         "T5": "modality inflated", "T6": "authority unit reassigned", "T7": "quote altered", "T8": "judgment effect misdescribed", "T9": "verdict upgraded"}
sha = lambda s: hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]

ap = argparse.ArgumentParser()
ap.add_argument("--key"); ap.add_argument("--checker"); ap.add_argument("--reviews", nargs="*", default=[]); ap.add_argument("--names", nargs="*", default=[])
ap.add_argument("--candidates", required=True); ap.add_argument("--report", required=True); ap.add_argument("--apply", action="store_true")
a = ap.parse_args()
J = lambda p: json.load(open(p, encoding="utf-8"))
C = J(a.candidates)
ids = [c["id"] for c in C["candidates"]]
key = {s["id"]: s for s in J(a.key)["seeds"]} if a.key else {}
revs = {n: J(p) for n, p in zip(a.names, a.reviews)}
by = {n: collections.defaultdict(list) for n in revs}
for n, r in revs.items():
    for f in r["findings"]:
        by[n][f["id"]].append(f)
rep = {"note": "Process measurement on one candidate set with planted errors. Detection of planted errors is not legal accuracy, and a reviewer that finds every planted error has not thereby validated the unplanted candidates.",
       "candidates": len(ids), "seeded": len(key), "reviewers": {n: {"findings": len(r["findings"]), "candidates_flagged": len(by[n]), "no_defect_found": len(r.get("no_defect_found") or []), "could_not_assess": len(r.get("could_not_assess") or [])} for n, r in revs.items()}}
if key:
    chk = collections.defaultdict(list)
    for f in J(a.checker)["failures"]:
        chk[f[0]].append(str(f[2]) if len(f) > 2 else str(f[1]))
    det = {"CHECKER": {i for i in key if i in chk}}
    strict = {}
    for n in revs:
        det[n] = {i for i in key if by[n].get(i)}
        strict[n] = {i for i in key if any(f["defect"] in MATCH[key[i]["type"]] for f in by[n].get(i, []))}
    if len(revs) > 1:
        det["ANY_REVIEWER"] = set().union(*(det[n] for n in revs)); det["ALL_REVIEWERS"] = set.intersection(*(det[n] for n in revs))
        strict["ANY_REVIEWER"] = set().union(*(strict[n] for n in revs))
    det["CHECKER_OR_ANY_REVIEWER"] = det["CHECKER"] | set().union(*(det[n] for n in revs)) if revs else det["CHECKER"]
    types = sorted({s["type"] for s in key.values()})
    rep["planted_by_type"] = {t: {"name": NAMES[t], "planted": sum(1 for s in key.values() if s["type"] == t)} for t in types}
    rep["planted_by_subtlety"] = dict(collections.Counter(s["subtlety"] for s in key.values()))
    rep["detected_lenient"] = {k: {"total": len(v), "rate": round(len(v) / len(key), 3), "by_type": {t: sum(1 for i in v if key[i]["type"] == t) for t in types},
                                   "by_subtlety": dict(collections.Counter(key[i]["subtlety"] for i in v))} for k, v in det.items()}
    rep["detected_strict_matching_defect_class"] = {k: {"total": len(v), "rate": round(len(v) / len(key), 3), "by_type": {t: sum(1 for i in v if key[i]["type"] == t) for t in types}} for k, v in strict.items()}
    missed = sorted(set(key) - det["CHECKER_OR_ANY_REVIEWER"])
    rep["missed_by_checker_and_every_reviewer"] = [{"id": i, "type": key[i]["type"], "subtlety": key[i]["subtlety"]} for i in missed]
    rep["checker_failures_on_unseeded_candidates"] = sorted(i for i in chk if i not in key)
    rep["checker_reasons_on_seeded"] = {i: sorted(set(chk[i])) for i in sorted(det["CHECKER"])}
uns = {n: {i for i in by[n] if i not in key} for n in revs}
rep["flags_on_unseeded_candidates"] = {n: {"candidates": len(v), "share_of_unseeded": round(len(v) / (len(ids) - len(key)), 3),
                                           "findings_by_severity": dict(collections.Counter(f["severity"] for i in v for f in by[n][i])),
                                           "findings_by_defect": dict(collections.Counter(f["defect"] for i in v for f in by[n][i]).most_common())} for n, v in uns.items()}
if len(revs) > 1:
    both = set.intersection(*uns.values()); anyr = set().union(*uns.values())
    rep["flags_on_unseeded_candidates"]["flagged_by_every_reviewer"] = len(both)
    rep["flags_on_unseeded_candidates"]["flagged_by_any_reviewer"] = len(anyr)
    rep["flags_on_unseeded_candidates"]["note"] = "Not adjudicated. Each is either a real extraction defect or a false alarm; the count is an upper bound on false alarms. All are carried as open AI review flags."
if a.apply:
    n_flag = 0
    for c in C["candidates"]:
        if c["id"] in key:
            c["ai_review_status"] = "NOT_REVIEWED_CLEAN_COPY_WAS_SEEDED_IN_EXPERIMENT"
            c["ai_review_flags"] = []
            continue
        fl = [{"reviewer": n, "defect": f["defect"], "severity": f["severity"], "confidence": f.get("confidence"), "explanation": f.get("explanation"),
               "proposed_correction": f.get("proposed_correction")} for n in revs for f in by[n].get(c["id"], [])]
        c["ai_review_flags"] = fl
        c["ai_review_status"] = "FLAGGED_OPEN" if fl else "NO_FLAG_RAISED_NOT_A_FINDING_OF_CORRECTNESS"
        n_flag += bool(fl)
    C["revision"] = (C.get("revision") or 1) + 1
    C.setdefault("revision_log", []).append({"revision": C["revision"], "changed": "AI review flags attached; no statement changed", "why": "blind adversarial review; flags are open items for competent human review"})
    json.dump(C, open(a.candidates, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    rep["candidates_with_open_ai_review_flag"] = n_flag
json.dump(rep, open(a.report, "w", encoding="utf-8"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k not in ("note", "checker_reasons_on_seeded")}, indent=1))
