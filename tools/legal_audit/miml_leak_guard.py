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
release folders, model-prompt captures) given with --extra. ZIP/TAR/gzip members and SQLite text values are
scanned as ``container!member`` units; other binary units are counted as ``unscanned``, not treated as clean.

V3A-05: ``scan`` verifies the fingerprint file against its private manifest and the committed pin
(``miml_index_pin.verify``: hash, key commitment, source inventory, public set free of restricted and excluded
items, non-zero coverage, 12-word window) and exits 2 if it cannot. 0 = PASS (verified, no finding), 1 = findings,
2 = unverified, 3 = ``--structural-only`` diagnostic with no finding (not a pass).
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
import miml_index_pin  # noqa: E402
import miml_store  # noqa: E402
import miml_surfaces  # noqa: E402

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
    key = miml_index_pin.artifact_key(d)   # V3A-05: never an empty or short key
    if not d.get("fingerprints"):
        raise miml_index_pin.IndexUnverified("MIML_NO_COVERAGE", "fingerprint file holds zero manual fingerprints")
    return set(d["fingerprints"]), key, int(d["n"])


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


def scan_unit(rel: str, data: bytes, *, fps: set[str] | None, key: bytes, n: int, manual_hashes: set[str],
              unscanned: dict | None = None) -> list[Finding]:
    """All checks for one unit (a file, or an archive/database member named ``container!member``)."""
    if hashlib.sha256(data).hexdigest() in manual_hashes:
        return [Finding(rel, 1, "MANUAL_FILE_COPY", "bytes match a manual original or derived rendition")]
    if miml_surfaces.is_binary(data):
        if unscanned is not None:
            miml_surfaces.note_unscanned_binary(unscanned, rel, data)
        return []  # binary; originals are caught by the hash check above
    text = data.decode("utf-8", errors="replace")
    out = structural_findings(rel, text)
    if fps:
        out += fingerprint_findings(rel, text, fps, key, n)
    return out


def scan(paths: Iterable[Path], *, base: Path, fps: set[str] | None = None, key: bytes = b"", n: int = DEFAULT_N,
         manual_hashes: set[str] | None = None, unscanned: dict | None = None, counter: list | None = None) -> list[Finding]:
    """Scan files; ZIP/TAR/gzip members and SQLite text are scanned as ``container!member`` units (V3A-05)."""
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
            size = p.stat().st_size
            with p.open("rb") as fh:
                is_db = fh.read(16) == miml_surfaces.SQLITE_MAGIC
            if size > MAX_SCAN_BYTES and not is_db:
                findings.append(Finding(rel, 1, "NOT_SCANNED_TOO_LARGE", f"{size} bytes"))
                continue
            for name, data in miml_surfaces.expand_path(p, rel, unscanned):
                if counter is not None:
                    counter[0] += 1
                findings += scan_unit(name, data, fps=fps, key=key, n=n, manual_hashes=manual_hashes, unscanned=unscanned)
        except OSError:
            findings.append(Finding(rel, 1, "NOT_SCANNED_UNREADABLE", "file could not be read"))
    return findings


def iter_dir(d: Path) -> Iterable[Path]:
    for dp, _, fns in os.walk(d):
        for fn in fns:
            yield Path(dp) / fn


