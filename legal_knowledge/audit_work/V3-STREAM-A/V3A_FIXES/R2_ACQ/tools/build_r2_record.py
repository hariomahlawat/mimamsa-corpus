"""Build the committed R2-ACQ manifests from the held store (read-only on raw files).

    python -I build_r2_record.py --root <DATA>/v3-fable/acquisition/r2-acq-2026-12-10 --config <REPO>/config/sources.yaml [--check]

Writes, next to this tools/ folder:
  FILES_R2.csv          one row per stored PDF: sha256, md5, size, every URL it was served from, times, headers,
                        access-marking scan of every page
  C1C2_RESULTS.csv      one row per C1 item: archive.org and egazette outcomes, md5 checks, identity evidence
  REQUEST_LOG_R2.csv    copy of the store's request log (paths already <DATA>-relative)
  RESPONSES_R2.jsonl    copy of the full-header response log with Set-Cookie values redacted
--check re-hashes every stored PDF against its provenance and exits 1 on any difference.
"""
import argparse, csv, hashlib, json, pathlib, re, shutil, sys

import fitz
import yaml

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
MARK = re.compile(r"\b(restricted|for official use only|confidential|secret|not for publication)\b", re.I)

# Identity evidence read by the producer from each Gazette page image (rendered from the stored bytes and
# viewed); the OCR text layer agrees. Instrument identity only: no authenticity or currency finding.
IDENTITY = {
    "in.gazette.central.w.1956-04-21.100216": "Gazette of India No.16, 21-04-1956, Pt II s.4, p.1: S.R.O. 111 dated 10-04-1956, MoD, amendments in the Army Rules 1954 (Appendix I, Form No. I)",
    "in.gazette.central.w.1960-10-08.88375": "Gazette of India No.40, 08-10-1960, Pt II s.4, p.2 of file: S.R.O. 331 dated 23-09-1960, Army (Second Amendment) Rules 1960 (r.168(2))",
    "in.gazette.central.w.1960-10-15.88376": "Gazette of India No.41, 15-10-1960, Pt II s.4, p.1: S.R.O. 348 dated 03-10-1960, Army (Amendment) Rules 1960 (Appendix I Forms I and II)",
    "in.gazette.central.w.1960-12-03.88383": "Gazette of India No.48, 03-12-1960, Pt II s.4, p.246: S.R.O. 404 dated 21-11-1960, Army (Fourth Amendment) Rules 1960 (r.168(3); App. IV Pt II Forms A, E, F; App. V Form J)",
    "in.gazette.central.w.1966-08-27.76274": "Gazette of India No.34, 27-08-1966, Pt II s.4, p.1: S.R.O. 175 (New Delhi, 30-07-1966), Army (First Amendment) Rules 1966 (App. IV Part 1)",
    "in.gazette.central.w.1968-11-16.72289": "Gazette of India 16-11-1968, Pt II s.4, p.484: S.R.O. 339 (New Delhi, 04-11-1968), Army Amendment Rules 1968 (App. I Form No. 1)",
    "in.gazette.central.w.1969-03-01.68684": "Gazette of India No.9, 01-03-1969, Pt II s.4, p.1: S.R.O. 66 (New Delhi, 14-02-1969), Army Amendment Rules 1969 (App. I Form No. II)",
    "in.gazette.central.w.1974-08-17.55730": "Gazette of India No.32, 17-08-1974, Pt II s.4, p.1: S.R.O. 254 (New Delhi, 31-05-1974), Army (----Amendment) Rules 1974 as printed (App. I Form No. 1)",
    "in.gazette.central.w.1974-11-16.55738": "Gazette of India No.46, 16-11-1974, Pt II s.4, p.3 of file: S.R.O. 382 (New Delhi, 28-10-1974), Army (Second Amendment) Rules 1974 (App. I Form No. 1)",
}
# C4 R4 targets whose NOT_OBTAINED reason named the item (candidate only; C4 re-derives the classification).
C4_NAMED = {
    "in.gazette.central.w.1956-04-21.100216": "T15", "in.gazette.central.w.1960-10-08.88375": "T23",
    "in.gazette.central.w.1960-10-15.88376": "T15", "in.gazette.central.w.1960-12-03.88383": "T02;T03;T23",
    "in.gazette.central.w.1966-08-27.76274": "T02", "in.gazette.central.w.1968-11-16.72289": "T15",
    "in.gazette.central.w.1969-03-01.68684": "T15", "in.gazette.central.w.1974-08-17.55730": "",
    "in.gazette.central.w.1974-11-16.55738": "T15",
}


