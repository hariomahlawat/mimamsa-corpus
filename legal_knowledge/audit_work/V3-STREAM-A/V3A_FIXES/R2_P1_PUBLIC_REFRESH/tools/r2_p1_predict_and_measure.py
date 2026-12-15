"""R2 P1 dry-run (its peak_mib probe reads 0 on 64-bit Windows; see r2_p1_measure_public_pass.py): (1) predict which mkr2c gate findings a rebuild over a candidate public set would clear, using the
pinned indexes read-only through miml_index_pin.verify (exact-shingle subtraction is key-independent); (2) measure the
builder's public pass (per-text shingle sets, as miml_leak_guard.build_fingerprints and the 9-gram index builder do) for
time and peak memory with a random key and no Manual text. Prints counts only.

    python -I r2_p1_predict_and_measure.py --repo <REPO> --tree <RELEASE> --gate <GATE_REPORT> --findings <CSV>
        --tsv <TSV> --root NAME=DIR ... [--a4-new <PROVISION_VERSIONS_C13.jsonl>] --out <JSON>
"""
import argparse, csv, ctypes, hashlib, json, os, sys, time
from ctypes import wintypes
from pathlib import Path

def peak_mib():
    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    c = PMC(); c.cb = ctypes.sizeof(PMC)
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return round(c.PeakWorkingSetSize / 2**20)

ap = argparse.ArgumentParser()
for x in ("--repo", "--tree", "--gate", "--findings", "--tsv", "--out"):
    ap.add_argument(x, required=True)
ap.add_argument("--root", action="append", default=[])
ap.add_argument("--a4-new")
a = ap.parse_args()
sys.path.insert(0, str(Path(a.repo) / "tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G, miml_disclosure_check as D, miml_surfaces as S  # noqa
roots = {k: Path(v) for k, v in (r.split("=", 1) for r in a.root)}
inputs, _ = P.public_inputs((), Path(a.tsv), roots, None)
new = [p for c, rec, sha, p in inputs if c == "HELD_CORPUS_TEXT_REFRESHED"]

# (1) prediction
store = os.environ["MIMAMSA_MIML_STORE"]
v12 = P.verify(store, "fingerprints"); fps = set(v12["parsed"]["fingerprints"]); key = v12["key"]; n = int(v12["parsed"]["n"])
v9 = P.verify(store, "disclosure_index"); grams, key9 = D.grams_of(v9["parsed"]), v9["key"]
sub12, sub9 = set(), set()
for p in new:
    t = p.read_bytes().decode("utf-8", "replace")
    toks, _ = G._tokens_with_lines(t)
    sub12 |= {f for i in range(len(toks) - n + 1) if (f := G._fp(key, toks[i:i + n])) in fps}
    w = D.words(t)
    sub9 |= {k for i in range(len(w) - D.N + 1) if (k := D.gram_key(key9, w, i)) in grams}
fps_after = fps - sub12
grams_after = {k: r for k, r in grams.items() if k not in sub9}
gate = json.loads(Path(a.gate).read_text(encoding="utf-8"))
cls = {(r["unit"], r["line"], r["check"]): r["subclass"] for r in csv.DictReader(Path(a.findings).open(encoding="utf-8"))}
units = sorted({f["path"] for f in gate["findings"]})
remaining, remaining_units = {}, {}
for u in units:
    if "!" in u:
        c, m = u.split("!", 1)
        data = next(d for nm, d in S.expand_path(Path(a.tree) / c, c, {}) if nm == u)
    elif u == "research/a4_provision_versions.jsonl" and a.a4_new:
        data = Path(a.a4_new).read_bytes()   # P3 output (build_sample.py transform does not change the words)
    else:
        data = (Path(a.tree) / u).read_bytes()
    text = data.decode("utf-8", "replace")
    f12 = G.fingerprint_findings(u, text, fps_after, key, n, limit=10**9)
    r9 = D.scan_text(u, text, grams_after, key9)
    long9 = r9["longest_run"] if r9 else 0
    if f12 or long9 >= D.FAIL_AT:
        remaining_units[u] = {"shingle_lines": len(f12), "longest_9gram_run": long9}
by_sub_before, by_sub_after = {}, {}
for f in gate["findings"]:
    s = cls.get((f["path"], str(f["line"]), f["check"]), "?")
    by_sub_before[s] = by_sub_before.get(s, 0) + 1
    if f["path"] in remaining_units:
        by_sub_after[s] = by_sub_after.get(s, 0) + 1

# (2) measurement of the public pass (random key, no Manual text)
t0 = time.time(); rk = os.urandom(32); nbytes = 0
syn = {os.urandom(12).hex() for _ in range(450000)}   # stand-in for the Manual 12-word set (247,717 kept of ~400k)
for c, rec, sha, p in inputs:
    b = p.read_bytes(); nbytes += len(b)
    t = b.decode("utf-8", "replace")
    s = G.shingle_fps(t, rk, 12); syn -= s
    w = D.words(t); s9 = {D.gram_key(rk, w, i) for i in range(len(w) - D.N + 1)}
dt = time.time() - t0
out = {"tsv_sha256": hashlib.sha256(Path(a.tsv).read_bytes()).hexdigest(), "public_inputs": len(inputs), "new_texts": len(new),
       "residue_12gram_fps_subtracted": len(sub12), "residue_12gram_fps_remaining": len(fps_after),
       "index_9grams_subtracted": len(sub9), "index_9grams_remaining": len(grams_after),
       "mkr2c_findings_before_by_subclass": by_sub_before, "mkr2c_findings_still_failing_by_subclass_upper_bound": by_sub_after,
       "mkr2c_units_still_failing": remaining_units,
       "measure_public_pass": {"bytes": nbytes, "seconds_one_pass_12_and_9": round(dt), "peak_working_set_mib_process": peak_mib()}}
Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1, sort_keys=True))
