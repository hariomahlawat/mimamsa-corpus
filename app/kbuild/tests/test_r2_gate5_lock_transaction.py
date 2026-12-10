"""R2 gate-5, Codex finding C1 (whole-transaction build-root lock).

ONE build-root lock is held from before the start-of-run cleanup until after the atomic BUILD_RECORD.json replacement,
on every outcome (BUILT, REFUSED, CRASHED). Real processes and a file barrier: the holder child stops INSIDE the final
BUILD_RECORD.json write window (a test seam wraps cli.write_atomic in the child only) while a contender process runs.

* (a) a contender during the holder's final write window is refused BUILD_ROOT_LOCKED and leaves no evidence anywhere
  under the out-root (no BUILD_RECORD, no refusals/ file, no stage / partial directory, no dev key); the holder's
  record is then written intact, for BUILT, REFUSED and CRASHED holders;
* (b) a holder killed mid-run leaves a lock the next build re-acquires: stale_lock_recovered true, previous_holder =
  the killed process and run_id, recorded in the new BUILD_RECORD;
* (c) the prior BUILD_RECORD stays byte-identical, and attributable to its own run_id, after a refused contender and
  after a killed attempt.

Stages are stubs (each writes one file; S9 decides the outcome) so the tests exercise the real cli.run_build /
engine.run transaction quickly, with no corpus, gate or .NET helper. Spec: R2_GATE5_LOCK_AND_BINDING.md."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import KBUILD, load_spec

from mimamsa_kbuild import buildlock

CHILD = r'''
import json, os, sys, time
from pathlib import Path


def main():
    kbuild, out, mode, outcome, barrier = sys.argv[1:6]
    sys.path.insert(0, kbuild)
    import mimamsa_kbuild  # noqa: F401
    from mimamsa_kbuild import cli, stages
    from mimamsa_kbuild.errors import BuildRefused
    spec = json.loads((Path(kbuild) / "specs" / "cp1-fixture.spec.json").read_text(encoding="utf-8"))
    B = Path(barrier)

    def stub(sid):
        def run(ctx, work):
            (work / "out.txt").write_text(sid, encoding="utf-8")
            if mode == "hang" and sid == "S5":
                (B / "in_stage").write_text(str(os.getpid()), encoding="utf-8")
                while True:            # killed here by the test
                    time.sleep(0.05)
            if sid == "S9" and outcome == "REFUSED":   # refusal evidence is written inside the transaction
                stages.write_gate_refusal_evidence(ctx.build_root / stages.REFUSALS_DIR, ctx.spec, "S9", "SYNTHETIC",
                                                   "synthetic", {"findings": []})
                raise BuildRefused("SYNTHETIC_REFUSAL", "synthetic", "S9")
            if sid == "S9" and outcome == "CRASHED":
                raise RuntimeError("synthetic crash")
        return run
    for sid in list(stages.STAGES):
        stages.STAGES[sid] = stub(sid)
    stages.FRESH.clear()
    if mode == "holder":   # barrier INSIDE the final BUILD_RECORD.json replacement (test seam, this child only)
        real = cli.write_atomic

        def gated(path, data):
            if Path(path).name == "BUILD_RECORD.json":
                (B / "at_record").write_text(str(os.getpid()), encoding="utf-8")
                while not (B / "go").exists():
                    time.sleep(0.05)
            return real(path, data)
        cli.write_atomic = gated
    try:
        cli.run_build(spec, Path(out), apply_budget=False, from_stage={"holder": "S9", "hang": "S4"}.get(mode))
        res = {"outcome": "BUILT"}
    except BuildRefused as exc:
        res = {"outcome": "REFUSED", "code": exc.code}
    except RuntimeError:
        res = {"outcome": "CRASHED"}
    print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
'''

TIMEOUT = 120


@pytest.fixture()
def child(tmp_path) -> Path:
    p = tmp_path / "kbuild_lock_child.py"
    p.write_text(CHILD, encoding="utf-8")
    return p


def _root(out: Path) -> Path:
    return out / load_spec()["output_dir"]


def _run(child: Path, out: Path, mode: str, outcome: str, barrier: Path) -> dict:
    p = subprocess.run([sys.executable, "-B", str(child), str(KBUILD), str(out), mode, outcome, str(barrier)],
                       capture_output=True, text=True, timeout=TIMEOUT)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def _popen(child: Path, out: Path, mode: str, outcome: str, barrier: Path) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-B", str(child), str(KBUILD), str(out), mode, outcome, str(barrier)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def _wait_for(path: Path, proc: subprocess.Popen) -> str:
    end = time.monotonic() + TIMEOUT
    while not path.exists():
        if proc.poll() is not None:
            raise AssertionError("child exited early: " + proc.stderr.read()[-2000:])
        assert time.monotonic() < end, f"timed out waiting for {path.name}"
        time.sleep(0.05)
    time.sleep(0.05)
    return path.read_text(encoding="utf-8")


def _snapshot(out: Path) -> dict:
    """Every directory and every file (content hash) under the out-root."""
    snap = {}
    for p in sorted(out.rglob("*")):
        rel = p.relative_to(out).as_posix()
        snap[rel] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "<dir>"
    return snap


def _record(out: Path) -> tuple[bytes, dict]:
    raw = (_root(out) / "BUILD_RECORD.json").read_bytes()
    return raw, json.loads(raw)


def _lock_holder(out: Path) -> dict:
    raw = (_root(out) / buildlock.LOCK_NAME).read_bytes().split(b"\0", 1)[0].strip()
    return json.loads(raw.decode("utf-8"))


# ------------------------------------------------------------------ (a) + (c): contender during the final write window
@pytest.mark.parametrize("outcome", ["BUILT", "REFUSED", "CRASHED"])
def test_contender_in_the_final_record_window_is_refused_and_leaves_no_evidence(tmp_path, child, outcome):
    out = tmp_path / "out"
    out.mkdir()
    # a prior completed build: its record must stay attributable until the holder replaces it
    assert _run(child, out, "plain", "BUILT", tmp_path / "b0") == {"outcome": "BUILT"}
    prior_raw, prior = _record(out)
    prior_run = prior["build_lock"]["holder"]["run_id"]
    assert prior["build_lock"]["scope"] == "whole_transaction" and prior["outcome"] == "BUILT"

    barrier = tmp_path / "barrier"
    barrier.mkdir()
    holder = _popen(child, out, "holder", outcome, barrier)
    try:
        holder_pid = int(_wait_for(barrier / "at_record", holder))   # the holder is INSIDE the record write window
        before = _snapshot(out)
        assert _record(out)[0] == prior_raw                            # (c) the prior record, untouched so far
        if outcome == "REFUSED":                                       # refusal evidence already written, under the lock
            assert f"{load_spec()['output_dir']}/refusals/S9-MIML_GATE_REPORT.json" in before
        # the contender: the same run_build in another process
        assert _run(child, out, "contender", "BUILT", tmp_path / "b1") == {"outcome": "REFUSED", "code": "BUILD_ROOT_LOCKED"}
        # and the CLI entry point (dev key / accelerator are written only after the lock in main())
        cli = subprocess.run([sys.executable, "-B", "-m", "mimamsa_kbuild", "build", "--spec", str(KBUILD / "specs" / "cp1-fixture.spec.json"),
                              "--out-root", str(out)], capture_output=True, text=True, timeout=TIMEOUT, cwd=str(KBUILD))
        assert cli.returncode == 2 and json.loads(cli.stderr)["code"] == "BUILD_ROOT_LOCKED"
        assert _snapshot(out) == before                                # (a) no evidence anywhere under the out-root
        assert not (out / "dev-keys").exists() and not (out / "tools").exists()
        assert _record(out)[0] == prior_raw                            # (c) still the prior record, byte for byte
    finally:
        (barrier / "go").write_text("go", encoding="utf-8")
        stdout, stderr = holder.communicate(timeout=TIMEOUT)
    assert holder.returncode == 0, stderr[-2000:]
    res = json.loads(stdout.strip().splitlines()[-1])
    assert res["outcome"] == outcome
    _, rec = _record(out)                                              # the holder's record, intact
    assert rec["outcome"] == outcome
    assert rec["build_lock"]["holder"]["pid"] == holder_pid and rec["build_lock"]["holder"]["run_id"] != prior_run
    assert rec["build_lock"]["stale_lock_recovered"] is False
    if outcome == "REFUSED":
        assert rec["refusal"]["code"] == "SYNTHETIC_REFUSAL"
        assert (_root(out) / "refusals" / "S9-MIML_GATE_REPORT.json").is_file()
    if outcome == "CRASHED":
        assert rec["crash"] == {"type": "RuntimeError", "stage": "S9"}
    if outcome == "BUILT":
        assert rec["stages_ran_this_run"] == ["S9"]
    buildlock.BuildRootLock(_root(out)).acquire().release()            # released after the record was written


# ------------------------------------------------------------------ (b) + (c): killed attempt, recovery and attribution
def test_killed_holder_is_recovered_and_attributed(tmp_path, child):
    import psutil   # pinned in requirements.txt
    out = tmp_path / "out"
    out.mkdir()
    assert _run(child, out, "plain", "BUILT", tmp_path / "b0") == {"outcome": "BUILT"}
    prior_raw, prior = _record(out)
    barrier = tmp_path / "barrier"
    barrier.mkdir()
    victim = _popen(child, out, "hang", "BUILT", barrier)
    victim_pid = None
    try:
        victim_pid = int(_wait_for(barrier / "in_stage", victim))
        killed = _lock_holder(out)                                     # the live holder record of the attempt
        assert killed["pid"] == victim_pid
        # while it lives, a contender is refused and changes nothing
        before = _snapshot(out)
        assert _run(child, out, "contender", "BUILT", tmp_path / "b1") == {"outcome": "REFUSED", "code": "BUILD_ROOT_LOCKED"}
        assert _snapshot(out) == before
    finally:
        try:
            if victim_pid is not None:                                 # dies without releasing: the OS drops its lock
                p = psutil.Process(victim_pid)
                p.kill()
                p.wait(30)
        except psutil.NoSuchProcess:
            pass
        victim.kill()
        victim.communicate(timeout=30)
    # (c) the killed attempt wrote no record: the prior one is intact and attributable to its own run
    assert _record(out)[0] == prior_raw
    assert prior["build_lock"]["holder"]["run_id"] != killed["run_id"]
    assert (_root(out) / "S5.partial").is_dir()                       # the killed stage's leftovers
    assert _lock_holder(out) == killed                                 # the OS dropped the lock; the record stays
    # (b) the next build re-acquires, records the takeover, and cleans the leftovers under the lock
    assert _run(child, out, "plain", "BUILT", tmp_path / "b2") == {"outcome": "BUILT"}
    _, rec = _record(out)
    lock = rec["build_lock"]
    assert lock["stale_lock_recovered"] is True
    assert lock["previous_holder"]["pid"] == victim_pid and lock["previous_holder"]["run_id"] == killed["run_id"]
    assert lock["holder"]["run_id"] not in (killed["run_id"], prior["build_lock"]["holder"]["run_id"])
    assert not (_root(out) / "S5.partial").exists()
    # a cleanly finished build leaves no stale holder record behind
    again = buildlock.BuildRootLock(_root(out)).acquire()
    try:
        assert again.record() == {"file": buildlock.LOCK_NAME, "stale_lock_recovered": False}
    finally:
        again.release()


# ------------------------------------------------------------------ in-process: engine uses the transaction's lock
def test_engine_uses_the_held_transaction_lock(tmp_path, monkeypatch):
    """run_build hands its lock to engine.run (ctx.build_lock); the engine must not take a second one, and the lock is
    still held while BUILD_RECORD.json is written."""
    from mimamsa_kbuild import cli, stages
    for sid in list(stages.STAGES):
        monkeypatch.setitem(stages.STAGES, sid, lambda ctx, work, _s=sid: (work / "o.txt").write_text(_s, encoding="utf-8"))
    monkeypatch.setattr(stages, "FRESH", {})
    seen = {}
    real = cli.write_atomic

    def probe(path, data):
        if Path(path).name == "BUILD_RECORD.json":
            try:
                buildlock.BuildRootLock(Path(path).parent, "probe").acquire().release()
                seen["locked"] = False
            except Exception as exc:   # BuildRefused BUILD_ROOT_LOCKED expected
                seen["locked"] = getattr(exc, "code", None) == "BUILD_ROOT_LOCKED"
        return real(path, data)
    monkeypatch.setattr(cli, "write_atomic", probe)
    cli.run_build(load_spec(), tmp_path, apply_budget=False)
    assert seen == {"locked": True}
    rec = json.loads((_root(tmp_path) / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert rec["outcome"] == "BUILT" and rec["build_lock"]["holder"]["pid"] == os.getpid()
