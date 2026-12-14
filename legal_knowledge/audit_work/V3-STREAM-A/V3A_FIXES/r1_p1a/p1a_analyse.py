"""R1 P1a soak pilot: fixed descriptive analysis (declared before execution; no verdict).
Usage: python -I p1a_analyse.py <samples_*.jsonl> <out.json>
Slopes are regressed on elapsed time (hours), never on the sample index. The harness's own verdict/slope fields
are ignored (P1a declaration B2)."""
import json, math, sys

METRICS = ["private_mb", "vm_private_commit_outside_gc_mb", "working_set_mb", "gc_heap_size_mb", "gc_committed_mb",
           "gc_fragmented_mb", "native_estimate_mb", "vm_private_commit_mb", "handles", "threads", "jit_methods"]
WARMUPS_MIN = [0, 30, 60]
BATCH_MIN = [5, 10, 15, 30]
STEP_MIB = 1.0                     # a first difference of |d| >= 1 MiB counts as a step (memory metrics)
GAP_S = 120.0
H_ILLUSTRATIVE = [1.0, 2.0, 5.0]   # MiB/h; illustrative only, the owner sets H for P1

def ols(x, y):
    n = len(x)
    if n < 3: return None
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0: return None
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    res = [c - (my + b * (a - mx)) for a, c in zip(x, y)]
    s2 = sum(r * r for r in res) / (n - 2)
    return {"n": n, "slope": b, "se_unadjusted": math.sqrt(s2 / sxx), "resid_sd": math.sqrt(s2), "res": res}

def acf(r, k):
    n = len(r); m = sum(r) / n; d = sum((v - m) ** 2 for v in r)
    return None if d == 0 or k >= n else sum((r[i] - m) * (r[i + k] - m) for i in range(n - k)) / d

