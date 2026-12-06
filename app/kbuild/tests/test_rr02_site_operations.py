"""C16 independent re-review (PR #101 review 6208360108): import reservations and concurrent importers (C16-RR-02), and
the effects a late refusal leaves behind (C16-RR-03, C16-IR97-02 conditions (b)/(c)).

RR-02, before the fix:
  (a) a reservation was released (unlock, close) and only then unlinked, outside the site-operation lock. In that window
      another importer of the same release could recover the now-abandoned record and write its own LIVE reservation at
      the same path, which the first importer then unlinked, so Prune no longer saw the live import's base;
  (b) an import's step-0 recovery quarantined every `.tmp-*` generation, including one a concurrently running importer
      was about to publish.
Now an importer holds the site's IMPORTER lock (SITE_OPERATION.lock at offset 2^30 + 1) for the whole import (a second
importer is refused IMPORT_IN_PROGRESS before it touches anything), and a reservation is released under the site lock
only if its record still carries this importer's token.

Late refusal (monotone effects, documented in importer.py): a DELTA refused at the publish step may already have written
verified, content-addressed vault objects and the held-copies / decision index; those are write-once and never change
existing bytes. The ACTIVE generation and every published generation are unchanged, the site keeps serving, the
unpublished generation is quarantined, and the same import succeeds once its conditions hold.

Interleavings are barrier-controlled (hooks, subprocess lock holders), not timing-based."""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from test_s4_delta import _imp, _rid, _site, _tree, releases  # noqa: F401  (module fixture re-used)

import mimamsa_importer.importer as imp
from mimamsa_importer import siteops

