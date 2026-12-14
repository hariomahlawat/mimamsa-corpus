"""Independent adverse probes of the residual corrections 1-4 (fetch cache, quarantine, envelopes, staged reads).
usage: python -B adv_kbuild.py <candidate checkout> <scratch dir>
One JSON line per probe. Observations only: nothing is asserted to pass. Synthetic invented bytes, fake transport,
no network, nothing written outside <scratch dir>. The candidate checkout is never modified."""
import json
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

CO, SCR = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SCR.mkdir(parents=True, exist_ok=True)
PATHS = [str(CO / "app" / "kbuild"), str(CO / "app" / "kbuild" / "tests"), str(CO / "app" / "contract"),
         str(CO / "app" / "importer"), str(CO / "tests"), str(CO / "tools" / "legal_audit")]
sys.path[:0] = PATHS

import fake_hf  # noqa: E402
from mimamsa_kbuild import hf_fetch, stages  # noqa: E402
from mimamsa_kbuild.errors import BuildRefused  # noqa: E402
from mimamsa_contract.restricted import register_from_bytes  # noqa: E402
import hashlib  # noqa: E402

RID, REV = "fixture/adverse", "a" * 40
T = hf_fetch.Transfer(max_workers=2, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def emit(case, **kw):
    print(json.dumps({"case": case, **kw}, sort_keys=True), flush=True)


def tmp(name):
    return Path(tempfile.mkdtemp(prefix=name + "-", dir=SCR))


def refused(fn):
    try:
        return None, fn()
    except BuildRefused as exc:
        return exc.code, None


def fresh():
    """A new 'process' as far as cache state goes (writer ownership of this real process is kept)."""
    hf_fetch._CACHES.clear()


def repo(fake, root, **kw):
    ls, op = fake.transport(RID, REV)
    return hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T, **kw)


def register(data=None, **fields):
    return register_from_bytes(json.dumps({"items": [{"restriction_id": "SYN-ADV", "source_sha256": sha(data or b"unrelated synthetic marker"), **fields}]}).encode())


def disk(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


import os
ONLY = os.environ.get("ADV_ONLY")


def case(fn):
    if ONLY and not fn.__name__.startswith(ONLY):
        return fn
    try:
        fn()
    except Exception as exc:
        emit(fn.__name__, outcome="PROBE_ERROR", error=f"{type(exc).__name__}: {exc}"[:300], tb=traceback.format_exc()[-700:])
    return fn


# ---------------------------------------------------------------- K1: identity merged from disk at ownership claim
@case
def k1_identity_merged_at_claim():
    for lfs in (False, True):
        for served in ("alternate", "authentic"):
            for when in ("before_construction", "after_construction"):
                fresh()
                root = tmp("k1")
                authentic, alternate = b"authentic synthetic text\n", b"alternate synthetic fixture bytes\n"
                path = "data/text/r.txt"
                fake = fake_hf.FakeHF({(RID, REV): {path: authentic}}, lfs_suffixes=(".txt",) if lfs else ())
                forged = json.dumps({path: fake._entry(path, alternate)})
                tf = root / "trees" / RID.replace("/", "--") / f"{REV}.json"
                if when == "before_construction":
                    tf.parent.mkdir(parents=True)
                    tf.write_text(forged, encoding="utf-8")
                subject = repo(fake, root)          # not yet a writer; in-memory tree as loaded now
                if when == "after_construction":     # state that reaches disk between load and the ownership claim
                    tf.parent.mkdir(parents=True, exist_ok=True)
                    tf.write_text(forged, encoding="utf-8")
                if served == "alternate":
                    fake.tamper[path] = alternate
                fake.listed.clear()
                code, got = refused(lambda: subject.fetch([path]))
                ixf = root / "index" / RID.replace("/", "--") / f"{REV}.json"
                idx = disk(ixf) if ixf.is_file() else {}
                emit("K1 forged tree identity, no index", lfs=lfs, served=served, forged_written=when,
                     outcome="REFUSED " + code if code else "ACCEPTED",
                     listed_live=path in fake.listed,
                     alternate_indexed=idx.get(path, {}).get("sha256") == sha(alternate),
                     alternate_object_in_cas=subject.cas_path(sha(alternate)).exists(),
                     authenticated_set_has_path=path in subject._rs.authenticated)


# ---------------------------------------------------------------- K2: quarantine landing between tombstone check and publish
@case
def k2_quarantine_between_check_and_publish():
    fresh()
    root = tmp("k2")
    data = b"synthetic content later restricted\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.bin": data}}, lfs_suffixes=())
    subject, other = repo(fake, root), repo(fake, root)
    real_publish = subject._publish

    def publish(tmpf, s, size, path, **kw):     # the interleaving: another instance quarantines `s` after the tombstone check
        other.quarantine(s)
        return real_publish(tmpf, s, size, path, **kw)
    subject._publish = publish
    code, got = refused(lambda: subject.fetch(["a.bin"]))
    tomb = hf_fetch._tombstones(subject._cs)
    emit("K2 quarantine between tombstone check and publication",
         outcome="REFUSED " + code if code else "RETURNED",
         returned_tombstoned_sha=bool(got) and got.get("a.bin", {}).get("sha256") in tomb,
         tombstoned=sha(data) in tomb, object_live_in_cas=subject.cas_path(sha(data)).exists(),
         alias_in_disk_index="a.bin" in disk(subject.index_file), cached_after=subject.cached("a.bin") is not None)


