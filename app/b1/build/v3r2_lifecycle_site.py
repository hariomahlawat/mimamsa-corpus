"""R2-B7-PREP (owner decision B7, 2026-12-10): prepare a disposable two-generation SITE for the corpus-scale run of the
generation-switch lifecycle harness (app/b1/bench/local/v3r2_lifecycle.ps1 -Scale corpus -SiteSource <site>).

    <venv>/python -I app/b1/build/v3r2_lifecycle_site.py --build-a <FULL kbuild build dir> --build-b <FULL or DELTA build dir>
                                                        --site <new dir named v3r2_*> --work <dir> [--out <json>] [--dry-run]

Generation A = the release of --build-a (imported first, FULL), generation B = the release of --build-b (imported second;
a DELTA on A is applied against A's bundle). Both are ordinary development-signed imports into a NEW site, exactly as
the SYN fixture site holds its two releases; the site carries no activation state (the harness adds that to its own
copy). Each import runs in a child process at below-normal priority with the importer's work folder under --work.

Guards (fail closed, before anything is written): --site must be new and its folder name v3r2_* (lower case, digits,
underscore); no path may name mimamsa_b1; --site and --work must be outside the repository; each build needs
S8/bundle/RELEASE.json and S8/dev-trust/trust_list.json; a DELTA B must name A as its base; free disk on the site's drive
must stay above the floor (C: 5 GiB, other drives 10 GiB) after an estimated 2.5 x the two bundles.
Development keys and test data only; nothing is activated on any installation; no database is touched.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
NAME_RX = re.compile(r"^v3r2_[a-z0-9_]{1,50}$")
GIB = 1 << 30

CODE = r"""
import json, sys, time
sys.path[:0] = [sys.argv[1] + '/app/importer', sys.argv[1] + '/app/contract']
from pathlib import Path
from mimamsa_contract.restricted import load_register
from mimamsa_contract.trust import parse_trust_list
from mimamsa_importer import configure_site, import_release
bundle, trust, site, work, base = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]
if not Path(site, 'SITE_CONFIG.json').exists():
    configure_site(site, exclusion_channel='none')
t = time.perf_counter()
kw = dict(trust_list=parse_trust_list(json.loads(open(trust, encoding='utf-8').read())), mode='development',
          register=load_register(sys.argv[1] + '/config/restricted_material.json'), stage_only=False, work_dir=work)
if base:
    kw.update(base_bundle=base, delta_base='active')
r = import_release(bundle, site, **kw)
print(json.dumps({'release_id': r.release_id, 'activated': getattr(r, 'activated', None), 'refused': r.refused_reasons[:3],
                  'import_seconds': round(time.perf_counter() - t, 1)}))
