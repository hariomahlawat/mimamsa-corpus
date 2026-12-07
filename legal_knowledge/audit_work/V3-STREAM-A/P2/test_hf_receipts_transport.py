"""Tests for the receipts transport archive and the fail-closed materialiser (synthetic receipts only).

Run: python -I -m pytest -q test_hf_receipts_transport.py
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hf_receipts_transport import TransportError, build_archive, materialise, read_archive  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def receipts(n=5):
    out = {}
    for i in range(n):
        b = json.dumps({"receipt": i, "result": "PASS"}).encode()
        out[f"registers/receipts/{sha(b)}.json"] = b
    return out


def expected(rs):
    return {p: sha(b) for p, b in rs.items()}


def raw_tar(members, fmt=tarfile.USTAR_FORMAT):
    """members: list of (name, bytes, overrides dict). Writes exactly what is given (no validation)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=fmt) as tf:
        for name, data, over in members:
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime = len(data), 0o644, 0, 0, "", "", 0
            ti.type = tarfile.REGTYPE
            for k, v in over.items():
                setattr(ti, k, v)
            tf.addfile(ti, io.BytesIO(data) if ti.type == tarfile.REGTYPE else None)
    return buf.getvalue()


def sorted_members(rs, **over):
    return [(p, rs[p], dict(over)) for p in sorted(rs)]


# ------------------------------------------------------------------ archive

def test_roundtrip_and_determinism():
    rs = receipts()
    a1 = build_archive(rs)
    a2 = build_archive(dict(reversed(list(rs.items()))))
    assert a1 == a2
    assert read_archive(a1, expected(rs), sha(a1)) == rs


def test_build_refuses_non_canonical_name():
    rs = receipts(1)
    with pytest.raises(TransportError):
        build_archive({"registers/receipts/" + "0" * 64 + ".json": next(iter(rs.values()))})


def test_archive_hash_mismatch():
    rs = receipts()
    with pytest.raises(TransportError, match="sha256"):
        read_archive(build_archive(rs), expected(rs), "f" * 64)


def test_missing_receipt():
    rs = receipts()
    arc = build_archive(dict(list(rs.items())[1:]))
    with pytest.raises(TransportError, match="missing"):
        read_archive(arc, expected(rs))


def test_extra_receipt():
    rs = receipts()
    exp = expected(dict(list(rs.items())[1:]))
    with pytest.raises(TransportError, match="extra"):
        read_archive(build_archive(rs), exp)


def test_duplicate_member():
    rs = receipts(2)
    m = sorted_members(rs)
    with pytest.raises(TransportError, match="duplicate|sorted"):
        read_archive(raw_tar(m + [m[-1]]), expected(rs))


def test_corrupted_member():
    rs = receipts(2)
    p = sorted(rs)[0]
    with pytest.raises(TransportError, match="corrupted"):
        read_archive(raw_tar([(p, rs[p] + b" ", {})]), {p: sha(rs[p])})


def test_conflicting_manifest_hash():
    rs = receipts(1)
    p = next(iter(rs))
    with pytest.raises(TransportError, match="conflicts"):
        read_archive(build_archive(rs), {p: "0" * 64})


@pytest.mark.parametrize("name", ["../x.json", "/registers/receipts/{h}.json", "registers/receipts/../../{h}.json",
                                  "registers\\receipts\\{h}.json", "registers/receipts/{h}.json/../{h}.json",
                                  "registers/receipts/sub/{h}.json"])
def test_unsafe_or_non_canonical_names(name):
    rs = receipts(1)
    p, b = next(iter(rs.items()))
    with pytest.raises(TransportError, match="unsafe|non-canonical"):
        read_archive(raw_tar([(name.format(h=sha(b)), b, {})]), {p: sha(b)})


@pytest.mark.parametrize("over", [{"type": tarfile.SYMTYPE, "linkname": "/etc/passwd"}, {"type": tarfile.DIRTYPE},
                                  {"type": tarfile.LNKTYPE, "linkname": "registers/receipts/x"}])
