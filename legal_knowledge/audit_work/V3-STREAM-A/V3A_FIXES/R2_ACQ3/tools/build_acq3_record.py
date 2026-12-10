"""Build the committed R2-ACQ3 manifests from the held store (read-only on raw files and on the release copies).

    python -I build_acq3_record.py --root <DATA>/v3-fable/acquisition/r2-acq3-2026-12-10 --release <RELEASE> [--check]

Writes, next to this tools/ folder:
  FILES_ACQ3.csv        one row per stored file: sha256, md5, size, pages, every URL it was served from, times,
                        headers, access-marking scan of every page
  RESULTS_ACQ3.csv      one row per target: official and archive copies, byte comparison with the release copy (and,
                        only where bytes differ, an in-memory text-layer comparison: ratio only, no text written),
                        identity read from page images, provenance, permitted-reuse statement, outcome
  REUSE_ACQ3.csv        the reuse/terms pages fetched: URL, retrieval time, sha256, what the page states (paraphrase)
  REQUEST_LOG_ACQ3.csv  copy of the store's request log (paths already <DATA>-relative)
  RESPONSES_ACQ3.jsonl  copy of the full-header response log, Set-Cookie values redacted
  STORE_SHA256SUMS      sha256 of every file in the store except cookies/ (never committed)
--check re-hashes every stored document against its provenance and exits 1 on any difference.

Outcome rule (owner conditions of 2026-12-10): OBTAINED only if identity, fidelity, provenance AND permitted reuse are
all established; a copy with any of the four unresolved is ON_HOLD (reason given); NOT_OBTAINED if no documented
official copy was obtained; IDENTITY_UNVERIFIED if the bytes were obtained but the instrument was not read.
Owner decision of 2026-12-10 ("Approve all three", item (a)): a copy whose identity, fidelity and provenance are
established, and whose only open point is permitted reuse, is OBTAINED_FOR_COMPARISON_USE: it may be used in the MIML
public comparison set (internal subtraction only). That is not a reuse or republication determination; the reuse
finding stays as observed (permitted_reuse_state).
"""
import argparse, csv, difflib, hashlib, json, pathlib, re, shutil, sys

import fitz

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
OWNER_DECISION_A = "2026-12-10 'Approve all three' (a)"
MARK = re.compile(r"\b(restricted|for official use only|confidential|secret|not for publication)\b", re.I)

# Identity read by the producer (an agent, not a human reviewer) from page images rendered at 100 dpi from the stored
# official bytes and viewed. Instrument identity only: no authenticity, commencement or currency finding.
IDENTITY = {
    "act-the-army-amendment-act-1992-no-37-of-1992-act-37-of-1992-f1e69a74": ("image p.1; text layer pp.1-3",
        "The Army (Amendment) Act, 1992, No. 37 of 1992 [6th September, 1992], 'An Act further to amend the Army Act, 1950'; "
        "s.1 short title; ss.2-6 on p.1 (ss.75-76 omitted; s.77, s.80(j), s.81, s.85). Typeset Act text (Legislative Dept. "
        "print '1 Law-36.'), carries a faint 'indiaCode' watermark; not a Gazette page image"),
    "notification-army-second-amendment-rules-1961-s-r-o-1-1961": ("image p.1",
        "Gazette of India No.1, Sat 06-01-1962, Pt II s.4, p.1: S.R.O. 1 (New Delhi, 22-12-1961), s.191 Army Act, Army (Second "
        "Amendment) Rules, 1961; r.187(1) words substituted"),
    "notification-army-amendment-rules-1964-s-r-o-126-1964": ("image p.12",
        "Gazette of India 28-03-1964, Pt II, p.282: S.R.O. 126 (New Delhi, 12-03-1964), s.191 Army Act, Army (Amendment) Rules, "
        "1964; r.13 sub-rule (2A) inserted"),
    "notification-army-2nd-amendment-rules-1965-s-r-o-215-1965": ("image p.2",
        "Gazette of India 03-07-1965, Pt II, p.172: S.R.O. 215 (New Delhi, 17-06-1965), s.191 Army Act, Army (2nd Amendment) "
        "Rules, 1965; proviso inserted in r.192"),
    "notification-army-amendment-rules-1968-ordinal-blank-as-printed-s-r-o-5-1968": ("image p.1",
        "Gazette of India No.2, Sat 11-01-1969, Pt II s.4, p.9: S.R.O. 5 (New Delhi, 23-12-1968), s.191 Army Act, short title "
        "printed 'Army (------ Amendment) Rules 1968' (ordinal blank as printed); r.13-A inserted before r.14"),
    "notification-army-amendment-rules-1979-s-r-o-188-1979": ("image p.6",
        "Gazette of India 28-07-1979, Pt II s.4, p.258: S.R.O. 188 (New Delhi, 04-06-1979), s.191 Army Act, Army (Amendment) "
        "Rules 1979; r.1(2) in force on publication; r.2 definitions, r.16-A inserted"),
    "notification-army-amendment-rules-1982-s-r-o-246-1982": ("image p.11",
        "Gazette of India 13-11-1982, Pt II s.4, p.413 (bilingual): S.R.O. 246 (New Delhi, 12-10-1982), s.191 Army Act, Army "
        "(Amendment) Rules, 1982; r.59A inserted after r.59"),
    "notification-army-amendment-rules-1987-s-r-o-169-1987": ("image p.5",
        "Gazette of India 30-05-1987, Pt II s.4, p.197 (bilingual): S.R.O. 169 (New Delhi, 15-05-1987), s.191 Army Act, Army "
        "(Amendment) Rules, 1987; r.147 substituted"),
    "notification-army-amendment-rules-1987-s-r-o-302-1987": ("image p.21",
        "Gazette of India 10-10-1987, Pt II s.4, p.367 (bilingual): S.R.O. 302 (New Delhi, 18-09-1987), s.191 Army Act, Army "
        "(Amendment) Rules, 1987; r.193 substituted"),
    "notification-army-amendment-rules-1989-s-r-o-332-1989": ("image p.12",
        "Gazette of India 02-12-1989, Pt II s.4, p.736: S.R.O. 332 (New Delhi, 26-09-1989), s.191 Army Act, Army (Amendment) "
        "Rules, 1989; r.194 substituted"),
}

