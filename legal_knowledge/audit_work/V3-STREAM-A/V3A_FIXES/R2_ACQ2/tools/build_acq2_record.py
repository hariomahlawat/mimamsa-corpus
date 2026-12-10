"""Build the committed R2-ACQ2 manifests from the held store (read-only on raw files).

    python -I build_acq2_record.py --root <DATA>/v3-fable/acquisition/r2-acq2-2026-12-10 [--check]

Writes, next to this tools/ folder:
  FILES_ACQ2.csv        one row per stored file: sha256, md5, size, pages, every URL it was served from, times,
                        headers, pin check, access-marking scan of every page
  RESULTS_ACQ2.csv      one row per target: archive.org and egazette outcomes, md5/size pin check, byte comparison
                        of the two copies, identity read from page images, C4 candidate targets
  REQUEST_LOG_ACQ2.csv  copy of the store's request log (paths already <DATA>-relative)
  RESPONSES_ACQ2.jsonl  copy of the full-header response log, Set-Cookie values redacted
  STORE_SHA256SUMS      sha256 of every file in the store except cookies/ (never committed)
--check re-hashes every stored document against its provenance and exits 1 on any difference.
"""
import argparse, csv, hashlib, json, pathlib, re, shutil, sys

import fitz

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
MARK = re.compile(r"\b(restricted|for official use only|confidential|secret|not for publication)\b", re.I)
ARMY = re.compile(r"section\s*191\s*of\s*the\s*Army\s*Act|Army\s*Rules,?\s*19[5S]4|section\s*8\s*of\s*the\s*Army\s*Act", re.I)