def load(root):
    provs = {}
    for p in sorted((root / "provenance").glob("*.json")):
        provs[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return provs


def sightings(pv):
    return [pv] + pv.get("other_sightings", [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    provs = load(a.root)
    bad, files = [], []
    for sha, pv in provs.items():
        path = a.root / pv["stored_as"].replace("<DATA>/", "")
        b = path.read_bytes()
        if hashlib.sha256(b).hexdigest() != sha or len(b) != pv["size"]:
            bad.append(sha)
        if not b.startswith(b"%PDF-"):
            files.append({"sha256": sha, "kind": "NOT_A_DOCUMENT (HTML response filed under raw/ by a document-purpose request; kept unmodified, excluded)",
                          "size": len(b), "urls": " | ".join(s["source_url"] for s in sightings(pv))})
            continue
        doc = fitz.open(stream=b, filetype="pdf")
        marks = sorted({m.group(0).lower() for pg in doc for m in MARK.finditer(pg.get_text())})
        ss = sightings(pv)
        files.append({"sha256": sha, "kind": "pdf", "md5": hashlib.md5(b).hexdigest(), "size": len(b), "pages": doc.page_count,
                      "targets": " | ".join(sorted({s["target_id"] for s in ss})),
                      "urls": " | ".join(s["source_url"] for s in ss),
                      "retrieved_at": " | ".join(s["retrieved_at"] for s in ss),
                      "content_type": " | ".join(sorted({s["content_type"] for s in ss})),
                      "etag": " | ".join(str((s["response_headers"] or {}).get("etag")) for s in ss),
                      "last_modified": " | ".join(str((s["response_headers"] or {}).get("last-modified")) for s in ss),
                      "content_length": " | ".join(str((s["response_headers"] or {}).get("content-length")) for s in ss),
                      "pinned_md5_match": " | ".join(str(s.get("pinned_md5_match", "")) for s in ss),
                      "access_marking_terms_any_page": ";".join(marks) or "none",
                      "stored_as": pv["stored_as"]})
    if a.check:
        print(json.dumps({"files": len(provs), "rehash_failures": bad}))
        sys.exit(1 if bad else 0)
    cols = ["sha256", "kind", "md5", "size", "pages", "targets", "urls", "retrieved_at", "content_type", "etag",
            "last_modified", "content_length", "pinned_md5_match", "access_marking_terms_any_page", "stored_as"]
    with (OUT / "FILES_R2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(files)
    cfg = yaml.safe_load(a.config.read_text(encoding="utf-8"))
    rows = []
    for sc in cfg["sources"]["archive"]["item_scopes"]:
        ident = sc["identifier"]
        arch = [(sha, s) for sha, pv in provs.items() for s in sightings(pv) if s["target_id"] == ident and "archive.org" in s["source_url"]]
        egz = [(sha, s) for sha, pv in provs.items() for s in sightings(pv)
               if s["target_id"] == ident and s["source_url"].startswith("https://egazette.gov.in/WriteReadData/")]
        md5_arch = hashlib.md5((a.root / arch[0][1]["stored_as"].replace("<DATA>/", "")).read_bytes()).hexdigest() if arch else None
        same = bool(arch and egz and arch[0][0] == egz[0][0])
        ok = bool(arch and md5_arch == sc["md5"] and arch[0][1]["size"] == sc["size"])
        rows.append({"target_id": ident, "c4_r4_targets_naming_it": C4_NAMED.get(ident, ""),
                     "archive_url": arch[0][1]["source_url"] if arch else "", "egazette_url": egz[0][1]["source_url"] if egz else "",
                     "outcome": "OBTAINED" if ok and egz and same else ("OBTAINED" if ok else "NOT_OBTAINED"),
                     "sha256": arch[0][0] if arch else (egz[0][0] if egz else ""),
                     "md5": md5_arch, "pinned_md5": sc["md5"], "md5_check": "MATCH" if ok else "MISMATCH_OR_MISSING",
                     "egazette_copy_byte_identical": same, "identity_evidence": IDENTITY.get(ident, "")})
    with (OUT / "C1C2_RESULTS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    shutil.copyfile(a.root / "request_log.csv", OUT / "REQUEST_LOG_R2.csv")
    with (a.root / "responses.jsonl").open(encoding="utf-8") as src, (OUT / "RESPONSES_R2.jsonl").open("w", encoding="utf-8", newline="\n") as dst:
        for line in src:
            r = json.loads(line)
            if r.get("response_headers"):
                r["response_headers"] = [[k, (re.sub(r"=([^;]*)", "=<redacted>", v, count=1) if k.lower() == "set-cookie" else v)]
                                         for k, v in r["response_headers"]]
            dst.write(json.dumps(r, sort_keys=True) + "\n")
    print(json.dumps({"files": len(files), "pdf": sum(1 for x in files if x["kind"] == "pdf"), "rehash_failures": bad,
                      "c1": [(r["target_id"], r["outcome"], r["md5_check"], r["egazette_copy_byte_identical"]) for r in rows]}, indent=1))


if __name__ == "__main__":
    main()
