"""Cache integrity contract (V3 successor corrective package, 2026-12-14): differential regressions for the four
independently confirmed CAS defects (shared writer state, warm Git/LFS authentication, register transition and
interrupted batches, receipt-archive publication), with positive controls. Synthetic, invented content only; fake
transport; no network. A "fresh process" is simulated by clearing hf_fetch's per-process cache state (writer ownership,
held by this test process, is kept), or by a real child process where ownership matters."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import fake_hf
import test_receipts_transport as receipts
from mimamsa_contract.restricted import register_from_bytes
from mimamsa_kbuild import hf_fetch, real_corpus, stages
from mimamsa_kbuild.errors import BuildRefused

RID, REV, REV2 = "fixture/integrity", "c" * 40, "d" * 40
T = hf_fetch.Transfer(max_workers=2, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def register(data: bytes | None = None, **fields):
    return register_from_bytes(json.dumps({"items": [{
        "restriction_id": "SYN-INTEGRITY", "source_sha256": sha(data or b"unrelated synthetic marker"), **fields}]}).encode())


def fresh_process(monkeypatch):
    monkeypatch.setattr(hf_fetch, "_CACHES", {})


def repo(fake, root, rid=RID, rev=REV, **kw):
    ls, op = fake.transport(rid, rev)
    return hf_fetch.PinnedRepo(rid, rev, root, lister=kw.pop("lister", ls), opener=kw.pop("opener", op),
                               transfer=kw.pop("transfer", T), **kw)


def code(fn):
    with pytest.raises(BuildRefused) as e:
        fn()
    return e.value.code


def disk(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


# ===================================================================================== 3.1 shared writer state
def test_two_instances_constructed_before_either_writes_lose_nothing(tmp_path):
    """The independently reproduced defect: the second save dropped the first instance's tree and index entries."""
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"synthetic x", "y.txt": b"synthetic y"}})
    left, right = repo(fake, tmp_path / "c"), repo(fake, tmp_path / "c")
    assert set(left.fetch(["x.txt"])) == {"x.txt"} and set(right.fetch(["y.txt"])) == {"y.txt"}
    for f in (right.index_file, right.tree_file):
        assert {"x.txt", "y.txt"} <= set(disk(f))
    assert left._index is right._index                    # one shared state per (cache, repo, revision)


def test_interleaved_threads_on_separate_instances_are_lossless(tmp_path):
    files = {f"data/text/{i:03d}.txt": f"synthetic body {i}".encode() for i in range(60)}
    fake = fake_hf.FakeHF({(RID, REV): files})
    insts = [repo(fake, tmp_path / "c") for _ in range(4)]
    errors = []

    def work(k):
        try:
            insts[k].fetch([p for i, p in enumerate(sorted(files)) if i % 4 == k])
        except Exception as exc:   # pragma: no cover - reported below
            errors.append(exc)
    th = [threading.Thread(target=work, args=(k,)) for k in range(4)]
    [t.start() for t in th]
    [t.join() for t in th]
    assert not errors
    assert set(disk(insts[0].index_file)) == set(files)
    assert not list((tmp_path / "c" / "tmp").glob("*.partial"))


def test_same_path_and_identical_content_from_two_instances_publish_once(tmp_path):
    same = b"identical synthetic content" * 20
    fake = fake_hf.FakeHF({(RID, REV): {"a.txt": same, "b.txt": same}})
    a, b = repo(fake, tmp_path / "c"), repo(fake, tmp_path / "c")
    out = []
    th = [threading.Thread(target=lambda r=r, p=p: out.append(r.fetch([p]))) for r, p in ((a, "a.txt"), (b, "a.txt"), (b, "b.txt"))]
    [t.start() for t in th]
    [t.join() for t in th]
    assert all(v["sha256"] == sha(same) for d in out for v in d.values())
    assert set(disk(a.index_file)) == {"a.txt", "b.txt"}
    assert a._object_lock(sha(same)) is b._object_lock(sha(same))


