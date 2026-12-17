"""Integrity boundary closure (independent review fee5c008, 2026-12-14): the governing invariants of the fetch cache,
the quarantine ledger, the reconcile dependency set and the build's register transaction, each with Fable's adverse
case replayed, positive controls and transition tests.

Invariants (stated independently of the cases):
  I1  No byte is downloaded or reused under a retained tree identity this process has not listed live (live
      authority), whatever path the identity arrived by: loaded state, another instance's construction, or the disk
      merge that comes with the writer-ownership claim.
  I2  Under a recorded prefix listing, the cache and the reconcile tool see exactly the listed paths; an unlisted
      retained entry refuses. The build accepts a reconciliation only over the listing its own S1 authenticated live.
  I3  The tombstone check, publication and index admission of one content hash are one transaction (the object lock
      quarantine() also takes); content quarantined at any point is never returned as usable.
  I4  Quarantine state is consistent or refused: every quarantined object is named by the ledger; a torn ledger tail
      refuses until the explicit, evidence-preserving recovery runs; nothing adverse is discarded automatically.
  I5  Every staged read, every stage after S1 and every signature happens under the register S1 staged under.
  I6  Identifiers are validated on the full string (no trailing-newline acceptance).
  I7  At the S1 stage, a denied archive member withholds its envelope and receipt list from the inventory and the
      staged files, for every generation sharing the cache, while other generations are delivered.
Synthetic invented bytes only; fake transport; no network."""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tarfile
import threading
import time
from pathlib import Path

import pytest

import fake_hf
import test_receipts_transport as receipts
from mimamsa_kbuild import hf_fetch, real_corpus, stages
from mimamsa_kbuild import miml_integration as miml
from mimamsa_kbuild.errors import BuildRefused
from test_cas_integrity_contract import RID, REV, _real_area, code, disk, fresh_process, register, repo, sha

KB = Path(hf_fetch.__file__).resolve().parents[1]
TOOLS = KB.parents[1] / "tools" / "legal_audit"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import miml_public_reconcile as R  # noqa: E402


def _write_tree(client, tree: dict) -> None:
    client.tree_file.parent.mkdir(parents=True, exist_ok=True)
    client.tree_file.write_text(json.dumps(tree), encoding="utf-8")


# ===================================================================================== I1: identity merged at the claim
@pytest.mark.parametrize("lfs", [False, True], ids=["git", "lfs"])
@pytest.mark.parametrize("served", ["alternate", "authentic"])
def test_fable_k1_identity_merged_after_construction_is_authenticated(tmp_path, monkeypatch, lfs, served):
    """Replay of K1 'after construction': the forged retained identity reaches disk AFTER the instance loaded its
    state and is merged by the ownership claim. 92bea1cd admitted the alternate bytes without a live listing."""
    fresh_process(monkeypatch)
    authentic, alternate = b"authentic synthetic text\n", b"alternate synthetic fixture bytes\n"
    path = "data/text/r.txt"
    fake = fake_hf.FakeHF({(RID, REV): {path: authentic}}, lfs_suffixes=(".txt",) if lfs else ())
    subject = repo(fake, tmp_path / "c")                              # state loaded now (no tree file yet)
    _write_tree(subject, {path: fake._entry(path, alternate)})        # another writer's state reaches disk
    if served == "alternate":
        fake.tamper[path] = alternate
    fake.listed.clear()
    assert code(lambda: subject.fetch([path])) == "BUILD_CACHE_CORRUPT"
    assert path in fake.listed                                        # listed live after the merge
    assert not subject.cas_path(sha(alternate)).exists()
    idx = disk(subject.index_file) if subject.index_file.is_file() else {}
    assert path not in idx


def test_identity_merged_at_the_claim_positive_control(tmp_path, monkeypatch):
    """A genuine entry another writer saved meanwhile is merged, listed live, agrees and is fetched."""
    fresh_process(monkeypatch)
    data = b"authentic synthetic text\n"
    path = "data/text/r.txt"
    fake = fake_hf.FakeHF({(RID, REV): {path: data}}, lfs_suffixes=())
    subject = repo(fake, tmp_path / "c")
    _write_tree(subject, {path: fake._entry(path, data)})
    fake.listed.clear()
    assert subject.fetch([path])[path]["sha256"] == sha(data)
    assert path in fake.listed and subject.read(path) == data


def test_invariant_download_only_under_a_live_listed_identity(tmp_path, monkeypatch):
    """_download itself refuses an identity this process has not listed live, before any byte is requested."""
    fresh_process(monkeypatch)
    data = b"authentic synthetic text\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.txt": data}}, lfs_suffixes=())
    r = repo(fake, tmp_path / "c")
    fake.opened.clear()
    entry = fake._entry("a.txt", data)
    assert code(lambda: r._download("a.txt", entry, None)) == "BUILD_CACHE_CORRUPT"
    assert fake.opened == []
    r.tree(["a.txt"])                                                 # listed live now
    assert code(lambda: r._download("a.txt", dict(entry, size=entry["size"] + 1), None)) == "BUILD_CACHE_CORRUPT"


def test_invariant_live_reuse_requires_this_process_listing(tmp_path, monkeypatch):
    """Under live authority cached() never reuses an identity this process has not listed; the retained authority
    (offline S1 re-check) is unchanged."""
    fresh_process(monkeypatch)
    data = b"authentic synthetic text\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.txt": data}}, lfs_suffixes=())
    repo(fake, tmp_path / "c").fetch(["a.txt"])
    fresh_process(monkeypatch)
    live = repo(fake, tmp_path / "c")
    assert live.cached("a.txt") is None                               # not listed by this process yet
    fake.listed.clear()
    assert live.fetch(["a.txt"])["a.txt"]["sha256"] == sha(data) and "a.txt" in fake.listed
    fresh_process(monkeypatch)
    offline = repo(fake, tmp_path / "c", authority="retained", lister=lambda _p: pytest.fail("network"),
                   opener=lambda _p: pytest.fail("network"))
    assert offline.cached("a.txt") == {"sha256": sha(data), "bytes": len(data)}


