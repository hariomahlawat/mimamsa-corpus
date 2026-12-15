"""C16 MKR-1: build a fresh isolated SERVING site from the signed release and measure it (S4-04 evidence).

    <build venv>/python -I app/b1/build/c16_mkr1_site.py --build <kbuild build dir> --site <new dir> --work <dir> --out <json>

1. Streaming FULL import (activates the generation) in a child process at below-normal priority: wall time, the
   child's peak working set (OS) and the sampled peak RSS of its process tree (scale_bench.TreeSampler, 0.2 s).
   The importer's record store goes under --work (not %TEMP%).
2. Full marker revalidation cost: re-hash of every bound file of the generation, twice (scale_bench.rehash).
Development keys and test data only; the site is new and isolated (refuses an existing directory).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "app" / "kbuild" / "bench"))
import scale_bench as sb  # noqa: E402

CODE = r"""
import json, sys, time
sys.path[:0] = [sys.argv[1] + '/app/importer', sys.argv[1] + '/app/contract']
import psutil
from mimamsa_contract.restricted import load_register
from mimamsa_contract.trust import parse_trust_list
from mimamsa_importer import configure_site, import_release
configure_site(sys.argv[4], exclusion_channel='none')
t = time.perf_counter()
r = import_release(sys.argv[2], sys.argv[4], trust_list=parse_trust_list(json.loads(open(sys.argv[3], encoding='utf-8').read())),
                   mode='development', register=load_register(sys.argv[1] + '/config/restricted_material.json'),
                   stage_only=False, work_dir=sys.argv[5])
m = psutil.Process().memory_info()
print(json.dumps({'staged': r.staged, 'activated': getattr(r, 'activated', None), 'refused': r.refused_reasons[:3],
                  'verified': {k: len(v) for k, v in r.verified.items()},
                  'import_seconds': round(time.perf_counter() - t, 1), 'peak_working_set_bytes': m.peak_wset}))
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", type=Path, required=True)
    ap.add_argument("--site", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.site.exists():
        raise SystemExit("--site must not exist (a new isolated site)")
    a.work.mkdir(parents=True, exist_ok=True)
    bundle, trust = a.build / "S8" / "bundle", a.build / "S8" / "dev-trust" / "trust_list.json"
    t = time.perf_counter()
    p = subprocess.Popen([sys.executable, "-I", "-c", CODE, str(REPO), str(bundle), str(trust), str(a.site), str(a.work)],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    with sb.TreeSampler(p.pid) as s:
        out, err = p.communicate()
    if p.returncode != 0:
        raise SystemExit("import failed:\n" + err[-2000:])
    imp = json.loads(out.strip().splitlines()[-1])
    imp["sampled_peak_rss_bytes"] = s.peak
    imp["wall_seconds"] = round(time.perf_counter() - t, 1)
    active = (a.site / "ACTIVE").read_text(encoding="utf-8").strip()
    gdir = a.site / "generations" / active
    res = {"record_kind": "c16_mkr1_serving_site", "level": "FULL-CORPUS (development build; isolated site)",
           "release_id": json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))["release_id"],
           "active_generation": active, "streaming_full_import": imp, "full_marker_revalidation": sb.rehash(gdir),
           "host_logical_cpus": os.cpu_count(), "priority": "BELOW_NORMAL (child)"}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
