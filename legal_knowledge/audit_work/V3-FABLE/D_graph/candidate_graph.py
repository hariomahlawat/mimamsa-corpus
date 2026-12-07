"""Candidate-derived graph: does a graph built from research candidates find legal requirements the question did not mention?

Research layer only. Every edge here comes from an unvalidated research candidate. Nothing is promoted, and no edge is evidence of law.

Graphs compared on SET2 (60 development questions; each lists provisions directly in point and provisions that will also matter):
  XREF        printed cross-references in both directions plus Part I co-citation (the round-2 graph, "ALL")
  LINK        typed links written on candidates: authority provision of the candidate <-> link target
  COAUTH      provisions cited together as authority of one candidate
  CAND        LINK + COAUTH
  CAND+XREF   union
  STAGE       procedural-stage completion: the provisions most cited by the candidates of one stage
              (stage chosen by vote of the retrieved seeds, by the question author's label, or by a local model's label)
  2-STEP      scripted multi-step: retrieve, follow CAND edges, query again with the topics of the linked candidates, fuse

Measures
  oracle        start from the author's primary provisions: share of consequential provisions one hop away, and neighbourhood size
  end to end    start from the deterministic lexical+glossary ranking; positions 1-10 are never displaced; the next 10 places go
                to the completion; consequential recall in the top 20, and how many of the 10 added places are outside the author's lists

  python -I candidate_graph.py --units <private units> --knowledge <private knowledge dir> --out CANDIDATE_GRAPH_RESULTS.json
         [--graph-out CANDIDATE_GRAPH_EDGES.json] [--local-run <private local model run>] [--reviewed-only]
"""
import argparse, collections, json, math, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "D_local_models"))
import common

ap = argparse.ArgumentParser()
ap.add_argument("--units", required=True); ap.add_argument("--knowledge", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--graph-out"); ap.add_argument("--local-run", nargs="*", default=[]); ap.add_argument("--agent-run", nargs="*", default=[])
a = ap.parse_args()

U, S1, S2, GLOSS, LAW = common.load(a.units)
P1 = json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))
bm = common.BM25(LAW)
STAGE_DIR = {"ARREST_CUSTODY": "arrest_custody", "HEARING_SOE": "hoc_soe", "SCM": "scm", "SUMMARY_PUNISHMENT": "summary_powers", "COURT_OF_INQUIRY": "court_of_inquiry",
             "ADMIN_DISCHARGE": "admin_discharge", "LIMITATION_JURISDICTION": "limitation_jurisdiction", "CIVIL_OFFENCES": "civil_offences_concurrent",
             "EVIDENCE_SAFEGUARDS": "evidence_safeguards", "POST_TRIAL": "post_trial"}
REVIEWED = ("AI_REVIEWED_NO_OPEN_FINDING", "AI_REVIEWED_CORRECTED")


def pid(src, unit):
    """AA s.80(1) -> s.80 ; AR r.22(1) -> r.22 ; anything else -> None (other Acts are outside the provision index)."""
    m = re.match(r"\s*(?:s|r)\.?\s*(\d{1,3}[A-Z]?)", unit or "")
    if not m or src not in ("AA", "AR"):
        return None
    k = ("s." if src == "AA" else "r.") + m.group(1)
    return k if k in U else None


def target(t):
    m = re.match(r"(AA|AR):(.*)$", t or "")
    return pid(m.group(1), m.group(2)) if m else None


# ---- load candidates ------------------------------------------------------------------------------------------------
CANDS = []                       # (stage_label, candidate, reviewed?)
for lab, d in STAGE_DIR.items():
    f = os.path.join(a.knowledge, d, "candidates.private.json")
    if not os.path.exists(f):
        continue
    for c in json.load(open(f, encoding="utf-8"))["candidates"]:
        st = c.get("state") or "EXTRACTED_NOT_CONSOLIDATED"
        if st.startswith("RETIRED"):
            continue
        CANDS.append((lab, c, st in REVIEWED))


def build(reviewed_only):
    link = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))      # a -> b -> type -> n
    co = collections.defaultdict(collections.Counter)
    stage_prov = collections.defaultdict(collections.Counter)
    n_c = n_l = 0
    for lab, c, rev in CANDS:
        if reviewed_only and not rev:
            continue
        n_c += 1
        au = sorted({p for x in c.get("authority") or [] for p in [pid(x.get("src"), x.get("unit"))] if p})
        for p in au:
            stage_prov[lab][p] += 1
        for x in au:
            for y in au:
                if x != y:
                    co[x][y] += 1
        for l in c.get("links") or []:
            t = target(l.get("target"))
            if not t:
                continue
            for p in au:
                if p != t:
                    link[p][t][l["type"]] += 1; link[t][p]["~" + l["type"]] += 1; n_l += 1
    return link, co, stage_prov, n_c, n_l


