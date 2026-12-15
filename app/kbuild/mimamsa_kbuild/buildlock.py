"""Exclusive build-root lock (R2 pre-check diagnosis, 2026-12-10).

A second build on the same <out-root>/<output_dir> -- a concurrent run, or a nested one such as a spawned child that
re-executed an unguarded driver script -- must REFUSE (BUILD_ROOT_LOCKED), never run the start-of-run cleanup that
deletes the live build's ``*.partial`` stage directories.

The lock is an operating-system lock on ``<build_root>/.kbuild.lock`` (``msvcrt.locking`` on Windows, ``fcntl.flock``
elsewhere), held on an open handle for the whole run. The OS drops it when the holding process exits, however it exits,
so a lock file left behind by a dead build is unlocked and simply re-acquired; its previous holder is recorded
(``stale_lock_recovered``), never silently ignored. A live holder can never be displaced: acquisition is non-blocking
and fails while the holder's handle is open, whatever the holder's age or PID. The file is never deleted (deleting a lock
file can let two processes lock two different files).
"""
from __future__ import annotations

import datetime
import json
import os
import socket
import uuid
from pathlib import Path

from .errors import BuildRefused

LOCK_NAME = ".kbuild.lock"
_LOCK_OFFSET = 1 << 20   # Windows locks are mandatory: lock a byte far past the holder record so it stays readable


class BuildRootLock:
    def __init__(self, build_root: Path, build_id: str | None = None):
        self.path = Path(build_root) / LOCK_NAME
        self.build_id = build_id
        self.fh = None
        self.previous: dict | None = None
        self.stale_recovered = False
        self.holder: dict | None = None   # this run's holder record (pid, host, build_id, run_id, acquired_at)

    def _try_lock(self, fh) -> bool:
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(_LOCK_OFFSET)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    @staticmethod
    def _read_holder(fh) -> dict | None:
        try:
            fh.seek(0)
            raw = fh.read(64 * 1024).split(b"\0", 1)[0].strip()
            return json.loads(raw.decode("utf-8")) if raw else None
        except (OSError, ValueError):
            return None

    def acquire(self, stage: str | None = None) -> "BuildRootLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.path, "a+b")   # never truncates: the previous holder record stays readable until we hold the lock
        if not self._try_lock(fh):
            holder = self._read_holder(fh)
            fh.close()
            who = (f"pid {holder.get('pid')} on {holder.get('host')}, build {holder.get('build_id')}, "
                   f"since {holder.get('acquired_at')}") if isinstance(holder, dict) else "holder unknown"
            raise BuildRefused("BUILD_ROOT_LOCKED", f"another build holds {LOCK_NAME} in this build root ({who}); "
                               "nothing was deleted", stage, [{"code": "LOCK_HOLDER", "message": json.dumps(holder, sort_keys=True)}])
        self.previous = self._read_holder(fh)
        self.stale_recovered = self.previous is not None
        # run_id (R2 gate-5, C1): a fresh random id per acquisition, so a BUILD_RECORD.json (build_lock.holder) and a
        # killed attempt's leftover holder record (previous_holder) are each attributable to one exact run
        rec = {"pid": os.getpid(), "host": socket.gethostname(), "build_id": self.build_id, "run_id": uuid.uuid4().hex,
               "acquired_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
        data = json.dumps(rec, sort_keys=True).encode("utf-8")
        fh.seek(0)
        fh.truncate(0)
        fh.write(data)
        fh.flush()
        self.fh = fh
        self.holder = rec
        return self

    @property
    def held(self) -> bool:
        return self.fh is not None

    def record(self) -> dict:
        out = {"file": LOCK_NAME, "stale_lock_recovered": self.stale_recovered}
        if self.stale_recovered:
            out["previous_holder"] = self.previous
        return out

    def release(self) -> None:
        fh, self.fh = self.fh, None
        if fh is None:
            return
        try:
            fh.seek(0)
            fh.truncate(0)        # a cleanly released lock leaves no holder record (so a later one is not "stale")
            fh.flush()
        except OSError:
            pass
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(_LOCK_OFFSET)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            fh.close()

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()
        return False
