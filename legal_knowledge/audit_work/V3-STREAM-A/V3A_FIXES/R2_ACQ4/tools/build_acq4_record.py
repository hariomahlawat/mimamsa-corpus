"""Build the committed R2-ACQ4 manifests from the held store (read-only on raw files and on the release copies).

    python -I build_acq4_record.py --root <DATA>/v3-fable/acquisition/r2-acq4-2026-12-10 --release <RELEASE> [--check]

Writes FILES_ACQ4.csv, RESULTS_ACQ4.csv, REQUEST_LOG_ACQ4.csv, RESPONSES_ACQ4.jsonl (Set-Cookie redacted) and
STORE_SHA256SUMS next to tools/. --check re-hashes every stored document against its provenance (exit 1 on a difference).

Fidelity, when the re-fetched bytes differ from the corpus raw file (method of R2_ACQ/tools/analyse_b4.py, in memory,
nothing written but hashes and booleans):
  * id_only: equal after normalising the trailer /ID;
  * stamp profile of both files: pages whose /Contents start with a bare 'q' stream and end with a stream drawing
    '(IndiaCode) Tj' (India Code's per-download watermark);
  * stripped comparison: per page, the decompressed content streams WITHOUT that leading 'q' and trailing stamp stream,
    hashed; every image XObject stream on the page, hashed; and the page text with the token 'IndiaCode' removed. Equal
    on every page => WATERMARK_AND_ID_ONLY_DIFFERENCE.
Outcome: OBTAINED_FOR_COMPARISON_USE if identity, fidelity and provenance are established (owner decision 2026-12-10
"Approve all three" (b)); ON_HOLD if any is not; NOT_OBTAINED if no documented copy was obtained. Reuse is recorded
as observed only.
"""
import argparse, csv, hashlib, json, pathlib, re, shutil, sys

import fitz

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
MARK = re.compile(r"\b(restricted|for official use only|confidential|secret|not for publication)\b", re.I)
REUSE_STATE = "REUSE_NOT_RESOLVED_NO_STATEMENT_OBSERVED"
REUSE_NOTE = ("No new request. R2-ACQ3 (same day, REUSE_ACQ3.csv): https://indiacode.gov.in/ and /info/end-user-agreement "
              "served only an empty JavaScript application shell to a non-JavaScript client, so no terms, copyright or reuse "
              "statement could be read; India Code item records seen carry no dc.rights. Recorded as observed; no legal conclusion")

# Identity read by the producer (an agent, not a human reviewer) from page images rendered at 100 dpi from the stored
# re-fetched bytes and viewed. Instrument identity only: no authenticity, commencement or currency finding.
IDENTITY = {}
IDENTITY_FILE = OUT / "IDENTITY_ACQ4.json"


def stamp_streams(doc, pg):
    xs = pg.get_contents()
    lead = len(xs) >= 3 and doc.xref_stream(xs[0]).strip() == b"q"
    tail = len(xs) >= 2 and b"(IndiaCode) Tj" in doc.xref_stream(xs[-1])
    return xs, lead, tail


def page_profile(b: bytes):
    doc = fitz.open(stream=b, filetype="pdf")
    pages, stamped = [], 0
    for pg in doc:
        xs, lead, tail = stamp_streams(doc, pg)
        stamped += bool(lead and tail)
        core = xs[(1 if lead and tail else 0):(len(xs) - 1 if lead and tail else len(xs))]
        content = hashlib.sha256(b"".join(doc.xref_stream(x) or b"" for x in core)).hexdigest()
        imgs = sorted(hashlib.sha256(doc.xref_stream(i[0]) or b"").hexdigest() for i in pg.get_images(full=True))
        text = hashlib.sha256(re.sub(r"\s+", " ", pg.get_text().replace("IndiaCode", "")).strip().encode()).hexdigest()
        pages.append((content, tuple(imgs), text))
    return {"pages": doc.page_count, "stamped": stamped, "per_page": pages}


