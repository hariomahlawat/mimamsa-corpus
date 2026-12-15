"""C16-IR101-03: DELTA import vs retention (prune) and activation, coordinated through the site-operation protocol
(mimamsa_importer/siteops.py; C# Mimamsa.Core.Activation.SiteOperations).

Barrier-controlled: the importer is stopped at a crash-point hook after it has checked its base (D1-D3) and rebuilt the
full state, and the other site operation runs there. Before the fix the delta was published although its base had been
pruned, or was no longer ACTIVE under the "active" policy; nothing told a pruner that an import was reading the base.
Now the base is reserved durably before it is read, a live reservation is visible to other processes, and the base is
re-checked under the site-operation lock immediately before the publish rename."""
from __future__ import annotations

import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from test_s4_delta import _imp, _rid, _site, _tree, releases  # noqa: F401  (module fixture re-used)

import mimamsa_importer.importer as imp

BARRIER = "delta_after_state_validated"   # D1-D3 passed, state rebuilt and verified, nothing published yet


def _staged_base_site(releases, tmp: Path) -> Path:
    """G1 active, G2 imported FULL and staged (never activated): the base of the G3 delta under policy "retained"."""
    site = _site(tmp / "site")
    assert _imp(releases, "G1", site).activated
    assert _imp(releases, "G2", site, stage_only=True).staged
    return site


def _at(monkeypatch, point, action):
    def hook(name):
        if name == point:
            action()
    monkeypatch.setattr(imp, "_crashpoint", hook)


def _published(site: Path, rid: str) -> bool:
    return (site / "generations" / rid).exists()


# ---------------------------------------------------------------- reproductions (also run against the pre-fix code)

def test_a_base_pruned_while_the_delta_is_applied_is_never_published_over(releases, tmp_path, monkeypatch):
    site = _staged_base_site(releases, tmp_path)
    g2, g3 = _rid(releases["G2"]), _rid(releases["G3"])
    _at(monkeypatch, BARRIER, lambda: shutil.rmtree(site / "generations" / g2))   # a prune that removed the base
    r = _imp(releases, "G3d", site, base_bundle=releases["G2"], delta_base="retained", stage_only=True)
    assert not r.staged and not _published(site, g3), "a delta was published whose base is no longer on the site"
    assert "C16_DELTA_BASE_NOT_RETAINED" in r.contract_errors


def test_a_base_switched_away_from_ACTIVE_while_the_delta_is_applied_is_refused_under_policy_active(releases, tmp_path, monkeypatch):
    site = _site(tmp_path / "site")
    assert _imp(releases, "G1", site).activated
    assert _imp(releases, "G3", site, stage_only=True).staged
    g2, g3 = _rid(releases["G2"]), _rid(releases["G3"])
    _at(monkeypatch, BARRIER, lambda: (site / "ACTIVE").write_text(g3, encoding="utf-8"))   # an activation switched ACTIVE
    r = _imp(releases, "G2d", site, base_bundle=releases["G1"], delta_base="active", stage_only=True)
    assert not r.staged and not _published(site, g2), "a delta was published although its base is no longer ACTIVE"
    assert "C16_DELTA_BASE_NOT_ACTIVE" in r.contract_errors


# ---------------------------------------------------------------- the protocol (cross-process checks via a subprocess)

_HOLDER = textwrap.dedent("""
    import sys, time
    path, offset = sys.argv[1], 1 << 30
    fh = open(path, "a+b")
    fh.seek(offset)
    if sys.platform == "win32":
        import msvcrt
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.lockf(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB, 1, offset)
    print("locked", flush=True)
    sys.stdin.readline()
""")

_PROBE = textwrap.dedent("""
    import sys
    path, offset = sys.argv[1], 1 << 30
    fh = open(path, "r+b")
    fh.seek(offset)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.lockf(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB, 1, offset)
        print("free")
    except OSError:
        print("held")
""")


def _held_by_another_process(path: Path) -> bool:
    return subprocess.run([sys.executable, "-I", "-c", _PROBE, str(path)], capture_output=True, text=True, check=True).stdout.strip() == "held"


