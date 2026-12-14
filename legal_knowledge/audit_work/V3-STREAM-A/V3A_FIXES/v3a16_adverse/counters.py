import csv, json, datetime as dt, statistics as st, math
def series(p):
    rows = list(csv.reader(open(p, encoding="utf-8")))[1:]
    by = {}
    for t, prov, name, typ, v in rows:
        by.setdefault(t, {})[name] = float(v)
    ts = sorted(by, key=lambda s: dt.datetime.strptime(s, "%m/%d/%Y %H:%M:%S"))
    return [(dt.datetime.strptime(t, "%m/%d/%Y %H:%M:%S"), by[t]) for t in ts]
def ols(x, y):
    mx, my = st.mean(x), st.mean(y); sxx = sum((a-mx)**2 for a in x)
    b = sum((a-mx)*(c-my) for a, c in zip(x, y))/sxx; a0 = my-b*mx
    res = [c-(a0+b*a) for a, c in zip(x, y)]; s2 = sum(r*r for r in res)/(len(x)-2)
    r1 = sum(res[i]*res[i+1] for i in range(len(res)-1))/sum(r*r for r in res)
    neff = len(x)*(1-r1)/(1+r1) if r1 > 0 else len(x)   # AR(1) effective sample size
    se = math.sqrt(s2/sxx)*math.sqrt(len(x)/max(neff, 3))
    return b, se, r1, neff
RUNS = {"adverse_codex": (r"<SCRATCH>/codex-n20-handover/run/counters_Release_corpus_N20.csv", r"<SCRATCH>/codex-n20-handover/run/samples_Release_corpus_N20.jsonl"),
        "bounded_producer": (r"<BUILD>/v3r2_succ_b7_life/out/counters_Release_corpus_N20.csv", r"<BUILD>/v3r2_succ_b7_life/out/samples_Release_corpus_N20.jsonl")}
WS = "dotnet.process.memory.working_set (By)"; GC = "dotnet.gc.last_collection.memory.committed_size (By)"; JM = "dotnet.jit.compiled_methods ({method} / 1 sec)"; G2 = "dotnet.gc.collections ({collection} / 1 sec)[gc.heap.generation=gen2]"
out = {}
for n, (cp, sp) in RUNS.items():
    S = [json.loads(l) for l in open(sp)]
    t5 = dt.datetime.fromisoformat(S[5]["time_local"][:19]) if "time_local" in S[5] else None
    C = series(cp); t0 = C[0][0]
    pts = [(t, d) for t, d in C if WS in d and GC in d and (t5 is None or t >= t5)]
    x = [(t - t0).total_seconds() for t, _ in pts]; y = [(d[WS]-d[GC])/2**20 for _, d in pts]
    b, se, r1, neff = ols(x, y)
    spsw = (S[-1]["elapsed_s"] - S[5]["elapsed_s"]) / (S[-1]["switch"] - 5)
    jit_post = sum(d.get(JM, 0) for t, d in pts); g2 = sum(d.get(G2, 0) for t, d in pts)
    out[n] = {"points": len(pts), "s_per_switch": round(spsw, 1), "ws_minus_gc_slope_mib_per_switch": round(b*spsw, 3),
              "se_ar1_adjusted": round(se*spsw, 3), "ci95": [round((b-1.96*se)*spsw, 3), round((b+1.96*se)*spsw, 3)],
              "lag1": round(r1, 2), "n_eff": round(neff, 1), "mean_mib": round(st.mean(y), 1), "sd_mib": round(st.pstdev(y), 1),
              "jit_methods_after_switch5": int(jit_post), "gen2_gcs_after_switch5": int(g2),
              "jit_first_half_vs_second_half": [int(sum(d.get(JM,0) for t,d in pts[:len(pts)//2])), int(sum(d.get(JM,0) for t,d in pts[len(pts)//2:]))]}
json.dump(out, open(r"./counters.json", "w"), indent=1)
for n, r in out.items(): print(n, json.dumps(r))
