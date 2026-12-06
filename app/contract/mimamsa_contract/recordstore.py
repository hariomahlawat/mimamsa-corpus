"""Bounded on-disk record index for streaming bundle validation and import (C16 Stage 4, S4-02).

`validate_bundle(..., record_store=RecordStore(path))` reads every v1 JSONL record file ONE LINE AT A TIME, checks it
exactly as the in-memory reference does, and keeps the validated line bytes here (SQLite in a private work folder)
instead of holding every parsed record in memory. Later passes and the importer read records back from this store,
one at a time, so record PAYLOADS are never all held in memory: the payload part of peak memory is bounded by the
largest record and SQLite's page cache, not by the record count.

Scale (C16-IR101-06): this is not O(1) memory. Cross-record indexes stay in memory and grow linearly with the population:
the parsed RELEASE.json file list and SHA256SUMS entries, BundleContext (document ids, copy hashes, candidate ids,
derivative tuples, subject commits and authors, and the review, approval and appointment records themselves), and in the
importer the per-document maps and the generation record's id lists. Measured streaming FULL imports: 137 MB peak working
set at 290 documents, 182 MB at 4,302 (MKR-1), i.e. roughly 134 MB fixed plus about 11 KB per document. That two-point
linear estimate (about 1.3 GB at 100,000 documents) is an extrapolation, not a measured or guaranteed bound.

The store holds the bytes that were validated: a bundle file changed after validation is never re-read as records.
Nothing here decides anything; it only stores and returns lines in the order they were read.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

CACHE_KIB = 8 * 1024          # SQLite page cache bound (KiB): the cache does not grow with the record count (indexes do; see above)


class RecordStore:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), isolation_level=None)
        for pragma in ("journal_mode=OFF", "synchronous=OFF", "temp_store=FILE", f"cache_size=-{CACHE_KIB}"):
            self.db.execute(f"PRAGMA {pragma}")
        self.db.execute("CREATE TABLE IF NOT EXISTS rec (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, file TEXT NOT NULL, "
                        "line INTEGER NOT NULL, raw BLOB NOT NULL, key TEXT)")
        self.db.execute("BEGIN")
        self._pending = 0

    # ------------------------------------------------------------------ writing (validation pass 1)
    def add(self, kind: str, file: str, line: int, raw: bytes, key: str | None = None) -> None:
        self.db.execute("INSERT INTO rec (kind, file, line, raw, key) VALUES (?, ?, ?, ?, ?)", (kind, file, line, raw, key))
        self._pending += 1
        if self._pending >= 5000:
            self.db.execute("COMMIT")
            self.db.execute("BEGIN")
            self._pending = 0

    def seal(self) -> None:
        """End of pass 1: commit and build the lookup indexes."""
        if self.db.in_transaction:
            self.db.execute("COMMIT")
        self.db.execute("CREATE INDEX IF NOT EXISTS rec_kind ON rec (kind, id)")
        self.db.execute("CREATE INDEX IF NOT EXISTS rec_file ON rec (file, line)")
        self.db.execute("CREATE INDEX IF NOT EXISTS rec_key ON rec (kind, key)")

    # ------------------------------------------------------------------ reading
    def iter_kind(self, kind: str):
        """(file, line, raw) of every stored record of a kind, in the order validation read them."""
        cur = self.db.execute("SELECT file, line, raw FROM rec WHERE kind = ? ORDER BY id", (kind,))
        for row in cur:
            yield row

    def iter_file(self, file: str):
        """(id, raw) of the records of one bundle file in line order."""
        for row in self.db.execute("SELECT id, raw FROM rec WHERE file = ? ORDER BY line", (file,)):
            yield row

    def get(self, rec_id: int) -> dict:
        row = self.db.execute("SELECT raw FROM rec WHERE id = ?", (rec_id,)).fetchone()
        return json.loads(row[0])

    def count(self, kind: str | None = None) -> int:
        if kind is None:
            return self.db.execute("SELECT count(*) FROM rec").fetchone()[0]
        return self.db.execute("SELECT count(*) FROM rec WHERE kind = ?", (kind,)).fetchone()[0]

    def __enter__(self) -> "RecordStore":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def close(self) -> None:
        try:
            if self.db.in_transaction:
                self.db.execute("COMMIT")
        finally:
            self.db.close()
