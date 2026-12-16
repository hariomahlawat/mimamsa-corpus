"""Public output surfaces for the MIML checks (V3A-05): expand a file into the text units a reader could see.

A release tree, log folder or export holds more than plain text files. This module yields (logical path, bytes)
for every unit worth scanning:

* plain files as they are;
* ZIP members and TAR members (plain, gzip, bzip2, xz), recursively up to ``MAX_DEPTH``;
* a lone gzip stream (``x.log.gz``);
* SQLite databases (``text.sqlite``, ``search.sqlite``): every TEXT value of every table, one unit per table, in
  row-bounded chunks (a run inside one value is never split).

Logical paths use ``!`` between a container and its member (``bundle.zip!data/x.jsonl``; ``text.sqlite!passages``).
Anything else that is binary (PDF, images, model weights) is reported as ``unscanned`` by extension: it is NOT
treated as clean text. A manual original or derived file copied byte-for-byte is still caught by the leak guard's
file-hash check, which runs on every unit, binary or not.

Coverage accounting (release gate 5, Codex C2): every expander also accepts an optional ``coverage`` list. When it is
given, every surface that could not be fully expanded is appended to it as ``{"unit", "reason"}`` (reason codes in
``REQUIRED_GAPS``; ``INFORMATIONAL_GAPS`` are recorded but never refuse on their own), so the release gate refuses
instead of passing over it. Without ``coverage`` the behaviour for the other callers (disclosure check, leak guard) is
as before, except that a container at ``MAX_DEPTH`` is now also counted in ``unscanned`` (``container_nesting_limit``).
"""
from __future__ import annotations

import bz2
import gzip
import io
import lzma
import sqlite3
import tarfile
import zipfile
import zlib
from pathlib import Path
from typing import Iterator

MAX_DEPTH = 3
MAX_MEMBER_BYTES = 256 * 1024 * 1024
SQLITE_CHUNK = 4 * 1024 * 1024
SQLITE_MAGIC = b"SQLite format 3\x00"

# Coverage gap reasons (gate 5). REQUIRED: a text-bearing container, database or file that was not fully read; the
# release gate refuses (UNVERIFIED). INFORMATIONAL: recorded in the report, never a refusal on its own.
REQUIRED_GAPS = frozenset({
    "container_nesting_limit",      # a container at MAX_DEPTH: its members were never expanded
    "unreadable_zip", "unreadable_tar", "unreadable_gzip", "unreadable_bz2", "unreadable_xz",
    "unreadable_sqlite",            # damaged / truncated / unsupported container or database (members may be missing)
    "encrypted_member",             # a password-protected archive member (opaque)
    "too_large_member",             # an archive member over MAX_MEMBER_BYTES (declared or actual): never read
    "sqlite_table_unreadable",      # an ordinary table that could not be read in full
    # a virtual table whose module is not available (opaque): its content may live outside any shadow table, so it
    # is required (the stricter choice; the looser one, informational only, is recorded for Codex in the gate 5 record)
    "sqlite_virtual_table_unreadable",
})
INFORMATIONAL_GAPS: frozenset = frozenset()


def is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def _kind(name: str, head: bytes) -> str | None:
    low = name.lower()
    if head.startswith(SQLITE_MAGIC):
        return "sqlite"
    if head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06"):
        return "zip"
    if low.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")) or head[257:262] == b"ustar":
        return "tar"
    if head.startswith(b"\x1f\x8b"):
        return "gzip"
    if head.startswith(b"BZh") and low.endswith(".bz2"):
        return "bz2"
    if head.startswith(b"\xfd7zXZ\x00"):
        return "xz"
    return None


def container_kind(name: str, head: bytes) -> str | None:
    """Public alias of the container classifier (zip, tar, gzip, bz2, xz, sqlite or None)."""
    return _kind(name, head)


def _bounded(fh, limit: int = MAX_MEMBER_BYTES) -> bytes | None:
    data = fh.read(limit + 1)
    return None if len(data) > limit else data


def _gap(coverage: list | None, unit: str, reason: str) -> None:
    if coverage is not None:
        coverage.append({"unit": unit, "reason": reason})


