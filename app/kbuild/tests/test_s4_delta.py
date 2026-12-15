"""C16 Stage 4, S4-01: site-side DELTA application (FIXTURE level).

G1 = the CP-1 fixture build (FULL); G2 = the CP-1 slice (FULL, and as a DELTA on G1); G3 = the slice under a later
release id and sequence (FULL, and as a DELTA on the FULL G2). A site applies G2-delta and then G3-delta, and the
generations it stages are compared byte for byte with FULL imports of G2 and G3 on a second site. Then every refusal
of the matrix is shown with the site state unchanged."""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
from conftest import KBUILD

from mimamsa_contract.restricted import load_register
from mimamsa_contract.trust import parse_trust_list
from mimamsa_importer import active_generation, configure_site, import_release, servable
from mimamsa_kbuild import REPO, delta
from mimamsa_kbuild.cli import run_build
from mimamsa_kbuild.devkeys import load_dev_key
from mimamsa_kbuild.fixture_mirror import prepare
from mimamsa_kbuild.release import sums_bytes

sys.path.insert(0, str(REPO / "app" / "b1" / "build"))
import c16_cp1_slice as cp1  # noqa: E402  (development exclusion store helpers)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _slice_spec(seq: int | None = None, *, delta_on: str | None = None) -> dict:
    spec = json.loads((KBUILD / "specs" / "cp1-slice.spec.json").read_text(encoding="utf-8"))
    if seq is not None:
        spec["release"]["release_id"] = spec["release"]["release_id"][:-8] + f"{seq:08d}"
        spec["release"]["release_sequence"] = seq
        spec["build_id"] += f"-s4-{seq}"
        spec["output_dir"] += f"-s4-{seq}"
    if delta_on:
        spec["release"].update(base_mode="DELTA", base_release_id=delta_on)
        spec["build_id"] += "-delta"
        spec["output_dir"] += "-delta"
    return spec


def _rid(bundle: Path) -> str:
    return json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))["release_id"]


@pytest.fixture(scope="module")
def releases(tmp_path_factory, built, dev_key, accel_tool):
    tmp = tmp_path_factory.mktemp("s4delta")
    m = tmp / "slice-mirror"
    prepare(m, exchange="cp1")
    out = {"G1": built["root"] / "S8" / "bundle"}
    g1 = _rid(out["G1"])

    def build(name, spec, base=None):
        run_build(spec, tmp / name, mirror=m, dev_key=dev_key, accel=accel_tool, apply_budget=False, base_bundle=base)
        root = tmp / name / spec["output_dir"]
        out[name] = root / "S8" / "bundle"
        out[name + ".full"] = root / "S7" / "full"
    build("G2", _slice_spec())
    build("G2d", _slice_spec(delta_on=g1), out["G1"])
    build("G3", _slice_spec(3))
    build("G3d", _slice_spec(3, delta_on=_rid(out["G2"])), out["G2"])
    out["trust"] = parse_trust_list(json.loads((built["root"] / "S8" / "dev-trust" / "trust_list.json").read_text(encoding="utf-8")))
    out["tmp"] = tmp
    return out


def _imp(r, name, site, **kw):
    return import_release(r[name], site, trust_list=r["trust"], mode="development", register=load_register(), **kw)


def _site(tmp: Path, signed=False) -> Path:
    site = tmp
    if signed:
        configure_site(site, exclusion_channel="signed")
        (site / "trust").mkdir(parents=True, exist_ok=True)
        (site / "trust" / "TRUST_LIST.json").write_text(json.dumps(cp1.register_trust_list(), sort_keys=True), encoding="utf-8")
        cp1.append_exclusion(site, 1, [])
    else:
        configure_site(site, exclusion_channel="none")
    return site


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()} if root.exists() else {}


def _same_generation(site_d: Path, site_f: Path, rid: str) -> dict:
    """The delta-staged generation equals the FULL-imported one byte for byte, except generation.json's import
    provenance: `sums_sha256` (the SHA256SUMS digest of the bundle actually imported) and the added `delta` section."""
    d, f = _tree(site_d / "generations" / rid), _tree(site_f / "generations" / rid)
    gd, gf = json.loads(d.pop("generation.json")), json.loads(f.pop("generation.json"))
    assert sorted(d) == sorted(f)
    assert {k for k in d if d[k] != f[k]} == set()
    info = gd.pop("delta")
    assert gd.pop("sums_sha256") != gf.pop("sums_sha256")
    assert gd == gf
    assert _tree(site_d / "vault") == _tree(site_f / "vault")
    return info


