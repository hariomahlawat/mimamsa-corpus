"""Producer-generation receipts transport (S1): read contract 2.1 receipts from a deterministic tar archive.

Hugging Face allows at most 10,000 files per folder; contract 2.1 requires a flat <generation>/registers/receipts/
folder. A generation with more receipts than one HF folder allows is transported as one uncompressed POSIX ustar
archive plus a receipt list (sha256 TAB bytes TAB canonical HF path, one line per receipt, sorted, LF-terminated).
This is a transport and storage adaptation only: the receipts S1 hands to later stages are the same canonical
generation-relative paths and the same bytes, and contract 2.1, the generation identity, receipt contents, hashes,
inventories and admission semantics are unchanged.

The transport pin lives in the fetch plan (`producer_generation_transport`, pinned by the spec through the fetch plan's
config_sha256), because the spec schema is closed. Everything here fails closed (BUILD_RECEIPTS_TRANSPORT): archive or
list hash mismatch; non-regular, non-normalised, PAX/GNU, unsafe, non-canonical, duplicate, unsorted or truncated
members; content not hashing to its name; missing, extra or conflicting receipts; a count differing from the pin; and
any loose receipt listed at the pinned revision that is not in the archive or whose git object differs from the
archived bytes (the loose files are a redundant partial transport copy, never a second receipt population).
"""
from __future__ import annotations

import hashlib
import io
import re
import tarfile

from .errors import BuildRefused

RECEIPT_NAME = re.compile(r"registers/receipts/([0-9a-f]{64})\.json")
SHA_HEX = re.compile(r"[0-9a-f]{64}")
NORMALISED = (0o644, 0, 0, "", "", 0)
CODE = "BUILD_RECEIPTS_TRANSPORT"


def _refuse(msg: str, details=None):
    raise BuildRefused(CODE, msg, "S1", details)


def transport_issues(entries, spec: dict) -> list[str]:
    """Plan-level checks of `producer_generation_transport` against the spec's producer-generation pins."""
    if entries is None:
        return []
    if not isinstance(entries, list):
        return ["producer_generation_transport must be a list"]
    out = []
    pins = {g["corpus_generation_id"]: g for g in spec["inputs"]["producer_generations"]}
    seen = set()
    for t in entries:
        if not isinstance(t, dict):
            out.append("a producer_generation_transport entry must be an object")
            continue
        gid = t.get("corpus_generation_id")
        g = pins.get(gid)
        if g is None:
            out.append(f"receipts transport for {gid!r} names no pinned producer generation")
            continue
        if gid in seen:
            out.append(f"receipts transport for {gid} is pinned twice")
        seen.add(gid)
        if (t.get("hf_repo"), t.get("hf_revision")) != (g["hf_repo"], g["hf_revision"]):
            out.append(f"receipts transport for {gid} is not at the generation's pinned repo@revision")
        for k in ("archive_sha256", "receipt_list_sha256"):
            if not (isinstance(t.get(k), str) and SHA_HEX.fullmatch(t[k])):
                out.append(f"receipts transport for {gid}: {k} must be a lower-case sha256")
        for k in ("archive_path", "receipt_list_path"):
            p = t.get(k)
            if not isinstance(p, str) or not p or p.startswith("/") or ".." in p.split("/") or "\\" in p:
                out.append(f"receipts transport for {gid}: {k} must be a relative repository path")
        if not (isinstance(t.get("receipt_count"), int) and t["receipt_count"] > 0):
            out.append(f"receipts transport for {gid}: receipt_count must be a positive integer")
    return out


