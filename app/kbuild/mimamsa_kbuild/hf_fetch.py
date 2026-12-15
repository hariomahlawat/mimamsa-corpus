"""S1 real fetch (B02 Stage 3): files of the private canonical HF dataset at PINNED revisions only.

Rules (CLAUDE.md HF standing instruction, plan WD-3, SG-6):
- Read-only. This module has no upload, commit, delete or branch call; it only lists a pinned tree and downloads files.
- A revision must be a full 40-hex commit id; a branch or tag name is refused (BUILD_INPUT_UNPINNED).
- Every file is verified before it enters the content-addressed cache: its size and its git object id (git blob sha1,
  or the LFS sha256) as the pinned commit's tree records them, and, where the caller knows one, the sha256 from a
  manifest (data/manifest.csv, a receipt held in git). A mismatch refuses the fetch (BUILD_INPUT_HASH).
- Restricted material is never downloaded: every path is checked against the restricted-material register (doc_id,
  path, and sha256 where known from the tree or a manifest) BEFORE the request; a hit is skipped and counted only (the
  register is the single source of truth; identities of restricted items are not repeated in any output).
- Bounded: at most `max_workers` concurrent transfers, a shared byte-rate cap and a free-disk floor on the cache volume.
- Credentials: the HTTP client is the owner-verified one (E:/Mimamsa-Data/scripts/hf_ipv4.py: httpx2, IPv4 source
  address, TLS verification on). Authorisation is added by huggingface_hub's own header builder (environment or the
  network secret); no token value is read, logged or written by this module.

Cache layout (under --hf-cache, e.g. E:/Mimamsa-Data/c16s3a/cache):
    cas/<sha256[:2]>/<sha256>                 verified file bytes, content-addressed
    trees/<owner>--<name>/<revision>.json     path -> {size, blob_id, lfs_sha256} as listed at the pinned revision
    index/<owner>--<name>/<revision>.json     path -> {sha256, bytes} for every verified download
A re-run with every requested path in the index and its CAS object present and re-hashing needs no network at all.

Cache integrity contract (V3 successor corrective package, 2026-12-14; supersedes the earlier publication note):
- Ownership. One WRITER process per resolved cache at a time: the first write of a process (listing save, download,
  publication, archive-member materialisation or quarantine) takes an operating-system lock on <cache>/.kbuild-cache.lock
  (non-blocking, released by the OS however the holder exits, previous holder recorded) and keeps it for the life of the
  process. Another process that would write refuses BUILD_CACHE_LOCKED before writing anything. Readers take no lock.
- Shared writer state. Every PinnedRepo of a process on the same resolved cache (any spelling or alias of the root, any
  repository or revision) shares ONE state object: one re-entrant lock for every tree/index mutation and save, one
  per-content-hash publication lock table, and one tree/index dictionary per (repository, revision). Two instances
  can therefore never overwrite each other's entries. On first ownership the process re-reads every tree and index of
  the cache it has loaded and merges what other processes wrote meanwhile; a contradicting entry refuses
  BUILD_CACHE_CORRUPT. Temporary files are unique per process and thread (<cache>/tmp/<pid>-<thread>-<n>.partial),
  never read back, and stale ones from a lost process are removed when the next writer takes ownership.
- Pinned input authentication. Reuse of a cached path requires a well-formed tree entry for exactly that repository and
  revision, and the cached bytes must match it: exact size, SHA-256 equal to the index entry and, as applicable, the
  pinned git blob id or LFS SHA-256, plus any authoritative explicit SHA-256 (a manifest pin). Index and CAS
  self-consistency alone never authorises reuse. Tree evidence comes from one of two authorities, chosen by the
  caller: "live" (default) re-lists every path and prefix at the pinned revision once per process before its retained
  entry is trusted, and a retained entry that contradicts the live listing refuses BUILD_CACHE_CORRUPT; "retained" is
  only for the offline re-check of a completed S1 (no network), whose result is accepted only by comparison with the
  digest-chained S1 inventory recorded by the build. Missing or malformed identities are never reused: a live run
  re-fetches, an offline run refuses. read() re-verifies bytes against the index at the byte-consumption boundary, and
  S1 re-hashes every staged copy. Residual correction (2026-12-14): a retained tree entry is authenticated against the
  live listing whether or not the path is indexed, and no bytes are ever downloaded and admitted under a retained
  identity that this process has not listed live (under the offline retained authority that listing is refused, so a
  missing index entry refuses rather than trusting the retained tree).
- Restricted material. The active register is applied before any request (path, doc_id, known SHA-256), again to the
  verified actual SHA-256 BEFORE an object is published or indexed (so a denied object never enters usable shared
  state, even when a sibling transfer fails or the batch is cancelled), and again on every warm reuse. A SHA-256 match
  quarantines the object: it is moved, not deleted, to <cache>/quarantine/<sha256> and every index alias of it is
  dropped, so no alias of any revision can reuse it; quarantined objects await separately authorised cleanup. A path
  or doc_id match only skips that path: an independently permitted alias of the same bytes stays usable.
  Quarantine is DURABLE (residual correction, 2026-12-14): a tombstone line naming the SHA-256 is appended (fsync) to
  <cache>/quarantine/QUARANTINE.jsonl before the object moves; every save, disk merge and ownership claim of any
  instance or process prunes index aliases of a tombstoned SHA-256, reuse and read() refuse them, and quarantined content
  is never re-published automatically (BUILD_CACHE_QUARANTINED; separately authorised cleanup only). An unreadable or
  malformed ledger refuses BUILD_CACHE_CORRUPT. The ledger also records the object's remaining hard-link count (staged
  build copies), whose reads are bound to the active register by the stage reader (stages.Inputs).
- Publication. Every object enters the CAS through one path (_publish): serialised per content hash across all
  instances; an existing object is accepted only at the exact size and SHA-256, otherwise BUILD_CACHE_CORRUPT (left as
  found, never repaired); a filesystem error is BUILD_CACHE_PUBLISH_FAILED (never retried, never success); the object is
  re-verified before its path is indexed. Receipt-archive members (publish_member) use the same path, the same
  register screen and the same ownership rule: a non-owner can neither create a missing object nor rewrite one.
- Integrity boundary closure (independent review fee5c008, 2026-12-14). Governing invariants, each enforced where the
  state transition happens rather than at one caller:
  I1 under live authority no byte is downloaded or reused under an identity this process has not listed live,
     however it arrived (loaded state, another instance, or the disk merge of the ownership claim: fetch re-lists the
     still-wanted paths after claim_cache, and _download itself refuses an identity outside _rs.authenticated);
  I2 under a recorded prefix listing, no tree entry the listing does not name is accepted (checked at load, at every
     disk merge and at every list_prefix, live and retained); the S1 reconcile listing digest binds S2/S8;
  I3 tombstone check, publication and index admission of one SHA-256 are one transaction under its object lock (the
     lock quarantine() takes), and fetch never returns content tombstoned before it returns;
  I4 quarantine state is consistent or refused: every quarantined object must be named by the ledger; a torn ledger
     tail refuses BUILD_CACHE_QUARANTINE_TORN until recover_quarantine_ledger() preserves the ledger as found and
     resolves it explicitly (a complete identifier in the fragment stays a tombstone; nothing is discarded silently);
  I6 identifiers (blob ids, SHA-256, revisions) are validated on the full string.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .buildlock import BuildRootLock
from .errors import BuildRefused
from .fsutil import write_atomic

HEX40 = re.compile(r"\A[0-9a-f]{40}\Z")   # \Z: a trailing newline never matches (match or fullmatch)
CHUNK = 1 << 16
CACHE_LOCK_NAME = ".kbuild-cache.lock"

# Process-wide state per resolved cache (see "Cache integrity contract"): OS-level writer ownership, one re-entrant
# lock, one per-hash publication lock table and one tree/index dictionary per (repository, revision), shared by every
# PinnedRepo of this process on that cache whatever spelling of the root it was given.
_CACHES: dict[str, "_CacheState"] = {}
_CACHES_LOCK = threading.Lock()
_CACHE_OWNERS: dict[str, BuildRootLock] = {}     # kept for callers/tests that inspect ownership
_TMP_SEQ = itertools.count()
HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")
AUTHORITIES = ("live", "retained")


def _cache_key(cache_root: Path) -> str:
    return os.path.normcase(str(Path(cache_root).resolve()))


class _RevState:
    def __init__(self, tree_file: Path, index_file: Path):
        self.tree_file, self.index_file = tree_file, index_file
        self.tree = _load_json(tree_file)
        self.index = _load_json(index_file)
        self.authenticated: set[str] = set()     # paths / prefix keys re-listed live by this process


class _CacheState:
    def __init__(self, root: Path):
        self.root = root
        self.lock = threading.RLock()
        self.publish_locks: dict[str, threading.Lock] = {}
        self.revs: dict[tuple[str, str], _RevState] = {}
        self.owned = False
        # (ledger (mtime_ns, size), every SHA-256 the ledger has quarantined): ONE tuple, replaced atomically, so a
        # concurrent reader never pairs a new stamp with an old tombstone set
        self.tomb_cache: tuple = (None, frozenset())

    def rev(self, repo: str, revision: str, tree_file: Path, index_file: Path) -> _RevState:
        """The shared state of (repo, revision). A later instance re-reads the files and merges what another process
        wrote; an entry that contradicts this process's record of the same path refuses BUILD_CACHE_CORRUPT."""
        with self.lock:
            rs = self.revs.get((repo, revision))
            if rs is None:
                rs = _RevState(tree_file, index_file)
                _refuse_unlisted(rs.tree)
                self.revs[(repo, revision)] = rs
            else:
                _merge_disk(rs, _tombstones(self))
            _prune_tombstoned(rs.index, _tombstones(self))
            return rs

    def object_lock(self, sha: str) -> threading.Lock:
        with self.lock:
            return self.publish_locks.setdefault(sha, threading.Lock())


