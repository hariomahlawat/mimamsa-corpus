"""Find probable duplicates and possible contradictions among knowledge candidates. Deterministic; no model.

A pair is examined only if the two candidates share evidence (an authority unit, a judgment, or a manual anchor) or their statements are very close.
  DUPLICATE          statements close (token Jaccard >= 0.50 with shared evidence, or >= 0.65 without)
  NEAR               0.35 <= Jaccard < 0.50 with shared evidence: listed for the consolidator, not asserted
Conflict signals on a DUPLICATE or NEAR pair (each is a prompt for a reader, never a finding):
  MODALITY_CONFLICT  MUST against MUST_NOT or MAY; SHOULD against MUST_NOT
  VERDICT_CONFLICT   one verdict in the confirmed class, the other in the not-confirmed class
  NEGATION_MISMATCH  one statement negates ("not", "no", "never", "cannot", "unless") and the other does not
  TIME_LIMIT_DIFFERS both state a time limit and the digits differ
  BASIS_DIFFERS      different modality_basis

The private output carries ids and statements; the public output carries ids, scores and signal names only.

  python -I detect_duplicates.py --candidates a.private.json [b.private.json ...] --private-out X --public-out Y
"""
import argparse, collections, itertools, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set("a an the of to in on for by with and or is are be been was were it its this that as at from under which who whom may shall must not no any all such his her their he she they if when where has have had will would can could should than then there into upon so but nor also only other more".split())
NEG = re.compile(r"\b(not|no|never|cannot|nor|unless|without|neither)\b", re.I)


def toks(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and len(w) > 1}


def evidence(c):
    e = {f"{a.get('src')}:{a.get('unit')}" for a in c.get("authority") or []}
    e |= {"J:" + j.get("doc_id", "") for j in c.get("judicial") or []}
    e |= {m for m in c.get("manual") or []}
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", nargs="+", required=True); ap.add_argument("--private-out", required=True); ap.add_argument("--public-out", required=True)
    a = ap.parse_args()
    MR = json.load(open(os.path.join(HERE, "modality_rules.json"), encoding="utf-8"))
    CONF, NOTC = set(MR["verdicts"]["confirmed"]), set(MR["verdicts"]["not_confirmed"])
    C = []
    for f in a.candidates:
        for c in json.load(open(f, encoding="utf-8"))["candidates"]:
            if c.get("state") in ("RETIRED_DUPLICATE", "RETIRED", "WITHDRAWN"):
                continue
            C.append(c)
    T = [toks(c.get("statement")) for c in C]
    E = [evidence(c) for c in C]
    by_ev = collections.defaultdict(set)
    for i, e in enumerate(E):
        for x in e:
            by_ev[x].add(i)
    cand_pairs = set()
    for x, idx in by_ev.items():
        if len(idx) <= 60:
            cand_pairs.update(itertools.combinations(sorted(idx), 2))
    inv = collections.defaultdict(set)
    for i, t in enumerate(T):
        for w in t:
            inv[w].add(i)
    for i, t in enumerate(T):                      # close statements without shared evidence
        cnt = collections.Counter(j for w in t for j in inv[w] if j > i)
        cand_pairs.update((i, j) for j, n in cnt.items() if n >= 0.65 * max(1, min(len(t), len(T[j]))))
    rows = []
    for i, j in sorted(cand_pairs):
        u = T[i] | T[j]
        jac = len(T[i] & T[j]) / len(u) if u else 0.0
        shared = sorted(E[i] & E[j])
        cls = "DUPLICATE" if (jac >= 0.50 and shared) or jac >= 0.65 else "NEAR" if (jac >= 0.35 and shared) else None
        if not cls:
            continue
        ci, cj, sig = C[i], C[j], []
        mi, mj = ci.get("modality"), cj.get("modality")
        if {mi, mj} in ({"MUST", "MUST_NOT"}, {"MUST", "MAY"}, {"MAY", "MUST_NOT"}, {"SHOULD", "MUST_NOT"}):
            sig.append("MODALITY_CONFLICT")
        vi, vj = ci.get("verdict"), cj.get("verdict")
        if (vi in CONF and vj in NOTC) or (vj in CONF and vi in NOTC):
            sig.append("VERDICT_CONFLICT")
        if bool(NEG.search(ci.get("statement") or "")) != bool(NEG.search(cj.get("statement") or "")):
            sig.append("NEGATION_MISMATCH")
        di, dj = re.findall(r"\d+", ci.get("time_limit") or ""), re.findall(r"\d+", cj.get("time_limit") or "")
        if di and dj and di != dj:
            sig.append("TIME_LIMIT_DIFFERS")
        if ci.get("modality_basis") != cj.get("modality_basis"):
            sig.append("BASIS_DIFFERS")
        rows.append({"a": ci["id"], "b": cj["id"], "class": cls, "jaccard": round(jac, 2), "shared_evidence": shared, "signals": sig,
                     "verdicts": [vi, vj], "modalities": [mi, mj], "_sa": ci.get("statement"), "_sb": cj.get("statement")})
    rows.sort(key=lambda r: (r["class"] != "DUPLICATE", -r["jaccard"]))
    # connected groups of DUPLICATE pairs
    par = {}
    def find(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for r in rows:
        if r["class"] == "DUPLICATE":
            par[find(r["a"])] = find(r["b"])
    groups = collections.defaultdict(list)
    for x in list(par):
        groups[find(x)].append(x)
    groups = sorted((sorted(g) for g in groups.values() if len(g) > 1), key=lambda g: g[0])
    conflict = [r for r in rows if set(r["signals"]) & {"MODALITY_CONFLICT", "VERDICT_CONFLICT", "NEGATION_MISMATCH", "TIME_LIMIT_DIFFERS"}]
    summary = {"candidates_examined": len(C), "pairs_examined": len(cand_pairs), "duplicate_pairs": sum(r["class"] == "DUPLICATE" for r in rows),
               "near_pairs": sum(r["class"] == "NEAR" for r in rows), "duplicate_groups": len(groups), "candidates_in_duplicate_groups": sum(len(g) for g in groups),
               "pairs_with_a_conflict_signal": len(conflict), "signals": dict(collections.Counter(s for r in rows for s in r["signals"]))}
    json.dump({"summary": summary, "groups": groups, "pairs": rows}, open(a.private_out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    pub = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    json.dump({"note": "Program output. A duplicate or conflict signal is a prompt for a reader, not a finding. Statements are in the private store.",
               "summary": summary, "groups": groups, "pairs": pub}, open(a.public_out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
