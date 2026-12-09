"""V3 Stream A D-3: read-only reconciliation against the corrected MKR-2 build (B-20261208-mkr2c-78d21136).

1. Served derivative. For every eligible C16 copy of the shipped producer generation (CG-...-95dfc4c6): the text the
   release actually serves for the document (text/<doc_id>.txt of the signed bundle), which declared derivative it is,
   which derivative the G06 receipt names, and whether G06 rule 2.0 (d3_successor_checks.served_derivative) selects
   the served one. Output SERVED_DERIVATIVES.jsonl and the counts.
2. Image-OCR refusals. Every copy the site verdicts mark C16_IMAGE_OCR_DERIVATIVE_MISSING: its admission state, whether
   each DONE image-OCR derivative is in the producer generation's image_ocr/ folder on HF (tree listing at the pinned
   revision, blob id recomputed from the local byte-identical stage), whether the identity names it with the right
   hash (equal to the pinned image-OCR register row for that occurrence and image bytes), whether the build's S1 fetched it (S1 INVENTORY, which follows release.c16_derivative_needs), and a cause
   class and disposition. Output IMAGE_OCR_RECONCILIATION.jsonl.

Nothing is written outside --out-dir; the build tree, caches and stage are only read.

    python -I d3_reconcile.py --build <BUILD dir> --tree <HF tree listing json at 78d21136> --stage <95dfc4c6 stage>
        [--d3-stage <D-3 successor stage>] --out-dir <dir>
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "P2")]
from d3_successor_checks import served_derivative  # noqa: E402

GEN = "CG-20261207-streama-c14-95dfc4c6"
GDIR = f"legal_knowledge/producer_generations/{GEN}/"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def blob_id(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("build", "tree", "stage", "out-dir"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--d3-stage")
    ap.add_argument("--image-ocr-register", required=True, help="P2/IMAGE_OCR_REGISTER.jsonl (committed bytes)")
    a = ap.parse_args(argv)
    build, stage, out = Path(a.build), Path(a.stage), Path(a.out_dir)
    B = build / "S8/bundle"
    ids = {(i["doc_id"], i["source_copy"]["sha256"]): i for i in jl(B / "corpus-v2/identities.jsonl")}
    adms = jl(B / "corpus-v2/admissions.jsonl")
    if json.loads((B / "corpus-v2/GENERATION.json").read_bytes())["corpus_generation_id"] != GEN:
        raise SystemExit("the bundle does not ship the expected producer generation")
    sup = {x["supersedes_admission_id"] for x in adms}
    eff = {(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]): x for x in adms if x["admission_id"] not in sup}
    docs = {d["doc_id"]: d for d in jl(B / "data/documents.jsonl")}

    # ---- 1. served derivative
    rows, tally = [], collections.Counter()
    for k, i in sorted(ids.items()):
        x = eff[k]
        if not x["application_eligible"]:
            continue
        g06 = next(g for g in x["gates"] if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED")["receipt"]["derivative_sha256"]
        tp = B / "text" / f"{k[0]}.txt"
        served = sha(tp.read_bytes()) if tp.is_file() else None
        ders = {d["derivative_text_sha256"]: d for d in i["text_derivatives"]}
        pipe = lambda s: f"{ders[s]['pipeline_name']}/{ders[s]['pipeline_version']}" if s in ders else None  # noqa: E731
        rule = served_derivative(i)["derivative_text_sha256"]
        d = docs.get(k[0])
        r = {"doc_id": k[0], "sha256": k[1], "served_text_sha256": served, "served_pipeline": pipe(served),
             "text_method": d and d.get("text_method"), "document_copy_matches": bool(d and d["source_copy"]["sha256"] == k[1]),
             "g06_receipt_derivative_sha256": g06, "g06_pipeline": pipe(g06), "g06_binds_served": served == g06,
             "rule2_selected_sha256": rule, "rule2_selects_served": rule == served, "changes_under_rule2": rule != g06}
        rows.append(r)
        tally[(r["served_pipeline"], r["g06_pipeline"], r["text_method"])] += 1
    served_summary = {
        "eligible_copies": len(rows),
        "by_served_pipeline_g06_pipeline_text_method": [{"served": s, "g06": g, "text_method": t, "copies": n}
                                                         for (s, g, t), n in sorted(tally.items(), key=str)],
        "g06_binds_served_today": sum(r["g06_binds_served"] for r in rows),
        "copies_changing_under_rule2": sum(r["changes_under_rule2"] for r in rows),
        "rule2_selects_served": sum(r["rule2_selects_served"] for r in rows),
        "document_record_copy_mismatch": sum(not r["document_copy_matches"] for r in rows)}

    # ---- 2. image-OCR refusals
    V = json.loads(Path(glob.glob(str(build / "S5/site/generations/*/c16/verdicts.json"))[0]).read_text(encoding="utf-8"))
    tree = json.loads(Path(a.tree).read_text(encoding="utf-8"))
    hf_img = {}
    for p, e in tree.items():
        if p.startswith(GDIR + "image_ocr/"):
            o = p.rsplit("/", 1)[1][:-4]
            f = stage / "image_ocr" / o[:2] / f"{o}.txt"
            b = f.read_bytes() if f.is_file() else None
            hf_img[o] = b is not None and sha(b) == o and blob_id(b) == e["blob_id"] and len(b) == e["size"]
    d3_img = set()
    if a.d3_stage:
        d3_img = {p.stem for p in (Path(a.d3_stage) / "image_ocr").rglob("*.txt") if sha(p.read_bytes()) == p.stem}
    inv = json.loads((build / "S1/INVENTORY.json").read_text(encoding="utf-8"))
    fetched = {d["sha256"] for g in inv["producer_generations"] if g["corpus_generation_id"] == GEN for d in g["derivatives"]}
    shipped = {p.name[:-4] for p in (B / "text").iterdir() if len(p.name) == 68}
    regrow = {(r["copy_sha256"], r["image_sequence"]): r for r in jl(Path(a.image_ocr_register))}
    img_rows, all_done = [], collections.Counter()
    for c in sorted(V["copies"], key=lambda c: (c["doc_id"], c["sha256"])):
        k = (c["doc_id"], c["sha256"])
        i, x = ids[k], eff[k]
        done = [im for im in i["embedded_images"] or [] if im["ocr_state"] == "DONE"]
        flagged = "C16_IMAGE_OCR_DERIVATIVE_MISSING" in c["codes"]
        if done:
            all_done[("eligible" if x["application_eligible"] else "not_eligible", "flagged" if flagged else "not_flagged")] += 1
        if not flagged:
            continue
        oc = sorted({im["ocr_derivative_sha256"] for im in done})
        missing = [o for o in oc if o not in shipped]
        g07 = next(g for g in x["gates"] if g["gate_id"] == "G07_EMBEDDED_IMAGES_ACCOUNTED")
        named_ok = all(isinstance(im["ocr_derivative_sha256"], str) and (regrow.get((k[1], im["sequence"])) or {}).get(
            "ocr_derivative_sha256") == im["ocr_derivative_sha256"] and regrow[(k[1], im["sequence"])]["image_sha256"]
            == im["image_sha256"] for im in done)
        in_hf = all(hf_img.get(o) for o in oc)
        cause = ("BUILD_SCOPE_INELIGIBLE_COPY_NOT_SHIPPED" if not x["application_eligible"] and in_hf and named_ok
                 and all(o not in fetched for o in missing) else "UNEXPLAINED")
        img_rows.append({
            "doc_id": k[0], "sha256": k[1], "effective_decision": x["decision"], "effective_revision": x["revision"],
            "application_eligible": x["application_eligible"], "g07_result": g07["result"],
            "site_codes": c["codes"], "site_outcome": c["outcome"], "served": c["served"],
            "done_images": len(done), "ocr_derivatives": len(oc),
            "ocr_derivatives_in_hf_image_ocr": sum(1 for o in oc if hf_img.get(o)),
            "identity_names_ocr_derivative": named_ok,
            "receipt_names_ocr_derivative": "no G07 receipt: an ineligible effective admission carries no receipts",
            "ocr_derivatives_fetched_by_S1": sum(1 for o in oc if o in fetched),
            "ocr_derivatives_missing_from_bundle": len(missing),
            "ocr_derivatives_in_d3_successor": (sum(1 for o in oc if o in d3_img) if a.d3_stage else None),
            "cause": cause,
            "disposition": ("NO_PRODUCER_DEFECT: not served on its admission alone; the derivative is in the generation "
                            "and named correctly; S1 ships derivatives for eligible copies only, while the importer runs "
                            "the image-OCR byte check on every copy (importer change request IR-2)"
                            if cause != "UNEXPLAINED" else "INVESTIGATE")})
    img_summary = {
        "flagged_copies": len(img_rows),
        "by_cause": dict(collections.Counter(r["cause"] for r in img_rows)),
        "by_effective_decision": dict(sorted(collections.Counter(r["effective_decision"] for r in img_rows).items())),
        "by_decision_and_g07": dict(sorted(collections.Counter(f"{r['effective_decision']} / G07 {r['g07_result']}"
                                                               for r in img_rows).items())),
        "eligible_flagged": sum(r["application_eligible"] for r in img_rows),
        "all_ocr_derivatives_in_hf": all(r["ocr_derivatives_in_hf_image_ocr"] == r["ocr_derivatives"] for r in img_rows),
        "all_named_by_identity": all(r["identity_names_ocr_derivative"] for r in img_rows),
        "fetched_only_where_shared_with_an_eligible_copy": all(
            r["ocr_derivatives_fetched_by_S1"] + r["ocr_derivatives_missing_from_bundle"] == r["ocr_derivatives"] for r in img_rows),
        "copies_with_done_images": {f"{a_}/{b_}": n for (a_, b_), n in sorted(all_done.items())},
        "hf_image_ocr_files_checked": len(hf_img), "hf_image_ocr_files_blob_verified": sum(hf_img.values())}
    out.mkdir(parents=True, exist_ok=True)
    w = lambda name, rs: (out / name).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rs),  # noqa: E731
                                                  encoding="utf-8", newline="\n")
    w("SERVED_DERIVATIVES.jsonl", rows)
    w("IMAGE_OCR_RECONCILIATION.jsonl", img_rows)
    summary = {"record_kind": "v3_streamA_d3_reconciliation", "build_id": build.name, "producer_generation": GEN,
               "served": served_summary, "image_ocr": img_summary}
    (out / "RECONCILIATION_SUMMARY.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n",
                                                     encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))
    return 0 if img_summary["by_cause"].get("UNEXPLAINED", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
