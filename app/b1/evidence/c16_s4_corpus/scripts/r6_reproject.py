"""OD-C16-B01-CLS-01 evidence: consumer re-projection of the real R6 producer package with mimamsa_kbuild.reprojection,
then the strict B01 import of the re-projected package (read-only on the producer's package; analysis only).

    python -I r6_reproject.py --repo <checkout> --package <...\\producer-contract-2.1-r6-transfer> --scratch <empty dir> --out CLS_REPROJECTION.json

The producer package is never written (its file digests are compared before and after). Output: aggregate counts and
digests only, no path, label or name from the owner's collection. The signed development import is the one
`app/b1/evidence/c16_b01_classification/scripts/r6_replay.py` uses (`run_import`), reused unchanged, plus the
supplementary register carried as a bundle file of kind 'other'.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path


def tree_digest(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def signed_import(repo: Path, package: Path, *, with_supplement: bool, tamper_after_signing: bool = False) -> dict:
    """r6_replay.run_import's development bundle, built from reprojection.bundle_extra_files (supplement optional)."""
    from mimamsa_contract.devbundle import new_dev_keypair, write_bundle
    from mimamsa_contract.restricted import load_register
    from mimamsa_importer import active_generation, configure_site, import_release
    from mimamsa_kbuild import reprojection as rp
    register = load_register(repo / "config/restricted_material.json")
    extra = rp.bundle_extra_files(package)
    if not with_supplement:
        extra = {k: v for k, v in extra.items() if not k.startswith(rp.SUPPLEMENT_DIR)}
    accounting = (package / "registers/source_accounting.json").read_bytes()
    manifest = json.loads((repo / "app/contract/examples/release_manifest.example.json").read_text(encoding="utf-8"))
    manifest["release_id"], manifest["release_sequence"] = json.loads(accounting)["release_id"], 1
    manifest["restricted_material"].update(config_sha256=register.config_sha256, restriction_ids_applied=sorted(register.restriction_ids))
    key, pub = new_dev_keypair()
    expected = {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"])
                for a in (json.loads(x) for x in (package / "exchange/admissions.jsonl").read_text(encoding="utf-8").splitlines() if x)}
    with tempfile.TemporaryDirectory() as td:
        bundle, site = Path(td) / "bundle", Path(td) / "site"
        write_bundle(bundle, manifest, documents=[], derived=[], extra_files=extra, signing_key=key, public_key_raw=pub)
        if tamper_after_signing:
            p = bundle / rp.SUPPLEMENT_ENTRIES
            p.write_bytes(p.read_bytes().replace(b'"REFERENCE_ONLY_NOT_ADMITTED"', b'"ADMITTED"', 1))
        configure_site(site, exclusion_channel="none")
        before = tree_digest(site)
        res = import_release(bundle, site, trusted_public_key=pub, mode="development", register=register, exclusions=None)
        copies, gen_files, gen_rels = [], [], None
        if res.activated:
            g = site / "generations" / manifest["release_id"]
            copies = json.loads((g / "c16/verdicts.json").read_text(encoding="utf-8"))["copies"]
            gen_files = sorted(p.relative_to(g).as_posix() for p in g.rglob("*") if p.is_file())
            r = g / "corpus-v2" / "relationships.jsonl"
            gen_rels = hashlib.sha256(r.read_bytes()).hexdigest() if r.is_file() else None
        active = (active_generation(site) or {}).get("release_id")
        site_unchanged = (not res.activated) and tree_digest(site) == before
    observed = {(c.get("doc_id"), c.get("sha256")) for c in copies}
    return {"activated": res.activated, "active_release_id": active, "copies": len(copies),
            "served": sum(bool(c.get("served")) for c in copies),
            "held": sum(str(c.get("decision", "")).startswith("HELD_") for c in copies),
            "rejected": sum(str(c.get("decision", "")).startswith(("REJECTED_", "EXCLUDED_")) for c in copies),
            "decisions": dict(sorted(Counter(str(c.get("decision")) for c in copies).items())),
            "verdicts_sha256": hashlib.sha256(json.dumps(sorted(copies, key=lambda c: (c.get("doc_id"), c.get("sha256"))), sort_keys=True).encode()).hexdigest(),
            "exact_copy_coverage": observed == expected and len(copies) == len(expected),
            "copy_identity_set_sha256": hashlib.sha256("".join(f"{d}\0{s}\n" for d, s in sorted(expected)).encode()).hexdigest(),
            "generation_files_under_supplementary": sum(f.startswith("supplementary/") for f in gen_files),
            "generation_relationships_sha256": gen_rels,
            "contract_errors": sorted(set(res.contract_errors)), "refused_reasons": sorted({str(x)[:80] for x in (res.refused_reasons or [])}),
            "site_unchanged_when_refused": site_unchanged if not res.activated else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    repo, package, scratch = Path(a.repo).resolve(), Path(a.package).resolve(), Path(a.scratch).resolve()
    if scratch.exists() and any(scratch.iterdir()):
        raise SystemExit("--scratch must be empty")
    sys.path[:0] = [str(repo / "app/kbuild"), str(repo / "app/importer"), str(repo / "app/contract")]
    import mimamsa_kbuild  # noqa: F401
    from mimamsa_contract.c16 import canonical
    from mimamsa_importer import c16
    from mimamsa_kbuild import reprojection as rp

    def jl(p):
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x]
    before = tree_digest(package)
    out = {"package": {"transfer_inventory_sha256": hashlib.sha256((package / "TRANSFER_SHA256SUMS").read_bytes()).hexdigest(),
                       "generation_manifest_sha256": hashlib.sha256((package / "exchange/GENERATION.json").read_bytes()).hexdigest()}}
    ex = package / "exchange"
    out["producer_strict_codes"] = dict(sorted(Counter(i.code for i in c16.classification_issues(
        jl(ex / "identities.jsonl"), jl(ex / "relationships.jsonl"), jl(ex / "taxonomy.jsonl"))).items()))
    dst = scratch / "r6-reprojected"
    out["reprojection"] = rp.reproject_package(package, dst)
    rex = dst / "exchange"
    out["reprojected_strict_codes"] = dict(sorted(Counter(i.code for i in c16.classification_issues(
        jl(rex / "identities.jsonl"), jl(rex / "relationships.jsonl"), jl(rex / "taxonomy.jsonl"))).items()))
    out["byte_identical"] = {name: hashlib.sha256((ex / name).read_bytes()).digest() == hashlib.sha256((rex / name).read_bytes()).digest()
                             for name in ("identities.jsonl", "admissions.jsonl", "anchors.jsonl", "reviewed_records.jsonl")}
    out["byte_identical"]["derivatives"] = tree_digest(package / "derivatives") == tree_digest(dst / "derivatives")
    out["byte_identical"]["registers_except_accounting"] = all(
        hashlib.sha256(p.read_bytes()).digest() == hashlib.sha256((dst / "registers" / p.relative_to(package / "registers")).read_bytes()).digest()
        for p in (package / "registers").rglob("*") if p.is_file() and p.name != "source_accounting.json")
    acc_old = (package / "registers/source_accounting.json").read_bytes()
    acc_new = (dst / "registers/source_accounting.json").read_bytes()
    out["accounting_differs_only_by_generation_digest"] = acc_old.replace(
        out["reprojection"]["producer_generation_manifest_sha256"].encode(), out["reprojection"]["reprojected_generation_manifest_sha256"].encode()) == acc_new
    out["supplement_issues"] = rp.supplement_issues(dst)
    sup = rp.load_supplement(dst)
    admitted = {canonical.canonical_bytes(r) for r in jl(rex / "relationships.jsonl")}
    out["supplement_non_equivalent_entries_in_admitted_set"] = sum(
        canonical.canonical_bytes(e["producer_record"]) in admitted for e in sup if e["entry_kind"] == "relationship" and not e["pinned_adapter_equivalent"])
    # tamper (package level): the register is refused; the admitted exchange is untouched by construction
    tp = scratch / "tampered"
    shutil.copytree(dst, tp)
    p = tp / rp.SUPPLEMENT_ENTRIES
    p.write_bytes(p.read_bytes().replace(b'"NONE"', b'"ADMIT"', 1))
    out["tampered_supplement_issue_codes"] = sorted({i["code"] for i in rp.supplement_issues(tp)})
    out["import"] = {
        "reprojected_strict_without_supplement": signed_import(repo, dst, with_supplement=False),
        "reprojected_strict_with_supplement": signed_import(repo, dst, with_supplement=True),
        "reprojected_with_supplement_tampered_after_signing": signed_import(repo, dst, with_supplement=True, tamper_after_signing=True),
        "tampered_supplement_resigned": signed_import(repo, tp, with_supplement=True),
    }
    replay = json.loads((repo / "app/b1/evidence/c16_b01_classification/R6_REPLAY.json").read_text(encoding="utf-8"))
    ref = replay["reprojected_strict"]
    keys = ("activated", "copies", "served", "held", "rejected", "exact_copy_coverage", "copy_identity_set_sha256")
    out["parity_with_R6_REPLAY_reprojected_strict"] = {k: out["import"]["reprojected_strict_with_supplement"][k] == ref[k] for k in keys}
    out["parity_with_R6_REPLAY_reprojection_counts"] = {
        "relationships": out["reprojection"]["stats"]["relationships"] == replay["reprojection"]["relationships"],
        "provision_relationships": out["reprojection"]["stats"]["pinned_provision_relationships"] == replay["reprojection"]["provision_relationships"],
        "provision_unresolved_candidates": out["reprojection"]["stats"]["pinned_provision_unresolved_candidates"] == replay["reprojection"]["provision_unresolved_candidates"]}
    out["producer_package_unchanged"] = tree_digest(package) == before
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
