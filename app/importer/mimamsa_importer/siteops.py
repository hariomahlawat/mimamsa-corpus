"""The site-operation protocol of a DELTA import (C16-IR101-03; C# counterpart Mimamsa.Core.Activation.SiteOperations).

SITE_OPERATION.lock (site root) is the shared serialisation point. Whoever reads or changes which generations exist
holds an OS byte-range lock on it at LOCK_OFFSET: this importer while it creates or releases an import reservation and
while it re-checks its base and publishes (the rename into generations/), and the activation tool's Prune for its whole
decision and removal. Waits are bounded; a contended lock refuses the import (nothing published).

import-reservations/<release_id>.json is a durable import reservation, written under the site lock BEFORE the importer
checks or reads its base. While the import runs, the importer holds a byte-range lock on that file at LOCK_OFFSET (beyond
the content, so readers are never blocked); the OS drops it if the process dies. Prune keeps the base of every live
reservation; an abandoned reservation (its lock can be taken) is moved to quarantine/import-reservations (never deleted)
by Prune or by the next import, under the site lock.

Linearisation (see SiteOperations.cs): the importer re-checks the base under the site lock and renames before releasing
it; Prune decides and removes under the same lock, so it falls wholly before (the import is refused) or wholly after the
publish (the staged generation's delta record protects the base). The activation tool writes the KNOWLEDGE pointer
(ACTIVE) under the same lock (C16-RR-03), so ACTIVE cannot change between the re-check and the rename.

C16-RR-02 (independent re-review):
  - ONE importer per site. The importer holds the IMPORTER lock (SITE_OPERATION.lock at IMPORTER_OFFSET = LOCK_OFFSET + 1)
    for the whole import, step-0 recovery included; a second importer is refused (ImportInProgress, IMPORT_IN_PROGRESS)
    before it reads or writes anything. This is an enforced operational constraint, not a scheduler: run imports one at
    a time. Lock order: importer lock -> site-operation lock (the activation tool takes guard -> site-operation lock and
    never the importer lock), so no cycle exists.
  - C16 round 3 (R3-05): supported lock platforms are Windows (byte-range locks are per handle) and POSIX systems with
    open-file-description (OFD) locks (Linux). A classic fcntl/lockf lock is process-wide and is dropped when the
    process closes ANY descriptor of the file, which would silently release the importer lock; a platform without OFD
    locks is therefore refused (SiteLockUnsupported, SITE_LOCK_UNSUPPORTED), never served by a fallback. The importer
    creates the site root and takes the importer lock before anything else, so a new site is excluded too.
  - A reservation carries a random token. It is released under the site lock, and its file is unlinked only if the
    record still carries this importer's token; if the site lock is contended at release, the owner lock is dropped and
    the record is left for recovery as an abandoned reservation (never a live one unlinked).
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

LOCK_FILE = "SITE_OPERATION.lock"
RESERVATIONS_DIR = "import-reservations"
LOCK_OFFSET = 1 << 30   # the same offset in SiteOperations.cs; beyond any record's content
IMPORTER_OFFSET = LOCK_OFFSET + 1   # C16-RR-02: one importer per site (SiteOperations.ImporterOffset)
TIMEOUT_SECONDS = 10.0
RELEASE_TIMEOUT_SECONDS = 2.0


class SiteOperationContended(RuntimeError):
    """Another site operation (or an import of the same release) holds the lock: refuse, never proceed."""


class ImportInProgress(SiteOperationContended):
    """Another importer is running on this site (C16-RR-02): refuse before anything is read or written."""


class SiteLockUnsupported(RuntimeError):
    """C16 round 3 (R3-05): this platform has no per-descriptor byte-range lock (Windows, or POSIX OFD locks)."""


def lock_support() -> str | None:
    """'windows', 'ofd', or None when the platform cannot hold the site locks safely (C16 round 3, R3-05)."""
    if sys.platform == "win32":
        return "windows"
    try:
        import fcntl
    except ImportError:
        return None
    return "ofd" if hasattr(fcntl, "F_OFD_SETLK") else None


def _posix_lock(fh, lock: bool, offset: int = LOCK_OFFSET) -> None:
    """POSIX: an open-file-description (OFD) lock where available (Linux). A classic fcntl/lockf lock belongs to the
    whole process and is silently dropped when the process closes ANY descriptor of that file (e.g. a read of the
    reservation record); an OFD lock belongs to this descriptor only. OFD and classic locks conflict with each other
    across processes, so other holders (the .NET activation tool, lockf users) still see it."""
    import fcntl
    import struct
    ofd = getattr(fcntl, "F_OFD_SETLK", None)
    if ofd is None:   # C16 round 3 (R3-05): never a process-wide classic lock; fail closed
        raise SiteLockUnsupported("SITE_LOCK_UNSUPPORTED: this platform has no open-file-description (OFD) locks; "
                                  "the site-operation and importer locks cannot be held safely")
    # struct flock: l_type, l_whence, l_start, l_len, l_pid (0 for OFD locks)
    arg = struct.pack("hhxxxxqqixxxx", fcntl.F_WRLCK if lock else fcntl.F_UNLCK, 0, offset, 1, 0)
    fcntl.fcntl(fh.fileno(), ofd, arg)


def _try_lock(fh, offset: int = LOCK_OFFSET) -> bool:
    fh.seek(offset)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            _posix_lock(fh, True, offset)
        return True
    except OSError:
        return False


def _unlock(fh, offset: int = LOCK_OFFSET) -> None:
    fh.seek(offset)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            _posix_lock(fh, False, offset)
    except OSError:
        pass


class _Held:
    def __init__(self, fh, offset: int = LOCK_OFFSET):
        self._fh, self._offset = fh, offset

    def release(self) -> None:
        if self._fh is not None:
            _unlock(self._fh, self._offset)
            self._fh.close()
            self._fh = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()


def site_lock(site: Path, timeout: float | None = None) -> _Held:
    """The site-operation lock (context manager). SiteOperationContended after `timeout` seconds."""
    deadline = time.monotonic() + (TIMEOUT_SECONDS if timeout is None else timeout)
    path = Path(site) / LOCK_FILE
    while True:
        fh = open(path, "a+b")
        if _try_lock(fh):
            return _Held(fh)
        fh.close()
        if time.monotonic() >= deadline:
            raise SiteOperationContended("another site operation holds the site-operation lock")
        time.sleep(0.02)


def importer_lock(site: Path) -> _Held:
    """C16-RR-02: the site's single-importer lock, taken without waiting; ImportInProgress if another importer holds it."""
    fh = open(Path(site) / LOCK_FILE, "a+b")
    if _try_lock(fh, IMPORTER_OFFSET):
        return _Held(fh, IMPORTER_OFFSET)
    fh.close()
    raise ImportInProgress("IMPORT_IN_PROGRESS: another import is running on this site; imports run one at a time")