# Identity read by the producer (an agent, not a human reviewer) from page images rendered from the stored bytes
# at 110-300 dpi and viewed; the text layer agrees unless noted. Instrument identity only: no authenticity,
# commencement or currency finding.
IDENTITY = {
    "in.gazette.central.w.1958-12-13.95784": ("OBTAINED", "image p.1",
        "Gazette of India No.49, Sat 13-12-1958, Pt II s.4, p.229: S.R.O. 397 dated 28-11-1958 (MoD), s.191 Army Act; "
        "further amendment in the Army Rules 1954: r.187(1) item (r) substituted ('The Defence Security Corps'). No short title printed"),
    "in.gazette.central.w.1958-12-27.95984": ("OBTAINED", "images p.1, p.2 (p.2 also at 300 dpi)",
        "Gazette of India No.51, Sat 27-12-1958, Pt II s.4, p.238: S.R.O. 407 printed 'dated 28th Dec. 1958' (a date after the "
        "issue date, as printed; C13 OCR gave 12-12-1958; not resolved), s.191 Army Act; amendments in r.95(1) and (2). No short title printed"),
    "in.gazette.central.w.1959-12-12.90633": ("OBTAINED", "image p.3",
        "Gazette of India 12-12-1959, Pt II s.4, p.209: S.R.O. 348 dated 26-11-1959, s.191 Army Act, Army Rules 1954 "
        "('Commander-in-Chief' -> 'Chief of the Army Staff' except r.3(3); r.27(3)); also S.R.O. 349 dated 01-12-1959 under "
        "s.8 Army Act (cancels S.R.O. 258 of 30-08-1956) and S.R.O. 350 dated 01-12-1959 under s.16 of the Army and Air Force "
        "(Disposal of Private Property) Act 1950 (r.24(c) of the 1953 Rules)"),
    "in.gazette.central.w.1960-10-22.88377": ("OBTAINED", "image p.1",
        "Gazette of India No.42, Sat 22-10-1960, Pt II s.4, p.203: S.R.O. 351 dated 07-10-1960, s.191 Army Act, Army (Third "
        "Amendment) Rules 1960; table below r.13, item III(i) (para 2 prints 'Army Rules, 1950')"),
    "in.gazette.central.w.1964-03-07.83271": ("IDENTITY_UNVERIFIED", "image p.1; text layer all 200 pages",
        "Issue identified: Gazette of India No.10, Sat 07-03-1964, Pt II s.4, p.57: S.R.O. 74 (10-02-1964) Navy (Pension) "
        "Regulations 1964 under s.184 Navy Act, then S.R.O. 75-86 (Cantonments Act). NO Army Rules 1954 / Army Act 1950 "
        "instrument found: the C13 candidate ('any r.187 amendment') is not borne out"),
    "in.gazette.central.w.1964-03-14.83272": ("IDENTITY_UNVERIFIED", "image p.1; text layer both pages",
        "Issue identified: Gazette of India No.11, Sat 14-03-1964, Pt II s.4, p.257: S.R.O. 88-95 (Cantonments Act; GPF (Defence "
        "Services) Rules). NO Army Rules / Army Act instrument found"),
    "in.gazette.central.w.1964-03-21.83273": ("IDENTITY_UNVERIFIED", "image p.1; text layer all 12 pages",
        "Issue identified: Gazette of India No.12, Sat 21-03-1964, Pt II s.4, p.259: S.R.O. 96-111 (Cantonments, NCC, recruitment "
        "and pay rules). NO Army Rules / Army Act instrument found"),
    "in.gazette.central.w.1964-03-30.83284": ("IDENTITY_UNVERIFIED", "image p.1; text layer both pages",
        "Issue identified: Gazette of India EXTRAORDINARY No.10, Mon 30-03-1964, Pt II s.4, p.19: S.R.O. 11-E, 12-E, 13-E "
        "(28-03-1964, Cantonments Act s.15). NO Army Rules / Army Act instrument found. (egazette lists it as Weekly)"),
    "in.gazette.central.w.1964-04-04.83285": ("IDENTITY_UNVERIFIED", "image p.1; text layer all 6 pages",
        "Issue identified: Gazette of India No.14, Sat 04-04-1964, Pt II s.4, p.287: S.R.O. 133-148 (NCC, recruitment rules, "
        "Cantonments). NO Army Rules / Army Act instrument found"),
    "in.gazette.central.w.1967-01-07.73211": ("OBTAINED", "image p.4",
        "Gazette of India 07-01-1967, Pt II s.4, p.4: S.R.O. 8 (New Delhi, 22-12-1966), s.191 Army Act, Army (Amendment) Rules "
        "1966; Appendix I Form No. 1"),
    "in.gazette.central.w.1967-12-16.75707": ("OBTAINED", "image p.2; text p.1",
        "Gazette of India 16-12-1967, Pt II s.4, p.292: S.R.O. 386 (New Delhi, 02-12-1967), s.191 Army Act, short title printed "
        "'Army (Amendment) Rules, 1957' [sic]; Appendix I Forms No. 1 and II. Same issue p.1: S.R.O. 385 (01-12-1967), "
        "Territorial Army (Fourth Amendment) Rules 1967 under s.14 TA Act 1948"),
    "in.gazette.central.w.1970-01-17.63332": ("OBTAINED", "image p.5",
        "Gazette of India 17-01-1970, Pt II s.4, p.9: S.R.O. 24 (New Delhi, 03-01-1970), s.191 Army Act, Army (2nd Amendment) "
        "Rules 1969; Appendix I Forms No. I and II, question 7"),
    "in.gazette.central.w.1972-02-19.59085": ("OBTAINED", "image p.1",
        "Gazette of India No.8, Sat 19-02-1972, Pt II s.4, p.49: S.R.O. 41 (New Delhi, 09-12-1971), s.191 Army Act, Army (First "
        "Amendment) Rules 1972; Appendix IV Forms 1 and 2, notes (bilingual)"),
}
# C4 R4 targets (C4_ACQUISITION_TARGETS_R4_2026-12-09.csv) whose runs the file MAY resolve, by subject match of the
# instrument read above against the target description. Candidates only: C4 re-derives; nothing is reclassified.
C4_CANDIDATES = {
    "in.gazette.central.w.1958-12-13.95784": "T04;T11 (r.187 amendment; only if a run concerns r.187)",
    "in.gazette.central.w.1958-12-27.95984": "T04;T11 (r.95 amendment)",
    "in.gazette.central.w.1959-12-12.90633": "T04;T11 (S.R.O. 348: r.3/r.27); T05 (S.R.O. 350/1959 amends the Disposal of Private Property Rules 1953; R4 noted that India Code's copy cites S.R.O. 350/1959)",
    "in.gazette.central.w.1960-10-22.88377": "T04;T11 (table below r.13)",
    "in.gazette.central.w.1964-03-07.83271": "none",
    "in.gazette.central.w.1964-03-14.83272": "none",
    "in.gazette.central.w.1964-03-21.83273": "none",
    "in.gazette.central.w.1964-03-30.83284": "none",
    "in.gazette.central.w.1964-04-04.83285": "none",
    "in.gazette.central.w.1967-01-07.73211": "T15;T26 (Appendix I Form No. 1)",
    "in.gazette.central.w.1967-12-16.75707": "T15;T26 (Appendix I Forms 1 and II); T16 (S.R.O. 385/1967, TA Rules 1948 amendment)",
    "in.gazette.central.w.1970-01-17.63332": "T15;T26 (Appendix I Forms I and II)",
    "in.gazette.central.w.1972-02-19.59085": "T02;T26 (Appendix IV Forms 1 and 2)",
}