# ---- printed cross-reference graph (same construction as retrieval/experiments2.py) -----------------------------------
XREF = collections.defaultdict(set)
for k in U:
    t = (U[k].get("manual_notes") or "") + "\n" + (U[k].get("statute_text_held") or U[k].get("manual_reproduced_text") or "")
    for m in re.finditer(r"(?:AA\.?\s?ss?\.?|[Ss]ections?)\s*(\d{1,3}[A-Z]?)", t):
        x = "s." + m.group(1)
        if x in U and x != k:
            XREF[k].add(x)
    for m in re.finditer(r"(?:ARs?\.?|[Rr]ules?)\s*(\d{1,3}[A-Z]?)", t):
        x = "r." + m.group(1)
        if x in U and x != k:
            XREF[k].add(x)
XALL = collections.defaultdict(set)
for k, v in XREF.items():
    for x in v:
        XALL[k].add(x); XALL[x].add(k)


def nk(t, pre):
    m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", t)
    return f"{pre}.{m.group(1)}" if m else None


for p in P1:
    cs = sorted({x for x in ([nk(t, "s") for t in p["aa"]] + [nk(t, "r") for t in p["ar"]]) if x in U})
    for x in cs:
        for y in cs:
            if x != y:
                XALL[x].add(y)

mean = lambda v: round(sum(v) / len(v), 3) if v else None


