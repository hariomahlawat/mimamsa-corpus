"""R2 P1 resource probe: one public pass of both windows (builders' own shingle and 9-gram code) with 500k random
Manual stand-ins and a random key; no store access. argv: <repo> <TSV> NAME=DIR ... Prints seconds and peak working set."""
import ctypes, sys, os, time, csv, re
from ctypes import wintypes
from pathlib import Path
sys.path.insert(0, sys.argv[1] + "/tools/legal_audit")
import miml_leak_guard as G, miml_disclosure_check as D
class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
        "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = wintypes.HANDLE
ps = ctypes.WinDLL("psapi"); ps.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
def peak():
    c = PMC(); c.cb = ctypes.sizeof(PMC); ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb); return round(c.PeakWorkingSetSize / 2**20)
roots = dict(r.split("=", 1) for r in sys.argv[3:])
t = time.time(); rk = os.urandom(32)
manual12 = {os.urandom(12).hex() for _ in range(500000)}          # >= the Manual 12-gram set
manual9 = {int.from_bytes(os.urandom(8), "big"): ("r", 0) for _ in range(500000)}  # >= the Manual 9-gram dict
base = peak(); n = 0
for row in csv.DictReader(open(sys.argv[2], encoding="utf-8"), delimiter="\t"):
    m = re.match(r"^<([A-Z_]+)>/(.*)$", row["path"]); p = Path(roots[m.group(1)]) / m.group(2)
    tx = p.read_bytes().decode("utf-8", "replace"); n += 1
    manual12 -= G.shingle_fps(tx, rk, 12)
    w = D.words(tx)
    for i in range(len(w) - D.N + 1): manual9.pop(D.gram_key(rk, w, i), None)
print({"inputs": n, "seconds": round(time.time() - t), "peak_mib_after_manual_sets": base, "peak_mib_total": peak()})
