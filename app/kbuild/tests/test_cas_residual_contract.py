"""Residual cache-integrity corrections (independent review 2026-12-14, b83b8973, findings 1-4): retained tree
identities without an index entry, durable quarantine alias removal across writer transitions, member denial
propagated to archive envelopes and receipt lists, and active-register binding at the staged-read boundary.

Each finding has (a) a replay of the reviewer's adverse case, which the previous candidate (fbd469a5) accepted,
(b) a positive control showing the legitimate path still works, and (c) an invariant stated independently of the
case. Synthetic, invented content only; fake transport; no network."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import fake_hf
import test_receipts_transport as receipts
from mimamsa_kbuild import hf_fetch, stages
from mimamsa_kbuild.errors import BuildRefused
from test_cas_integrity_contract import (RID, REV, T, _archive_setup, _real_area, code, disk, fresh_process, register,
                                         repo, sha)

KB = Path(hf_fetch.__file__).resolve().parents[1]


def _forge_retained(client, path: str, data: bytes, lfs: bool) -> None:
    """Rewrite the RETAINED tree entry of `path` to the identity of `data` and drop its index entry (the state the
    reviewer constructed: a retained identity with no index entry)."""
    t = disk(client.tree_file)
    t[path] = fake_hf.FakeHF({}, lfs_suffixes=(".txt",) if lfs else ())._entry(path, data)
    client.tree_file.write_text(json.dumps(t), encoding="utf-8")
    idx = disk(client.index_file)
    idx.pop(path, None)
    client.index_file.write_text(json.dumps(idx), encoding="utf-8")


def _index_matches_live_listing(fake, client) -> list[str]:
    """Invariant: every indexed path's bytes carry the identity the pinned revision LISTS (not the retained file)."""
    files = fake.trees[(client.repo, client.revision)]
    bad = []
    for p, e in disk(client.index_file).items():
        if p in files and e["sha256"] != sha(files[p]):
            bad.append(p)
    return bad


# ===================================================================================== finding 1: retained identities
@pytest.mark.parametrize("lfs", [False, True], ids=["git", "lfs"])
@pytest.mark.parametrize("served", ["alternate", "authentic"])
def test_codex_adverse_retained_identity_without_index_is_authenticated(tmp_path, monkeypatch, lfs, served):
    """Replay: a retained tree entry forged to the identity of alternate bytes, no index entry. fbd469a5 did no live
    listing; transport serving the alternate bytes seeded an index entry readable downstream. Now the retained entry
    is authenticated against the pinned listing before anything is admitted, index or not."""
    authentic, alternate = b"authentic synthetic text\n", b"alternate synthetic fixture bytes\n"
    path = "data/text/r.txt"
    fake = fake_hf.FakeHF({(RID, REV): {path: authentic, "data/text/other.txt": b"other synthetic\n"}},
                          lfs_suffixes=(".txt",) if lfs else ())
    first = repo(fake, tmp_path / "c")
    first.fetch([path, "data/text/other.txt"])
    _forge_retained(first, path, alternate, lfs)
    if served == "alternate":
        fake.tamper[path] = alternate
    fresh_process(monkeypatch)
    fake.listed.clear()
    subject = repo(fake, tmp_path / "c")
    assert code(lambda: subject.fetch([path])) == "BUILD_CACHE_CORRUPT"
    assert path in fake.listed                                   # authenticated live, although not indexed
    assert path not in disk(first.index_file)                    # nothing admitted
    assert not subject.cas_path(sha(alternate)).exists()
    with pytest.raises((BuildRefused, KeyError)):               # not readable through the cache either
        subject.read(path)


def test_retained_identity_without_index_positive_control(tmp_path, monkeypatch):
    """A genuine retained entry whose index entry is missing is re-listed, agrees, and the authentic bytes are
    downloaded and indexed."""
    data = b"authentic synthetic text\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.txt": data}})
    first = repo(fake, tmp_path / "c")
    first.fetch(["a.txt"])
    idx = disk(first.index_file)
    idx.pop("a.txt")
    first.index_file.write_text(json.dumps(idx), encoding="utf-8")
    fresh_process(monkeypatch)
    fake.opened.clear()
    got = repo(fake, tmp_path / "c").fetch(["a.txt"])
    assert got["a.txt"]["sha256"] == sha(data) and fake.opened == ["a.txt"]


