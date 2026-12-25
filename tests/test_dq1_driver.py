"""The second-computer trial script. Its phases change a whole computer, so only the parts that do not are run here. The sheet is made up."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "release" / "dq1" / "Invoke-DQ1.ps1"
PS = shutil.which("powershell") or shutil.which("pwsh")
pytestmark = pytest.mark.skipif(sys.platform != "win32" or PS is None, reason="Windows PowerShell")


def ps(code):
    return subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", code], capture_output=True, text=True, timeout=120)


def test_the_script_is_well_formed_and_refuses_an_unconfirmed_computer(tmp_path):
    p = ps(f"$e=$null; [void][Management.Automation.Language.Parser]::ParseFile('{SCRIPT}',[ref]$null,[ref]$e); $e.Count")
    assert p.stdout.strip() == "0", p.stdout
    (tmp_path / "Setup.cmd").write_text("")
    p = ps(f"& '{SCRIPT}' -Bundle '{tmp_path}' -Evidence '{tmp_path / 'e'}'")
    assert "ConfirmIsolatedHost" in p.stderr and not (tmp_path / "e").exists()


def test_the_wrong_sheets_differ_in_one_line_only(tmp_path):
    sheet = tmp_path / "sheet.txt"
    sheet.write_text("MIMAMSA INSTALLATION SHEET 1\nsite = development\nbundle = aa\nexclusion.TRUST_LIST.json = bb\n")
    code = (f"$a=[Management.Automation.Language.Parser]::ParseFile('{SCRIPT}',[ref]$null,[ref]$null); "
            "$f=$a.Find({$args[0] -is [Management.Automation.Language.FunctionDefinitionAst] -and $args[0].Name -eq 'Changed-Sheet'},$true); "
            ". ([scriptblock]::Create($f.Extent.Text)); ")
    p = ps(code + f"$x = Changed-Sheet '{sheet}' 'exclusion.TRUST_LIST.json' 'cc'; Get-Content $x; Remove-Item $x")
    assert p.stdout.split("\n")[:4] == ["MIMAMSA INSTALLATION SHEET 1", "site = development", "bundle = aa", "exclusion.TRUST_LIST.json = cc"], p.stdout + p.stderr
    assert "no single line" in ps(code + f"Changed-Sheet '{sheet}' 'exclusion.TRUST_LISTxjson' 'cc'").stderr


def functions(*names):
    find = "$a.Find({$args[0] -is [Management.Automation.Language.FunctionDefinitionAst] -and $args[0].Name -eq '%s'},$true).Extent.Text"
    return (f"$a=[Management.Automation.Language.Parser]::ParseFile('{SCRIPT}',[ref]$null,[ref]$null); "
            + "".join(f". ([scriptblock]::Create({find % n})); " for n in names))


@pytest.mark.parametrize("sheets, k, other, expected", [
    ("$true", "NOT_RUN", "PASS", "NOT QUALIFIED"),      # an R1.1 package tried without its sheet
    ("$true", "PASS", "PASS", "QUALIFIED"),
    ("$true", "PASS", "EXPECTED_REFUSAL", "QUALIFIED"),
    ("$true", "PASS", "BLOCKED", "NOT QUALIFIED"),
    ("$false", "NOT_RUN", "PASS", "QUALIFIED"),         # RC-3 has no sheets
    ("$false", "NOT_RUN", "FAIL", "NOT QUALIFIED"),
])
def test_a_package_with_sheets_qualifies_only_with_phase_k(sheets, k, other, expected):
    p = ps(functions("Overall") + f"Overall @{{K=@{{state='{k}'}}; R=@{{state='{other}'}}}} @('K','R') {sheets}")
    assert p.stdout.strip() == expected, p.stdout + p.stderr


def test_the_package_says_whether_it_uses_sheets(tmp_path):
    now = SCRIPT.parents[1] / "offline_bundle" / "setup" / "Mimamsa-Setup.ps1"
    old = tmp_path / "old.ps1"
    old.write_text("param([string]$Step)")
    p = ps(functions("Reads-Sheets") + f"Reads-Sheets '{now}'; Reads-Sheets '{old}'")
    assert p.stdout.split() == ["True", "False"], p.stdout + p.stderr
