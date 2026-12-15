"""WP-2: strict validation of a staged producer generation and a consumer/site simulation for a copy population.

Validation (unchanged contract calls, as build_route_b.py and P2/validate_reconstructed_generation.py make them):
rules.exchange_issues(mode="strict"), rules.record_issues, receipts.recompute_site_facts, receipts.resolve_receipts.
The only difference from validate_reconstructed_generation.py is WHERE the G06 derivative is read: by the B01 section 1
layout (<dir>/<sha[:2]>/<sha>.txt, the sha256 being the one the G06 receipt names); a generation that stores it under
another name fails here exactly as it fails at the site.

Consumer/site simulation (what a release built from this generation lets the site verify):
  S1  mimamsa_kbuild.release.c16_derivative_needs + the S1 rule "fetch <dir>/**/<sha>.txt, sha256 = the file name";
  S4  the fetched texts ship as text/<sha>.txt (kind text), so the importer's text index holds exactly them;
  site mimamsa_importer.c16.byte_issues and site_facts (the importer's own recomputation), then
       receipts.resolve_receipts; per copy of the population: SITE_VERIFIED gates and item issue codes.
No v1 text is added: a copy counts as verifiable only through the generation's own derivative files.

    python -I wp2_validate_generation.py --repo <git export of the repo> --stage <generation dir> --cas <dir> [--cas ...]
        --decorative-images <file> --image-ocr <file> --image-ocr-summary <file> --population WP2_INVENTORY.jsonl
        --ledger <auth_ledger_version> --out <json>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRS = ("derivatives", "image_ocr", "page_ocr")
C21 = "mimamsa-corpus-contract/2.1"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "stage", "decorative-images", "image-ocr", "image-ocr-summary", "population", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--cas", action="append", required=True)
    ap.add_argument("--ledger", type=int, required=True)
    a = ap.parse_args(argv)
    repo, stage = Path(a.repo), Path(a.stage)
    sys.path[:0] = [str(repo / "app/contract"), str(repo / "app/kbuild"), str(repo / "app/importer"),
                    str(repo / "legal_knowledge/audit_work/V3-STREAM-A/P2")]
    from build_route_b import load_decorative, load_image_ocr, site_occurrences
    from mimamsa_contract.c16 import receipts, rules
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_importer import c16 as site
    from mimamsa_kbuild.release import c16_derivative_needs

    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register, reg_sha = register_from_bytes(reg_bytes), sha(reg_bytes)
    decorative, _ = load_decorative(a.decorative_images)
    ocr = load_image_ocr(a.image_ocr, a.image_ocr_summary, str(stage / "image_ocr"))[0]
    files = {p.name: p.read_bytes() for p in (stage / "exchange").iterdir()}
    load = lambda n: [json.loads(x) for x in files[n].decode("utf-8").split("\n") if x]  # noqa: E731
    identities, admissions = load("identities.jsonl"), load("admissions.jsonl")
    gen = json.loads(files["GENERATION.json"])
    artefacts = {p.relative_to(stage).as_posix(): p.read_bytes() for p in (stage / "registers/receipts").iterdir()}
    cas = [Path(c) for c in a.cas]

    def original(h):
        for c in cas:
            p = c / h[:2] / h
            if p.is_file():
                b = p.read_bytes()
                if sha(b) == h:
                    return b
        return None

    # derivative files by name; B01 section 1: the name is the content's sha256
    by_name, misnamed = {}, collections.Counter()
    for d in DIRS:
        for p in sorted((stage / d).rglob("*.txt")):
            b = p.read_bytes()
            if sha(b) == p.stem:
                by_name.setdefault(p.stem, b)
            else:
                misnamed[d] += 1
    sup = {x.get("supersedes_admission_id") for x in admissions}
    eff = {(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]): x for x in admissions if x["admission_id"] not in sup}

    def g06_sha(key):
        x = eff.get(key)
        g = next((g for g in (x or {}).get("gates", []) if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED"), None)
        return ((g or {}).get("receipt") or {}).get("derivative_sha256")

    # ---- strict validation (reference recomputation, derivative read by hash)
    issues = rules.exchange_issues(files, mode="strict", register=register)
    facts, id_issue_total, orig_missing = {}, 0, []
    for ident in identities:
        h = ident["source_copy"]["sha256"]
        orig = original(h)
        if orig is None:
            orig_missing.append(h)
            continue
        ds = g06_sha((ident["doc_id"], h))
        n_id = len(rules.record_issues(ident, register=register))
        id_issue_total += n_id
        for k, v in receipts.recompute_site_facts(original=orig, derivative=by_name.get(ds) if ds else None,
                                                  register_matches=0, identity_issues=n_id, exchange_issues=len(issues),
                                                  occurrences=site_occurrences(orig, decorative, ocr)).items():
            facts[(h, k)] = v
    r_issues, verification = receipts.resolve_receipts(
        admissions=admissions, identities=identities, anchors=[], relationships=[], artefacts=artefacts,
        exchange_contract=C21, manifest_register_sha256=reg_sha, site_register_sha256=reg_sha,
        site_facts=facts, inventory_paths=set(artefacts))
    strict = {"exchange_issues": [str(i) for i in issues][:20], "identity_record_issues": id_issue_total,
              "receipt_issues": len(r_issues), "receipt_issue_codes": dict(collections.Counter(i.code for i in r_issues)),
              "receipt_issue_examples": [str(i) for i in r_issues][:10], "originals_missing": len(orig_missing),
              "receipt_verification": dict(collections.Counter(v for d in verification.values() for v in d.values()))}
    strict["strict_valid"] = not issues and not r_issues and not id_issue_total and not orig_missing

    # ---- consumer / site simulation
    need = c16_derivative_needs(identities, admissions)
    shipped = {s: by_name[s] for s in need if s in by_name}          # S1 fetch by name, S4 text/<sha>.txt
    pop = [json.loads(x) for x in Path(a.population).read_text(encoding="utf-8").splitlines() if x.strip()]
    pop_keys = {(r["doc_id"], r["source_copy_sha256"]) for r in pop}
    ids_by_key = {(i["doc_id"], i["source_copy"]["sha256"]): i for i in identities}
    site_facts, per = {}, {}
    for key in sorted(pop_keys):
        ident = ids_by_key.get(key)
        x = eff.get(key)
        if ident is None or x is None:
            per[key] = {"in_generation": False}
            continue
        orig = original(key[1])
        ds = g06_sha(key)
        mine = [m for m in admissions if (m["subject"]["doc_id"], m["subject"]["source_copy_sha256"]) == key]
        site_facts.update(site.site_facts(ident, original=orig, derivative=shipped.get(ds) if ds else None, derivatives=shipped,
                                          register=register, exclusion_register=None, ledger=a.ledger, anchors=[],
                                          relationships=[], admissions=mine, exchange_issue_count=0))
        per[key] = {"in_generation": True, "eligible": x["application_eligible"] is True, "admission_id": x["admission_id"],
                    "g06_derivative_shipped": ds in shipped, "byte_issues": site.byte_issues(ident, orig, shipped)}
    s_issues, s_ver = receipts.resolve_receipts(
        admissions=[eff[k] for k in sorted(pop_keys) if k in eff], identities=[ids_by_key[k] for k in sorted(pop_keys) if k in ids_by_key],
        anchors=[], relationships=[], artefacts=artefacts, exchange_contract=C21, manifest_register_sha256=reg_sha,
        site_register_sha256=reg_sha, site_facts=site_facts, inventory_paths=set(artefacts))
    by_adm = collections.defaultdict(list)
    for i in s_issues:
        by_adm[i.where.split(":")[0]].append(f"{i.code}@{i.where.split(':', 1)[1] if ':' in i.where else ''}")
    outcome = collections.Counter()
    rows = []
    for key, r in sorted(per.items()):
        if not r.get("in_generation"):
            outcome["NOT_IN_GENERATION"] += 1
            continue
        codes = sorted(by_adm.get(r["admission_id"], []))
        g06 = s_ver.get(r["admission_id"], {}).get("G06_TEXT_DERIVATIVE_VERIFIED")
        verdict = ("SITE_VERIFIABLE" if not codes and not r["byte_issues"] else
                   "REFUSED_G07_IMAGE_ACCOUNTING_ONLY" if codes and all(c.startswith("C16_RECEIPT_UNVERIFIABLE@") and
                                                                        c.endswith("G07_EMBEDDED_IMAGES_ACCOUNTED") for c in codes)
                   and not r["byte_issues"] else "REFUSED")
        outcome[verdict] += 1
        outcome["G06_SITE_VERIFIED" if g06 == "SITE_VERIFIED" else "G06_NOT_VERIFIED"] += 1
        rows.append({"doc_id": key[0], "source_copy_sha256": key[1], "verdict": verdict, "g06": g06,
                     "g06_derivative_shipped": r["g06_derivative_shipped"], "receipt_issue_codes": codes, "byte_issues": r["byte_issues"]})
    out = {"record_kind": "v3_streamA_wp2_generation_validation", "corpus_generation_id": gen["corpus_generation_id"],
           "generation_manifest_sha256": sha(files["GENERATION.json"]),
           "validator": "mimamsa_contract.c16 rules.exchange_issues(mode=strict), rules.record_issues, "
                        "receipts.recompute_site_facts, receipts.resolve_receipts (unchanged); site: mimamsa_importer.c16 "
                        "byte_issues, site_facts (unchanged); build S1: mimamsa_kbuild.release.c16_derivative_needs",
           "identities": len(identities), "admissions": len(admissions),
           "eligible": sum(1 for x in eff.values() if x["application_eligible"] is True),
           "receipt_artefacts": len(artefacts), "derivative_files_named_by_own_sha256": len(by_name),
           "derivative_files_not_named_by_own_sha256": dict(misnamed), "strict": strict,
           "consumer": {"derivatives_needed": len(need), "derivatives_found_by_name": len(shipped),
                        "derivatives_missing": len(need) - len(shipped)},
           "population": {"copies": len(pop_keys), "outcome": dict(sorted(outcome.items())), "copies_detail": rows}}
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("corpus_generation_id", "eligible", "derivative_files_named_by_own_sha256",
                                          "derivative_files_not_named_by_own_sha256", "consumer")}, indent=1))
    print(json.dumps({k: v for k, v in strict.items() if k != "receipt_issue_examples"}, indent=1))
    print(json.dumps(out["population"]["outcome"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
