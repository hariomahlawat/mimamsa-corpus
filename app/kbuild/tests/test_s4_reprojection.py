"""OD-C16-B01-CLS-01 (owner decision 2026-12-05): consumer re-projection of a producer exchange with the pinned adapter.

The producer package is the synthetic real-bytes exchange of `app/importer/c16_cases.py`, with its label-based
relationships replaced by the R6 producer's shape (one subject per folder level with hyphen-joined ids, rule
C16-PROVISION-NAVIGATION, whole-label matched text, the producer's lexicon and AA reading: B01 classification report
section 1). Nothing here uses the network or the real R6 package; the real-package evidence is
`app/b1/evidence/c16_s4_corpus/CLS_REPROJECTION.md`.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

KBUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KBUILD))
import mimamsa_kbuild  # noqa: E402,F401
from mimamsa_kbuild import REPO  # noqa: E402

sys.path.insert(0, str(REPO / "app" / "importer"))
import c16_cases as cc  # noqa: E402
from mimamsa_contract.c16 import adapters, canonical  # noqa: E402
from mimamsa_contract.c16.rules import exchange_issues  # noqa: E402
from mimamsa_importer import c16  # noqa: E402
from mimamsa_kbuild import reprojection as rp  # noqa: E402

NESTED = "Court Martial/Rules Chapter V/AR 22, 23 - Lt Col B01 Example v Union of India.docx"
RELEASE = "R16-b01-synthetic-20261205-0000c0de"


def _jl(b: bytes) -> list[dict]:
    return [json.loads(x) for x in b.decode("utf-8").split("\n") if x]


def r6_shaped(e) -> tuple[list[dict], list[dict]]:
    """The R6 producer's relationships and hyphen-joined subject nodes for identity `e`'s observation."""
    o = e["provenance"]["observations"][0]
    path = o["relative_path"]
    folders, stem = path.split("/")[:-1], path.split("/")[-1].rsplit(".", 1)[0]
    ctx = dict(doc_id=e["doc_id"], sha=e["source_copy"]["sha256"], subject_node=e["work_identity"]["graph_node_ref"],
               collection=o["collection"], rel_path=path, inventory_id=o["inventory_id"])
    hyph = ["SUBJ:local:" + "-".join(adapters.slug(f) for f in folders[:i + 1]) for i in range(len(folders))]
    rels = [adapters._classification("classified_under_subject", target={"resolved": True, "node_id": hyph[i]}, basis="FOLDER_PATH",
                                     component=i, matched=folders[i], expansion=None, verification="CURATED_NAVIGATION",
                                     rule="C16-FOLDER-SUBJECT", uncertainty="Owner folder classification is a navigation aid.", **ctx)
            for i in range(len(folders))]
    p = adapters.parse_provision_label(stem)
    code = adapters.ABBREVIATIONS[p["abbr"]]
    for n in p["numbers"]:
        rels.append(adapters._classification(
            "associated_with_provision", target={"resolved": True, "node_id": f"PROV:{code['code']}:{code['prefix']}.{n}"},
            basis="FILENAME_PATTERN", component=-1, matched=stem, verification="CANDIDATE", rule="C16-PROVISION-NAVIGATION",
            expansion={"abbreviation": p["abbr"], "expansion": "Army Rules, 1954", "lexicon_ref": "C16-ABBREVIATION-LEXICON/2.0", "alternatives": []},
            uncertainty="Provision association is an automated filename candidate.", **ctx))
    template = adapters.local_subject_nodes([path], o["collection"])
    nodes = []
    for i, t in enumerate(sorted(template, key=lambda t: len(t["node_id"]))):
        n = copy.deepcopy(t)
        n["node_id"] = hyph[i]
        n["parent_ids"] = [hyph[i - 1]] if i else n.get("parent_ids", [])
        nodes.append(n)
    return rels, nodes


def regenerate_manifest(files: dict[str, bytes]) -> dict[str, bytes]:
    """GENERATION.json's file list after a population file changed (as the producer computes it)."""
    man = json.loads(files["GENERATION.json"])
    stems = {"identities": "document_identity", "anchors": "evidence_anchor", "relationships": "corpus_relationship",
             "taxonomy": "taxonomy_node", "admissions": "corpus_admission", "reviewed_records": "reviewed_record"}
    man["files"] = [{"path": n, "record_kind": stems[n.split(".")[0]], "sha256": hashlib.sha256(b).hexdigest(),
                     "records": sum(1 for x in b.split(b"\n") if x)} for n, b in sorted(files.items()) if n.split(".")[0] in stems]
    out = dict(files)
    out["GENERATION.json"] = json.dumps(man, indent=1, sort_keys=True).encode() + b"\n"
    return out