# ===================================================================================== I2: unlisted retained entries
def _prefix_state(tmp_path, monkeypatch):
    fresh_process(monkeypatch)
    files = {"data/text/d1.txt": b"[[page 1]]\nsynthetic\n", "data/manifest.csv": b"doc_id\n"}
    fake = fake_hf.FakeHF({(RID, REV): files}, lfs_suffixes=())
    r = repo(fake, tmp_path / "c")
    r.fetch(sorted(set(r.list_prefix("data/meta")) | set(r.list_prefix("data/text")) | {"data/manifest.csv"}))
    return fake, r


def _forge_meta(r, data=b'{"doc_id": "d1"}'):
    t = disk(r.tree_file)
    t["data/meta/d1.json"] = fake_hf.FakeHF({})._entry("data/meta/d1.json", data)
    r.tree_file.write_text(json.dumps(t), encoding="utf-8")
    x = disk(r.index_file)
    x["data/meta/d1.json"] = {"sha256": sha(data), "bytes": len(data)}
    r.index_file.write_text(json.dumps(x), encoding="utf-8")
    obj = r.cas_path(sha(data))
    obj.parent.mkdir(parents=True, exist_ok=True)
    obj.write_bytes(data)


def test_fable_r2_forged_unlisted_entry_refuses_at_the_cache(tmp_path, monkeypatch):
    """Replay of R2: a forged retained metadata entry under a prefix the revision lists without it. 92bea1cd completed
    the next live run and the reconcile verdict changed. Now the cache refuses on load (any instance or process)."""
    fake, r = _prefix_state(tmp_path, monkeypatch)
    _forge_meta(r)
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c")) == "BUILD_CACHE_CORRUPT"


def test_unlisted_entry_without_a_prefix_record_refuses_at_the_live_listing(tmp_path, monkeypatch):
    fresh_process(monkeypatch)
    fake = fake_hf.FakeHF({(RID, REV): {"data/text/d1.txt": b"t\n"}}, lfs_suffixes=())
    r = repo(fake, tmp_path / "c")
    _write_tree(r, {"data/meta/ghost.json": fake._entry("data/meta/ghost.json", b"{}")})
    fresh_process(monkeypatch)
    r2 = repo(fake, tmp_path / "c")
    assert code(lambda: r2.list_prefix("data/meta")) == "BUILD_CACHE_CORRUPT"


def test_merged_unlisted_entry_refuses(tmp_path, monkeypatch):
    """The same entry arriving through a disk merge (another writer) is refused at the merge."""
    fake, r = _prefix_state(tmp_path, monkeypatch)
    fresh_process(monkeypatch)
    subject = repo(fake, tmp_path / "c")
    _forge_meta(subject)
    assert code(lambda: repo(fake, tmp_path / "c")) == "BUILD_CACHE_CORRUPT"   # a later instance merges the disk


def test_listing_positive_control_nested_prefixes_and_resume(tmp_path, monkeypatch):
    fresh_process(monkeypatch)
    files = {"data/text/a.txt": b"a\n", "data/text/sub/b.txt": b"b\n", "data/meta/a.json": b"{}"}
    fake = fake_hf.FakeHF({(RID, REV): files}, lfs_suffixes=())
    r = repo(fake, tmp_path / "c")
    assert sorted(r.list_prefix("data")) == sorted(files)
    assert sorted(r.list_prefix("data/text")) == ["data/text/a.txt", "data/text/sub/b.txt"]
    r.fetch(sorted(files))
    fresh_process(monkeypatch)
    off = repo(fake, tmp_path / "c", authority="retained", lister=lambda _p: pytest.fail("network"),
               opener=lambda _p: pytest.fail("network"))
    assert sorted(off.list_prefix("data/text")) == ["data/text/a.txt", "data/text/sub/b.txt"]
    assert set(off.fetch(sorted(files))) == set(files)


def _tool_cache(tmp_path, tree: dict) -> Path:
    root = tmp_path / "toolcache"
    tf = root / "trees" / RID.replace("/", "--") / f"{REV}.json"
    tf.parent.mkdir(parents=True)
    tf.write_text(json.dumps(tree), encoding="utf-8")
    return root


def _ent(b: bytes):
    return {"size": len(b), "blob_id": fake_hf.blob_id(b), "lfs_sha256": None}


LISTED = {"prefix:data/manifest_additions/": {"files": []}, "prefix:data/meta/": {"files": []},
          "prefix:data/text/": {"files": ["data/text/d1.txt"]}}


def test_reconcile_tool_refuses_an_unlisted_entry_and_an_incomplete_listing(tmp_path):
    base = {"data/manifest.csv": _ent(b"m"), "data/text/d1.txt": _ent(b"t"), **LISTED}
    ok = R.Revision(_tool_cache(tmp_path / "ok", base), REV, RID, [])
    assert ok.listing_bound and ok.listing["data/text/"] == ["data/text/d1.txt"]
    forged = dict(base, **{"data/meta/d1.json": _ent(b"{}")})
    with pytest.raises(R.Unverified) as e:
        R.Revision(_tool_cache(tmp_path / "forged", forged), REV, RID, [])
    assert e.value.code == "CORPUS_TREE_UNLISTED"
    incomplete = dict(base, **{"prefix:data/meta/": {"files": ["data/meta/d1.json"]}})
    with pytest.raises(R.Unverified) as e:
        R.Revision(_tool_cache(tmp_path / "inc", incomplete), REV, RID, [])
    assert e.value.code == "CORPUS_TREE_INCOMPLETE"
    unbound = {k: v for k, v in base.items() if k != "prefix:data/meta/"}
    assert not R.Revision(_tool_cache(tmp_path / "unb", unbound), REV, RID, []).listing_bound