def boot(vals, base=None, n=2000, seed=20261207):
    rnd = random.Random(seed); m = len(vals)
    d = [v - b for v, b in zip(vals, base)] if base else vals
    bs = sorted(sum(d[rnd.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return [round(bs[int(0.025 * n)], 3), round(bs[int(0.975 * n) - 1], 3)]


def run(reviewed_only):
    LINK, CO, STAGEP, n_c, n_l = build(reviewed_only)
    deg = collections.Counter({k: len(set(LINK.get(k, {})) | set(CO.get(k, {})) | XALL.get(k, set())) for k in U})
    prov_stage = collections.defaultdict(collections.Counter)
    for lab, cnt in STAGEP.items():
        for p, n in cnt.items():
            prov_stage[p][lab] += n

    def nb(k, mode):
        """neighbour -> weight"""
        w = collections.Counter()
        if "LINK" in mode or "CAND" in mode:
            for t, ty in LINK.get(k, {}).items():
                w[t] += 1 + math.log(1 + sum(ty.values()))
        if "COAUTH" in mode or "CAND" in mode:
            for t, n in CO.get(k, {}).items():
                w[t] += 0.5 * (1 + math.log(1 + n))
        if "XREF" in mode:
            for t in XALL.get(k, set()):
                w[t] += 1
        return w

    def stage_vote(ranked, seeds=5):
        sc = collections.Counter()
        for r, k in enumerate(ranked[:seeds]):
            tot = sum(prov_stage[k].values())
            for lab, n in prov_stage[k].items():
                sc[lab] += (1 / (r + 1)) * n / tot
        return sc.most_common(1)[0][0] if sc else None

    def stage_list(lab):
        cnt = STAGEP.get(lab) or {}
        # provisions characteristic of the stage: cited often here, damped by how many stages cite them
        return [k for k, _ in sorted(cnt.items(), key=lambda kv: (-kv[1] / (1 + math.log(1 + len(prov_stage[kv[0]]))), kv[0]))]

    def expand(ranked, mode, seeds=5):
        sc = collections.Counter()
        for r, k in enumerate(ranked[:seeds]):
            for x, w in nb(k, mode).items():
                sc[x] += (w / (r + 1)) / math.log(2 + deg[x])
        return [k for k, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0]))]

    def append(ranked, extra, keep=10, add=10):
        head = ranked[:keep]
        ex = [k for k in extra if k not in head][:add]
        return head + ex + [k for k in ranked[keep:] if k not in ex]

    topics = collections.defaultdict(list)            # provision -> topics of candidates citing it (public-law candidates only)
    for lab, c, rev in CANDS:
        if reviewed_only and not rev:
            continue
        if c.get("modality_basis") in ("STATUTE", "RULE") and c.get("topic"):
            for x in c.get("authority") or []:
                p = pid(x.get("src"), x.get("unit"))
                if p:
                    topics[p].append(c["topic"])

    # ---- oracle ----
    oracle = {}
    for mode in ("XREF", "LINK", "COAUTH", "CAND", "CAND+XREF"):
        reach = tot = 0; size = []; per_stage = collections.defaultdict(lambda: [0, 0])
        for q in S2:
            n = set()
            for g in q["primary"]:
                n |= set(nb(g, mode))
            n -= set(q["primary"]); size.append(len(n))
            h = sum(1 for c in q["consequential"] if c in n)
            reach += h; tot += len(q["consequential"]); per_stage[q["stage"]][0] += h; per_stage[q["stage"]][1] += len(q["consequential"])
        oracle[mode] = {"consequential_reachable_in_one_hop": round(reach / tot, 3), "consequential_elements": tot, "mean_neighbourhood_size": round(sum(size) / len(size), 1),
                        "max_neighbourhood_size": max(size), "share_of_neighbourhood_in_authors_lists": round(reach / max(1, sum(size)), 3),
                        "by_question_stage": {s: round(v[0] / v[1], 3) if v[1] else None for s, v in sorted(per_stage.items(), key=lambda kv: str(kv[0]))}}
    # stage oracle: author's stage label, top 10 and top 20 of the stage list
    for n_add in (10, 20):
        reach = tot = 0
        for q in S2:
            sl = [k for k in stage_list(q["stage"]) if k not in q["primary"]][:n_add]
            reach += sum(1 for c in q["consequential"] if c in sl); tot += len(q["consequential"])
        oracle[f"STAGE(author label, top {n_add})"] = {"consequential_reachable": round(reach / tot, 3), "list_size": n_add,
                                                         "share_of_list_in_authors_lists": round(reach / (n_add * len(S2)), 3)}
    # which link types reach consequential provisions
    by_type = collections.Counter(); by_type_all = collections.Counter()
    for q in S2:
        for g in q["primary"]:
            for t, ty in LINK.get(g, {}).items():
                for name, n in ty.items():
                    by_type_all[name.lstrip("~")] += 1
                    if t in q["consequential"]:
                        by_type[name.lstrip("~")] += 1
    oracle["link_types_from_primary"] = {t: {"edges": by_type_all[t], "edges_reaching_a_consequential_provision": by_type[t], "share": round(by_type[t] / by_type_all[t], 3)} for t in sorted(by_type_all)}

    # ---- end to end ----
    local = {}
    for f in a.local_run:
        R = json.load(open(f, encoding="utf-8"))
        local[R["model_key"]] = {qid: next((s for s in common.STAGES if s in (it.get("STAGE", {}).get("text") or "").upper().replace(" ", "_")), None) for qid, it in R["items"].items()}
    agent = {}
    for f in a.agent_run:
        R = json.load(open(f, encoding="utf-8"))
        agent[R.get("name") or os.path.basename(f)] = {x["id"]: common.norm_ids(" ".join(x.get("provisions") or []), U)[0] for x in R["answers"]}
    runs = collections.defaultdict(dict); votes_ok = 0; voted = 0
    for q in S2:
        Q = q["question"]
        base = bm.rank(Q + " " + " ; ".join(common.gloss_terms(GLOSS, Q)))
        runs["NONE (retrieved top 20)"][q["id"]] = base
        for mode in ("XREF", "LINK", "CAND", "CAND+XREF"):
            runs[f"APPEND {mode}"][q["id"]] = append(base, expand(base, mode))
        v = stage_vote(base)
        if q["stage"] in STAGE_DIR:
            voted += 1; votes_ok += v == q["stage"]
        runs["APPEND STAGE (voted from seeds)"][q["id"]] = append(base, stage_list(v)) if v else base
        runs["APPEND STAGE (author label)"][q["id"]] = append(base, stage_list(q["stage"]))
        for mk, lab in local.items():
            runs[f"APPEND STAGE (label by {mk})"][q["id"]] = append(base, stage_list(lab.get(q["id"])))
        # hybrid: half the added places from the candidate graph, half from the stage list
        g, s = expand(base, "CAND"), stage_list(v) if v else []
        mix = [x for pair in zip(g + [None] * len(s), s + [None] * len(g)) for x in pair if x]
        runs["APPEND CAND + STAGE (voted), interleaved"][q["id"]] = append(base, list(dict.fromkeys(mix)))
        # scripted two-step: query again with the topics of candidates on the seeds and their graph neighbours
        hop = base[:5] + expand(base, "CAND")[:5]
        q2 = Q + " " + " ; ".join(t for k in hop for t in topics.get(k, [])[:4])
        second = bm.rank(q2)
        fused = collections.Counter()
        for lst in (second, expand(base, "CAND")):
            for r, k in enumerate(lst[:40]):
                fused[k] += 1 / (60 + r)
        runs["2-STEP scripted (CAND then re-query on candidate topics)"][q["id"]] = append(base, [k for k, _ in fused.most_common()])
        for nm, ans in agent.items():
            runs[f"APPEND agent research ({nm})"][q["id"]] = append(base, ans.get(q["id"], []))
    res = {}
    b20 = None
    for name, R in runs.items():
        c20, p10, out_added, added_hit, n_added = [], [], [], [], []
        for q in S2:
            r = R[q["id"]]; allg = set(q["primary"]) | set(q["consequential"])
            if q["consequential"]:
                c20.append(sum(c in r[:20] for c in q["consequential"]) / len(q["consequential"]))
            if q["primary"]:
                p10.append(sum(g in r[:10] for g in q["primary"]) / len(q["primary"]))
            add = r[10:20]
            n_added.append(len(add)); out_added.append(sum(1 for x in add if x not in allg)); added_hit.append(sum(1 for x in add if x in q["consequential"]))
        res[name] = {"consequential_recall@20": mean(c20), "ci95": boot(c20), "primary_recall@10": mean(p10), "mean_consequential_found_in_places_11_to_20": mean(added_hit),
                     "mean_places_11_to_20_outside_authors_lists": mean(out_added)}
        if b20 is None:
            b20 = c20
        else:
            res[name]["gain_over_none"] = {"mean": round(mean(c20) - mean(b20), 3), "ci95": boot(c20, b20)}
    # by stage for the main variants
    by_stage = {}
    for name in ("NONE (retrieved top 20)", "APPEND XREF", "APPEND CAND", "APPEND STAGE (voted from seeds)", "APPEND CAND + STAGE (voted), interleaved"):
        d = collections.defaultdict(list)
        for q in S2:
            if q["consequential"]:
                d[q["stage"]].append(sum(c in runs[name][q["id"]][:20] for c in q["consequential"]) / len(q["consequential"]))
        by_stage[name] = {s: mean(v) for s, v in sorted(d.items(), key=lambda kv: str(kv[0]))}
    return {"candidates_used": n_c, "typed_link_edges": n_l, "provisions_with_a_candidate_edge": sum(1 for k in U if LINK.get(k) or CO.get(k)), "provisions_in_index": len(U),
            "oracle_from_primary": oracle, "end_to_end": res, "end_to_end_by_question_stage": by_stage,
            "stage_vote": {"questions_in_a_stage_with_candidates": voted, "vote_matches_author_label": votes_ok}}, (LINK, CO)


