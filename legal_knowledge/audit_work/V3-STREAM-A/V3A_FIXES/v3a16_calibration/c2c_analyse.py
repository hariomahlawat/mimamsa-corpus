"""C2c analysis exactly as declared in V3A16_C2C_REPLICATE_RULE_QUALIFICATION_2026-12-14.md (79910b89).

Per run and acceptance metric: OLS y = a + b*switch + c*[to == A] over window W200 (switches 40-200, primary) and
W100 (40-100); slope b. Pooled rule at R runs (run = unit): b_bar, s, SE = s/sqrt(R), df = R-1;
U/L = b_bar +/- t.95,df*SE. GROWING: Holm over the two metrics on H0 slope <= 0.05 (largest z vs t.975, then the
other vs t.95). BOUNDED: U < 0.05 on both. Else INCONCLUSIVE. A run is INVALID if its driver exit code is non-zero,
it has no summary, fewer than 201 samples, or any c0_invalid sample; INVALID runs are excluded and disclosed; more
than 2 INVALID in an arm makes that arm INVALID (descriptive statistics only).
Retained metrics (reported only): pooled mean over runs of (last-quarter mean - first-quarter mean) of W200 samples,
against limit x distance between quarter midpoints.
Recovery = (b_leak - b_null)/0.0498 with a Welch 90% interval. Bootstrap: 10,000 resamples of runs with replacement,
seed 20261214, R in {4,6,8,10,12}.
No third-party packages: Student t quantiles come from the regularised incomplete beta function.
Usage: python c2c_analyse.py <out_json> <runs_parent_dir> <driver_log>
"""
import json, glob, math, os, random, re, sys

LIM, LEAK = 0.05, 51 / 1024
MET = ("private_mb", "vm_private_commit_outside_gc_mb")
RET = {"handles": 0.5, "threads": 0.05, "gc_heap_size_mb": 0.02}
WIN = {"W200": (40, 200), "W100": (40, 100)}
RS = (4, 6, 8, 10, 12)


