"""C16-IR101-05: a DELTA import must be bound to the signed snapshots it validated (the delta's RELEASE.json,
SHA256SUMS and KNOWLEDGE_RELEASE.json; the base media's RELEASE.json and KNOWLEDGE_RELEASE.json) and to the state it
rebuilt and verified. Deterministic media swaps between signature validation and every later read.

Oracle for every swap: the import refuses (not staged/activated, or ImporterError) with the site unchanged, or it
stages exactly the generation a control import of the unmodified media stages (byte for byte)."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from test_s4_delta import _imp, _rid, _site, _tree, releases  # noqa: F401  (module fixture re-used)

import mimamsa_importer.delta as deltamod
import mimamsa_importer.importer as imp
from mimamsa_importer import ImporterError, active_generation

KR = "KNOWLEDGE_RELEASE.json"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@pytest.fixture(scope="module")
def control(releases, tmp_path_factory):
    """The generation a static-media import of G2d (on G1) stages."""
    site = _site(tmp_path_factory.mktemp("ctl") / "site")
    assert _imp(releases, "G1", site).activated
    r = _imp(releases, "G2d", site, base_bundle=releases["G1"])
    assert r.activated, r.refused_reasons
    return _tree(site / "generations" / _rid(releases["G2"]))


@pytest.fixture
def media(releases, tmp_path):
    """Private copies of the delta (G2d) and its base (G1) media, so swaps never touch the shared fixture."""
    d = tmp_path / "media"
    out = dict(releases)
    out["G2d"] = Path(shutil.copytree(releases["G2d"], d / "G2d"))
    out["G1base"] = Path(shutil.copytree(releases["G1"], d / "G1"))
    site = _site(tmp_path / "site")
    assert _imp(releases, "G1", site).activated
    out["site"] = site
    return out


def _run(m, monkeypatch=None):
    site = m["site"]
    before = _tree(site)
    try:
        r, exc = _imp(m, "G2d", site, base_bundle=m["G1base"], work_dir=str(m["site"].parent)), None
    except ImporterError as e:
        r, exc = None, e
    return r, exc, before


def _oracle(m, control, r, exc, before):
    site = m["site"]
    if exc is not None or not (r.activated or r.staged):
        assert _tree(site) == before, "refused, but the site changed"
        return "refused"
    got = _tree(site / "generations" / r.release_id)
    assert got == control, "a generation was staged that differs from the signed media: " + \
        ", ".join(sorted(k for k in set(got) | set(control) if got.get(k) != control.get(k)))[:400]
    return "identical"


def _after(monkeypatch, module, action):
    real = module.validate_bundle
    calls = []

    def wrapped(root, **kw):
        rep = real(root, **kw)
        calls.append(Path(root))
        action(Path(root))
        return rep
    monkeypatch.setattr(module, "validate_bundle", wrapped)
    return calls


def _at_crashpoint(monkeypatch, point, action):
    def hook(name):
        if name == point:
            action()
    monkeypatch.setattr(imp, "_crashpoint", hook)


# ------------------------------------------------------------------ the delta's own signed snapshot

def test_delta_release_json_swapped_after_validation(media, control, monkeypatch):
    d = media["G2d"]
    rel = json.loads((d / "RELEASE.json").read_bytes())
    forged = json.dumps(dict(rel, release_sequence=999), indent=1, sort_keys=True).encode()
    _after(monkeypatch, imp, lambda root: (root / "RELEASE.json").write_bytes(forged) if root == d else None)
    r, exc, before = _run(media)
    _oracle(media, control, r, exc, before)


def test_delta_sums_and_knowledge_manifest_swapped_after_validation(media, control, monkeypatch):
    """A coherent post-validation swap: a forged KNOWLEDGE_RELEASE.json plus a SHA256SUMS that lists its hash."""
    d = media["G2d"]
    km = json.loads((d / KR).read_bytes())
    for a in km["capability"]["accounting"]:
        if a["status"] == "OMITTED_DEGRADED":
            a["reason"] = "FORGED AFTER SIGNATURE VALIDATION"
    forged_km = json.dumps(km, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8")
    sums = (d / "SHA256SUMS").read_bytes().decode("utf-8")
    old = _sha((d / KR).read_bytes())
    forged_sums = sums.replace(old, _sha(forged_km)).encode("utf-8")
    assert forged_sums != sums.encode("utf-8")

    def swap(root):
        if root == d:
            (d / KR).write_bytes(forged_km)
            (d / "SHA256SUMS").write_bytes(forged_sums)
    _after(monkeypatch, imp, swap)
    r, exc, before = _run(media)
    _oracle(media, control, r, exc, before)


def test_delta_shipped_file_swapped_after_validation(media, control, monkeypatch):
    d = media["G2d"]
    km = json.loads((d / KR).read_bytes())
    target = next(f["path"] for c in km["components"] for f in c["files"] if f["path"].endswith(".jsonl"))
    _after(monkeypatch, imp, lambda root: (root / target).write_bytes((root / target).read_bytes() + b"\n") if root == d else None)
    r, exc, before = _run(media)
    _oracle(media, control, r, exc, before)


# ------------------------------------------------------------------ the base media's signed snapshot

def test_base_release_json_swapped_after_base_validation(media, control, monkeypatch):
    """After the base media validate, its RELEASE.json is replaced: every base file entry re-labelled kind 'other'."""
    b = media["G1base"]
    rel = json.loads((b / "RELEASE.json").read_bytes())
    for f in rel["files"]:
        if f.get("kind") in ("text", "report"):
            f["kind"] = "other"
    forged = json.dumps(rel, indent=1, sort_keys=True).encode()
    _after(monkeypatch, deltamod, lambda root: (root / "RELEASE.json").write_bytes(forged) if root == b else None)
    r, exc, before = _run(media)
    _oracle(media, control, r, exc, before)


def test_base_knowledge_manifest_swapped_after_base_validation(media, control, monkeypatch):
    b = media["G1base"]
    _after(monkeypatch, deltamod, lambda root: (root / KR).write_bytes((root / KR).read_bytes() + b" ") if root == b else None)
    r, exc, before = _run(media)
    _oracle(media, control, r, exc, before)


# ------------------------------------------------------------------ the rebuilt (applied) state

def _applied(m) -> Path:
    roots = sorted(Path(m["site"].parent).glob("mimamsa-import-*/applied"))
    assert len(roots) == 1, roots
    return roots[0]


def test_applied_state_file_swapped_after_state_validation(media, control, monkeypatch):
    """The rebuilt state lives in the work folder (and its files may be hard links to the media). A registers/ file
    changed after the state was validated must never reach the generation."""
    def swap():
        root = _applied(media)
        p = root / "registers" / "source_accounting.json"
        data = json.loads(p.read_bytes())
        p.unlink()                      # never write through a hard link into the shared fixture media
        p.write_bytes(json.dumps(data, indent=2, sort_keys=True).encode())
    _at_crashpoint(monkeypatch, "delta_after_state_validated", swap)
    r, exc, before = _run(media)
    _oracle(media, control, r, exc, before)


def test_static_media_control_is_unchanged(media, control):
    r, exc, before = _run(media)
    assert exc is None and r.activated, r and r.refused_reasons
    assert _oracle(media, control, r, exc, before) == "identical"
    assert active_generation(media["site"])["release_id"] == r.release_id
