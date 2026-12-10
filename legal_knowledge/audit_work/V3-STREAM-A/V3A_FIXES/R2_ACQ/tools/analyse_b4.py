"""Compare the B4 re-fetch with the recorded upstream digest and the held blob (read-only on stored files).

    python -I analyse_b4.py --root <DATA>/v3-fable/acquisition/r2-acq-2026-12-10

For each of the 19 targets: the bitstream record's declared checkSum (MD5) and sizeBytes; the re-fetched bytes'
md5, sha256 and size; full response headers; whether the bytes equal the held blob (sha256 recorded in the C3
frozen snapshot); and a structural test of one explanation: the served file is the stored bitstream with
bytes appended (a PDF incremental update). Every prefix of the served file that ends at a %%EOF marker (with
and without the following end-of-line bytes) is hashed; a prefix whose md5 AND size equal the declared values
shows the stored bitstream inside the served file.
"""
import argparse, csv, hashlib, json, pathlib, re

import fitz  # pymupdf, read-only structural inspection

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent


def eof_prefixes(b: bytes):
    for m in re.finditer(rb"%%EOF", b):
        end = m.end()
        yield end
        for tail in (b"\n", b"\r\n", b"\r"):
            if b[end:end + len(tail)] == tail:
                yield end + len(tail)


def stamp_profile(body: bytes) -> dict:
    d = fitz.open(stream=body, filetype="pdf")
    stamped = 0
    for pg in d:
        xs = pg.get_contents()
        if len(xs) >= 3 and d.xref_stream(xs[0]).strip() == b"q" and b"(IndiaCode) Tj" in d.xref_stream(xs[-1]):
            stamped += 1
    return {"pages": d.page_count, "stamped": stamped}