def test_full_manifest_is_the_exact_inverse_of_make_delta(releases):
    for d, b in (("G2d", "G1"), ("G3d", "G2")):
        dm = json.loads((releases[d] / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        bm = json.loads((releases[b] / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        assert delta.manifest_bytes(delta.full_manifest(dm, bm)) == (releases[d + ".full"] / "KNOWLEDGE_RELEASE.json").read_bytes()
    g3 = json.loads((releases["G3d"] / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
    assert any(a["status"] == "UNCHANGED_FROM_BASE" for a in g3["capability"]["accounting"])


def test_site_applies_g1_g2_g3_deltas_and_stages_what_a_full_import_stages(releases, tmp_path):
    sd, sf = _site(tmp_path / "delta-site"), _site(tmp_path / "full-site")
    assert _imp(releases, "G1", sd).activated and _imp(releases, "G1", sf).activated
    r = _imp(releases, "G2d", sd, base_bundle=releases["G1"])
    assert r.activated and not r.refused_reasons, r.refused_reasons
    assert _imp(releases, "G2", sf).activated
    info = _same_generation(sd, sf, _rid(releases["G2"]))
    assert info["base_release_id"] == _rid(releases["G1"])
    assert info["base_manifest_sha256"] == _sha((releases["G1"] / "KNOWLEDGE_RELEASE.json").read_bytes())
    # chain: G3 as a delta on the (delta-applied) G2; its base media are the FULL G2 release
    r = _imp(releases, "G3d", sd, base_bundle=releases["G2"], stage_only=True)
    assert r.staged and not r.refused_reasons, r.refused_reasons
    assert _imp(releases, "G3", sf, stage_only=True).staged
    info = _same_generation(sd, sf, _rid(releases["G3"]))
    assert info["unchanged_from_base"]
    assert (sd / "C16_DECISION_INDEX.json").read_bytes() == (sf / "C16_DECISION_INDEX.json").read_bytes()
    # an identical re-import of the applied delta is a no-op, as for a FULL release
    assert _imp(releases, "G2d", sd, base_bundle=releases["G1"]).noop


def _resign(tree: Path, key: Path, edit=None) -> None:
    """Re-sign a bundle copy with the development key after an edit (KNOWLEDGE_RELEASE.json and RELEASE.json kept
    consistent with SHA256SUMS), so the refusal must come from the delta checks, not from the signature."""
    if edit:
        edit(tree)
    rel = json.loads((tree / "RELEASE.json").read_text(encoding="utf-8"))
    for f in rel["files"]:
        p = tree / f["path"]
        if p.is_file():
            f["sha256"], f["bytes"] = _sha(p.read_bytes()), p.stat().st_size
    (tree / "RELEASE.json").write_bytes(json.dumps(rel, indent=1, sort_keys=True).encode())
    (tree / "SHA256SUMS.sig").unlink()
    s = sums_bytes(tree)
    (tree / "SHA256SUMS").write_bytes(s)
    sk, _ = load_dev_key(key)
    (tree / "SHA256SUMS.sig").write_bytes(sk.sign(s))


def _copy(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def _edit_km(fn):
    def edit(tree):
        km = json.loads((tree / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        fn(km)
        (tree / "KNOWLEDGE_RELEASE.json").write_bytes(json.dumps(km, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return edit


def _refused(r) -> set:
    assert not (r.activated or r.staged), r
    return set(r.contract_errors)


def test_delta_refusal_matrix_leaves_the_site_unchanged(releases, tmp_path, dev_key):
    R, rows = releases, {}
    site = _site(tmp_path / "site")
    assert _imp(R, "G1", site).activated
    before = _tree(site)

    def row(name, codes, r):
        got = _refused(r)
        rows[name] = sorted(got)
        assert codes & got, (name, got, r.refused_reasons)
        assert _tree(site) == before, name
    # base media absent / base not retained on the site
    row("base_media_absent", {"C16_DELTA_BASE_NOT_RETAINED"}, _imp(R, "G2d", site))
    fresh = _site(tmp_path / "fresh")
    r = _imp(R, "G2d", fresh, base_bundle=R["G1"])
    assert _refused(r) == {"C16_DELTA_BASE_NOT_RETAINED"} and not (fresh / "generations").exists()
    rows["base_generation_not_retained"] = sorted(r.contract_errors)
    # wrong base media (the FULL G2 release offered as G1)
    row("wrong_base_media", {"C16_DELTA_BASE_MISMATCH", "C16_DELTA_BASE_NOT_FULL"}, _imp(R, "G2d", site, base_bundle=R["G2"]))
    # base_manifest_sha256 that is not the site's base manifest (delta re-signed: the binding check must catch it)
    bad = _copy(R["G2d"], tmp_path / "bad-bms")
    _resign(bad, dev_key, _edit_km(lambda km: km["base"].update(base_manifest_sha256="0" * 64)))
    R2 = dict(R, bad=bad)
    row("base_manifest_sha256_mismatch", {"C16_DELTA_BASE_MISMATCH"}, _imp(R2, "bad", site, base_bundle=R["G1"]))
    # tampered delta: one byte of a shipped file, no re-signing
    tam = _copy(R["G2d"], tmp_path / "tampered")
    orig = next(p for p in sorted((tam / "originals").iterdir()))
    b = bytearray(orig.read_bytes())
    b[len(b) // 2] ^= 1
    orig.write_bytes(bytes(b))
    row("tampered_delta_bytes", {"CHECKSUM_MISMATCH"}, _imp(dict(R, t=tam), "t", site, base_bundle=R["G1"]))
    # tampered delta that is consistently re-signed: the declared full-state digest no longer matches the state
    forged = _copy(R["G2d"], tmp_path / "forged")

    def forge(tree):
        p = tree / "data" / "documents.jsonl"
        p.write_bytes(p.read_bytes() + b"\n")
        km = json.loads((tree / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        for c in km["components"]:
            for f in c["files"]:
                if f["path"] == "data/documents.jsonl":
                    f["sha256"], f["bytes"] = _sha(p.read_bytes()), p.stat().st_size
        (tree / "KNOWLEDGE_RELEASE.json").write_bytes(json.dumps(km, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    _resign(forged, dev_key, forge)
    row("forged_delta_full_state_digest", {"KR_RESULT_DIGEST"}, _imp(dict(R, f=forged), "f", site, base_bundle=R["G1"]))
    # a delta claiming a component is unchanged although the base does not hold it as such
    unch = _copy(R["G2d"], tmp_path / "unchanged-claim")

    def claim(tree):
        km = json.loads((tree / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        km["components"] = [c for c in km["components"] if c["kind"] != "ADMISSION_REGISTER"]
        for a in km["capability"]["accounting"]:
            if a["kind"] == "ADMISSION_REGISTER":
                a.update(status="UNCHANGED_FROM_BASE", reason="forged")
        (tree / "KNOWLEDGE_RELEASE.json").write_bytes(json.dumps(km, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    _resign(unch, dev_key, claim)
    row("forged_unchanged_from_base", {"C16_DELTA_STATE_MISMATCH", "KR_RESULT_DIGEST", "KR_INVENTORY", "C16_DELTA_STATE_INVALID",
                                       "C16_SOURCE_ACCOUNTING"},
        _imp(dict(R, u=unch), "u", site, base_bundle=R["G1"]))
    # base not ACTIVE (G2 staged, not activated): refused under the default policy, accepted as "retained"
    s2 = _site(tmp_path / "s2")
    assert _imp(R, "G1", s2).activated and _imp(R, "G2", s2, stage_only=True).staged
    b2 = _tree(s2)
    r = _imp(R, "G3d", s2, base_bundle=R["G2"], stage_only=True)
    assert _refused(r) == {"C16_DELTA_BASE_NOT_ACTIVE"} and _tree(s2) == b2
    rows["base_not_active"] = sorted(r.contract_errors)
    assert _imp(R, "G3d", s2, base_bundle=R["G2"], stage_only=True, delta_base="retained").staged
    # replay and downgrade: G3 active, then the older G2 delta (its generation pruned) is a downgrade
    s3 = _site(tmp_path / "s3")
    assert _imp(R, "G1", s3).activated and _imp(R, "G3", s3).activated
    b3 = _tree(s3)
    r = _imp(R, "G2d", s3, base_bundle=R["G1"], delta_base="retained")
    assert "DOWNGRADE_OR_REPLAY" in _refused(r) and _tree(s3) == b3
    rows["downgrade"] = sorted(r.contract_errors)
    # replay of an already imported delta under a different bundle (same release id, other bytes): never rewritten
    s4 = _site(tmp_path / "s4")
    assert _imp(R, "G1", s4).activated and _imp(R, "G2d", s4, base_bundle=R["G1"]).activated
    other = _copy(R["G2d"], tmp_path / "replay-other")
    _resign(other, dev_key, lambda t: (t / "CHANGES.json").write_bytes((t / "CHANGES.json").read_bytes() + b" "))
    b4 = _tree(s4)
    r = _imp(dict(R, o=other), "o", s4, base_bundle=R["G1"])
    assert not r.activated and r.refused_reasons and _tree(s4) == b4
    rows["replay_other_bytes"] = r.refused_reasons[:1]
    (tmp_path / "delta-refusals.json").write_text(json.dumps(rows, indent=1, sort_keys=True), encoding="utf-8")


def test_delta_never_resurrects_a_withdrawn_copy(releases, tmp_path):
    """Withdrawn before the delta arrives: the copy the delta ships (A) and a copy carried from the base are
    materialised and MARKED locally excluded (S3-C mark-not-drop), never servable."""
    site = _site(tmp_path / "site", signed=True)
    assert _imp(releases, "G1", site, exclusions=cp1.exclusion_state(site)).activated
    g1 = active_generation(site)
    def ids(b):
        return [json.loads(x)["doc_id"] for x in (b / "data" / "documents.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    docs1, docs2 = set(ids(releases["G1"])), ids(releases["G2"])
    carried = sorted(set(g1["servable"]["documents"]) & set(docs2))[0]
    new_doc = next(d for d in docs2 if d not in docs1)
    cp1.append_exclusion(site, 2, [new_doc, carried])
    st = cp1.exclusion_state(site)
    r = _imp(releases, "G2d", site, base_bundle=releases["G1"], exclusions=st)
    assert r.activated, r.refused_reasons
    gen = active_generation(site)
    assert {new_doc, carried} <= set(gen["locally_excluded"]["documents"])
    assert new_doc not in gen["servable"]["documents"] and carried not in gen["servable"]["documents"]
    assert not servable(site, "documents", new_doc, exclusions=st) and not servable(site, "documents", carried, exclusions=st)


DELTA_CRASH_POINTS = ["delta_after_apply", "delta_after_state_verified", "delta_after_state_validated",
                      "after_vault_object", "after_c16_index", "before_rename", "before_active"]


@pytest.mark.parametrize("point", DELTA_CRASH_POINTS)
def test_crash_during_delta_application_leaves_the_site_unchanged_or_recoverable(releases, tmp_path, monkeypatch, point):
    """A crash at each point while the G2 delta is applied. Before anything is written (the delta points) the site is
    byte-identical to before and the private work folder is gone. After a write (vault, decision index, rename) nothing
    is served from the new generation, and re-offering the same delta recovers: the result equals a FULL import."""
    from mimamsa_importer import importer as imp
    site, work = _site(tmp_path / "site"), tmp_path / "work"
    work.mkdir()
    assert _imp(releases, "G1", site).activated
    before = _tree(site)

    class Crash(RuntimeError):
        pass

    def boom(name):
        if name == point:
            raise Crash(name)
    monkeypatch.setattr(imp, "_crashpoint", boom)
    with pytest.raises(Crash):
        _imp(releases, "G2d", site, base_bundle=releases["G1"], work_dir=work)
    assert list(work.iterdir()) == []                                     # the work folder is always removed
    assert active_generation(site)["release_id"] == _rid(releases["G1"])  # the base still serves
    if point.startswith("delta_"):
        assert _tree(site) == before                                     # nothing written
    monkeypatch.setattr(imp, "_crashpoint", lambda name: None)
    r = _imp(releases, "G2d", site, base_bundle=releases["G1"], work_dir=work)
    assert (r.activated or r.resumed) and not r.refused_reasons, r.refused_reasons
    full = _site(tmp_path / "full")
    assert _imp(releases, "G1", full).activated and _imp(releases, "G2", full).activated
    d, f = _tree(site / "generations" / _rid(releases["G2"])), _tree(full / "generations" / _rid(releases["G2"]))
    gd, gf = json.loads(d.pop("generation.json")), json.loads(f.pop("generation.json"))
    assert d == f and _tree(site / "vault") == _tree(full / "vault")
    for k in ("sums_sha256", "delta"):
        gd.pop(k, None), gf.pop(k, None)
    assert gd == gf
