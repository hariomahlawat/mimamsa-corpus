"""C16 S4-02 parity check (test hook, MIMAMSA_IMPORTER_PARITY=1): every FULL import also runs the frozen S3-A reference
importer (`reference_s3a.py`, parsed records in memory) on a copy of the site, then compares

  - the ImportResult, field by field (refusal reasons, contract codes, verified items, quarantine, C16 report);
  - the resulting site trees, byte for byte (quarantine names carry a timestamp and are compared without it);
  - an exception raised by the reference must be raised by the streaming importer with the same type and message.

A crash or tamper hook a test installs is honoured by the streaming importer only (the reference's crash points are
no-ops), so when only the streaming importer raises, there is nothing to compare and the exception propagates.
A DELTA bundle has no reference behaviour (the S3-A importer cannot apply deltas) and is not compared.
"""
from __future__ import annotations

import dataclasses
import re
import shutil
import tempfile
from pathlib import Path


class ParityError(AssertionError):
    pass


_Q = re.compile(r"-\d{12,}$")


def _tree(root: Path) -> dict[str, bytes]:
    out = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        rel = "/".join(_Q.sub("-<t>", part) for part in rel.split("/"))
        out[rel] = p.read_bytes() if p.is_file() else b"<dir>"
    return out


def _result(r) -> dict:
    return dataclasses.asdict(r)


def checked(run_new, bundle, site, kw):
    from .importer import _declares_delta, _rmtree
    from . import reference_s3a
    site = Path(site)
    if _declares_delta(Path(bundle)):
        return run_new()
    scratch = Path(tempfile.mkdtemp(prefix="mimamsa-parity-"))
    try:
        ref_site = scratch / "site"
        if site.exists():
            shutil.copytree(site, ref_site)
        ref, ref_exc = None, None
        try:
            ref = reference_s3a.import_release(bundle, ref_site, **kw)
        except Exception as exc:   # noqa: BLE001 - compared below
            ref_exc = exc
        try:
            new = run_new()
        except Exception as exc:
            if ref_exc is not None and (type(exc).__name__, str(exc)) != (type(ref_exc).__name__, str(ref_exc)):
                raise ParityError(f"exception differs: reference {type(ref_exc).__name__}: {ref_exc}; streaming {type(exc).__name__}: {exc}") from exc
            raise
        if ref_exc is not None:
            raise ParityError(f"the reference raised {type(ref_exc).__name__}: {ref_exc}; the streaming importer did not")
        a, b = _result(ref), _result(new)
        if a != b:
            diff = sorted(k for k in a if a[k] != b.get(k))
            raise ParityError(f"ImportResult differs in {diff}: reference {[a[k] for k in diff]!r:.600} streaming {[b[k] for k in diff]!r:.600}")
        ta, tb = _tree(ref_site), _tree(site)
        # C16 round 3 (R3-05): the streaming importer creates the site root and its (empty) site-operation lock file
        # before importing into a new site; the frozen S3-A reference predates the lock protocol. That coordination
        # file alone is not compared, and only while it is empty (it never carries content).
        for t in (ta, tb):
            if t.get("SITE_OPERATION.lock") == b"":
                del t["SITE_OPERATION.lock"]
        if ta != tb:
            keys = sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k))
            raise ParityError(f"site trees differ: {keys[:10]}")
        return new
    finally:
        _rmtree(scratch)