def _sqlite_units(con: sqlite3.Connection, name: str, coverage: list | None = None) -> Iterator[tuple[str, bytes]]:
    tables = {r[0]: (r[1] or "") for r in con.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")}
    for t in sorted(tables):
        q = '"' + t.replace('"', '""') + '"'
        gap = ("sqlite_virtual_table_unreadable" if tables[t].lstrip().upper().startswith("CREATE VIRTUAL")
               else "sqlite_table_unreadable")
        try:
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({q})")]
            cur = con.execute(f"SELECT * FROM {q}") if cols else iter(())
        except sqlite3.DatabaseError:
            _gap(coverage, f"{name}!{t}", gap)
            yield f"{name}!{t}", b"\x00unreadable"
            continue
        buf, size, part = [], 0, 0
        try:
            for row in cur:
                for v in row:
                    if isinstance(v, str) and v:
                        buf.append(v)
                        size += len(v)
                    elif isinstance(v, bytes) and v and not is_binary(v):
                        buf.append(v.decode("utf-8", "replace"))
                        size += len(v)
                if size >= SQLITE_CHUNK:
                    yield f"{name}!{t}#{part}", "\n".join(buf).encode("utf-8")
                    buf, size, part = [], 0, part + 1
        except sqlite3.DatabaseError:
            # a table that stops mid-read (ordinary or virtual) is a gap (gate 5); the other callers carry on as before
            _gap(coverage, f"{name}!{t}", gap)
        if buf:
            yield f"{name}!{t}#{part}", "\n".join(buf).encode("utf-8")


def _sqlite_path(path: Path, name: str, coverage: list | None = None) -> Iterator[tuple[str, bytes]]:
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro&immutable=1", uri=True)
    try:
        yield from _sqlite_units(con, name, coverage)
    finally:
        con.close()


def _sqlite_bytes(data: bytes, name: str, coverage: list | None = None) -> Iterator[tuple[str, bytes]]:
    con = sqlite3.connect(":memory:")
    try:
        con.deserialize(data)
        yield from _sqlite_units(con, name, coverage)
    finally:
        con.close()


def expand(name: str, data: bytes, depth: int = 0, unscanned: dict | None = None,
           coverage: list | None = None) -> Iterator[tuple[str, bytes]]:
    """Yield (logical path, bytes) for ``data`` and, if it is a container, for every member. With ``coverage``, every
    container not fully expanded (traversal limit, damaged or truncated, encrypted or over-size member) is recorded."""
    yield name, data
    k = _kind(name, data[:512])
    if depth >= MAX_DEPTH:
        if k is not None:     # gate 5: a container at the traversal limit is never passed over silently
            _note(unscanned, "container_nesting_limit")
            _gap(coverage, name, "container_nesting_limit")
        return
    try:
        if k == "zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    member = f"{name}!{info.filename}"
                    if info.file_size > MAX_MEMBER_BYTES:
                        _note(unscanned, "too_large_member")
                        _gap(coverage, member, "too_large_member")
                        continue
                    if coverage is not None and info.flag_bits & 0x1:
                        _note(unscanned, "encrypted_member")
                        _gap(coverage, member, "encrypted_member")
                        continue
                    with z.open(info) as fh:
                        m = _bounded(fh)
                    if m is None:              # the declared size understated the member
                        _note(unscanned, "too_large_member")
                        _gap(coverage, member, "too_large_member")
                    else:
                        yield from expand(member, m, depth + 1, unscanned, coverage)
        elif k == "tar":
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
                for ti in tf:
                    if not ti.isfile():
                        continue
                    member = f"{name}!{ti.name}"
                    if ti.size > MAX_MEMBER_BYTES:
                        _note(unscanned, "too_large_member")
                        _gap(coverage, member, "too_large_member")
                        continue
                    fh = tf.extractfile(ti)
                    if fh is not None:
                        yield from expand(member, fh.read(), depth + 1, unscanned, coverage)
        elif k in ("gzip", "bz2", "xz"):
            opener = {"gzip": gzip.GzipFile, "bz2": bz2.BZ2File, "xz": lzma.LZMAFile}[k]
            with opener(fileobj=io.BytesIO(data)) as fh:
                m = _bounded(fh)
            if m is None:
                _note(unscanned, "too_large_member")
                _gap(coverage, name, "too_large_member")
            else:
                inner = name[: name.rfind(".")] if "." in name else name + ".inner"
                yield from expand(f"{name}!{Path(inner).name}", m, depth + 1, unscanned, coverage)
        elif k == "sqlite":
            yield from _sqlite_bytes(data, name, coverage)
    except (zipfile.BadZipFile, tarfile.TarError, OSError, EOFError, lzma.LZMAError, sqlite3.DatabaseError):
        _note(unscanned, f"unreadable_{k}")
        _gap(coverage, name, f"unreadable_{k}")
    except (RuntimeError, NotImplementedError, zlib.error):
        # encrypted, unsupported-compression or corrupt-deflate members: the release gate (coverage given) refuses on
        # the recorded gap; the other callers keep their previous behaviour (the exception propagates)
        if coverage is None:
            raise
        _note(unscanned, f"unreadable_{k}")
        _gap(coverage, name, f"unreadable_{k}")


def _note(unscanned: dict | None, what: str) -> None:
    if unscanned is not None:
        unscanned[what] = unscanned.get(what, 0) + 1


def expand_path(path: Path, name: str, unscanned: dict | None = None,
                coverage: list | None = None) -> Iterator[tuple[str, bytes]]:
    """Like ``expand`` for a file on disk; SQLite files are read in place (read-only, immutable). A non-container
    file over ``MAX_MEMBER_BYTES`` yields nothing (``too_large_file``); the release gate accounts for it itself."""
    with path.open("rb") as fh:
        head = fh.read(512)
    if head.startswith(SQLITE_MAGIC):
        try:
            yield from _sqlite_path(path, name, coverage)
        except sqlite3.DatabaseError:
            _note(unscanned, "unreadable_sqlite")
            _gap(coverage, name, "unreadable_sqlite")
        return
    if path.stat().st_size > MAX_MEMBER_BYTES and _kind(name, head) is None:
        _note(unscanned, "too_large_file")
        return
    yield from expand(name, path.read_bytes(), 0, unscanned, coverage)


def note_unscanned_binary(unscanned: dict, name: str, data: bytes) -> None:
    """Record a binary unit that no expander turned into text (by extension), unless it is a known container."""
    if _kind(name, data[:512]) is None:
        ext = Path(name.split("!")[-1]).suffix.lower() or "(none)"
        _note(unscanned, "binary" + ext)