def id_only(a: bytes, b: bytes) -> bool:
    n = lambda x: re.sub(rb"/ID\s*\[<[0-9A-Fa-f]+>\s*<[0-9A-Fa-f]+>\]", b"/ID[]", x)
    return len(a) == len(b) and a != b and n(a) == n(b)


def compare(new: bytes, raw: bytes) -> dict:
    if new == raw:
        return {"fidelity": "BYTE_IDENTICAL", "fidelity_established": True}
    if id_only(new, raw):
        return {"fidelity": "TRAILER_ID_ONLY_DIFFERENCE", "fidelity_established": True}
    pn, pr = page_profile(new), page_profile(raw)
    same_n = pn["pages"] == pr["pages"]
    c = sum(1 for x, y in zip(pn["per_page"], pr["per_page"]) if x[0] == y[0]) if same_n else 0
    i = sum(1 for x, y in zip(pn["per_page"], pr["per_page"]) if x[1] == y[1]) if same_n else 0
    t = sum(1 for x, y in zip(pn["per_page"], pr["per_page"]) if x[2] == y[2]) if same_n else 0
    ok = same_n and c == i == t == pn["pages"]
    return {"fidelity": "WATERMARK_AND_ID_ONLY_DIFFERENCE" if ok else "CONTENT_DIFFERS",
            "fidelity_established": ok,
            "pages_new_raw": f"{pn['pages']}/{pr['pages']}", "stamped_pages_new_raw": f"{pn['stamped']}/{pr['stamped']}",
            "pages_equal_content_streams": c, "pages_equal_images": i, "pages_equal_text": t}