def test_retained_authority_never_admits_bytes_under_a_retained_identity_offline(tmp_path, monkeypatch):
    """Offline (retained authority): a missing index entry is not filled by trusting the retained tree; it refuses."""
    fake = fake_hf.FakeHF({(RID, REV): {"a.txt": b"synthetic a\n"}})
    first = repo(fake, tmp_path / "c")
    first.fetch(["a.txt"])
    idx = disk(first.index_file)
    idx.pop("a.txt")
    first.index_file.write_text(json.dumps(idx), encoding="utf-8")
    fresh_process(monkeypatch)

    def offline(_):
        raise BuildRefused("BUILD_INPUT_MISSING", "offline", "S1")
    r = hf_fetch.PinnedRepo(RID, REV, tmp_path / "c", lister=offline, opener=offline, transfer=T, authority="retained")
    assert code(lambda: r.fetch(["a.txt"])) == "BUILD_INPUT_MISSING"


def test_offline_resume_still_verifies_without_network(tmp_path, monkeypatch):
    """Preserved: authenticated offline resume of a complete S1 needs no listing and no download."""
    fake, _, ctx, _ = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    fresh_process(monkeypatch)
    fake.listed.clear()
    fake.opened.clear()
    assert stages.s1_fresh(c) and fake.listed == [] and fake.opened == []


@pytest.mark.parametrize("seed", range(6))
def test_invariant_admitted_bytes_always_carry_the_listed_identity(tmp_path, monkeypatch, seed):
    """Whatever retained tree/index state a cache holds (forged, partial, missing), after a live fetch every indexed
    path carries the identity the pinned revision lists, or the fetch refused and admitted nothing new."""
    import random
    rnd = random.Random(seed)
    files = {f"data/text/{i}.txt": f"synthetic body {i}\n".encode() for i in range(8)}
    fake = fake_hf.FakeHF({(RID, REV): files})
    first = repo(fake, tmp_path / "c")
    first.fetch(sorted(files))
    for p in rnd.sample(sorted(files), 4):
        action = rnd.choice(["forge", "drop-index", "forge-and-serve"])
        alt = b"alt " + p.encode()
        if action == "drop-index":
            idx = disk(first.index_file)
            idx.pop(p)
            first.index_file.write_text(json.dumps(idx), encoding="utf-8")
        else:
            _forge_retained(first, p, alt, False)
            if action == "forge-and-serve":
                fake.tamper[p] = alt
    fresh_process(monkeypatch)
    before = disk(first.index_file)
    try:
        repo(fake, tmp_path / "c").fetch(sorted(files))
    except BuildRefused as exc:
        assert exc.code == "BUILD_CACHE_CORRUPT"
        assert {p: e for p, e in disk(first.index_file).items() if p not in before} == {}
    assert _index_matches_live_listing(fake, first) == []


# ===================================================================================== finding 2: alias durability
def _two_writer_states(tmp_path, monkeypatch, content):
    """(stale instance, quarantining instance): the stale one loaded the alias before another writer quarantined."""
    fake = fake_hf.FakeHF({(RID, REV): {"alias.bin": content, "unrelated.bin": b"unrelated synthetic\n"}})
    stale = repo(fake, tmp_path / "c")
    stale.fetch(["alias.bin"])
    stale_state = hf_fetch._CACHES
    monkeypatch.setattr(hf_fetch, "_CACHES", {})
    other = repo(fake, tmp_path / "c")
    assert other.quarantine(sha(content)) is True
    monkeypatch.setattr(hf_fetch, "_CACHES", stale_state)       # back to the stale writer's view
    return fake, stale, other


def test_codex_adverse_stale_writer_does_not_restore_a_quarantined_alias(tmp_path, monkeypatch):
    """Replay: after another instance committed quarantine, the stale instance's unrelated write restored the removed
    alias to the persistent index (fbd469a5). Now the tombstone is durable and every save prunes it."""
    content = b"synthetic content later restricted\n"
    fake, stale, _ = _two_writer_states(tmp_path, monkeypatch, content)
    stale.fetch(["unrelated.bin"])                               # an unrelated write by the stale writer
    assert "alias.bin" not in disk(stale.index_file)
    assert "unrelated.bin" in disk(stale.index_file)
    assert stale.cached("alias.bin") is None
    assert code(lambda: stale.fetch(["alias.bin"])) == "BUILD_CACHE_QUARANTINED"   # never re-admitted silently
    q = stale.cache / "quarantine"
    assert (q / sha(content)).read_bytes() == content            # quarantined object preserved, not deleted
    led = [json.loads(x) for x in (q / hf_fetch.QUARANTINE_LEDGER).read_text(encoding="utf-8").splitlines()]
    assert [e["sha256"] for e in led] == [sha(content)]


