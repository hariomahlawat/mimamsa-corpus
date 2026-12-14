import json, math, random, statistics as st
def load(p): return [json.loads(l) for l in open(p)]
RUNS = {"adverse_codex": r"<SCRATCH>/codex-n20-handover/run/samples_Release_corpus_N20.jsonl",
        "bounded_producer": r"<BUILD>/v3r2_succ_b7_life/out/samples_Release_corpus_N20.jsonl"}
def ols(x, y):
    mx, my = st.mean(x), st.mean(y); sxx = sum((a-mx)**2 for a in x)
    b = sum((a-mx)*(c-my) for a, c in zip(x, y))/sxx; a0 = my - b*mx
    res = [c-(a0+b*a) for a, c in zip(x, y)]; s2 = sum(r*r for r in res)/(len(x)-2)
    return b, math.sqrt(s2/sxx), res
T975_14 = 2.145  # t(0.975, df=14)
out = {}
for name, p in RUNS.items():
    S = [s for s in load(p) if s["switch"] >= 5]
    x = [s["switch"] for s in S]
    r = {}
    for k in ("private_mb", "gc_committed_mb", "native_estimate_mb", "vm_private_commit_mb", "gc_heap_size_mb"):
        y = [s[k] for s in S]; b, se, res = ols(x, y)
        lag1 = sum(res[i]*res[i+1] for i in range(len(res)-1))/sum(q*q for q in res)
        # generation-adjusted slope: add an indicator for the target generation (A/B alternation)
        g = [1.0 if s["to"] == S[0]["to"] else 0.0 for s in S]
        # two-regressor OLS via normal equations
        import itertools
        n = len(x); X = [[1, a, c] for a, c in zip(x, g)]
        XtX = [[sum(X[i][j]*X[i][k] for i in range(n)) for k in range(3)] for j in range(3)]
        Xty = [sum(X[i][j]*y[i] for i in range(n)) for j in range(3)]
        # solve 3x3
        M = [row[:] + [v] for row, v in zip(XtX, Xty)]
        for c in range(3):
            piv = max(range(c, 3), key=lambda rr: abs(M[rr][c])); M[c], M[piv] = M[piv], M[c]
            for rr in range(3):
                if rr != c:
                    f = M[rr][c]/M[c][c]; M[rr] = [u - f*v for u, v in zip(M[rr], M[c])]
        beta = [M[i][3]/M[i][i] for i in range(3)]
        # permutation p-value for slope >= observed (H0: no trend; exchangeable residual order)
        random.seed(1); cnt = 0; N = 20000
        for _ in range(N):
            yy = y[:]; random.shuffle(yy)
            if ols(x, yy)[0] >= b: cnt += 1
        r[k] = {"slope": round(b, 3), "se": round(se, 3), "ci95": [round(b-T975_14*se, 3), round(b+T975_14*se, 3)],
                "sd": round(st.pstdev(y), 1), "lag1_resid_autocorr": round(lag1, 2),
                "slope_adjusting_for_target_generation": round(beta[1], 3), "generation_effect": round(beta[2], 1),
                "perm_p_slope_ge_observed": round(cnt/N, 3)}
    out[name] = r
json.dump(out, open(r"./stats.json", "w"), indent=1)
for n, r in out.items():
    print(n)
    for k, v in r.items(): print(f"  {k:22} {v}")
