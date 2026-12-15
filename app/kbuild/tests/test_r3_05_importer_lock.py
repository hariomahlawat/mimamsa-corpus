"""C16 round 3 (PR #101 review 6209434212, R3-05): the single-importer exclusion (C16-RR-02) on every site and platform
the importer accepts.

Before the fix:
  (a) `_guarded` took the importer lock only when the site root already existed, so an import into a root that did not
      exist yet ran with no importer lock at all (two such imports were not excluded);
  (b) on a POSIX platform without open-file-description (OFD) locks the lock silently fell back to a classic
      fcntl/lockf lock, which belongs to the whole process and is dropped when the process closes ANY descriptor of the
      same file (e.g. the site-operation lock on SITE_OPERATION.lock), so the importer lock could vanish mid-import.
Now the importer creates the site root and takes the importer lock before anything else, and a platform without OFD
locks (or Windows byte-range locks) is refused (SITE_LOCK_UNSUPPORTED) instead of falling back.

No timing: the import body is replaced by a probe that runs exactly where the import would run, and the probe asks a
separate process whether the importer lock is held."""
from __future__ import annotations

import subprocess
import sys
import textwrap
import types
from pathlib import Path

import mimamsa_importer.importer as imp
from mimamsa_importer import siteops

_PROBE = textwrap.dedent("""
    import sys
    path, offset = sys.argv[1], int(sys.argv[2])
    fh = open(path, "r+b")
    fh.seek(offset)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl, struct
            arg = struct.pack("hhxxxxqqixxxx", fcntl.F_WRLCK, 0, offset, 1, 0)
            fcntl.fcntl(fh.fileno(), getattr(fcntl, "F_OFD_SETLK", fcntl.F_SETLK), arg)
        print("free")
    except OSError:
        print("held")
""")


def _importer_lock_held(site: Path) -> bool:
    lock = site / siteops.LOCK_FILE
    if not lock.exists():
        return False
    return subprocess.run([sys.executable, "-I", "-c", _PROBE, str(lock), str(siteops.IMPORTER_OFFSET)],
                          capture_output=True, text=True, check=True).stdout.strip() == "held"


def test_r3_05_an_import_into_a_site_root_that_does_not_exist_yet_holds_the_importer_lock(tmp_path, monkeypatch):
    site = tmp_path / "new" / "site"
    assert not site.exists()
    seen = []

    def body(bundle, s, kw, base_bundle, delta_base, work_dir):   # runs exactly where the import runs
        seen.append(_importer_lock_held(Path(s)))
        return imp.ImportResult(release_id=None, activated=False)
    monkeypatch.setattr(imp, "_guarded_locked", body)
    imp._guarded(tmp_path / "bundle", site, {}, None, "active", None)
    assert seen == [True], "the import ran without the single-importer lock"
    assert site.is_dir()
    assert not _importer_lock_held(site)                            # released after the import


def test_r3_05_a_platform_without_ofd_or_windows_locks_is_refused_before_anything_is_written(tmp_path, monkeypatch):
    site = tmp_path / "site"
    ran = []
    monkeypatch.setattr(imp, "_guarded_locked", lambda *a: ran.append(1) or imp.ImportResult(release_id=None, activated=False))
    monkeypatch.setattr(siteops, "lock_support", lambda: None, raising=False)
    r = imp._guarded(tmp_path / "bundle", site, {}, None, "active", None)
    assert not ran, "the import ran on a platform whose locks cannot exclude a second importer"
    assert any("SITE_LOCK_UNSUPPORTED" in x for x in r.refused_reasons), r.refused_reasons
    assert not site.exists()                                        # nothing at all was written


def test_r3_05_the_posix_lock_never_falls_back_to_a_process_wide_classic_lock(tmp_path, monkeypatch):
    calls = []
    fake = types.ModuleType("fcntl")                                # a POSIX fcntl without F_OFD_SETLK (e.g. macOS)
    fake.LOCK_EX, fake.LOCK_NB, fake.LOCK_UN, fake.F_WRLCK, fake.F_UNLCK, fake.F_SETLK = 2, 4, 8, 1, 2, 6
    fake.lockf = lambda *a: calls.append(("lockf", a))
    fake.fcntl = lambda *a: calls.append(("fcntl", a))
    monkeypatch.setitem(sys.modules, "fcntl", fake)
    with open(tmp_path / siteops.LOCK_FILE, "a+b") as fh:
        try:
            siteops._posix_lock(fh, True, siteops.IMPORTER_OFFSET)
            refused = False
        except Exception as exc:                                    # noqa: BLE001 (the refusal type is asserted below)
            refused = "SITE_LOCK_UNSUPPORTED" in str(exc)
    assert not calls, f"fell back to a classic lock: {calls}"
    assert refused