out = {"note": "Development measurement on 60 research-written questions. Every edge comes from an unvalidated research candidate; nothing here is legal validation, "
               "and a provision outside the question author's lists may still be relevant. Stages ABSENCE_DESERTION and OTHER have no candidate set.",
       "question_stages_with_a_candidate_set": sorted(s for s in STAGE_DIR if any(q["stage"] == s for q in S2)),
       "candidate_states": dict(collections.Counter((c.get("state") or "EXTRACTED_NOT_CONSOLIDATED") for _, c, _ in CANDS))}
out["all_active_candidates"], (LINK, CO) = run(False)
out["ai_reviewed_candidates_only"], _ = run(True)
json.dump(out, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
if a.graph_out:
    edges = [{"from": x, "to": y, "type": t, "candidates": n} for x in sorted(LINK) for y in sorted(LINK[x]) for t, n in sorted(LINK[x][y].items()) if not t.startswith("~")]
    json.dump({"note": "Research-layer edges between provisions, derived from typed links on unvalidated candidates. Provision identifiers and counts only. Not law; not for production use.",
               "edges": edges, "co_authority_pairs": sum(len(v) for v in CO.values()) // 2}, open(a.graph_out, "w", encoding="utf-8", newline="\n"), indent=1)
for scope in ("all_active_candidates", "ai_reviewed_candidates_only"):
    r = out[scope]; print(scope, r["candidates_used"], r["typed_link_edges"], r["stage_vote"])
    for k, v in r["oracle_from_primary"].items():
        if k != "link_types_from_primary":
            print("  oracle", k, {x: y for x, y in v.items() if x != "by_question_stage"})
    for k, v in r["end_to_end"].items():
        print("  e2e", k, v["consequential_recall@20"], v.get("gain_over_none"), v["mean_places_11_to_20_outside_authors_lists"])
