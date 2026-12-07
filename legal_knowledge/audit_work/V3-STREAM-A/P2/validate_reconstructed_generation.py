"""Run the unchanged contract 2.1 strict validation on a producer generation reconstructed from its HF transport.

The calls are exactly those build_route_b.py makes on the generation it produces (strict exchange rules, identity
record rules, reference site recomputation for every identity, receipt resolution over every admission), but every
exchange file, receipt artefact, derivative and image-OCR text is read from the reconstructed stage directory; only
the originals come from the content-addressed cache of verified downloads (`--cas`), each re-hashed here.
Nothing in mimamsa_contract is changed or wrapped.

    python -I validate_reconstructed_generation.py --repo <REPO> --stage <reconstructed stage> --cas <dir>
        --decorative-images DECORATIVE_IMAGES.json --image-ocr IMAGE_OCR_REGISTER.jsonl
        --image-ocr-summary IMAGE_OCR_SUMMARY.json --report ROUTE_B_REPORT.json --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "stage", "cas", "decorative-images", "image-ocr", "image-ocr-summary", "report", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    repo, stage, cas = Path(a.repo), Path(a.stage), Path(a.cas)
    sys.path[:0] = [str(repo / "app/contract"), str(repo / "app/kbuild"), str(HERE)]
    from build_route_b import load_decorative, load_image_ocr, site_occurrences
    from mimamsa_contract.c16 import receipts, rules
    from mimamsa_contract.restricted import register_from_bytes

    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register, reg_sha = register_from_bytes(reg_bytes), sha(reg_bytes)
    decorative, _ = load_decorative(a.decorative_images)
    ocr = load_image_ocr(a.image_ocr, a.image_ocr_summary, str(stage / "image_ocr"))[0]
    files = {p.name: p.read_bytes() for p in (stage / "exchange").iterdir()}
    load = lambda n: [json.loads(x) for x in files[n].decode("utf-8").split("\n") if x]  # noqa: E731
    identities, admissions = load("identities.jsonl"), load("admissions.jsonl")
    artefacts = {p.relative_to(stage).as_posix(): p.read_bytes() for p in (stage / "registers/receipts").iterdir()}
    issues = rules.exchange_issues(files, mode="strict", register=register)
    facts, id_issue_total, orig_bad = {}, 0, []
    for ident in identities:
        h = ident["source_copy"]["sha256"]
        orig = (cas / h[:2] / h).read_bytes()
        if sha(orig) != h:
            orig_bad.append(h)
        d = stage / f"derivatives/{h[:2]}/{h}.txt"
        n_id = len(rules.record_issues(ident, register=register))
        id_issue_total += n_id
        for k, v in receipts.recompute_site_facts(original=orig, derivative=d.read_bytes() if d.is_file() else None,
                                                  register_matches=0, identity_issues=n_id,
                                                  exchange_issues=len(issues),
                                                  occurrences=site_occurrences(orig, decorative, ocr)).items():
            facts[(h, k)] = v
    r_issues, _verification = receipts.resolve_receipts(
        admissions=admissions, identities=identities, anchors=[], relationships=[], artefacts=artefacts,
        exchange_contract="mimamsa-corpus-contract/2.1", manifest_register_sha256=reg_sha, site_register_sha256=reg_sha,
        site_facts=facts, inventory_paths=set(artefacts))
    report = json.loads(Path(a.report).read_text(encoding="utf-8"))
    gen = json.loads(files["GENERATION.json"])
    elig = sum(1 for x in admissions if x["application_eligible"])
    out = {"record_kind": "v3_streamA_reconstructed_generation_validation",
           "corpus_generation_id": gen["corpus_generation_id"],
           "generation_manifest_sha256": sha(files["GENERATION.json"]),
           "validator": "mimamsa_contract.c16 rules.exchange_issues(mode=strict), rules.record_issues, "
                        "receipts.recompute_site_facts, receipts.resolve_receipts (unchanged)",
           "identities": len(identities), "admissions": len(admissions), "eligible": elig,
           "receipt_artefacts": len(artefacts), "exchange_issues": [str(i) for i in issues][:20],
           "identity_record_issues": id_issue_total, "receipt_issues": [str(i) for i in r_issues][:20],
           "originals_rehashed": len(identities), "originals_hash_mismatch": len(orig_bad),
           "matches_producer_report": {"generation_id": gen["corpus_generation_id"] == report["corpus_generation_id"],
                                       "eligible": elig == report["eligible"],
                                       "receipt_artefacts": len(artefacts) == report["receipt_artefacts"]}}
    out["strict_valid"] = (not issues and not r_issues and not id_issue_total and not orig_bad
                           and all(out["matches_producer_report"].values()))
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0 if out["strict_valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