# ---------------------------------------------------------------- K3: ledger loss and torn ledger tail
@case
def k3_ledger_loss_and_torn_tail():
    fresh()
    root = tmp("k3")
    data = b"synthetic quarantined content\n"
    fake = fake_hf.FakeHF({(RID, REV): {"a.bin": data, "b.bin": b"synthetic other\n"}}, lfs_suffixes=())
    r = repo(fake, root)
    r.fetch(["a.bin", "b.bin"])
    r.quarantine(sha(data))
    led = root / "quarantine" / hf_fetch.QUARANTINE_LEDGER
    code_before, _ = refused(lambda: repo(fake, root).fetch(["a.bin"]))
    saved = led.read_bytes()
    led.unlink()                                   # the ledger is lost; the quarantined object is still in quarantine/
    fresh()
    # ADAPTED (closure replay): construction itself may refuse now; it is inside refused() so the refusal is recorded
    code_after, r2 = refused(lambda: repo(fake, root))
    if r2 is not None:
        code_after, got = refused(lambda: r2.fetch(["a.bin"]))
    emit("K3a ledger lost while the quarantined object remains", before="REFUSED " + str(code_before),
         after="REFUSED " + code_after if code_after else "READMITTED",
         quarantined_object_still_present=(root / "quarantine" / sha(data)).is_file(),
         object_live_in_cas_again=r.cas_path(sha(data)).exists(), alias_in_disk_index="a.bin" in disk(r.index_file))  # ADAPTED: same root, r2 may not exist
    led.write_bytes(saved + b'{"sha256": "ab')    # a torn final line (writer lost mid-append)
    fresh()
    r3 = repo.__call__(fake, root) if False else None
    code_ctor, r3 = refused(lambda: repo(fake, root))
    code_cached = refused(lambda: r3.cached("b.bin"))[0] if r3 is not None else None
    emit("K3b torn ledger tail", construction="REFUSED " + code_ctor if code_ctor else "OK", cached_unrelated_path=code_cached)


# ---------------------------------------------------------------- K4: real second process quarantines; stale reader then writes
CHILD = r"""
import sys, json
sys.path[:0] = json.loads(sys.argv[1])
import fake_hf
from mimamsa_kbuild import hf_fetch
RID, REV = "fixture/adverse", "a" * 40
files = json.loads(sys.argv[3])
fake = fake_hf.FakeHF({(RID, REV): {k: v.encode() for k, v in files.items()}}, lfs_suffixes=())
ls, op = fake.transport(RID, REV)
r = hf_fetch.PinnedRepo(RID, REV, sys.argv[2], lister=ls, opener=op,
                        transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0))
if sys.argv[4] == "fetch":
    r.fetch(sorted(files))
else:
    r.quarantine(sys.argv[4])
print("ok")
"""