def test_different_repositories_and_revisions_share_one_cache_coherently(tmp_path):
    fake = fake_hf.FakeHF({(RID, REV): {"p.txt": b"rev c"}, (RID, REV2): {"p.txt": b"rev d"}, ("other/repo", REV): {"q.txt": b"o"}})
    r1, r2, r3 = repo(fake, tmp_path / "c"), repo(fake, tmp_path / "c", rev=REV2), repo(fake, tmp_path / "c", rid="other/repo")
    r1.fetch(["p.txt"]), r2.fetch(["p.txt"]), r3.fetch(["q.txt"])
    assert disk(r1.index_file)["p.txt"]["sha256"] == sha(b"rev c")
    assert disk(r2.index_file)["p.txt"]["sha256"] == sha(b"rev d")
    assert set(disk(r3.index_file)) == {"q.txt"}


def test_path_aliases_of_one_cache_root_share_state(tmp_path):
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"x", "y.txt": b"y"}})
    (tmp_path / "c").mkdir()
    a = repo(fake, tmp_path / "c")
    b = repo(fake, tmp_path / "c" / ".." / "c")
    a.fetch(["x.txt"]), b.fetch(["y.txt"])
    assert a._rs is b._rs and set(disk(a.index_file)) == {"x.txt", "y.txt"}


