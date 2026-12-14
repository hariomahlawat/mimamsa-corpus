"""Plateau-start fits used for calib_slab0_fits.json (V3A-16 C1/C2): OLS y = a + b*switch + c*[to==A] from the first
switch after which 3 consecutive switches each add < 50 JIT methods; AR(1)-inflated SE (rho floored at 0); one-sided
95% bounds with t = 1.67. Usage: python calib_plateau_fit.py <out_json> <run_root> [...]"""
import json, glob, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import calib_analyse as ca
def fit_from(S, key, start):
    pts = [(s["switch"], 1.0 if s["to"] == "A" else 0.0, s[key]) for s in S if s["switch"] >= start]
    X = [[1.0, x, a] for x, a, _ in pts]; y = [v for *_, v in pts]
    beta, inv = ca.solve3(X, y); res = [y[k]-sum(beta[i]*X[k][i] for i in range(3)) for k in range(len(y))]
    s2 = sum(r*r for r in res)/(len(y)-3); se = math.sqrt(s2*inv[1][1]); rho = sum(res[k]*res[k-1] for k in range(1,len(res)))/sum(r*r for r in res)
    rf = max(rho, 0); return beta[1], se*math.sqrt((1+rf)/(1-rf)), math.sqrt(s2), rho, len(y)
def jit_plateau(S, rate=50):
    j = [s["jit_methods"] for s in S]
    for i in range(1, len(j)):
        if all(j[k]-j[k-1] < rate for k in range(i, min(i+3, len(j)))): return S[i]["switch"]
res = {}
for d in sys.argv[2:]:
    S = [json.loads(l) for l in open(glob.glob(os.path.join(d, "samples_*.jsonl"))[0])]
    summ = json.load(open(glob.glob(os.path.join(d, "summary_*.json"))[0]))
    jp = jit_plateau(S); row = {"verdict_old_rule": summ["verdict"], "c0_invalid": summ["c0"]["invalid_samples"], "jit_plateau": jp}
    for key in ("vm_private_commit_outside_gc_mb", "private_mb"):
        b, sea, sd, rho, n = fit_from(S, key, jp)
        row[key] = dict(slope=round(b,4), se_ar1=round(sea,4), sd=round(sd,3), rho=round(rho,2), n=n, upper95=round(b+1.67*sea,4), lower95=round(b-1.67*sea,4))
    res[os.path.basename(os.path.normpath(d)).replace("v3r2_cal_", "")] = row
json.dump(res, open(sys.argv[1], "w"), indent=1)