"""


class Refused(SystemExit):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")   # SystemExit.code: the full refusal text (printed on exit)
        self.refusal = code


def _under(p: Path, d: Path) -> bool:
    try:
        p.resolve().relative_to(d.resolve())
        return True
    except ValueError:
        return False


def check_site(site: Path) -> Path:
    site = Path(site)
    if not site.is_absolute():
        raise Refused("BAD_ARGUMENT", "--site must be an absolute path")
    if "mimamsa_b1" in str(site).lower():
        raise Refused("TARGET_PROTECTED", "--site names a mimamsa_b1 installation")
    if not NAME_RX.match(site.name):
        raise Refused("TARGET_NOT_DISPOSABLE", "--site folder name must be v3r2_* (lower-case letters, digits, underscore)")
    if site.exists():
        raise Refused("TARGET_EXISTS", "--site must not exist (a new disposable site)")
    if _under(site, REPO) or _under(REPO, site):
        raise Refused("TARGET_NOT_DISPOSABLE", "--site must be outside the repository")
    return site


def check_work(work: Path) -> Path:
    work = Path(work)
    if not work.is_absolute():
        raise Refused("BAD_ARGUMENT", "--work must be an absolute path")
    if "mimamsa_b1" in str(work).lower():
        raise Refused("TARGET_PROTECTED", "--work names a mimamsa_b1 installation")
    if _under(work, REPO) or _under(REPO, work):
        raise Refused("TARGET_NOT_DISPOSABLE", "--work must be outside the repository")
    return work


def release_entry(build: Path) -> dict:
    bundle, trust = Path(build) / "S8" / "bundle", Path(build) / "S8" / "dev-trust" / "trust_list.json"
    if not (bundle / "RELEASE.json").is_file() or not trust.is_file():
        raise Refused("BAD_ARGUMENT", f"{build} is not a kbuild build dir (S8/bundle/RELEASE.json and S8/dev-trust/trust_list.json)")
    rel = json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))
    kr = bundle / "KNOWLEDGE_RELEASE.json"
    base = ((json.loads(kr.read_text(encoding="utf-8")).get("base") or {}).get("base_release_id")) if kr.is_file() else None
    return {"release_id": rel["release_id"], "bundle": bundle, "trust": trust, "delta_base_release_id": base}


def tree_bytes(p: Path) -> int:
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


def disk_check(site: Path, need: int) -> dict:
    anchor = Path(site.anchor)
    free = shutil.disk_usage(anchor).free
    floor = (5 if anchor.drive.upper().startswith("C") else 10) * GIB
    res = {"drive": anchor.drive or str(anchor), "free_gib": round(free / GIB, 1), "need_gib": round(need / GIB, 1), "floor_gib": floor // GIB}
    if free - need < floor:
        raise Refused("DISK_FLOOR", f"drive {res['drive']} has {res['free_gib']} GiB free; this needs about {res['need_gib']} GiB and the floor is {res['floor_gib']} GiB")
    return res


def plan(a: argparse.Namespace) -> dict:
    site, work = check_site(a.site), check_work(a.work)
    A, B = release_entry(a.build_a), release_entry(a.build_b)
    if A["release_id"] == B["release_id"]:
        raise Refused("BAD_ARGUMENT", "the two builds carry the same release")
    if A["delta_base_release_id"]:
        raise Refused("BAD_ARGUMENT", "--build-a must be a FULL release (it is a DELTA)")
    if B["delta_base_release_id"] and B["delta_base_release_id"] != A["release_id"]:
        raise Refused("BAD_ARGUMENT", f"--build-b is a DELTA on {B['delta_base_release_id']!r}, not on --build-a")
    need = int(2.5 * (tree_bytes(A["bundle"]) + tree_bytes(B["bundle"])))
    return {"site": site, "work": work, "A": A, "B": B, "disk": disk_check(site, need)}


def run_import(entry: dict, site: Path, work: Path, base: Path | None) -> dict:
    t = time.perf_counter()
    p = subprocess.run([sys.executable, "-I", "-c", CODE, str(REPO), str(entry["bundle"]), str(entry["trust"]), str(site), str(work),
                        str(base) if base else ""], capture_output=True, text=True,
                       creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    if p.returncode != 0:
        raise SystemExit("import failed:\n" + p.stderr[-2000:])
    res = json.loads(p.stdout.strip().splitlines()[-1])
    if res.get("refused"):
        raise SystemExit("import refused: " + "; ".join(res["refused"]))
    res["wall_seconds"] = round(time.perf_counter() - t, 1)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build-a", type=Path, required=True)
    ap.add_argument("--build-b", type=Path, required=True)
    ap.add_argument("--site", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--dry-run", action="store_true", help="run every guard and the disk estimate; write nothing")
    a = ap.parse_args(argv)
    p = plan(a)
    summary = {"record_kind": "v3r2_lifecycle_site", "level": "development-signed releases; disposable site; no installation",
               "generation_a": p["A"]["release_id"], "generation_b": p["B"]["release_id"],
               "b_is_delta_on_a": bool(p["B"]["delta_base_release_id"]), "disk": p["disk"]}
    if a.dry_run:
        print(json.dumps({**summary, "dry_run": True}, indent=1))
        return 0
    p["work"].mkdir(parents=True, exist_ok=True)
    summary["import_a"] = run_import(p["A"], p["site"], p["work"], None)
    summary["import_b"] = run_import(p["B"], p["site"], p["work"], p["A"]["bundle"] if p["B"]["delta_base_release_id"] else None)
    gens = sorted(d.name for d in (p["site"] / "generations").iterdir() if d.is_dir())
    summary["generations"] = gens
    summary["site_gib"] = round(tree_bytes(p["site"]) / GIB, 2)
    text = json.dumps(summary, indent=1, sort_keys=True)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    if len(gens) != 2:
        print(f"WARNING: the site holds {len(gens)} generations; pass MIMAMSA_V3R2_GEN_A/B (-GenA/-GenB) to the harness", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