# ---- Student t without scipy -------------------------------------------------------------------------------------
def _betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300); h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(1 + aa / c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(1 + aa / c) > 1e-300 else 1e-300
        de = d * c; h *= de
        if abs(de - 1) < 1e-14: break
    return h


def _ibeta(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2): return math.exp(lb) * _betacf(a, b, x) / a
    return 1 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def t_cdf(t, df):
    p = 0.5 * _ibeta(df / 2, 0.5, df / (df + t * t))
    return 1 - p if t >= 0 else p


def t_q(p, df):
    lo, hi = -60.0, 60.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2


# ---- fitting -------------------------------------------------------------------------------------------------------
def slope(S, key, lo, hi):
    pts = [(s["switch"], 1.0 if s["to"] == "A" else 0.0, float(s[key])) for s in S if lo <= s["switch"] <= hi]
    n = len(pts)
    # OLS with intercept, switch and A/B indicator via normal equations
    X = [[1.0, x, a] for x, a, _ in pts]; y = [v for *_, v in pts]
    A = [[sum(r[i] * r[j] for r in X) for j in range(3)] for i in range(3)]
    b = [sum(X[k][i] * y[k] for k in range(n)) for i in range(3)]
    M = [A[i][:] + [b[i]] for i in range(3)]
    for c in range(3):
        p = max(range(c, 3), key=lambda r: abs(M[r][c])); M[c], M[p] = M[p], M[c]
        for r in range(3):
            if r != c:
                f = M[r][c] / M[c][c]; M[r] = [M[r][k] - f * M[c][k] for k in range(4)]
    return M[1][3] / M[1][1]


def step(S, key, lo, hi):
    W = sorted((s for s in S if lo <= s["switch"] <= hi), key=lambda s: s["switch"])
    q = len(W) // 4
    first, last = W[:q], W[-q:]
    mid = lambda xs: sum(s["switch"] for s in xs) / len(xs)
    mean = lambda xs: sum(float(s[key]) for s in xs) / len(xs)
    return mean(last) - mean(first), mid(last) - mid(first)


def mean(v): return sum(v) / len(v)
def sd(v):
    m = mean(v); return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def pooled(slopes_by_metric):
    """slopes_by_metric: {metric: [slopes]} -> outcome dict per the declared pooled rule."""
    R = len(next(iter(slopes_by_metric.values()))); df = R - 1
    t95, t975 = t_q(0.95, df), t_q(0.975, df)
    row = {}
    for m, v in slopes_by_metric.items():
        bb, se = mean(v), sd(v) / math.sqrt(R)
        se = se if se > 0 else 1e-12
        row[m] = dict(b_bar=bb, s=sd(v), se=se, U=bb + t95 * se, L=bb - t95 * se, z=(bb - LIM) / se)
    zs = sorted(MET, key=lambda m: -row[m]["z"])
    growing = row[zs[0]]["z"] > t975    # Holm step 1; step 2 only matters once step 1 rejects
    bounded = all(row[m]["U"] < LIM for m in MET)
    out = "GROWING" if growing else ("BOUNDED" if bounded else "INCONCLUSIVE")
    return out, row


def main(out_path, parent, driver_log):
    exits = {}
    for line in open(driver_log, encoding="utf-8", errors="replace"):
        mm = re.search(r"END (c2c_\S+) exit (\S+)", line)
        if mm: exits[mm.group(1)] = mm.group(2)
    runs, invalid = {}, {}
    for d in sorted(glob.glob(os.path.join(parent, "v3r2_cal_c2c_*"))):
        if not os.path.isdir(d): continue
        name = os.path.basename(d).replace("v3r2_cal_", "")
        why = []
        if exits.get(name) != "0": why.append(f"exit={exits.get(name)}")
        sm = glob.glob(d + "/out/summary_*.json"); sp = glob.glob(d + "/out/samples_*.jsonl")
        if not sm: why.append("no summary")
        S = [json.loads(l) for l in open(sp[0])] if sp else []
        if len(S) < 201: why.append(f"samples={len(S)}")
        nbad = sum(1 for s in S if s.get("c0_invalid"))
        if nbad: why.append(f"c0_invalid={nbad}")
        if why: invalid[name] = why
        else: runs[name] = S
    arms = {a: sorted(n for n in runs if f"_{a}" in n) for a in ("null", "leak51")}
    res = {"declared_in": "79910b89", "invalid_runs": invalid,
           "arm_invalid": {a: sum(1 for n in invalid if f"_{a}" in n) > 2 for a in arms},
           "R": {a: len(v) for a, v in arms.items()}, "per_run": {}, "pooled": {}, "recovery": {},
           "retained_step": {}, "bootstrap": {}}
    slopes = {w: {a: {m: [] for m in MET} for a in arms} for w in WIN}
    for a, names in arms.items():
        for n in names:
            res["per_run"][n] = {}
            for w, (lo, hi) in WIN.items():
                for m in MET:
                    b = slope(runs[n], m, lo, hi); slopes[w][a][m].append(b)
                    res["per_run"][n][f"{w}_{m}"] = round(b, 4)
    for w in WIN:
        res["pooled"][w] = {}
        for a in arms:
            o, row = pooled(slopes[w][a])
            res["pooled"][w][a] = {"outcome": o, **{m: {k: round(v, 4) for k, v in row[m].items()} for m in MET}}
        res["recovery"][w] = {}
        for m in MET:
            x, y = slopes[w]["leak51"][m], slopes[w]["null"][m]
            d = mean(x) - mean(y)
            vx, vy = sd(x) ** 2 / len(x), sd(y) ** 2 / len(y)
            se = math.sqrt(vx + vy)
            dfw = (vx + vy) ** 2 / (vx ** 2 / (len(x) - 1) + vy ** 2 / (len(y) - 1))
            t = t_q(0.95, dfw)
            res["recovery"][w][m] = dict(diff=round(d, 4), recovery=round(d / LEAK, 3),
                                         ci90=[round((d - t * se) / LEAK, 3), round((d + t * se) / LEAK, 3)],
                                         welch_df=round(dfw, 1))
    lo, hi = WIN["W200"]
    for a, names in arms.items():
        res["retained_step"][a] = {}
        for k, lim in RET.items():
            st = [step(runs[n], k, lo, hi) for n in names if k in runs[n][0]]
            if not st: res["retained_step"][a][k] = "absent"; continue
            ms, dist = mean([s for s, _ in st]), mean([d for _, d in st])
            res["retained_step"][a][k] = dict(mean_step=round(ms, 4), allowed=round(lim * dist, 4),
                                              passes=ms <= lim * dist)
    rng = random.Random(20261214)
    for a in arms:
        res["bootstrap"][a] = {}
        base = slopes["W200"][a]; R0 = len(base[MET[0]])
        for R in RS:
            cnt = {"BOUNDED": 0, "GROWING": 0, "INCONCLUSIVE": 0}
            for _ in range(10000):
                idx = [rng.randrange(R0) for _ in range(R)]
                o, _ = pooled({m: [base[m][i] for i in idx] for m in MET}); cnt[o] += 1
            res["bootstrap"][a][R] = {k: v / 10000 for k, v in cnt.items()}
    lk, nl = res["bootstrap"]["leak51"], res["bootstrap"]["null"]
    res["qualification_W200"] = {
        "Q1_leak_R12_not_BOUNDED": res["pooled"]["W200"]["leak51"]["outcome"] != "BOUNDED",
        "Q2_false_bounded_by_R": {R: lk[R]["BOUNDED"] for R in RS},
        "Q2_holds_at_R": [R for R in RS if lk[R]["BOUNDED"] <= 0.05],
        "Q3_null_bounded_by_R": {R: nl[R]["BOUNDED"] for R in RS},
        "Q3_holds_at_R": [R for R in RS if nl[R]["BOUNDED"] >= 0.80]}
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("invalid_runs", "R", "pooled", "recovery", "retained_step",
                                          "qualification_W200")}, indent=1))


if __name__ == "__main__":
    # self-check of the t quantile against tabulated values
    for p, df, ref in ((0.95, 11, 1.7959), (0.975, 11, 2.2010), (0.95, 3, 2.3534), (0.80, 9, 0.8834)):
        assert abs(t_q(p, df) - ref) < 1e-3, (p, df, t_q(p, df))
    main(*sys.argv[1:4])