def _cache_state(cache_root: Path) -> _CacheState:
    key = _cache_key(cache_root)
    with _CACHES_LOCK:
        cs = _CACHES.get(key)
        if cs is None:
            cs = _CACHES[key] = _CacheState(Path(cache_root))
        return cs


def _load_json(p: Path) -> dict:
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        _refuse("BUILD_CACHE_CORRUPT", "a fetch-cache tree or index file is unreadable or not JSON; it is left as found",
                [{"file": p.name}])
    if not isinstance(v, dict):
        _refuse("BUILD_CACHE_CORRUPT", "a fetch-cache tree or index file is not a JSON object; it is left as found",
                [{"file": p.name}])
    return v


QUARANTINE_LEDGER = "QUARANTINE.jsonl"
QUARANTINE_OBJECT = re.compile(r"([0-9a-f]{64})(?:\.[0-9]+-[0-9]+)?")   # <sha256> or <sha256>.<pid>-<n> (a second copy)
TORN_EVIDENCE = re.compile(r"QUARANTINE\.jsonl\.torn-[0-9a-f]{16}")
TORN_SETTLE_SECONDS = 1.0     # a reader waits this long for a concurrent append to complete before refusing


def _ledger_sha(rec) -> str | None:
    sha = rec.get("sha256") if isinstance(rec, dict) else None
    if sha is None and isinstance(rec, dict) and isinstance(rec.get("object"), str):
        sha = rec["object"][:64]             # entries written before the sha256 field existed
    return sha if isinstance(sha, str) and HEX64.fullmatch(sha) else None


def _parse_ledger(raw: bytes) -> tuple[list[str], bytes]:
    """(SHA-256 of every complete ledger line, the torn final fragment or b""). A complete line that is not a
    well-formed tombstone refuses: a tombstone may never be silently lost."""
    body, sep, tail = raw.rpartition(b"\n")
    complete = (body + sep) if sep else b""
    torn = tail
    shas = []
    try:
        lines = complete.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        _refuse("BUILD_CACHE_CORRUPT", "the quarantine ledger is not UTF-8; it is left as found")
    for line in lines:
        if not line.strip():
            continue
        try:
            sha = _ledger_sha(json.loads(line))
        except ValueError:
            sha = None
        if sha is None:
            _refuse("BUILD_CACHE_CORRUPT", "the quarantine ledger has a malformed entry; it is left as found")
        shas.append(sha)
    return shas, torn


def _quarantine_objects(qdir: Path) -> dict[str, str]:
    """{file name: SHA-256} of every object file held in quarantine/."""
    try:
        names = [p.name for p in qdir.iterdir() if p.is_file()]
    except FileNotFoundError:
        return {}
    return {n: m.group(1) for n in names if (m := QUARANTINE_OBJECT.fullmatch(n))}