def test_listing_digest_is_the_same_function_in_the_build_and_the_tool():
    listing = {"data/text/": ["data/text/b.txt", "data/text/a.txt"], "data/meta/": [], "data/manifest_additions/": []}
    assert real_corpus.reconcile_listing_sha256(listing) == R.listing_sha256(listing)
    other = dict(listing, **{"data/meta/": ["data/meta/a.json"]})
    assert real_corpus.reconcile_listing_sha256(other) != real_corpus.reconcile_listing_sha256(listing)


def test_s2_consumer_binds_the_reconcile_listing_to_s1():
    real = {"corpus_source": "REAL_PINNED"}
    h = "a" * 64
    assert miml.listing_issues({"corpus_listing_sha256": h}, real, h) == []
    assert [i["code"] for i in miml.listing_issues({"corpus_listing_sha256": "b" * 64}, real, h)] == ["RECONCILE_LISTING_MISMATCH"]
    assert [i["code"] for i in miml.listing_issues({"corpus_listing_sha256": None}, real, h)] == ["RECONCILE_LISTING_UNBOUND"]
    assert [i["code"] for i in miml.listing_issues({"corpus_listing_sha256": h}, real, None)] == ["RECONCILE_LISTING_UNBOUND"]
    assert [i["code"] for i in miml.listing_issues({"corpus_listing_sha256": h + "\n"}, real, h)] == ["RECONCILE_LISTING_UNBOUND"]
    assert miml.listing_issues({}, {"corpus_source": "FIXTURE_MIRROR"}, None) == []
    assert "corpus_listing_sha256" in miml._RECONCILE_SAME


# ===================================================================================== I3: quarantine transaction
def test_fable_k2_quarantine_between_check_and_publish_is_refused(tmp_path, monkeypatch):
    """Replay of K2 (the probe's interleaving, wrapper accepting the new keyword): another instance quarantines the
    content just before publication. 92bea1cd returned the tombstoned content and left a live object."""
    fresh_process(monkeypatch)
    data = b"synthetic content later restricted\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.bin": data}}, lfs_suffixes=())
    subject, other = repo(fake, tmp_path / "c"), repo(fake, tmp_path / "c")
    real_publish = subject._publish

    def publish(tmpf, s, size, path, **kw):
        other.quarantine(s)
        return real_publish(tmpf, s, size, path, **kw)
    subject._publish = publish
    assert code(lambda: subject.fetch(["a.bin"])) == "BUILD_CACHE_QUARANTINED"
    assert not subject.cas_path(sha(data)).exists()
    assert "a.bin" not in disk(subject.index_file) and subject.cached("a.bin") is None


def test_quarantine_after_admission_is_never_returned(tmp_path, monkeypatch):
    """The later interleaving: the quarantine lands after publication and admission but before fetch returns."""
    fresh_process(monkeypatch)
    data = b"synthetic content later restricted\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.bin": data, "b.bin": b"synthetic other\n"}}, lfs_suffixes=())
    subject, other = repo(fake, tmp_path / "c"), repo(fake, tmp_path / "c")
    real_publish = subject._publish

    def publish(tmpf, s, size, path, **kw):
        real_publish(tmpf, s, size, path, **kw)
        if s == sha(data):
            other.quarantine(s)
    subject._publish = publish
    assert code(lambda: subject.fetch(["a.bin", "b.bin"])) == "BUILD_CACHE_QUARANTINED"
    assert "a.bin" not in disk(subject.index_file)
    assert (tmp_path / "c" / "quarantine" / sha(data)).is_file()       # moved, never deleted


def test_invariant_concurrent_fetch_and_quarantine_never_return_tombstoned_content(tmp_path, monkeypatch):
    fresh_process(monkeypatch)
    files = {f"f{i}.bin": (b"shared synthetic %d\n" % (i % 3)) for i in range(12)}
    fake = fake_hf.FakeHF({(RID, REV): files}, lfs_suffixes=())
    target = sha(files["f0.bin"])
    results, errors = [], []

    def fetcher(n):
        try:
            results.append(repo(fake, tmp_path / "c").fetch(sorted(files)))
        except BuildRefused as exc:
            errors.append(exc.code)

    def quarantiner():
        time.sleep(0.001)
        repo(fake, tmp_path / "c").quarantine(target)
    ts = [threading.Thread(target=fetcher, args=(i,)) for i in range(4)] + [threading.Thread(target=quarantiner)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert set(errors) <= {"BUILD_CACHE_QUARANTINED"}
    reader = repo(fake, tmp_path / "c")
    for r in results:          # whatever a fetch returned before the quarantine is unusable after it
        for p, e in r.items():
            if e["sha256"] == target:
                assert code(lambda: reader.read(p)) == "BUILD_CACHE_QUARANTINED"
    assert target not in {e["sha256"] for e in disk(reader.index_file).values()}
    assert target in hf_fetch._tombstones(reader._cs) and not reader.cas_path(target).exists()


# ===================================================================================== I4: ledger consistency, recovery
def _quarantined(tmp_path, monkeypatch):
    fresh_process(monkeypatch)
    data = b"synthetic quarantined content\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.bin": data, "b.bin": b"synthetic other\n"}}, lfs_suffixes=())
    r = repo(fake, tmp_path / "c")
    r.fetch(["a.bin", "b.bin"])
    r.quarantine(sha(data))
    return fake, r, data, tmp_path / "c" / "quarantine" / hf_fetch.QUARANTINE_LEDGER