@pytest.fixture(scope="module", autouse=True)
def synthetic_register():
    """c16_cases' own synthetic register for this module. `fixture_mirror.cp1_exchange` (test_s3a) rebinds the
    module-level register to the committed one; restore the synthetic one here and put back whatever was set."""
    import da_cases
    before = cc.REGISTER
    cc.REGISTER = da_cases.REGISTER
    yield
    cc.REGISTER = before


@pytest.fixture(scope="module")
def producer(tmp_path_factory, synthetic_register):
    """An R6-shaped producer package on disk: exchange/, registers/ (receipts and the accounting register),
    derivatives/ and a TRANSFER_SHA256SUMS, as the producer's transfer layout has them."""
    cp = cc.Corpus()
    files, arts, ids, _ = cc.exchange(cp, e_path=NESTED)
    rels = _jl(files["relationships.jsonl"])
    tax = _jl(files["taxonomy.jsonl"])
    prels, pnodes = r6_shaped(ids["E"])
    rels = [r for r in rels if r["evidentiary_basis"] not in rp.LABEL_BASES] + prels
    have = {t["node_id"] for t in tax}
    tax = tax + [n for n in pnodes if n["node_id"] not in have]
    # the producer's provision taxonomy covers every rule number its labels name (as R6's does)
    r22 = next(t for t in tax if t["node_id"] == "PROV:AR-1954:r.22")
    r23 = copy.deepcopy(r22)
    r23.update(node_id="PROV:AR-1954:r.23", label="Rule 23 (fixture label)", aliases=["AR 23"])
    r23["provision"]["number"] = "23"
    tax.append(r23)
    files = dict(files)
    files["relationships.jsonl"] = canonical.dumps_jsonl(rels)
    files["taxonomy.jsonl"] = canonical.dumps_jsonl(tax)
    files = regenerate_manifest(files)
    h = cc.C16Harness(tmp_path_factory.mktemp("work"))
    acc = cc.declared_accounting(RELEASE, files, h.default_docs(), [cc.h(cp.f)])
    pkg = tmp_path_factory.mktemp("producer") / "package"
    for name, b in files.items():
        (pkg / "exchange").mkdir(parents=True, exist_ok=True)
        (pkg / "exchange" / name).write_bytes(b)
    for p, b in arts.items():
        (pkg / p).parent.mkdir(parents=True, exist_ok=True)
        (pkg / p).write_bytes(b)
    (pkg / "registers" / "source_accounting.json").write_bytes(acc)
    (pkg / "derivatives").mkdir()
    (pkg / "derivatives" / f"{cc.h(cp.e_text)}.txt").write_bytes(cp.e_text)
    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(pkg).as_posix()}\n"
                   for p in sorted(pkg.rglob("*")) if p.is_file())
    (pkg / "TRANSFER_SHA256SUMS").write_text(sums, encoding="utf-8", newline="\n")
    return {"pkg": pkg, "files": files, "arts": arts, "ids": ids, "harness": h, "cp": cp}


@pytest.fixture(scope="module")
def reprojected(producer, tmp_path_factory):
    out = tmp_path_factory.mktemp("reprojected") / "package"
    report = rp.reproject_package(producer["pkg"], out)
    return {"out": out, "report": report}


def _exchange(pkg: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted((pkg / "exchange").iterdir())}


def _tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def _codes(ex: dict[str, bytes]) -> set[str]:
    return {i.code for i in c16.classification_issues(_jl(ex["identities.jsonl"]), _jl(ex["relationships.jsonl"]), _jl(ex["taxonomy.jsonl"]))}


