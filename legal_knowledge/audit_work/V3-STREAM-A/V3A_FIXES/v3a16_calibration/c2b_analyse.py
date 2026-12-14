"""C2b analysis as declared in C3 r2 section 7 (541d85f6): fit from switch 40, OLS with the A/B term, SE inflated with
rho_U = upper one-sided 80% Fisher-z bound of the pooled lag-1 rho of the three null runs (per metric), one-sided 95%
bounds, section 4 outcome on the two acceptance metrics (GROWING: L > 0.05 with Holm across the two; BOUNDED: both
U < 0.05; else INCONCLUSIVE). t quantiles for df ~ 58: t.95 = 1.672, t.975 = 2.002.
Usage: python c2b_analyse.py <out_json> <runs_parent_dir>"""
import json, glob, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import calib_analyse as ca
START, LIM, T95, T975 = 40, 0.05, 1.672, 2.002
MET = ("private_mb", "vm_private_commit_outside_gc_mb")
def ols(S, key):
    pts = [(s["switch"], 1.0 if s["to"] == "A" else 0.0, s[key]) for s in S if s["switch"] >= START]
    X = [[1.0, x, a] for x, a, _ in pts]; y = [v for *_, v in pts]
    beta, inv = ca.solve3(X, y); res = [y[k]-sum(beta[i]*X[k][i] for i in range(3)) for k in range(len(y))]
    s2 = sum(r*r for r in res)/(len(y)-3); return beta[1], math.sqrt(s2*inv[1][1]), res
root = sys.argv[2]
runs = {os.path.basename(d).replace("v3r2_cal_", ""): [json.loads(l) for l in open(glob.glob(d + "/out/samples_*.jsonl")[0])]
        for d in sorted(glob.glob(os.path.join(root, "v3r2_cal_c2b_*"))) if os.path.isdir(d)}
rhoU = {}
for m in MET:
    num = den = 0.0; npairs = 0
    for n, S in runs.items():
        if "null" not in n: continue
        _, _, r = ols(S, m); num += sum(r[k]*r[k-1] for k in range(1, len(r))); den += sum(x*x for x in r); npairs += len(r)-1
    rho = num/den; rhoU[m] = math.tanh(math.atanh(rho) + 0.8416/math.sqrt(npairs-3)); rhoU[m+"_rho_hat"] = rho
out = {"rho_U": rhoU, "runs": {}}
for n, S in runs.items():
    row = {}
    for m in MET:
        b, se, r = ols(S, m); ru = max(rhoU[m], 0); sea = se*math.sqrt((1+ru)/(1-ru))
        rho_run = sum(r[k]*r[k-1] for k in range(1, len(r)))/sum(x*x for x in r)
        row[m] = dict(slope=round(b, 4), se_ar=round(sea, 4), U=round(b+T95*sea, 4), L=round(b-T95*sea, 4),
                      p_growing=None, rho_run=round(rho_run, 2), n=len(r), z=(b-LIM)/sea)
    zs = sorted(MET, key=lambda m: -row[m]["z"])   # Holm on H0: slope <= 0.05 (one-sided)
    growing = row[zs[0]]["z"] > T975 or (row[zs[0]]["z"] > T975 and row[zs[1]]["z"] > T95)
    bounded = all(row[m]["U"] < LIM for m in MET)
    rho_exceeds = any(row[m]["rho_run"] > rhoU[m] for m in MET)
    row["outcome"] = "GROWING" if growing else ("INCONCLUSIVE" if rho_exceeds else ("BOUNDED" if bounded else "INCONCLUSIVE"))
    row["rho_run_exceeds_rho_U"] = rho_exceeds
    for m in MET: row[m].pop("z"); row[m].pop("p_growing")
    out["runs"][n] = row
nm = {m: sum(out["runs"][n][m]["slope"] for n in out["runs"] if "null" in n)/3 for m in MET}
for n in out["runs"]:
    if "leak" in n: out["runs"][n]["control_minus_null"] = {m: round(out["runs"][n][m]["slope"]-nm[m], 4) for m in MET}
out["null_mean_slope"] = nm
json.dump(out, open(sys.argv[1], "w"), indent=1)
print("rho_U", {k: round(v, 3) for k, v in rhoU.items()})
for n, r in out["runs"].items():
    print(n.ljust(20), r["outcome"].ljust(13), " ".join(f"{m[:12]} b={r[m]['slope']:+.4f} [{r[m]['L']:+.4f},{r[m]['U']:+.4f}] rho={r[m]['rho_run']:+.2f}" for m in MET), r.get("control_minus_null", ""))
