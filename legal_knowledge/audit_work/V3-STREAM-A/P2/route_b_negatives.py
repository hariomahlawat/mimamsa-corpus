"""V3 Stream A P2-5: negative cases against the staged route B generation (contract reference, fail closed).

Each case mutates a copy of the real staged exchange or receipts in memory and records whether the reference
(mimamsa_contract.c16 rules / receipts, and the build-side SG-1 check) refuses it. Nothing on disk is changed.
Run: python -I route_b_negatives.py --repo <REPO> --stage <route B stage dir> --cas <cas dir> --out <json>
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "stage", "cas", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--decorative-images", help="the decorative-image register the generation was built with")
    ap.add_argument("--image-ocr", help="the image-OCR register the generation was built with")
    ap.add_argument("--image-ocr-summary")
    ap.add_argument("--image-ocr-dir")
    a = ap.parse_args()
    repo, stage = Path(a.repo), Path(a.stage)
    sys.path[:0] = [str(repo / "app/contract"), str(repo / "app/kbuild"), str(Path(__file__).resolve().parent)]
    from build_route_b import load_decorative, load_image_ocr, site_occurrences
    decorative, _ = load_decorative(a.decorative_images)
    ocr = load_image_ocr(a.image_ocr, a.image_ocr_summary, a.image_ocr_dir)[0] if a.image_ocr else None
    from mimamsa_contract.c16 import canonical, receipts, rules
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_kbuild.release import eligible_c16_keys, legacy_issues

    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register = register_from_bytes(reg_bytes)
    reg_sha = hashlib.sha256(reg_bytes).hexdigest()
    ex = stage / "exchange"
    files = {p.name: p.read_bytes() for p in ex.iterdir()}
    load = lambda name: [json.loads(x) for x in files[name].decode("utf-8").split("\n") if x]  # noqa: E731
    idents, adms = load("identities.jsonl"), load("admissions.jsonl")
    arts = {p.relative_to(stage).as_posix(): p.read_bytes() for p in (stage / "registers/receipts").iterdir()}
    elig = [x for x in adms if x["application_eligible"]]
    target = elig[0]
    tkey = (target["subject"]["doc_id"], target["subject"]["source_copy_sha256"])
    ident = next(i for i in idents if (i["doc_id"], i["source_copy"]["sha256"]) == tkey)
    cas = Path(a.cas)
    deriv = (stage / f"derivatives/{tkey[1][:2]}/{tkey[1]}.txt").read_bytes()

    def facts_for(idl, n_issues=0):
        f = {}
        for i in idl:
            h = i["source_copy"]["sha256"]
            d = (stage / f"derivatives/{h[:2]}/{h}.txt")
            orig = (cas / h[:2] / h).read_bytes()
            for k, v in receipts.recompute_site_facts(original=orig, derivative=d.read_bytes() if d.is_file() else None,
                                                      register_matches=0, identity_issues=0, exchange_issues=n_issues,
                                                      occurrences=site_occurrences(orig, decorative, ocr)).items():
                f[(h, k)] = v
        return f

    def resolve(admissions, identities, artefacts, facts, register_sha=reg_sha):
        iss, _ = receipts.resolve_receipts(admissions=admissions, identities=identities, anchors=[], relationships=[],
                                          artefacts=artefacts, exchange_contract="mimamsa-corpus-contract/2.1",
                                          manifest_register_sha256=reg_sha, site_register_sha256=register_sha,
                                          site_facts=facts, inventory_paths=set(artefacts))
        return sorted({i.code for i in iss})

    def exchange_with(new_adms=None, new_idents=None):
        f = dict(files)
        if new_adms is not None:
            f["admissions.jsonl"] = canonical.dumps_jsonl(new_adms)
        if new_idents is not None:
            f["identities.jsonl"] = canonical.dumps_jsonl(new_idents)
        m = json.loads(f["GENERATION.json"])
        for e in m["files"]:
            e["sha256"] = hashlib.sha256(f[e["path"]]).hexdigest()
            e["records"] = sum(1 for x in f[e["path"]].split(b"\n") if x)
        f["GENERATION.json"] = (json.dumps(m, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        return sorted({i.code for i in rules.exchange_issues(f, mode="strict", register=register)})

    only_t = [target]
    facts_t = facts_for([ident])
    cases = []

    def case(name, refused_codes, expect_refused=True):
        cases.append({"case": name, "refused": bool(refused_codes), "codes": refused_codes,
                      "as_expected": bool(refused_codes) == expect_refused})

    case("baseline: real eligible admission resolves", resolve(only_t, [ident], arts, facts_t), expect_refused=False)
    case("baseline: staged exchange strict-valid", exchange_with(), expect_refused=False)
    # 1 missing receipt artefact
    g06 = next(g for g in target["gates"] if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED")["receipt"]["receipt_sha256"]
    case("receipt artefact missing (G06)", resolve(only_t, [ident], {k: v for k, v in arts.items() if g06 not in k}, facts_t))
    # 2 receipt altered after binding
    p = f"registers/receipts/{g06}.json"
    case("receipt artefact altered", resolve(only_t, [ident], {**arts, p: arts[p].replace(b'"PASS"', b'"PASS" ', 1)}, facts_t))
    # 3 site recomputation differs (derivative bytes changed at the site)
    bad_f = dict(facts_t)
    bad_f[(tkey[1], "DERIVATIVE_VERIFICATION")] = {"unit_text_sha256": ["0" * 64]}
    case("site derivative recomputation differs", resolve(only_t, [ident], arts, bad_f))
    # 4 site supplies no recomputed fact
    case("site fact missing (hash)", resolve(only_t, [ident], arts, {k: v for k, v in facts_t.items() if k[1] != "HASH_REDOWNLOAD"}))
    # 5 register revision differs at the site
    case("site register revision differs", resolve(only_t, [ident], arts, facts_t, register_sha="f" * 64))
    # 6 eligible with relevance NOT_RUN (automated signal only)
    m6 = copy.deepcopy(target)
    for g in m6["gates"]:
        if g["gate_id"] == "G08_RELEVANCE_ASSESSED":
            g.update(result="NOT_RUN", evidence_ref=None)
            g.pop("receipt", None)
    m6["admission_id"] = canonical.admission_id(m6)
    case("eligible admission with G08 NOT_RUN", exchange_with([m6 if x is target else x for x in adms]))
    # 7 eligible but identity restricted / not assessed
    i7 = copy.deepcopy(ident)
    i7["restriction"] = {"access_marking": None, "eligibility": "NOT_ASSESSED", "restriction_id": None}
    case("eligible admission, identity eligibility NOT_ASSESSED", exchange_with(new_idents=[i7 if x is ident else x for x in idents]))
    # 8 eligible copy with an un-read embedded image
    i8 = copy.deepcopy(ident)
    i8["embedded_images"] = [{"image_sequence_id": f"IMG:{tkey[1]}:1", "sequence": 1, "image_sha256": "a" * 64,
                              "location": {"kind": "PDF_PAGE_XOBJECT", "container_part": None, "pdf_page": 1, "body_order": 1,
                                           "occurrence_ref": None, "relationship_id": None},
                              "mime_type": "image/png", "ocr_state": "NOT_RUN", "ocr_derivative_sha256": None}]
    i8["text_derivatives"][0]["coverage"]["images_total"] = 1
    case("eligible admission with an unread embedded image", exchange_with(new_idents=[i8 if x is ident else x for x in idents]))
    # 9 a held admission's copy relabelled as a servable v1 record (SG-1, build side)
    # a copy that is held in its latest state (a revision-1 hold superseded by an eligible revision 2 is not held)
    ekeys = set(eligible_c16_keys(adms))
    held = next(x for x in adms if not x["application_eligible"]
                and (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]) not in ekeys)
    hk = (held["subject"]["doc_id"], held["subject"]["source_copy_sha256"])
    pin = ("hariomahlawat/mimamsa-corpus", "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9")
    v1doc = {"doc_id": hk[0], "source_copy": {"sha256": hk[1]}, "provenance": {"hf": {"repo": pin[0], "revision": pin[1]}},
             "status_axes": {"publication": {"value": "PUBLISHED"}}, "restriction": {"eligibility": "ELIGIBLE_ALL_USERS"}}
    case("v7 relabel of a held copy (SG-1)", sorted({x["code"] for x in legacy_issues([v1doc], idents, adms, {pin}, {hk[1]})}))
    v1ok = dict(v1doc, doc_id=tkey[0], source_copy={"sha256": tkey[1]})
    case("v1 record of an eligible copy is established (SG-1)",
         sorted({x["code"] for x in legacy_issues([v1ok], idents, adms, {pin}, {tkey[1]})}), expect_refused=False)
    # 10 admission for another doc_id with the same bytes
    v1other = dict(v1ok, doc_id=tkey[0] + "-x")
    case("eligible bytes under another doc_id (SG-1)", sorted({x["code"] for x in legacy_issues([v1other], idents, adms, {pin}, {tkey[1]})}))
    # 11 P2-3 review path: a copy rejected as non-relevant relabelled eligible (G08 still FAIL)
    rej = next((x for x in adms if x["decision"] == "REJECTED_NON_RELEVANT"), None)
    if rej is not None:
        m11 = copy.deepcopy(rej)
        m11.update(application_eligible=True, decision="ADMITTED_AS_PRIMARY", service_scope=target["service_scope"])
        m11["admission_id"] = canonical.admission_id(m11)
        case("rejected-as-non-relevant copy relabelled eligible", exchange_with([m11 if x is rej else x for x in adms]))
    # 12 P2-3 review path: a relevance-unresolved (borderline) copy given an eligible revision without receipts
    hr = next((x for x in adms if x["decision"] == "HELD_RELEVANCE_UNRESOLVED"
               and not any(y.get("supersedes_admission_id") == x["admission_id"] for y in adms)), None)
    if hr is not None:
        m12 = copy.deepcopy(hr)
        for g in m12["gates"]:
            if g["gate_id"] == "G08_RELEVANCE_ASSESSED":
                g.update(result="PASS")
        m12.update(revision=hr["revision"] + 1, supersedes_admission_id=hr["admission_id"], application_eligible=True,
                   decision="ADMITTED_AS_PRIMARY", service_scope=target["service_scope"],
                   decided_by={"kind": "PRODUCER_OPERATOR", "id": "unrecorded"})
        m12["admission_id"] = canonical.admission_id(m12)
        hk12 = (hr["subject"]["doc_id"], hr["subject"]["source_copy_sha256"])
        i12 = [dict(i, restriction=ident["restriction"]) if (i["doc_id"], i["source_copy"]["sha256"]) == hk12 else i for i in idents]
        case("borderline copy given an eligible revision without receipts", exchange_with(adms + [m12], i12))
    # 13-15 decorative images: only images the pinned register names may be NOT_REQUIRED_DECORATIVE, each with a basis
    dt = next((x for x in elig if any(g["gate_id"] == "G07_EMBEDDED_IMAGES_ACCOUNTED" and g["result"] == "PASS" for g in x["gates"])), None)
    if dt is not None:
        dk = (dt["subject"]["doc_id"], dt["subject"]["source_copy_sha256"])
        di = next(i for i in idents if (i["doc_id"], i["source_copy"]["sha256"]) == dk)
        case("baseline: eligible copy whose only images are register-decorative resolves",
             resolve([dt], [di], arts, facts_for([di])), expect_refused=False)
        i13 = copy.deepcopy(di)
        i13["embedded_images"][0].pop("decorative_basis", None)
        case("decorative image without a basis", exchange_with(new_idents=[i13 if x is di else x for x in idents]))
        dropped = di["embedded_images"][0]["image_sha256"]
        saved = dict(decorative)
        decorative.pop(dropped)
        f14 = facts_for([di])
        decorative.clear()
        decorative.update(saved)
        case("site register does not name the image as decorative (G07 recomputation differs)", resolve([dt], [di], arts, f14))
        i15 = copy.deepcopy(di)
        i15["embedded_images"][0].update(ocr_state="NOT_RUN")
        i15["embedded_images"][0].pop("decorative_basis", None)
        case("eligible copy with an image relabelled NOT_RUN (receipt no longer matches the inventory)",
             resolve([dt], [i15], arts, facts_for([di])))
    out = {"record_kind": "v3_streamA_route_b_negatives", "target_admission": target["admission_id"],
           "eligible_keys": len(eligible_c16_keys(adms)), "cases": cases,
           "all_as_expected": all(c["as_expected"] for c in cases)}
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for c in cases:
        print(("OK  " if c["as_expected"] else "FAIL"), c["case"], c["codes"])
    return 0 if out["all_as_expected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
