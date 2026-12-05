"""Read-only replay of the C16 producer's R6 transfer package against this checkout's B01 importer (analysis only).

    python -I r6_replay.py --repo <checkout> --package <...\\producer-contract-2.1-r6-transfer> --scratch <empty dir> --out R6_REPLAY.json

The package is never written: the re-projection copies it into --scratch first. Output is aggregate counts and digests
only (no paths, labels or names from the owner's collection). Sections:
  causes        field-level comparison of the producer's relationships with `adapters.classify_path`
  codes         `c16.classification_issues` on the package, by code
  import_strict the signed development import (as `c16_b01_verify.py` builds it) with the committed validator
  import_without_classification_check  the same import with `classification_issues` stubbed to [] IN THIS PROCESS
                ONLY, to show the held-only accounting does not depend on the classification check
  reprojected_strict  the package with relationships.jsonl replaced by the pinned adapter's output for every local
                observation (taxonomy reduced to the nodes those targets need; GENERATION.json file list and the
                accounting's bound generation digest recomputed; every other byte unchanged), imported strictly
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


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x]


def causes(adapters, ex: Path) -> dict:
    ids, rels = jl(ex / "identities.jsonl"), jl(ex / "relationships.jsonl")
    c = Counter(identities=len(ids), relationships=len(rels))
    c["graph_node_ref_unresolved"] = sum(isinstance(d["work_identity"]["graph_node_ref"], dict) for d in ids)
    by: dict[tuple, list] = {}
    for r in rels:
        cp = r["classification_provenance"]
        by.setdefault((r["subject"]["doc_id"], cp["relative_path"], cp["inventory_id"]), []).append(r)
    for d in ids:
        for o in d["provenance"]["observations"]:
            if not o["collection"].startswith("local:"):
                continue
            c["local_observations"] += 1
            rs = by.pop((d["doc_id"], o["relative_path"], o["inventory_id"]), [])
            want = adapters.classify_path(o["relative_path"], doc_id=d["doc_id"], sha=d["source_copy"]["sha256"],
                                          subject_node=d["work_identity"]["graph_node_ref"], collection=o["collection"],
                                          inventory_id=o["inventory_id"])
            ok = sorted(json.dumps(x, sort_keys=True) for x in want) == sorted(json.dumps(x, sort_keys=True) for x in rs)
            c["observations_byte_identical_to_adapter"] += ok
            folders = o["relative_path"].split("/")[:-1]
            leaf = adapters.local_subject_id(folders) if folders else None
            anc = {adapters.local_subject_id(folders[:i + 1]) for i in range(len(folders))}
            hyphen = {"SUBJ:local:" + "-".join(adapters.slug(f) for f in folders[:i + 1]) for i in range(len(folders))}
            ps = [x for x in rs if x["category"] == "classified_under_subject"]
            ws = [x for x in want if x["category"] == "classified_under_subject"]
            c["subject.producer_relationships"] += len(ps)
            c["subject.adapter_relationships"] += len(ws)
            c["subject.observations_with_one_relationship_per_folder_level"] += len(ps) == len(folders)
            c["subject.observations_missing_contract_leaf_node"] += leaf not in {x["target"]["node_id"] for x in ps}
            c["subject.producer_node_ids_not_contract_ids"] += sum(x["target"]["node_id"] not in anc for x in ps)
            c["subject.producer_node_ids_equal_hyphen_joined_folder_slugs"] += sum(x["target"]["node_id"] in hyphen for x in ps)
            c["subject.uncertainty_text_differs"] += sum(bool(ws) and x["uncertainty"] != ws[0]["uncertainty"] for x in ps)
            pp = [x for x in rs if x["category"] == "associated_with_provision"]
            wp = [x for x in want if x["category"] == "associated_with_provision"]
            c["provision.producer_relationships"] += len(pp)
            c["provision.adapter_relationships"] += len(wp)
            c["provision.adapter_unresolved_candidates"] += sum(not x["target"]["resolved"] for x in wp)
            wt = Counter(x["target"]["node_id"] for x in wp if x["target"]["resolved"])
            pt = Counter(x["target"]["node_id"] for x in pp if x["target"]["resolved"])
            c["provision.resolved_targets_in_both"] += sum((wt & pt).values())
            c["provision.producer_resolved_targets_adapter_does_not_read"] += sum((pt - wt).values())
            c["provision.adapter_resolved_targets_producer_lacks"] += sum((wt - pt).values())
            for x in pp:
                c[f"provision.rule_id.{x['source']['rule_id']}"] += 1
                e = x["classification_provenance"]["abbreviation_expansion"] or {}
                a = adapters.ABBREVIATIONS.get(e.get("abbreviation") or "")
                c[f"provision.expansion_differs.{e.get('abbreviation')}"] += bool(a) and e.get("expansion") != a["expansion"]
                c["provision.lexicon_ref_differs"] += e.get("lexicon_ref") != adapters.ABBREV_LEXICON_REF
                m = x["classification_provenance"]["matched_text"]
                c["provision.matched_text_not_in_adapter_form"] += not any(m == y["classification_provenance"]["matched_text"] for y in wp)
    c["relationships_not_bound_to_an_observation"] = sum(len(v) for v in by.values())
    return dict(sorted(c.items()))


def reproject(adapters, canonical, src: Path, dst: Path) -> dict:
    shutil.copytree(src, dst)
    ex = dst / "exchange"
    ids = jl(ex / "identities.jsonl")
    rels, paths, coll = [], [], None
    for d in ids:
        for o in d["provenance"]["observations"]:
            if o["collection"].startswith("local:"):
                coll = o["collection"]
                paths.append(o["relative_path"])
                rels += adapters.classify_path(o["relative_path"], doc_id=d["doc_id"], sha=d["source_copy"]["sha256"],
                                               subject_node=d["work_identity"]["graph_node_ref"], collection=o["collection"],
                                               inventory_id=o["inventory_id"])
    tax = {t["node_id"]: t for t in adapters.local_subject_nodes(paths, coll)}
    old = {t["node_id"]: t for t in jl(ex / "taxonomy.jsonl")}

    def bring(nid):
        if nid in tax or nid not in old:
            return
        tax[nid] = old[nid]
        for p in old[nid]["parent_ids"]:
            bring(p)
    for r in rels:
        n = r["target"].get("node_id") if r["target"].get("resolved") else None
        if n and n.startswith("PROV:"):
            bring("INSTCODE:" + n.split(":")[1])
            bring(n)
    (ex / "relationships.jsonl").write_bytes(canonical.dumps_jsonl(sorted(rels, key=lambda r: r["relationship_id"])))
    (ex / "taxonomy.jsonl").write_bytes(canonical.dumps_jsonl([tax[k] for k in sorted(tax)]))
    man = json.loads((ex / "GENERATION.json").read_text(encoding="utf-8"))
    for f in man["files"]:
        b = (ex / f["path"]).read_bytes()
        f["sha256"], f["records"] = hashlib.sha256(b).hexdigest(), sum(1 for x in b.split(b"\n") if x)
    old_gen = hashlib.sha256((ex / "GENERATION.json").read_bytes()).hexdigest()
    (ex / "GENERATION.json").write_bytes(json.dumps(man, indent=1, sort_keys=True).encode() + b"\n")
    new_gen = hashlib.sha256((ex / "GENERATION.json").read_bytes()).hexdigest()
    acc = dst / "registers" / "source_accounting.json"
    ab = acc.read_bytes()
    assert ab.count(old_gen.encode()) == 1
    acc.write_bytes(ab.replace(old_gen.encode(), new_gen.encode()))
    return {"relationships": len(rels), "taxonomy_nodes": len(tax),
            "provision_relationships": sum(r["category"] == "associated_with_provision" for r in rels),
            "provision_unresolved_candidates": sum(r["category"] == "associated_with_provision" and not r["target"]["resolved"] for r in rels)}


def run_import(repo: Path, package: Path) -> dict:
    """The signed development import exactly as c16_b01_verify.py (61256c56) builds it."""
    from mimamsa_contract.devbundle import new_dev_keypair, write_bundle
    from mimamsa_contract.restricted import load_register
    from mimamsa_importer import active_generation, configure_site, import_release
    register = load_register(repo / "config/restricted_material.json")
    exchange = {p.name: p.read_bytes() for p in (package / "exchange").iterdir() if p.is_file()}
    accounting = (package / "registers/source_accounting.json").read_bytes()
    manifest = json.loads((repo / "app/contract/examples/release_manifest.example.json").read_text(encoding="utf-8"))
    manifest["release_id"], manifest["release_sequence"] = json.loads(accounting)["release_id"], 1
    manifest["restricted_material"].update(config_sha256=register.config_sha256, restriction_ids_applied=sorted(register.restriction_ids))
    key, pub = new_dev_keypair()
    extra = {f"corpus-v2/{n}": (d, "other") for n, d in exchange.items()}
    extra["registers/source_accounting.json"] = (accounting, "other")
    for p in sorted((package / "derivatives").glob("*.txt")):
        extra[f"text/{p.name}"] = (p.read_bytes(), "text")
    expected = {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]) for a in jl(package / "exchange" / "admissions.jsonl")}
    with tempfile.TemporaryDirectory() as td:
        bundle, site = Path(td) / "bundle", Path(td) / "site"
        write_bundle(bundle, manifest, documents=[], derived=[], extra_files=extra, signing_key=key, public_key_raw=pub)
        configure_site(site, exclusion_channel="none")
        res = import_release(bundle, site, trusted_public_key=pub, mode="development", register=register, exclusions=None)
        copies = []
        if res.activated:
            copies = json.loads((site / "generations" / manifest["release_id"] / "c16/verdicts.json").read_text(encoding="utf-8"))["copies"]
        active = (active_generation(site) or {}).get("release_id")
    observed = {(c.get("doc_id"), c.get("sha256")) for c in copies}
    return {"activated": res.activated, "active_release_id": active, "copies": len(copies),
            "served": sum(bool(c.get("served")) for c in copies),
            "held": sum(str(c.get("decision", "")).startswith("HELD_") for c in copies),
            "rejected": sum(str(c.get("decision", "")).startswith(("REJECTED_", "EXCLUDED_")) for c in copies),
            "exact_copy_coverage": observed == expected and len(copies) == len(expected),
            "copy_identity_set_sha256": hashlib.sha256("".join(f"{d}\0{s}\n" for d, s in sorted(expected)).encode()).hexdigest(),
            "contract_errors": sorted(set(res.contract_errors))}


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
    sys.path[:0] = [str(repo / "app/importer"), str(repo / "app/contract")]
    from mimamsa_contract.c16 import adapters, canonical
    from mimamsa_importer import c16
    before = hashlib.sha256((package / "TRANSFER_SHA256SUMS").read_bytes()).hexdigest()
    ex = package / "exchange"
    out = {"package": {"transfer_inventory_sha256": before,
                       "generation_manifest_sha256": hashlib.sha256((ex / "GENERATION.json").read_bytes()).hexdigest()},
           "causes": causes(adapters, ex)}
    issues = c16.classification_issues(jl(ex / "identities.jsonl"), jl(ex / "relationships.jsonl"), jl(ex / "taxonomy.jsonl"))
    out["codes"] = {"by_code": dict(sorted(Counter(i.code for i in issues).items())),
                    "documents_refused": len({i.where for i in issues if i.code == "C16_CLASSIFICATION_MISMATCH"})}
    out["import_strict"] = run_import(repo, package)
    real = c16.classification_issues
    c16.classification_issues = lambda *_a, **_k: []          # analysis only, this process only
    try:
        out["import_without_classification_check"] = run_import(repo, package)
    finally:
        c16.classification_issues = real
    rp = scratch / "r6-reprojected"
    out["reprojection"] = reproject(adapters, canonical, package, rp)
    out["reprojected_strict"] = run_import(repo, rp)
    assert hashlib.sha256((package / "TRANSFER_SHA256SUMS").read_bytes()).hexdigest() == before
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
