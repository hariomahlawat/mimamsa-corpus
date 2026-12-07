"""WP-1 producer-method oracle (analysis only; uses PyMuPDF, which the importer never imports).

  test-oracle   recompute the pinned expectations of app/importer/tests/test_c16_pdf_images.py with the producer's
                method ([sha256(extract_image(x)["image"]) for page in doc for x in page.get_images(full=True)]) over
                the test builders' exact bytes, and print them (H map and enumeration orders).
  bundle        for the PDF copies of a bundle whose identities list images, re-run the producer's method on the
                original and check it reproduces the identity's image_sha256 list (shows the producer's library and
                version still give the shipped values), and profile the image classes (filter, colour space, path).

    python -I wp1_producer_oracle.py test-oracle --repo <REPO>
    python -I wp1_producer_oracle.py bundle --bundle <BUILD>/S8/bundle
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

import pymupdf


def producer(data: bytes) -> list[tuple[int, str, str]]:
    out = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for pg in pdf:
            for x in pg.get_images(full=True):
                try:
                    ib = pdf.extract_image(x[0])
                    img, ext = ib["image"], ib["ext"]
                except Exception:  # noqa: BLE001 - as the producer: an unreadable image hashes as empty bytes
                    img, ext = b"", "ERROR"
                out.append((x[0], hashlib.sha256(img).hexdigest(), ext))
    return out


def test_oracle(repo: Path) -> int:
    sys.path[:0] = [str(repo / "app/importer/tests"), str(repo / "app/importer"), str(repo / "app/contract")]
    import test_c16_pdf_images as T
    print("pymupdf", pymupdf.VersionBind, "mupdf", pymupdf.VersionFitz)
    hx = {}
    for name, data in [("MIXED", T.MIXED), ("MIXED_OBJSTM", T.MIXED_OBJSTM), ("MANY101", T.many_names_pdf(101)),
                       ("MANY102", T.many_names_pdf(102))]:
        p = producer(data)
        for x, h, _ in p:
            assert hx.setdefault(x, h) == h
        print(name, [x for x, _, _ in p])
    print("H =", json.dumps({str(k): v for k, v in sorted(hx.items())}, indent=1))
    return 0


def bundle(b: Path) -> int:
    man = json.loads((b / "RELEASE.json").read_text(encoding="utf-8"))
    orig = {f["sha256"]: f["path"] for f in man["files"] if f.get("kind") == "original"}
    adms = [json.loads(x) for x in open(b / "corpus-v2/admissions.jsonl", encoding="utf-8")]
    sup = {a.get("supersedes_admission_id") for a in adms}
    eff = {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]) for a in adms
           if a["admission_id"] not in sup and a["application_eligible"]}
    repro, prof = collections.Counter(), collections.Counter()
    for line in open(b / "corpus-v2/identities.jsonl", encoding="utf-8"):
        i = json.loads(line)
        key = (i["doc_id"], i["source_copy"]["sha256"])
        if key not in eff or i["source_copy"]["detected_format"] != "PDF" or not i["embedded_images"]:
            continue
        data = (b / orig[key[1]]).read_bytes()
        p = producer(data)
        repro["reproduced" if [h for _, h, _ in p] == [x["image_sha256"] for x in i["embedded_images"]] else "differs"] += 1
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            for x, _, ext in p:
                prof[(ext, pdf.xref_get_key(x, "Filter")[1], pdf.xref_get_key(x, "ColorSpace")[1][:24],
                      pdf.xref_get_key(x, "BitsPerComponent")[1], "SMask" if pdf.xref_get_key(x, "SMask")[0] != "null" else "-",
                      "raw==image" if pdf.xref_stream_raw(x) == pdf.extract_image(x)["image"] else "re-encoded")] += 1
    print("pymupdf", pymupdf.VersionBind, "mupdf", pymupdf.VersionFitz, dict(repro))
    for k, v in prof.most_common():
        print(v, k)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("test-oracle")
    t.add_argument("--repo", required=True)
    s = sub.add_parser("bundle")
    s.add_argument("--bundle", required=True)
    a = ap.parse_args(argv)
    return test_oracle(Path(a.repo)) if a.cmd == "test-oracle" else bundle(Path(a.bundle))


if __name__ == "__main__":
    raise SystemExit(main())