def test_entries_another_process_wrote_are_merged_not_lost(tmp_path, monkeypatch):
    """Process loss and recovery: an instance loaded before another process wrote merges that work when it saves."""
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"x", "y.txt": b"y"}})
    early = repo(fake, tmp_path / "c")
    child = f"""
import sys, json
sys.path[:0] = {[str(Path(hf_fetch.__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]!r}
import fake_hf
from mimamsa_kbuild import hf_fetch
fake = fake_hf.FakeHF({{({RID!r}, {REV!r}): {{"x.txt": b"x"}}}})
ls, op = fake.transport({RID!r}, {REV!r})
r = hf_fetch.PinnedRepo({RID!r}, {REV!r}, sys.argv[1], lister=ls, opener=op,
                        transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0))
print(sorted(r.fetch(["x.txt"])))
"""
    out = subprocess.run([sys.executable, "-B", "-c", child, str(tmp_path / "c")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    early.fetch(["y.txt"])                                 # this process now takes ownership and saves
    assert set(disk(early.index_file)) == {"x.txt", "y.txt"}


def test_concurrent_readers_never_see_unverified_entries(tmp_path):
    files = {f"f{i}.txt": f"r{i}".encode() for i in range(20)}
    fake = fake_hf.FakeHF({(RID, REV): files})
    w = repo(fake, tmp_path / "c")
    seen, stop = [], threading.Event()

    def reader():
        r = repo(fake, tmp_path / "c")
        while not stop.is_set():
            for p in files:
                c = r.cached(p)
                if c is not None:
                    seen.append(c["sha256"] == sha(files[p]))
    t = threading.Thread(target=reader)
    t.start()
    w.fetch(sorted(files))
    stop.set()
    t.join()
    assert all(seen)


# ===================================================================================== 3.2 warm Git/LFS authentication
def _substitute(client, path, data):
    b = client.cas_path(sha(data))
    b.parent.mkdir(parents=True, exist_ok=True)
    b.write_bytes(data)
    idx = disk(client.index_file)
    idx[path] = {"sha256": sha(data), "bytes": len(data)}
    client.index_file.write_text(json.dumps(idx), encoding="utf-8")


@pytest.mark.parametrize("lfs", [False, True])
def test_self_consistent_substitute_is_never_reused(tmp_path, monkeypatch, lfs):
    """The reproduced defect: a warm alias to a self-consistent CAS object that contradicts the unchanged pinned tree
    was reused without transport. Same process: refused as a contradiction. Fresh process: rejected for reuse
    (bytes do not match the pinned identity) and the authentic bytes are fetched."""
    original, substitute = b"authentic synthetic page\n", b"independent synthetic substitute\n"
    fake = fake_hf.FakeHF({(RID, REV): {"data/text/d.txt": original}}, lfs_suffixes=(".txt",) if lfs else ())
    first = repo(fake, tmp_path / "c")
    first.fetch(["data/text/d.txt"])
    _substitute(first, "data/text/d.txt", substitute)
    assert code(lambda: repo(fake, tmp_path / "c").fetch(["data/text/d.txt"])) == "BUILD_CACHE_CORRUPT"
    fresh_process(monkeypatch)
    fake.opened.clear()
    got = repo(fake, tmp_path / "c").fetch(["data/text/d.txt"])
    assert got["data/text/d.txt"]["sha256"] == sha(original) and fake.opened == ["data/text/d.txt"]
    assert disk(first.index_file)["data/text/d.txt"]["sha256"] == sha(original)
    assert (first.cas_path(sha(substitute))).read_bytes() == substitute        # left as found, never deleted


def test_offline_retained_authority_refuses_rather_than_reusing_a_substitute(tmp_path, monkeypatch):
    original = b"authentic synthetic page\n"
    fake = fake_hf.FakeHF({(RID, REV): {"data/text/d.txt": original}})
    first = repo(fake, tmp_path / "c")
    first.fetch(["data/text/d.txt"])
    _substitute(first, "data/text/d.txt", b"substitute\n")
    fresh_process(monkeypatch)

    def offline(_):
        raise BuildRefused("BUILD_INPUT_MISSING", "offline", "S1")
    r = hf_fetch.PinnedRepo(RID, REV, tmp_path / "c", lister=offline, opener=offline, transfer=T, authority="retained")
    assert code(lambda: r.fetch(["data/text/d.txt"])) == "BUILD_INPUT_MISSING"


@pytest.mark.parametrize("bad", [
    {"sha256": "not-hex", "bytes": 5}, {"sha256": "a" * 64, "bytes": "5"}, {"sha256": "a" * 64}, "string", None])
def test_malformed_index_identity_is_never_reused(tmp_path, monkeypatch, bad):
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"x"}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["x.txt"])
    idx = disk(r.index_file)
    idx["x.txt"] = bad
    r.index_file.write_text(json.dumps(idx), encoding="utf-8")
    fresh_process(monkeypatch)
    fake.opened.clear()
    assert repo(fake, tmp_path / "c").cached("x.txt") is None
    repo(fake, tmp_path / "c").fetch(["x.txt"])
    assert fake.opened == ["x.txt"]


@pytest.mark.parametrize("mutate", [
    lambda e: dict(e, blob_id="0" * 40), lambda e: dict(e, size=e["size"] + 1), lambda e: dict(e, blob_id="short"),
    lambda e: {"size": e["size"]}])
def test_retained_tree_that_contradicts_or_lacks_identity_never_authorises_reuse(tmp_path, monkeypatch, mutate):
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"synthetic x"}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["x.txt"])
    tree = disk(r.tree_file)
    tree["x.txt"] = mutate(tree["x.txt"])
    r.tree_file.write_text(json.dumps(tree), encoding="utf-8")
    fresh_process(monkeypatch)
    live = repo(fake, tmp_path / "c")
    with pytest.raises(BuildRefused) as e:
        live.fetch(["x.txt"])                             # live authority: the pinned listing contradicts the record
    assert e.value.code in ("BUILD_CACHE_CORRUPT",)
    fresh_process(monkeypatch)
    ret = repo(fake, tmp_path / "c", authority="retained")
    assert ret.cached("x.txt") is None                    # retained authority: not reusable either


def test_retained_entry_for_a_path_the_revision_does_not_list_refuses(tmp_path, monkeypatch):
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"x"}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["x.txt"])
    del fake.trees[(RID, REV)]["x.txt"]
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c").fetch(["x.txt"])) == "BUILD_CACHE_CORRUPT"