class _Holder:
    def __init__(self, path: Path):
        self.p = subprocess.Popen([sys.executable, "-I", "-c", _HOLDER, str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        assert self.p.stdout.readline().strip() == "locked"

    def close(self):
        self.p.stdin.write("\n")
        self.p.stdin.flush()
        self.p.wait(10)


def test_the_base_is_reserved_durably_and_visibly_while_it_is_read_and_released_at_publish(releases, tmp_path, monkeypatch):
    from mimamsa_importer import siteops
    site = _staged_base_site(releases, tmp_path)
    g2, g3 = _rid(releases["G2"]), _rid(releases["G3"])
    seen = {}

    def look():
        res = site / siteops.RESERVATIONS_DIR / f"{g3}.json"
        import json
        seen["record"] = json.loads(res.read_text(encoding="utf-8"))
        seen["alive"] = _held_by_another_process(res)            # what the activation tool's Prune sees
    _at(monkeypatch, "delta_after_apply", look)
    r = _imp(releases, "G3d", site, base_bundle=releases["G2"], delta_base="retained", stage_only=True)
    assert r.staged, r.refused_reasons
    assert seen["record"]["record_kind"] == "import_reservation" and seen["record"]["base_release_id"] == g2
    assert seen["alive"] is True
    assert list((site / siteops.RESERVATIONS_DIR).iterdir()) == []   # released at publish
    assert not _held_by_another_process(site / siteops.LOCK_FILE)


def test_a_publish_is_refused_while_another_site_operation_holds_the_lock(releases, tmp_path, monkeypatch):
    from mimamsa_importer import siteops
    site = _staged_base_site(releases, tmp_path)
    g3 = _rid(releases["G3"])
    monkeypatch.setattr(siteops, "TIMEOUT_SECONDS", 0.3)
    holder = {}
    _at(monkeypatch, BARRIER, lambda: holder.setdefault("h", _Holder(site / siteops.LOCK_FILE)))   # e.g. a running Prune
    try:
        r = _imp(releases, "G3d", site, base_bundle=releases["G2"], delta_base="retained", stage_only=True)
    finally:
        holder["h"].close()
    assert not r.staged and not _published(site, g3) and "SITE_OPERATION_CONTENDED" in r.contract_errors
    assert any(p.name.startswith(f"tmp-{g3}") for p in (site / "quarantine" / "generations").iterdir())   # kept, unserved
    # C16-RR-02: the release needs the site lock, which the other operation still held: the reservation's owner lock was
    # dropped and its record left ABANDONED (never unlinked outside the lock); the next site operation recovers it
    left = list((site / siteops.RESERVATIONS_DIR).iterdir())
    assert all(not _held_by_another_process(p) for p in left)
    with siteops.site_lock(site):
        siteops.recover_abandoned(site)
    assert list((site / siteops.RESERVATIONS_DIR).iterdir()) == []


def test_a_concurrent_import_of_the_same_release_is_refused_and_an_abandoned_reservation_is_recovered(releases, tmp_path):
    from mimamsa_importer import siteops
    site = _staged_base_site(releases, tmp_path)
    g2, g3 = _rid(releases["G2"]), _rid(releases["G3"])
    res = site / siteops.RESERVATIONS_DIR / f"{g3}.json"
    res.parent.mkdir(parents=True, exist_ok=True)
    res.write_text('{"record_kind": "import_reservation", "release_id": "%s", "base_release_id": "%s"}' % (g3, g2), encoding="utf-8")
    h = _Holder(res)                                              # another importer of G3 is alive
    try:
        before = _tree(site / "generations")
        r = _imp(releases, "G3d", site, base_bundle=releases["G2"], delta_base="retained", stage_only=True)
        assert not r.staged and any("SITE_OPERATION_CONTENDED" in x for x in r.refused_reasons)
        assert _tree(site / "generations") == before and res.exists()
    finally:
        h.close()                                                 # ... and dies: its reservation is abandoned
    r = _imp(releases, "G3d", site, base_bundle=releases["G2"], delta_base="retained", stage_only=True)
    assert r.staged, r.refused_reasons
    assert [p.name.split(".json")[0] for p in (site / "quarantine" / siteops.RESERVATIONS_DIR).iterdir()] == [g3]   # moved, not deleted
