"""WP-1 verification against a built bundle (read only; nothing in the bundle is written).

1. For every eligible effective admission whose G07 gate PASSes with an IMAGE_ACCOUNTING receipt, the site fact is
   computed with the importer's own code (c16._pdf_occurrences, i.e. mimamsa_importer.pdf_images; no PyMuPDF) from
   the bundled original and compared with the receipt exactly as receipts.resolve_receipts does
   (receipts._site_mismatch). Result per copy: SITE_VERIFIED, MISMATCH (with the differing fields) or UNVERIFIABLE
   (no fact, with the reason).
2. Negative cases on real copies, in memory: claims edited (tampered, dropped, reordered, extra, absent images,
   OCR derivative not bundled, malformed sequence id) and bytes edited (truncation, a flipped byte in a JPEG and in
   a Flate/CCITT stream, a corrupted startxref, a removed header). Each must fail closed (MISMATCH or no fact).
3. Eligible PDF copies whose identity lists no images: the site's enumeration is run to size the residual risk that
   an identity omits images (their G07 is NOT_APPLICABLE, so no receipt checks them).

    python -I wp1_verify_bundle.py --repo <REPO> --bundle <BUILD>/S8/bundle --out <SCRATCH>/wp1_results.json
"""
from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
import re
import sys
import time
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    repo, bundle = Path(a.repo), Path(a.bundle)
    sys.path[:0] = [str(repo / "app/importer"), str(repo / "app/contract")]
    from mimamsa_contract.c16 import receipts
    from mimamsa_importer import c16, pdf_images

    man = json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))
    orig = {f["sha256"]: f["path"] for f in man["files"] if f.get("kind") == "original"}
    text_shas = {f["sha256"] for f in man["files"] if f.get("kind") == "text"}
    ids = {}
    for line in open(bundle / "corpus-v2/identities.jsonl", encoding="utf-8"):
        i = json.loads(line)
        ids[(i["doc_id"], i["source_copy"]["sha256"])] = i
    adms = [json.loads(x) for x in open(bundle / "corpus-v2/admissions.jsonl", encoding="utf-8")]
    sup = {x.get("supersedes_admission_id") for x in adms}
    eff = [x for x in adms if x["admission_id"] not in sup and x["application_eligible"]]

    def original(sha):
        data = (bundle / orig[sha]).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise SystemExit(f"bundle original {sha[:12]} does not re-hash")
        return data

    # 1. the receipts
    res, reasons, per, t0 = collections.Counter(), collections.Counter(), [], time.time()
    no_images = []
    for adm in eff:
        key = (adm["subject"]["doc_id"], adm["subject"]["source_copy_sha256"])
        ident = ids[key]
        g6 = next(g for g in adm["gates"] if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED")
        der_shipped = (g6.get("receipt") or {}).get("derivative_sha256") in text_shas
        g = next(g for g in adm["gates"] if g["gate_id"] == "G07_EMBEDDED_IMAGES_ACCOUNTED")
        if g["result"] != "PASS" or not g.get("receipt"):
            res[f"G07_{g['result']}"] += 1
            if ident["embedded_images"] == [] and ident["source_copy"]["detected_format"] == "PDF":
                no_images.append(key)
            continue
        art = json.loads((bundle / "registers/receipts" / f"{g['receipt']['receipt_sha256']}.json").read_text(encoding="utf-8"))
        data = original(key[1])
        fmt = ident["source_copy"]["detected_format"]
        occ = c16._pdf_occurrences(ident, data, text_shas) if fmt == "PDF" else None
        row = {"doc_id": key[0], "sha256": key[1], "format": fmt, "derivative_shipped": der_shipped}
        if occ is None:
            try:
                pdf_images._image_hashes(data)
                why = "not a PDF copy" if fmt != "PDF" else "unknown"
            except Exception as exc:  # noqa: BLE001 - the reason is reported
                why = f"{type(exc).__name__}: {exc}"
            res[f"{fmt}:UNVERIFIABLE"] += 1
            reasons[why] += 1
            per.append({**row, "result": "UNVERIFIABLE", "reason": why})
            continue
        sm = receipts._site_mismatch(art, {"occurrences": occ})
        if sm is None:
            res[f"{fmt}:SITE_VERIFIED"] += 1
            per.append({**row, "result": "SITE_VERIFIED", "images": len(occ)})
        else:
            want = art["payload"]["occurrences"]
            fields = sorted({f for x, y in zip(occ, want) for f in x if x[f] != y.get(f)} | ({"length"} if len(occ) != len(want) else set()))
            res[f"{fmt}:MISMATCH"] += 1
            reasons["mismatch:" + ",".join(fields)] += 1
            per.append({**row, "result": "MISMATCH", "fields": fields})
    overlap = collections.Counter((p["result"], "derivative_shipped" if p["derivative_shipped"] else "derivative_not_shipped")
                                  for p in per)
    summary = {"eligible": len(eff), "results": dict(res), "reasons": dict(reasons),
               "by_derivative_shipping": {f"{k[0]}/{k[1]}": v for k, v in sorted(overlap.items())},
               "seconds": round(time.time() - t0)}

    # 2. negative cases
    ok = [p for p in per if p["result"] == "SITE_VERIFIED"]

    def payload(ident):
        return {"occurrences": [{"image_sequence_id": i["image_sequence_id"], "image_sha256": i["image_sha256"],
                                 "ocr_state": i["ocr_state"], "ocr_derivative_sha256": i.get("ocr_derivative_sha256")}
                                for i in ident["embedded_images"]]}

    def verdict(ident, data):
        occ = c16._pdf_occurrences(ident, data, text_shas)
        if occ is None:
            return "UNVERIFIABLE (no fact)"
        sm = receipts._site_mismatch({"receipt_kind": "IMAGE_ACCOUNTING", "payload": payload(ident)}, {"occurrences": occ})
        return "PASS" if sm is None else "MISMATCH: " + sm

    def pick(pred):
        for p in ok:
            ident = ids[(p["doc_id"], p["sha256"])]
            if pred(ident):
                return ident, original(p["sha256"])
        raise SystemExit("no copy for a negative case")

    neg = []

    def case(name, ident, data, expect_fail=True):
        v = verdict(ident, data)
        neg.append({"case": name, "doc_id": ident["doc_id"], "verdict": v, "fails_closed_as_expected": (v != "PASS") == expect_fail})

    def stream_pos(data, filters):
        doc = pdf_images.PdfDoc(data)
        num = next(r.num for pg in doc.pages() for r in pdf_images.page_image_refs(doc, pg)
                   if doc.get(r.num).dict.get("Filter") in filters)
        raw = doc.get(num).raw
        return data.find(raw) + len(raw) // 2

    base, bdata = pick(lambda i: len(i["embedded_images"]) >= 3 and len({x["image_sha256"] for x in i["embedded_images"]}) >= 2)
    case("baseline (unchanged)", base, bdata, expect_fail=False)
    t = copy.deepcopy(base)
    t["embedded_images"][0]["image_sha256"] = "0" * 64
    case("claim: image 1 hash altered", t, bdata)
    t = copy.deepcopy(base)
    t["embedded_images"].pop()
    case("claim: last image dropped", t, bdata)
    t = copy.deepcopy(base)
    t["embedded_images"].pop(0)
    for k, i in enumerate(t["embedded_images"], 1):
        i["image_sequence_id"] = f"IMG:{t['source_copy']['sha256']}:{k}"
    case("claim: first image dropped, sequence renumbered", t, bdata)
    t = copy.deepcopy(base)
    ims = t["embedded_images"]
    x, y = next((p, q) for p in range(len(ims)) for q in range(p + 1, len(ims)) if ims[p]["image_sha256"] != ims[q]["image_sha256"])
    ims[x]["image_sha256"], ims[y]["image_sha256"] = ims[y]["image_sha256"], ims[x]["image_sha256"]
    case("claim: two images reordered", t, bdata)
    t = copy.deepcopy(base)
    ims = t["embedded_images"]
    ims[0]["image_sequence_id"], ims[1]["image_sequence_id"] = ims[1]["image_sequence_id"], ims[0]["image_sequence_id"]
    case("claim: sequence ids swapped", t, bdata)
    t = copy.deepcopy(base)
    t["embedded_images"].append(dict(t["embedded_images"][-1],
                                     image_sequence_id=f"IMG:{t['source_copy']['sha256']}:{len(t['embedded_images']) + 1}"))
    case("claim: one image more than the PDF has", t, bdata)
    noimg = next(ids[k] for k in no_images)
    t = copy.deepcopy(noimg)
    t["embedded_images"] = [dict(base["embedded_images"][0], image_sequence_id=f"IMG:{t['source_copy']['sha256']}:1")]
    case("claim: images in a PDF that has none", t, original(noimg["source_copy"]["sha256"]))
    t = copy.deepcopy(base)
    done = next((i for i in t["embedded_images"] if i["ocr_state"] == "DONE"), None)
    if done is not None:
        done["ocr_derivative_sha256"] = "f" * 64
        case("claim: OCR derivative DONE but not bundled", t, bdata)
    t = copy.deepcopy(base)
    t["embedded_images"][0]["image_sequence_id"] += "0"
    case("claim: malformed sequence id", t, bdata)
    case("bytes: PDF truncated to 60%", base, bdata[: int(len(bdata) * 0.6)])
    case("bytes: PDF truncated by 1 byte", base, bdata[:-1])
    m = list(re.finditer(rb"startxref\s+(\d+)", bdata))[-1]
    d0 = bdata[m.start(1):m.start(1) + 1]
    case("bytes: startxref offset corrupted", base, bdata[:m.start(1)] + (b"2" if d0 != b"2" else b"3") + bdata[m.start(1) + 1:])
    case("bytes: not a PDF (header removed)", base, bdata[8:])
    jp, jdata = pick(lambda i: any(x.get("mime_type") == "image/jpeg" for x in i["embedded_images"]))
    tb = bytearray(jdata)
    tb[stream_pos(jdata, ("DCTDecode", ["DCTDecode"]))] ^= 0xFF
    case("bytes: one byte of a JPEG image stream flipped", jp, bytes(tb))
    h0, h1 = pdf_images.image_hashes(jdata), pdf_images.image_hashes(bytes(tb))
    iso = [k + 1 for k, (p, q) in enumerate(zip(h0, h1)) if p != q]
    neg.append({"case": "isolation: the JPEG flip changes the image hashes of that image's occurrences only (not just the ids)",
                "doc_id": jp["doc_id"], "verdict": f"positions changed {iso} of {len(h0)}", "fails_closed_as_expected": bool(iso)})
    fl, fdata = pick(lambda i: any(x.get("mime_type") == "image/png" for x in i["embedded_images"]))
    tb = bytearray(fdata)
    tb[stream_pos(fdata, ("FlateDecode", "CCITTFaxDecode", ["FlateDecode"]))] ^= 0x01
    case("bytes: one byte of a Flate/CCITT image stream flipped", fl, bytes(tb))

    # 3. identities without images
    found = collections.Counter()
    for key in no_images:
        h = pdf_images.image_hashes(original(key[1]))
        found["unreadable" if h is None else "no_images" if not h else "HAS_IMAGES"] += 1

    out = {"summary": summary, "negative_cases": neg, "all_negative_cases_fail_closed": all(n["fails_closed_as_expected"] for n in neg),
           "pdf_identities_without_images": dict(found), "copies": per}
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "copies"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
