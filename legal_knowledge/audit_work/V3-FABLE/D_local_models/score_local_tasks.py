"""Score the raw outputs of run_local_tasks.py. Aggregates only go to Git; raw outputs stay private.

  python -I score_local_tasks.py --units <private units dir> --runs a.private.json b.private.json ... --out LOCAL_MODEL_RESULTS.json

All measures are on development questions written by the research agent (SET2, 60 questions; SET1, 36, for term expansion only).
They are not accuracy claims. "Outside the author's lists" means a provision the question author did not list: it may still be relevant.
"""
import argparse, collections, json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

ap = argparse.ArgumentParser()
ap.add_argument("--units", required=True); ap.add_argument("--runs", nargs="+", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
U, S1, S2, GLOSS, LAW = common.load(a.units)
bm = common.BM25(LAW)
Q2 = {q["id"]: q for q in S2}; Q1 = {q["id"]: q for q in S1}
mean = lambda v: round(sum(v) / len(v), 3) if v else None


def boot(vals, base=None, n=2000, seed=20261207):
    rnd = random.Random(seed); m = len(vals)
    if not m:
        return None
    d = [v - b for v, b in zip(vals, base)] if base else vals
    bs = sorted(sum(d[rnd.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return [round(bs[int(0.025 * n)], 3), round(bs[int(0.975 * n) - 1], 3)]


def recall_at(q, query, k=10):
    r = bm.rank(query)[:k]
    return sum(g in r for g in q["primary"]) / len(q["primary"]) if q["primary"] else None


def lines(text):
    out = []
    for l in re.split(r"[\n;]", text or ""):
        l = re.sub(r"^[\s\-\*\d\.\)]+", "", l).strip(" .\"'")
        if 2 <= len(l) <= 80:
            out.append(l)
    return out[:12]


def term_block(items, QS):
    raw, glo, mod, both, n_terms, unsupported, empty = [], [], [], [], [], [], 0
    for qid, q in QS.items():
        if qid not in items or not q["primary"]:
            continue
        t = lines(items[qid]["text"] if "text" in items[qid] else items[qid].get("TERMS", {}).get("text", ""))
        g = common.gloss_terms(GLOSS, q["question"])
        raw.append(recall_at(q, q["question"])); glo.append(recall_at(q, q["question"] + " " + " ; ".join(g)))
        mod.append(recall_at(q, q["question"] + " " + " ; ".join(t))); both.append(recall_at(q, q["question"] + " " + " ; ".join(g + t)))
        n_terms.append(len(t)); empty += not t
        goldtok = set()
        for k in q["primary"] + q["consequential"]:
            goldtok |= set(common.tok(LAW[k]))
        if t:
            unsupported.append(sum(1 for x in t if not (set(common.tok(x)) & goldtok)) / len(t))
    if not raw:
        return None
    return {"questions": len(raw), "primary_recall@10": {"plain": mean(raw), "glossary": mean(glo), "model_terms": mean(mod), "glossary_plus_model_terms": mean(both)},
            "model_terms_minus_plain": {"mean": round(mean(mod) - mean(raw), 3), "ci95": boot(mod, raw)},
            "glossary_plus_model_minus_glossary": {"mean": round(mean(both) - mean(glo), 3), "ci95": boot(both, glo)},
            "mean_terms_returned": mean(n_terms), "questions_with_no_terms": empty,
            "share_of_terms_sharing_no_word_with_any_listed_provision": mean(unsupported)}


def secs(items, T):
    v = [it[T]["seconds"] for it in items.values() if T in it and it[T].get("seconds") is not None]
    ct = [it[T].get("completion_tokens") or 0 for it in items.values() if T in it]
    pt = [it[T].get("prompt_tokens") or 0 for it in items.values() if T in it]
    return {"calls": len(v), "mean_seconds": mean(v), "max_seconds": max(v) if v else None, "mean_prompt_tokens": mean(pt), "mean_completion_tokens": mean(ct),
            "errors": sum(1 for it in items.values() if T in it and it[T].get("error"))}


res = {"note": "Development measurements on research-written questions; not accuracy claims. Greedy decoding. One run per model.", "models": {}}
for f in a.runs:
    R = json.load(open(f, encoding="utf-8")); items = R["items"]; key = R["model_key"] + ("" if R["gpu_layers"] != 0 else "@cpu")
    M = {"file": R["gguf"], "size_gb": round(R["bytes"] / 2 ** 30, 2), "gpu_layers": R["gpu_layers"], "n_ctx": R["n_ctx"], "threads": R["threads"], "questions": R["questions"],
         "load_seconds": R["load_seconds"], "peak_ram_mb": R.get("peak_ram_mb"), "peak_vram_mb": R.get("peak_vram_mb"), "vram_delta_mb": R.get("vram_delta_mb"),
         "task_seconds": R.get("task_seconds"), "latency": {}}
    has = lambda T: any(T in it for it in items.values())
    for T in R["tasks"]:
        if has(T):
            M["latency"][T] = secs(items, T)
    if has("TERMS"):
        M["TERMS_SET2"] = term_block(items, Q2)
    if R.get("set1_terms"):
        M["TERMS_SET1"] = term_block(R["set1_terms"], Q1)
    if has("STAGE"):
        ok, bad, n = 0, 0, 0
        for qid, it in items.items():
            if "STAGE" not in it:
                continue
            n += 1
            lab = next((s for s in common.STAGES if s in it["STAGE"]["text"].upper().replace(" ", "_")), None)
            bad += lab is None; ok += lab == Q2[qid]["stage"]
        M["STAGE"] = {"questions": n, "accuracy": round(ok / n, 3), "no_valid_label": bad}
    if has("ISSUES"):
        n = valid = full = st_ok = 0; base, withi, n_issues = [], [], []
        KEYS = ["person_concerned", "conduct_or_event", "procedural_stage", "legal_issues", "dates_or_periods_mentioned"]
        for qid, it in items.items():
            if "ISSUES" not in it:
                continue
            n += 1; q = Q2[qid]; obj = None
            m = re.search(r"\{.*\}", it["ISSUES"]["text"], flags=re.S)
            if m:
                try:
                    obj = json.loads(m.group(0))
                except Exception:
                    obj = None
            if isinstance(obj, dict):
                valid += 1; full += all(k in obj for k in KEYS) and isinstance(obj.get("legal_issues"), list)
                st_ok += str(obj.get("procedural_stage", "")).upper() == q["stage"]
                iss = [str(x) for x in obj.get("legal_issues") or []][:5] if isinstance(obj.get("legal_issues"), list) else []
            else:
                iss = []
            n_issues.append(len(iss))
            if q["primary"]:
                base.append(recall_at(q, q["question"])); withi.append(recall_at(q, q["question"] + " " + " ; ".join(iss)))
        M["ISSUES"] = {"questions": n, "valid_json": round(valid / n, 3), "all_keys_and_types": round(full / n, 3), "stage_field_matches_author": round(st_ok / n, 3),
                       "mean_issues": mean(n_issues), "primary_recall@10_plain": mean(base), "primary_recall@10_with_issues": mean(withi),
                       "issues_minus_plain": {"mean": round(mean(withi) - mean(base), 3), "ci95": boot(withi, base)}}
    for T, field in (("SELECT", "primary"), ("CONSEQ", "consequential")):
        if not has(T):
            continue
        rec, prec, outside, invalid, nret, rep = [], [], [], 0, [], []
        for qid, it in items.items():
            if T not in it:
                continue
            q = Q2[qid]; ids, bad = common.norm_ids(it[T]["text"], U); ids = ids[:8]; invalid += bad; nret.append(len(ids))
            gold = set(q[field]); allg = set(q["primary"]) | set(q["consequential"])
            if gold:
                rec.append(len(gold & set(ids)) / len(gold))
            if ids:
                prec.append(len(allg & set(ids)) / len(ids)); outside.append(sum(1 for x in ids if x not in allg))
            if T == "CONSEQ":
                rep.append(sum(1 for x in ids if x in q["primary"]))
        M[T] = {"questions_with_gold": len(rec), f"{field}_recall@8": mean(rec), "ci95": boot(rec), "share_of_returned_in_authors_lists": mean(prec),
                "mean_returned": mean(nret), "mean_returned_outside_authors_lists": mean(outside), "ids_not_in_contents_total": invalid,
                **({"mean_primary_repeated": mean(rep)} if T == "CONSEQ" else {})}
    for T in ("ANSWER", "ABSTAIN"):
        if not has(T):
            continue
        n = abst = 0; gold_supplied = gold_supplied_abst = 0; cited_valid, cited_gold, fabricated, uncited, wordsn = [], [], 0, 0, []
        for qid, it in items.items():
            if T not in it:
                continue
            n += 1; q = Q2[qid]; x = it[T]; txt = x["text"]; sup = set(x["passages"])
            ab = "INSUFFICIENT EVIDENCE" in txt.upper()[:200] and len(txt) < 200
            abst += ab
            hasg = bool(set(q["primary"]) & sup)
            gold_supplied += hasg; gold_supplied_abst += hasg and ab
            if not ab:
                cites = re.findall(r"\[\s*([sr]\.\s?\d+[A-Z]?)[^\]]*\]", txt)
                cites = [c.replace(" ", "") for c in cites]
                wordsn.append(len(txt.split()))
                if not cites:
                    uncited += 1
                else:
                    cited_valid.append(sum(c in sup for c in cites) / len(cites)); fabricated += sum(c not in sup for c in cites)
                    if hasg:
                        cited_gold.append(bool(set(cites) & set(q["primary"])))
        M[T] = {"questions": n, "abstained": abst, "abstention_rate": round(abst / n, 3)}
        if T == "ANSWER":
            M[T].update({"questions_where_a_primary_provision_was_supplied": gold_supplied, "abstained_although_primary_supplied": gold_supplied_abst,
                         "abstained_where_no_primary_supplied": abst - gold_supplied_abst, "questions_where_no_primary_supplied": n - gold_supplied,
                         "answers_without_any_citation": uncited, "share_of_citations_pointing_to_a_supplied_passage": mean(cited_valid),
                         "citations_to_passages_not_supplied_total": fabricated, "answers_citing_a_supplied_primary_provision": mean([1.0 if c else 0.0 for c in cited_gold]),
                         "mean_answer_words": mean(wordsn)})
        else:
            M[T]["answered_although_no_listed_provision_supplied"] = n - abst
    res["models"][key] = M
json.dump(res, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
for k, M in res["models"].items():
    print(k, json.dumps({x: M.get(x) for x in ("size_gb", "peak_ram_mb", "peak_vram_mb", "STAGE")}))
