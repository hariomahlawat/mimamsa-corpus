"""The second-computer trial script. Its phases change a whole computer, so only the parts that do not are run here. The sheet is made up."""
import http.server
import json
import shutil
import subprocess
import sys
import threading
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


def test_only_the_exact_reason_counts_as_the_expected_refusal():
    says = functions("Says") + "Says %s 'SHEET_EXCLUSION: TRUST_LIST.json is not the file on the sheet'"
    # as a console shows it: broken inside a word, with the bar of the error view
    assert ps(says % "('SHEET_EXCLUSION: TRUST_LIST.js' + [char]10 + '     | on is not the file on' + [char]10 + 'the sheet. Nothing is imported.')").stdout.strip() == "True"
    assert ps(says % "'SHEET_EXCLUSION: TRUST_LIST.json is missing from the exclusion media'").stdout.strip() == "False"


class Product(http.server.BaseHTTPRequestHandler):
    seen, asks, finds = [], True, True

    def answer(self, body, cookie=False):
        type(self).seen.append((self.command, self.path.split("?")[0], self.headers.get("X-CSRF-Token"), self.headers.get("Cookie")))
        b = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        if cookie:
            self.send_header("Set-Cookie", "s=1; Path=/")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        login = self.path == "/api/login"
        self.answer({"csrf": "t", "capabilities": {"research_agent": True} if self.asks else {}} if login else {"evidence": []}, login)

    def do_GET(self):
        self.answer({"passages": [{"link": "/d/doc-1?p=7&a=x"}] if self.finds else []} if "search" in self.path else {"pages": [{"page": 7}]})

    def log_message(self, *a):
        pass


@pytest.mark.parametrize("asks, finds, said", [(True, True, "1 pages opened, 1 questions answered"), (False, True, "1 pages opened, this package answers no questions"),
                                               (True, False, "the search found nothing to open")])
def test_the_watched_minute_is_real_use(asks, finds, said):
    handler = type("P", (Product,), {"seen": [], "asks": asks, "finds": finds})
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        p = ps(functions("Use-Product") + f"$s = ConvertTo-SecureString 'made-up' -AsPlainText -Force; $j = Start-Job -ScriptBlock ${{function:Use-Product}} "
               f"-ArgumentList 'http://127.0.0.1:{srv.server_address[1]}','someone',$s,1; [void](Wait-Job $j); try {{ Receive-Job $j -ErrorAction Stop }} catch {{ $_.Exception.Message }}")
        srv.shutdown()
    assert said in p.stdout, p.stdout + p.stderr
    if finds:
        assert [x[:2] for x in handler.seen] == [("POST", "/api/login"), ("GET", "/api/search"), ("GET", "/api/documents/doc-1/text")] + ([("POST", "/api/research/ask")] if asks else [])
        assert all(x[3] == "s=1" for x in handler.seen[1:]) and (not asks or handler.seen[-1][2] == "t")
