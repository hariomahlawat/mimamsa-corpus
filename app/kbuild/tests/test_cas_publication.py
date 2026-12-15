"""CAS publication under concurrency and interruption (proposal draft, Stage 2 reproduction attempt 1 crash of
12 Dec 2026: two workers fetched byte-identical corpus files and the second `os.replace` onto the just-published object
was refused by Windows after an unlocked `dst.exists()` check).

Every test is deterministic: no network, no timing assumption. Windows rename semantics (a rename onto an existing,
still-open target is refused with WinError 5) are emulated so the race reproduces on any platform."""
from __future__ import annotations

import hashlib
import os
import threading
from pathlib import Path

import pytest

from mimamsa_kbuild import hf_fetch
from mimamsa_kbuild.errors import BuildRefused

SAME = b"identical judgment text\n" * 50          # three corpus paths with byte-identical content
OTHER = b"a different document\n" * 40
REAL_REPLACE = hf_fetch.os.replace
FILES = {"data/text/a.txt": SAME, "data/text/b.txt": SAME, "data/text/c.txt": SAME, "data/text/d.txt": OTHER}


def blob_id(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def lister(paths):
    return {p: {"size": len(FILES[p]), "blob_id": blob_id(FILES[p]), "lfs_sha256": None} for p in paths if p in FILES}


def opener(path):
    yield FILES[path]


def repo(tmp_path, workers=2, **kw) -> hf_fetch.PinnedRepo:
    t = hf_fetch.Transfer(max_workers=workers, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0)
    return hf_fetch.PinnedRepo("o/r", "a" * 40, tmp_path / "cache", lister=kw.pop("lister", lister),
                               opener=kw.pop("opener", opener), transfer=t, **kw)


def windows_replace(monkeypatch, parties: int):
    """Emulate Windows: every publisher of the same object reaches the rename before any of them completes it (a
    barrier, so the interleaving that crashed attempt 1 is forced, not hoped for); a rename onto an existing target is
    refused with WinError 5. With a correct implementation only one publisher ever reaches the rename, the barrier
    times out once and the call proceeds. Returns the list of renames performed."""
    real = REAL_REPLACE
    barrier = threading.Barrier(parties, timeout=2)
    gate = threading.Lock()
    calls = []

    def replace(src, dst):
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass
        with gate:
            calls.append(Path(dst).name)
            if Path(dst).exists():
                raise PermissionError(13, "Access is denied", str(src), None, str(dst))
            real(src, dst)
    monkeypatch.setattr(hf_fetch.os, "replace", cas_only(replace))
    return calls


def cas_only(fn):
    """`hf_fetch.os` is the global `os` module: apply a patched rename only to CAS publication, never to the cache's
    own tree/index files (written by fsutil.write_atomic)."""
    real = REAL_REPLACE

    def wrapper(src, dst):
        if Path(dst).parent.parent.name != "cas":
            return real(src, dst)
        return fn(src, dst)
    return wrapper


def on_disk_index(r) -> dict:
    return hf_fetch.PinnedRepo._load(r.index_file)


# ------------------------------------------------------------------ coordinated publication of identical content

def test_identical_content_fetched_concurrently_is_published_once(tmp_path, monkeypatch):
    calls = windows_replace(monkeypatch, parties=3)
    r = repo(tmp_path, workers=3)
    got = r.fetch(sorted(FILES))
    assert set(got) == set(FILES)
    assert calls.count(sha(SAME)) == 1                       # one publication per content hash
    assert r.cas_path(sha(SAME)).read_bytes() == SAME
    idx = on_disk_index(r)
    assert {p: idx[p]["sha256"] for p in FILES} == {p: sha(b) for p, b in FILES.items()}
    assert not list((r.cache / "tmp").glob("*.partial"))      # every temporary file removed


def test_concurrent_fetch_result_is_identical_to_a_sequential_fetch(tmp_path, monkeypatch):
    seq = repo(tmp_path / "s", workers=1).fetch(sorted(FILES))
    windows_replace(monkeypatch, parties=3)
    par = repo(tmp_path / "p", workers=3).fetch(sorted(FILES))
    assert par == seq


# ------------------------------------------------------------------ existing destinations are verified, never trusted

def test_existing_valid_object_without_index_entry_is_verified_and_reused(tmp_path):
    """Interrupted publication: the object was renamed into place but the process died before the index was saved."""
    r = repo(tmp_path)
    dst = r.cas_path(sha(SAME))
    dst.parent.mkdir(parents=True)
    dst.write_bytes(SAME)
    before = dst.stat().st_mtime_ns
    got = r.fetch(["data/text/a.txt"])
    assert got["data/text/a.txt"] == {"sha256": sha(SAME), "bytes": len(SAME)}
    assert dst.stat().st_mtime_ns == before                  # not rewritten
    assert on_disk_index(r)["data/text/a.txt"]["sha256"] == sha(SAME)


@pytest.mark.parametrize("bad", [SAME[:-1], SAME[:-1] + b"X", b""], ids=["truncated", "same-size-corrupt", "empty"])
def test_existing_invalid_object_refuses_and_is_not_repaired_or_indexed(tmp_path, bad):
    r = repo(tmp_path)
    dst = r.cas_path(sha(SAME))
    dst.parent.mkdir(parents=True)
    dst.write_bytes(bad)
    with pytest.raises(BuildRefused) as e:
        r.fetch(["data/text/a.txt"])
    assert e.value.code == "BUILD_CACHE_CORRUPT"
    assert dst.read_bytes() == bad                           # evidence left as found; no silent repair
    assert "data/text/a.txt" not in on_disk_index(r)
    assert not list((r.cache / "tmp").glob("*.partial"))


# ------------------------------------------------------------------ genuine filesystem failures fail closed

def test_publication_failure_without_a_valid_destination_refuses(tmp_path, monkeypatch):
    def denied(src, dst):
        raise PermissionError(13, "Access is denied", str(src), None, str(dst))
    monkeypatch.setattr(hf_fetch.os, "replace", cas_only(denied))
    r = repo(tmp_path)
    with pytest.raises(BuildRefused) as e:
        r.fetch(["data/text/d.txt"])
    assert e.value.code == "BUILD_CACHE_PUBLISH_FAILED"
    assert "data/text/d.txt" not in on_disk_index(r)           # index only after verified publication
    assert not r.cas_path(sha(OTHER)).exists()
    assert not list((r.cache / "tmp").glob("*.partial"))


def test_object_that_does_not_verify_after_publication_refuses(tmp_path, monkeypatch):
    """A rename that 'succeeds' but leaves different bytes (e.g. a filter driver or scanner interfering) is caught by
    re-verifying the published object before indexing."""
    real = REAL_REPLACE

    def mangling(src, dst):
        real(src, dst)
        Path(dst).write_bytes(b"not what was verified")
    monkeypatch.setattr(hf_fetch.os, "replace", cas_only(mangling))
    r = repo(tmp_path)
    with pytest.raises(BuildRefused) as e:
        r.fetch(["data/text/d.txt"])
    assert e.value.code == "BUILD_CACHE_CORRUPT"
    assert "data/text/d.txt" not in on_disk_index(r)


def test_stale_partial_from_an_interrupted_download_is_overwritten_not_published(tmp_path):
    r = repo(tmp_path)
    tmpdir = r.cache / "tmp"
    tmpdir.mkdir(parents=True)
    stale = tmpdir / (hashlib.sha256(f"o/r@{'a' * 40}:data/text/d.txt".encode()).hexdigest() + ".partial")
    stale.write_bytes(b"half a down")
    got = r.fetch(["data/text/d.txt"])
    assert got["data/text/d.txt"]["sha256"] == sha(OTHER)
    assert r.cas_path(sha(OTHER)).read_bytes() == OTHER
    assert not stale.exists()


def test_failed_sibling_does_not_index_unpublished_paths(tmp_path, monkeypatch):
    """One path's publication fails: paths published before it stay indexed (verified), the failing path does not."""
    real = REAL_REPLACE

    def deny_other(src, dst):
        if Path(dst).name == sha(OTHER):
            raise PermissionError(13, "Access is denied", str(src), None, str(dst))
        real(src, dst)
    monkeypatch.setattr(hf_fetch.os, "replace", cas_only(deny_other))
    r = repo(tmp_path, workers=1)
    with pytest.raises(BuildRefused):
        r.fetch(sorted(FILES))
    idx = on_disk_index(r)
    assert "data/text/d.txt" not in idx
    for p in ("data/text/a.txt", "data/text/b.txt", "data/text/c.txt"):
        assert idx[p]["sha256"] == sha(SAME)


# ------------------------------------------------------------------ independent processes sharing one cache

HOLDER = r"""
import sys
sys.path.insert(0, sys.argv[1])
from mimamsa_kbuild import hf_fetch
hf_fetch.claim_cache(sys.argv[2])
import os
print("HELD", os.getpid(), flush=True)
sys.stdin.readline()          # hold the cache until the test closes stdin
"""


def _hold_cache(cache: Path):
    import subprocess
    import sys
    kbuild = Path(hf_fetch.__file__).resolve().parents[1]
    proc = subprocess.Popen([sys.executable, "-B", "-c", HOLDER, str(kbuild), str(cache)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
    line = proc.stdout.readline().split()
    assert line[:1] == ["HELD"]
    proc.holder_pid = int(line[1])   # the interpreter that holds the lock (a venv launcher may sit between)
    return proc


def test_a_second_process_cannot_write_a_cache_another_process_is_writing(tmp_path):
    cache = tmp_path / "cache"
    proc = _hold_cache(cache)
    opened = []

    def tracking(path):
        opened.append(path)
        yield FILES[path]
    try:
        r = repo(tmp_path, opener=tracking)
        with pytest.raises(BuildRefused) as e:
            r.fetch(sorted(FILES))
        assert e.value.code == "BUILD_CACHE_LOCKED"
        assert opened == []                                    # nothing downloaded
        assert not r.index_file.exists() and not r.tree_file.exists() and not (cache / "cas").exists()
    finally:
        proc.stdin.close()
        proc.wait(timeout=30)
    # the holder has exited: the OS released its lock and this process now owns the cache
    got = repo(tmp_path).fetch(sorted(FILES))
    assert set(got) == set(FILES)


def test_one_process_may_open_several_repos_on_one_cache(tmp_path):
    a = repo(tmp_path)
    a.fetch(["data/text/a.txt"])
    b = hf_fetch.PinnedRepo("o/r", "b" * 40, tmp_path / "cache", lister=lister, opener=opener,
                            transfer=hf_fetch.Transfer(max_workers=2, max_bytes_per_second=0, min_free_disk_bytes=0))
    assert set(b.fetch(["data/text/b.txt", "data/text/d.txt"])) == {"data/text/b.txt", "data/text/d.txt"}


READER = r"""
import sys
sys.path.insert(0, sys.argv[1])
from mimamsa_kbuild import hf_fetch
def boom(*a, **k):
    raise AssertionError("network used")
# corrective package 2026-12-14: an offline reader declares the retained tree authority (no network at all); a live
# reader re-lists once per process (LIVE_READER below). Neither needs writer ownership.
r = hf_fetch.PinnedRepo("o/r", "a" * 40, sys.argv[2], lister=boom, opener=boom, authority="retained")
got = r.fetch(sys.argv[3:])
print("READ", len(got), flush=True)
"""

LIVE_READER = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from mimamsa_kbuild import hf_fetch
tree = json.loads(open(sys.argv[3], encoding="utf-8").read())
listed = []
def lister(paths):
    listed.extend(paths)
    return {p: tree[p] for p in paths if p in tree}
def opener(path):
    raise AssertionError("download used")
r = hf_fetch.PinnedRepo("o/r", "a" * 40, sys.argv[2], lister=lister, opener=opener)
got = r.fetch(sys.argv[4:])
assert sorted(listed) == sorted(sys.argv[4:]), listed      # every reused binding re-listed live, once
print("READ", len(got), flush=True)
"""


def test_a_fully_cached_read_by_another_process_needs_no_ownership(tmp_path):
    """This process owns the cache (it wrote it); an independent process that only reads verified entries proceeds."""
    import subprocess
    import sys
    repo(tmp_path).fetch(sorted(FILES))
    kbuild = Path(hf_fetch.__file__).resolve().parents[1]
    out = subprocess.run([sys.executable, "-B", "-c", READER, str(kbuild), str(tmp_path / "cache"), *sorted(FILES)],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == f"READ {len(FILES)}"


def test_a_live_reader_in_another_process_authenticates_every_reuse_without_ownership(tmp_path):
    """Corrective package: live authority re-lists each reused path at the pinned revision (no download), and a
    reader still needs no writer ownership while this process owns the cache."""
    import subprocess
    import sys
    r = repo(tmp_path)
    r.fetch(sorted(FILES))
    kbuild = Path(hf_fetch.__file__).resolve().parents[1]
    out = subprocess.run([sys.executable, "-B", "-c", LIVE_READER, str(kbuild), str(tmp_path / "cache"), str(r.tree_file),
                          *sorted(FILES)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == f"READ {len(FILES)}"


def test_a_killed_writer_releases_the_cache_and_is_recorded_as_the_previous_holder(tmp_path):
    """The holder dies without releasing (kill): the OS drops its lock; the next writer acquires, and the lock file
    still names the dead holder as the previous one until the new holder's record replaces it."""
    import json
    cache = tmp_path / "cache"
    proc = _hold_cache(cache)
    dead_pid = proc.holder_pid
    proc.kill()
    proc.wait(timeout=30)
    assert set(repo(tmp_path).fetch(sorted(FILES))) == set(FILES)
    key = os.path.normcase(str(cache.resolve()))
    lk = hf_fetch._CACHE_OWNERS[key]
    assert lk.stale_recovered and lk.previous["pid"] == dead_pid
    raw = (cache / hf_fetch.CACHE_LOCK_NAME).read_bytes().split(b"\0", 1)[0]
    assert json.loads(raw)["pid"] == os.getpid()


@pytest.mark.parametrize("spelling", ["relative", "dotdot", "case", "junction"])
def test_a_different_build_and_spelling_of_the_same_cache_cannot_bypass_ownership(tmp_path, monkeypatch, spelling):
    """Ownership lives in the cache itself (<cache>/.kbuild-cache.lock), not in a build's output root or in the path
    text: a second process reaching the same cache through another spelling (relative, '..', letter case on Windows,
    a directory junction or symlink) is refused while the holder lives."""
    import os
    import subprocess
    import sys
    cache = tmp_path / "cache"
    cache.mkdir()
    if spelling == "relative":
        monkeypatch.chdir(tmp_path)
        alias = Path("cache")
    elif spelling == "dotdot":
        (tmp_path / "x").mkdir()
        alias = tmp_path / "x" / ".." / "cache"
    elif spelling == "case":
        if os.name != "nt":
            pytest.skip("case-insensitive paths are a Windows property")
        alias = Path(str(cache).upper())
    else:
        alias = tmp_path / "cache-link"
        if os.name == "nt":
            r = subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(cache)], capture_output=True)
            if r.returncode != 0:
                pytest.skip("could not create a directory junction here")
        else:
            os.symlink(cache, alias, target_is_directory=True)
    proc = _hold_cache(cache)
    try:
        t = hf_fetch.Transfer(max_workers=2, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0)
        r = hf_fetch.PinnedRepo("o/r", "a" * 40, alias, lister=lister, opener=opener, transfer=t)
        with pytest.raises(BuildRefused) as e:
            r.fetch(sorted(FILES))
        assert e.value.code == "BUILD_CACHE_LOCKED"
        assert not (cache / "cas").exists() and not (cache / "index").exists()
    finally:
        proc.stdin.close()
        proc.wait(timeout=30)