def _tombstones(cs: "_CacheState") -> frozenset:
    """Every SHA-256 the cache's quarantine ledger names (append-only, durable across processes and writers).

    Fail closed, never open (integrity boundary closure, 2026-12-14):
    - a complete line that is not a well-formed tombstone refuses BUILD_CACHE_CORRUPT;
    - a torn final line (no newline) is first given TORN_SETTLE_SECONDS to complete (a concurrent append in flight),
      then refuses BUILD_CACHE_QUARANTINE_TORN until the explicit, evidence-preserving recover_quarantine_ledger() runs;
    - an object held in quarantine/ whose SHA-256 the ledger does not name (a lost or truncated ledger) refuses
      BUILD_CACHE_CORRUPT: quarantine state without ledger evidence is inconsistent and is never read as "no tombstones".
    Re-read whenever the ledger or the quarantine directory changes."""
    qdir = Path(cs.root) / "quarantine"
    led = qdir / QUARANTINE_LEDGER
    deadline = time.monotonic() + TORN_SETTLE_SECONDS
    while True:
        try:
            st = led.stat()
            lstamp = (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            lstamp = None
        try:
            dstamp = qdir.stat().st_mtime_ns
        except FileNotFoundError:
            dstamp = None
        stamp = (lstamp, dstamp)
        cached_stamp, cached = cs.tomb_cache
        if stamp == cached_stamp and cached_stamp is not None:
            return cached
        try:
            raw = led.read_bytes() if lstamp is not None else b""
        except FileNotFoundError:
            raw = b""
        except OSError:
            _refuse("BUILD_CACHE_CORRUPT", "the quarantine ledger is unreadable; it is left as found")
        shas, torn = _parse_ledger(raw)
        if not torn:
            break
        if time.monotonic() >= deadline:
            _refuse("BUILD_CACHE_QUARANTINE_TORN", "the quarantine ledger ends in an incomplete entry (an interrupted "
                    "write); the cache is refused until recover_quarantine_ledger() preserves and resolves it")
        time.sleep(0.05)
    tomb = frozenset(shas)
    orphans = sorted({s for s in _quarantine_objects(qdir).values() if s not in tomb})
    if orphans:
        _refuse("BUILD_CACHE_CORRUPT", "quarantine/ holds an object the quarantine ledger does not name (ledger lost or "
                "truncated); the cache is left as found", [{"quarantined_objects_without_ledger_entry": len(orphans)}])
    cs.tomb_cache = (stamp, tomb)
    return tomb


def _append_ledger(qdir: Path, rec: dict) -> None:
    """One tombstone line, appended with ONE write on an O_APPEND descriptor and fsynced (a reader sees either no
    line or, briefly, a torn tail that _tombstones waits on), then the directory entry is made durable."""
    data = (json.dumps(rec, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(qdir / QUARANTINE_LEDGER, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        n = os.write(fd, data)
        if n != len(data):
            _refuse("BUILD_CACHE_PUBLISH_FAILED", "a quarantine tombstone could not be written in full; the ledger is "
                    "left for recover_quarantine_ledger()")
        os.fsync(fd)
    finally:
        os.close(fd)


def recover_quarantine_ledger(cache_root: Path) -> dict:
    """Explicit operator recovery of an interrupted ledger write (never run automatically). Needs writer ownership.

    - Only a torn FINAL fragment is recoverable; a malformed complete line still refuses (manual inspection).
    - The ledger as found is preserved byte for byte as quarantine/QUARANTINE.jsonl.torn-<sha256[:16]> (never deleted).
    - If the fragment names a complete SHA-256 ("sha256": "<64 hex>"), the tombstone is KEPT: a completed record marked
      recovered_from_torn_entry replaces the fragment. Otherwise the fragment is dropped from the active ledger only
      (its bytes stay in the evidence file): the tombstone write never completed, so its object was never moved (the
      ledger is written before the move) and the register screen that caused it re-quarantines on the next run.
    - The rewritten ledger must then be consistent with quarantine/ (every held object named) or recovery refuses.
    Returns a summary (counts and the evidence file name; no content)."""
    _acquire_owner(cache_root)      # the writer lock only: the ordinary claim would read (and refuse) the torn ledger
    cs = _cache_state(cache_root)
    qdir = Path(cache_root) / "quarantine"
    led = qdir / QUARANTINE_LEDGER
    with cs.lock:
        try:
            raw = led.read_bytes()
        except FileNotFoundError:
            raw = b""
        shas, torn = _parse_ledger(raw)
        if not torn:
            cs.tomb_cache = (None, frozenset())
            _tombstones(cs)          # still validates ledger/object consistency
            return {"action": "NONE", "tombstones": len(shas)}
        evidence = qdir / f"{QUARANTINE_LEDGER}.torn-{hashlib.sha256(raw).hexdigest()[:16]}"
        if not evidence.exists():
            write_atomic(evidence, raw)
        m = re.search(rb'"sha256"\s*:\s*"([0-9a-f]{64})"', torn)
        body = raw[:len(raw) - len(torn)]
        kept = None
        if m:
            kept = m.group(1).decode("ascii")
            body += (json.dumps({"sha256": kept, "object": None, "other_hard_links": None, "reason": "RESTRICTED_SHA256",
                                 "action": "recovered_from_torn_entry", "torn_evidence": evidence.name},
                                sort_keys=True) + "\n").encode("utf-8")
        named = set(shas) | ({kept} if kept else set())
        orphans = {s for s in _quarantine_objects(qdir).values() if s not in named}
        if orphans:
            _refuse("BUILD_CACHE_CORRUPT", "ledger recovery would leave a quarantined object without ledger evidence; "
                    "nothing was rewritten (the evidence copy is kept)", [{"objects_without_entry": len(orphans)}])
        write_atomic(led, body)
        cs.tomb_cache = (None, frozenset())
        _tombstones(cs)
        return {"action": "RECOVERED", "tombstones": len(named), "torn_fragment_bytes": len(torn),
                "tombstone_kept_from_fragment": kept is not None, "evidence_file": evidence.name}


def _unlisted(tree: dict, prefix_key: str | None = None, files=None) -> list[str]:
    """Tree entries under a recorded prefix listing that the listing does not name. A commit's tree is immutable, so
    a retained entry under a listed prefix that the listing omits is not evidence of anything: it is inconsistent
    retained state (integrity boundary closure 2). Checks one prefix (with `files`) or every prefix record."""
    keys = [prefix_key] if prefix_key is not None else [k for k in tree if k.startswith("prefix:")]
    out = []
    for key in keys:
        pfx = key[len("prefix:"):]
        rec = tree.get(key) if files is None else {"files": files}
        named = set(rec.get("files") or ()) if isinstance(rec, dict) else set()
        out += [k for k in tree if not k.startswith("prefix:") and k.startswith(pfx) and k not in named]
    return sorted(set(out))


def _refuse_unlisted(tree: dict, prefix_key: str | None = None, files=None) -> None:
    bad = _unlisted(tree, prefix_key, files)
    if bad:
        _refuse("BUILD_CACHE_CORRUPT", "a retained tree entry under a listed prefix names a path the pinned revision's "
                "listing does not contain; the cache is left as found", [{"path": p} for p in bad[:20]])


def _prune_tombstoned(idx: dict, tomb: frozenset) -> list[str]:
    drop = [p for p, e in idx.items() if isinstance(e, dict) and e.get("sha256") in tomb]
    for p in drop:
        idx.pop(p, None)
    return drop


def _merge_disk(rs: "_RevState", tomb: frozenset = frozenset()) -> None:
    for mem, f in ((rs.tree, rs.tree_file), (rs.index, rs.index_file)):
        for k, v in _load_json(f).items():
            if mem is rs.index and isinstance(v, dict) and v.get("sha256") in tomb:
                continue                              # a quarantined alias is never merged back
            if k in mem and mem[k] != v:
                _refuse("BUILD_CACHE_CORRUPT", "the cache records a different identity for a path this process already "
                        "holds; the cache is left as found", [{"file": f.name}])
            mem.setdefault(k, v)
    _refuse_unlisted(rs.tree)   # merged entries must agree with every recorded prefix listing


def claim_cache(cache_root: Path) -> None:
    """Writer ownership of `cache_root` for this process (idempotent). On first ownership: merge what other processes
    wrote into every tree/index this process has loaded (a contradiction refuses), then remove stale temporary files
    of lost writers (no other writer can exist while the OS lock is held)."""
    _acquire_owner(cache_root)
    cs = _cache_state(cache_root)
    with cs.lock:
        if cs.owned:
            return
        tomb = _tombstones(cs)
        for rs in cs.revs.values():
            _merge_disk(rs, tomb)
            _prune_tombstoned(rs.index, tomb)
        tmpdir = Path(cache_root) / "tmp"
        if tmpdir.is_dir():
            for stale in tmpdir.glob("*.partial"):
                stale.unlink(missing_ok=True)
        cs.owned = True


def _acquire_owner(cache_root: Path) -> None:
    """The operating-system writer lock of `cache_root` for this process (idempotent), with no state merge."""
    key = _cache_key(cache_root)
    with _CACHES_LOCK:
        if key not in _CACHE_OWNERS:
            lk = BuildRootLock(Path(cache_root))
            lk.path = Path(cache_root) / CACHE_LOCK_NAME
            try:
                lk.acquire("S1")
            except BuildRefused as exc:
                raise BuildRefused("BUILD_CACHE_LOCKED", "another process is writing this fetch cache; nothing was "
                                   "downloaded or written", "S1", exc.details) from None
            _CACHE_OWNERS[key] = lk


def _refuse(code, msg, details=None):
    raise BuildRefused(code, msg, "S1", details)


def require_pinned(revision: str) -> str:
    if not isinstance(revision, str) or not HEX40.fullmatch(revision):
        _refuse("BUILD_INPUT_UNPINNED", "HF revisions must be full 40-hex commit ids (a branch or tag name is not a pin)")
    return revision


def git_blob_sha1_init(size: int):
    h = hashlib.sha1()
    h.update(b"blob %d\0" % size)
    return h


@dataclass
class Transfer:
    """Bounded transfer settings (SG-6). max_bytes_per_second 0 = no rate cap."""
    max_workers: int = 2
    max_bytes_per_second: int = 8 << 20
    min_free_disk_bytes: int = 5 << 30
    timeout_seconds: int = 120
    retries: int = 4


class RateLimiter:
    """A shared byte-rate cap across worker threads (token bucket, one second of burst)."""

    def __init__(self, rate: int):
        self.rate = rate
        self._lock = threading.Lock()
        self._tokens = float(rate)
        self._t = time.monotonic()

    def take(self, n: int) -> None:
        if self.rate <= 0:
            return
        while True:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(float(self.rate), self._tokens + (now - self._t) * self.rate)
                self._t = now
                if self._tokens >= n or self._tokens >= self.rate:
                    self._tokens -= n
                    return
                wait = (n - self._tokens) / self.rate
            time.sleep(min(wait, 1.0))


@dataclass
class FetchStats:
    requests: int = 0
    downloaded_files: int = 0
    downloaded_bytes: int = 0
    reused_files: int = 0
    reused_bytes: int = 0
    restricted_skipped: int = 0
    retries: int = 0
    seconds: float = 0.0
    log: list = field(default_factory=list)   # [{path, status, bytes}] (no time, no headers, no token)

    def as_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "log"}
        d["log_entries"] = len(self.log)
        return d


def _default_client(timeout: int):
    """The owner-verified HF client (hf_ipv4.py): httpx2, IPv4 source address, TLS verification on."""
    try:
        import httpx2 as hx
    except ImportError:   # pragma: no cover - the development venv has httpx2
        import httpx as hx
    return hx.Client(transport=hx.HTTPTransport(local_address="0.0.0.0", retries=2), follow_redirects=True, timeout=timeout)


def _install_hub_client(timeout: int) -> None:
    """huggingface_hub's own calls (tree listing) use the same client; process-local only."""
    try:
        from huggingface_hub import set_client_factory
        set_client_factory(lambda: _default_client(timeout))
    except ImportError:   # pragma: no cover - older hub versions use requests; nothing to install
        pass


def _absent_entry(exc: Exception) -> bool:
    """True only for "this path does not exist at the revision". Under the installed httpx2 client the hub does not
    translate a 404 into RemoteEntryNotFoundError, so the raw response's X-Error-Code is read as well. A missing
    revision (RevisionNotFound) or repository (RepoNotFound) is also a 404 and is NOT an absent entry."""
    if type(exc).__name__ in ("EntryNotFoundError", "RemoteEntryNotFoundError"):
        return True
    r = getattr(exc, "response", None)
    headers = getattr(r, "headers", None) or {}
    return getattr(r, "status_code", None) == 404 and headers.get("X-Error-Code") == "EntryNotFound"


def _well_formed_tree_entry(e) -> bool:
    """A usable pinned identity: an integer size and the object id that verification uses (the LFS SHA-256 for an LFS
    file, else the git blob id); any id present must be well-formed."""
    if not (isinstance(e, dict) and isinstance(e.get("size"), int) and not isinstance(e.get("size"), bool) and e["size"] >= 0):
        return False
    blob, lfs = e.get("blob_id"), e.get("lfs_sha256")
    if blob is not None and not (isinstance(blob, str) and HEX40.fullmatch(blob)):
        return False
    if lfs is not None and not (isinstance(lfs, str) and HEX64.fullmatch(lfs)):
        return False
    return lfs is not None or blob is not None


def _well_formed_index_entry(e) -> bool:
    return (isinstance(e, dict) and isinstance(e.get("sha256"), str) and bool(HEX64.fullmatch(e["sha256"]))
            and isinstance(e.get("bytes"), int) and not isinstance(e.get("bytes"), bool) and e["bytes"] >= 0)


class PinnedRepo:
    """One dataset repository at one pinned revision. Read-only towards the hub. `authority` names where reused tree
    evidence comes from: "live" (re-listed once per process) or "retained" (offline S1 re-check only)."""

    def __init__(self, repo: str, revision: str, cache_root: Path, *, transfer: Transfer | None = None,
                 lister=None, opener=None, stats: FetchStats | None = None, authority: str = "live"):
        if authority not in AUTHORITIES:
            raise ValueError(f"authority must be one of {AUTHORITIES}")
        self.repo = repo
        self.revision = require_pinned(revision)
        self.cache = Path(cache_root)
        self.authority = authority
        self.transfer = transfer or Transfer()
        self.stats = stats or FetchStats()
        self._lister = lister            # tests inject a fake tree lister: paths -> {path: {size, blob_id, lfs_sha256}}
        self._opener = opener            # tests inject a fake byte source: path -> iterator of bytes
        self._rate = RateLimiter(self.transfer.max_bytes_per_second)
        self._local = threading.local()
        owner, name = repo.split("/", 1)
        self._key = f"{owner}--{name}"
        self.tree_file = self.cache / "trees" / self._key / f"{revision}.json"
        self.index_file = self.cache / "index" / self._key / f"{revision}.json"
        self._cs = _cache_state(self.cache)
        self._rs = self._cs.rev(repo, self.revision, self.tree_file, self.index_file)
        self._lock = self._cs.lock       # one re-entrant lock per resolved cache, shared by every instance

    @staticmethod
    def _load(p: Path) -> dict:
        return _load_json(p)

    @property
    def _tree(self) -> dict:
        return self._rs.tree

    @property
    def _index(self) -> dict:
        return self._rs.index

    # ------------------------------------------------------------------ cache files
    def _save(self) -> None:
        """Persist this (repository, revision)'s tree and index. Under the cache lock the durable quarantine ledger is
        re-read and every index alias of a quarantined SHA-256 is dropped first, so a writer whose in-memory state
        predates a quarantine (another instance or process) can never restore a removed alias."""
        claim_cache(self.cache)
        with self._lock:
            _prune_tombstoned(self._index, _tombstones(self._cs))
            write_atomic(self.tree_file, json.dumps(self._tree, sort_keys=True, indent=0).encode())
            write_atomic(self.index_file, json.dumps(self._index, sort_keys=True, indent=0).encode())

    def cas_path(self, sha: str) -> Path:
        return self.cache / "cas" / sha[:2] / sha

    def _tmp_path(self) -> Path:
        tmpdir = self.cache / "tmp"
        tmpdir.mkdir(parents=True, exist_ok=True)
        return tmpdir / f"{os.getpid()}-{threading.get_ident()}-{next(_TMP_SEQ)}.partial"

    @staticmethod
    def _hash_file(p: Path, size: int) -> tuple[str, str] | None:
        """(sha256, git blob sha1) of `p` if it holds exactly `size` bytes, else None. An unreadable existing object
        propagates (a genuine filesystem failure)."""
        try:
            if p.stat().st_size != size:
                return None
        except FileNotFoundError:
            return None
        h, g = hashlib.sha256(), git_blob_sha1_init(size)
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
                g.update(b)
        return h.hexdigest(), g.hexdigest()

    def cached(self, path: str, expected_sha256: str | None = None) -> dict | None:
        """{sha256, bytes} when `path` may be reused: its tree entry (from the configured authority) and index entry
        are well-formed and agree, and the CAS object's bytes match both (size, SHA-256, git blob id or LFS SHA-256)
        and any authoritative explicit SHA-256. Anything missing, malformed or contradictory is not reusable."""
        with self._lock:
            e, t = self._index.get(path), self._tree.get(path)
            unlisted = self.authority == "live" and path not in self._rs.authenticated
        if unlisted:          # live authority: a retained identity is never reused before this process listed it
            return None
        if not (_well_formed_index_entry(e) and _well_formed_tree_entry(t)):
            return None
        if e["sha256"] in _tombstones(self._cs):
            return None
        if e["bytes"] != t["size"] or (t.get("lfs_sha256") and e["sha256"] != t["lfs_sha256"]) \
                or (expected_sha256 and e["sha256"] != expected_sha256):
            return None
        got = self._hash_file(self.cas_path(e["sha256"]), t["size"])
        if got is None or got[0] != e["sha256"] or (not t.get("lfs_sha256") and got[1] != t["blob_id"]):
            return None
        return {"sha256": e["sha256"], "bytes": e["bytes"]}

    # ------------------------------------------------------------------ tree (pinned listing)
    def _authenticate(self, paths: list[str], *, force: bool = False) -> None:
        """Re-list (once per process) every path whose RETAINED tree entry would be trusted, whether or not the path is
        indexed: live authority for every reuse; any authority (force) before bytes are downloaded and admitted under a
        retained identity. A retained entry that contradicts the pinned listing, or names a path the revision does not
        list, refuses. Under the offline retained authority a forced listing is a network request and refuses."""
        if self.authority != "live" and not force:
            return
        with self._lock:
            todo = sorted({p for p in paths if p in self._tree and p not in self._rs.authenticated})
        if not todo:
            return
        got = self._list(todo)
        with self._lock:
            for p in todo:
                live = got.get(p)
                if live is None:   # a commit's tree is immutable: a retained entry for an absent path is not evidence
                    _refuse("BUILD_CACHE_CORRUPT", "a retained tree entry names a path the pinned revision does not "
                            "list; the cache is left as found", [{"path": p}])
                if not _well_formed_tree_entry(live):
                    _refuse("BUILD_INPUT_HASH", "the pinned listing returned a malformed identity", [{"path": p}])
                if self._tree[p] != live:
                    _refuse("BUILD_CACHE_CORRUPT", "a retained tree entry contradicts the pinned revision's listing; "
                            "the cache is left as found", [{"path": p}])
                self._rs.authenticated.add(p)

    def tree(self, paths: list[str]) -> dict[str, dict]:
        """Size and object ids of `paths` at the pinned revision (only missing entries are listed). Entries listed now
        are live-authenticated; retained ones are authenticated by `_authenticate` before any reuse."""
        with self._lock:
            missing = sorted({p for p in paths if p not in self._tree})
        if missing:
            got = self._list(missing)
            with self._lock:
                for p in missing:
                    if p in got:
                        if not _well_formed_tree_entry(got[p]):
                            _refuse("BUILD_INPUT_HASH", "the pinned listing returned a malformed identity", [{"path": p}])
                        self._tree[p] = got[p]
                        self._rs.authenticated.add(p)
            self._save()
        self._authenticate(paths)   # live authority: retained (e.g. merged) entries are listed before they are returned
        with self._lock:
            return {p: self._tree[p] for p in paths if p in self._tree}

    def _list_prefix_live(self, key: str, prefix: str) -> dict:
        if self._lister is not None:
            return self._lister([key])
        _install_hub_client(self.transfer.timeout_seconds)
        from huggingface_hub import HfApi
        for attempt in range(self.transfer.retries + 1):   # same bounded retries with backoff as _list
            found = {}
            try:
                for e in HfApi().list_repo_tree(self.repo, path_in_repo=prefix.rstrip("/"), recursive=True,
                                                repo_type="dataset", revision=self.revision):
                    if getattr(e, "blob_id", None) is not None and getattr(e, "size", None) is not None:
                        lfs = getattr(e, "lfs", None)
                        found[e.path] = {"size": int(e.size), "blob_id": e.blob_id, "lfs_sha256": lfs.sha256 if lfs else None}
                self.stats.requests += 1
                return found
            except Exception as exc:
                if _absent_entry(exc):
                    self.stats.requests += 1
                    return {}   # an absent folder is an empty listing, not a network failure
                if attempt == self.transfer.retries:
                    _refuse("BUILD_FETCH_FAILED", f"listing failed at the pinned revision: {type(exc).__name__}")
                self.stats.retries += 1
                time.sleep(min(30, 2 ** attempt))
        return {}   # pragma: no cover

    def list_prefix(self, prefix: str) -> list[str]:
        """Every file path under `prefix/` at the pinned revision. A retained prefix record is re-listed (live
        authority, once per process) and must agree entry by entry; under the retained authority it must be complete
        (every listed file has a well-formed tree entry)."""
        key = f"prefix:{prefix.rstrip('/')}/"
        with self._lock:
            have = self._tree.get(key)
            fresh = have is None or (self.authority == "live" and key not in self._rs.authenticated)
        if fresh:
            found = {p: v for p, v in self._list_prefix_live(key, prefix).items() if not p.startswith("prefix:")}
            for p, v in found.items():
                if not _well_formed_tree_entry(v):
                    _refuse("BUILD_INPUT_HASH", "the pinned listing returned a malformed identity", [{"path": p}])
            rec = {"files": sorted(found)}
            with self._lock:
                if have is not None and have != rec:
                    _refuse("BUILD_CACHE_CORRUPT", "a retained prefix listing contradicts the pinned revision's listing; "
                            "the cache is left as found", [{"prefix": key}])
                _refuse_unlisted(self._tree, key, rec["files"])   # retained entries the live listing does not name
                for p, v in found.items():
                    if p in self._tree and self._tree[p] != v:
                        _refuse("BUILD_CACHE_CORRUPT", "a retained tree entry contradicts the pinned revision's "
                                "listing; the cache is left as found", [{"path": p}])
                    self._tree[p] = v
                    self._rs.authenticated.add(p)
                self._tree[key] = rec
                self._rs.authenticated.add(key)
                changed = have is None
            if changed:
                self._save()
        with self._lock:
            rec = self._tree[key]
            files = rec.get("files") if isinstance(rec, dict) else None
            if not isinstance(files, list) or not all(isinstance(p, str) and _well_formed_tree_entry(self._tree.get(p))
                                                      for p in files):
                _refuse("BUILD_CACHE_CORRUPT", "a retained prefix listing is malformed or incomplete; it is left as "
                        "found", [{"prefix": key}])
            _refuse_unlisted(self._tree, key, files)
            return list(files)

    def _list(self, paths: list[str]) -> dict[str, dict]:
        if self._lister is not None:
            return self._lister(paths)
        _install_hub_client(self.transfer.timeout_seconds)
        from huggingface_hub import HfApi
        api = HfApi()
        out = {}
        for i in range(0, len(paths), 200):
            chunk = paths[i:i + 200]
            for attempt in range(self.transfer.retries + 1):
                try:
                    infos = api.get_paths_info(self.repo, chunk, repo_type="dataset", revision=self.revision, expand=False)
                    self.stats.requests += 1
                    break
                except Exception as exc:   # network error: bounded retries with backoff, then refuse
                    if attempt == self.transfer.retries:
                        _refuse("BUILD_FETCH_FAILED", f"tree listing failed at the pinned revision: {type(exc).__name__}")
                    self.stats.retries += 1
                    time.sleep(min(30, 2 ** attempt))
            for info in infos:
                if getattr(info, "blob_id", None) is None:   # a folder
                    continue
                lfs = getattr(info, "lfs", None)
                out[info.path] = {"size": int(info.size), "blob_id": info.blob_id,
                                  "lfs_sha256": (lfs.sha256 if lfs is not None else None)}
        return out

    # ------------------------------------------------------------------ download
    def _open(self, path: str):
        if self._opener is not None:
            yield from self._opener(path)
            return
        from huggingface_hub import hf_hub_url
        from huggingface_hub.utils import build_hf_headers
        url = hf_hub_url(self.repo, path, repo_type="dataset", revision=self.revision)
        c = getattr(self._local, "client", None)
        if c is None:   # one keep-alive client per worker thread (TLS set-up per file dominated small transfers)
            c = self._local.client = _default_client(self.transfer.timeout_seconds)
        with c.stream("GET", url, headers=build_hf_headers()) as r:
            self.stats.requests += 1
            if r.status_code != 200:
                raise IOError(f"HTTP {r.status_code}")
            yield from r.iter_bytes(CHUNK)

    def _free_disk_ok(self) -> bool:
        try:
            return shutil.disk_usage(self.cache).free >= self.transfer.min_free_disk_bytes
        except OSError:
            return False

    def _download(self, path: str, entry: dict, expected_sha256: str | None, register=None, doc_id: str | None = None) -> dict | None:
        """Download, verify against the pinned tree and any manifest SHA-256, screen the verified actual SHA-256
        against the register, then publish and index. Returns None (nothing published or indexed) when denied.
        The identity verified against must be the one this process listed live for `path` (integrity boundary
        closure 1): anything else refuses BUILD_CACHE_CORRUPT before a byte is requested."""
        with self._lock:
            if path not in self._rs.authenticated or self._tree.get(path) != entry:
                _refuse("BUILD_CACHE_CORRUPT", "a download would be verified against a tree identity this process has "
                        "not listed live; nothing was downloaded", [{"path": path}])
        tmp = self._tmp_path()
        last = None
        try:
            for attempt in range(self.transfer.retries + 1):
                if not self._free_disk_ok():
                    _refuse("BUILD_DISK_FLOOR", "free disk on the cache volume is below the configured floor; fetch paused")
                sha, sha1, n = hashlib.sha256(), git_blob_sha1_init(entry["size"]), 0
                try:
                    with open(tmp, "wb") as fh:
                        for chunk in self._open(path):
                            self._rate.take(len(chunk))
                            fh.write(chunk)
                            sha.update(chunk)
                            sha1.update(chunk)
                            n += len(chunk)
                        fh.flush()
                        os.fsync(fh.fileno())
                    break
                except BuildRefused:
                    raise
                except Exception as exc:   # timeouts, 5xx, resets: exponential backoff, give up after `retries`
                    last = exc
                    self.stats.retries += 1
                    tmp.unlink(missing_ok=True)
                    if attempt == self.transfer.retries:
                        with self._lock:
                            self.stats.log.append({"path": path, "status": "FAILED", "bytes": 0})
                        _refuse("BUILD_FETCH_FAILED", f"download failed after {attempt + 1} attempts: {type(last).__name__}")
                    time.sleep(min(60, 2 ** attempt))
            got = sha.hexdigest()
            ok = n == entry["size"] and (got == entry["lfs_sha256"] if entry.get("lfs_sha256") else sha1.hexdigest() == entry["blob_id"])
            if not ok or (expected_sha256 and got != expected_sha256):
                with self._lock:
                    self.stats.log.append({"path": path, "status": "HASH_MISMATCH", "bytes": n})
                _refuse("BUILD_INPUT_HASH", "downloaded bytes do not match the pinned tree object or the manifest sha256",
                        [{"path": path}])
            if register is not None and register.is_restricted(sha256=got, doc_id=doc_id, path=path):
                self._deny(got, register)   # screened before publication: never a shared object or index entry
                return None
            # published, re-verified and indexed in one object-locked transaction (tombstone checked inside it)
            self._publish(tmp, got, n, path, admit={"sha256": got, "bytes": n})
        finally:
            tmp.unlink(missing_ok=True)
        with self._lock:
            self.stats.downloaded_files += 1
            self.stats.downloaded_bytes += n
            self.stats.log.append({"path": path, "status": "OK", "bytes": n})
        return {"sha256": got, "bytes": n}

    # ------------------------------------------------------------------ restricted content
    def _deny(self, sha: str, register) -> None:
        """Count a denial; when the register restricts the content itself (SHA-256), quarantine the object."""
        with self._lock:
            self.stats.restricted_skipped += 1
        if register.is_restricted(sha256=sha):
            try:
                self.quarantine(sha)
            except BuildRefused as exc:
                if exc.code != "BUILD_CACHE_LOCKED":
                    raise
                with self._lock:   # delivery is denied regardless; the owning writer quarantines on its next screen
                    self.stats.log.append({"path": None, "status": "QUARANTINE_PENDING", "bytes": 0})

    def quarantine(self, sha: str) -> bool:
        """Remove content `sha` from usable cache state without destroying it. The durable tombstone (a ledger line
        naming the SHA-256) is written FIRST, so every later writer of any instance or process prunes the aliases on its
        next save and no reuse, read or re-publication admits the content again; then the object (if present) is moved
        to <cache>/quarantine/<sha> (its remaining hard-link count, e.g. staged build copies, is recorded) and every
        index alias of it, in every loaded (repository, revision) and every index file, is dropped. Returns True when an
        object was moved. Needs writer ownership."""
        claim_cache(self.cache)
        moved = False
        with self._cs.object_lock(sha), self._lock:   # lock order everywhere: object lock, then cache lock
            qdir = self.cache / "quarantine"
            qdir.mkdir(parents=True, exist_ok=True)
            src = self.cas_path(sha)
            links = None
            try:
                links = src.stat().st_nlink - 1 if src.exists() else None
            except OSError:
                links = None
            dst = qdir / sha
            if dst.exists():
                dst = qdir / f"{sha}.{os.getpid()}-{next(_TMP_SEQ)}"
            if src.exists() or sha not in _tombstones(self._cs):   # an existing tombstone is not repeated
                rec = {"sha256": sha, "object": dst.name if src.exists() else None, "other_hard_links": links,
                       "reason": "RESTRICTED_SHA256", "action": "moved out of usable cache state; awaiting authorised cleanup"}
                _append_ledger(qdir, rec)
            if src.exists():
                os.replace(src, dst)
                moved = True
            tomb = _tombstones(self._cs)
            index_dir = self.cache / "index"
            files = {f for f in index_dir.rglob("*.json")} if index_dir.is_dir() else set()
            loaded = {rs.index_file: rs for rs in self._cs.revs.values()}
            for f in sorted(files | set(loaded)):
                rs = loaded.get(f)
                idx = rs.index if rs is not None else _load_json(f)
                if _prune_tombstoned(idx, tomb):
                    write_atomic(f, json.dumps(idx, sort_keys=True, indent=0).encode())
        return moved

    def _refuse_tombstoned(self, sha: str, path: str) -> None:
        """Quarantined content is never re-admitted automatically (only separately authorised cleanup can)."""
        if sha in _tombstones(self._cs):
            with self._lock:
                self.stats.log.append({"path": path, "status": "QUARANTINED_CONTENT", "bytes": 0})
            _refuse("BUILD_CACHE_QUARANTINED", "content quarantined in this cache is not re-admitted automatically; "
                    "authorised cleanup is required first", [{"path": path}])

    # ------------------------------------------------------------------ CAS publication
    def _object_lock(self, sha: str) -> threading.Lock:
        return self._cs.object_lock(sha)

    @staticmethod
    def _object_state(p: Path, size: int, sha: str) -> str:
        """ABSENT, VALID (exact size and SHA-256) or INVALID. An object that exists but cannot be read is a genuine
        filesystem failure and propagates (the caller refuses)."""
        try:
            if p.stat().st_size != size:
                return "INVALID"
        except FileNotFoundError:
            return "ABSENT"
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        return "VALID" if h.hexdigest() == sha else "INVALID"

    def _publish(self, tmp: Path, sha: str, size: int, path: str, admit: dict | None = None) -> None:
        """Publish verified bytes `tmp` as CAS object `sha` (the only way an object enters the CAS). Serialised per
        content hash across every instance on the cache; a later publisher finds the object present and verifies it
        instead of renaming. An existing object is accepted only at the exact size and SHA-256; one that differs is left
        untouched and refuses (BUILD_CACHE_CORRUPT), never repaired. A rename or read failure refuses
        (BUILD_CACHE_PUBLISH_FAILED); no error is retried or treated as success. The object is re-verified before the
        caller indexes it. The temporary file is removed in every outcome.

        Transaction boundary (integrity boundary closure, 2026-12-14): the tombstone check, the publication, the
        re-verification and the index admission of `admit` for `path` all happen under the per-content-hash lock that
        quarantine() also takes first. A quarantine therefore either precedes the publication (which then refuses
        BUILD_CACHE_QUARANTINED) or follows the admission (and prunes it); it can never land between them."""
        claim_cache(self.cache)
        dst = self.cas_path(sha)
        try:
            with self._object_lock(sha):
                self._refuse_tombstoned(sha, path)
                try:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    state = self._object_state(dst, size, sha)
                    if state == "ABSENT":
                        os.replace(tmp, dst)
                        state = self._object_state(dst, size, sha)
                except OSError as exc:
                    with self._lock:
                        self.stats.log.append({"path": path, "status": "PUBLISH_FAILED", "bytes": size})
                    _refuse("BUILD_CACHE_PUBLISH_FAILED",
                            f"a verified download could not be published into the cache: {type(exc).__name__}",
                            [{"path": path}])
                if state != "VALID":
                    with self._lock:
                        self.stats.log.append({"path": path, "status": "CACHE_CORRUPT", "bytes": size})
                    _refuse("BUILD_CACHE_CORRUPT", "a content-addressed cache object does not match its size and sha256; "
                            "it is left as found for inspection and the cache is not repaired automatically",
                            [{"path": path}])
                if admit is not None:
                    with self._lock:
                        self._index[path] = admit
        finally:
            tmp.unlink(missing_ok=True)

    def publish_member(self, path: str, data: bytes, sha: str, register=None) -> bool:
        """Place one authenticated archive member (receipt) in the CAS through the ordinary contract. The caller has
        verified the canonical envelope and receipt list; this re-checks the member bytes against their listed SHA-256,
        applies the register (path and actual SHA-256; a SHA match quarantines any existing object), accepts an existing
        object only when it verifies (no write, no ownership needed), refuses a corrupt one (never rewritten) and
        otherwise publishes under writer ownership (a non-owner refuses BUILD_CACHE_LOCKED before writing).
        Returns False when the register denies the member."""
        if hashlib.sha256(data).hexdigest() != sha:
            _refuse("BUILD_INPUT_HASH", "an archive member does not hash to its authenticated receipt-list entry",
                    [{"path": path}])
        if register is not None and register.is_restricted(sha256=sha, path=path):
            self._deny(sha, register)
            return False
        dst = self.cas_path(sha)
        with self._object_lock(sha):     # tombstone check under the lock quarantine() takes first
            self._refuse_tombstoned(sha, path)
            state = self._object_state(dst, len(data), sha)
        if state == "VALID":
            return True
        if state == "INVALID":
            _refuse("BUILD_CACHE_CORRUPT", "a content-addressed cache object does not match its size and sha256; it is "
                    "left as found for inspection and the cache is not repaired automatically", [{"path": path}])
        claim_cache(self.cache)
        tmp = self._tmp_path()
        try:
            with open(tmp, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            _refuse("BUILD_CACHE_PUBLISH_FAILED", f"an archive member could not be staged: {type(exc).__name__}",
                    [{"path": path}])
        self._publish(tmp, sha, len(data), path)
        return True

    def fetch(self, paths: list[str], *, expected_sha256: dict[str, str] | None = None, register=None,
              doc_ids: dict[str, str] | None = None) -> dict[str, dict]:
        """Fetch and verify `paths`. Returns {path: {sha256, bytes}} for every path fetched or reused; restricted paths
        are skipped (counted in stats.restricted_skipped) and absent from the result. A path absent from the pinned
        tree refuses (BUILD_INPUT_MISSING)."""
        expected_sha256 = expected_sha256 or {}
        doc_ids = doc_ids or {}
        t0 = time.perf_counter()
        out: dict[str, dict] = {}
        todo = []
        wanted = []
        for p in sorted(set(paths)):
            exp = expected_sha256.get(p)
            if exp is not None and not (isinstance(exp, str) and HEX64.fullmatch(exp)):
                _refuse("BUILD_INPUT_HASH", "an authoritative sha256 for a requested path is malformed", [{"path": p}])
            if register is not None and register.is_restricted(sha256=exp, doc_id=doc_ids.get(p), path=p):
                with self._lock:
                    self.stats.restricted_skipped += 1
                if exp and register.is_restricted(sha256=exp):
                    with self._lock:
                        held = any(isinstance(e, dict) and e.get("sha256") == exp for e in self._index.values())
                    if held or self.cas_path(exp).exists():
                        self.quarantine(exp)
                continue
            wanted.append(p)
        self._authenticate(wanted)   # every retained tree entry, indexed or not (residual corrective 1)
        for p in wanted:
            self._authenticate([p])  # an entry merged from disk since (another instance's construction) is listed too
            c = self.cached(p, expected_sha256.get(p))
            if c is not None:
                if register is not None and register.is_restricted(sha256=c["sha256"], doc_id=doc_ids.get(p), path=p):
                    self._deny(c["sha256"], register)    # warm reuse is screened like a download
                    continue
                out[p] = c
                with self._lock:
                    self.stats.reused_files += 1
                    self.stats.reused_bytes += c["bytes"]
                continue
            todo.append(p)
        if todo:
            # a path to be downloaded is admitted only under a tree identity listed live by this process: a retained
            # entry without an index entry is authenticated here too (never trusted because the index lacks it)
            self._authenticate(todo, force=True)
            claim_cache(self.cache)   # before any listing write, download or publication
            # Taking ownership merges what other writers saved meanwhile. Every retained identity the download will be
            # verified against is authenticated AFTER that merge (integrity boundary closure 1): a merged entry is
            # never trusted because it arrived with the ownership claim.
            self._authenticate(todo, force=True)
            tree = self.tree(todo)
            absent = [p for p in todo if p not in tree]
            if absent:
                _refuse("BUILD_INPUT_MISSING", f"{len(absent)} requested file(s) are not in the pinned revision", [{"path": p} for p in absent[:20]])
            final = []
            for p in todo:
                lfs = tree[p].get("lfs_sha256")
                if register is not None and lfs and register.is_restricted(sha256=lfs, doc_id=doc_ids.get(p), path=p):
                    self._deny(lfs, register)   # counts; quarantines only on a SHA-256 restriction
                    continue
                if lfs and expected_sha256.get(p) and lfs != expected_sha256[p]:
                    _refuse("BUILD_INPUT_HASH", "the pinned tree's LFS sha256 differs from the manifest sha256", [{"path": p}])
                final.append(p)
            try:
                with ThreadPoolExecutor(max_workers=max(1, self.transfer.max_workers)) as ex:
                    results = list(ex.map(lambda p: (p, self._download(p, tree[p], expected_sha256.get(p), register,
                                                                       doc_ids.get(p))), final))
            finally:
                self._save()
            for p, r in results:
                if r is not None:
                    out[p] = r
        tomb = _tombstones(self._cs)
        late = sorted(p for p, r in out.items() if r["sha256"] in tomb)
        if late:   # quarantined while this fetch ran: never returned as usable content
            _refuse("BUILD_CACHE_QUARANTINED", "content was quarantined while it was being fetched; it is not returned",
                    [{"path": p} for p in late[:20]])
        self.stats.seconds += time.perf_counter() - t0
        return out

    def read(self, path: str) -> bytes:
        """The verified bytes of an indexed path (re-verified here: the byte-consumption boundary)."""
        with self._lock:
            e = self._index[path]
        if e["sha256"] in _tombstones(self._cs):
            _refuse("BUILD_CACHE_QUARANTINED", "an indexed object has been quarantined; it is not readable",
                    [{"path": path}])
        data = self.cas_path(e["sha256"]).read_bytes()
        if len(data) != e["bytes"] or hashlib.sha256(data).hexdigest() != e["sha256"]:
            _refuse("BUILD_CACHE_CORRUPT", "a cached object no longer matches its index entry; it is left as found",
                    [{"path": path}])
        return data