# ------------------------------------------------------------------------------------------------ strict validation

def test_producer_shape_is_refused_by_the_unchanged_strict_check(producer):
    assert {"C16_CLASSIFICATION_MISMATCH", "C16_CLASSIFICATION_UNAUTHORISED_RULE", "C16_CLASSIFICATION_MISSING"} <= _codes(producer["files"])


def test_reprojected_package_passes_strict_validation(reprojected):
    ex = _exchange(reprojected["out"])
    assert _codes(ex) == set()
    assert [i for i in exchange_issues(ex, mode="strict", register=cc.REGISTER) if i.severity == "error"] == []
    st = reprojected["report"]["stats"]
    assert st["pinned_relationships"] == st["relationships"] - st["kept_non_label_relationships"] > 0


def test_reprojection_never_writes_the_producer_package(producer, tmp_path):
    before = _tree(producer["pkg"])
    rp.reproject_package(producer["pkg"], tmp_path / "again")
    assert _tree(producer["pkg"]) == before
    with pytest.raises(rp.ReprojectionRefused) as e:
        rp.reproject_package(producer["pkg"], tmp_path / "again")   # never into a non-empty directory
    assert e.value.code == "REPROJECTION_OUTPUT_NOT_EMPTY"
    with pytest.raises(rp.ReprojectionRefused):
        rp.reproject_package(producer["pkg"], producer["pkg"] / "inside")


def test_reprojection_is_deterministic(producer, reprojected, tmp_path):
    rp.reproject_package(producer["pkg"], tmp_path / "second")
    assert _tree(tmp_path / "second") == _tree(reprojected["out"])


def test_identities_admissions_anchors_derivatives_and_receipts_are_byte_identical(producer, reprojected):
    a, b = _tree(producer["pkg"]), _tree(reprojected["out"])
    for rel in a:
        if rel in rp.REPLACED:
            continue
        assert b[rel] == a[rel], rel
    acc_old = (producer["pkg"] / rp.ACCOUNTING).read_bytes()
    acc_new = (reprojected["out"] / rp.ACCOUNTING).read_bytes()
    r = reprojected["report"]
    assert acc_old.replace(r["producer_generation_manifest_sha256"].encode(), r["reprojected_generation_manifest_sha256"].encode()) == acc_new
    rec = json.loads((reprojected["out"] / "REPROJECTION.json").read_text(encoding="utf-8"))
    assert rec["producer"]["producer_transfer_inventory_sha256"] == hashlib.sha256((producer["pkg"] / "TRANSFER_SHA256SUMS").read_bytes()).hexdigest()


def test_a_provision_node_absent_from_the_producer_taxonomy_is_refused_not_invented(producer, tmp_path):
    pkg = tmp_path / "p"
    shutil.copytree(producer["pkg"], pkg)
    t = pkg / "exchange" / "taxonomy.jsonl"
    t.write_bytes(b"".join(x + b"\n" for x in t.read_bytes().split(b"\n") if x and b'"PROV:AR-1954:r.23"' not in x))
    with pytest.raises(rp.ReprojectionRefused) as e:
        rp.reproject_package(pkg, tmp_path / "out")
    assert e.value.code == "REPROJECTION_TAXONOMY_MISSING"
    assert not (tmp_path / "out").exists()


def test_generation_digest_bound_anywhere_else_is_refused(producer, tmp_path):
    pkg = tmp_path / "p"
    shutil.copytree(producer["pkg"], pkg)
    gen = hashlib.sha256((pkg / "exchange" / "GENERATION.json").read_bytes()).hexdigest()
    (pkg / "registers" / "extra.json").write_text(json.dumps({"bound": gen}), encoding="utf-8")
    with pytest.raises(rp.ReprojectionRefused) as e:
        rp.reproject_package(pkg, tmp_path / "out")
    assert e.value.code == "REPROJECTION_GENERATION_BOUND_ELSEWHERE"


# ------------------------------------------------------------------------------------------------ supplementary register