def parse_receipt_list(data: bytes, base: str) -> dict[str, tuple[str, int]]:
    """Receipt list -> {generation-relative name: (sha256, bytes)}. Strict: LF lines, sorted, unique, canonical paths."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        _refuse("receipt list is not UTF-8")
    if not text.endswith("\n") or "\r" in text:
        _refuse("receipt list must be LF-terminated lines")
    out: dict[str, tuple[str, int]] = {}
    prev = None
    for line in text[:-1].split("\n"):
        parts = line.split("\t")
        if len(parts) != 3 or not SHA_HEX.fullmatch(parts[0]) or not parts[1].isdigit() or not parts[2].startswith(base):
            _refuse("receipt list line is malformed or outside the generation directory")
        name = parts[2][len(base):]
        m = RECEIPT_NAME.fullmatch(name)
        if not m or m.group(1) != parts[0]:
            _refuse("receipt list names a non-canonical receipt path")
        if prev is not None and name <= prev:
            _refuse("receipt list is not sorted and unique")
        prev = name
        out[name] = (parts[0], int(parts[1]))
    return out


def read_archive(archive: bytes, expected: dict[str, tuple[str, int]], archive_sha256: str) -> dict[str, bytes]:
    """Fail-closed archive reader. Returns {generation-relative receipt name: bytes}, exactly the listed receipts."""
    if hashlib.sha256(archive).hexdigest() != archive_sha256:
        _refuse("receipts archive does not hash to its pin")
    out: dict[str, bytes] = {}
    prev = None
    try:
        tf = tarfile.open(fileobj=io.BytesIO(archive), mode="r:")
    except tarfile.TarError:
        _refuse("receipts archive is not a readable uncompressed tar")
    with tf:
        try:
            for ti in tf:
                name = ti.name
                if ti.type != tarfile.REGTYPE or ti.pax_headers:
                    _refuse("receipts archive holds a non-regular or extended-header member")
                m = RECEIPT_NAME.fullmatch(name)
                if not m:
                    _refuse("receipts archive holds an unsafe or non-canonical member name")
                if (ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime) != NORMALISED:
                    _refuse("receipts archive member metadata is not normalised", [{"name": name}])
                if name in out or (prev is not None and name <= prev):
                    _refuse("receipts archive members are duplicated or out of order", [{"name": name}])
                prev = name
                fh = tf.extractfile(ti)
                data = fh.read() if fh is not None else b""
                if len(data) != ti.size:
                    _refuse("receipts archive member is truncated", [{"name": name}])
                got = hashlib.sha256(data).hexdigest()
                if got != m.group(1):
                    _refuse("receipts archive member does not hash to its name", [{"name": name}])
                want = expected.get(name)
                if want is None:
                    _refuse("receipts archive holds a receipt the receipt list does not name", [{"name": name}])
                if want != (got, len(data)):
                    _refuse("receipts archive member conflicts with the receipt list", [{"name": name}])
                out[name] = data
        except tarfile.TarError:
            _refuse("receipts archive is truncated or corrupt")
    if set(expected) - set(out):
        _refuse(f"{len(set(expected) - set(out))} listed receipts are missing from the archive")
    return out


def git_blob_sha1(data: bytes) -> str:
    h = hashlib.sha1(b"blob %d\x00" % len(data))
    h.update(data)
    return h.hexdigest()


def check_loose(loose: dict[str, dict], receipts: dict[str, bytes], base: str) -> int:
    """loose: {HF path: tree entry (size, blob_id, lfs_sha256)} under <base>registers/receipts/ at the pinned revision.
    Each must be a byte copy of an archived receipt. Returns how many were checked."""
    for p, e in sorted(loose.items()):
        data = receipts.get(p[len(base):]) if p.startswith(base) else None
        if data is None:
            _refuse("a loose receipt at the pinned revision is not in the receipts archive", [{"path": p}])
        same = e.get("size") == len(data) and (
            e["lfs_sha256"] == hashlib.sha256(data).hexdigest() if e.get("lfs_sha256") else e.get("blob_id") == git_blob_sha1(data))
        if not same:
            _refuse("a loose receipt at the pinned revision differs from the archived bytes", [{"path": p}])
    return len(loose)
