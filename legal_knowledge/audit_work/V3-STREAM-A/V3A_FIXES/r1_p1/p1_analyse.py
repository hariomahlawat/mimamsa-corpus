"""R1 Path B P1 decision rule, r2 (Fable review B1-B3, M2, M5), declared before execution.
Usage: python -I p1_analyse.py <out.json> <soak_root> [<soak_root> ...]
Pass EVERY attempt root (v3r2_p1_soak<k>_a<n>) that produced at least one sample, in launch order. Each root's
out\\samples_*.jsonl and out\\summary_*.json are read. Unit = the soak. Validity is decided from run conditions only.
Per soak and metric: window [60 min, end]; 30-min batch means by time (exactly 14 full batches required);
soak slope = OLS of batch means on batch mid-time (per hour). Pooled over the first 4 valid soaks:
U = mean + t(.95,3)*SE; Lo = mean - t(.9875,3)*SE (one-sided Bonferroni over the 4 decision metrics: familywise false-GROWING <= 5%).
Outcome per metric: BOUNDED if U < limit; GROWING if Lo > limit; else INCONCLUSIVE.
P1: BOUNDED iff every decision metric BOUNDED; GROWING if any GROWING; INCONCLUSIVE otherwise; INCOMPLETE per rule."""
import glob, json, math, os, sys

LIMITS = {"private_mb": 2.0, "vm_private_commit_outside_gc_mb": 2.0,   # MiB/h, owner decision 2026-12-15
          "handles": 5.0, "threads": 0.5}                               # per hour; P1 step-test limits (declared r2)
DESCRIPTIVE = ["native_estimate_mb", "gc_heap_size_mb", "gc_committed_mb", "working_set_mb", "vm_private_commit_mb",
               "gc_fragmented_mb", "jit_methods"]
WARMUP_MIN, BATCH_MIN, MIN_PER_BATCH, N_BATCHES = 60, 30, 25, 14
MIN_SPAN_H, GAP_S, MAX_GAPS, MAX_C0_FRACTION, MIN_READER_N = 8.0, 120.0, 3, 0.05, 2300
R_REQUIRED = 4
T95_3, T_BONF_3 = 2.353, 4.177          # t(.95,3); t(.9875,3): one-sided Bonferroni over 4 metrics

def ols(x, y):
    n = len(x); mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    res = [c - my - b * (a - mx) for a, c in zip(x, y)]
    return b, math.sqrt(sum(r * r for r in res) / (n - 2) / sxx)