def test_quarantine_durable_across_a_real_child_process_writer(tmp_path):
    """The cross-process case: this process loads the alias as a reader, a CHILD process (the writer of the moment)
    quarantines and exits, then this process writes something unrelated."""
    content = b"synthetic content quarantined by another process\n"
    fake = fake_hf.FakeHF({(RID, REV): {"alias.bin": content, "unrelated.bin": b"unrelated\n"}})
    cache = tmp_path / "c"
    child = f"""
import sys
sys.path[:0] = [{str(KB)!r}, {str(Path(__file__).resolve().parent)!r}, {str(KB.parent / "contract")!r}]
import fake_hf
from mimamsa_kbuild import hf_fetch
fake = fake_hf.FakeHF({{({RID!r}, {REV!r}): {{"alias.bin": {content!r}, "unrelated.bin": b"unrelated\\n"}}}})
ls, op = fake.transport({RID!r}, {REV!r})
r = hf_fetch.PinnedRepo({RID!r}, {REV!r}, {str(cache)!r}, lister=ls, opener=op,
                        transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0))
if sys.argv[1] == "fetch":
    r.fetch(["alias.bin"])
else:
    print(r.quarantine(sys.argv[2]))
"""
    run = lambda *a: subprocess.run([sys.executable, "-B", "-c", child, *a], capture_output=True, text=True, timeout=60)
    assert run("fetch").returncode == 0
    reader = repo(fake, cache)                                   # loads the alias; no write yet, so no ownership
    assert "alias.bin" in reader._index
    out = run("quarantine", sha(content))
    assert out.returncode == 0 and out.stdout.strip() == "True", out.stderr
    reader.fetch(["unrelated.bin"])                              # this process now becomes the writer
    assert "alias.bin" not in disk(reader.index_file) and "unrelated.bin" in disk(reader.index_file)


def test_invariant_concurrent_writers_never_resurrect_a_quarantined_alias(tmp_path, monkeypatch):
    content = b"synthetic restricted later\n"
    files = {f"u{i}.bin": f"unrelated {i}\n".encode() for i in range(24)}
    fake = fake_hf.FakeHF({(RID, REV): {"alias.bin": content, **files}})
    stale = [repo(fake, tmp_path / "c") for _ in range(3)]
    stale[0].fetch(["alias.bin"])
    stale_state = hf_fetch._CACHES
    monkeypatch.setattr(hf_fetch, "_CACHES", {})
    repo(fake, tmp_path / "c").quarantine(sha(content))
    monkeypatch.setattr(hf_fetch, "_CACHES", stale_state)
    errors = []

    def work(k):
        try:
            stale[k].fetch([p for i, p in enumerate(sorted(files)) if i % 3 == k])
        except Exception as exc:   # pragma: no cover
            errors.append(exc)
    th = [threading.Thread(target=work, args=(k,)) for k in range(3)]
    [t.start() for t in th]
    [t.join() for t in th]
    assert errors == []
    idx = disk(stale[0].index_file)
    assert "alias.bin" not in idx and set(files) <= set(idx)
    assert all(e["sha256"] != sha(content) for f in (stale[0].cache / "index").rglob("*.json") for e in disk(f).values())


