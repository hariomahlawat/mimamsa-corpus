"""R2 G4: S1 fetches the S2 reconcile's inputs (every data/text, data/meta and admission manifest at the canonical
revision) read-only, verifies them like every input and records them in INVENTORY.json, without adding them to the
release selection or bundle. Synthetic data only (fake HF transport over the SYN fixture)."""
from __future__ import annotations

import copy
import json

import pytest
from conftest import load_spec

import fake_hf
from mimamsa_kbuild import hf_fetch, real_corpus
from mimamsa_kbuild.cli import run_build
from mimamsa_kbuild.errors import BuildRefused
from mimamsa_kbuild.fixture_mirror import revision_root

from test_s3a import Reg, _pin_page_config, _sha

EXTRA = "zz-reconcile-only-doc"          # admitted at the revision, not selected
EXTRA_RESTRICTED = "zz-reconcile-restricted-doc"
TRANSFER = hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=1, retries=0)


def _world(mirror):
    v1 = revision_root(mirror, "owner/fixture-corpus", "008d447011808d3d3f9095b0dbf14125002d1642") / "v1"
    canon = fake_hf.canonical_from_mirror(v1)
    rows = [json.loads(x) for x in (v1 / "data" / "documents.jsonl").read_text(encoding="utf-8").splitlines() if x]
    for d in (EXTRA, EXTRA_RESTRICTED):
        canon[f"data/text/{d}.txt"] = f"[[page 1]]\nsynthetic reconcile-only text of {d}\n".encode()
        canon[f"data/meta/{d}.json"] = json.dumps({"doc_id": d, "text_path": f"data/text/{d}.txt"}).encode()
    canon["data/text/nested/not-a-corpus-text.txt"] = b"never a reconcile input"
    overlap = rows[0]
    v7 = fake_hf.v7_package(overlap["source_copy"]["sha256"], overlap["doc_id"])
    plan = fake_hf.plan([r["doc_id"] for r in rows], canon, v7)
    plan["canonical"]["reconcile_inputs"] = {"prefixes": list(real_corpus.RECONCILE_PREFIXES), "purpose": real_corpus.RECONCILE_PURPOSE}
    return canon, v7, rows, plan


def _fetch(tmp_path, mirror, *, register=None, tamper=None):
    canon, v7, rows, plan = _world(mirror)
    fake = fake_hf.FakeHF({(fake_hf.REPO, fake_hf.CANON_REV): canon, (fake_hf.REPO, fake_hf.V7_REV): v7})
    fake.tamper.update(tamper or {})
    lister, opener = fake.routed()
    got = real_corpus.fetch_sources(plan, cache_root=tmp_path / "cache", register=register or Reg(ids={EXTRA_RESTRICTED}),
                                    transfer=TRANSFER, lister=lister, opener=opener)
    return got, fake, rows


def test_plan_reconcile_inputs_must_name_exactly_the_prefixes(mirror):
    _, _, _, plan = _world(mirror)
    spec = load_spec()
    spec["inputs"]["hf"] = [{"repo": fake_hf.REPO, "revision": fake_hf.CANON_REV, "purpose": "x"},
                            {"repo": fake_hf.REPO, "revision": fake_hf.V7_REV, "purpose": "x"}]
    assert real_corpus.plan_issues(plan, spec) == []
    for bad in ({"prefixes": ["data/text/"], "purpose": "x"}, {"prefixes": list(real_corpus.RECONCILE_PREFIXES)},
                {"prefixes": list(real_corpus.RECONCILE_PREFIXES) + ["data/raw/"], "purpose": "x"}):
        p = copy.deepcopy(plan)
        p["canonical"]["reconcile_inputs"] = bad
        assert any("reconcile_inputs" in m for m in real_corpus.plan_issues(p, spec))


def test_reconcile_inputs_are_fetched_verified_and_kept_apart(tmp_path, mirror):
    got, fake, rows = _fetch(tmp_path, mirror)
    recon = got["reconcile_inputs"]
    assert f"data/text/{EXTRA}.txt" in recon and f"data/meta/{EXTRA}.json" in recon
    assert "data/manifest.csv" in recon and "data/text/nested/not-a-corpus-text.txt" not in recon
    # the reconcile-only document is never among the selection's files
    sel = got["hf"][(fake_hf.REPO, fake_hf.CANON_REV)]
    assert not any(EXTRA in p for p in sel)
    # every selected text is also a reconcile input (the reconcile needs them all), read from the same verified cache
    assert all(f"data/text/{r['doc_id']}.txt" in recon for r in rows)
    # restricted: skipped before download, counted apart from the selection's restricted count
    assert not any(EXTRA_RESTRICTED in p for p in fake.opened) and not any(EXTRA_RESTRICTED in p for p in recon)
    assert got["reconcile_restricted_skipped"] == 2 and got["restricted_skipped"] == 0
    # the cached copy is content-addressed and indexed for C4's reconcile
    repo = got["repos"][(fake_hf.REPO, fake_hf.CANON_REV)]
    assert repo.read(f"data/text/{EXTRA}.txt").startswith(b"[[page 1]]")