def sightings(pv):
    return [pv] + pv.get("other_sightings", [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--release", type=pathlib.Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    provs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((a.root / "provenance").glob("*.json"))}
    bad, files = [], []
    for sha, pv in provs.items():
        for s in sightings(pv):
            b = (a.root / s["stored_as"].replace("<DATA>/", "")).read_bytes()
            if hashlib.sha256(b).hexdigest() != sha or len(b) != pv["size"]:
                bad.append(s["stored_as"])
        if a.check:
            continue
        b = (a.root / pv["stored_as"].replace("<DATA>/", "")).read_bytes()
        doc = fitz.open(stream=b, filetype="pdf")
        marks = sorted({m.group(0).lower() for pg in doc for m in MARK.finditer(pg.get_text())})
        h = pv["response_headers"] or {}
        files.append({"sha256": sha, "md5": hashlib.md5(b).hexdigest(), "size": len(b), "pages": doc.page_count,
                      "target": pv["target_id"], "url": pv["source_url"], "stored_as": pv["stored_as"],
                      "retrieved_at": pv["retrieved_at"], "content_type": pv["content_type"],
                      "etag": h.get("etag"), "last_modified": h.get("last-modified"), "content_length": h.get("content-length"),
                      "content_disposition": h.get("content-disposition"),
                      "access_marking_terms_any_page": ";".join(marks) or "none"})
    if a.check:
        print(json.dumps({"files": len(provs), "rehash_failures": bad}))
        sys.exit(1 if bad else 0)
    with (OUT / "FILES_ACQ4.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(files[0])); w.writeheader(); w.writerows(files)

    ident = json.loads(IDENTITY_FILE.read_text(encoding="utf-8")) if IDENTITY_FILE.exists() else {}
    runs = [json.loads(l) for l in (OUT / "RUN_INDIACODE.jsonl").open(encoding="utf-8")]
    rows = []
    for t in csv.DictReader((OUT / "TARGETS_ACQ4.csv").open(encoding="utf-8")):
        i = int(t["target_no"])
        raw = (a.release / "originals" / f"{t['corpus_raw_sha256']}.pdf").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == t["corpus_raw_sha256"]
        ra = [x for x in runs if x["step"] == f"I-{i:02d}a" and x.get("bitstream")]
        rb = [x for x in runs if x["step"] in (f"I-{i:02d}b", f"I-{i:02d}d") and x.get("item")]
        rc = [x for x in runs if x["step"] == f"I-{i:02d}c" and x.get("status") == "HTTP_200"]
        bs = ra[-1]["bitstream"] if ra else {}
        item = rb[-1]["item"] if rb else {}
        bun = rb[-1].get("bundle") if rb else None
        c = rc[-1] if rc else None
        row = {"target_no": i, "doc_id": t["doc_id"], "corpus_raw_sha256": t["corpus_raw_sha256"],
               "corpus_raw_bytes": t["corpus_raw_bytes"], "url": t["corpus_source_url"],
               "listed_name": bs.get("name"), "listed_size": bs.get("sizeBytes"),
               "listed_md5": (bs.get("checkSum") or {}).get("value"), "bundle": (bun or {}).get("name"),
               "item_uuid": item.get("uuid"), "item_handle": item.get("handle"),
               "item_title": "; ".join(item.get("dc.title", []) or []),
               "refetch_sha256": c["sha256"] if c else "", "refetch_md5": c["md5"] if c else "",
               "refetch_bytes": c["bytes"] if c else "", "refetch_retrieved_at": c["retrieved_at"] if c else ""}
        cmp = {"fidelity": "", "fidelity_established": False}
        if c:
            new = (a.root / c["saved"].replace("<DATA>/", "")).read_bytes()
            cmp = compare(new, raw)
            row["refetch_md5_equals_listed"] = c["md5"] == row["listed_md5"]
        row.update(cmp)
        idv = ident.get(t["doc_id"])
        row["identity_checked_on"], row["identity_evidence"] = (idv or ["", ""])[:2]
        row["identity_check_by"] = "producer agent (not a human reviewer); identity only, not authenticity or currency"
        row["provenance"] = ("documented: India Code bitstream in the ORIGINAL bundle of the item above; request log, full "
                             "headers and sha256 in this package") if c and row["bundle"] == "ORIGINAL" else ""
        row["permitted_reuse_state"], row["permitted_reuse_observed"] = REUSE_STATE, REUSE_NOTE
        miss = [k for k, v in (("identity", bool(idv)), ("fidelity", cmp["fidelity_established"]), ("provenance", bool(row["provenance"]))) if not v]
        if not c:
            row["outcome"], row["outcome_reason"] = "NOT_OBTAINED", "no documented copy obtained"
        elif miss:
            row["outcome"], row["outcome_reason"] = "ON_HOLD", "unresolved: " + ", ".join(miss)
        else:
            row["outcome"] = "OBTAINED_FOR_COMPARISON_USE"
            row["outcome_reason"] = ("owner decision 2026-12-10 'Approve all three' (b): identity, fidelity and provenance "
                                     "established; MIML public comparison set only; reuse as observed, not determined")
        rows.append(row)
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT / "RESULTS_ACQ4.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)

    resp = [json.loads(l) for l in (a.root / "responses.jsonl").open(encoding="utf-8")]
    shutil.copyfile(a.root / "request_log.csv", OUT / "REQUEST_LOG_ACQ4.csv")
    with (OUT / "RESPONSES_ACQ4.jsonl").open("w", encoding="utf-8", newline="\n") as dst:
        for r in resp:
            if r.get("response_headers"):
                r["response_headers"] = [[k, (re.sub(r"=([^;]*)", "=<redacted>", v, count=1) if k.lower() == "set-cookie" else v)]
                                         for k, v in r["response_headers"]]
            dst.write(json.dumps(r, sort_keys=True) + "\n")
    sums = []
    for p in sorted(a.root.rglob("*")):
        rel = p.relative_to(a.root).as_posix()
        if p.is_file() and not rel.startswith("cookies/"):
            sums.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()} *{rel}")
    (OUT / "STORE_SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"files": len(files), "rehash_failures": bad, "requests": len(resp),
                      "bytes": sum(r.get("bytes") or 0 for r in resp),
                      "outcomes": {o: sum(1 for x in rows if x["outcome"] == o) for o in sorted({x["outcome"] for x in rows})},
                      "fidelity": [(x["doc_id"], x["fidelity"]) for x in rows],
                      "marks": sorted({x["access_marking_terms_any_page"] for x in files})}, indent=1))


if __name__ == "__main__":
    main()