def id_only_difference(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    norm = lambda x: re.sub(rb"/ID\s*\[<[0-9A-Fa-f]+>\s*<[0-9A-Fa-f]+>\]", b"/ID[]", x)
    return a != b and norm(a) == norm(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    a = ap.parse_args()
    targets = json.loads((OUT / "B4_TARGETS.json").read_text(encoding="utf-8"))
    runs = [json.loads(l) for l in (OUT / "RUN_B4.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    resp = [json.loads(l) for l in (a.root / "responses.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = []
    for t in targets:
        gid = t["golden_id"]
        md_run = [r for r in runs if r.get("target") is None and False] or \
                 [r for r in runs if r["url"] == t["bitstream_url"]]
        ct_run = [r for r in runs if r["url"] == t["content_url"]]
        row = {"golden_id": gid, "content_url": t["content_url"], "held_sha256": t["held_sha256"], "held_bytes": t["held_bytes"]}
        decl_md5 = decl_size = decl_name = decl_alg = None
        if md_run and md_run[-1]["status"] == "HTTP_200":
            md = json.loads((a.root / md_run[-1]["saved"].replace("<DATA>/", "")).read_bytes())
            cs = md.get("checkSum") or {}
            decl_md5, decl_alg = cs.get("value"), cs.get("checkSumAlgorithm")
            decl_size, decl_name = md.get("sizeBytes"), md.get("name")
        row.update(metadata_status=md_run[-1]["status"] if md_run else "NOT_SENT", declared_checksum_algorithm=decl_alg,
                   declared_md5=decl_md5, declared_size=decl_size, bitstream_name_not_used_for_identity=decl_name)
        if not ct_run or ct_run[-1]["status"] != "HTTP_200":
            row.update(content_status=ct_run[-1]["status"] if ct_run else "NOT_SENT", classification="UNAVAILABLE")
            rows.append(row)
            continue
        c = ct_run[-1]
        body = (a.root / c["saved"].replace("<DATA>/", "")).read_bytes()
        hdrs = [r for r in resp if r.get("url") == t["content_url"] and r.get("status") == 200]
        h = dict((k.lower(), v) for k, v in hdrs[-1]["response_headers"]) if hdrs else {}
        md5, sha = hashlib.md5(body).hexdigest(), hashlib.sha256(body).hexdigest()
        prefix_hit = None
        if decl_md5:
            for end in eof_prefixes(body):
                if (decl_size is None or end == decl_size) and hashlib.md5(body[:end]).hexdigest() == decl_md5:
                    prefix_hit = end
                    break
        n_eof = len(re.findall(rb"%%EOF", body))
        stamp = stamp_profile(body)
        others = [r for r in resp if r.get("url") == t["content_url"] and r.get("status") == 200 and r.get("sha256") != sha]
        id_only = None
        for o in others:
            p2 = a.root / "raw" / "indiacode.gov.in" / f"{o['sha256']}.pdf"
            if p2.exists():
                id_only = id_only_difference(body, p2.read_bytes())
        row.update(content_status="HTTP_200", retrieved_at=c["retrieved_at"], refetch_bytes=len(body), refetch_md5=md5,
                   refetch_sha256=sha, content_type=h.get("content-type"), content_length_header=h.get("content-length"),
                   content_md5_header=h.get("content-md5"), etag=h.get("etag"), last_modified=h.get("last-modified"),
                   content_disposition=h.get("content-disposition"), redirects=len(c.get("redirect_chain", [])) - 1,
                   refetch_equals_held=(sha == t["held_sha256"]), refetch_md5_equals_declared=(md5 == decl_md5),
                   refetch_size_equals_declared=(len(body) == decl_size), eof_markers=n_eof,
                   declared_bitstream_is_prefix_of_served_file=prefix_hit is not None, prefix_end=prefix_hit,
                   served_minus_declared_bytes=(len(body) - decl_size) if decl_size is not None else None,
                   pages=stamp["pages"], pages_with_appended_indiacode_stamp=stamp["stamped"],
                   other_fetch_sha256=[o["sha256"] for o in others], other_fetch_differs_only_in_trailer_id=id_only)
        if md5 == decl_md5:
            cls, how = "EXPLAINED", "the bytes served now match the declared MD5"
        elif prefix_hit is not None:
            cls = "EXPLAINED"
            how = (f"the served file is the declared bitstream (md5 and size match the first {prefix_hit} bytes) "
                   f"with {len(body) - prefix_hit} bytes appended after its %%EOF (PDF incremental update added on download)")
        elif stamp["pages"] and stamp["stamped"] == stamp["pages"] and decl_size is not None and len(body) > decl_size:
            cls = "EXPLAINED_SERVER_WATERMARK"
            how = ("India Code stamps the file on download: every page's /Contents ends with an appended stream that "
                   "draws '(IndiaCode) Tj', and the page content is wrapped by a prepended 'q' stream; the "
                   f"served file is {len(body) - decl_size} bytes larger than the declared sizeBytes. The declared MD5 "
                   "therefore most probably describes the stored, unstamped bitstream. The public API serves only the stamped file, so the stored "
                   "bytes cannot be verified against it")
            if id_only:
                how += ("; in addition the served bytes vary per download: two fetches differ only in the trailer /ID, "
                        "which explains why this re-fetch differs from the held blob at equal size")
        else:
            cls, how = "STILL_MISMATCHED", "no explanation shown"
        row.update(classification=cls, explanation=how)
        rows.append(row)
    (OUT / "B4_RESULTS.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    cols = ["golden_id", "content_url", "classification", "explanation", "declared_md5", "declared_size", "refetch_md5",
            "refetch_bytes", "refetch_sha256", "held_sha256", "refetch_equals_held", "refetch_md5_equals_declared",
            "declared_bitstream_is_prefix_of_served_file", "prefix_end", "eof_markers", "content_type",
            "content_length_header", "content_md5_header", "etag", "last_modified", "content_disposition", "redirects",
            "retrieved_at", "metadata_status", "content_status"]
    with (OUT / "B4_RESULTS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r["golden_id"], r["classification"], r.get("refetch_equals_held"), r.get("explanation", "")[:120])


if __name__ == "__main__":
    main()