def sightings(pv):
    return [pv] + pv.get("other_sightings", [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    provs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((a.root / "provenance").glob("*.json"))}
    bad, files = [], []
    for sha, pv in provs.items():
        b = (a.root / pv["stored_as"].replace("<DATA>/", "")).read_bytes()
        if hashlib.sha256(b).hexdigest() != sha or len(b) != pv["size"]:
            bad.append(sha)
        if a.check:
            continue
        ss = sightings(pv)
        if not b.startswith(b"%PDF-"):
            files.append({"sha256": sha, "kind": "NOT_A_DOCUMENT", "size": len(b), "urls": " | ".join(s["source_url"] for s in ss)})
            continue
        doc = fitz.open(stream=b, filetype="pdf")
        texts = [pg.get_text() for pg in doc]
        marks = sorted({m.group(0).lower() for t in texts for m in MARK.finditer(t)})
        files.append({"sha256": sha, "kind": "pdf", "md5": hashlib.md5(b).hexdigest(), "size": len(b), "pages": doc.page_count,
                      "targets": " | ".join(sorted({s["target_id"] for s in ss})),
                      "urls": " | ".join(s["source_url"] for s in ss),
                      "retrieved_at": " | ".join(s["retrieved_at"] for s in ss),
                      "content_type": " | ".join(sorted({s["content_type"] for s in ss})),
                      "etag": " | ".join(str((s["response_headers"] or {}).get("etag")) for s in ss),
                      "last_modified": " | ".join(str((s["response_headers"] or {}).get("last-modified")) for s in ss),
                      "content_length": " | ".join(str((s["response_headers"] or {}).get("content-length")) for s in ss),
                      "pinned_md5_match": " | ".join(str(s.get("pinned_md5_match", "")) for s in ss),
                      "pages_with_army_act_or_rules_wording": ";".join(str(i + 1) for i, t in enumerate(texts) if ARMY.search(re.sub(r"\s+", " ", t))) or "none",
                      "access_marking_terms_any_page": ";".join(marks) or "none",
                      "stored_as": pv["stored_as"]})
    if a.check:
        print(json.dumps({"files": len(provs), "rehash_failures": bad}))
        sys.exit(1 if bad else 0)
    with (OUT / "FILES_ACQ2.csv").open("w", newline="", encoding="utf-8") as f:
        cols = sorted({k for x in files for k in x}, key=lambda k: list(files[0]).index(k) if k in files[0] else 99)
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(files)

    resp = [json.loads(l) for l in (a.root / "responses.jsonl").open(encoding="utf-8")]
    targets = list(csv.DictReader((OUT / "TARGETS_ACQ2.csv").open(encoding="utf-8")))
    rows = []
    for t in targets:
        ident = t["identifier"]
        arch = [r for r in resp if r.get("status") == 200 and r["url"].endswith(f"/items/{ident}/{t['file']}")]
        egz = [r for r in resp if r.get("status") == 200 and r["url"].startswith("https://egazette.gov.in/WriteReadData/")
               and r["url"].endswith(f"-{t['numeric_id']}.pdf")]
        a_ok = bool(arch and arch[-1]["md5"] == t["md5"] and arch[-1]["bytes"] == int(t["size"]))
        e_ok = bool(egz and egz[-1]["md5"] == t["md5"] and egz[-1]["bytes"] == int(t["size"]))
        same = bool(arch and egz and arch[-1]["sha256"] == egz[-1]["sha256"])
        if same:   # byte-for-byte: both responses were stored under one sha256; compare the stored file again
            p = provs.get(arch[-1]["sha256"])
            same = bool(p and len(sightings(p)) >= 2 and hashlib.sha256(
                (a.root / p["stored_as"].replace("<DATA>/", "")).read_bytes()).hexdigest() == egz[-1]["sha256"])
        idv = IDENTITY.get(ident, ("IDENTITY_UNVERIFIED", "", "no image check recorded"))
        outcome = "NOT_OBTAINED" if not (a_ok or e_ok) else idv[0]
        rows.append({"target_id": ident, "c13_target_id": t["c13_target_id"], "c9_rows": t["c9_rows"],
                     "archive_url": arch[-1]["url"] if arch else "", "archive_md5_size_vs_pin": "MATCH" if a_ok else "MISMATCH_OR_MISSING",
                     "egazette_url": egz[-1]["url"] if egz else "", "egazette_md5_size_vs_pin": "MATCH" if e_ok else "MISMATCH_OR_MISSING",
                     "egazette_archive_byte_identical": same, "sha256": (arch or egz)[-1]["sha256"] if (arch or egz) else "",
                     "outcome": outcome, "identity_checked_on": idv[1], "identity_evidence": idv[2],
                     "identity_check_by": "producer agent (not a human reviewer); identity only, not authenticity or currency",
                     "c4_candidate_targets": C4_CANDIDATES.get(ident, "")})
    with (OUT / "RESULTS_ACQ2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    shutil.copyfile(a.root / "request_log.csv", OUT / "REQUEST_LOG_ACQ2.csv")
    with (OUT / "RESPONSES_ACQ2.jsonl").open("w", encoding="utf-8", newline="\n") as dst:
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
    hosts = {}
    for r in resp:
        h = re.match(r"https?://([^/]+)", r["url"]).group(1)
        hosts.setdefault(h, [0, 0]); hosts[h][0] += 1; hosts[h][1] += r.get("bytes") or 0
    print(json.dumps({"files": len(files), "rehash_failures": bad, "requests": len(resp), "per_host": hosts,
                      "outcomes": {o: sum(1 for x in rows if x["outcome"] == o) for o in sorted({x["outcome"] for x in rows})},
                      "byte_identical": sum(1 for x in rows if x["egazette_archive_byte_identical"]),
                      "marks": sorted({x.get("access_marking_terms_any_page") for x in files})}, indent=1))


if __name__ == "__main__":
    main()
