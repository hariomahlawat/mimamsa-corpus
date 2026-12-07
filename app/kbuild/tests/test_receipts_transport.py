"""Receipts transport (S1): receipts read from a pinned tar archive are the same canonical paths and bytes the loose
listing yields; every malformed archive, list or loose copy refuses. Synthetic receipts only (plus an optional
differential check against the audit reader on the real archive when it is present locally)."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import tarfile
from pathlib import Path

import pytest

import fake_hf
from mimamsa_kbuild import REPO, hf_fetch, real_corpus
from mimamsa_kbuild import receipts_transport as rt
from mimamsa_kbuild.errors import BuildRefused
from mimamsa_kbuild.hf_fetch import FetchStats
from mimamsa_kbuild.stages import _transported_receipts

REV = "3" * 40
GID = "CG-20261207-syn-transport-0000000a"
BASE = f"legal_knowledge/producer_generations/{GID}/"
TDIR = f"legal_knowledge/producer_generations_transport/{GID}/"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def receipts(n: int = 7) -> dict[str, bytes]:
    out = {}
    for i in range(n):
        b = json.dumps({"record_kind": "synthetic_receipt", "i": i}, sort_keys=True).encode() + b"\n"
        out[f"registers/receipts/{sha(b)}.json"] = b
    return out


def archive(recs: dict[str, bytes], *, order=None, meta=None, extra=None) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name in order or sorted(recs):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime = len(recs[name]), 0o644, 0, 0, "", "", 0
            for k, v in (meta or {}).items():
                setattr(ti, k, v)
            tf.addfile(ti, io.BytesIO(recs[name]))
        for ti, data in extra or []:
            tf.addfile(ti, io.BytesIO(data) if data is not None else None)
    return buf.getvalue()


def receipt_list(recs: dict[str, bytes]) -> bytes:
    return "".join(f"{sha(recs[n])}\t{len(recs[n])}\t{BASE}{n}\n" for n in sorted(recs)).encode()


def transport_pin(tar: bytes, lst: bytes, count: int) -> dict:
    return {"corpus_generation_id": GID, "hf_repo": fake_hf.REPO, "hf_revision": REV,
            "archive_path": TDIR + "registers_receipts.tar", "archive_sha256": sha(tar),
            "receipt_list_path": TDIR + "HF_TRANSPORT_RECEIPTS.tsv", "receipt_list_sha256": sha(lst), "receipt_count": count}


def repo_for(tmp_path: Path, files: dict[str, bytes], name="cache"):
    fake = fake_hf.FakeHF({(fake_hf.REPO, REV): files})
    lister, opener = fake.transport(fake_hf.REPO, REV)
    return fake, hf_fetch.PinnedRepo(fake_hf.REPO, REV, tmp_path / name, lister=lister, opener=opener,
                                     transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=1, retries=0))


class NoReg:
    def is_restricted(self, **_k):
        return False


def run(tmp_path, files, pin, name="cache"):
    _fake, repo = repo_for(tmp_path, files, name)
    return repo, _transported_receipts(repo, pin, BASE, NoReg(), FetchStats())


# ------------------------------------------------------------------------------------------------ equivalence

def test_transported_receipts_equal_the_loose_listing(tmp_path):
    recs = receipts(9)
    tar, lst = archive(recs), receipt_list(recs)
    # reference: every receipt loose (the pre-transport S1 path)
    _f, loose_repo = repo_for(tmp_path, {BASE + n: b for n, b in recs.items()}, "loose")
    ref = loose_repo.fetch(loose_repo.list_prefix(f"{BASE}registers/receipts"), register=NoReg())
    # transported: archive + list, with a redundant partial loose copy (first four receipts)
    files = {TDIR + "registers_receipts.tar": tar, TDIR + "HF_TRANSPORT_RECEIPTS.tsv": lst}
    files.update({BASE + n: recs[n] for n in sorted(recs)[:4]})
    repo, got = run(tmp_path, files, transport_pin(tar, lst, len(recs)))
    rec_only = {p: v for p, v in got.items() if p.startswith(BASE)}
    assert rec_only == ref
    for p, v in rec_only.items():
        assert repo.cas_path(v["sha256"]).read_bytes() == loose_repo.cas_path(v["sha256"]).read_bytes()
    assert set(got) - set(rec_only) == {TDIR + "registers_receipts.tar", TDIR + "HF_TRANSPORT_RECEIPTS.tsv"}


def test_resume_reads_the_cache_without_network(tmp_path):
    recs = receipts(5)
    tar, lst = archive(recs), receipt_list(recs)
    files = {TDIR + "registers_receipts.tar": tar, TDIR + "HF_TRANSPORT_RECEIPTS.tsv": lst, BASE + sorted(recs)[0]: recs[sorted(recs)[0]]}
    pin = transport_pin(tar, lst, len(recs))
    _repo, first = run(tmp_path, files, pin)

    def no_net(*_a):
        raise AssertionError("network used on a resume")
    again = hf_fetch.PinnedRepo(fake_hf.REPO, REV, tmp_path / "cache", lister=no_net, opener=no_net,
                                transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=1, retries=0))
    assert _transported_receipts(again, pin, BASE, NoReg(), FetchStats()) == first


# ------------------------------------------------------------------------------------------------ fail closed

def _base_files(recs, tar=None, lst=None):
    tar = archive(recs) if tar is None else tar
    lst = receipt_list(recs) if lst is None else lst
    return {TDIR + "registers_receipts.tar": tar, TDIR + "HF_TRANSPORT_RECEIPTS.tsv": lst}, transport_pin(tar, lst, len(recs))


def _refused(tmp_path, files, pin):
    with pytest.raises(BuildRefused) as e:
        run(tmp_path, files, pin)
    return e.value


def test_archive_hash_mismatch_refuses(tmp_path):
    recs = receipts()
    files, pin = _base_files(recs)
    pin["archive_sha256"] = "0" * 64
    assert _refused(tmp_path, files, pin).code == "BUILD_INPUT_HASH"   # the fetch itself refuses the unpinned bytes


def test_missing_extra_and_conflicting_receipts_refuse(tmp_path):
    recs = receipts()
    names = sorted(recs)
    # missing: the list names a receipt the archive lacks
    fewer = {n: recs[n] for n in names[1:]}
    files, pin = _base_files(recs, tar=archive(fewer))
    e = _refused(tmp_path / "a", files, pin)
    assert e.code == rt.CODE and "missing" in e.message
    # extra: the archive holds a receipt the list does not name
    files, pin = _base_files(fewer, tar=archive(recs))
    e = _refused(tmp_path / "b", files, pin)
    assert e.code == rt.CODE and "does not name" in e.message
    # conflict: the list's size disagrees with the member
    bad = receipt_list(recs).replace(f"\t{len(recs[names[0]])}\t".encode(), f"\t{len(recs[names[0]]) + 1}\t".encode(), 1)
    files, pin = _base_files(recs, lst=bad)
    assert "conflicts" in _refused(tmp_path / "c", files, pin).message
    # count differs from the pin
    files, pin = _base_files(recs)
    pin["receipt_count"] += 1
    assert "count" in _refused(tmp_path / "d", files, pin).message


def test_corrupted_duplicate_unsorted_and_unnormalised_members_refuse(tmp_path):
    recs = receipts()
    names = sorted(recs)
    corrupt = dict(recs)
    corrupt[names[0]] = recs[names[0]][:-1] + b" "
    cases = {
        "hash": archive(corrupt),
        "order": archive(recs, order=list(reversed(names))),
        "dup": archive(recs, order=names + [names[0]]),
        "meta": archive(recs, meta={"mtime": 1}),
    }
    for i, (_k, tar) in enumerate(sorted(cases.items())):
        files, pin = _base_files(recs, tar=tar)
        assert _refused(tmp_path / str(i), files, pin).code == rt.CODE


def test_unsafe_names_links_and_pax_members_refuse(tmp_path):
    recs = receipts(3)
    link = tarfile.TarInfo("registers/receipts/" + "a" * 64 + ".json")
    link.type, link.linkname = tarfile.SYMTYPE, "../../etc/passwd"
    unsafe = tarfile.TarInfo("../registers/receipts/" + "b" * 64 + ".json")
    unsafe.size = 1
    d = tarfile.TarInfo("registers/receipts")
    d.type = tarfile.DIRTYPE
    for i, extra in enumerate(([(link, None)], [(unsafe, b"x")], [(d, None)])):
        files, pin = _base_files(recs, tar=archive(recs, extra=extra))
        assert _refused(tmp_path / str(i), files, pin).code == rt.CODE
    pax = io.BytesIO()
    with tarfile.open(fileobj=pax, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for n in sorted(recs):
            ti = tarfile.TarInfo(n)
            ti.size, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime = len(recs[n]), 0o644, 0, 0, "", "", 0
            ti.pax_headers = {"comment": "x"}
            tf.addfile(ti, io.BytesIO(recs[n]))
    files, pin = _base_files(recs, tar=pax.getvalue())
    assert _refused(tmp_path / "pax", files, pin).code == rt.CODE


def test_truncated_archive_refuses(tmp_path):
    recs = receipts()
    full = archive(recs)
    files, pin = _base_files(recs, tar=full[:1536])
    assert _refused(tmp_path, files, pin).code == rt.CODE


def test_loose_copies_must_be_byte_copies_of_archived_receipts(tmp_path):
    recs = receipts()
    names = sorted(recs)
    # a loose receipt that is not in the archive
    stray = b'{"stray": true}\n'
    files, pin = _base_files(recs)
    files[BASE + f"registers/receipts/{sha(stray)}.json"] = stray
    assert "not in the receipts archive" in _refused(tmp_path / "a", files, pin).message
    # a loose copy whose bytes differ from the archived receipt of the same name
    files, pin = _base_files(recs)
    files[BASE + names[0]] = recs[names[0]] + b" "
    assert "differs" in _refused(tmp_path / "b", files, pin).message


def test_receipt_list_must_be_strict(tmp_path):
    recs = receipts()
    good = receipt_list(recs)
    lines = good.decode().splitlines(keepends=True)
    for i, lst in enumerate((good.replace(b"\n", b"\r\n"), good[:-1], "".join(reversed(lines)).encode(),
                             good + lines[0].encode(), good.replace(BASE.encode(), b"elsewhere/", 1))):
        files, pin = _base_files(recs, lst=lst)
        assert _refused(tmp_path / str(i), files, pin).code == rt.CODE


def test_plan_pins_are_checked_against_the_spec():
    spec = {"inputs": {"producer_generations": [{"corpus_generation_id": GID, "hf_repo": fake_hf.REPO, "hf_revision": REV}]}}
    good = transport_pin(b"t", b"l", 1)
    assert rt.transport_issues([good], spec) == []
    assert rt.transport_issues([dict(good, hf_revision="4" * 40)], spec)
    assert rt.transport_issues([dict(good, corpus_generation_id="CG-other")], spec)
    assert rt.transport_issues([good, good], spec)
    assert rt.transport_issues([dict(good, archive_path="../x.tar")], spec)
    assert rt.transport_issues([dict(good, receipt_count=0)], spec)
    assert rt.transport_issues([dict(good, archive_sha256="A" * 64)], spec)


# ------------------------------------------------------------------------------------------------ manifest additions

def test_manifest_additions_merge_strictly():
    def csvb(rows):
        head = list(rows[0])
        return (",".join(head) + "\n" + "".join(",".join(r[h] for h in head) + "\n" for r in rows)).encode()
    base = {"data/manifest.csv": csvb([{"doc_id": "a", "sha256": "1"}]), "data/raw_manifest.csv": csvb([{"sha256": "1", "raw_path": "r1"}])}
    add = {"data/manifest_additions/x_manifest.csv": csvb([{"doc_id": "b", "sha256": "2"}]),
           "data/manifest_additions/x_raw_manifest.csv": csvb([{"sha256": "2", "raw_path": "r2"}])}
    c = {"manifest_additions": {p: "0" * 64 for p in add}}
    files = {**base, **add}
    rows, raw = real_corpus.canonical_rows(c, files.get)
    assert set(rows) == {"a", "b"} and set(raw) == {"1", "2"}
    # an identical restatement across two additions is accepted; a disagreeing one refuses
    files2 = dict(files, **{"data/manifest_additions/y_manifest.csv": csvb([{"doc_id": "b", "sha256": "2"}])})
    c2 = {"manifest_additions": dict(c["manifest_additions"], **{"data/manifest_additions/y_manifest.csv": "0" * 64})}
    assert set(real_corpus.canonical_rows(c2, files2.get)[0]) == {"a", "b"}
    files3 = dict(files, **{"data/manifest_additions/y_manifest.csv": csvb([{"doc_id": "b", "sha256": "9"}])})
    with pytest.raises(BuildRefused) as e:
        real_corpus.canonical_rows(c2, files3.get)
    assert e.value.code == "BUILD_INPUT_CONFLICT"
    files4 = dict(files, **{"data/manifest_additions/x_manifest.csv": csvb([{"doc_id": "a", "sha256": "1"}])})
    with pytest.raises(BuildRefused) as e:
        real_corpus.canonical_rows(c, files4.get)
    assert e.value.code == "BUILD_INPUT_CONFLICT"
    # no additions pinned: base only (unchanged behaviour)
    assert set(real_corpus.canonical_rows({}, files.get)[0]) == {"a"}


# ------------------------------------------------------------------------------------------------ differential (real archive)

AUDIT = REPO / "legal_knowledge/audit_work/V3-STREAM-A/P2"
REAL_TAR = Path(os.environ.get("MIMAMSA_RECEIPTS_TAR", "C:/MimamsaScratch/v3exec/hfwrite2/transport/registers_receipts.tar"))


@pytest.mark.skipif(not REAL_TAR.is_file(), reason="real receipts archive not present locally")
def test_differential_against_the_audit_reader_on_the_real_archive():
    tm = json.loads((AUDIT / "HF_TRANSPORT_v3a_2026-12-07.json").read_text(encoding="utf-8"))
    lst = (AUDIT / "HF_TRANSPORT_RECEIPTS_v3a_2026-12-07.tsv").read_bytes().replace(b"\r\n", b"\n")
    assert sha(lst) == tm["receipt_list_sha256"]
    base = tm["generation_dir"]
    expected = rt.parse_receipt_list(lst, base)
    data = REAL_TAR.read_bytes()
    mine = rt.read_archive(data, expected, tm["archive_sha256"])
    spec = importlib.util.spec_from_file_location("hf_receipts_transport_audit", AUDIT / "hf_receipts_transport.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    theirs = audit.read_archive(data, {n: s for n, (s, _b) in expected.items()}, tm["archive_sha256"])
    assert mine == theirs and len(mine) == tm["receipt_count"]