def soak(root):
    sp = glob.glob(os.path.join(root, "out", "samples_*.jsonl")); sm = glob.glob(os.path.join(root, "out", "summary_*.json"))
    name = os.path.basename(root.rstrip("\\/"))
    if not sp: return {"root": name, "valid": False, "replaceable": True, "reasons": ["NO_SAMPLES"]}
    rows = [json.loads(l) for l in open(sp[0], encoding="utf-8") if l.strip()]
    summ = json.load(open(sm[0], encoding="utf-8")) if sm else None
    t = [r["elapsed_s"] for r in rows]; gaps = [b - a for a, b in zip(t, t[1:])]
    win = [r for r in rows if r["elapsed_s"] >= WARMUP_MIN * 60]
    reasons = []
    if not all(r.get("to") == "A" and not r.get("switch_ms") and r.get("releases_total", 0) == 0 and r.get("slots_alive", 0) == 0 for r in rows):
        reasons.append("SWITCH_OR_RELEASE_OBSERVED")
    if sum(1 for g in gaps if g > GAP_S) > MAX_GAPS: reasons.append("GAPS")
    if (t[-1] / 3600 if t else 0) < MIN_SPAN_H: reasons.append("TRUNCATED")
    c0 = sum(1 for r in win if r.get("c0_invalid"))
    if win and c0 / len(win) > MAX_C0_FRACTION: reasons.append("C0_INVALID_OVER_5PCT")
    if any((r.get("reader_n") or 0) < MIN_READER_N for r in rows[1:]): reasons.append("READER_LOAD_BELOW_FLOOR")
    rr = (summ or {}).get("readers_result") or {}
    if summ is None: reasons.append("NO_SUMMARY")
    elif rr.get("other", 0) or rr.get("unknown_generation_header", 0): reasons.append("READER_UNEXPECTED_STATUS")
    abort = (summ or {}).get("abort_reason")
    if abort: reasons.append("ABORTED:" + str(abort)[:80])
    # B2: a soak cut short by the harness free-RAM floor is not replaceable (the abort is outcome-dependent)
    harness_abort = bool(abort)                    # N3: any harness abort may be outcome-dependent -> not replaceable
    out = {"root": name, "n_samples": len(rows), "span_h": t[-1] / 3600 if t else 0, "c0_invalid_in_window": c0,
           "reader_n_min": min((r.get("reader_n") or 0) for r in rows[1:]) if len(rows) > 1 else None, "metrics": {}}
    end_h = t[-1] / 3600
    for m in list(LIMITS) + DESCRIPTIVE:
        walk = m.startswith("vm_")
        pts = [(r["elapsed_s"] / 3600, r[m]) for r in win if r.get(m) is not None and not (walk and r.get("c0_invalid"))]
        Lh = BATCH_MIN / 60; bk = {}
        for a, v in pts: bk.setdefault(int((a - WARMUP_MIN / 60) // Lh), []).append(v)
        last_full = int((end_h - WARMUP_MIN / 60) // Lh)
        bm = [(WARMUP_MIN / 60 + (k + 0.5) * Lh, sum(v) / len(v)) for k, v in sorted(bk.items()) if k < last_full and len(v) >= MIN_PER_BATCH][:N_BATCHES]
        mo = {"n_points": len(pts), "n_batches": len(bm), "batch_means": [round(v, 4) for _, v in bm]}
        if len(bm) >= 3: mo["slope_per_h"], mo["slope_se_within"] = ols([a for a, _ in bm], [v for _, v in bm])
        if m in LIMITS and len(bm) != N_BATCHES and "INCOMPLETE_BATCHES" not in reasons: reasons.append("INCOMPLETE_BATCHES")
        out["metrics"][m] = mo
    out.update(valid=not reasons, reasons=reasons, replaceable=not harness_abort)
    return out

LAUNCH_DIR = r"C:\Mimamsa-Scratch\p1run"

def confirmed(root):
    """N2: an attempt is a soak only if its launch log records SOAK_CONFIRMED; NOT_A_RUN / refused attempts are not."""
    name = os.path.basename(root.rstrip("\\/"))                    # v3r2_p1_soak<k>_a<n>
    k = name.replace("v3r2_p1_", "launch_")
    log = os.path.join(LAUNCH_DIR, k, "launch.jsonl")
    if not os.path.exists(log): return False
    ev = [json.loads(l).get("event") for l in open(log, encoding="utf-8-sig") if l.strip()]
    return "SOAK_CONFIRMED" in ev and "NOT_A_RUN" not in ev

def main(dst, roots):
    skipped = [os.path.basename(r.rstrip("\\/")) for r in roots if not confirmed(r)]
    soaks = [soak(r) for r in roots if confirmed(r)]
    res = {"limits_per_h": LIMITS, "soaks": soaks, "not_a_soak": skipped, "pooled": {}}
    invalid = [s for s in soaks if not s["valid"]]
    valid = [s for s in soaks if s["valid"]][:R_REQUIRED]
    if any(not s["replaceable"] for s in invalid): res["P1"] = "INCOMPLETE (a soak was ended by a harness abort: not replaceable)"
    elif len(invalid) > 1: res["P1"] = "INCOMPLETE (more than one invalid soak)"
    elif len(valid) < R_REQUIRED: res["P1"] = f"INCOMPLETE ({len(valid)} of {R_REQUIRED} valid soaks)"
    else: res["P1"] = None
    for m in list(LIMITS) + DESCRIPTIVE:
        bs = [s["metrics"][m].get("slope_per_h") for s in valid]
        if len(valid) < 2 or any(b is None for b in bs): continue
        R = len(bs); mean = sum(bs) / R; sd = math.sqrt(sum((b - mean) ** 2 for b in bs) / (R - 1)); se = sd / math.sqrt(R)
        p = {"R": R, "slopes": bs, "mean": mean, "sd": sd, "se": se}
        if R == R_REQUIRED and res["P1"] is None:        # N4: no bounds at all when P1 is INCOMPLETE
            p["U95"] = mean + T95_3 * se; p["Lo_bonf"] = mean - T_BONF_3 * se
            if m in LIMITS: p["outcome"] = "BOUNDED" if p["U95"] < LIMITS[m] else "GROWING" if p["Lo_bonf"] > LIMITS[m] else "INCONCLUSIVE"
        res["pooled"][m] = p
    if res["P1"] is None:
        oc = [res["pooled"][m]["outcome"] for m in LIMITS]
        res["P1"] = "GROWING" if "GROWING" in oc else "BOUNDED" if all(o == "BOUNDED" for o in oc) else "INCONCLUSIVE"
    json.dump(res, open(dst, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"P1": res["P1"], "valid": len(valid), "invalid": len(invalid), **{m: res["pooled"].get(m, {}).get("outcome") for m in LIMITS}}))

if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit("usage: p1_analyse.py <out.json> <soak_root>...")
    main(sys.argv[1], sys.argv[2:])
