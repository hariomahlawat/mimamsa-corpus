"""Per-stage record of what the extraction did NOT settle: missing sources, unresolved questions, items held back by the checker.

The directive is to record gaps rather than assume completeness. The two extractors each list missing sources, unresolved questions,
searches and items they chose not to extract. This tool gathers them.

Public output (STAGE_RECORD.json): names of missing instruments; unresolved questions that are about the law itself; counts for the rest.
A question or note that describes what the manual says is manual-derived and stays in the private store (owner decision), as does any
string sharing a 9-word run with manual text. Private output (OPEN_ITEMS.private.json) holds everything.

  python -I stage_record.py <stage> [<stage> ...]        (stage keys from stages.json; "all" for every stage)
"""
import collections, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.environ.get("MIMAMSA_PRIVATE", "E:/Mimamsa-Data/v3-fable/mml/derived")
ST = json.load(open(os.path.join(HERE, "stages.json"), encoding="utf-8"))["stages"]
words = lambda s: re.findall(r"[a-z0-9]+", (s or "").lower())
J = lambda p: json.load(open(p, encoding="utf-8"))

MAN = set()
for p in J(os.path.join(PRIV, "units", "part1_paras.private.json")):
    w = words(p["text"]); MAN |= {tuple(w[i:i + 9]) for i in range(len(w) - 8)}
for u in J(os.path.join(PRIV, "units", "provision_units.private.json")).values():
    w = words(u.get("manual_notes")); MAN |= {tuple(w[i:i + 9]) for i in range(len(w) - 8)}


def public_ok(s):
    w = words(s)
    if any(tuple(w[i:i + 9]) in MAN for i in range(len(w) - 8)):
        return False
    return not re.search(r"\b(manual|mml|note \d|notes? to|para(graph)? \d)", s, flags=re.I)


def text_of(x):
    return x if isinstance(x, str) else " | ".join(str(v) for v in x.values() if isinstance(v, str))


def one(stage):
    kd = os.path.join(PRIV, "knowledge", stage); pub = os.path.join(HERE, "..", "stage_" + stage)
    ex = {x: J(os.path.join(kd, f"extract_{x}.private.json")) for x in "AB"}
    ag = J(os.path.join(pub, "EXTRACTOR_AGREEMENT.json"))
    C = J(os.path.join(kd, "candidates.private.json"))["candidates"]
    miss, seen = [], set()
    for x in "AB":
        for m in ex[x].get("missing_sources") or []:
            name = (m.get("instrument") if isinstance(m, dict) else str(m)) or ""
            key = " ".join(words(name)[:5])
            if key in seen:
                continue
            seen.add(key)
            need = m.get("needed_for") if isinstance(m, dict) else None
            miss.append({"instrument": name[:220], "needed_for": (need[:200] if need and public_ok(need) else None), "listed_by": x})
    uq_pub, uq_priv = [], 0
    for x in "AB":
        for q in ex[x].get("unresolved_questions") or []:
            t = text_of(q)
            if public_ok(t):
                uq_pub.append({"question": t[:400], "raised_by": x})
            else:
                uq_priv += 1
    held = ag.get("held_back_failed_deterministic_checks") or []
    why = collections.Counter(re.sub(r":.*$", "", c) for h in held for c in set(h.get("checks_failed") or []))
    tim = []
    tf = os.path.join(kd, "TIMINGS.jsonl")
    if os.path.exists(tf):
        tim = [json.loads(l) for l in open(tf, encoding="utf-8") if l.strip()]
    rec = {"note": "What this stage did not settle. Research record; not legal validation. A source listed here was named by the manual, a rule or a judgment and is not held, "
                   "so nothing was asserted from it. Questions that describe manual content are kept in the private store and only counted here.",
           "stage": ST[stage]["title"], "prefix": ST[stage]["prefix"],
           "extraction": {k: ag[k] for k in ("extractor_A", "extractor_B", "paired", "share_of_A_also_found_by_B", "share_of_B_also_found_by_A", "within_pairs_agreement",
                                             "merged_candidates", "merged_with_open_disagreement", "capture_recapture_estimate_of_distinct_statements")},
           "held_back_by_checker": {"candidates": len(held), "by_check_family": dict(why),
                                    "check_families": "Q quote not found at the stated unit; D modality/basis/verdict rule; M manual anchor not resolved; J judgment quote not at the stated line; W run of manual wording; L link form"},
           "candidates_by_state": dict(collections.Counter(c.get("state") or "EXTRACTED_NOT_CONSOLIDATED" for c in C)),
           "candidates_by_verdict": dict(collections.Counter(c.get("verdict") for c in C if not (c.get("state") or "").startswith("RETIRED")).most_common()),
           "typed_links": sum(len(c.get("links") or []) for c in C),
           "missing_sources_declared_before_extraction": ST[stage].get("missing_sources"),
           "missing_sources_found_during_extraction": miss,
           "unresolved_questions_public": uq_pub, "unresolved_questions_kept_private": uq_priv,
           "searches_recorded": sum(len(ex[x].get("searches") or []) for x in "AB"), "items_deliberately_not_extracted": sum(len(ex[x].get("not_extracted") or []) for x in "AB"),
           "deterministic_step_seconds": round(sum(t.get("seconds") or 0 for t in tim), 1)}
    json.dump(rec, open(os.path.join(pub, "STAGE_RECORD.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    json.dump({x: {k: ex[x].get(k) for k in ("missing_sources", "unresolved_questions", "searches", "not_extracted")} for x in "AB"} | {"held_back": held},
              open(os.path.join(kd, "OPEN_ITEMS.private.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(stage, len(C), "missing", len(miss), "questions public", len(uq_pub), "private", uq_priv, "held back", len(held), dict(why))


for s in (list(ST) if sys.argv[1:] == ["all"] else sys.argv[1:]):
    one(s)
