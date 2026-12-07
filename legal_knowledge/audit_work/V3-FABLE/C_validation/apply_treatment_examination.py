"""Apply an independent examiner's decisions to the public judicial-family files (run after verify_treatments.py).

The examiner (a second AI reader, different model from the extractors) re-read each treatment edge in the later judgment and, where
held, the earlier one. Its decision is recorded on every edge. Nothing here is legal validation.

  SUPPORTED                  edge kept; ai_examination recorded
  HOLDING_LABEL_DOUBTFUL     edge kept, flagged needs_legal_review
  WRONG_TYPE -> a valid type edge kept with the examiner's type; the extractor's type kept as type_as_extracted; flagged
  WRONG_TYPE -> CITES/MISREADS, NOT_SUPPORTED, PASSAGE_NOT_COURTS_OWN, DIFFERENT_STATUTE_OR_FORCE
                             edge moved to withdrawn_after_examination (append-only record, with the reason)

  python -I apply_treatment_examination.py --exam TREATMENT_EXAMINATION.json --dir judicial_families --report TREATMENT_EXAMINATION_SUMMARY.json
"""
import argparse, collections, glob, json, os

TYPES = {"FOLLOWS", "APPLIES", "EXPLAINS", "QUALIFIES", "DISTINGUISHES", "DOUBTS", "DISAPPROVES", "OVERRULES", "CONTRARY_VIEW_EARLIER_CASE_NOT_NOTICED", "LIMITED_TO_FACTS"}
ap = argparse.ArgumentParser()
ap.add_argument("--exam", required=True); ap.add_argument("--dir", required=True); ap.add_argument("--report", required=True)
a = ap.parse_args()
E = json.load(open(a.exam, encoding="utf-8"))
dec = {d["tid"]: d for d in E["decisions"]}
summary = {"note": "Independent AI examination of treatment edges. A SUPPORTED edge is one a second reader could confirm from the judgment text; it is not a legally validated relationship.",
           "examined": len(dec), "by_decision": dict(collections.Counter(d["decision"] for d in dec.values())), "families": {},
           "examiner_observations": E.get("other_observations") or []}
for f in sorted(glob.glob(os.path.join(a.dir, "F*.json"))):
    D = json.load(open(f, encoding="utf-8"))
    keep, gone = [], list(D.get("withdrawn_after_examination") or [])
    done = {g["tid"] for g in gone}
    for t in D["treatments"]:
        d = dec.get(t["tid"])
        if d is None:
            t.setdefault("ai_examination", {"decision": "NOT_EXAMINED"}); keep.append(t); continue
        ex = {"decision": d["decision"], "explanation": d["explanation"], "lines_read": d.get("lines_read")}
        bt = d.get("better_type")
        if d["decision"] in ("SUPPORTED", "HOLDING_LABEL_DOUBTFUL"):
            t["ai_examination"] = ex
            if d["decision"] != "SUPPORTED":
                t["needs_legal_review"] = True
            keep.append(t)
        elif d["decision"] == "WRONG_TYPE" and bt in TYPES:
            if "type_as_extracted" not in t:
                t["type_as_extracted"], t["type"] = t["type"], bt
            t["ai_examination"], t["needs_legal_review"] = ex, True
            keep.append(t)
        elif t["tid"] not in done:
            gone.append({"tid": t["tid"], "type_as_extracted": t["type"], "from_pid": t.get("from_pid"), "to_pid": t.get("to_pid"), "to_case": t.get("to_case"),
                         "doc_id": t.get("doc_id"), "line": t.get("line"), "decision": d["decision"], "examiner_suggested": bt, "explanation": d["explanation"]})
    D["treatments"], D["withdrawn_after_examination"] = keep, gone
    json.dump(D, open(f, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    summary["families"][D["family"]] = {"kept": len(keep), "kept_flagged_for_legal_review": sum(1 for t in keep if t.get("needs_legal_review")),
                                        "retyped": sum(1 for t in keep if "type_as_extracted" in t), "withdrawn": len(gone),
                                        "kept_by_type": dict(collections.Counter(t["type"] for t in keep))}
    print(D["family"], summary["families"][D["family"]])
json.dump(summary, open(a.report, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