def test_fable_k3a_lost_ledger_with_a_quarantined_object_refuses(tmp_path, monkeypatch):
    """Replay of K3a: the ledger is lost while the object stays in quarantine/. 92bea1cd re-admitted the content."""
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    led.unlink()
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c")) == "BUILD_CACHE_CORRUPT"
    assert (tmp_path / "c" / "quarantine" / sha(data)).is_file()      # evidence preserved
    assert not r.cas_path(sha(data)).exists()


def test_truncated_ledger_with_an_unnamed_object_refuses(tmp_path, monkeypatch):
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    led.write_bytes(b"")
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c")) == "BUILD_CACHE_CORRUPT"


def test_fable_k3b_torn_tail_refuses_until_recovery_which_keeps_a_complete_tombstone(tmp_path, monkeypatch):
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    other = sha(b"synthetic other\n")
    before = led.read_bytes()
    led.write_bytes(before + b'{"action": "x", "sha256": "' + other.encode() + b'", "obj')   # writer lost mid-append
    monkeypatch.setattr(hf_fetch, "TORN_SETTLE_SECONDS", 0.05)
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c")) == "BUILD_CACHE_QUARANTINE_TORN"
    torn = led.read_bytes()
    out = hf_fetch.recover_quarantine_ledger(tmp_path / "c")
    assert out["action"] == "RECOVERED" and out["tombstone_kept_from_fragment"] is True
    evidence = tmp_path / "c" / "quarantine" / out["evidence_file"]
    assert evidence.read_bytes() == torn                                   # the ledger as found, byte for byte
    fresh_process(monkeypatch)
    r2 = repo(fake, tmp_path / "c")
    assert {sha(data), other} <= hf_fetch._tombstones(r2._cs)              # the fragment's tombstone is kept
    assert code(lambda: r2.fetch(["b.bin"])) == "BUILD_CACHE_QUARANTINED"  # never re-admitted


def test_torn_tail_without_a_complete_identifier_is_dropped_only_from_the_active_ledger(tmp_path, monkeypatch):
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    led.write_bytes(led.read_bytes() + b'{"sha256": "ab')
    monkeypatch.setattr(hf_fetch, "TORN_SETTLE_SECONDS", 0.05)
    out = hf_fetch.recover_quarantine_ledger(tmp_path / "c")
    assert out["tombstone_kept_from_fragment"] is False and out["torn_fragment_bytes"] == len(b'{"sha256": "ab')
    assert (tmp_path / "c" / "quarantine" / out["evidence_file"]).read_bytes().endswith(b'{"sha256": "ab')
    fresh_process(monkeypatch)
    r2 = repo(fake, tmp_path / "c")
    assert hf_fetch._tombstones(r2._cs) == {sha(data)}
    assert r2.fetch(["b.bin"])["b.bin"]["sha256"] == sha(b"synthetic other\n")


def test_recovery_refuses_a_malformed_complete_line_and_changes_nothing(tmp_path, monkeypatch):
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    bad = led.read_bytes() + b'{"no": "identifier"}\n'
    led.write_bytes(bad)
    assert code(lambda: hf_fetch.recover_quarantine_ledger(tmp_path / "c")) == "BUILD_CACHE_CORRUPT"
    assert led.read_bytes() == bad


def test_recovery_refuses_when_it_would_leave_an_object_without_evidence(tmp_path, monkeypatch):
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    led.write_bytes(b'{"sha256": "ab')                     # the only complete tombstone is gone; the object remains
    assert code(lambda: hf_fetch.recover_quarantine_ledger(tmp_path / "c")) == "BUILD_CACHE_CORRUPT"
    assert led.read_bytes() == b'{"sha256": "ab'


def test_concurrent_append_in_flight_is_waited_for_not_refused(tmp_path, monkeypatch):
    """A reader that sees a partial final line while a writer completes it does not refuse (settle window)."""
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    line = json.dumps({"sha256": sha(b"synthetic other\n")}).encode() + b"\n"
    led.write_bytes(led.read_bytes() + line[:10])

    def finish():                                           # a real append: rewriting the file empties it for a moment
        with open(led, "ab") as f:
            f.write(line[10:])

    threading.Timer(0.1, finish).start()
    fresh_process(monkeypatch)
    r2 = repo(fake, tmp_path / "c")                         # waits for the append to complete
    assert sha(b"synthetic other\n") in hf_fetch._tombstones(r2._cs)


def test_ledger_appends_are_single_complete_lines(tmp_path, monkeypatch):
    fake, r, data, led = _quarantined(tmp_path, monkeypatch)
    r.quarantine(sha(b"synthetic other\n"))
    raw = led.read_bytes()
    assert raw.endswith(b"\n") and all(json.loads(x)["sha256"] for x in raw.splitlines())


# ===================================================================================== I5: register transaction
def _staged(tmp_path):
    fake, rows, ctx, _ = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    inv = json.loads((c.stage_dir("S1") / "INVENTORY.json").read_text(encoding="utf-8"))
    path = f"data/text/{rows[0]['doc_id']}.txt"
    h = next(h for h in inv["hf"] for f in h["files"] if f["path"] == path)
    target = next(f["sha256"] for f in h["files"] if f["path"] == path)
    return c, h, path, target


