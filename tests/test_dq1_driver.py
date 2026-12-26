"""The second-computer trial script. Its phases change a whole computer, so only the parts that do not are run here. The sheet is made up."""
import hashlib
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
    p = ps(functions("Overall") + f"Overall @{{K=@{{state='{k}'}}; Q=@{{state='PASS'}}; R=@{{state='{other}'}}}} @('K','Q','R') {sheets}")
    assert p.stdout.strip() == expected, p.stdout + p.stderr


@pytest.mark.parametrize("sheets, q, y, expected", [
    ("$true", "PASS", None, "QUALIFIED"),
    ("$true", "NOT_RUN", None, "NOT QUALIFIED"),        # an R1.1 package tried without the recorded answers
    ("$true", "PASS", "PASS", "QUALIFIED"),
    ("$true", "PASS", "NOT_RUN", "NOT QUALIFIED"),
    ("$false", "NOT_RUN", None, "QUALIFIED"),           # RC-3 has none
])
def test_a_package_with_sheets_qualifies_only_with_the_same_answers(sheets, q, y, expected):
    after = f"; Y=@{{state='{y}'}}" if y else ""
    p = ps(functions("Overall") + f"Overall @{{K=@{{state='PASS'}}; Q=@{{state='{q}'}}{after}}} @('K','Q'{',' + chr(39) + 'Y' + chr(39) if y else ''}) {sheets}")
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
    seen, asks, finds, reply, library, questions = [], True, True, {"evidence": []}, "lib-1", []

    def answer(self, body, cookie=False):
        type(self).seen.append((self.command, self.path.split("?")[0], self.headers.get("X-CSRF-Token"), self.headers.get("Cookie")))
        b = body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")      # no charset: Windows PowerShell 5.1 would then read Latin-1
        self.send_header("X-Mimamsa-Generation", self.library)
        if cookie:
            self.send_header("Set-Cookie", "s=1; Path=/")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        type(self).questions = self.questions + [json.loads(self.rfile.read(int(self.headers["Content-Length"]))).get("question")]
        login = self.path == "/api/login"
        self.answer({"csrf": "t", "capabilities": {"research_agent": True} if self.asks else {}} if login else self.reply, login)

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


# ---- the same answers on both computers. The words are made up
def passage(text, page=3, opening=None, **more):
    return {"page_notices": ["Copied by hand; compare the page."], "page_restricted": None, **more, "doc_id": "doc-1", "copy_sha256": "ab" * 32, "page": page, "start": 5, "end": 25, "text": text, "opening": opening}


REPLY = {"question": "Was ist – “leave”?", "evidence": [passage("A “made-up” rule – ₹ 10\nशब्द", opening={"text": "7. Leave –"}), passage("", 4)], "further_provisions": [passage("One more.", 9)],
         "remedy_links": [{"doc_id": "doc-2", "page": 1, "number": "4"}], "also_close": [], "judgments_apart": ["E2"], "service_note": None, "code_change_note": "a note", "editions_note": ""}


def changed(**k):
    return {**json.loads(json.dumps(REPLY)), **k}


def sent(reply, id="r-1", ms=5, pack=True):
    """As the program sends it: compact, with what is new in each reply."""
    new = {"response_id": id, **reply, "timings_ms": {"plan": 0, "verify": ms}, **({"pack": {"reference": id, "sha256": id * 9}} if pack else {}), "last": None}
    return json.dumps(new, ensure_ascii=False, separators=(",", ":"))


@pytest.mark.parametrize("shell", [x for x in ("powershell", "pwsh") if shutil.which(x)])
@pytest.mark.parametrize("reply, library, said, lines", [
    (REPLY, "lib-1", "", 0),
    (changed(evidence=[passage("A 'made-up' rule – ₹ 10\nशब्द", opening={"text": "7. Leave –"}), passage("", 4)]), "lib-1", "1 of 1 answers differ: q1", 2),       # one character
    (changed(evidence=REPLY["evidence"][::-1]), "lib-1", "1 of 1 answers differ: q1", 3),                                                                       # another order
    (changed(evidence=REPLY["evidence"][:1]), "lib-1", "1 of 1 answers differ: q1", 6),                                                                         # one passage fewer: all later lines move
    (changed(code_change_note="another"), "lib-1", "1 of 1 answers differ: q1", 2),
    (changed(evidence=[{**REPLY["evidence"][0], "page_notices": []}, REPLY["evidence"][1]]), "lib-1", "1 of 1 answers differ: q1", 1),       # a lost notice: the places are the same
    (changed(evidence=[{**REPLY["evidence"][0], "page_restricted": True}, REPLY["evidence"][1]]), "lib-1", "1 of 1 answers differ: q1", 1),
    ("no pack", "lib-1", "1 of 1 answers differ: q1", 1),
    (REPLY, "lib-2", "answered by the library 'lib-2', recorded from 'lib-1'", 0),
])
def test_the_installed_product_must_show_the_same_places_and_words(tmp_path, shell, reply, library, said, lines):
    (tmp_path / "q.json").write_text(json.dumps({"q1": REPLY["question"]}), encoding="utf-8")
    (tmp_path / "q1.json").write_bytes(sent(REPLY).encode())
    program(tmp_path)
    subprocess.run([sys.executable, str(SCRIPT.with_name("record_answers.py")), "--questions", str(tmp_path / "q.json"), "--replies", str(tmp_path), "--library", "lib-1", "--count", "1", "--program", str(tmp_path), "--out", str(tmp_path / "answers.json")], check=True, capture_output=True)
    handler = type("P", (Product,), {"seen": [], "questions": [], "reply": sent(REPLY, "r-2", 9, pack=False) if reply == "no pack" else sent(reply, "r-2", 9), "library": library})
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        code = functions("Whole-Reply", "Shown-Places", "Compare-Answers") + (f"$s = ConvertTo-SecureString 'made-up' -AsPlainText -Force; Compare-Answers 'http://127.0.0.1:{srv.server_address[1]}' 'someone' $s "
                                                             f"'{tmp_path / 'answers.json'}' '{tmp_path / 'out.json'}' 1")
        p = subprocess.run([shutil.which(shell), "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", code], capture_output=True, text=True, timeout=120)
        srv.shutdown()
    assert p.stdout.strip() == said, p.stdout + p.stderr
    assert handler.questions[-1] == REPLY["question"]                       # it arrived as it was recorded
    out = json.loads((tmp_path / "out.json").read_text(encoding="utf-8-sig"))
    assert out["asked"] == 1 and len(out["answers"][0]["differences"]) == lines
    assert "made-up" not in (tmp_path / "out.json").read_text(encoding="utf-8-sig") + json.dumps(json.loads((tmp_path / "answers.json").read_text(encoding="utf-8"))["answers"][0]["places"])