# ---------------------------------------------------------------- CLI
def build_and_attest(store: miml_store.PrivateTextStore, dirs: list[Path], *, manifest_tsv=None, roots=None,
                     register=None, key: bytes | None = None, n: int = DEFAULT_N) -> tuple[int, str, dict]:
    """Build the 12-word fingerprints, write them and their BUILT_BY_TOOL manifest (V3A-05)."""
    if n != DEFAULT_N:
        raise miml_index_pin.IndexUnverified("MIML_WINDOW_MISMATCH", f"the residue window is fixed at {DEFAULT_N} words")
    rids = [rid for rid, r in sorted(store.renditions().items()) if r["derived_sha256"]]
    if not rids:
        raise miml_index_pin.IndexUnverified("MIML_NO_COVERAGE", "the store holds no derived manual rendition")
    key = key or os.urandom(32)
    inputs, meta = miml_index_pin.public_inputs(dirs, manifest_tsv, roots, register)
    used = [(c, rec, sha, p) for c, rec, sha, p in inputs if _read_text(p) is not None]
    texts = {rid: store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD") for rid in rids}
    fps = build_fingerprints(texts.values(), (t for _, _, _, p in used if (t := _read_text(p))), key=key, n=n)
    per = {rid: len(shingle_fps(t, key, n) & fps) for rid, t in texts.items()}
    if not fps or min(per.values()) < 1:
        raise miml_index_pin.IndexUnverified("MIML_NO_COVERAGE", "a manual rendition contributes zero residue fingerprints")
    path = store.root / "fingerprints.json"
    save_fingerprints(path, fps, key=key, n=n)
    m = miml_index_pin.make_manifest("fingerprints", artifact_bytes=path.read_bytes(), key=key, n=n,
                                     inventory=miml_index_pin.source_inventory(store), entries=len(fps), per_rendition=per,
                                     attestation="BUILT_BY_TOOL", public_inventory=miml_index_pin.public_inventory_of(used),
                                     public_meta=meta)
    _, msha = miml_index_pin.write_manifest(store.root, m)
    return len(fps), msha, miml_index_pin.pin_entry(m, msha)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Manual-wording leak guard (prints locations and fingerprint ids only)")
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build fingerprints from the store's derived renditions (Admin, local only)")
    b.add_argument("--public", type=Path, action="append", default=[], help="directory of public text to subtract (e.g. held statute records)")
    b.add_argument("--public-manifest", type=Path, help="PUBLIC_COMPARISON_SET.tsv (class, path, sha256, ...)")
    b.add_argument("--public-root", action="append", default=[], help="NAME=DIR for a <NAME>/ prefix in --public-manifest")
    b.add_argument("-n", type=int, default=DEFAULT_N)
    s = sub.add_parser("scan", help="scan tracked files (+ --extra dirs)")
    s.add_argument("--repo", type=Path, default=ROOT)
    s.add_argument("--extra", type=Path, action="append", default=[], help="extra directory or file: logs, diagnostics, "
                   "release folders, archives, exports (archive and database members are scanned)")
    s.add_argument("--no-tracked", action="store_true", help="scan only --extra (e.g. a release tree)")
    s.add_argument("--pin", type=Path, help=f"index pin file (default: committed {miml_index_pin.PIN_REL})")
    s.add_argument("--structural-only", action="store_true",
                   help="skip the fingerprint check (no store needed). DIAGNOSTIC ONLY: never exits 0 (3 = clean, not a pass)")
    a = ap.parse_args(argv)

    if a.cmd == "build":
        try:
            count, msha, pin = build_and_attest(miml_store.PrivateTextStore(a.root or os.environ[miml_store.STORE_ENV]),
                                                a.public, manifest_tsv=a.public_manifest,
                                                roots={k.strip("<>"): Path(v) for k, _, v in (x.partition("=") for x in a.public_root)},
                                                n=a.n)
        except miml_index_pin.IndexUnverified as exc:
            print(json.dumps({"built": False, "code": exc.code, "message": exc.message}))
            return 2
        print(json.dumps({"fingerprints": count, "n": a.n, "pin_entry": {"fingerprints": pin}}, indent=1))
        return 0

    fps, key, n, rec = None, b"", DEFAULT_N, None
    if not a.structural_only:
        try:
            v = miml_index_pin.verify(a.root or os.environ.get(miml_store.STORE_ENV), "fingerprints", pin=a.pin)
        except miml_index_pin.IndexUnverified as exc:
            print(f"MIML leak guard UNVERIFIED ({exc.code}): {exc.message}. Nothing was proved; "
                  "use --structural-only for a diagnostic run", file=sys.stderr)
            print(json.dumps({"gate": "UNVERIFIED", "fingerprints": miml_index_pin.unverified_record("fingerprints", exc)}))
            return 2
        fps, key, n, rec = set(v["parsed"]["fingerprints"]), v["key"], int(v["parsed"]["n"]), v["record"]
    paths = ([] if a.no_tracked else tracked_files(a.repo))
    for d in a.extra:
        paths += [d] if d.is_file() else list(iter_dir(d))
    unscanned: dict = {}
    counter = [0]
    findings = scan(paths, base=a.repo, fps=fps, key=key, n=n, unscanned=unscanned, counter=counter)
    for f in findings:
        print(f)
    gate = "FAIL" if findings else ("DIAGNOSTIC_ONLY_NOT_A_PASS" if a.structural_only else "PASS")
    print(json.dumps({"gate": gate, "scanned": len(paths), "units_scanned": counter[0], "findings": len(findings),
                      "unscanned": unscanned,
                      "checks": ["structural", "file_hash"] + ([] if a.structural_only else ["fingerprint"]),
                      "fingerprints": rec and {k: rec[k] for k in ("manifest_sha256", "coverage_entries", "coverage_renditions",
                                                                   "attestation", "pin_source")}}))
    return 1 if findings else 3 if a.structural_only else 0


if __name__ == "__main__":
    raise SystemExit(main())