@case
def k4_cross_process_stale_reader():
    root = tmp("k4")
    files = {"a.bin": "synthetic shared content\n", "alias.bin": "synthetic shared content\n", "b.bin": "synthetic other\n",
             "c.bin": "synthetic third\n"}
    x = sha(files["a.bin"].encode())

    def child(what, subset):
        p = subprocess.run([sys.executable, "-B", "-c", CHILD, json.dumps(PATHS), str(root),
                            json.dumps({k: files[k] for k in subset}), what], capture_output=True, text=True, timeout=120)
        return p.stdout.strip() or p.stderr.strip()[-200:]
    c1 = child("fetch", ["a.bin", "alias.bin", "b.bin"])
    hf_fetch._CACHES.clear()
    hf_fetch._CACHE_OWNERS.pop(hf_fetch._cache_key(root), None)
    fake = fake_hf.FakeHF({(RID, REV): {k: v.encode() for k, v in files.items()}}, lfs_suffixes=())
    stale = repo(fake, root)                        # loads the index with both aliases; not a writer
    held_before = sorted(p for p, e in stale._index.items() if e["sha256"] == x)
    c2 = child(x, ["a.bin"])                        # a different process quarantines the content and exits
    cached = stale.cached("a.bin")
    read_code = refused(lambda: stale.read("alias.bin"))[0]
    code_new, _ = refused(lambda: stale.fetch(["c.bin"]))          # the stale instance becomes the writer and saves
    idx = disk(stale.index_file)
    code_again, _ = refused(lambda: stale.fetch(["a.bin"]))
    emit("K4 stale reader of another process after a real-process quarantine", child_fetch=c1, child_quarantine=c2,
         aliases_held_before=held_before, cached_after=cached is not None, read_after=read_code,
         unrelated_write="REFUSED " + code_new if code_new else "OK",
         aliases_on_disk_after_write=sorted(p for p, e in idx.items() if e["sha256"] == x),
         aliases_in_memory_after_write=sorted(p for p, e in stale._index.items() if e["sha256"] == x),
         refetch_of_quarantined="REFUSED " + code_again if code_again else "READMITTED",
         object_in_quarantine=(root / "quarantine" / x).is_file(), object_in_cas=stale.cas_path(x).exists())


# ---------------------------------------------------------------- K5: envelope and receipt-list containment
@case
def k5_envelope_containment():
    import test_receipts_transport as rc
    for deny in ("sha", "path"):
        for warm in (False, True):
            fresh()
            root = tmp("k5")
            recs = rc.receipts(4)
            tar, lst = rc.archive(recs), rc.receipt_list(recs)
            pin = rc.transport_pin(tar, lst, len(recs))
            fake, subject = rc.repo_for(root, {pin["archive_path"]: tar, pin["receipt_list_path"]: lst})
            name, data = sorted(recs.items())[2]
            if warm:                                 # an earlier permitted run published every member and both containers
                stages._transported_receipts(subject, pin, rc.BASE, register(), hf_fetch.FetchStats())
            reg = register(data) if deny == "sha" else register(hosted_paths=[rc.BASE + name])
            stats = hf_fetch.FetchStats()
            code, got = refused(lambda: stages._transported_receipts(subject, pin, rc.BASE, reg, stats))
            got = got or {}
            leaks = []
            for p, e in got.items():
                b = subject.cas_path(e["sha256"]).read_bytes()
                if data in b or name.encode() in b or sha(data).encode() in b:
                    leaks.append(p.rsplit("/", 1)[-1][:16])
            emit("K5 denied archive member", deny=deny, warm_cache=warm, outcome="REFUSED " + code if code else "RETURNED",
                 containers_returned=sorted(k.rsplit("/", 1)[-1] for k in got if k in (pin["archive_path"], pin["receipt_list_path"])),
                 denied_member_returned=rc.BASE + name in got, allowed_members_returned=sum(1 for n in recs if rc.BASE + n in got),
                 returned_files_naming_or_containing_denied=leaks,
                 denied_object_in_cas=subject.cas_path(sha(data)).exists(),
                 denied_object_in_quarantine=(root / "cache" / "quarantine" / sha(data)).is_file(),
                 containers_still_indexed_in_fetch_cache=sorted(k.rsplit("/", 1)[-1] for k in subject._index
                                                                if k in (pin["archive_path"], pin["receipt_list_path"])),
                 log=[{k: v for k, v in e.items() if k != "path"} for e in stats.log if e.get("status") == "RECEIPTS_TRANSPORT"][-1:])