_HOLDER = textwrap.dedent("""
    import sys
    path, offset = sys.argv[1], int(sys.argv[2])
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
    path, offset = sys.argv[1], int(sys.argv[2])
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

IMPORTER_OFFSET = (1 << 30) + 1


class _Holder:
    """Another process holding a byte-range lock (as a second importer, or the activation tool, would)."""
    def __init__(self, path: Path, offset: int):
        self.p = subprocess.Popen([sys.executable, "-I", "-c", _HOLDER, str(path), str(offset)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True)
        assert self.p.stdout.readline().strip() == "locked"

    def close(self):
        self.p.stdin.write("\n")
        self.p.stdin.flush()
        self.p.wait(10)


def _held(path: Path, offset: int) -> bool:
    return subprocess.run([sys.executable, "-I", "-c", _PROBE, str(path), str(offset)], capture_output=True, text=True,
                          check=True).stdout.strip() == "held"


# ---------------------------------------------------------------- RR-02 (a): reservation release vs reacquisition

class _HookPath(type(Path())):
    """The reservation path, with a barrier right before the release unlinks it."""
    hook = None

    def unlink(self, *a, **kw):
        h, type(self).hook = type(self).hook, None
        if h is not None:
            h()
        return super().unlink(*a, **kw)


def test_a_released_reservation_never_unlinks_a_live_reservation_of_the_same_release(tmp_path, monkeypatch):
    site = _site(tmp_path / "site")
    monkeypatch.setattr(siteops, "TIMEOUT_SECONDS", 0.3)
    a = siteops.Reservation(site, "R9", "R1").acquire()
    a.path = _HookPath(a.path)
    out = {}

    def second_importer():     # barrier: A has given up its owner lock and is about to unlink
        b = siteops.Reservation(site, "R9", "R1")
        try:
            out["b"] = b.acquire()
        except siteops.SiteOperationContended as exc:
            out["refused"] = str(exc)
    _HookPath.hook = second_importer
    a.release()
    if "b" in out:             # B got its reservation: it must still exist, with B's live owner lock
        assert out["b"].path.exists(), "the first importer unlinked the second importer's LIVE reservation"
        assert _held(out["b"].path, siteops.LOCK_OFFSET)
        out["b"].release()
    else:
        assert "refused" in out
    assert not (site / siteops.RESERVATIONS_DIR / "R9.json").exists()


def test_a_release_leaves_a_reservation_record_that_is_not_its_own(tmp_path):
    site = _site(tmp_path / "site")
    a = siteops.Reservation(site, "R9", "R1").acquire()
    rec = json.loads(a.path.read_text(encoding="utf-8"))
    assert rec["record_kind"] == "import_reservation" and len(rec["token"]) == 32
    other = dict(rec, token="0" * 32)
    a.path.write_text(json.dumps(other), encoding="utf-8")     # (not this importer's record any more)
    a.release()
    assert json.loads(a.path.read_text(encoding="utf-8"))["token"] == "0" * 32


# ---------------------------------------------------------------- RR-02 (b): one importer per site

def test_a_second_importer_is_refused_and_never_touches_a_running_imports_temporary_generation(releases, tmp_path):
    site = _site(tmp_path / "site")
    assert _imp(releases, "G1", site).activated
    live_tmp = site / "generations" / ".tmp-RUNNING"          # another import, about to publish
    live_tmp.mkdir()
    (live_tmp / "generation.json").write_text("{}", encoding="utf-8")
    before = _tree(site)
    h = _Holder(site / siteops.LOCK_FILE, IMPORTER_OFFSET)    # ... holding the importer lock
    try:
        r = _imp(releases, "G2", site, stage_only=True)
    finally:
        h.close()
    assert not r.staged and live_tmp.is_dir(), "a running import's temporary generation was quarantined"
    assert any("IMPORT_IN_PROGRESS" in x for x in r.refused_reasons), r.refused_reasons
    assert _tree(site) == before                                # nothing at all was written
    # the running import has ended (crashed): the next import recovers its residue as before
    r = _imp(releases, "G2", site, stage_only=True)
    assert r.staged and not live_tmp.exists()
    assert any(p.name.startswith("tmp-RUNNING") for p in (site / "quarantine" / "generations").iterdir())


def test_the_importer_lock_is_held_for_the_whole_import_and_released_after(releases, tmp_path, monkeypatch):
    site = _site(tmp_path / "site")
    seen = []
    monkeypatch.setattr(imp, "_crashpoint", lambda name: seen.append((name, _held(site / siteops.LOCK_FILE, IMPORTER_OFFSET)))
                        if name in ("after_vault_object", "before_rename") else None)
    assert _imp(releases, "G1", site).activated
    assert seen and all(h for _, h in seen)
    assert not _held(site / siteops.LOCK_FILE, IMPORTER_OFFSET)


def test_importer_lock_offset_matches_the_activation_tool():
    cs = (Path(__file__).resolve().parents[3] / "app" / "b1" / "src" / "Mimamsa.Core" / "Activation" / "SiteOperations.cs").read_text(encoding="utf-8")
    assert siteops.IMPORTER_OFFSET == IMPORTER_OFFSET
    assert "ImporterOffset = LockOffset + 1" in cs


# ---------------------------------------------------------------- late refusal: monotone effects, recovery

def test_a_late_refusal_leaves_only_monotone_effects_and_the_same_import_succeeds_afterwards(releases, tmp_path, monkeypatch):
    site = _site(tmp_path / "site")
    assert _imp(releases, "G1", site).activated
    assert _imp(releases, "G3", site, stage_only=True).staged
    g1, g2, g3 = _rid(releases["G1"]), _rid(releases["G2"]), _rid(releases["G3"])
    before = _tree(site)

    def switch():              # an activation moved ACTIVE away from the base while the delta was applied
        (site / "ACTIVE").write_text(g3, encoding="utf-8")
    monkeypatch.setattr(imp, "_crashpoint", lambda name: switch() if name == "delta_after_state_validated" else None)
    r = _imp(releases, "G2d", site, base_bundle=releases["G1"], delta_base="active", stage_only=True)
    assert not r.staged and "C16_DELTA_BASE_NOT_ACTIVE" in r.contract_errors
    after = _tree(site)
    # monotone: every file that existed is byte-identical (ACTIVE aside, which the activation changed), except the
    # append-only C16 decision index, which may only have GAINED entries; nothing published
    idx = "C16_DECISION_INDEX.json"
    changed = sorted(k for k in before if k not in ("ACTIVE", idx) and after.get(k) != before[k])
    assert changed == [], changed
    if idx in before:
        old_e = json.loads(before[idx])["entries"]
        new_e = json.loads(after[idx])["entries"]
        assert all(e in new_e for e in old_e), "the decision index lost an entry"
    added = sorted(k for k in after if k not in before)
    assert not any(k.startswith(f"generations/{g2}") for k in added)
    assert all(k.startswith(("vault/", "quarantine/")) or k == idx for k in added), added
    assert any(k.startswith("quarantine/generations/") for k in added)            # the unpublished generation, kept
    for k in [k for k in added if k.startswith("vault/sha256/")]:                    # write-once, content-addressed
        assert k.rsplit("/", 1)[1] == __import__("hashlib").sha256(after[k]).hexdigest()
    # the site still serves its ACTIVE generation, which is untouched
    assert {k: v for k, v in after.items() if k.startswith(f"generations/{g3}/")} == {k: v for k, v in before.items() if k.startswith(f"generations/{g3}/")}
    # conditions restored (G1 ACTIVE again): the same import now succeeds
    monkeypatch.setattr(imp, "_crashpoint", lambda name: None)
    (site / "ACTIVE").write_text(g1, encoding="utf-8")
    r = _imp(releases, "G2d", site, base_bundle=releases["G1"], delta_base="active", stage_only=True)
    assert r.staged, r.refused_reasons
