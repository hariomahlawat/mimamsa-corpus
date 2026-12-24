# R1.1 integration (5.5 + 5.6): Setup's application update, StartService and generation-change gate, with every
# system call stubbed (tests/fixtures/setup_paths_harness.ps1). Runs wherever Windows PowerShell or pwsh exists.
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HARNESS = REPO / "tests" / "fixtures" / "setup_paths_harness.ps1"
SETUP = REPO / "tools" / "release" / "offline_bundle" / "setup" / "Mimamsa-Setup.ps1"
PS = shutil.which("powershell") or shutil.which("pwsh")
# Setup is a Windows installer and the harness uses Windows fixture paths: Windows only (Codex review on #122)
pytestmark = pytest.mark.skipif(sys.platform != "win32" or PS is None, reason="Windows Setup harness; needs Windows PowerShell")


def case(name):
    p = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HARNESS), "-Script", str(SETUP), "-Case", name],
                       capture_output=True, text=True, timeout=120)
    out = [l for l in p.stdout.splitlines() if l.strip()]
    assert out and out[0].startswith(f"{name} => "), p.stdout + p.stderr
    return out


def test_application_update_creates_the_schema_then_switches_the_service_to_the_web_role():
    out = case("update")
    assert out[0].split(" => ")[1].split(" > ")[:6] == ["sheet", "stop", "installer", "replace:model", "ensure-schema", "grant-backup"]
    assert "Username=mimamsa_web" in out[1] and "Maximum Pool Size=12" in out[1]
    assert "Mimamsa__DbSchema=setup" in out[1] and "Mimamsa__Activation__AllowedSids=S-1-5-32-544" in out[1]
    assert out[0].index("ensure-schema") < out[0].index("env:") < out[0].index("> start")
    assert out[2].endswith("activation-pipe-maintenance-identity")


def test_a_failed_application_update_restores_the_previous_service_environment():
    steps = case("schema-fails")[0].split(" => ")[1].split(" > ")
    assert "env:Mimamsa__Db=OWNER-DSN" in steps and steps[-1].startswith("threw:application update failed and was revert")


def test_start_service_creates_the_schema_first():
    assert case("start")[0] == "start => ensure-schema > grant-backup > start"


@pytest.mark.parametrize("name,expected", [("gate-rc3", "GENERATION_CHANGE_UNAVAILABLE"), ("gate-r11", "allowed")])
def test_generation_change_gate(name, expected):
    assert case(name)[0] == f"{name} => {expected}"