# ---------------------------------------------------------------- K6: staged reader and register transition
@case
def k6_staged_reader_register_transition():
    from test_cas_integrity_contract import _real_area
    fresh()
    root = tmp("k6")
    fake, rows, ctx, _ = _real_area(root)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    inv = json.loads((c.stage_dir("S1") / "INVENTORY.json").read_text(encoding="utf-8"))
    path = f"data/text/{rows[0]['doc_id']}.txt"
    h = next(h for h in inv["hf"] for f in h["files"] if f["path"] == path)
    target = next(f["sha256"] for f in h["files"] if f["path"] == path)
    old = stages.Inputs(c, with_s3=False)            # constructed BEFORE the transition
    # the transition: the active register now restricts the staged content
    src = stages.INPUT_REPO / stages.LOCAL_INPUTS[0][1]
    reg = json.loads(src.read_text(encoding="utf-8"))
    reg.setdefault("items", []).append({"restriction_id": "SYN-ADV-6", "source_sha256": target})
    active = root / "active-repo"
    (active / stages.LOCAL_INPUTS[0][1]).parent.mkdir(parents=True)
    (active / stages.LOCAL_INPUTS[0][1]).write_text(json.dumps(reg), encoding="utf-8")
    keep = stages.INPUT_REPO
    stages.INPUT_REPO = active
    try:
        routes = {}
        for nm, fn in (("blob", lambda: old.blob(target)), ("blob_path", lambda: old.blob_path(target).read_bytes()),
                       ("reader", lambda: old.reader(h["repo"], h["revision"])(path))):
            code, got = refused(fn)
            routes[nm] = "REFUSED " + code if code else ("BYTES_RETURNED" if got is not None and sha(got) == target else "OTHER")
        new_code, _ = refused(lambda: stages.Inputs(c, with_s3=False))
        fresh_s1 = stages.s1_fresh(c)
        inv_code, _ = refused(lambda: stages.collect_inventory(c, offline=True))
        work = root / "s2work"
        work.mkdir()
        try:
            s2_code, _ = refused(lambda: stages.s2_validate(c, work))
            s2 = "REFUSED " + s2_code if s2_code else "RAN"
        except Exception as exc:   # the fixture has no S0 output: stage entry not exercised here
            s2 = "NOT_EXERCISED " + type(exc).__name__
        direct = (c.stage_dir("S1") / "cache" / target)
        emit("K6 staged reader across a register transition", instance_constructed_before_transition=routes,
             new_reader="REFUSED " + new_code if new_code else "CONSTRUCTED", s1_fresh=fresh_s1,
             inventory_under_new_register="REFUSED " + inv_code if inv_code else "OK",
             next_stage_entry=s2,
             staged_file_still_on_disk=direct.is_file(), staged_link_count=direct.stat().st_nlink if direct.is_file() else None)
    finally:
        stages.INPUT_REPO = keep


# ---------------------------------------------------------------- K7: identity well-formedness, cache rule vs reconcile rule
@case
def k7_wellformed_rule_differential():
    import miml_public_reconcile as R
    h40, h64 = "a" * 40, "b" * 64
    battery = {
        "ok_git": {"size": 1, "blob_id": h40, "lfs_sha256": None}, "ok_lfs": {"size": 1, "blob_id": h40, "lfs_sha256": h64},
        "null": None, "list": [], "string": "x", "int": 1, "empty": {}, "bool_size": {"size": True, "blob_id": h40},
        "neg_size": {"size": -1, "blob_id": h40}, "float_size": {"size": 1.0, "blob_id": h40}, "str_size": {"size": "1", "blob_id": h40},
        "no_ids": {"size": 1}, "upper_blob": {"size": 1, "blob_id": "A" * 40}, "short_blob": {"size": 1, "blob_id": "a" * 39},
        "blob_newline": {"size": 1, "blob_id": h40 + "\n"}, "lfs_newline": {"size": 1, "blob_id": h40, "lfs_sha256": h64 + "\n"},
        "lfs_only": {"size": 0, "lfs_sha256": h64}, "bad_lfs": {"size": 1, "blob_id": h40, "lfs_sha256": "zz"},
        "blob_int": {"size": 1, "blob_id": 5}, "huge_size": {"size": 10 ** 30, "blob_id": h40}}
    diff = {k: [hf_fetch._well_formed_tree_entry(v), R.well_formed_entry(v)] for k, v in battery.items()
            if bool(hf_fetch._well_formed_tree_entry(v)) != bool(R.well_formed_entry(v))}
    emit("K7 tree-identity rule: fetch cache versus reconcile tool", cases=len(battery), disagreements=diff,
         expected_sha_with_newline_accepted_by_fetch=bool(hf_fetch.HEX64.match(h64 + "\n")))