def test_retained_prefix_listing_is_authenticated_and_complete(tmp_path, monkeypatch):
    fake = fake_hf.FakeHF({(RID, REV): {"data/meta/a.json": b"{}", "data/meta/b.json": b"[]"}})
    r = repo(fake, tmp_path / "c")
    assert r.list_prefix("data/meta") == ["data/meta/a.json", "data/meta/b.json"]
    tree = disk(r.tree_file)
    tree["prefix:data/meta/"] = {"files": ["data/meta/a.json"]}          # a file hidden from the retained record
    r.tree_file.write_text(json.dumps(tree), encoding="utf-8")
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c").list_prefix("data/meta")) == "BUILD_CACHE_CORRUPT"
    tree["prefix:data/meta/"] = {"files": ["data/meta/a.json", "data/meta/zz.json"]}   # names an unlisted file
    r.tree_file.write_text(json.dumps(tree), encoding="utf-8")
    fresh_process(monkeypatch)
    assert code(lambda: repo(fake, tmp_path / "c", authority="retained").list_prefix("data/meta")) == "BUILD_CACHE_CORRUPT"


def test_explicit_authoritative_sha_mismatch_is_not_reused_and_malformed_pin_refuses(tmp_path):
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"x"}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["x.txt"])
    assert r.cached("x.txt", "f" * 64) is None
    assert code(lambda: r.fetch(["x.txt"], expected_sha256={"x.txt": "f" * 64})) == "BUILD_INPUT_HASH"
    assert code(lambda: r.fetch(["x.txt"], expected_sha256={"x.txt": "bad"})) == "BUILD_INPUT_HASH"