def _transition(tmp_path, monkeypatch, target):
    src = stages.INPUT_REPO / stages.LOCAL_INPUTS[0][1]
    reg = json.loads(src.read_text(encoding="utf-8"))
    reg.setdefault("items", []).append({"restriction_id": "SYN-CLOSURE-6", "source_sha256": target})
    active = tmp_path / "active-repo"
    (active / stages.LOCAL_INPUTS[0][1]).parent.mkdir(parents=True)
    (active / stages.LOCAL_INPUTS[0][1]).write_text(json.dumps(reg), encoding="utf-8")
    monkeypatch.setattr(stages, "INPUT_REPO", active)


def test_fable_k6_reader_constructed_before_a_transition_refuses_after_it(tmp_path, monkeypatch):
    """Replay of K6: 92bea1cd's existing reader kept returning the bytes on all three routes."""
    c, h, path, target = _staged(tmp_path)
    old = stages.Inputs(c, with_s3=False)
    assert sha(old.blob(target)) == target                               # positive control before the transition
    _transition(tmp_path, monkeypatch, target)
    for read in (lambda: old.blob(target), lambda: old.blob_path(target), lambda: old.reader(h["repo"], h["revision"])(path),
                 lambda: old.register):
        assert code(read) == "BUILD_REGISTER_STALE"


def test_reader_reads_while_the_register_is_unchanged(tmp_path, monkeypatch):
    c, h, path, target = _staged(tmp_path)
    inp = stages.Inputs(c, with_s3=False)
    monkeypatch.setattr(stages, "REGISTER_RECHECK_SECONDS", 0.0)       # re-hash at every read: still the staged one
    for _ in range(3):
        assert sha(inp.reader(h["repo"], h["revision"])(path)) == target


def test_a_transition_during_a_stage_publishes_nothing(tmp_path, monkeypatch):
    """The stage wrapper re-checks the binding before the engine publishes the stage's output."""
    c, h, path, target = _staged(tmp_path)
    ran = []

    def fake_stage(ctx, work):
        ran.append(1)
        (work / "o.txt").write_text("x", encoding="utf-8")
        _transition(tmp_path, monkeypatch, target)
    monkeypatch.setattr(stages, "s2_validate", fake_stage)
    work = tmp_path / "S2.partial"
    work.mkdir()
    assert code(lambda: stages.STAGES["S2"](c, work)) == "BUILD_REGISTER_STALE" and ran == [1]


def test_every_stage_after_s1_is_register_bound():
    for sid in ("S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9"):
        assert getattr(stages.STAGES[sid], "__wrapped_stage__", None), sid
    assert stages.STAGES["S0"] is stages.s0_spec and stages.STAGES["S1"] is stages.s1_fetch


def test_signing_boundary_refuses_after_a_transition(tmp_path, monkeypatch):
    c, h, path, target = _staged(tmp_path)
    tree = tmp_path / "tree"
    (tree / "a").mkdir(parents=True)
    (tree / "a" / "f.txt").write_text("synthetic", encoding="utf-8")
    stages._sign_copy(tree, tmp_path / "signed-ok", c.dev_key_path, c, "S5")          # positive control
    _transition(tmp_path, monkeypatch, target)
    assert code(lambda: stages._sign_copy(tree, tmp_path / "signed", c.dev_key_path, c, "S5")) == "BUILD_REGISTER_STALE"
    assert not (tmp_path / "signed" / stages.SIG).exists()


# ===================================================================================== I6: full-string identifiers
def test_identifiers_are_validated_on_the_full_string():
    h40, h64 = "a" * 40, "b" * 64
    for pat, good in ((hf_fetch.HEX40, h40), (hf_fetch.HEX64, h64), (miml.HEX40, h40), (miml.HEX64, h64)):
        assert pat.fullmatch(good) and pat.match(good)
        assert not pat.match(good + "\n") and not pat.fullmatch(good + "\n") and not pat.match(good + "0")
    assert not hf_fetch._well_formed_tree_entry({"size": 1, "blob_id": h40 + "\n"})
    assert not hf_fetch._well_formed_tree_entry({"size": 1, "blob_id": h40, "lfs_sha256": h64 + "\n"})
    assert not hf_fetch._well_formed_index_entry({"sha256": h64 + "\n", "bytes": 1})
    with pytest.raises(BuildRefused):
        hf_fetch.require_pinned(h40 + "\n")


def test_cache_and_reconcile_identity_rules_agree_on_every_shape():
    h40, h64 = "a" * 40, "b" * 64
    battery = [{"size": 1, "blob_id": h40}, {"size": 1, "blob_id": h40, "lfs_sha256": h64}, None, [], "x", 1, {},
               {"size": True, "blob_id": h40}, {"size": -1, "blob_id": h40}, {"size": 1.0, "blob_id": h40},
               {"size": 1}, {"size": 1, "blob_id": "A" * 40}, {"size": 1, "blob_id": h40 + "\n"},
               {"size": 1, "blob_id": h40, "lfs_sha256": h64 + "\n"}, {"size": 0, "lfs_sha256": h64},
               {"size": 1, "blob_id": h40, "lfs_sha256": "zz"}, {"size": 1, "blob_id": 5}, {"size": 10 ** 30, "blob_id": h40}]
    assert [bool(hf_fetch._well_formed_tree_entry(e)) for e in battery] == [bool(R.well_formed_entry(e)) for e in battery]


# ===================================================================================== I7: S1 transport stage
GEN_REVS = ("5" * 40, "6" * 40)


def _gen_files(gid: str, recs: dict[str, bytes]):
    base = f"legal_knowledge/producer_generations/{gid}/"
    tdir = f"legal_knowledge/producer_generations_transport/{gid}/"
    gen = json.dumps({"files": []}).encode()
    tar = receipts.archive(recs)
    lst = "".join(f"{sha(recs[n])}\t{len(recs[n])}\t{base}{n}\n" for n in sorted(recs)).encode()
    files = {base + "GENERATION.json": gen, tdir + "registers_receipts.tar": tar, tdir + "HF_TRANSPORT_RECEIPTS.tsv": lst}
    pin = {"corpus_generation_id": gid, "hf_repo": fake_hf.REPO, "archive_path": tdir + "registers_receipts.tar",
           "archive_sha256": sha(tar), "receipt_list_path": tdir + "HF_TRANSPORT_RECEIPTS.tsv",
           "receipt_list_sha256": sha(lst), "receipt_count": len(recs)}
    return base, files, pin, sha(gen)