# What each source site itself states about reuse, as observed in this run (paraphrase; no legal conclusion).
REUSE = {
    "egazette.gov.in": ("REUSE_NOT_RESOLVED_SITE_STATEMENT_MIXED",
        "Aboutus.aspx (linked from the home page) states that Gazette of India parts are uploaded by the Government of India "
        "Printing Presses and can be accessed free of cost by the general public, describing them as available in the public "
        "domain and as an authorised legal document; the same page states that the Controller of Publications is the authorised "
        "publisher, custodian and seller of the Gazette 'with its copy right' and that infringement of the Indian Copyright Act "
        "is an offence. No licence or reuse/reproduction terms were found. Disclaimer.aspx (also linked) answered 302 to "
        "error.aspx. Whether reuse in the offline corpus is permitted is a question for the owner (not decided here)"),
    "indiacode.gov.in": ("REUSE_NOT_RESOLVED_NO_STATEMENT_OBSERVED",
        "The home page and /info/end-user-agreement both served only the empty JavaScript application shell (6,762 bytes, "
        "same sha256) to this non-JavaScript client, so no terms, copyright or reuse statement could be read. The item record "
        "(I-01) carries no dc.rights field. Nothing about reuse is recorded as stated by the site"),
    "archive.org": ("NOT_THE_OFFICIAL_COPY",
        "archive.org/about/terms.php redirected to /about/terms, which served a JavaScript-required shell (no terms text). The "
        "item metadata 'rights' and 'licenseurl' are empty (ACQ-01/ACQ-02 snapshots and this run). The archive copy is a "
        "documented sighting of the release facsimile, not the copy proposed for use"),
}


def sightings(pv):
    return [pv] + pv.get("other_sightings", [])