def test_byte_consumption_boundary_reverifies(tmp_path):
    fake = fake_hf.FakeHF({(RID, REV): {"x.txt": b"synthetic x"}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["x.txt"])
    r.cas_path(sha(b"synthetic x")).write_bytes(b"synthetic y")
    assert code(lambda: r.read("x.txt")) == "BUILD_CACHE_CORRUPT"


def _real_area(tmp_path):
    from mimamsa_kbuild.cli import make_context
    from mimamsa_kbuild.devkeys import ensure_dev_key
    from mimamsa_kbuild.fixture_mirror import prepare
    from test_s3a import _fake_real
    mirror = tmp_path / "mirror"
    prepare(mirror)
    spec, plan_path, fake, rows, _ = _fake_real(tmp_path, mirror)
    key = ensure_dev_key(tmp_path / "k.key")

    def ctx(name):
        c = make_context(spec, tmp_path / name, None, key, None, apply=False, fetch_plan=plan_path, hf_cache=tmp_path / "cache")
        c.hf_transport = fake.routed()
        return c
    return fake, rows, ctx, plan_path


@pytest.mark.parametrize("lfs", [False, True])
def test_actual_s1_never_inventories_a_substituted_warm_object(tmp_path, monkeypatch, lfs):
    """Replays the reviewer's S1 path: warm S1, substitute a self-consistent object for one corpus text, then a new S1.
    Old code inventoried the substitute and S2 conversion selected it. Now: same process refuses; a fresh process
    re-fetches the authentic bytes, so the new inventory carries the pinned identity."""
    fake, rows, ctx, _ = _real_area(tmp_path)
    if lfs:
        fake.lfs_suffixes += (".txt",)
    doc = rows[0]["doc_id"]
    path = f"data/text/{doc}.txt"
    original = fake.trees[(fake_hf.REPO, fake_hf.CANON_REV)][path]
    warm = ctx("warm")
    stages.s1_fetch(warm, warm.stage_dir("S1"))
    assert stages.s1_fresh(warm)
    client = repo(fake, tmp_path / "cache", rid=fake_hf.REPO, rev=fake_hf.CANON_REV)
    _substitute(client, path, b"[[page 1]]\nIndependent synthetic test page.\n")
    assert not stages.s1_fresh(warm)                       # the recorded inventory no longer matches (unchanged)
    same = ctx("same-process")
    assert code(lambda: stages.s1_fetch(same, same.stage_dir("S1"))) == "BUILD_CACHE_CORRUPT"
    fresh_process(monkeypatch)
    fake.opened.clear()
    new = ctx("fresh-process")
    stages.s1_fetch(new, new.stage_dir("S1"))
    assert path in fake.opened                             # transport used for the authentic bytes
    inv = json.loads((new.stage_dir("S1") / "INVENTORY.json").read_text(encoding="utf-8"))
    files = {f["path"]: f["sha256"] for h in inv["hf"] for f in h["files"]}
    assert files[path] == sha(original)


def test_offline_resume_of_an_untouched_cache_stays_fresh(tmp_path, monkeypatch):
    """Positive control: legitimate warm reuse and offline resume continue to work."""
    fake, _, ctx, _ = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    fresh_process(monkeypatch)
    assert stages.s1_fresh(c)
    fake.opened.clear()
    again = ctx("b2")
    stages.s1_fetch(again, again.stage_dir("S1"))
    assert fake.opened == []                               # live reuse lists but downloads nothing
    assert (again.stage_dir("S1") / "INVENTORY.json").read_bytes() == (c.stage_dir("S1") / "INVENTORY.json").read_bytes()


# ===================================================================================== 3.3 restricted content
@pytest.mark.parametrize("lfs", [False, True])
def test_sha_restriction_added_later_denies_warm_reuse_and_quarantines(tmp_path, monkeypatch, lfs):
    content = b"synthetic classification change"
    fake = fake_hf.FakeHF({(RID, REV): {"identity.bin": content}, (RID, REV2): {"alias.bin": content}},
                          lfs_suffixes=(".bin",) if lfs else ())
    repo(fake, tmp_path / "c").fetch(["identity.bin"], register=register())
    other = repo(fake, tmp_path / "c", rev=REV2)
    other.fetch(["alias.bin"], register=register())
    fresh_process(monkeypatch)
    fake.opened.clear()
    warm = repo(fake, tmp_path / "c")
    assert warm.fetch(["identity.bin"], register=register(content)) == {} and fake.opened == []
    assert not warm.cas_path(sha(content)).exists()
    assert (tmp_path / "c" / "quarantine" / sha(content)).read_bytes() == content    # moved, preserved
    assert "identity.bin" not in disk(warm.index_file)
    assert "alias.bin" not in disk(other.index_file)       # every alias blocked, other revision included
    fresh_process(monkeypatch)
    assert repo(fake, tmp_path / "c", rev=REV2).fetch(["alias.bin"], register=register(content)) == {}
    assert not warm.cas_path(sha(content)).exists()        # the cold re-fetch was screened before publication


def test_path_or_doc_id_denial_keeps_an_independent_alias_usable(tmp_path):
    content = b"shared synthetic bytes"
    fake = fake_hf.FakeHF({(RID, REV): {"denied.txt": content, "permitted.txt": content}})
    r = repo(fake, tmp_path / "c")
    r.fetch(["denied.txt", "permitted.txt"])
    assert r.fetch(["denied.txt"], register=register(hosted_paths=["denied.txt"])) == {}
    assert r.fetch(["denied.txt"], register=register(doc_id="denied-fixture-id"), doc_ids={"denied.txt": "denied-fixture-id"}) == {}
    assert r.cas_path(sha(content)).is_file() and not (tmp_path / "c" / "quarantine").exists()
    assert set(r.fetch(["permitted.txt"], register=register(hosted_paths=["denied.txt"]))) == {"permitted.txt"}


def test_cold_denied_content_is_screened_before_publication(tmp_path):
    content = b"synthetic denied content"
    fake = fake_hf.FakeHF({(RID, REV): {"g.txt": content}})
    r = repo(fake, tmp_path / "c")
    assert r.fetch(["g.txt"], register=register(content)) == {}
    assert not r.cas_path(sha(content)).exists() and "g.txt" not in disk(r.index_file)
    assert not list((tmp_path / "c" / "tmp").glob("*.partial"))


def test_interrupted_concurrent_batch_never_persists_a_denied_sibling(tmp_path):
    """The reproduced defect: with a sibling transfer failing, the denied object persisted in CAS and index and a new
    client returned it under the same denying register."""
    private, allowed = b"synthetic denied content", b"synthetic accepted content"
    fake = fake_hf.FakeHF({(RID, REV): {"a.txt": private, "b.txt": allowed, "z.txt": b"failed transfer"}})
    _, normal = fake.transport(RID, REV)
    screened = threading.Event()

    def opener(path):
        if path == "z.txt":
            assert screened.wait(5)
            raise OSError("controlled transport failure")
        yield from normal(path)
    r = repo(fake, tmp_path / "c", opener=opener)
    real = r._download

    def observed(path, *a):
        try:
            return real(path, *a)
        finally:
            if path == "a.txt":
                screened.set()
    r._download = observed
    deny = register(private)
    assert code(lambda: r.fetch(["a.txt", "b.txt", "z.txt"], register=deny)) == "BUILD_FETCH_FAILED"
    idx = disk(r.index_file)
    assert "a.txt" not in idx and "b.txt" in idx and "z.txt" not in idx
    assert not r.cas_path(sha(private)).exists()
    assert repo(fake, tmp_path / "c").fetch(["a.txt"], register=deny) == {}


def test_real_layout_fetch_does_not_hand_a_denied_warm_derivative_to_conversion(tmp_path):
    """Replays the reviewer's downstream case: after a warm S1, a SHA restriction must keep the derivative out of the
    fetched set, so conversion never sees it (the unsigned bundle guard remains a later, independent barrier)."""
    fake, rows, ctx, plan_path = _real_area(tmp_path)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    doc = rows[-1]["doc_id"]
    path = f"data/text/{doc}.txt"
    original = fake.trees[(fake_hf.REPO, fake_hf.CANON_REV)][path]
    ls, op = fake.routed()
    got = real_corpus.fetch_sources(json.loads(plan_path.read_bytes()), cache_root=tmp_path / "cache",
                                    register=register(original), transfer=T, lister=ls, opener=op)
    assert path not in got["hf"][(fake_hf.REPO, fake_hf.CANON_REV)]


# ===================================================================================== 3.4 receipt-archive members
def _archive_setup(tmp_path, n=2, name="cache"):
    recs = receipts.receipts(n)
    tar, lst = receipts.archive(recs), receipts.receipt_list(recs)
    pin = receipts.transport_pin(tar, lst, len(recs))
    fake, subject = receipts.repo_for(tmp_path, {pin["archive_path"]: tar, pin["receipt_list_path"]: lst}, name=name)
    return recs, pin, fake, subject


def test_archive_member_denied_by_the_register_is_not_published_or_returned(tmp_path):
    recs, pin, _, subject = _archive_setup(tmp_path)
    name, data = sorted(recs.items())[0]
    got = stages._transported_receipts(subject, pin, receipts.BASE, register(data), hf_fetch.FetchStats())
    assert receipts.BASE + name not in got and not subject.cas_path(sha(data)).exists()
    other, odata = sorted(recs.items())[1]
    assert got[receipts.BASE + other]["sha256"] == sha(odata) and subject.cas_path(sha(odata)).read_bytes() == odata


def test_archive_never_rewrites_a_corrupt_object_even_as_owner(tmp_path):
    recs, pin, _, subject = _archive_setup(tmp_path)
    name, data = sorted(recs.items())[0]
    broken = subject.cas_path(sha(data))
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_bytes(b"synthetic incomplete object")
    assert code(lambda: stages._transported_receipts(subject, pin, receipts.BASE, register(), hf_fetch.FetchStats())) \
        == "BUILD_CACHE_CORRUPT"
    assert broken.read_bytes() == b"synthetic incomplete object"


def test_member_bytes_must_match_the_authenticated_list(tmp_path):
    _, _, _, subject = _archive_setup(tmp_path)
    assert code(lambda: subject.publish_member("x", b"bytes", "0" * 64)) == "BUILD_INPUT_HASH"


ARCHIVE_CHILD = r"""
import sys, json
sys.path[:0] = [sys.argv[1], sys.argv[2], sys.argv[5]]
import test_receipts_transport as receipts
from mimamsa_kbuild import hf_fetch, stages
from mimamsa_kbuild.errors import BuildRefused
from mimamsa_contract.restricted import register_from_bytes
recs = receipts.receipts(2)
tar, lst = receipts.archive(recs), receipts.receipt_list(recs)
pin = receipts.transport_pin(tar, lst, len(recs))
def no_network(_):
    raise AssertionError("no network")
subject = hf_fetch.PinnedRepo(receipts.fake_hf.REPO, receipts.REV, sys.argv[3], lister=no_network, opener=no_network,
                              authority="retained",
                              transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0))
reg = register_from_bytes(json.dumps({"items": [{"restriction_id": "SYN", "source_sha256": "e" * 64}]}).encode())
try:
    stages._transported_receipts(subject, pin, receipts.BASE, reg, hf_fetch.FetchStats())
    print("ACCEPTED")
except BuildRefused as exc:
    print("REFUSED", exc.code)
"""


@pytest.mark.parametrize("case", ["missing", "corrupt", "valid"])
def test_a_non_owner_process_cannot_create_or_rewrite_archive_members(tmp_path, case):
    """The reproduced defect: a second process, refused normal writer ownership, still created a missing member and
    rewrote a corrupt one through the archive path. Now the archive path uses the same ownership rule; a non-owner may
    only read members that already verify."""
    recs, pin, _, subject = _archive_setup(tmp_path)
    subject.fetch([pin["archive_path"], pin["receipt_list_path"]])
    subject.list_prefix(receipts.BASE + "registers/receipts")       # this process now owns the cache
    first, second = sorted(recs)
    if case == "valid":
        stages._transported_receipts(subject, pin, receipts.BASE, register(), hf_fetch.FetchStats())
    else:
        subject.cas_path(sha(recs[second])).unlink(missing_ok=True)
        if case == "corrupt":
            p = subject.cas_path(sha(recs[first]))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"synthetic incomplete object")
    before = {p: p.read_bytes() for p in (subject.cache / "cas").rglob("*") if p.is_file()}
    kb = Path(hf_fetch.__file__).resolve().parents[1]
    contract = kb.parent / "contract"
    out = subprocess.run([sys.executable, "-B", "-c", ARCHIVE_CHILD, str(kb), str(Path(__file__).resolve().parent),
                          str(subject.cache), "x", str(contract)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    after = {p: p.read_bytes() for p in (subject.cache / "cas").rglob("*") if p.is_file()}
    assert after == before                                  # nothing created or rewritten by the non-owner
    expected = {"missing": "REFUSED BUILD_CACHE_LOCKED", "corrupt": "REFUSED BUILD_CACHE_CORRUPT", "valid": "ACCEPTED"}[case]
    assert out.stdout.strip() == expected


def test_positive_control_full_archive_extraction(tmp_path):
    recs, pin, _, subject = _archive_setup(tmp_path, n=5)
    got = stages._transported_receipts(subject, pin, receipts.BASE, register(), hf_fetch.FetchStats())
    for name, data in recs.items():
        assert got[receipts.BASE + name]["sha256"] == sha(data) and subject.cas_path(sha(data)).read_bytes() == data