class _Deny:
    """The committed register plus one synthetic denial (test-only)."""

    def __init__(self, real, *, sha256=None, path=None):
        self.real, self.sha, self.path = real, sha256, path

    def is_restricted(self, sha256=None, doc_id=None, path=None):
        return (self.real.is_restricted(sha256=sha256, doc_id=doc_id, path=path)
                or (self.sha is not None and sha256 == self.sha) or (self.path is not None and path == self.path))


@pytest.mark.parametrize("deny", ["sha", "path"])
def test_actual_s1_withholds_envelopes_with_a_denied_member_across_two_generations_sharing_a_cache(tmp_path, monkeypatch, deny):
    import test_s3a
    from mimamsa_kbuild.cli import make_context
    from mimamsa_kbuild.devkeys import ensure_dev_key
    from mimamsa_kbuild.fixture_mirror import prepare
    fresh_process(monkeypatch)
    mirror = tmp_path / "mirror"
    prepare(mirror)
    spec, plan_path, fake, rows, _ = test_s3a._fake_real(tmp_path, mirror)
    shared = b'{"record_kind": "synthetic_receipt", "shared": true}\n'
    denied = b'{"record_kind": "synthetic_receipt", "denied": true}\n'
    r1 = {**receipts.receipts(3), f"registers/receipts/{sha(shared)}.json": shared, f"registers/receipts/{sha(denied)}.json": denied}
    r2 = {f"registers/receipts/{sha(shared)}.json": shared,
          **{k: v for k, v in receipts.receipts(5).items() if k not in receipts.receipts(3)}}
    gids = ("CG-20261214-syn-closure-0000000a", "CG-20261214-syn-closure-0000000b")
    pins, gens = [], []
    for gid, rev, recs in zip(gids, GEN_REVS, (r1, r2)):
        base, files, pin, gsha = _gen_files(gid, recs)
        fake.trees[(fake_hf.REPO, rev)] = files
        pins.append(dict(pin, hf_revision=rev))
        gens.append({"corpus_generation_id": gid, "hf_repo": fake_hf.REPO, "hf_revision": rev,
                     "path": base + "GENERATION.json", "generation_manifest_sha256": gsha})
        spec["inputs"]["hf"].append({"repo": fake_hf.REPO, "revision": rev, "purpose": "synthetic producer generation"})
    spec["inputs"]["producer_generations"] = gens
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["producer_generation_transport"] = pins
    plan_path.write_bytes(json.dumps(plan, indent=1, sort_keys=True).encode())
    tool = next(t for t in spec["inputs"]["tools"] if t["name"] == real_corpus.PLAN_TOOL)
    tool["config_sha256"] = sha(plan_path.read_bytes())
    base1 = gens[0]["path"].rsplit("/", 1)[0] + "/"
    real_reg = stages.register_from_bytes
    rule = {"sha256": sha(denied)} if deny == "sha" else {"path": base1 + f"registers/receipts/{sha(denied)}.json"}
    monkeypatch.setattr(stages, "register_from_bytes", lambda *a, **k: _Deny(real_reg(*a, **k), **rule))
    key = ensure_dev_key(tmp_path / "k.key")

    def ctx(name):
        c = make_context(spec, tmp_path / name, None, key, None, apply=False, fetch_plan=plan_path, hf_cache=tmp_path / "cache")
        c.hf_transport = fake.routed()
        return c
    for name in ("cold", "warm"):                                       # two builds on ONE shared cache
        c = ctx(name)
        stages.s1_fetch(c, c.stage_dir("S1"))
        inv = json.loads((c.stage_dir("S1") / "INVENTORY.json").read_text(encoding="utf-8"))
        hf_files = {(h["revision"], f["path"]): f["sha256"] for h in inv["hf"] for f in h["files"]}
        p1, p2 = pins
        assert (GEN_REVS[0], p1["archive_path"]) not in hf_files and (GEN_REVS[0], p1["receipt_list_path"]) not in hf_files
        assert (GEN_REVS[1], p2["archive_path"]) in hf_files and (GEN_REVS[1], p2["receipt_list_path"]) in hf_files
        g1, g2 = inv["producer_generations"]
        assert sorted(x["name"] for x in g1["receipts"]) == sorted(n for n in r1 if r1[n] != denied)
        assert sorted(x["name"] for x in g2["receipts"]) == sorted(r2)
        staged = {p.name: p.read_bytes() for p in (c.stage_dir("S1") / "cache").iterdir()}
        assert p1["archive_sha256"] not in staged and p1["receipt_list_sha256"] not in staged and sha(denied) not in staged
        assert not any(denied in b or sha(denied).encode() in b for b in staged.values())
        assert sha(shared) in staged                                     # shared with the clean generation: delivered
        assert stages.s1_fresh(c)                                        # offline resume reproduces the inventory
        fresh_process(monkeypatch)



