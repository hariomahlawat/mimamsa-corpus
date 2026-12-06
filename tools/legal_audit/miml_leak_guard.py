#!/usr/bin/env python3
"""Manual-wording leak guard (roadmap C4 acceptance "no manual text in Git, logs or fixtures"; directive test M4).

Two independent checks, neither of which prints or stores manual wording:

1. **Structural check (always available, no private material needed).** Flags any scanned file that has
   the layout of a derived manual rendition from tools/legal_audit/mml_extract.py: many ``Lnnnnn| `` line
   locators, repeated ``=== PDF_PAGE n / file=MML…`` page markers, or a ``=== DOC_TEXT … file=MML…`` header.
   Also flags any file whose bytes hash to a manual original or derived rendition listed in the committed
   manifests (a copied original or derived file).

2. **Fingerprint check (needs the private store).** Word shingles (default 12 consecutive words, the same
   limit given to reviewers) of the manual's derived text are hashed with keyed BLAKE2b into a fingerprint
   file kept INSIDE the private store. Shingles that also occur in supplied public text (e.g. held statute
   records, which the manual reproduces) are subtracted, so quoting the Army Act is not a finding. Every
   scanned file is shingled the same way; a match is reported as ``path:line`` plus a 12-hex fingerprint id,
   never the words. A heading of 60 characters or fewer is shorter than a shingle and is not a finding.

Scanned set: every Git-tracked file in the repository, plus any extra directories (logs, diagnostics,
release folders, model-prompt captures) given with --extra.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_store  # noqa: E402

DEFAULT_N = 12
FP_FORMAT = "miml-fingerprints-1"
WORD_RE = re.compile(r"[a-z0-9]+")
DOC_LINE_RE = re.compile(r"^L\d{5}\| ", re.M)
PDF_PAGE_RE = re.compile(r"^=== PDF_PAGE \d+ / file=MML", re.M)
DOC_HDR_RE = re.compile(r"^=== DOC_TEXT \(no pages; locator = LINE n\) file=MML", re.M)
DOC_LINE_THRESHOLD = 20
PDF_PAGE_THRESHOLD = 2
MAX_SCAN_BYTES = 64 * 1024 * 1024


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    check: str
    detail: str  # never wording: a count, a hash prefix or a fingerprint id

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.check} {self.detail}"


# ---------------------------------------------------------------- shingling
def _tokens_with_lines(text: str) -> tuple[list[str], list[int]]:
    toks, lines = [], []
    for ln, line in enumerate(text.splitlines(), 1):
        for w in WORD_RE.findall(line.lower()):
            toks.append(w)
            lines.append(ln)
    return toks, lines


def _fp(key: bytes, words: list[str]) -> str:
    return hashlib.blake2b(" ".join(words).encode("utf-8"), digest_size=12, key=key).hexdigest()


def shingle_fps(text: str, key: bytes, n: int = DEFAULT_N) -> set[str]:
    toks, _ = _tokens_with_lines(text)
    return {_fp(key, toks[i:i + n]) for i in range(len(toks) - n + 1)}


def build_fingerprints(manual_texts: Iterable[str], public_texts: Iterable[str] = (), *, key: bytes,
                       n: int = DEFAULT_N) -> set[str]:
    fps: set[str] = set()
    for t in manual_texts:
        fps |= shingle_fps(t, key, n)
    for t in public_texts:
        fps -= shingle_fps(t, key, n)
    return fps


def save_fingerprints(path: Path, fps: set[str], *, key: bytes, n: int) -> None:
    if miml_store.git_root_of(path.parent) is not None:
        raise miml_store.StoreRefused("fingerprint file must stay outside every Git working tree")
    path.write_text(json.dumps({"format": FP_FORMAT, "n": n, "key_hex": key.hex(), "fingerprints": sorted(fps)}) + "\n",
                    encoding="utf-8")


def load_fingerprints(path: Path) -> tuple[set[str], bytes, int]:
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("format") != FP_FORMAT:
        raise ValueError("unknown fingerprint format")
    return set(d["fingerprints"]), bytes.fromhex(d["key_hex"]), int(d["n"])


# ---------------------------------------------------------------- scanning
def _read_text(p: Path) -> str | None:
    try:
        if p.stat().st_size > MAX_SCAN_BYTES:
            return None
        data = p.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def known_manual_hashes() -> set[str]:
    """sha256 of every manual original and derived rendition named in committed manifests."""
    hs = {r["sha256"] for r in miml_store.load_manifest().values()}
    dm = ROOT / miml_store.DERIVED_MANIFEST_REL
    if dm.exists():
        for f in json.loads(dm.read_text(encoding="utf-8"))["files"]:
            hs.add(f["original_sha256"])
            hs.add(f["derived_sha256"])
    return hs


def structural_findings(rel: str, text: str) -> list[Finding]:
    out = []
    n_doc = len(DOC_LINE_RE.findall(text))
    if n_doc >= DOC_LINE_THRESHOLD:
        first = text[:DOC_LINE_RE.search(text).start()].count("\n") + 1
        out.append(Finding(rel, first, "DERIVED_LAYOUT", f"{n_doc} DOC line locators"))
    n_pdf = len(PDF_PAGE_RE.findall(text))
    if n_pdf >= PDF_PAGE_THRESHOLD:
        first = text[:PDF_PAGE_RE.search(text).start()].count("\n") + 1
        out.append(Finding(rel, first, "DERIVED_LAYOUT", f"{n_pdf} PDF page markers"))
    m = DOC_HDR_RE.search(text)
    if m:
        out.append(Finding(rel, text[:m.start()].count("\n") + 1, "DERIVED_LAYOUT", "DOC_TEXT header"))
    return out


def fingerprint_findings(rel: str, text: str, fps: set[str], key: bytes, n: int, *, limit: int = 5) -> list[Finding]:
    toks, lines = _tokens_with_lines(text)
    out, last_line = [], -1
    for i in range(len(toks) - n + 1):
        f = _fp(key, toks[i:i + n])
        if f in fps and lines[i] != last_line:
            out.append(Finding(rel, lines[i], "MANUAL_SHINGLE", f"fp={f[:12]}"))
            last_line = lines[i]
            if len(out) >= limit:
                break
    return out


def tracked_files(repo: Path) -> list[Path]:
    res = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], check=True, capture_output=True)
    return [repo / p for p in res.stdout.decode("utf-8").split("\0") if p]


def scan(paths: Iterable[Path], *, base: Path, fps: set[str] | None = None, key: bytes = b"", n: int = DEFAULT_N,
         manual_hashes: set[str] | None = None) -> list[Finding]:
    manual_hashes = manual_hashes if manual_hashes is not None else known_manual_hashes()
    findings: list[Finding] = []
    for p in paths:
        if not p.is_file():
            continue
        try:
            rel = p.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            rel = p.name
        try:
            if p.stat().st_size > MAX_SCAN_BYTES:
                findings.append(Finding(rel, 1, "NOT_SCANNED_TOO_LARGE", f"{p.stat().st_size} bytes"))
                continue
            data = p.read_bytes()
        except OSError:
            continue
        if hashlib.sha256(data).hexdigest() in manual_hashes:
            findings.append(Finding(rel, 1, "MANUAL_FILE_COPY", "bytes match a manual original or derived rendition"))
            continue
        if b"\x00" in data[:8192]:
            continue  # binary; originals are caught by the hash check above
        text = data.decode("utf-8", errors="replace")
        findings += structural_findings(rel, text)
        if fps:
            findings += fingerprint_findings(rel, text, fps, key, n)
    return findings


def iter_dir(d: Path) -> Iterable[Path]:
    for dp, _, fns in os.walk(d):
        for fn in fns:
            yield Path(dp) / fn


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Manual-wording leak guard (prints locations and fingerprint ids only)")
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build fingerprints from the store's derived renditions (Admin, local only)")
    b.add_argument("--public", type=Path, action="append", default=[], help="directory of public text to subtract (e.g. held statute records)")
    b.add_argument("-n", type=int, default=DEFAULT_N)
    s = sub.add_parser("scan", help="scan tracked files (+ --extra dirs)")
    s.add_argument("--repo", type=Path, default=ROOT)
    s.add_argument("--extra", type=Path, action="append", default=[], help="extra directory: logs, diagnostics, release folders")
    s.add_argument("--structural-only", action="store_true", help="skip the fingerprint check (no store needed)")
    a = ap.parse_args(argv)

    if a.cmd == "build":
        store = miml_store.PrivateTextStore(a.root or os.environ[miml_store.STORE_ENV])
        key = os.urandom(32)
        texts = (store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD")
                 for rid, r in store.renditions().items() if r["derived_sha256"])
        public = (t for d in a.public for p in iter_dir(d) if (t := _read_text(p)))
        fps = build_fingerprints(texts, public, key=key, n=a.n)
        save_fingerprints(store.root / "fingerprints.json", fps, key=key, n=a.n)
        print(json.dumps({"fingerprints": len(fps), "n": a.n}))
        return 0

    fps, key, n = None, b"", DEFAULT_N
    if not a.structural_only:
        r = a.root or os.environ.get(miml_store.STORE_ENV)
        if not r:
            print(f"no store: pass --root, set {miml_store.STORE_ENV}, or use --structural-only", file=sys.stderr)
            return 2
        fps, key, n = load_fingerprints(Path(r) / "fingerprints.json")
    paths = tracked_files(a.repo) + [p for d in a.extra for p in iter_dir(d)]
    findings = scan(paths, base=a.repo, fps=fps, key=key, n=n)
    for f in findings:
        print(f)
    print(json.dumps({"scanned": len(paths), "findings": len(findings),
                      "checks": ["structural", "file_hash"] + ([] if a.structural_only else ["fingerprint"])}))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
