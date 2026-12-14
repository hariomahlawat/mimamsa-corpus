"""R1 Path B P1: single-generation soak decision rule (declared before execution).
Usage: python -I p1_analyse.py <out.json> <samples_soak1.jsonl> <samples_soak2.jsonl> ...   (in soak order)
Unit = the soak. Per soak: window from WARMUP_MIN to the end; 30-min batch means by time (batches wholly inside the
window); soak slope = OLS of batch means on batch mid-time (MiB/h). Pooled over R valid soaks:
b = mean, s = SD, SE = s/sqrt(R), df = R-1; U = b + t(.95,df)*SE; Lo = b - t(.975,df)*SE.
Per decision metric: BOUNDED if U < L; GROWING if Lo > L (Bonferroni over the 2 metrics); else INCONCLUSIVE.
P1: BOUNDED iff both metrics BOUNDED; GROWING if either GROWING; else INCONCLUSIVE.
Validity is decided from run conditions only (never from memory values)."""
import json, math, sys

L_LIMIT = 2.0                                   # MiB/h, owner decision 2026-12-15
DECISION = ["private_mb", "vm_private_commit_outside_gc_mb"]
DESCRIPTIVE = ["native_estimate_mb", "gc_heap_size_mb", "gc_committed_mb", "working_set_mb", "vm_private_commit_mb",
               "gc_fragmented_mb", "jit_methods", "handles", "threads"]
WARMUP_MIN, BATCH_MIN, MIN_SAMPLES_PER_BATCH = 60, 30, 25
EXPECTED_S, GAP_S, MAX_GAPS, MIN_FRACTION = 60.5, 120.0, 3, 0.95
T95 = {1: 6.314, 2: 2.920, 3: 2.353, 4: 2.132, 5: 2.015, 6: 1.943, 7: 1.895}
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365}

def ols(x, y):
    n = len(x); mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    res = [c - my - b * (a - mx) for a, c in zip(x, y)]
    return b, math.sqrt(sum(r * r for r in res) / (n - 2) / sxx) if n > 2 else None

def soak(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    t = [r["elapsed_s"] for r in rows]
    gaps = [b - a for a, b in zip(t, t[1:])]
    end_h = t[-1] / 3600
    expected = max(0.0, (t[-1] - WARMUP_MIN * 60)) / EXPECTED_S
    in_window = sum(1 for v in t if v >= WARMUP_MIN * 60)
    cond = {"all_to_A": all(r.get("to") == "A" for r in rows), "all_switch_ms_0": all(not r.get("switch_ms") for r in rows),
            "releases_total_0": all(r.get("releases_total", 0) == 0 for r in rows), "slots_alive_0": all(r.get("slots_alive", 0) == 0 for r in rows),
            "gaps_over_120s": sum(1 for g in gaps if g > GAP_S), "window_sample_fraction": in_window / expected if expected else 0.0,
            "span_h": end_h}
    cond["valid"] = (cond["all_to_A"] and cond["all_switch_ms_0"] and cond["releases_total_0"] and cond["slots_alive_0"]
                     and cond["gaps_over_120s"] <= MAX_GAPS and cond["window_sample_fraction"] >= MIN_FRACTION)
    out = {"file": path.replace("\\", "/").split("/")[-1], "conditions": cond, "metrics": {}}
    for m in DECISION + DESCRIPTIVE:
        pts = [(r["elapsed_s"] / 3600, r[m]) for r in rows if r.get(m) is not None and r["elapsed_s"] >= WARMUP_MIN * 60
               and m not in (r.get("c0_invalid") or [])]
        Lh = BATCH_MIN / 60; bk = {}
        for a, v in pts: bk.setdefault(int((a - WARMUP_MIN / 60) // Lh), []).append(v)
        last_full = int((end_h - WARMUP_MIN / 60) // Lh)               # batches wholly inside the window
        bm = [(WARMUP_MIN / 60 + (k + 0.5) * Lh, sum(v) / len(v)) for k, v in sorted(bk.items())
              if k < last_full and len(v) >= MIN_SAMPLES_PER_BATCH]
        mo = {"n_samples": len(pts), "n_batches": len(bm), "batch_means": [round(v, 3) for _, v in bm]}
        if len(bm) >= 3:
            b, se = ols([a for a, _ in bm], [v for _, v in bm]); mo["slope_per_h"] = b; mo["slope_se_within"] = se
        if m in ("handles", "threads") and len(pts) > 120:          # step check (descriptive): last hour vs first window hour
            first = sorted(v for a, v in pts if a < WARMUP_MIN / 60 + 1); last = sorted(v for a, v in pts if a > end_h - 1)
            mo["median_first_window_hour"] = first[len(first) // 2]; mo["median_last_hour"] = last[len(last) // 2]
        out["metrics"][m] = mo
    return out

def main(dst, files):
    soaks = [soak(f) for f in files]
    valid = [s for s in soaks if s["conditions"]["valid"]]
    res = {"limit_mib_per_h": L_LIMIT, "warmup_min": WARMUP_MIN, "batch_min": BATCH_MIN, "soaks": soaks,
           "n_soaks": len(soaks), "n_valid": len(valid), "pooled": {}}
    R = len(valid)
    for m in DECISION + DESCRIPTIVE:
        bs = [s["metrics"][m].get("slope_per_h") for s in valid]
        if R < 2 or any(b is None for b in bs): res["pooled"][m] = {"R": R, "note": "insufficient"}; continue
        mean = sum(bs) / R; sd = math.sqrt(sum((b - mean) ** 2 for b in bs) / (R - 1)); se = sd / math.sqrt(R); df = R - 1
        p = {"R": R, "slopes": bs, "mean": mean, "sd": sd, "se": se, "df": df, "U95": mean + T95[df] * se, "Lo975": mean - T975[df] * se}
        if m in DECISION:
            p["outcome"] = "BOUNDED" if p["U95"] < L_LIMIT else "GROWING" if p["Lo975"] > L_LIMIT else "INCONCLUSIVE"
        res["pooled"][m] = p
    oc = [res["pooled"][m].get("outcome") for m in DECISION]
    if R < 4: res["P1"] = "INCOMPLETE (fewer than 4 valid soaks)"
    else: res["P1"] = "GROWING" if "GROWING" in oc else "BOUNDED" if all(o == "BOUNDED" for o in oc) else "INCONCLUSIVE"
    json.dump(res, open(dst, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"P1": res["P1"], "n_valid": R, **{m: res["pooled"][m].get("outcome") for m in DECISION}}))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
