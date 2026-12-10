"""R2 pre-check diagnosis (2026-12-10): evidence persists on a gate refusal (RC3), a crash is recorded as CRASHED, and
the build-root lock stops a concurrent or nested build from deleting a live build's *.partial (RC1 hardening).

Synthetic store and synthetic canary words only (conftest ``miml_synthetic_store``); never Manual text, never the real
store. Spec: legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/R2_PRECHECK_DIAGNOSIS.md."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import os, sys
from pathlib import Path

import pytest
from conftest import KBUILD, copy_build, load_spec

from mimamsa_kbuild import buildlock, stages
from mimamsa_kbuild.cli import run_build
from mimamsa_kbuild.errors import BuildRefused


def _plant(monkeypatch, tmp_path, words) -> str:
    planted = tmp_path / "planted.txt"
    planted.write_text("[[page 1]]\n" + " ".join(words) + "\n", encoding="utf-8")
    sha = hashlib.sha256(planted.read_bytes()).hexdigest()
    real = stages._c16_derivative_texts
    monkeypatch.setattr(stages, "_c16_derivative_texts", lambda *a: {**real(*a), f"text/{sha}.txt": planted})
    return sha


def _stop_after_s4(monkeypatch, later: list) -> None:
    for sid in ("S5", "S6", "S7", "S8", "S9"):
        monkeypatch.setitem(stages.STAGES, sid, lambda ctx, work, _s=sid: later.append(_s))


def _codes(details) -> list:
    return [d.get("code") for d in details]


# ------------------------------------------------------------------ RC3: evidence on refusal
def test_s4_refusal_persists_the_full_gate_report(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch,
                                                  miml_synthetic_store):
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    words = miml_synthetic_store["words"][100:114]
    sha = _plant(monkeypatch, tmp_path, words)
    later = []
    _stop_after_s4(monkeypatch, later)
    with pytest.raises(BuildRefused) as e:
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, from_stage="S4")
    assert e.value.code == "BUILD_MIML_PRECHECK_FAILED" and later == []
    ev = root / stages.REFUSALS_DIR / "S4-MIML_GATE_REPORT.json"
    assert ev.is_file()
    raw = ev.read_text(encoding="utf-8")
    rec = json.loads(raw)
    assert (rec["record_kind"], rec["stage"], rec["code"]) == ("kbuild_miml_gate_refusal", "S4", "MIML_GATE_FAILED")
    assert rec["counts"]["findings_by_check"]["MANUAL_SHINGLE"] >= 1
    assert rec["counts"]["findings_by_class"]["text/"]["MANUAL_SHINGLE"] >= 1
    assert rec["counts"]["findings"] == len(rec["report"]["findings"])
    assert any(f["path"] == f"text/{sha}.txt" for f in rec["report"]["findings"])
    assert all("detail" not in f for f in rec["report"]["findings"])          # hash/fingerprint detail withheld
    assert not any(w in raw for w in words)                                    # never words
    codes = _codes(e.value.details)
    assert codes[:4] == ["MIML_GATE_FAILED", "MIML_GATE_REPORT", "MIML_COUNTS_BY_CHECK", "MIML_COUNTS_BY_CLASS"]
    assert "MANUAL_SHINGLE" in codes                                           # the 20 samples are kept
    by_class = json.loads(next(d["message"] for d in e.value.details if d["code"] == "MIML_COUNTS_BY_CLASS"))
    assert by_class["findings"]["text/"]["MANUAL_SHINGLE"] >= 1
    build_rec = json.loads((root / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert "MIML_GATE_REPORT" in _codes(build_rec["refusal"]["details"])
    # the next run's start-of-run cleanup does not remove the evidence
    monkeypatch.setitem(stages.STAGES, "S4", lambda ctx, work: stages._refuse("SYNTHETIC_STOP", "stop", "S4"))
    with pytest.raises(BuildRefused):
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, from_stage="S4")
    assert ev.read_text(encoding="utf-8") == raw


def _tree_with_canary(built, tmp_path, words) -> Path:
    tree = tmp_path / "tree"
    shutil.copytree(built["root"] / "S4" / "tree", tree)
    (tree / "text" / "planted.txt").write_text(" ".join(words) + "\n", encoding="utf-8")
    return tree


def test_s8_refusal_writes_evidence(built, tmp_path, miml_synthetic_store):
    tree = _tree_with_canary(built, tmp_path, miml_synthetic_store["words"][100:114])
    with pytest.raises(BuildRefused) as e:
        stages.miml_disclosure_gate(load_spec(), tree, "S8", evidence_dir=tmp_path / "refusals")
    assert e.value.code == "BUILD_MIML_GATE_FAILED"
    rec = json.loads((tmp_path / "refusals" / "S8-MIML_GATE_REPORT.json").read_text(encoding="utf-8"))
    assert rec["stage"] == "S8" and rec["counts"]["findings_by_class"]["text/"]["MANUAL_SHINGLE"] >= 1


def test_unwritable_evidence_still_refuses_and_says_so(built, tmp_path, miml_synthetic_store):
    tree = _tree_with_canary(built, tmp_path, miml_synthetic_store["words"][100:114])
    blocker = tmp_path / "refusals"
    blocker.write_text("a file where the directory should be", encoding="utf-8")
    with pytest.raises(BuildRefused) as e:
        stages.miml_disclosure_gate(load_spec(), tree, "S8", evidence_dir=blocker)
    assert e.value.code == "BUILD_MIML_GATE_FAILED"
    assert "MIML_GATE_REPORT_NOT_WRITTEN" in _codes(e.value.details)


def test_refusal_counts_by_class_and_check():
    rep = {"findings": [{"path": "originals/a.pdf#p3", "line": 1, "check": "MANUAL_SHINGLE", "detail": "x"},
                        {"path": "text/b.txt", "line": 2, "check": "MANUAL_SHINGLE", "detail": "x"},
                        {"path": "RELEASE.json", "line": 1, "check": "NOT_SCANNED_UNREADABLE", "detail": "x"},
                        {"path": "data/c.zip!m.txt", "line": 1, "check": "MANUAL_SHINGLE", "detail": "x"}],
           "pdf": {"failures": [{"unit": "originals/d.pdf", "reason": "TIMEOUT"}]}, "internal_error": None}
    c = stages.gate_refusal_counts(rep)
    assert c["findings_by_check"] == {"MANUAL_SHINGLE": 3, "NOT_SCANNED_UNREADABLE": 1}
    assert c["findings_by_class"] == {"RELEASE.json": {"NOT_SCANNED_UNREADABLE": 1}, "data/": {"MANUAL_SHINGLE": 1},
                                      "originals/": {"MANUAL_SHINGLE": 1}, "text/": {"MANUAL_SHINGLE": 1}}
    assert c["pdf_failures_by_class"] == {"originals/": {"TIMEOUT": 1}}

# ------------------------------------------------------------------ crash recorded as CRASHED
def test_unexpected_exception_is_recorded_as_crashed(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch):
    out = copy_build(built["out"], tmp_path / "out")

    def boom(ctx, work):
        raise UnicodeEncodeError("utf-8", "synthetic secret text", 0, 1, "surrogates not allowed")
    monkeypatch.setitem(stages.STAGES, "S4", boom)
    with pytest.raises(UnicodeEncodeError):
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, from_stage="S4")
    raw = (out / load_spec()["output_dir"] / "BUILD_RECORD.json").read_text(encoding="utf-8")
    rec = json.loads(raw)
    assert rec["outcome"] == "CRASHED" and rec["crash"] == {"type": "UnicodeEncodeError", "stage": "S4"}
    assert "synthetic secret text" not in raw and "refusal" not in rec
    assert rec["miml"]["precheck"] is None


# ------------------------------------------------------------------ build-root lock
def _try_build(out, mirror, dev_key, accel_tool):
    return run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False,
                     from_stage="S4")


def test_a_held_lock_refuses_and_deletes_nothing(built, tmp_path, mirror, dev_key, accel_tool):
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    live = root / "S5.partial"
    live.mkdir()
    (live / "in-flight.txt").write_text("a live stage", encoding="utf-8")
    record_before = (root / "BUILD_RECORD.json").read_bytes()
    lock = buildlock.BuildRootLock(root, "holder").acquire()
    try:
        with pytest.raises(BuildRefused) as e:
            _try_build(out, mirror, dev_key, accel_tool)
        assert e.value.code == "BUILD_ROOT_LOCKED"
        assert (live / "in-flight.txt").is_file()                      # the live *.partial survives
        assert (root / "BUILD_RECORD.json").read_bytes() == record_before  # the holder's record is not overwritten
    finally:
        lock.release()


def test_a_live_lock_is_never_stolen_whatever_its_record_says(tmp_path):
    lock = buildlock.BuildRootLock(tmp_path, "holder").acquire()
    try:
        # forge the holder record: a dead PID, an ancient time (a PID/age heuristic would call it stale)
        with open(tmp_path / buildlock.LOCK_NAME, "r+b") as fh:
            fh.write(json.dumps({"pid": 999999, "host": "elsewhere", "acquired_at": "2000-01-01T00:00:00+00:00"}).encode())
        with pytest.raises(BuildRefused) as e:
            buildlock.BuildRootLock(tmp_path, "intruder").acquire()
        assert e.value.code == "BUILD_ROOT_LOCKED"
    finally:
        lock.release()


_CHILD = """
import os, sys
sys.path.insert(0, sys.argv[1])
from mimamsa_kbuild import buildlock
held = buildlock.BuildRootLock(sys.argv[2], "child").acquire()   # keep the handle open (a dropped object closes it)
print("held", os.getpid(), flush=True)
sys.stdin.read()
"""


def test_lock_held_by_another_process_then_stale_after_it_dies(tmp_path):
    import psutil   # pinned in requirements.txt (the gate's resource guard)
    p = subprocess.Popen([sys.executable, "-B", "-c", _CHILD, str(KBUILD), str(tmp_path)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    child_pid = None
    try:
        tag, child_pid = p.stdout.readline().split()   # the interpreter's own PID (a venv launcher may sit in between)
        assert tag == "held"
        with pytest.raises(BuildRefused) as e:
            buildlock.BuildRootLock(tmp_path, "second").acquire()
        assert e.value.code == "BUILD_ROOT_LOCKED" and f"pid {child_pid} " in e.value.message
    finally:
        if child_pid is not None:                   # dies without releasing: the OS drops its lock
            holder = psutil.Process(int(child_pid))
            holder.kill()
            holder.wait(30)
        p.kill()
        p.wait(30)
    lock = buildlock.BuildRootLock(tmp_path, "after").acquire()
    try:
        rec = lock.record()
        assert rec["stale_lock_recovered"] is True and rec["previous_holder"]["pid"] == int(child_pid)   # recorded, not silent
    finally:
        lock.release()
    again = buildlock.BuildRootLock(tmp_path, "clean").acquire()     # a clean release leaves no stale record
    try:
        assert again.record() == {"file": buildlock.LOCK_NAME, "stale_lock_recovered": False}
    finally:
        again.release()


def test_build_records_the_lock_and_releases_it(built, tmp_path, mirror, dev_key, accel_tool, monkeypatch):
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    monkeypatch.setitem(stages.STAGES, "S4", lambda ctx, work: stages._refuse("SYNTHETIC_STOP", "stop", "S4"))
    with pytest.raises(BuildRefused):
        _try_build(out, mirror, dev_key, accel_tool)
    rec = json.loads((root / "BUILD_RECORD.json").read_text(encoding="utf-8"))
    assert rec["build_lock"]["file"] == buildlock.LOCK_NAME
    buildlock.BuildRootLock(root).acquire().release()                 # released after the run