def test_s1_listing_equals_the_reconcile_tool_listing_on_the_same_cache(tmp_path, mirror, monkeypatch):
    """End to end: the listing S1 records from its live list_prefix calls equals the one the committed reconcile tool
    derives from the cache S1 left behind; a forged unlisted entry added afterwards makes the tool refuse."""
    import test_r2_reconcile_inputs as RI
    fresh_process(monkeypatch)
    got, fake, rows = RI._fetch(tmp_path, mirror)
    s1 = got["reconcile_listing_sha256"]
    assert hf_fetch.HEX64.fullmatch(s1)
    rev = R.Revision(tmp_path / "cache", fake_hf.CANON_REV, fake_hf.REPO, [])
    assert rev.listing_bound and R.listing_sha256(rev.listing) == s1
    assert f"data/text/{RI.EXTRA_RESTRICTED}.txt" in rev.listing["data/text/"]      # restricted: listed, never fetched
    # the dependency identities: the same set and the same digest on both sides (restricted entries included, as
    # identity metadata only)
    deps = got["reconcile_dependencies"]
    assert R.dependency_paths(rev) == real_corpus.reconcile_dependency_paths(rev.listing)
    assert R.dependency_sha256(rev) == (deps["sha256"], deps["count"])
    assert f"data/meta/{RI.EXTRA_RESTRICTED}.json" in R.dependency_paths(rev)
    assert not any(RI.EXTRA_RESTRICTED in p for p in fake.opened)
    # a consistent substitution of an already-listed identity keeps the listing and changes the identities
    meta = f"data/meta/{RI.EXTRA}.json"
    forged = b'{"doc_id": "synthetic substitute"}'
    tf0 = tmp_path / "cache" / "trees" / fake_hf.REPO.replace("/", "--") / f"{fake_hf.CANON_REV}.json"
    xf0 = tmp_path / "cache" / "index" / fake_hf.REPO.replace("/", "--") / f"{fake_hf.CANON_REV}.json"
    t0, x0 = disk(tf0), disk(xf0)
    t0[meta] = fake._entry(meta, forged)
    x0[meta] = {"sha256": sha(forged), "bytes": len(forged)}
    obj = tmp_path / "cache" / "cas" / sha(forged)[:2] / sha(forged)
    obj.parent.mkdir(parents=True, exist_ok=True)
    obj.write_bytes(forged)
    tf0.write_text(json.dumps(t0), encoding="utf-8")
    xf0.write_text(json.dumps(x0), encoding="utf-8")
    sub = R.Revision(tmp_path / "cache", fake_hf.CANON_REV, fake_hf.REPO, [])
    assert sub.read(meta) == forged                                               # byte verification passes
    assert R.listing_sha256(sub.listing) == s1
    real = {"corpus_source": "REAL_PINNED"}
    rep = {"corpus_listing_sha256": s1, "corpus_dependency_sha256": R.dependency_sha256(sub)[0]}
    assert miml.listing_issues(rep, real, s1) == []                                # 71f3480c's check alone accepts
    assert [i["code"] for i in miml.dependency_issues(rep, real, deps["sha256"])] == ["RECONCILE_DEPENDENCIES_MISMATCH"]
    t0[meta] = fake._entry(meta, fake.trees[(fake_hf.REPO, fake_hf.CANON_REV)][meta])   # restored: identities equal again
    x0.pop(meta)
    tf0.write_text(json.dumps(t0), encoding="utf-8")
    xf0.write_text(json.dumps(x0), encoding="utf-8")
    assert R.dependency_sha256(R.Revision(tmp_path / "cache", fake_hf.CANON_REV, fake_hf.REPO, []))[0] == deps["sha256"]
    tf = tmp_path / "cache" / "trees" / fake_hf.REPO.replace("/", "--") / f"{fake_hf.CANON_REV}.json"
    t = disk(tf)
    t["data/meta/zz-forged.json"] = fake._entry("data/meta/zz-forged.json", b"{}")
    tf.write_text(json.dumps(t), encoding="utf-8")
    with pytest.raises(R.Unverified) as e:
        R.Revision(tmp_path / "cache", fake_hf.CANON_REV, fake_hf.REPO, [])
    assert e.value.code == "CORPUS_TREE_UNLISTED"



def test_dependency_digest_is_the_same_function_and_binds_absence_and_every_identity_field():
    h40, h64 = "a" * 40, "b" * 64
    listing = {"data/text/": ["data/text/d.txt", "data/text/sub/x.txt"], "data/meta/": [], "data/manifest_additions/": []}
    paths = real_corpus.reconcile_dependency_paths(listing)
    assert paths == ["data/manifest.csv", "data/text/d.txt"]          # nested text is not a dependency; manifest always is
    ent = {"data/text/d.txt": {"blob_id": h40, "lfs_sha256": None, "size": 3}}
    base = real_corpus.reconcile_dependency_sha256(ent, paths)
    seen = {base}
    for change in ({"blob_id": "c" * 40}, {"lfs_sha256": h64}, {"size": 4}):
        d = real_corpus.reconcile_dependency_sha256({"data/text/d.txt": dict(ent["data/text/d.txt"], **change)}, paths)
        assert d not in seen
        seen.add(d)
    with_manifest = dict(ent, **{"data/manifest.csv": {"blob_id": h40, "lfs_sha256": None, "size": 1}})
    assert real_corpus.reconcile_dependency_sha256(with_manifest, paths) not in seen   # absence is bound too
    assert real_corpus.reconcile_dependency_sha256({}, paths) != base

    class Rev:   # the tool's function over the same identities
        def __init__(self, tree):
            self.tree, self.listing = tree, listing

        def entry(self, p):
            return self.tree.get(p)
    assert R.dependency_sha256(Rev(ent)) == (base, 2)
    assert R.RECONCILE_PATH_RE.pattern == real_corpus.RECONCILE_PATH.pattern


