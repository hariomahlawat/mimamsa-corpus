"""C16 MKR-1: run one full-corpus kbuild build under measurement (S4-03 / S4-04 evidence).

    <build venv>/python -I app/b1/build/c16_mkr1_run.py --name build1 --out-root <dir> --hf-cache <dir>
        --dev-key <file> --evidence <dir> [--from S<n>]

Runs `python -m mimamsa_kbuild build` (the pinned spec and fetch plan, unchanged) as a child process and samples, every
2 s, the resident memory of the WHOLE child process tree (Python plus .NET helpers) and the bytes on disk under the
build tree and the fetch cache. Writes <evidence>/RUN_<name>.json with the wall time, peaks, exit status, the build's
own outcome line, and a copy of BUILD_RECORD.json's stage timings. The build applies its own budget (job object,
below-normal priority, disk floors); this wrapper changes none of it. Restartable: re-running resumes from the build's
stage manifests (contract resume rule), and `--from` forces a stage, exactly as the kbuild CLI does.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

REPO = Path(__file__).resolve().parents[3]
KBUILD = REPO / "app" / "kbuild"
SPEC = KBUILD / "specs" / "real-full-f8a46dfa.spec.json"
PLAN = KBUILD / "specs" / "real-full-f8a46dfa.fetch.json"


def _du(p: Path) -> int:
    total = 0
    if not p.exists():
        return 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


class Sampler:
    def __init__(self, pid: int, paths: dict[str, Path], period: float = 2.0, disk_every: int = 15):
        self.proc = psutil.Process(pid)
        self.paths, self.period, self.disk_every = paths, period, disk_every
        self.peak_rss = 0
        self.peak_disk = {k: 0 for k in paths}
        self.samples = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                procs = [self.proc] + self.proc.children(recursive=True)
                rss = 0
                for x in procs:
                    try:
                        rss += x.memory_info().rss
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                self.peak_rss = max(self.peak_rss, rss)
            except psutil.NoSuchProcess:
                break
            if self.samples % self.disk_every == 0:
                for k, p in self.paths.items():
                    self.peak_disk[k] = max(self.peak_disk[k], _du(p))
            self.samples += 1
            self._stop.wait(self.period)

    def start(self):
        self._t.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._t.join(timeout=30)
        for k, p in self.paths.items():
            self.peak_disk[k] = max(self.peak_disk[k], _du(p))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--out-root", type=Path, required=True)
    ap.add_argument("--hf-cache", type=Path, required=True)
    ap.add_argument("--dev-key", type=Path, required=True)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--from", dest="from_stage")
    ap.add_argument("--spec", type=Path, default=SPEC, help="kbuild spec (default: the pinned MKR-1 spec)")
    ap.add_argument("--fetch-plan", type=Path, default=PLAN)
    ap.add_argument("--base-bundle", type=Path, help="DELTA: the signed FULL base release (its S8/bundle)")
    ap.add_argument("--product", type=Path, help="contract 2.2: folder with PRODUCT_INPUTS.json and the files it pins")
    a = ap.parse_args(argv)
    spec_path, plan_path = a.spec.resolve(), a.fetch_plan.resolve()
    for d in (a.out_root, a.hf_cache):
        if REPO == d.resolve() or REPO in d.resolve().parents:
            raise SystemExit("build outputs must be outside the repository")
    a.out_root.mkdir(parents=True, exist_ok=True)
    a.hf_cache.mkdir(parents=True, exist_ok=True)
    log = a.out_root / f"{a.name}.log"
    # -P: no implicit script/cwd directory on sys.path; the repository packages come only from the explicit PYTHONPATH
    cmd = [sys.executable, "-P", "-m", "mimamsa_kbuild", "build", "--spec", str(spec_path), "--fetch-plan", str(plan_path),
           "--out-root", str(a.out_root), "--hf-cache", str(a.hf_cache), "--dev-key", str(a.dev_key)]
    if a.from_stage:
        cmd += ["--from", a.from_stage]
    if a.base_bundle:
        cmd += ["--base-bundle", str(a.base_bundle)]
    if a.product:
        cmd += ["--product", str(a.product.resolve())]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(str(REPO / "app" / p) for p in ("kbuild", "contract", "importer")))
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    started = dt.datetime.now(dt.timezone.utc)
    t0 = time.perf_counter()
    with open(log, "ab") as lf:
        lf.write(f"\n=== {a.name} start {started.isoformat()} commit {commit}\n".encode())
        lf.flush()
        p = subprocess.Popen(cmd, cwd=str(KBUILD), env=env, stdout=subprocess.PIPE, stderr=lf)
        s = Sampler(p.pid, {"build_tree": a.out_root, "hf_cache": a.hf_cache}).start()
        out, _ = p.communicate()
        s.stop()
        lf.write(out or b"")
    seconds = round(time.perf_counter() - t0, 1)
    try:
        outcome = json.loads(out.decode("utf-8")) if out else None
    except json.JSONDecodeError:
        outcome = {"unparsed_stdout_tail": out.decode("utf-8", "replace")[-2000:]}
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    rec_path = a.out_root / spec["output_dir"] / "BUILD_RECORD.json"
    rec = json.loads(rec_path.read_text(encoding="utf-8")) if rec_path.is_file() else None
    res = {
        "record_kind": "c16_mkr1_build_run", "level": "FULL-CORPUS (development build; not acceptance)",
        "name": a.name, "git_commit": commit, "python": sys.version.split()[0], "spec": str(spec_path.relative_to(REPO)), "base_bundle": str(a.base_bundle) if a.base_bundle else None,
        "started_at": started.isoformat(timespec="seconds"),
        "ended_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "wall_seconds": seconds, "exit_code": p.returncode,
        "outcome": outcome,
        "peak_process_tree_rss_bytes": s.peak_rss, "peak_disk_bytes": s.peak_disk,
        "from_stage": a.from_stage,
        "build_record": None if rec is None else {k: rec.get(k) for k in (
            "stages_ran", "stages_reused", "stage_timings", "chain_valid", "final_stage_manifest_sha256", "budget",
            "resources_observed")},
        "places": {"out_root": str(a.out_root), "hf_cache": str(a.hf_cache), "log": str(log)},
    }
    a.evidence.mkdir(parents=True, exist_ok=True)
    (a.evidence / f"RUN_{a.name}.json").write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("name", "exit_code", "wall_seconds", "peak_process_tree_rss_bytes", "peak_disk_bytes")}))
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
