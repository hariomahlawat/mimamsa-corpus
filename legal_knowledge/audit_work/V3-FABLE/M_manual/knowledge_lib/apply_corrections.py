"""Apply consolidation proposals that an independent examiner accepted. Deterministic; no model. See CONSOLIDATION_BRIEF.md.

  python -I apply_corrections.py --corpus C --units U --candidates cand.private.json --proposals P.json --examination X.json
         --prefix HC --report public_report.json --queue-private Q.private.json

What it guarantees:
  - a proposal is applied only on examiner decision ACCEPT or ACCEPT_WITH_CHANGE;
  - an amended or added candidate must pass every deterministic check, else the amendment is discarded and the candidate is queued;
  - nothing is deleted: retired candidates stay in the file with a state; the previous file is kept as candidates.rev<N>.private.json;
  - the revision log is appended to, never rewritten;
  - every candidate ends with a state and legal_validation "NONE". No state here means legally validated.
"""
import argparse, collections, copy, hashlib, json, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_candidates import Checker

sha = lambda s: hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]
FIELDS = {"kind", "topic", "statement", "actor", "modality", "modality_basis", "time_limit", "form", "manual", "authority", "judicial", "verdict", "searched", "open_question", "note", "links"}


def main():
    ap = argparse.ArgumentParser()
    for k in ("corpus", "units", "candidates", "proposals", "examination", "prefix", "report", "queue-private"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    D = json.load(open(a.candidates, encoding="utf-8"))
    P = json.load(open(a.proposals, encoding="utf-8"))
    X = json.load(open(a.examination, encoding="utf-8"))
    ck = Checker(a.corpus, a.units)
    C = collections.OrderedDict((c["id"], c) for c in D["candidates"])
    rev = int(D.get("revision") or 1) + 1
    bak = a.candidates.replace(".private.json", f".rev{rev - 1}.private.json")
    if not os.path.exists(bak):
        shutil.copyfile(a.candidates, bak)
    log, queue, stats = [], [], collections.Counter()
    dec = {}
    for d in X.get("decisions") or []:
        dec.setdefault(d.get("id") if d.get("id") in C else None, {})[d.get("proposal_index", 0)] = d
    nums = [int(i.split("-")[-1]) for i in C if i.startswith(a.prefix + "-") and i.split("-")[-1].isdigit()]
    nxt = max(nums or [0]) + 1
    width = max(2, max((len(i.split("-")[-1]) for i in C), default=3))
    seen_props = collections.Counter()

    def q(cid, why, detail=None):
        queue.append({"id": cid, "reason": why, "detail": detail})
        if cid in C:
            C[cid]["state"] = "HUMAN_REVIEW_QUEUE"; C[cid]["queue_reason"] = why

    def close_flags(c, disp):
        for f in c.get("ai_review_flags") or []:
            f.setdefault("disposition", disp); f.setdefault("disposed_at_revision", rev)
        if c.get("extractor_disagreement"):
            c["extractor_disagreement_resolution"] = disp
        if c.get("ai_review_flags"):
            c["ai_review_status"] = "FLAGS_DISPOSED_BY_AI_CONSOLIDATION_NOT_LEGAL_REVIEW"

    for p in P.get("proposals") or []:
        cid, act = p.get("id"), p.get("action")
        if act == "ADD":
            cid = None                      # resolvers label new candidates variously (null, "ADD", "ADD-1"); decisions are matched by order
        idx = seen_props[cid]; seen_props[cid] += 1
        d = (dec.get(cid) or {}).get(idx) or ((dec.get(cid) or {}).get(0) if idx == 0 else None)
        stats["proposals"] += 1; stats["proposed_" + str(act)] += 1
        decision = (d or {}).get("decision")
        if act != "ADD" and cid not in C:
            stats["proposal_for_unknown_id"] += 1; continue
        if decision not in ("ACCEPT", "ACCEPT_WITH_CHANGE"):
            why = "RESOLVER_EXAMINER_DISAGREE" if decision == "REJECT" else "PROPOSAL_NOT_EXAMINED"
            stats[why] += 1
            if act == "ADD":
                queue.append({"id": None, "reason": why + "_ADD", "detail": {"topic": (p.get("set") or {}).get("topic"), "examiner": (d or {}).get("defect_in_proposal")}})
            else:
                q(cid, why, {"proposed_action": act, "examiner": (d or {}).get("defect_in_proposal")})
                log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision or "NONE", "changed": []})
            continue
        st = dict(p.get("set") or {})
        dup_of = p.get("duplicate_of")
        if decision == "ACCEPT_WITH_CHANGE":
            ch = dict(d.get("change") or {})
            dup_of = ch.pop("duplicate_of", dup_of)
            st.update(ch)
        st = {k: v for k, v in st.items() if k in FIELDS}
        if act == "ADD":
            # examiner link rejections on a new candidate are addressed by proposal order (it has no id yet)
            rej_new = {(l.get("type"), l.get("target")) for l in X.get("links_rejected") or []
                       if l.get("id") in (None, "ADD", "null") and l.get("proposal_index_for_this_id", l.get("proposal_index")) == idx}
            if st.get("links") and rej_new:
                kept_links = [l for l in st["links"] if (l.get("type"), l.get("target")) not in rej_new]
                stats["links_rejected_by_examiner"] += len(st["links"]) - len(kept_links); st["links"] = kept_links
            new = {"id": f"{a.prefix}-{nxt:0{width}d}", **st, "origin": ["consolidation"], "extractors": 0}
            r = ck.check(new)
            if r["pass"]:
                new["state"] = "AI_REVIEWED_NO_OPEN_FINDING"; new["added_at_revision"] = rev
                C[new["id"]] = new; nxt += 1; stats["added"] += 1
                log.append({"revision": rev, "candidate": new["id"], "action": "ADD", "decision": decision, "changed": ["ADDED"]})
            else:
                stats["add_failed_checks"] += 1
                queue.append({"id": None, "reason": "ADD_FAILED_CHECKS", "detail": {"topic": st.get("topic"), "failures": r["failures"]}})
            continue
        c = C[cid]
        if act == "AMEND":
            new = copy.deepcopy(c); new.update(st)
            r = ck.check(new)
            changed = sorted(k for k in st if c.get(k) != st[k])
            if r["pass"]:
                prev = {k: (sha(json.dumps(c.get(k), sort_keys=True, ensure_ascii=False))) for k in changed}
                c.update(st); c["state"] = "AI_REVIEWED_CORRECTED"; close_flags(c, "ADDRESSED_BY_ACCEPTED_CORRECTION")
                stats["amended"] += 1
                log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision, "changed": changed, "previous_value_sha256_16": prev})
            else:
                stats["amend_failed_checks"] += 1
                q(cid, "ACCEPTED_CORRECTION_FAILED_CHECKS", {"failures": r["failures"]})
                log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision, "changed": [], "why": "correction failed deterministic checks; not applied"})
        elif act == "RETIRE_DUPLICATE":
            if dup_of not in C or dup_of == cid:
                q(cid, "DUPLICATE_SURVIVOR_NOT_FOUND", {"duplicate_of": dup_of}); continue
            c["state"] = "RETIRED_DUPLICATE"; c["duplicate_of"] = dup_of; close_flags(c, "RETIRED_AS_DUPLICATE"); stats["retired_duplicate"] += 1
            log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision, "changed": ["state"], "why": "duplicate of " + dup_of})
        elif act == "RETIRE_UNSUPPORTED":
            c["state"] = "RETIRED_UNSUPPORTED"; close_flags(c, "RETIRED_AS_UNSUPPORTED"); stats["retired_unsupported"] += 1
            log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision, "changed": ["state"]})
        elif act == "KEEP":
            c.setdefault("state", "AI_REVIEWED_NO_OPEN_FINDING")
            close_flags(c, "FLAG_REJECTED_BY_RESOLVER_AND_EXAMINER"); stats["kept"] += 1
            log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision, "changed": []})
        elif act == "ESCALATE":
            if p.get("question_for_legal_reviewer"):
                c["review_question"] = p["question_for_legal_reviewer"]
            if st:                               # an escalation may also narrow the statement; it must still pass
                new = copy.deepcopy(c); new.update(st)
                if ck.check(new)["pass"]:
                    c.update(st)
            close_flags(c, "ESCALATED_TO_LEGAL_REVIEWER")
            q(cid, "LEGAL_QUESTION_ESCALATED", {"question_sha256_16": sha(p.get("question_for_legal_reviewer"))}); stats["escalated"] += 1
            log.append({"revision": rev, "candidate": cid, "action": act, "decision": decision, "changed": sorted(st)})
        else:
            stats["unknown_action"] += 1

    # examiner's own findings: new open flags, queued
    for f in X.get("additional_findings") or []:
        cid = f.get("id")
        if cid in C and C[cid].get("state") not in ("RETIRED_DUPLICATE", "RETIRED_UNSUPPORTED"):
            C[cid].setdefault("ai_review_flags", []).append({"reviewer": "EXAMINER_" + str(X.get("examiner")), "defect": f.get("defect") or "OTHER", "severity": f.get("severity") or "MEDIUM",
                                                             "confidence": f.get("confidence"), "explanation": f.get("explanation"), "raised_at_revision": rev})
            q(cid, "EXAMINER_ADDITIONAL_FINDING"); stats["examiner_additional_findings"] += 1

    # links
    rej = {(l.get("id"), l.get("type"), l.get("target")) for l in X.get("links_rejected") or []}
    for cid, links in (P.get("links") or {}).items():
        if cid in C:
            keep = [l for l in links or [] if isinstance(l, dict) and (cid, l.get("type"), l.get("target")) not in rej]
            trial = copy.deepcopy(C[cid]); trial["links"] = keep
            bad = [f for f in ck.check(trial)["failures"] if f[0] == "L"]
            C[cid]["links"] = [l for l in keep if not any(json.dumps(l)[:80] == b[2] for b in bad)]
            stats["links"] += len(C[cid]["links"]); stats["links_rejected_by_examiner"] += len(links or []) - len(keep)

    for cid, c in C.items():            # examiner-rejected links on candidates whose links the resolver left alone
        if cid not in (P.get("links") or {}) and c.get("links"):
            keep = [l for l in c["links"] if (cid, l.get("type"), l.get("target")) not in rej]
            stats["links_rejected_by_examiner"] += len(c["links"]) - len(keep); c["links"] = keep

    # states for everything not yet decided; retired duplicates whose survivor is retired point onward
    for cid, c in C.items():
        if c.get("state") == "RETIRED_DUPLICATE":
            hop = 0
            while C.get(c["duplicate_of"], {}).get("state") == "RETIRED_DUPLICATE" and hop < 5:
                c["duplicate_of"] = C[c["duplicate_of"]]["duplicate_of"]; hop += 1
        if "state" not in c:
            open_flag = any("disposition" not in f for f in c.get("ai_review_flags") or [])
            open_dis = bool(c.get("extractor_disagreement")) and not c.get("extractor_disagreement_resolution")
            if open_flag or open_dis:
                q(cid, "OPEN_ITEM_NOT_ADDRESSED_BY_RESOLVER")
            else:
                c["state"] = "AI_REVIEWED_NO_OPEN_FINDING"
        c["legal_validation"] = "NONE"
    final = ck.run({"candidates": [c for c in C.values() if not c["state"].startswith("RETIRED")]})
    D["candidates"] = list(C.values()); D["revision"] = rev
    D.setdefault("revision_log", []).extend(log)
    D["revision_log"].append({"revision": rev, "changed": "consolidation applied: resolver proposals accepted by an independent examiner; states assigned",
                              "why": "owner direction of 7 December 2026, section 3; AI consolidation, not legal validation"})
    json.dump(D, open(a.candidates, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    states = collections.Counter(c["state"] for c in C.values())
    json.dump({"queue": queue, "unresolved_questions": P.get("unresolved_questions"), "missing_sources": P.get("missing_sources")},
              open(a.queue_private, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    rep = {"note": "Consolidation result. AI consolidation is not legal validation; every candidate carries legal_validation NONE.",
           "revision": rev, "resolver": P.get("resolver"), "examiner": X.get("examiner"), "counts": dict(stats), "states": dict(states),
           "active_candidates": sum(v for k, v in states.items() if not k.startswith("RETIRED")),
           "active_passing_deterministic_checks": final["passed"],
           "human_review_queue": [{"id": x["id"], "reason": x["reason"]} for x in queue],
           "queue_by_reason": dict(collections.Counter(x["reason"] for x in queue)),
           "missing_sources": [m.get("instrument") if isinstance(m, dict) else str(m) for m in P.get("missing_sources") or []],
           "unresolved_questions_count": len(P.get("unresolved_questions") or [])}
    json.dump(rep, open(a.report, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(json.dumps({k: rep[k] for k in ("revision", "counts", "states", "queue_by_reason", "active_passing_deterministic_checks")}))


if __name__ == "__main__":
    main()