# ===================================================================================== I5 boundaries (review of 71f3480c)
def _active_copy(tmp_path, monkeypatch) -> Path:
    """The active register as a temporary copy of the committed bytes (the committed file is never touched)."""
    dst = tmp_path / "active-register.json"
    dst.write_bytes((stages.INPUT_REPO / stages.LOCAL_INPUTS[0][1]).read_bytes())
    monkeypatch.setattr(stages, "active_register_path", lambda: dst)
    return dst


def _stealth_transition(p: Path) -> None:
    """A register change that preserves the file identity the read-time window keys on: same size, same inode
    (in-place rewrite), modification time restored."""
    st = p.stat()
    raw = p.read_bytes()
    i = raw.index(b" ")
    changed = raw[:i] + b"\t" + raw[i + 1:]           # still valid JSON, different bytes and SHA-256
    with open(p, "r+b") as fh:
        fh.write(changed)
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    after = p.stat()
    assert (after.st_size, after.st_mtime_ns, after.st_ino) == (st.st_size, st.st_mtime_ns, st.st_ino)


def test_boundary_checks_rehash_while_reads_use_the_stated_window(tmp_path, monkeypatch):
    """Stated exactly: within REGISTER_RECHECK_SECONDS, a READ may miss an identity-preserving change; every boundary
    check (stage start/end, before a signature) re-hashes and refuses it; after the interval, reads refuse too."""
    c, h, path, target = _staged(tmp_path)
    act = _active_copy(tmp_path, monkeypatch)
    monkeypatch.setattr(stages, "REGISTER_RECHECK_SECONDS", 3600.0)
    inp = stages.Inputs(c, with_s3=False)
    assert sha(inp.blob(target)) == target
    _stealth_transition(act)
    assert sha(inp.blob(target)) == target                        # the disclosed read-time window (not a boundary)
    assert code(lambda: stages.require_staged_register(c, "S8")) == "BUILD_REGISTER_STALE"   # boundary: re-hashed
    assert code(lambda: inp._binding.check(force=True)) == "BUILD_REGISTER_STALE"
    monkeypatch.setattr(stages, "REGISTER_RECHECK_SECONDS", 0.0)
    assert code(lambda: inp.blob(target)) == "BUILD_REGISTER_STALE"


def test_identity_preserving_change_during_a_stage_publishes_nothing(tmp_path, monkeypatch):
    c, h, path, target = _staged(tmp_path)
    act = _active_copy(tmp_path, monkeypatch)
    monkeypatch.setattr(stages, "REGISTER_RECHECK_SECONDS", 3600.0)

    def fake_stage(ctx, work):
        (work / "o.txt").write_text("x", encoding="utf-8")
        _stealth_transition(act)
    monkeypatch.setattr(stages, "s3_text", fake_stage)
    work = tmp_path / "S3.partial"
    work.mkdir()
    assert code(lambda: stages.STAGES["S3"](c, work)) == "BUILD_REGISTER_STALE"


def test_identity_preserving_change_before_an_s5_signature_signs_nothing(tmp_path, monkeypatch):
    c, h, path, target = _staged(tmp_path)
    act = _active_copy(tmp_path, monkeypatch)
    monkeypatch.setattr(stages, "REGISTER_RECHECK_SECONDS", 3600.0)
    tree = tmp_path / "tree"
    (tree / "a").mkdir(parents=True)
    (tree / "a" / "f.txt").write_text("synthetic", encoding="utf-8")
    stages.require_staged_register(c, "S5")
    _stealth_transition(act)
    assert code(lambda: stages._sign_copy(tree, tmp_path / "signed", c.dev_key_path, c, "S5")) == "BUILD_REGISTER_STALE"
    assert not (tmp_path / "signed" / stages.SIG).exists()



def test_s8_refuses_a_register_change_between_its_last_read_and_the_signature(built, tmp_path, monkeypatch, mirror,
                                                                             dev_key, accel_tool):
    """End to end on copies of a complete build, re-running from S8: the register changes (identity preserved, read
    window set to an hour) after the signing reconcile and every earlier S8 read, immediately before the release
    signature. Nothing is signed and S8 is not published. Positive control: the same re-run without the change signs."""
    from conftest import copy_build, load_spec
    from mimamsa_kbuild.cli import run_build
    import mimamsa_kbuild.miml_integration as mi
    signed = []
    real_load = stages.load_dev_key

    def load(pathk):
        sk, pub = real_load(pathk)

        class Recorder:
            def sign(self, data):
                signed.append(len(data))
                return sk.sign(data)
        return Recorder(), pub
    monkeypatch.setattr(stages, "load_dev_key", load)
    monkeypatch.setattr(stages, "REGISTER_RECHECK_SECONDS", 3600.0)
    spec = load_spec()
    act = _active_copy(tmp_path, monkeypatch)

    def build(out):
        return run_build(spec, out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, from_stage="S8")
    ok = copy_build(built["out"], tmp_path / "ok")
    res = build(ok)
    assert "S8" in res["ran"] and signed                               # positive control
    signed.clear()
    out = copy_build(built["out"], tmp_path / "out")
    real_rec = mi.signing_reconcile

    def rec_then_change(*a, **k):
        r = real_rec(*a, **k)
        _stealth_transition(act)
        return r
    monkeypatch.setattr(mi, "signing_reconcile", rec_then_change)
    with pytest.raises(BuildRefused) as e:
        build(out)
    assert e.value.code == "BUILD_REGISTER_STALE" and e.value.stage == "S8"
    assert signed == []                                                # the release signature was never computed
    # nothing new published for S8: the copied build's previous S8 output is byte-identical to the original
    def tree(r):
        return {q.relative_to(r).as_posix(): sha(q.read_bytes()) for q in sorted(r.rglob("*")) if q.is_file()}
    assert tree(out / spec["output_dir"] / "S8") == tree(built["out"] / spec["output_dir"] / "S8")