def norm_words(b):
    doc = fitz.open(stream=b, filetype="pdf")
    return re.findall(r"[a-z0-9]+", " ".join(p.get_text() for p in doc).lower())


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
        ss = sightings(pv)
        b = (a.root / pv["stored_as"].replace("<DATA>/", "")).read_bytes()
        doc = fitz.open(stream=b, filetype="pdf")
        texts = [pg.get_text() for pg in doc]
        marks = sorted({m.group(0).lower() for t in texts for m in MARK.finditer(t)})
        files.append({"sha256": sha, "md5": hashlib.md5(b).hexdigest(), "size": len(b), "pages": doc.page_count,
                      "targets": " | ".join(sorted({s["target_id"] for s in ss})),
                      "urls": " | ".join(s["source_url"] for s in ss),
                      "stored_as": " | ".join(s["stored_as"] for s in ss),
                      "retrieved_at": " | ".join(s["retrieved_at"] for s in ss),
                      "content_type": " | ".join(sorted({s["content_type"] for s in ss})),
                      "etag": " | ".join(str((s["response_headers"] or {}).get("etag")) for s in ss),
                      "last_modified": " | ".join(str((s["response_headers"] or {}).get("last-modified")) for s in ss),
                      "content_length": " | ".join(str((s["response_headers"] or {}).get("content-length")) for s in ss),
                      "content_disposition": " | ".join(str((s["response_headers"] or {}).get("content-disposition")) for s in ss),
                      "pinned_md5_match": " | ".join(str(s.get("pinned_md5_match", "")) for s in ss),
                      "access_marking_terms_any_page": ";".join(marks) or "none"})
    if a.check:
        print(json.dumps({"files": len(provs), "sightings": sum(len(sightings(p)) for p in provs.values()), "rehash_failures": bad}))
        sys.exit(1 if bad else 0)
    with (OUT / "FILES_ACQ3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(files[0])); w.writeheader(); w.writerows(files)

    resp = [json.loads(l) for l in (a.root / "responses.jsonl").open(encoding="utf-8")]
    targets = list(csv.DictReader((OUT / "TARGETS_ACQ3.csv").open(encoding="utf-8")))
    run_ic = [json.loads(l) for l in (OUT / "RUN_INDIACODE.jsonl").open(encoding="utf-8")]
    rows = []
    for t in targets:
        rel = a.release / "originals" / f"{t['release_sha256']}.pdf"
        relb = rel.read_bytes()
        assert hashlib.sha256(relb).hexdigest() == t["release_sha256"]
        ok200 = [r for r in resp if r.get("status") == 200]
        if t["route"] == "indiacode":
            off = [r for r in ok200 if r["url"].endswith(f"/bitstreams/{t['indiacode_bitstream']}/content")]
            arch = []
            host = "indiacode.gov.in"
        else:
            off = [r for r in ok200 if r["url"].startswith("https://egazette.gov.in/WriteReadData/") and r["url"].endswith(f"-{t['numeric_id']}.pdf")]
            arch = [r for r in ok200 if r["url"].endswith(f"/items/{t['identifier']}/{t['file']}")]
            host = "egazette.gov.in"
        o = off[-1] if off else None
        same = bool(o and o["sha256"] == t["release_sha256"])
        text_cmp = "NOT_NEEDED_BYTE_IDENTICAL" if same else ""
        if o and not same:   # in memory only: similarity ratio of the text layers, no text written anywhere
            ob = (a.root / provs[o["sha256"]]["stored_as"].replace("<DATA>/", "")).read_bytes()
            text_cmp = f"TEXT_LAYER_WORD_RATIO={difflib.SequenceMatcher(None, norm_words(ob), norm_words(relb), autojunk=False).ratio():.4f}"
        idv = IDENTITY.get(t["doc_id"])
        reuse_state, reuse_note = REUSE[host]
        unresolved = []
        if not idv:
            unresolved.append("identity")
        if not same and not text_cmp.startswith("TEXT_LAYER_WORD_RATIO=1.0"):
            unresolved.append("fidelity")
        if not o:
            unresolved.append("provenance")
        if not reuse_state.startswith("REUSE_STATED"):
            unresolved.append("permitted_reuse")
        if not o:
            outcome, reason = "NOT_OBTAINED", "no documented official copy obtained"
        elif not idv:
            outcome, reason = "IDENTITY_UNVERIFIED", "bytes obtained; instrument not read from page images"
        elif unresolved == ["permitted_reuse"]:
            outcome = "OBTAINED_FOR_COMPARISON_USE"
            reason = (f"owner decision {OWNER_DECISION_A}: identity, fidelity and provenance established; use for the MIML "
                      "public comparison set only (internal subtraction); not a reuse/republication determination; "
                      "permitted reuse remains unresolved as observed")
        elif unresolved:
            outcome, reason = "ON_HOLD", "unresolved: " + ", ".join(unresolved)
        else:
            outcome, reason = "OBTAINED", ""
        extra = ""
        if t["route"] == "indiacode":
            bs = [x for x in run_ic if x.get("bitstreams")]
            lst = [b for b in (bs[-1]["bitstreams"] if bs else []) if b["uuid"] == t["indiacode_bitstream"]]
            if lst:
                extra = (f"India Code lists this bitstream in item {t['indiacode_item']} as {lst[0]['name']} (bundle {lst[0]['bundle']}, "
                         f"size {lst[0]['size']}, MD5 {lst[0]['checksum']['value']}); the bytes served differ from that listed "
                         f"size/MD5 (served {o['bytes'] if o else ''} bytes, MD5 {o['md5'] if o else ''}) and carry an 'indiaCode' "
                         f"watermark, i.e. the site stamps the file on download. The served bytes equal the release copy")
        rows.append({"target_no": t["target_no"], "doc_id": t["doc_id"], "release_sha256": t["release_sha256"],
                     "official_url": o["url"] if o else "", "official_retrieved_at": o["utc_time"] if o else "",
                     "official_sha256": o["sha256"] if o else "", "official_md5": o["md5"] if o else "",
                     "official_bytes": o["bytes"] if o else "",
                     "byte_identical_to_release": same, "text_comparison": text_cmp,
                     "archive_url": arch[-1]["url"] if arch else "", "archive_md5_vs_pin": (arch[-1]["md5"] == t["pin_md5"]) if arch else "",
                     "archive_byte_identical_to_release": (arch[-1]["sha256"] == t["release_sha256"]) if arch else "",
                     "identity_checked_on": idv[0] if idv else "", "identity_evidence": idv[1] if idv else "",
                     "identity_check_by": "producer agent (not a human reviewer); identity only, not authenticity or currency",
                     "provenance": ("documented: request log, full response headers and sha256 in this package; host " + host) if o else "",
                     "permitted_reuse_state": reuse_state, "permitted_reuse_observed": reuse_note,
                     "outcome": outcome, "outcome_reason": reason, "note": extra})
    with (OUT / "RESULTS_ACQ3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    run_t = [json.loads(l) for l in (OUT / "RUN_TERMS.jsonl").open(encoding="utf-8")]
    reuse_rows = []
    for x in run_t:
        if x.get("status") != "HTTP_200":
            continue
        h = re.match(r"https://([^/]+)", x["url"]).group(1)
        reuse_rows.append({"step": x["step"], "requested_url": x["redirect_chain"][0]["url"], "final_url": x["url"],
                           "redirect_chain": " -> ".join(f"{c['url']} [{c['status']}]" for c in x["redirect_chain"]),
                           "retrieved_at": x["retrieved_at"], "sha256": x["sha256"], "bytes": x["bytes"],
                           "stored_as": x["saved"], "site_state": REUSE[h][0], "observed": REUSE[h][1]})
    with (OUT / "REUSE_ACQ3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(reuse_rows[0])); w.writeheader(); w.writerows(reuse_rows)

    shutil.copyfile(a.root / "request_log.csv", OUT / "REQUEST_LOG_ACQ3.csv")
    with (OUT / "RESPONSES_ACQ3.jsonl").open("w", encoding="utf-8", newline="\n") as dst:
        for r in resp:
            if r.get("response_headers"):
                r["response_headers"] = [[k, (re.sub(r"=([^;]*)", "=<redacted>", v, count=1) if k.lower() == "set-cookie" else v)]
                                         for k, v in r["response_headers"]]
            dst.write(json.dumps(r, sort_keys=True) + "\n")
    sums = []
    for p in sorted(a.root.rglob("*")):
        rel = p.relative_to(a.root).as_posix()
        if p.is_file() and not rel.startswith(("cookies/", "forms_tmp/")):
            sums.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()} *{rel}")
    (OUT / "STORE_SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    hosts = {}
    for r in resp:
        h = re.match(r"https?://([^/]+)", r["url"]).group(1)
        hosts.setdefault(h, [0, 0]); hosts[h][0] += 1; hosts[h][1] += r.get("bytes") or 0
    print(json.dumps({"files": len(files), "rehash_failures": bad, "requests": len(resp), "per_host": hosts,
                      "outcomes": {o: sum(1 for x in rows if x["outcome"] == o) for o in sorted({x["outcome"] for x in rows})},
                      "byte_identical_official": sum(1 for x in rows if x["byte_identical_to_release"]),
                      "marks": sorted({x["access_marking_terms_any_page"] for x in files})}, indent=1))


if __name__ == "__main__":
    main()
