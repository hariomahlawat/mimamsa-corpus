"""V3A-13 (Codex, P3): a build child stopped by a configured memory limit is refused with the specific resource (the cap
value, the measured peaks, the stage and the evidence) instead of the generic BUILD_ACCEL_FAILED / BUILD_TOOL_FAILED.
The refusal is still a BuildRefused raised inside the stage, so the single-writer and partial-stage cleanup semantics
(only <sid>.partial is left; it is discarded on restart) are unchanged."""
from __future__ import annotations

import shutil
import sys
from types import SimpleNamespace

import pytest

from mimamsa_kbuild import resources, stages
from mimamsa_kbuild.errors import BuildRefused
from mimamsa_kbuild.resources import Budget, child_env, memory_limit_refusal

GIB = 1 << 30


def _budget(mem=GIB, job_applied=True):
    b = Budget(shared_host=True, workers=2, memory_bytes=mem, disk_bytes=1 << 40, cpu_priority="BELOW_NORMAL", io_priority="LOW")
    if job_applied:
        b.applied = {"platform": "windows", "job": {"assigned": True, "job_memory_limit_bytes": mem}}
    return b


def test_the_pilot_hard_stop_is_reported_as_the_gc_heap_limit_with_cap_measured_peak_and_stage():
    # the shape of the producer's 1 GiB pilot hard stop: KBuildAccel, exit 0xE0434352, stderr "Out of memory.", job peak
    # 0.885 GiB below the 1 GiB job limit (RUN_pilot-hardstop.json / pilot-hardstop.log)
    b = _budget()
    env = child_env(b, 2)
    r = memory_limit_refusal(b, "S6", "KBuildAccel", 3762504530, "Out of memory.\n", env, 611 << 20, int(0.885 * GIB))
    assert isinstance(r, BuildRefused) and r.code == "BUILD_MEMORY_LIMIT" and r.stage == "S6"
    d = r.details[0]
    assert d["resource"] == "memory" and d["limit"] == "dotnet_gc_heap_hard_limit" and d["child"] == "KBuildAccel"
    assert d["cap_bytes"] == GIB // 2 == d["caps"]["dotnet_gc_heap_hard_limit_bytes"]
    assert d["caps"]["job_memory_limit_bytes"] == GIB and d["caps"]["budget_memory_bytes"] == GIB
    assert d["measured"] == {"child_peak_committed_bytes": 611 << 20, "job_peak_committed_bytes": int(0.885 * GIB)}
    assert d["evidence"]["exit_code_hex"] == "0xE0434352" and d["evidence"]["stderr_marker"] == "out of memory"
    assert "512.0 MiB" in r.message and "S6" in r.message and "611.0 MiB" in r.message
    assert r.as_dict()["details"][0]["limit"] == "dotnet_gc_heap_hard_limit"


def test_a_job_peak_at_the_job_limit_names_the_job_limit():
    b = _budget()
    r = memory_limit_refusal(b, "S9", "KBuildVerify verify-accel", 1, "Unhandled exception.", child_env(b, 1), None, GIB - (4 << 20))
    assert r is not None and r.code == "BUILD_MEMORY_LIMIT" and r.stage == "S9"
    d = r.details[0]
    assert d["limit"] == "job_memory_limit" and d["cap_bytes"] == GIB
    assert d["measured"]["child_peak_committed_bytes"] is None          # not measured: null, never guessed
    assert "not measured" in r.message


def test_a_commit_refused_exit_status_names_the_job_limit():
    b = _budget()
    r = memory_limit_refusal(b, "S6", "KBuildAccel", 0xC0000017, "", child_env(b, 2), 900 << 20, 900 << 20)
    assert r is not None and r.details[0]["limit"] == "job_memory_limit" and r.details[0]["evidence"]["exit_status"] == "STATUS_NO_MEMORY"


def test_without_a_job_the_job_cap_is_null_not_invented():
    b = _budget(job_applied=False)
    r = memory_limit_refusal(b, "S6", "KBuildAccel", 3762504530, "Out of memory.", child_env(b, 2), None, None)
    assert r is not None and r.details[0]["caps"]["job_memory_limit_bytes"] is None and r.details[0]["limit"] == "dotnet_gc_heap_hard_limit"


@pytest.mark.parametrize("rc,stderr", [(1, "Unhandled exception. System.IO.FileNotFoundException: site.json"), (2, ""), (134, "assertion")])
def test_other_failures_keep_their_generic_code(rc, stderr):
    b = _budget()
    assert memory_limit_refusal(b, "S6", "KBuildAccel", rc, stderr, child_env(b, 2), 100 << 20, 200 << 20) is None


