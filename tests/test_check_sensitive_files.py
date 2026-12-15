"""tools/repo/check_sensitive_files.py: the index is refused for keys, credential files, tokens and literal passwords."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "repo" / "check_sensitive_files.py"
KEY = b"-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZWQyNTUxOQ\n"
CERT = b"-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n"


def repo(tmp_path, files, allow=None):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for rel, data in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    if allow is not None:
        (tmp_path / "tools" / "repo").mkdir(parents=True, exist_ok=True)
        (tmp_path / "tools" / "repo" / "sensitive_allow.json").write_text(json.dumps({"allow": allow}))
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A", "-f"], check=True)
    return tmp_path


def run(root, *extra):
    p = subprocess.run([sys.executable, "-I", str(TOOL), "--root", str(root), *extra], capture_output=True, text=True)
    return p.returncode, p.stdout


@pytest.mark.parametrize("rel,data", [
    ("k.txt", KEY), ("config/secrets/db.json", b"{}"), ("db.pw", b"x"), (".env", b"A=1"), ("site.pgdump", b"x"),
    ("n.md", b"token hf_" + b"a" * 34), ("ci.ps1", b'$d = "Host=h;Username=u;Password=s3cr3t-value"'),
    ("bad.pem", CERT + KEY), (".claude/settings.local.json", b"{}")])
def test_refused(tmp_path, rel, data):
    code, out = run(repo(tmp_path, {rel: data}))
    assert code == 1 and rel in out, out
    assert b"s3cr3t" not in out.encode() and "hf_aaaa" not in out      # matched text is never printed


def test_clean_and_lookalikes_pass(tmp_path):
    files = {"ca.pem": CERT, "ssh.py": b'_SK = b"-----BEGIN OPENSSH PRIVATE KEY-----"\n',
             "cli.py": b"open(args.input, password=args.password)", "doc.md": b"Password=<pw>; ;Password=$pw"}
    assert run(repo(tmp_path, files))[0] == 0


def test_allow_list_needs_exact_rule_and_reason(tmp_path):
    files = {"ci.yml": b"DB: Host=h;Username=u;Password=ci-only-pw"}
    ok = [{"path": "ci.yml", "rule": "connection-string password", "reason": "disposable CI container"}]
    assert run(repo(tmp_path, files, ok))[0] == 0
    other = tmp_path.parent / (tmp_path.name + "-b")
    other.mkdir()
    assert run(repo(other, files, [{"path": "ci.yml", "rule": "private key", "reason": "x"}]))[0] == 1
    third = tmp_path.parent / (tmp_path.name + "-c")
    third.mkdir()
    assert run(repo(third, files, [{"path": "ci.yml", "rule": "connection-string password", "reason": ""}]))[0] != 0


def test_staged_mode_checks_only_staged(tmp_path):
    r = repo(tmp_path, {"a.txt": b"fine"})
    subprocess.run(["git", "-C", str(r), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "x"], check=True)
    (r / "b.pw").write_bytes(b"x")
    assert run(r, "--staged")[0] == 0                     # not staged yet
    subprocess.run(["git", "-C", str(r), "add", "-f", "b.pw"], check=True)
    assert run(r, "--staged")[0] == 1


def test_repository_index_is_clean():
    code, out = run(ROOT)
    assert code == 0, out