def batches(t_h, y, minutes):
    L = minutes / 60.0; out = {}
    for a, v in zip(t_h, y): out.setdefault(int(a // L), []).append(v)
    full = [(k, vs) for k, vs in sorted(out.items()) if len(vs) >= max(2, int(minutes * 0.6))]   # drop sparse/edge batches
    return [((k + 0.5) * L, sum(vs) / len(vs)) for k, vs in full]

def main(src, dst):
    rows = [json.loads(l) for l in open(src, encoding="utf-8") if l.strip()]
    out = {"source": src.replace("\\", "/").split("/")[-1], "n_samples": len(rows), "verdict": "NONE (descriptive pilot)"}
    t = [r["elapsed_s"] for r in rows]
    gaps = [b - a for a, b in zip(t, t[1:])]
    out["interval_s"] = {"min": min(gaps), "median": sorted(gaps)[len(gaps) // 2], "max": max(gaps), "mean": sum(gaps) / len(gaps),
                         "gaps_over_120s": [i + 1 for i, g in enumerate(gaps) if g > GAP_S]} if gaps else None
    out["span_h"] = (t[-1] - t[0]) / 3600 if len(t) > 1 else 0
    # invalidity / condition checks (M3, B1)
    out["conditions"] = {
        "all_to_A": all(r.get("to") == "A" for r in rows),
        "all_switch_ms_0": all(not r.get("switch_ms") for r in rows),
        "releases_total_always_0": all(r.get("releases_total", 0) == 0 for r in rows),
        "slots_alive_always_0": all(r.get("slots_alive", 0) == 0 for r in rows),
        "c0_invalid_samples": sum(1 for r in rows if r.get("c0_invalid")),
    }
    out["conditions"]["valid_soak"] = all(out["conditions"][k] for k in ("all_to_A", "all_switch_ms_0", "releases_total_always_0", "slots_alive_always_0"))
    # load and GC cadence per interval
    def deltas(key): return [(b.get(key) or 0) - (a.get(key) or 0) for a, b in zip(rows, rows[1:])]
    g2, dc = deltas("gc_count_gen2"), deltas("diag_calls")
    nat = [a - 2 * b for a, b in zip(g2, dc)]
    out["natural_gen2_per_interval"] = {"total": sum(nat), "mean": sum(nat) / len(nat) if nat else None, "note": "gen2 delta minus 2 forced per diag call (approximate)"}
    rn = [r.get("reader_n") or 0 for r in rows[1:]]
    out["reader_n_per_interval"] = {"min": min(rn), "max": max(rn), "mean": sum(rn) / len(rn)} if rn else None
    cpu = deltas("cpu_s"); out["cpu_s_per_interval_mean"] = sum(cpu) / len(cpu) if cpu else None
    fr = [r.get("free_ram_mib") for r in rows if r.get("free_ram_mib") is not None]
    out["free_ram_mib"] = {"min": min(fr), "max": max(fr), "start": fr[0], "end": fr[-1]} if fr else None
    lat = [r.get("reader_p99_ms") for r in rows if r.get("reader_p99_ms") is not None]
    out["reader_p99_ms_per_sample"] = {"median": sorted(lat)[len(lat) // 2], "max": max(lat)} if lat else None
    out["metrics"] = {}
    for m in METRICS:
        pts = [(r["elapsed_s"] / 3600.0, r[m]) for r in rows if r.get(m) is not None and m not in (r.get("c0_invalid") or [])]
        if len(pts) < 10: out["metrics"][m] = {"n": len(pts), "note": "insufficient"}; continue
        x, y = [p[0] for p in pts], [p[1] for p in pts]
        mo = {"n": len(pts), "excluded_c0_invalid": sum(1 for r in rows if m in (r.get("c0_invalid") or [])),
              "level": {"start": y[0], "end": y[-1], "min": min(y), "max": max(y)}, "fits_per_hour": {}}
        for w in WARMUPS_MIN:
            sel = [(a, b) for a, b in pts if a >= w / 60.0]
            f = ols([a for a, _ in sel], [b for _, b in sel])
            if f: mo["fits_per_hour"][f"from_{w}min"] = {k: f[k] for k in ("n", "slope", "se_unadjusted", "resid_sd")}
        f = ols(x, y)
        if f:
            mo["resid_acf"] = {str(k): acf(f["res"], k) for k in list(range(1, 11)) + [15, 20, 25, 30]}
        bm = {}
        for L in BATCH_MIN:
            b = batches(x, y, L)
            if len(b) >= 3:
                fb = ols([p[0] for p in b], [p[1] for p in b])
                bm[f"{L}min"] = {"n_batches": len(b), "batch_resid_var": fb["resid_sd"] ** 2 if fb else None,
                                  "slope": fb["slope"] if fb else None, "slope_se": fb["se_unadjusted"] if fb else None, "df": len(b) - 2}
        mo["batch_means"] = bm
        d = [b - a for a, b in zip(y, y[1:])]
        if m.endswith("_mb"):
            st = [v for v in d if abs(v) >= STEP_MIB]
            mo["steps"] = {"threshold_mib": STEP_MIB, "count": len(st), "up": sum(1 for v in st if v > 0), "down": sum(1 for v in st if v < 0),
                           "max_up": max(st) if st else 0, "max_down": min(st) if st else 0, "sum_steps": sum(st)}
        # P1 duration LOWER BOUND (M5): using the 30-min batch residual variance s_b^2, SE(T) ~ sqrt(12 s_b^2 L / T^3);
        # T such that 1.645*SE(T) <= H. Lower bound only: structure longer than ~30 min is invisible in 3 h.
        b30 = bm.get("30min")
        if b30 and b30["batch_resid_var"]:
            L = 0.5; sb2 = b30["batch_resid_var"]
            mo["p1_duration_lower_bound_h"] = {str(H): (12 * sb2 * L * (1.645 / H) ** 2) ** (1 / 3) for H in H_ILLUSTRATIVE}
        out["metrics"][m] = mo
    json.dump(out, open(dst, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"valid_soak": out["conditions"]["valid_soak"], "n": out["n_samples"], "span_h": round(out["span_h"], 3)}))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