def test_supplement_keeps_every_producer_classification_with_provenance(producer, reprojected):
    entries = rp.load_supplement(reprojected["out"])
    prels = [r for r in _jl(producer["files"]["relationships.jsonl"]) if r["evidentiary_basis"] in rp.LABEL_BASES]
    ptax = _jl(producer["files"]["taxonomy.jsonl"])
    rel_entries = [e for e in entries if e["entry_kind"] == "relationship"]
    assert sorted(canonical.canonical_bytes(e["producer_record"]) for e in rel_entries) == sorted(canonical.canonical_bytes(r) for r in prels)
    assert len([e for e in entries if e["entry_kind"] == "taxonomy_node"]) == len(ptax)
    gen = hashlib.sha256(producer["files"]["GENERATION.json"]).hexdigest()
    for e in entries:
        assert e["status"] == "REFERENCE_ONLY_NOT_ADMITTED"
        assert (e["admission_effect"], e["serving_effect"], e["eligibility_effect"]) == ("NONE", "NONE", "NONE")
        assert e["provenance"]["producer_generation_manifest_sha256"] == gen
        assert e["producer_record_sha256"] == canonical.record_sha256(e["producer_record"])
    assert not any(e["pinned_adapter_equivalent"] for e in rel_entries)   # R6 shape: no producer classification is the contract's


@pytest.mark.parametrize("tamper", ["entry_bytes", "effect", "entry_digest", "drop_entry", "manifest_digest"])
def test_tampered_supplement_is_refused_and_admission_is_unaffected(reprojected, tmp_path, tamper):
    """Choice: REFUSED, never partially used. A register that does not verify is not loaded at all (load_supplement
    raises); admission never reads it, so the admitted exchange and its strict result are identical either way."""
    pkg = tmp_path / "t"
    shutil.copytree(reprojected["out"], pkg)
    ent = pkg / rp.SUPPLEMENT_ENTRIES
    man_p = pkg / rp.SUPPLEMENT_MANIFEST
    lines = ent.read_bytes().split(b"\n")
    if tamper == "entry_bytes":
        lines[0] = lines[0].replace(b'"CANDIDATE"', b'"VERIFIED"', 1) if b'"CANDIDATE"' in lines[0] else lines[0] + b" "
        ent.write_bytes(b"\n".join(lines))
    elif tamper == "effect":   # consistent digests: the schema still refuses any effect but NONE
        e = json.loads(lines[0])
        e["admission_effect"] = "ADMIT"
        lines[0] = canonical.canonical_bytes(e)
        ent.write_bytes(b"\n".join(lines))
        man = json.loads(man_p.read_text(encoding="utf-8"))
        man["entries_sha256"] = hashlib.sha256(ent.read_bytes()).hexdigest()
        man_p.write_text(json.dumps(man), encoding="utf-8")
    elif tamper == "entry_digest":   # a changed producer record with consistent file digests
        e = json.loads(lines[0])
        e["producer_record"]["record_kind"] = "x"
        lines[0] = canonical.canonical_bytes(e)
        ent.write_bytes(b"\n".join(lines))
        man = json.loads(man_p.read_text(encoding="utf-8"))
        man["entries_sha256"] = hashlib.sha256(ent.read_bytes()).hexdigest()
        man_p.write_text(json.dumps(man), encoding="utf-8")
    elif tamper == "drop_entry":
        ent.write_bytes(b"\n".join(lines[1:]))
    else:
        man = json.loads(man_p.read_text(encoding="utf-8"))
        man["entries_sha256"] = "0" * 64
        man_p.write_text(json.dumps(man), encoding="utf-8")
    assert rp.supplement_issues(pkg)
    with pytest.raises(rp.ReprojectionRefused):
        rp.load_supplement(pkg)
    assert _exchange(pkg) == _exchange(reprojected["out"])
    assert _codes(_exchange(pkg)) == set()


