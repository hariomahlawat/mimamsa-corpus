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
"""
from __future__ import annotations

import bz2
import gzip
import io
import lzma
import sqlite3
import tarfile
import zipfile
from pathlib import Path
from typing import Iterator

MAX_DEPTH = 3
MAX_MEMBER_BYTES = 256 * 1024 * 1024
SQLITE_CHUNK = 4 * 1024 * 1024
SQLITE_MAGIC = b"SQLite format 3\x00"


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


def _bounded(fh, limit: int = MAX_MEMBER_BYTES) -> bytes | None:
    data = fh.read(limit + 1)
    return None if len(data) > limit else data


def _sqlite_units(con: sqlite3.Connection, name: str) -> Iterator[tuple[str, bytes]]:
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in sorted(tables):
        q = '"' + t.replace('"', '""') + '"'
        try:
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({q})")]
            cur = con.execute(f"SELECT * FROM {q}") if cols else iter(())
        except sqlite3.DatabaseError:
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
            pass   # virtual tables whose module is not loaded (e.g. FTS shadow access) are read through their shadow tables
        if buf:
            yield f"{name}!{t}#{part}", "\n".join(buf).encode("utf-8")


def _sqlite_path(path: Path, name: str) -> Iterator[tuple[str, bytes]]:
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro&immutable=1", uri=True)
    try:
        yield from _sqlite_units(con, name)
    finally:
        con.close()


def _sqlite_bytes(data: bytes, name: str) -> Iterator[tuple[str, bytes]]:
    con = sqlite3.connect(":memory:")
    try:
        con.deserialize(data)
        yield from _sqlite_units(con, name)
    finally:
        con.close()


def expand(name: str, data: bytes, depth: int = 0, unscanned: dict | None = None) -> Iterator[tuple[str, bytes]]:
    """Yield (logical path, bytes) for ``data`` and, if it is a container, for every member."""
    yield name, data
    if depth >= MAX_DEPTH:
        return
    k = _kind(name, data[:512])
    try:
        if k == "zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    if info.file_size > MAX_MEMBER_BYTES:
                        _note(unscanned, "too_large_member")
                        continue
                    with z.open(info) as fh:
                        m = _bounded(fh)
                    if m is not None:
                        yield from expand(f"{name}!{info.filename}", m, depth + 1, unscanned)
        elif k == "tar":
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
                for ti in tf:
                    if not ti.isfile():
                        continue
                    if ti.size > MAX_MEMBER_BYTES:
                        _note(unscanned, "too_large_member")
                        continue
                    fh = tf.extractfile(ti)
                    if fh is not None:
                        yield from expand(f"{name}!{ti.name}", fh.read(), depth + 1, unscanned)
        elif k in ("gzip", "bz2", "xz"):
            opener = {"gzip": gzip.GzipFile, "bz2": bz2.BZ2File, "xz": lzma.LZMAFile}[k]
            with opener(fileobj=io.BytesIO(data)) as fh:
                m = _bounded(fh)
            if m is None:
                _note(unscanned, "too_large_member")
            else:
                inner = name[: name.rfind(".")] if "." in name else name + ".inner"
                yield from expand(f"{name}!{Path(inner).name}", m, depth + 1, unscanned)
        elif k == "sqlite":
            yield from _sqlite_bytes(data, name)
    except (zipfile.BadZipFile, tarfile.TarError, OSError, EOFError, lzma.LZMAError, sqlite3.DatabaseError):
        _note(unscanned, f"unreadable_{k}")


def _note(unscanned: dict | None, what: str) -> None:
    if unscanned is not None:
        unscanned[what] = unscanned.get(what, 0) + 1


def expand_path(path: Path, name: str, unscanned: dict | None = None) -> Iterator[tuple[str, bytes]]:
    """Like ``expand`` for a file on disk; SQLite files are read in place (read-only, immutable)."""
    with path.open("rb") as fh:
        head = fh.read(512)
    if head.startswith(SQLITE_MAGIC):
        try:
            yield from _sqlite_path(path, name)
        except sqlite3.DatabaseError:
            _note(unscanned, "unreadable_sqlite")
        return
    if path.stat().st_size > MAX_MEMBER_BYTES and _kind(name, head) is None:
        _note(unscanned, "too_large_file")
        return
    yield from expand(name, path.read_bytes(), 0, unscanned)


def note_unscanned_binary(unscanned: dict, name: str, data: bytes) -> None:
    """Record a binary unit that no expander turned into text (by extension), unless it is a known container."""
    if _kind(name, data[:512]) is None:
        ext = Path(name.split("!")[-1]).suffix.lower() or "(none)"
        _note(unscanned, "binary" + ext)
