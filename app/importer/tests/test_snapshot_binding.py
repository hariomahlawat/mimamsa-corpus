"""C16-IR97-02 / C16-IR101-05: the import must be bound to the signed snapshot it validated.

Deterministic media swaps at each boundary between the importer's first read of the bundle and its later use:
  pre        before `validate_bundle` (the importer's own first read of RELEASE.json / SHA256SUMS sees other bytes)
  inside     inside `validate_bundle`, after RELEASE.json was checksummed and before the manifest is parsed
  post       after `validate_bundle` returned (every later read of the media)
plus the no-op and crash-recovery (resume) paths. Oracle for every swap: the import either refuses (result not
activated, or ImporterError) with the site byte-for-byte unchanged, or it activates exactly what the signed bundle
says. Generation metadata, records and files must never come from bytes the signature did not cover.

The DELTA boundaries (C16-IR101-05) are in app/kbuild/tests/test_snapshot_binding_delta.py (they need kbuild
releases)."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from da_cases import SOURCE, Harness, derived, document, h, text_file  # noqa: E402
import mimamsa_contract.bundle as cbundle  # noqa: E402
import mimamsa_importer.importer as imp  # noqa: E402
from mimamsa_contract.devbundle import write_bundle  # noqa: E402
from mimamsa_importer import ImporterError, active_generation  # noqa: E402


def tree(site: Path) -> dict:
    if not site.exists():
        return {}
    return {p.relative_to(site).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(site.rglob("*")) if p.is_file()}


@pytest.fixture
def hn(tmp_path):
    return Harness(tmp_path / "work")


@pytest.fixture
def seeded(hn, tmp_path):
    site = tmp_path / "site"
    assert hn.run(hn.bundle(), site).activated          # generation 1 (sequence 1) is ACTIVE
    return site


def hooks(monkeypatch, *, pre=None, post=None):
    real = imp.validate_bundle

    def wrapped(root, **kw):
        if pre:
            pre()
        rep = real(root, **kw)
        if post:
            post()
        return rep
    monkeypatch.setattr(imp, "validate_bundle", wrapped)


def inside_validator(monkeypatch, action):
    """Run `action` once, inside validate_bundle, on the first checksum of a file that sorts after RELEASE.json (that
    is, after the step-2 checksum of RELEASE.json and before step 3 parses the manifest)."""
    real, done = cbundle.sha256_file, []

    def wrapped(p):
        if not done and Path(p).name[:1].islower():
            done.append(1)
            action()
        return real(p)
    monkeypatch.setattr(cbundle, "sha256_file", wrapped)


def forged_release(bundle: Path, **edit) -> bytes:
    m = json.loads((bundle / "RELEASE.json").read_bytes())
    m.update(edit)
    return json.dumps(m, indent=1).encode()


def run(hn, bundle, site):
    try:
        return hn.run(bundle, site), None
    except ImporterError as exc:
        return None, exc


def refused_untouched(r, exc, site, before):
    assert exc is not None or not r.activated, "a generation was activated from swapped (unvalidated) media"
    assert tree(site) == before, "the site changed although the import was refused"


# ------------------------------------------------------------------------------------------------ RELEASE.json

def test_pre_release_json_swap_does_not_reach_generation_metadata(hn, seeded, monkeypatch):
    """First read sees a forged RELEASE.json (other release_id, sequence 999); the validator sees the signed one."""
    b = hn.bundle()
    genuine = (b / "RELEASE.json").read_bytes()
    (b / "RELEASE.json").write_bytes(forged_release(b, release_id="R13-asr-toy-20900101-f0f0f0f0", release_sequence=999))
    hooks(monkeypatch, pre=lambda: (b / "RELEASE.json").write_bytes(genuine))
    before = tree(seeded)
    r, exc = run(hn, b, seeded)
    refused_untouched(r, exc, seeded, before)
    assert active_generation(seeded)["release_sequence"] == 1


def test_inside_validator_release_json_swap_cannot_bypass_downgrade(hn, tmp_path, monkeypatch):
    """Replay of an OLDER signed release: RELEASE.json is checksummed (genuine, sequence 1), then swapped to claim
    sequence 99 before the validator parses it, then restored. DOWNGRADE_OR_REPLAY must still refuse."""
    # Not run under MIMAMSA_IMPORTER_PARITY: the frozen S3-A reference contains the C16-IR97-02 defect this test
    # proves fixed, so parity would report the correction itself as a difference (the reference re-parses the swapped bytes; the fix refuses on the checked ones).
    monkeypatch.delenv("MIMAMSA_IMPORTER_PARITY", raising=False)
    site = tmp_path / "site"
    old, new = hn.bundle(), hn.bundle()                  # sequences 1 and 2
    assert hn.run(new, site).activated
    genuine = (old / "RELEASE.json").read_bytes()
    forged = forged_release(old, release_sequence=99)
    inside_validator(monkeypatch, lambda: (old / "RELEASE.json").write_bytes(forged))
    hooks(monkeypatch, post=lambda: (old / "RELEASE.json").write_bytes(genuine))
    before = tree(site)
    r, exc = run(hn, old, site)
    refused_untouched(r, exc, site, before)
    assert active_generation(site)["release_sequence"] == 2


def test_post_release_json_swap_is_not_used(hn, seeded, monkeypatch):
    """After validation RELEASE.json is replaced (sequence 999). Nothing downstream may read it."""
    b = hn.bundle()
    forged = forged_release(b, release_sequence=999)
    hooks(monkeypatch, post=lambda: (b / "RELEASE.json").write_bytes(forged))
    r, exc = run(hn, b, seeded)
    assert exc is None and r.activated, (exc, r and r.refused_reasons)
    assert active_generation(seeded)["release_sequence"] == 2
    g = seeded / "generations" / r.release_id
    assert json.loads((g / "release/RELEASE.json").read_bytes())["release_sequence"] == 2


# ------------------------------------------------------------------------------------------------ SHA256SUMS

def test_pre_sums_swap_does_not_reach_generation_metadata(hn, seeded, monkeypatch):
    """First read sees other SHA256SUMS bytes (same entries plus a blank line); the generation's sums_sha256 must be
    the digest of the signed bytes, or the import refuses."""
    b = hn.bundle()
    genuine = (b / "SHA256SUMS").read_bytes()
    (b / "SHA256SUMS").write_bytes(genuine + b"\n")
    hooks(monkeypatch, pre=lambda: (b / "SHA256SUMS").write_bytes(genuine))
    before = tree(seeded)
    r, exc = run(hn, b, seeded)
    if exc is None and r.activated:
        assert active_generation(seeded)["sums_sha256"] == hashlib.sha256(genuine).hexdigest(), \
            "generation records a SHA256SUMS digest the signature never covered"
    refused_untouched(r, exc, seeded, before)   # the no-op/recovery routing ran on other bytes: refuse


def test_post_sums_swap_is_not_used(hn, seeded, monkeypatch):
    b = hn.bundle()
    genuine = (b / "SHA256SUMS").read_bytes()
    hooks(monkeypatch, post=lambda: (b / "SHA256SUMS").write_bytes(genuine + b"\n"))
    r, exc = run(hn, b, seeded)
    assert exc is None and r.activated, (exc, r and r.refused_reasons)
    assert active_generation(seeded)["sums_sha256"] == hashlib.sha256(genuine).hexdigest()


# ------------------------------------------------------------------------------------------------ signature

def test_post_signature_swap_is_never_read_again(hn, seeded, monkeypatch):
    """The detached signature is read once, by the validator; replacing it afterwards changes nothing."""
    b = hn.bundle()
    hooks(monkeypatch, post=lambda: (b / "SHA256SUMS.sig").write_bytes(b"\0" * 64))
    r, exc = run(hn, b, seeded)
    assert exc is None and r.activated, r.refused_reasons


def test_pre_signature_swap_is_refused(hn, seeded, monkeypatch):
    b = hn.bundle()
    (b / "SHA256SUMS.sig").write_bytes(b"\0" * 64)
    before = tree(seeded)
    r, exc = run(hn, b, seeded)
    refused_untouched(r, exc, seeded, before)


# ------------------------------------------------------------------------------------------------ components

def test_post_original_swap_fails_closed(hn, seeded, monkeypatch):
    b = hn.bundle()
    p = b / f"originals/{h(SOURCE)}.bin"
    hooks(monkeypatch, post=lambda: p.write_bytes(SOURCE[:-1] + b"!"))
    before = tree(seeded)
    r, exc = run(hn, b, seeded)
    refused_untouched(r, exc, seeded, before)


def test_post_text_swap_fails_closed(hn, seeded, monkeypatch):
    """A derivative text replaced after validation must not silently change what the generation serves."""
    b = hn.bundle()
    p = b / "text/toy.txt"
    hooks(monkeypatch, post=lambda: p.write_bytes(p.read_bytes().replace(b"blue", b"BLUE")))
    before = tree(seeded)
    r, exc = run(hn, b, seeded)
    refused_untouched(r, exc, seeded, before)


def _research_bundle(hn, data: bytes) -> Path:
    hn.n += 1
    m = deepcopy(hn.manifest)
    m["release_id"] = f"R13-asr-toy-20900101-{hn.n:08x}"
    m["release_sequence"] = hn.n
    files = {f"originals/{h(SOURCE)}.bin": (SOURCE, "original"), "text/toy.txt": (text_file(SOURCE), "text"),
             "research/a4.jsonl": (data, "report")}
    path = hn.root / f"b{hn.n}"
    write_bundle(path, m, documents=[document()], derived=[derived()], extra_files=files,
                 signing_key=hn.key, public_key_raw=hn.pub)
    return path


def test_post_research_file_swap_is_not_published(hn, seeded, monkeypatch):
    """A signed research aid replaced after validation: the generation must never carry the unsigned bytes."""
    good = json.dumps({"version_id": "X/s.1/v01", "text_evidence": [{"sha256": h(SOURCE), "pdf_page": "1"}]}).encode() + b"\n"
    evil = json.dumps({"version_id": "X/s.1/v99", "text_evidence": [{"sha256": h(SOURCE), "pdf_page": "9"}]}).encode() + b"\n"
    b = _research_bundle(hn, good)
    hooks(monkeypatch, post=lambda: (b / "research/a4.jsonl").write_bytes(evil))
    before = tree(seeded)
    r, exc = run(hn, b, seeded)
    if exc is None and r.activated:
        published = seeded / "generations" / r.release_id / "research/a4.jsonl"
        assert not published.exists() or published.read_bytes() == good, "unsigned research bytes published"
    refused_untouched(r, exc, seeded, before)


def test_post_c16_register_swap_is_not_published(tmp_path, monkeypatch):
    """C16 path: the signed per-source accounting register is re-serialised (same JSON value, other bytes) after
    validation. The generation must never carry bytes the signature did not cover."""
    import c16_cases as cc
    from mimamsa_importer import configure_site
    c = cc.C16Harness(tmp_path / "work")
    b = c.bundle()
    p = b / "registers/source_accounting.json"
    signed = p.read_bytes()
    hooks(monkeypatch, post=lambda: p.write_bytes(json.dumps(json.loads(signed), indent=3).encode()))
    site = tmp_path / "site"
    configure_site(site, exclusion_channel="none")
    before = tree(site)
    try:
        r, exc = c.run(b, site), None
    except ImporterError as e:
        r, exc = None, e
    if exc is None and r.activated:
        published = site / "generations" / r.release_id / "registers/source_accounting.json"
        assert published.read_bytes() == signed, "unsigned register bytes published in the generation"
    refused_untouched(r, exc, site, before)


# ------------------------------------------------------------------------------------------------ no-op / recovery

def test_noop_from_a_lookalike_has_no_persistent_effect(hn, seeded, monkeypatch):
    """A directory carrying only the ACTIVE release's RELEASE.json and SHA256SUMS (no signature, no files) is reported
    as a no-op and writes nothing: the no-op path has no persistent effect."""
    active = active_generation(seeded)["release_id"]
    src = hn.root / "b1"
    assert json.loads((src / "RELEASE.json").read_bytes())["release_id"] == active
    look = hn.root / "lookalike"
    look.mkdir()
    for f in ("RELEASE.json", "SHA256SUMS"):
        shutil.copyfile(src / f, look / f)
    before = tree(seeded)
    r, exc = run(hn, look, seeded)
    assert exc is None and not r.activated
    assert tree(seeded) == before


class _Crash(Exception):
    pass


def test_resume_requires_the_signed_bundle(hn, seeded, monkeypatch):
    """Crash after the rename, before ACTIVE. A retry with a directory that only copies the pending release's
    RELEASE.json and SHA256SUMS (no signature, no files) must not switch ACTIVE."""
    # Not run under MIMAMSA_IMPORTER_PARITY: the frozen S3-A reference contains the C16-IR97-02 defect this test
    # proves fixed, so parity would report the correction itself as a difference (the reference resumes without validating the media).
    monkeypatch.delenv("MIMAMSA_IMPORTER_PARITY", raising=False)
    b2 = hn.bundle()

    def crash(name):
        if name == "before_active":
            raise _Crash(name)
    monkeypatch.setattr(imp, "_crashpoint", crash)
    with pytest.raises(_Crash):
        hn.run(b2, seeded)
    monkeypatch.setattr(imp, "_crashpoint", lambda name: None)
    look = hn.root / "lookalike"
    look.mkdir()
    for f in ("RELEASE.json", "SHA256SUMS"):
        shutil.copyfile(b2 / f, look / f)
    before = tree(seeded)
    r, exc = run(hn, look, seeded)
    refused_untouched(r, exc, seeded, before)
    assert active_generation(seeded)["release_sequence"] == 1
    r = hn.run(b2, seeded)                               # the signed bundle still resumes
    assert r.activated and r.resumed


def test_resume_identity_is_the_validated_one(hn, seeded, monkeypatch):
    """A crashed import whose first read saw forged RELEASE.json/SHA256SUMS must not leave a pending generation whose
    recorded identity differs from the signed bundle (later resume and no-op decisions key on it)."""
    b2 = hn.bundle()
    genuine_sums = (b2 / "SHA256SUMS").read_bytes()
    (b2 / "SHA256SUMS").write_bytes(genuine_sums + b"\n")
    hooks(monkeypatch, pre=lambda: (b2 / "SHA256SUMS").write_bytes(genuine_sums))

    def crash(name):
        if name == "before_active":
            raise _Crash(name)
    monkeypatch.setattr(imp, "_crashpoint", crash)
    try:
        hn.run(b2, seeded)
    except (_Crash, ImporterError):
        pass
    for g in (seeded / "generations").iterdir():
        meta = json.loads((g / "generation.json").read_bytes())
        if meta["release_sequence"] == 2:
            assert meta["sums_sha256"] == hashlib.sha256(genuine_sums).hexdigest()
