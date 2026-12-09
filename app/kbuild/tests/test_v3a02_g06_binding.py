"""V3A-02 (P1), build side: S4 declares an eligible copy whose served text is not its G06-verified derivative
quarantined (SERVED_TEXT_NOT_G06_BOUND), and S5 reads the reference site's ACTUAL selection back and refuses the
stage if any served C16 copy serves other bytes. Synthetic bytes only (app/importer/c16_cases.py)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

KBUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KBUILD))
import mimamsa_kbuild  # noqa: E402,F401  (sets the contract and importer paths)

IMPORTER = KBUILD.parent / "importer"
sys.path.insert(0, str(IMPORTER))
import c16_cases as cc  # noqa: E402
from mimamsa_contract.c16 import accounting  # noqa: E402
from mimamsa_importer import active_generation  # noqa: E402
from mimamsa_kbuild.release import G06_UNBOUND_REASON, g06_binding, source_accounting  # noqa: E402
from mimamsa_kbuild.stages import site_g06_binding  # noqa: E402

G06 = "G06_TEXT_DERIVATIVE_VERIFIED"


@pytest.fixture(scope="module", autouse=True)
def synthetic_register():
    """c16_cases' own synthetic register (as test_s4_reprojection): test_s3a's fixture mirror rebinds it."""
    import da_cases
    before = cc.REGISTER
    cc.REGISTER = da_cases.REGISTER
    yield
    cc.REGISTER = before


def _adm(aid, doc, sha, der, *, eligible=True, supersedes=None):
    gates = [{"gate_id": G06, "receipt": {"derivative_sha256": der}}] if der is not False else []
    return {"admission_id": aid, "subject": {"doc_id": doc, "source_copy_sha256": sha}, "application_eligible": eligible,
            "supersedes_admission_id": supersedes, "gates": gates}


def _dt(doc, sha, text_sha):
    return {"doc_id": doc, "source_copy_sha256": sha, "text_sha256": text_sha}


def test_g06_binding_unit():
    s1, s2, s3, s4, s5 = ("1" * 64, "2" * 64, "3" * 64, "4" * 64, "5" * 64)
    a, b, c = "a" * 64, "b" * 64, "c" * 64
    adms = [_adm("A1", "d1", s1, a), _adm("A2", "d2", s2, a), _adm("A3", "d3", s3, False),
            _adm("A4", "d4", s4, a, eligible=False),
            _adm("A5", "d5", s5, a), _adm("A5r", "d5", s5, b, supersedes="A5")]        # revision rebinds G06 to b
    dts = [_dt("d1", s1, a),                          # bound
           _dt("d2", s2, b),                          # another text selected (the WP-2 shape)
           _dt("d3", s3, a),                          # G06 names no derivative but a text is served
           _dt("d4", s4, c),                          # ineligible copy: not served, not checked
           _dt("d5", s5, b),                          # bound by the EFFECTIVE (superseding) admission
           _dt("dx", "9" * 64, c)]                    # no admission: not C16-governed
    out = g06_binding(dts, adms)
    assert [r[0] for r in out["bound"]] == ["d1", "d5"]
    assert [r[0] for r in out["unbound"]] == ["d2", "d3"]
    # two texts served for one copy, one of them the bound one: still unbound
    assert [r[0] for r in g06_binding([_dt("d1", s1, a), _dt("d1", s1, b)], adms)["unbound"]] == ["d1"]
    # a copy that serves no text has nothing to bind
    assert g06_binding([], adms) == {"bound": [], "unbound": []}


def _harness_inputs(hn):
    files, arts, ids, adms = cc.exchange(hn.cp)
    docs = hn.default_docs()
    gen = {"corpus_generation_id": cc.CG, "generation_manifest_sha256": cc.h(files["GENERATION.json"]),
           "hf_repo": "owner/b01-synthetic", "hf_revision": cc.HF_REV, "identities": list(ids.values()), "admissions": adms,
           "receipts_unresolved": set()}
    return files, arts, docs, gen


def _declared(release_id, docs, gen, shipped, unbound):
    reg = source_accounting(release_id=release_id, v1_docs=docs, generations=[gen], shipped_original_shas=shipped,
                            v7_sets={"cycle15": [cc.h(cc.Corpus().f)]}, g06_unbound=unbound)
    return reg


def test_s4_declaration_quarantines_the_unbound_copy_and_the_site_agrees(tmp_path):
    """The build's declared register for a bundle whose v1 layer selects another text for the eligible copy, signed
    into the bundle: the site import (IR-1) quarantines that copy and its recomputed register equals the declaration
    on every reconciled count (no narrowing needed: the build already declared it)."""
    hn = cc.C16Harness(tmp_path / "work")
    cp = hn.cp
    files, arts, docs, gen = _harness_inputs(hn)
    bound = cp.a_text
    cp.a_pages = [p.replace("section", "sect1on") for p in cp.a_pages]
    cp.a_text = cc.derivative_text(cp.a_pages)
    derived = [_dt(cc.DOC_A, cc.h(cp.a), cc.h(cp.a_text))]
    binding = g06_binding(derived, gen["admissions"])
    assert binding["unbound"] == [[cc.DOC_A, cc.h(cp.a), [cc.h(cp.a_text)], cc.h(bound)]]
    unbound = {(r[0], r[1]) for r in binding["unbound"]}
    release = "R16-b01-synthetic-20261209-0000a3a2"
    shipped = {d["source_copy"]["sha256"] for d in docs} | {cc.h(cp.e)}
    decl = _declared(release, docs, gen, shipped, unbound)
    c16src = next(s for s in decl["sources"] if s["path"] == "C16")
    assert c16src["served"] == 0 and c16src["not_served_reasons"].get(G06_UNBOUND_REASON) == 1
    honest = _declared(release, docs, gen, shipped, set())
    assert next(s for s in honest["sources"] if s["path"] == "C16")["served"] == 1      # without the check: declared served
    b = hn.bundle(exchange_files=files, artefacts=arts, release=release, accounting_bytes=accounting.register_bytes(decl),
                  extra={f"text/{cc.h(bound)}.txt": (bound, "text")})
    site = tmp_path / "site"
    r = hn.run(b, site)
    assert r.activated, r.refused_reasons
    assert cc.DOC_A not in r.verified["documents"]
    gdir = site / "generations" / r.release_id
    site_reg = json.loads((gdir / "registers" / "source_accounting.site.json").read_text(encoding="utf-8"))
    s16 = next(s for s in site_reg["sources"] if s["path"] == "C16")
    for f in ("input", "held", "rejected", "quarantined", "eligible", "served"):
        assert s16[f] == c16src[f], f
    assert accounting.compare_declared(decl, site_reg) == []
    # S5 read-back of the site: nothing unbound is served
    assert site_g06_binding(gdir) == {"checked": 0, "issues": []}


@pytest.fixture
def bound_site(tmp_path):
    hn = cc.C16Harness(tmp_path / "work")
    site = tmp_path / "site"
    r = hn.run(hn.bundle(), site)
    assert r.activated, r.refused_reasons
    return hn, site / "generations" / active_generation(site)["release_id"]


def test_s5_read_back_passes_a_bound_site(bound_site):
    _, gdir = bound_site
    assert site_g06_binding(gdir) == {"checked": 1, "issues": []}


def _substitute_on_disk(hn, gdir):
    """Bypass of the importer: the materialised store's selection for the served C16 copy is replaced by another
    well-formed text whose record is re-hashed (what an importer defect or an on-disk edit would leave)."""
    rows = [json.loads(x) for x in (gdir / "records" / "derived_text.jsonl").read_text(encoding="utf-8").splitlines() if x]
    a = next(t for t in rows if t["doc_id"] == cc.DOC_A)
    sub = cc.derivative_text([p.replace("section", "sect1on") for p in hn.cp.a_pages])
    sha = hashlib.sha256(sub).hexdigest()
    (gdir / "derived" / f"{sha}.txt").write_bytes(sub)
    a["text_sha256"] = sha
    (gdir / "records" / "derived_text.jsonl").write_text("".join(json.dumps(t) + "\n" for t in rows), encoding="utf-8")
    return sha


def test_s5_read_back_refuses_a_substituted_selection(bound_site):
    hn, gdir = bound_site
    _substitute_on_disk(hn, gdir)
    out = site_g06_binding(gdir)
    assert out["checked"] == 1 and [i["doc_id"] for i in out["issues"]] == [cc.DOC_A]
    assert {i["code"] for i in out["issues"]} == {"BUILD_G06_BINDING"}


def test_s5_read_back_refuses_rewritten_admissions(bound_site):
    """Rewriting the materialised G06 receipt to match a substitution breaks the admissions digest: refused."""
    hn, gdir = bound_site
    sha = _substitute_on_disk(hn, gdir)
    p = gdir / "corpus-v2" / "admissions.jsonl"
    p.write_bytes(p.read_bytes().replace(cc.h(hn.cp.a_text).encode(), sha.encode()))
    out = site_g06_binding(gdir)
    assert out["issues"] and out["issues"][0]["code"] == "BUILD_G06_BINDING"


def test_s5_read_back_refuses_a_swapped_derived_file(bound_site):
    """The record still names the bound hash but the file under that name holds other bytes."""
    hn, gdir = bound_site
    f = gdir / "derived" / f"{cc.h(hn.cp.a_text)}.txt"
    f.chmod(0o644)
    f.write_bytes(cc.derivative_text([p.upper() for p in hn.cp.a_pages]))
    assert [i["doc_id"] for i in site_g06_binding(gdir)["issues"]] == [cc.DOC_A]