def owner_alive(path: Path) -> bool:
    """True while some process holds the reservation's owner lock (fail closed: unreadable counts as held)."""
    try:
        fh = open(path, "r+b")
    except FileNotFoundError:
        return False
    except OSError:
        return True
    with fh:
        if not _try_lock(fh):
            return True
        _unlock(fh)
        return False


def recover_abandoned(site: Path) -> list[str]:
    """Move every abandoned reservation to quarantine (caller holds the site lock). Never deletes."""
    d = Path(site) / RESERVATIONS_DIR
    out = []
    if not d.is_dir():
        return out
    for p in sorted(d.iterdir()):
        if p.name.startswith(".") or not p.is_file() or owner_alive(p):
            continue
        q = Path(site) / "quarantine" / RESERVATIONS_DIR
        q.mkdir(parents=True, exist_ok=True)
        os.replace(p, q / f"{p.name}-{time.time_ns()}")
        out.append(p.name)
    return out


class Reservation:
    """A live import reservation of `release_id` on base `base_release_id` (held until release())."""

    def __init__(self, site: Path, release_id: str, base_release_id: str):
        self.site, self.release_id, self.base_release_id = Path(site), str(release_id), str(base_release_id)
        self.path = self.site / RESERVATIONS_DIR / f"{self.release_id}.json"
        self.token = uuid.uuid4().hex
        self._fh = None

    def acquire(self, timeout: float | None = None) -> "Reservation":
        """Under the site lock: recover abandoned reservations, refuse a live one for the same release, then write
        this reservation durably and take its owner lock before the site lock is released."""
        with site_lock(self.site, timeout):
            recover_abandoned(self.site)
            if self.path.exists():
                raise SiteOperationContended(f"an import of {self.release_id} is already in progress on this site")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            body = json.dumps({"record_kind": "import_reservation", "release_id": self.release_id,
                               "base_release_id": self.base_release_id, "pid": os.getpid(), "token": self.token,
                               "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
                              indent=1, sort_keys=True).encode()
            tmp = self.path.parent / f".tmp-{self.path.name}"
            with open(tmp, "wb") as fh:
                fh.write(body)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
            fh = open(self.path, "r+b")
            if not _try_lock(fh):
                fh.close()
                raise SiteOperationContended(f"the reservation of {self.release_id} could not be locked")
            self._fh = fh
        return self

    def release(self) -> None:
        """Remove the reservation (on refusal or failure, in a finally). Under the site lock; if that is contended the
        owner lock is dropped and the record is left as an abandoned reservation for recovery (C16-RR-02)."""
        if self._fh is None:
            return
        try:
            held = site_lock(self.site, RELEASE_TIMEOUT_SECONDS)
        except SiteOperationContended:
            self._drop()
            return
        with held:
            self.release_locked()

    def release_locked(self) -> None:
        """Remove the reservation; the caller holds the site lock (the publish path: the published generation's delta
        record protects the base from here on). The file is unlinked only if it is still this importer's record."""
        if self._fh is None:
            return
        try:
            ours = json.loads(self.path.read_bytes().decode("utf-8")).get("token") == self.token
        except (OSError, ValueError, AttributeError):
            ours = False
        self._drop()
        if ours:   # no other importer can create this path meanwhile: the site lock is held
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass

    def _drop(self) -> None:
        _unlock(self._fh)
        self._fh.close()
        self._fh = None
