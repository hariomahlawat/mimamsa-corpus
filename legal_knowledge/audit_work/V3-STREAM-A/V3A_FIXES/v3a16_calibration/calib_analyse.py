"""V3A-16 C1/C2 calibration analysis (declared in the protocol before execution).

Per run and metric: OLS y = a + b*switch + c*[to == A] over post-warm-up samples (harness rule: skip
ceil(n_samples * 0.2) of the samples including switch 0), slope b, OLS SE, residual SD, lag-1 autocorrelation of the
residuals, AR(1)-inflated SE = SE * sqrt((1+rho)/(1-rho)) with rho floored at 0, and the A/B coefficient.
Also: the private-bytes gap (walk-before private bytes minus the walk's MEM_PRIVATE commit) and C0 validity.
Usage: python calib_analyse.py <out_json> <run_root> [<run_root> ...]
"""
import json, math, os, sys, glob

METRICS = ("private_mb", "vm_private_commit_outside_gc_mb", "native_estimate_mb", "private_mb_inprocess")


def solve3(X, y):
    # normal equations for 3 parameters
    A = [[sum(X[k][i] * X[k][j] for k in range(len(X))) for j in range(3)] for i in range(3)]
    b = [sum(X[k][i] * y[k] for k in range(len(X))) for i in range(3)]
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(3):
        p = max(range(c, 3), key=lambda r: abs(M[r][c])); M[c], M[p] = M[p], M[c]
        if abs(M[c][c]) < 1e-12: return None, None
        for r in range(3):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [M[r][k] - f * M[c][k] for k in range(4)]
    beta = [M[i][3] / M[i][i] for i in range(3)]
    # inverse of A for the SE of the slope
    inv = [[0.0] * 3 for _ in range(3)]
    for col in range(3):
        e = [1.0 if i == col else 0.0 for i in range(3)]
        M2 = [A[i][:] + [e[i]] for i in range(3)]
        for c in range(3):
            p = max(range(c, 3), key=lambda r: abs(M2[r][c])); M2[c], M2[p] = M2[p], M2[c]
            for r in range(3):
                if r != c:
                    f = M2[r][c] / M2[c][c]
                    M2[r] = [M2[r][k] - f * M2[c][k] for k in range(4)]
        for i in range(3): inv[i][col] = M2[i][3] / M2[i][i]
    return beta, inv


def fit(samples, key):
    n = len(samples); skip = math.ceil(n * 0.2 - 1e-9)
    pts = [(s["switch"], 1.0 if s["to"] == "A" else 0.0, s.get(key)) for s in samples[skip:] if s.get(key) is not None]
    if len(pts) < 6: return None
    X = [[1.0, x, a] for x, a, _ in pts]; y = [v for _, _, v in pts]
    beta, inv = solve3(X, y)
    if beta is None: return None
    res = [y[k] - sum(beta[i] * X[k][i] for i in range(3)) for k in range(len(y))]
    df = len(y) - 3; s2 = sum(r * r for r in res) / df
    se = math.sqrt(s2 * inv[1][1])
    rho = sum(res[k] * res[k - 1] for k in range(1, len(res))) / sum(r * r for r in res)
    rf = max(rho, 0.0)
    return {"n": len(y), "slope": beta[1], "se": se, "resid_sd": math.sqrt(s2), "rho1": rho,
            "se_ar1": se * math.sqrt((1 + rf) / (1 - rf)) if rf < 0.99 else None, "ab_effect": beta[2]}


def main(out, roots):
    result = {}
    for root in roots:
        sj = glob.glob(os.path.join(root, "out", "samples_*.jsonl")); sm = glob.glob(os.path.join(root, "out", "summary_*.json"))
        name = os.path.basename(root)
        if not sj or not sm: result[name] = {"status": "NO_OUTPUT"}; continue
        S = [json.loads(l) for l in open(sj[0], encoding="utf-8") if l.strip()]
        summ = json.load(open(sm[0], encoding="utf-8"))
        r = {"verdict": summ.get("verdict"), "switches": summ.get("switches_completed"), "hard_failures": len(summ.get("hard_failures") or []),
             "c0": summ.get("c0"), "positive_control_kib": (summ.get("positive_control") or {}).get("kib_per_switch"),
             "runtime_env": {k: v for k, v in (summ.get("runtime_environment") or {}).items() if "JitHost" in k or "gcServer" in k} if isinstance(summ.get("runtime_environment"), dict) else None,
             "fits": {m: fit(S, m) for m in METRICS}}
        gaps = [s["private_mb_walk_before"] - s["vm_private_commit_mb"] for s in S if s.get("private_mb_walk_before") is not None and s.get("vm_private_commit_mb") is not None]
        skew = [s["private_mb_walk_after"] - s["private_mb_walk_before"] for s in S if s.get("private_mb_walk_after") is not None and s.get("private_mb_walk_before") is not None]
        old = [s["private_mb"] - s["vm_private_commit_mb"] for s in S if s.get("private_mb") is not None and s.get("vm_private_commit_mb") is not None]
        def st(v): return None if not v else {"mean": sum(v) / len(v), "min": min(v), "max": max(v), "n": len(v)}
        r["gap_walkbefore_minus_walk_mb"] = st(gaps); r["walk_bracket_drift_mb"] = st(skew); r["gap_private_minus_walk_mb"] = st(old)
        jit = [s.get("jit_methods") for s in S]
        r["jit_methods_first_last"] = (jit[0], jit[-1]) if jit else None
        result[name] = r
    json.dump(result, open(out, "w", encoding="utf-8"), indent=1, sort_keys=True)
    for name, r in result.items():
        if "fits" not in r: print(name, r); continue
        f = r["fits"]["vm_private_commit_outside_gc_mb"] or {}; p = r["fits"]["private_mb"] or {}
        print(f"{name:22s} {r['verdict']:<12s} sw {r['switches']} c0inv {r['c0'] and r['c0'].get('invalid_samples')} "
              f"| outside_gc b={f.get('slope', float('nan')):+.4f} se={f.get('se', float('nan')):.4f} sd={f.get('resid_sd', float('nan')):.3f} rho={f.get('rho1', float('nan')):+.2f} ab={f.get('ab_effect', float('nan')):+.2f} "
              f"| private b={p.get('slope', float('nan')):+.4f} se={p.get('se', float('nan')):.4f} sd={p.get('resid_sd', float('nan')):.3f} rho={p.get('rho1', float('nan')):+.2f} "
              f"| gap {r['gap_walkbefore_minus_walk_mb'] and round(r['gap_walkbefore_minus_walk_mb']['mean'], 2)} drift {r['walk_bracket_drift_mb'] and round(r['walk_bracket_drift_mb']['max'], 2)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
