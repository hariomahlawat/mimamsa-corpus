"""C16 MKR-1 measured preflight (OD-S4-01, owner direction 2026-12-05 §4.2 C4-C5).

    python -I app/b1/build/c16_mkr1_preflight.py --cache <dir> --build1 <dir> --build2 <dir> --out <PREFLIGHT.json>
        [--sample-seconds 20] [--window "<start>/<end>"]

Measures, does not change anything: free space on the volumes holding the fetch cache and the two reproducibility
build trees, host memory and CPUs, and the processes using CPU over a short sample. Checks the planned layout against
the dry-run estimates (DRY_RUN_POPULATION §4) plus the unchanged floors (10 GiB free on the cache volume, 5 GiB on a
build volume). Exit 0 = PASS, 2 = FAIL (the build must not start). Nothing is deleted or relocated.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

GiB = 1 << 30
MB = 1_000_000
# DRY_RUN_POPULATION §4 (ESTIMATE): fetch cache and one build tree, upper bounds
EST_CACHE = int(2136.9 * MB)
EST_TREE = int(11950.1 * MB)
CACHE_FLOOR = 10 * GiB
BUILD_FLOOR = int(os.environ.get("MIMAMSA_KBUILD_MIN_FREE_BYTES", 5 * GiB))
# a heavy competing process: sustained use above this share of one core during the sample
HEAVY_CORE_PCT = 50.0


def _volume(p: Path) -> str:
    p = p.resolve()
    return p.drive.upper() if p.drive else str(p.anchor)


def _existing_parent(p: Path) -> Path:
    p = p.resolve()
    while not p.exists():
        p = p.parent
    return p


def _sample_processes(seconds: int) -> list[dict]:
    if os.name != "nt":
        return []
    ps = (
        "$a=Get-Process|Select-Object Id,CPU;$t=Get-Date;Start-Sleep -Seconds %d;"
        "$b=Get-Process|Select-Object Id,Name,CPU,WorkingSet64;$el=((Get-Date)-$t).TotalSeconds;"
        "$b|%%{$p=$_;$o=$a|?{$_.Id -eq $p.Id};if($o -and $p.CPU){[pscustomobject]@{name=$p.Name;pid=$p.Id;"
        "core_pct=[math]::Round(100*($p.CPU-$o.CPU)/$el,1);ws_mb=[math]::Round($p.WorkingSet64/1MB)}}}|"
        "Sort-Object core_pct -Descending|Select-Object -First 12|ConvertTo-Json -Compress" % seconds
    )
    out = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                         timeout=seconds + 60)
    try:
        rows = json.loads(out.stdout or "[]")
    except json.JSONDecodeError:
        return [{"error": "process sample unreadable"}]
    return rows if isinstance(rows, list) else [rows]


def _memory() -> dict:
    if os.name != "nt":
        return {}
    ps = "$o=Get-CimInstance Win32_OperatingSystem;@{total=[int64]$o.TotalVisibleMemorySize*1024;free=[int64]$o.FreePhysicalMemory*1024}|ConvertTo-Json -Compress"
    out = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=60)
    try:
        m = json.loads(out.stdout)
        return {"total_bytes": m["total"], "free_bytes": m["free"]}
    except (json.JSONDecodeError, KeyError):
        return {"error": "memory unreadable"}


def preflight(cache: Path, build1: Path, build2: Path, sample_seconds: int, window: str | None) -> dict:
    places = {"cache": cache, "build1": build1, "build2": build2}
    need = {"cache": EST_CACHE, "build1": EST_TREE, "build2": EST_TREE}
    volumes: dict[str, dict] = {}
    for role, p in places.items():
        v = _volume(p)
        if v not in volumes:
            u = shutil.disk_usage(_existing_parent(p))
            volumes[v] = {"free_bytes": u.free, "total_bytes": u.total, "roles": [], "planned_bytes": 0}
        volumes[v]["roles"].append(role)
        volumes[v]["planned_bytes"] += need[role]
    checks = []
    for v, d in volumes.items():
        floor = CACHE_FLOOR if "cache" in d["roles"] else BUILD_FLOOR
        after = d["free_bytes"] - d["planned_bytes"]
        d.update(floor_bytes=floor, free_after_plan_bytes=after)
        checks.append({"check": f"disk {v} keeps its floor after the planned build trees", "ok": after >= floor,
                       "detail": f"free {d['free_bytes'] / GiB:.2f} GiB - planned {d['planned_bytes'] / GiB:.2f} GiB = "
                                 f"{after / GiB:.2f} GiB vs floor {floor / GiB:.0f} GiB"})
    for role, p in places.items():
        repo = Path(__file__).resolve().parents[3]
        inside = repo == p.resolve() or repo in p.resolve().parents
        checks.append({"check": f"{role} is outside the repository", "ok": not inside, "detail": str(p)})
    procs = _sample_processes(sample_seconds)
    me = {os.getpid(), os.getppid()}
    heavy = [r for r in procs if isinstance(r, dict) and r.get("core_pct", 0) >= HEAVY_CORE_PCT and r.get("pid") not in me]
    checks.append({"check": "no competing process above %.0f%% of a core during the sample" % HEAVY_CORE_PCT,
                   "ok": not heavy, "detail": heavy or "none"})
    mem = _memory()
    ok = all(c["ok"] for c in checks)
    return {
        "record_kind": "c16_mkr1_preflight", "level": "MEASURED (host state at this time; not a build result)",
        "measured_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "host": {"os": platform.platform(), "logical_cpus": os.cpu_count(), "memory": mem},
        "build_window": window, "places": {k: str(v) for k, v in places.items()}, "volumes": volumes,
        "estimates": {"cache_bytes": EST_CACHE, "build_tree_bytes": EST_TREE, "basis": "DRY_RUN_POPULATION.md section 4 (upper bounds)"},
        "process_sample_seconds": sample_seconds, "top_processes": procs, "checks": checks,
        "outcome": "PASS" if ok else "FAIL",
        "note": "Measures only. Nothing deleted, moved or relocated. A FAIL means the build must not start.",
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--build1", type=Path, required=True)
    ap.add_argument("--build2", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sample-seconds", type=int, default=20)
    ap.add_argument("--window")
    a = ap.parse_args(argv)
    res = preflight(a.cache, a.build1, a.build2, a.sample_seconds, a.window)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps({"outcome": res["outcome"], "checks": res["checks"]}, indent=1))
    return 0 if res["outcome"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
