"""V3 Stream A (build memory): the central B04 verifier is bounded, may read text from the verified disk store, and the
build records committed memory. Every change must leave the build's outputs unchanged (test_two_builds_are_byte_identical
and the B04 tests still apply); here: the disk-store verifier gives the same evidence as the memory-store verifier."""
from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest

from mimamsa_kbuild import verify
from mimamsa_kbuild.resources import Budget, child_env, memory_snapshot


def _budget(mem=4 << 30):
    return Budget(shared_host=True, workers=2, memory_bytes=mem, disk_bytes=1 << 40, cpu_priority="BELOW_NORMAL", io_priority="LOW")


def test_central_verifier_runs_under_the_build_budget():
    spec = {"stages": [{"stage_id": "S9", "max_workers": 1}]}
    env, _ = verify.b04_child(SimpleNamespace(spec=spec, budget=_budget()), "S9")
    assert env["DOTNET_GCHeapHardLimit"] == hex(2 << 30)          # half the 4 GiB budget, as for KBuildAccel
    assert env["DOTNET_gcServer"] == "0" and env["DOTNET_PROCESSOR_COUNT"] == "1"
    assert env == {**env, **child_env(_budget(), 1)}


@pytest.mark.skipif(sys.platform != "win32", reason="committed-memory counters are read on Windows only")
def test_memory_snapshot_reports_committed_memory():
    m = memory_snapshot()
    assert m["process_peak_committed_bytes"] >= m["process_committed_bytes"] > 0


def test_build_record_carries_per_stage_committed_memory(built):
    timings = built["res"]["context"].record["stage_timings"]
    assert timings, "no stage ran"
    for sid, t in timings.items():
        assert set(t["memory"]) == {"job_peak_committed_bytes", "process_peak_committed_bytes", "process_committed_bytes"}, sid


def _evidence(tool, site, bundle, out, *extra):
    p = verify._run(tool, ["verify-accel", "--site", str(site), "--bundle", str(bundle), "--out", str(out), *extra])
    assert p.returncode == 0, p.stderr[-400:]
    ev = json.loads(out.read_text(encoding="utf-8"))
    for k in ("GRAPH", "LEXICAL_INDEX"):
        (ev.get(k) or {}).pop("timings_ms", None)
    return ev


def test_disk_text_store_gives_the_same_b04_evidence_as_memory(built, tmp_path):
    tool = verify.verify_tool_for(built["res"]["context"].accel_tool)
    if tool is None:
        pytest.skip("KBuildVerify not built")
    site, bundle = built["root"] / "S5" / "site", built["root"] / "S8" / "bundle"
    mem = _evidence(tool, site, bundle, tmp_path / "mem.json")
    disk = _evidence(tool, site, bundle, tmp_path / "disk.json", "--text-store", "disk", "--text-dir", str(tmp_path / "text"))
    assert mem["status"] == disk["status"] == "VERIFIED"
    assert disk == mem
    assert any((tmp_path / "text").rglob("text.sqlite")), "the verifier did not use the disk store"


def test_unknown_text_store_is_refused(built, tmp_path):
    tool = verify.verify_tool_for(built["res"]["context"].accel_tool)
    if tool is None:
        pytest.skip("KBuildVerify not built")
    p = verify._run(tool, ["verify-accel", "--site", str(built["root"] / "S5" / "site"), "--bundle", str(built["root"] / "S8" / "bundle"),
                           "--out", str(tmp_path / "x.json"), "--text-store", "elsewhere"])
    assert p.returncode != 0 and not (tmp_path / "x.json").exists()
