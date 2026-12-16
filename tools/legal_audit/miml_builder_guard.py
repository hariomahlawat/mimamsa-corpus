"""Hard refusal for builders whose outputs were corrected by the C4 MIML remediation (2026-12-09).

Before the correction, these builders wrote Manual of Military Law wording into tracked files. The files now carry Manual
locators instead (see legal_knowledge/audit_work/V3-C4/MIML_REMEDIATION_RECORD_2026-12-09.md). Re-running a builder would put
the wording back.

Behaviour:
- "--check" runs (rebuild in memory, compare, report file names only) are allowed: they write nothing.
- Any run that would write is REFUSED (exit 3), unless MIML_BUILDER_OVERRIDE_DECISION names an owner decision.
- With an override, the run proceeds, but on exit every declared output is scanned with the private 12-word Manual
  fingerprints (MIMAMSA_MIML_STORE). If the store is unavailable, or any output contains a fingerprint, every declared
  output is restored from HEAD and the process exits 3 (fail closed). Only paths and counts are printed, never wording.

The guard does not make any output authoritative, and it does not relax the pre-commit disclosure check.
"""
from __future__ import annotations

import atexit
import os
import subprocess
import sys
from pathlib import Path

RECORD = "legal_knowledge/audit_work/V3-C4/MIML_REMEDIATION_RECORD_2026-12-09.md"
OVERRIDE_ENV = "MIML_BUILDER_OVERRIDE_DECISION"
EXIT_REFUSED = 3


def _repo_root(start: Path) -> Path:
    for q in [start, *start.parents]:
        if (q / ".git").exists():
            return q
    raise RuntimeError("not inside a git working tree")


def _outputs(paths: list[Path]) -> list[Path]:
    out = []
    for p in paths:
        if p.is_dir():
            out += [x for x in sorted(p.iterdir()) if x.is_file()]  # top level only: a builder's own output folder
        elif p.exists():
            out.append(p)
    return out


def _restore(root: Path, paths: list[Path]) -> None:
    for p in _outputs(paths):
        rel = p.resolve().relative_to(root.resolve()).as_posix()
        r = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True)
        if r.returncode == 0:
            p.write_bytes(r.stdout)
        else:
            p.unlink()
        print(f"miml_builder_guard: restored {rel} from HEAD" if r.returncode == 0 else f"miml_builder_guard: removed {rel}",
              file=sys.stderr)


def _post_check(builder: str, root: Path, paths: list[Path]) -> None:
    """atexit hook. Python ignores an exception raised in an atexit callback and keeps the exit status (usually 0), so
    any error in the check (a missing module, an unverified index or key, an unreadable store) would leave unverified
    outputs in place. Every error therefore restores the outputs and exits EXIT_REFUSED (replacement r1: fail closed)."""
    try:
        _post_check_inner(builder, root, paths)
    except BaseException as exc:  # noqa: BLE001  fail closed on anything, including SystemExit from a helper
        print(f"miml_builder_guard: {builder}: output verification failed ({type(exc).__name__}: {exc}); "
              f"outputs restored (fail closed)", file=sys.stderr)
        try:
            _restore(root, paths)
        finally:
            os._exit(EXIT_REFUSED)


def _post_check_inner(builder: str, root: Path, paths: list[Path]) -> None:
    store = os.environ.get("MIMAMSA_MIML_STORE")
    fp = Path(store) / "fingerprints.json" if store else None
    if not fp or not fp.is_file():
        print(f"miml_builder_guard: {builder}: no private fingerprint store; cannot verify outputs (fail closed)", file=sys.stderr)
        _restore(root, paths)
        os._exit(EXIT_REFUSED)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import miml_leak_guard as G
    fps, key, n = G.load_fingerprints(fp)
    hits = {}
    for p in _outputs(paths):
        t = G._read_text(p)
        if t:
            k = len(G.fingerprint_findings(p.name, t, fps, key, n, limit=10 ** 9))
            if k:
                hits[p.name] = k
    if hits:
        print(f"miml_builder_guard: {builder}: Manual fingerprints in outputs {hits}; outputs restored (fail closed)", file=sys.stderr)
        _restore(root, paths)
        os._exit(EXIT_REFUSED)


def guard(builder_file: str, outputs: list[str | Path], argv: list[str] | None = None) -> None:
    """Call at the start of a builder's main(). `outputs` are the files or directories the builder writes."""
    args = sys.argv[1:] if argv is None else list(argv)
    if "--check" in args:
        return
    builder = Path(builder_file).name
    decision = os.environ.get(OVERRIDE_ENV, "").strip()
    if not decision:
        print(f"REFUSED: {builder} wrote Manual of Military Law wording into tracked files; those outputs were corrected "
              f"to locators ({RECORD}). Re-running it would reintroduce the wording. Use --check, or set {OVERRIDE_ENV} "
              f"to an owner decision reference (outputs are then fingerprint-verified and restored on any hit).",
              file=sys.stderr)
        raise SystemExit(EXIT_REFUSED)
    root = _repo_root(Path(builder_file).resolve().parent)
    paths = [Path(p) if Path(p).is_absolute() else root / p for p in outputs]
    print(f"miml_builder_guard: {builder} running under {OVERRIDE_ENV}={decision}; outputs will be fingerprint-verified",
          file=sys.stderr)
    atexit.register(_post_check, builder, root, paths)

