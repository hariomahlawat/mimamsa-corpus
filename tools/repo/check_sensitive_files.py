"""Refuse sensitive material in the Git index (HK-2): private keys, credential files, tokens, literal passwords.

Usage: python -I tools/repo/check_sensitive_files.py [--root <repo>] [--staged]
  default  every tracked file (CI)
  --staged only files staged for the next commit (pre-commit hook)
Exit 0 clean, 1 findings (paths and the rule only; matched text is never printed).

The patterns mirror the offline bundle exclusion scan (tools/release/offline_bundle.py), so a file that could not ship
in a bundle cannot be committed either. Public certificates (.pem/.crt holding only CERTIFICATE blocks) are allowed.
"""
import argparse
import json
import os
import re
import subprocess
import sys

BAD_NAME = re.compile(
    r"(?i)(^|/)(secrets?|private[-_ ]?miml[-_ ]?store|mimamsa-protected-eval|protected[-_ ]?eval)/"
    r"|\.(pw|key|pfx|p12|env|kdbx|snk|pgdump|dump|bak|backup|mbk)$|(^|/)\.env(\.|$)|(^|/)id_(rsa|ed25519|ecdsa)"
    r"|private[-_]?key|(^|/)\.claude/settings\.local\.json$|(^|/)\.pgpass$|(^|/)\.netrc$|(^|/)credentials\.json$")
CERT_EXT = re.compile(r"(?i)\.(pem|crt|cer)$")
BAD_CONTENT = [
    ("private key", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----\r?\n(?:[A-Za-z-]+:[^\r\n]*\r?\n)*(?:\r?\n)?[A-Za-z0-9+/=]{40,}")),
    ("hugging face token", re.compile(rb"\bhf_[A-Za-z0-9]{30,}")),
    ("github token", re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("connection-string password", re.compile(rb"(?i);\s*(?:Password|Pwd)\s*=\s*[^$;\"'\s<{%]{6,}")),
]
SKIP_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".onnx", ".bin", ".dll", ".exe", ".zip", ".whl", ".woff", ".woff2",
            ".ttf", ".ico", ".sqlite", ".db", ".parquet", ".bcmap", ".pfb"}
MAX_SCAN = 32 << 20
ALLOW_FILE = "tools/repo/sensitive_allow.json"   # reviewed exceptions: {"path", "rule", "reason"}; exact path and rule


def listed(root, staged):
    cmd = ["git", "-C", root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"] if staged else ["git", "-C", root, "ls-files", "-z"]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def public_certificate(data):
    blocks = re.findall(rb"-----BEGIN ([A-Z0-9 ]+)-----", data)
    return bool(blocks) and all(b == b"CERTIFICATE" for b in blocks)


def load_allow(root):
    p = os.path.join(root, ALLOW_FILE)
    if not os.path.exists(p):
        return set()
    with open(p, encoding="utf-8") as f:
        entries = json.load(f)["allow"]
    for e in entries:
        if not e.get("reason"):
            raise SystemExit(f"{ALLOW_FILE}: every exception needs a reason ({e.get('path')})")
    return {(e["path"], e["rule"]) for e in entries}


def check(root, paths, allow=frozenset()):
    findings = []
    for rel in paths:
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        if CERT_EXT.search(rel):
            with open(p, "rb") as f:
                if not public_certificate(f.read(MAX_SCAN)):
                    findings.append((rel, "certificate file holding something other than public certificates"))
            continue
        if BAD_NAME.search(rel):
            findings.append((rel, "sensitive file name"))
            continue
        if os.path.splitext(rel)[1].lower() in SKIP_EXT or os.path.getsize(p) > MAX_SCAN:
            continue
        with open(p, "rb") as f:
            data = f.read()
        for name, rx in BAD_CONTENT:
            if rx.search(data) and (rel, name) not in allow:
                findings.append((rel, name))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--staged", action="store_true")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    paths = listed(root, a.staged)
    findings = check(root, paths, load_allow(root))
    for rel, rule in findings:
        print(f"REFUSED {rule}: {rel}")
    print(f"checked {len(paths)} files; {len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