def test_a_non_memory_accel_failure_is_still_build_accel_failed(monkeypatch, tmp_path):
    class P:
        returncode, stderr = 1, "Unhandled exception. System.ArgumentException: --site is required"
    monkeypatch.setattr(stages, "run_child", lambda *a, **k: (P(), 50 << 20))
    tool = tmp_path / "KBuildAccel.dll"
    tool.write_bytes(b"")
    ctx = SimpleNamespace(accel_tool=tool, spec={"stages": [{"stage_id": "S6", "max_workers": 2}], "pinned_build_time": "2026-01-01T00:00:00Z"}, budget=_budget())
    with pytest.raises(BuildRefused) as e:
        stages._run_accel(ctx, tmp_path / "site", tmp_path / "tmp", "S6")
    assert e.value.code == "BUILD_ACCEL_FAILED" and e.value.stage == "S6"


@pytest.mark.skipif(shutil.which("dotnet") is None, reason=".NET SDK not available")
def test_a_real_kbuildaccel_heap_hard_stop_is_refused_with_the_resource(built, tmp_path, monkeypatch):
    """A REAL hard stop of the real child: KBuildAccel over the CP-1 build's S5 site with a GC heap hard limit (2 MiB) below
    what the runtime must reserve, so the child stops at the configured limit ("GC heap initialization failed with error
    0x8007000E"). The fixture is too small to exhaust a startable heap mid-run; the mid-run "Out of memory." form of the
    producer's pilot is the first test above."""
    tiny = 2 << 20

    def tight_env(budget, workers):
        env = child_env(budget, workers)
        env["DOTNET_GCHeapHardLimit"] = hex(tiny)
        return env
    monkeypatch.setattr(stages, "child_env", tight_env)
    ctx = SimpleNamespace(accel_tool=built["res"]["context"].accel_tool, spec=built["res"]["context"].spec, budget=_budget(job_applied=False))
    site = tmp_path / "site"
    shutil.copytree(built["root"] / "S5" / "site", site)
    with pytest.raises(BuildRefused) as e:
        stages._run_accel(ctx, site, tmp_path / "tmp", "S6")
    r = e.value
    assert r.code == "BUILD_MEMORY_LIMIT" and r.stage == "S6", r.message
    d = r.details[0]
    assert d["limit"] == "dotnet_gc_heap_hard_limit" and d["cap_bytes"] == tiny
    if sys.platform == "win32":
        assert d["measured"]["child_peak_committed_bytes"] and d["measured"]["child_peak_committed_bytes"] > 0
    assert d["evidence"]["stderr_marker"] is not None or d["evidence"]["exit_status"] is not None
    assert "2.0 MiB" in r.message


def test_run_child_reports_the_childs_own_peak_committed_memory():
    # the base interpreter itself (a venv's python.exe on Windows is a launcher that starts it as a further child)
    exe = getattr(sys, "_base_executable", None) or sys.executable
    p, peak = resources.run_child([exe, "-I", "-c", "b = bytearray(64 << 20); print(len(b))"], env=None, timeout=120)
    assert p.returncode == 0 and p.stdout.strip() == str(64 << 20)
    if sys.platform == "win32":
        assert peak is not None and peak >= 64 << 20
    else:
        assert peak is None

def test_the_central_b04_verifier_out_of_memory_is_refused_with_the_resource(monkeypatch, tmp_path):
    from mimamsa_kbuild import verify

    class P:
        returncode, stderr = 3762504530, "Out of memory.\n"
    monkeypatch.setattr(verify, "verify_tool_for", lambda t: tmp_path / "KBuildVerify.dll")
    monkeypatch.setattr(verify, "run_child", lambda *a, **k: (P(), 300 << 20))
    ctx = SimpleNamespace(accel_tool=tmp_path / "KBuildAccel.dll", build_root=tmp_path,
                          spec={"stages": [{"stage_id": "S9", "max_workers": 1}]}, budget=_budget())
    with pytest.raises(BuildRefused) as e:
        verify.central_b04(ctx, tmp_path / "site", tmp_path / "bundle", "S9")
    r = e.value
    assert r.code == "BUILD_MEMORY_LIMIT" and r.stage == "S9" and r.details[0]["child"] == "KBuildVerify verify-accel"
    assert r.details[0]["cap_bytes"] == GIB // 2 and r.details[0]["measured"]["child_peak_committed_bytes"] == 300 << 20
    assert not (tmp_path / ".tmp-S9-b04-text").exists()          # the verifier's scratch text store is still cleaned up


def test_a_non_memory_central_b04_failure_is_still_build_tool_failed(monkeypatch, tmp_path):
    from mimamsa_kbuild import verify

    class P:
        returncode, stderr = 1, "Unhandled exception. System.IO.FileNotFoundException"
    monkeypatch.setattr(verify, "verify_tool_for", lambda t: tmp_path / "KBuildVerify.dll")
    monkeypatch.setattr(verify, "run_child", lambda *a, **k: (P(), 40 << 20))
    ctx = SimpleNamespace(accel_tool=tmp_path / "KBuildAccel.dll", build_root=tmp_path,
                          spec={"stages": [{"stage_id": "S9", "max_workers": 1}]}, budget=_budget())
    with pytest.raises(BuildRefused) as e:
        verify.central_b04(ctx, tmp_path / "site", tmp_path / "bundle", "S9")
    assert e.value.code == "BUILD_TOOL_FAILED"