def test_a_tampered_reconcile_input_refuses_at_s1(tmp_path, mirror):
    with pytest.raises(BuildRefused) as e:
        _fetch(tmp_path, mirror, tamper={f"data/text/{EXTRA}.txt": b"not the pinned bytes"})
    assert e.value.code == "BUILD_INPUT_HASH"


@pytest.fixture(scope="module", autouse=True)
def made_up_library():
    """The real layout is filled with made-up documents here: they may lack the ones a repair needs, never hold them wrongly."""
    from mimamsa_kbuild import product_inputs
    real = product_inputs.require_library_fit
    with pytest.MonkeyPatch.context() as m:
        m.setattr(product_inputs, "require_library_fit", lambda records, **k: real(records, **{**k, "fixture": True}))
        yield


@pytest.fixture(scope="module")
def recon_build(tmp_path_factory, mirror, dev_key, accel_tool):
    tmp = tmp_path_factory.mktemp("recon")
    canon, v7, rows, plan = _world(mirror)
    fake = fake_hf.FakeHF({(fake_hf.REPO, fake_hf.CANON_REV): canon, (fake_hf.REPO, fake_hf.V7_REV): v7})
    plan_path = tmp / "recon.fetch.json"
    plan_path.write_bytes(json.dumps(plan, indent=1, sort_keys=True).encode())
    spec = _pin_page_config(load_spec())
    spec["build_id"], spec["output_dir"] = "B-20261210-syn-recon", "build/B-20261210-syn-recon"
    spec["release"]["release_id"] = "R16-syn-recon-20261210-0000000b"
    spec["inputs"]["hf"] = [{"repo": fake_hf.REPO, "revision": fake_hf.CANON_REV, "purpose": "synthetic canonical layout"},
                            {"repo": fake_hf.REPO, "revision": fake_hf.V7_REV, "purpose": "synthetic v7 package"}]
    spec["inputs"]["producer_generations"] = []
    spec["inputs"]["models"] = []
    spec["inputs"]["tools"].append({"name": real_corpus.PLAN_TOOL, "version": "1", "commit": None, "config_sha256": _sha(plan_path.read_bytes())})
    out = tmp / "out"
    run_build(spec, out, dev_key=dev_key, accel=accel_tool, apply_budget=False, fetch_plan=plan_path, hf_cache=tmp / "cache",
              hf_transport=fake.routed())
    return {"root": out / spec["output_dir"], "rows": rows}


def test_reconcile_only_blob_is_recorded_but_never_selected_or_bundled(recon_build):
    root = recon_build["root"]
    inv = json.loads((root / "S1" / "INVENTORY.json").read_text(encoding="utf-8"))
    ri = inv["layout"]["reconcile_inputs"]
    paths = {f["path"] for f in ri["files"]}
    assert f"data/text/{EXTRA}.txt" in paths and f"data/meta/{EXTRA}.json" in paths and "data/manifest.csv" in paths
    assert ri["restricted_skipped_before_download"] == 0     # the committed register lists none of the synthetic docs
    assert ri["prefixes"] == list(real_corpus.RECONCILE_PREFIXES)
    # not an `hf` input file, not converted, not in any later stage output, not in the signed bundle
    assert not any(EXTRA in f["path"] for h in inv["hf"] for f in h["files"])
    val = json.loads((root / "S2" / "VALIDATION.json").read_text(encoding="utf-8"))
    assert val["conversion"]["canonical"]["converted"] == len(recon_build["rows"])
    for sid in ("S2", "S3", "S4", "S7", "S8"):
        man = json.loads((root / sid / "STAGE.json").read_text(encoding="utf-8"))
        assert not any(EXTRA in json.dumps(o) for o in man["outputs"]), sid
    sums = (root / "S8" / "bundle" / "SHA256SUMS").read_text(encoding="utf-8")
    assert EXTRA not in sums
    for p in (root / "S8" / "bundle").rglob("*"):
        if p.is_file() and p.stat().st_size < 50_000_000:
            assert EXTRA.encode() not in p.read_bytes(), p.name