def test_a_supplement_entry_can_never_become_an_admitted_relationship(producer, reprojected):
    """The supplement is not an input to admission; and copying any non-equivalent entry into the admitted set is
    refused by the unchanged strict check."""
    ex = _exchange(reprojected["out"])
    admitted = {canonical.canonical_bytes(r) for r in _jl(ex["relationships.jsonl"])}
    entries = [e for e in rp.load_supplement(reprojected["out"]) if e["entry_kind"] == "relationship"]
    assert entries and not any(canonical.canonical_bytes(e["producer_record"]) in admitted for e in entries if not e["pinned_adapter_equivalent"])
    for e in entries:
        rels = _jl(ex["relationships.jsonl"]) + [e["producer_record"]]
        smuggled = dict(ex, **{"relationships.jsonl": canonical.dumps_jsonl(rels)})
        assert "C16_CLASSIFICATION_MISMATCH" in _codes(smuggled)


# ------------------------------------------------------------------------------------------------ signed bundle, B01 import

def _bundle(producer, pkg: Path, *, supplement: bool, tamper_after_signing: bool = False):
    h = producer["harness"]
    extra = rp.bundle_extra_files(pkg)
    supp = {k: v for k, v in extra.items() if k.startswith(rp.SUPPLEMENT_DIR)} if supplement else {}
    b = h.bundle(exchange_files=_exchange(pkg), artefacts={k: (pkg / k).read_bytes() for k in producer["arts"]},
                 accounting_bytes=(pkg / rp.ACCOUNTING).read_bytes(), release=RELEASE, extra=supp)
    if tamper_after_signing:
        p = b / rp.SUPPLEMENT_ENTRIES
        p.write_bytes(p.read_bytes().replace(b'"REFERENCE_ONLY_NOT_ADMITTED"', b'"ADMITTED"', 1))
    return b


def _verdicts(site: Path) -> list[dict]:
    return json.loads((site / "generations" / RELEASE / "c16" / "verdicts.json").read_text(encoding="utf-8"))["copies"]


def test_import_with_and_without_the_supplement_is_identical_and_nothing_of_it_is_materialised(producer, reprojected, tmp_path):
    h = producer["harness"]
    r1 = h.run(_bundle(producer, reprojected["out"], supplement=False), tmp_path / "s1")
    r2 = h.run(_bundle(producer, reprojected["out"], supplement=True), tmp_path / "s2")
    assert r1.activated and r2.activated, (r1.refused_reasons, r2.refused_reasons)
    assert _verdicts(tmp_path / "s1") == _verdicts(tmp_path / "s2")
    g = tmp_path / "s2" / "generations" / RELEASE
    assert not any(p.relative_to(g).as_posix().startswith("supplementary/") for p in g.rglob("*"))
    assert (g / "corpus-v2" / "relationships.jsonl").read_bytes() == (reprojected["out"] / "exchange" / "relationships.jsonl").read_bytes()


def test_supplement_tampered_after_signing_refuses_the_bundle_and_leaves_the_site_untouched(producer, reprojected, tmp_path):
    from mimamsa_importer import configure_site
    h = producer["harness"]
    site = tmp_path / "s"
    configure_site(site, exclusion_channel="none")
    before = _tree(site)
    r = h.run(_bundle(producer, reprojected["out"], supplement=True, tamper_after_signing=True), site)
    assert not r.activated
    assert "CHECKSUM_MISMATCH" in (r.contract_errors or [])
    assert _tree(site) == before


def test_accounting_parity_with_the_producer_exchange(producer, reprojected, tmp_path, monkeypatch):
    """Copies, decisions, served/held/rejected and the copy identity set are those of the producer's own exchange
    (imported with the classification check stubbed, analysis only, as R6_REPLAY did)."""
    h = producer["harness"]
    r_new = h.run(_bundle(producer, reprojected["out"], supplement=True), tmp_path / "new")
    assert r_new.activated
    new = _verdicts(tmp_path / "new")
    monkeypatch.setattr(c16, "classification_issues", lambda *_a, **_k: [])
    r_old = h.run(_bundle(producer, producer["pkg"], supplement=False), tmp_path / "old")
    assert r_old.activated
    old = _verdicts(tmp_path / "old")

    def key(cs):
        return sorted((c["doc_id"], c["sha256"], c.get("decision"), bool(c.get("served"))) for c in cs)
    assert key(new) == key(old)