def test_quarantine_ledger_cannot_be_silently_unreadable(tmp_path):
    fake = fake_hf.FakeHF({(RID, REV): {"a.bin": b"a\n"}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["a.bin"])
    q = tmp_path / "c" / "quarantine"
    q.mkdir()
    (q / hf_fetch.QUARANTINE_LEDGER).write_text("{not json\n", encoding="utf-8")
    assert code(lambda: r.cached("a.bin")) == "BUILD_CACHE_CORRUPT"


# ===================================================================================== finding 3: archive envelopes
def test_codex_adverse_envelope_and_list_of_a_denied_member_are_not_staged(tmp_path):
    """Replay: a denied member was refused standalone, but the containing archive and its list stayed in the S1
    output (staged). Now both containers are withheld from what S1 inventories and stages."""
    recs, pin, _, subject = _archive_setup(tmp_path)
    name, data = sorted(recs.items())[0]
    stats = hf_fetch.FetchStats()
    got = stages._transported_receipts(subject, pin, receipts.BASE, register(data), stats)
    assert pin["archive_path"] not in got and pin["receipt_list_path"] not in got
    assert receipts.BASE + name not in got
    other, odata = sorted(recs.items())[1]
    assert got[receipts.BASE + other]["sha256"] == sha(odata)    # the allowed member is still delivered
    log = [e for e in stats.log if e.get("status") == "RECEIPTS_TRANSPORT"][-1]
    assert (log["denied_members"], log["envelopes_withheld"]) == (1, 2)


def test_envelope_positive_control_without_denial(tmp_path):
    recs, pin, _, subject = _archive_setup(tmp_path)
    got = stages._transported_receipts(subject, pin, receipts.BASE, register(), hf_fetch.FetchStats())
    assert {pin["archive_path"], pin["receipt_list_path"]} <= set(got)
    assert all(receipts.BASE + n in got for n in recs)


@pytest.mark.parametrize("deny", ["sha", "path"])
def test_invariant_no_staged_transport_file_contains_or_names_denied_material(tmp_path, deny):
    """Whatever denies a member (its SHA-256 or its path), no file the transport hands to S1 contains the denied
    bytes or names the denied member."""
    recs, pin, fake, subject = _archive_setup(tmp_path, n=3)
    name, data = sorted(recs.items())[1]
    reg = register(data) if deny == "sha" else register(hosted_paths=[receipts.BASE + name])
    got = stages._transported_receipts(subject, pin, receipts.BASE, reg, hf_fetch.FetchStats())
    for p, e in got.items():
        b = subject.cas_path(e["sha256"]).read_bytes()
        assert data not in b and name.encode() not in b and sha(data).encode() not in b, p


# ===================================================================================== finding 4: staged reads
def _active_register_repo(tmp_path, restrict_sha: str) -> Path:
    """A copy of the committed register with one more synthetic SHA-256 restriction: the ACTIVE register after a
    transition (the build's INPUT_REPO points at it)."""
    src = stages.INPUT_REPO / stages.LOCAL_INPUTS[0][1]
    reg = json.loads(src.read_text(encoding="utf-8"))
    reg.setdefault("items", []).append({"restriction_id": "SYN-RESIDUAL-4", "source_sha256": restrict_sha})
    root = tmp_path / "active-repo"
    dst = root / stages.LOCAL_INPUTS[0][1]
    dst.parent.mkdir(parents=True)
    dst.write_text(json.dumps(reg), encoding="utf-8")
    return root


def test_codex_adverse_old_staged_hard_link_is_not_readable_after_a_register_transition(tmp_path, monkeypatch):
    """Replay: S1 staged (hard-linked) a corpus text; the register then restricted it and the CAS object was moved to
    quarantine; the old S1 path stayed linked to the bytes and the stage reader returned them (fbd469a5). Now the stage
    reader is bound to the active register and refuses; quarantine and the planner's S1 invalidation are preserved."""
    fake, rows, ctx, _ = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    inv = json.loads((c.stage_dir("S1") / "INVENTORY.json").read_text(encoding="utf-8"))
    path = f"data/text/{rows[0]['doc_id']}.txt"
    target = next(f["sha256"] for h in inv["hf"] for f in h["files"] if f["path"] == path)
    staged = c.stage_dir("S1") / "cache" / target
    assert staged.is_file()
    linked = staged.stat().st_nlink > 1
    # register transition: the CAS object is quarantined (moved, not deleted), staged alias recorded
    client = repo(fake, tmp_path / "cache", rid=fake_hf.REPO, rev=fake_hf.CANON_REV)
    client.quarantine(target)
    led = [json.loads(x) for x in (tmp_path / "cache" / "quarantine" / hf_fetch.QUARANTINE_LEDGER).read_text(encoding="utf-8").splitlines()]
    assert led[-1]["sha256"] == target and (led[-1]["other_hard_links"] >= 1 if linked else True)
    assert (tmp_path / "cache" / "quarantine" / target).is_file()
    monkeypatch.setattr(stages, "INPUT_REPO", _active_register_repo(tmp_path, target))
    assert code(lambda: stages.Inputs(c, with_s3=False)) == "BUILD_REGISTER_STALE"
    assert not stages.s1_fresh(c)                               # normal planner invalidation unchanged


def test_staged_reads_positive_control_under_the_unchanged_register(tmp_path):
    fake, rows, ctx, _ = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    inp = stages.Inputs(c, with_s3=False)
    inv = inp.inv
    f = next(f for h in inv["hf"] for f in h["files"] if f["path"].startswith("data/text/"))
    assert sha(inp.blob(f["sha256"])) == f["sha256"]


def test_invariant_every_staged_read_is_screened_against_the_active_register(tmp_path, monkeypatch):
    """Independently of transitions: whatever alias reaches a staged object (blob, blob_path, local, reader), a
    SHA-256 the active register restricts is never returned."""
    fake, rows, ctx, _ = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    inp = stages.Inputs(c, with_s3=False)
    f = next(f for h in inp.inv["hf"] for f in h["files"] if f["path"].startswith("data/text/"))
    h = next(h for h in inp.inv["hf"] if f in h["files"])
    real = inp.register
    restricting = register(inp.blob(f["sha256"]))
    monkeypatch.setattr(inp, "register", restricting)
    # the screen closes over the register chosen at construction: rebuild with a restricting register in force
    monkeypatch.setattr(stages, "register_from_bytes", lambda *_a, **_k: restricting)
    inp2 = stages.Inputs(c, with_s3=False)
    for read in (lambda: inp2.blob(f["sha256"]), lambda: inp2.blob_path(f["sha256"]),
                 lambda: inp2.reader(h["repo"], h["revision"])(f["path"])):
        assert code(read) == "BUILD_RESTRICTED_STAGED"
    assert real is not restricting