def test_too_few_questions_do_not_count(tmp_path):
    rows = [{"id": f"q{i}", "question": f"question {i}", "places": []} for i in range(19)]
    f = tmp_path / "a.json"
    f.write_text(json.dumps({"format": "mimamsa-dq1-answers/1", "answers": rows + [{**rows[0], "id": "again"}]}), encoding="utf-8")
    p = ps(functions("Compare-Answers") + f"$s = ConvertTo-SecureString 'made-up' -AsPlainText -Force; Compare-Answers 'http://127.0.0.1:9' 'someone' $s '{f}' '{tmp_path / 'out.json'}'")
    assert "19 different questions; the trial needs 20" in p.stderr and not (tmp_path / "out.json").exists(), p.stdout + p.stderr
    (tmp_path / "q.json").write_text(json.dumps({"q1": "one"}), encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT.with_name("record_answers.py")), "--questions", str(tmp_path / "q.json"), "--replies", str(tmp_path), "--library", "x", "--program", str(tmp_path), "--out", str(tmp_path / "b.json")], capture_output=True, text=True)
    assert p.returncode and "1 questions, 20 asked for" in p.stderr


def program(folder, core=b"core", hybrid=b"hybrid"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Mimamsa.Web.dll").write_bytes(b"web")
    (folder / "Mimamsa.Core.dll").write_bytes(core)
    (folder / "Mimamsa.Hybrid.dll").write_bytes(hybrid)


def test_the_answers_belong_to_one_program(tmp_path):
    want = {"program": {"Mimamsa.Web.dll": hashlib.sha256(b"web").hexdigest(), "Mimamsa.Core.dll": hashlib.sha256(b"core").hexdigest(), "Mimamsa.Hybrid.dll": hashlib.sha256(b"hybrid").hexdigest()}}
    (tmp_path / "a.json").write_text(json.dumps(want), encoding="utf-8")
    (tmp_path / "old.json").write_text("{}", encoding="utf-8")
    program(tmp_path / "same" / "web")
    program(tmp_path / "other" / "web", b"another")
    program(tmp_path / "search" / "web", hybrid=b"another")
    (tmp_path / "none").mkdir()
    p = ps(functions("Other-Program") + "; ".join(f"'[' + (Other-Program '{tmp_path / f}' '{tmp_path / d}') + ']'" for f, d in (("a.json", "same"), ("a.json", "other"), ("a.json", "none"), ("old.json", "same"), ("a.json", "search"))))
    got = p.stdout.splitlines()
    assert got[0] == "[]" and got[1] == "[the answers were recorded with another program (Mimamsa.Core.dll)]" and "0 installed programs" in got[2] and "another program" in got[3] and "(Mimamsa.Hybrid.dll)" in got[4], p.stdout + p.stderr


@pytest.mark.parametrize("question, pack, said", [("another", True, "another question"), (REPLY["question"], False, "not comparable: response_id 1, timings_ms 1, pack 0")])
def test_the_recorder_refuses_a_wrong_reply(tmp_path, question, pack, said):
    (tmp_path / "q.json").write_text(json.dumps({"q1": question}), encoding="utf-8")
    (tmp_path / "q1.json").write_bytes(sent(REPLY, pack=pack).encode())
    program(tmp_path)
    p = subprocess.run([sys.executable, str(SCRIPT.with_name("record_answers.py")), "--questions", str(tmp_path / "q.json"), "--replies", str(tmp_path), "--library", "x", "--count", "1", "--program", str(tmp_path), "--out", str(tmp_path / "a.json")], capture_output=True, text=True)
    assert p.returncode and said in p.stderr and not (tmp_path / "a.json").exists()