def test_non_regular_members(over):
    rs = receipts(1)
    p = next(iter(rs))
    with pytest.raises(TransportError, match="regular"):
        read_archive(raw_tar([(p, b"", over)]), expected(rs))


@pytest.mark.parametrize("over", [{"mtime": 1}, {"mode": 0o755}, {"uid": 1000}, {"uname": "someone"}])
def test_non_normalised_metadata(over):
    rs = receipts(1)
    with pytest.raises(TransportError, match="normalised"):
        read_archive(raw_tar(sorted_members(rs, **over)), expected(rs))


def test_out_of_order():
    rs = receipts(3)
    with pytest.raises(TransportError, match="sorted"):
        read_archive(raw_tar(list(reversed(sorted_members(rs)))), expected(rs))


def test_pax_header_refused():
    rs = receipts(1)
    p, b = next(iter(rs.items()))
    with pytest.raises(TransportError, match="extended|normalised"):
        read_archive(raw_tar([(p, b, {"pax_headers": {"comment": "x"}})], fmt=tarfile.PAX_FORMAT), expected(rs))


def test_garbage_archive():
    with pytest.raises(TransportError):
        read_archive(b"not a tar" * 100, {})


# ------------------------------------------------------------------ materialise

def fixture_generation(tmp_path, n=4):
    rs = receipts(n)
    adm = b'{"a":1}\n'
    gen = json.dumps({"corpus_generation_id": "CG-x", "files": [{"path": "admissions.jsonl", "sha256": sha(adm)}]}).encode()
    deriv = b"[[page 1]] text"
    nonrec = {"GENERATION.json": gen, "admissions.jsonl": adm, "derivatives/ab/abc.txt": deriv}
    logical = {**{p: sha(b) for p, b in nonrec.items()}, **expected(rs)}
    dl = tmp_path / "dl"
    loose = {}
    for p, b in list(nonrec.items()) + list(rs.items())[:2]:          # 2 loose partial receipts
        f = dl / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
        loose[p] = f
    arc = build_archive(rs)
    return rs, logical, loose, arc


def test_materialise_exact_layout(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    r = materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")
    out = tmp_path / "out"
    assert (out / "exchange/GENERATION.json").is_file() and (out / "exchange/admissions.jsonl").is_file()
    assert (out / "derivatives/ab/abc.txt").is_file()
    assert {f.name for f in (out / "registers/receipts").iterdir()} == {Path(p).name for p in rs}
    assert r["receipts_from_archive"] == 4 and r["loose_receipts_compared_identical"] == 2
    assert (out / "SHA256SUMS").read_text().count("\n") == len(logical)


def test_materialise_refuses_loose_discrepancy(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    p = next(k for k in loose if k.startswith("registers/"))
    loose[p].write_bytes(b"tampered")
    with pytest.raises(TransportError, match="loose copy differs"):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")


def test_materialise_refuses_extra_loose_file(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    f = tmp_path / "dl/extra.txt"
    f.write_bytes(b"x")
    loose["extra.txt"] = f
    with pytest.raises(TransportError, match="extra"):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")


def test_materialise_refuses_missing_non_receipt(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    del loose["derivatives/ab/abc.txt"]
    with pytest.raises(TransportError, match="cannot be reconstructed"):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")


def test_materialise_refuses_changed_non_receipt(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    loose["admissions.jsonl"].write_bytes(b"changed")
    with pytest.raises(TransportError, match="differ from the logical manifest"):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")


def test_materialise_refuses_unclean_directory(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "out/leftover").write_bytes(b"x")
    with pytest.raises(TransportError, match="not clean"):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")


def test_materialise_refuses_receipt_set_mismatch(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    extra = b'{"receipt": 99}'
    logical[f"registers/receipts/{sha(extra)}.json"] = sha(extra)
    with pytest.raises(TransportError, match="receipt set"):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")


def test_materialise_refuses_manifest_disagreement(tmp_path):
    rs, logical, loose, arc = fixture_generation(tmp_path)
    p = sorted(rs)[0]
    logical[p] = "0" * 64
    with pytest.raises(TransportError):
        materialise(loose, arc, expected(rs), sha(arc), logical, tmp_path / "out")
