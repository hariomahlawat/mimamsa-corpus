"""V3 Stream A, P2-1: route A (v1 canonical path) records for the MKR-2 candidates that are NOT Cycle 15 v7 candidates.

Population (from P1 BINARY_REGISTER, outcome MKR2_ADMISSION_CANDIDATE): the C13 public acquisitions, the C5 statutory
subset, and C14 binaries that are not C15 v7 candidates. v7 candidates are refused here (B01 §5.3: no relabelling);
they go to route B.

For each binary:
  * original: the verified P1 pinned-read cache (content-addressed; re-hashed here);
  * text: the pipeline's own extractor rules (pipeline.extract.page_text, MIN_CHARS_PER_PAGE, OCR_SHARE, MARKING),
    [[page N]] markers kept; first-time extraction of these files, not reprocessing;
  * metadata: reviewed registers first, keyed by sha256 (ACQ-02 supplement inventory; Army Rules chain register;
    C9 instrument records; AUTH-LEDGER source master register; C13 acquisition manifest). No field is inferred from a
    file name; what no register gives stays null; every filled field carries field_provenance;
  * holds (carried and accounted, never admitted): printed marking found; a C13 human-check hold; no exact source URL;
    needs OCR (more than half the pages without text); C13 download pin mismatch (identity check outstanding).
Records validate against schema/document.schema.json (draft 2020-12, with format checks); the run fails on any invalid
record. Outputs: staged canonical files under --stage (data/meta, data/text; the raw path the meta names) and a
sanitised register --register (committed). Nothing is written to HF here (P2-6).

    python -I build_route_a.py --repo <repo> --cas <P1 cache cas root> --tree <pinned tree json> --stage <dir> --register <jsonl>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

RETRIEVED_FALLBACK = None
CURATION = ("V3 Stream A route A (MKR-2 admission candidate, P2-1). Metadata from reviewed registers keyed by sha256; "
            "T0_RESEARCH_ONLY; legal applicability not established.")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def slug(s: str, n: int = 90) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:n].rstrip("-")


def rows(p: Path) -> list[dict]:
    return list(csv.DictReader(open(p, encoding="utf-8")))


def iso(d: str | None) -> str | None:
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", (d or "").strip())
    return m.group(1) if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--cas", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--identity-checks", help="P2/ROUTE_A_IDENTITY_CHECKS.json (reviewed identity confirmations)")
    ap.add_argument("--page-ocr-index", help="image_ocr.py pages index (page_index.jsonl) for copies without a text layer")
    ap.add_argument("--page-ocr-dir", help="directory of the content-addressed page OCR texts")
    a = ap.parse_args()
    idchecks = {}
    if a.identity_checks:
        for c in json.loads(Path(a.identity_checks).read_text(encoding="utf-8"))["checks"]:
            idchecks[c["sha256"]] = c
    pocr = {}
    if a.page_ocr_index:
        for line in open(a.page_ocr_index, encoding="utf-8"):
            d = json.loads(line)
            pocr[d["copy_sha256"]] = d
    repo = Path(a.repo)
    sys.path.insert(0, str(repo))
    import pymupdf
    import jsonschema
    from pipeline.extract import MARKING, MIN_CHARS_PER_PAGE, OCR_SHARE, page_text
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cover_metadata as cm

    lk = repo / "legal_knowledge/audit_work"
    acq02 = {r["sha256"]: r for r in rows(lk / "ACQ-02/supplement_inventory.csv")}
    chain = {r["sha256"]: r for r in rows(lk / "ARMY-RULES-CHAIN-01/army_rules_instrument_register.csv") if r.get("sha256")}
    c9 = rows(lk / "C9-LEGAL-EVIDENCE/STATUTORY/instrument_records.csv")
    master = {r["sha256"]: r for r in rows(lk / "AUTH-LEDGER/effective/v0000/source_master_register.csv") if r.get("sha256")}
    c11 = {r["sha256"]: r for r in rows(lk / "C11-JUDICIAL-QUALITY/preservation/PRESERVATION_INVENTORY.csv")}
    c13 = {r["sha256"]: r for r in rows(lk / "C13-A7-ACQUISITION/acquisition/ACQUISITION_MANIFEST_C13.csv") if r["status"] == "DOWNLOADED"}
    # Byte-identity locators: the C13 PR pin check matched the held copy (md5 + size) to an exact public download URL.
    pin = {}
    for r in rows(lk / "C13-A7-ACQUISITION/pr_review/PR_PIN_CHECK_C13.csv"):
        mm = re.search(r"/([0-9a-f]{64})/", r.get("corpus_matches") or "")
        if mm and r.get("corpus_status") == "ALREADY_IN_CORPUS_BYTE_IDENTICAL" and r.get("url", "").startswith("http"):
            pin[mm.group(1)] = r
    # Auditor source records that name the exact sha256 retrieved from a recorded locator (first URL token).
    srcrec, url_shas = {}, {}
    for f in sorted((lk / "PILOT-01/sources").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for s in (d if isinstance(d, list) else d.get("sources") or []):
            u = re.match(r"https?://\S+", s.get("locator") or "")
            if s.get("sha256") and u:
                srcrec.setdefault(s["sha256"], (f.name, s, u.group(0)))
                url_shas.setdefault(u.group(0), set()).add(s["sha256"])
    schema = json.loads((repo / "schema/document.schema.json").read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
    tree = json.loads(Path(a.tree).read_text(encoding="utf-8"))
    pres = {}
    for p in tree:
        m = re.search(r"/([0-9a-f]{64})/([^/]+)$", p)
        if p.startswith("legal_knowledge/preservation/") and m and not m.group(2).endswith((".meta.json", "text.txt")):
            pres[m.group(1)] = p

    pop = []
    for line in open(lk / "V3-STREAM-A/P1/BINARY_REGISTER.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["p1_outcome"] != "MKR2_ADMISSION_CANDIDATE":
            continue
        m = set(r["memberships"])
        if "C15_V7_CANDIDATE" in m:
            continue                                       # route B
        pop.append(r)

    stage = Path(a.stage)
    out_rows, used_ids, invalid = [], set(), []
    for r in sorted(pop, key=lambda x: x["sha256"]):
        h = r["sha256"]
        data = (Path(a.cas) / h[:2] / h).read_bytes()
        if sha(data) != h:
            raise SystemExit(f"{h}: cache bytes do not hash to the identity")
        holds, prov = [], {}
        m = set(r["memberships"])
        src_kind = "C13" if "C13_PUBLIC_SOURCE_ACQUISITION" in m else "C5" if "C5_WORKING_STORE_PRESERVATION" in m else "C14_ONLY"
        a2, ch, ms, i11, c3 = acq02.get(h), chain.get(h), master.get(h), c11.get(h), c13.get(h)
        i9 = next((x for x in c9 if h in (x.get("held_copies") or "")), None)
        # ---- metadata from registers
        title = number = issue = authority = url = retrieved = None
        doc_type, source, note = "notification", "archive", []
        if a2:
            title, number, issue, url = a2["short_title_as_printed"], a2["instrument"], iso(a2["instrument_date"]), a2["url"]
            prov.update(title="crawler", number="crawler", issue_date="crawler")
        elif ch:
            title, number, issue = ch["short_title_as_printed"], ch["instrument"], iso(ch["instrument_date"])
            prov.update(title="crawler", number="crawler", issue_date="crawler")
        if i9:
            number = number or (i9.get("instrument_number") or None)
            authority = i9.get("issuing_authority") or None
            if not title:
                title = re.sub(r"\s*\((as recorded|title as printed).*$", "", i9.get("exact_legal_title") or "").strip() or None
                prov["title"] = "crawler"
                note.append("title from C9 instrument_records (as recorded)")
            issue = issue or iso(i9.get("instrument_date"))
            fam = (i9.get("family") or "").lower()
            if "act" in (i9.get("exact_legal_title") or "").lower() and "rules" not in fam:
                doc_type = "act"
        if ms:
            title = title or ms.get("title")
            authority = authority or ms.get("authority") or None
            issue = issue or iso(ms.get("publication_date"))
            if not url and (ms.get("source_url") or "").startswith("http"):
                url = ms["source_url"]
            if ms.get("publication_type") == "ACT" or (ms.get("title") or "").lower().startswith(("the army (amendment) act", "army (amendment) act")):
                doc_type = "act"
        if i11 and not url and (i11.get("source_url") or "").startswith("http"):
            url = i11["source_url"]
        if not url and h in srcrec:
            fn, s, url = srcrec[h]
            retrieved = f"{iso(s.get('retrieved_on'))}T00:00:00+00:00" if iso(s.get("retrieved_on")) else None
            note.append(f"source_url from PILOT-01/sources/{fn} {s.get('source_id') or ''} (record names this sha256;"
                        f" retrieved_at is its retrieval date, time not recorded)")
            others = sorted(url_shas.get(url, set()) - {h})
            if others:
                note.append("the same URL is recorded for a variant copy " + ", ".join(o[:12] for o in others)
                            + " (served bytes differ between retrievals)")
        if not url and h in pin:
            url = pin[h]["url"]
            note.append("source_url is a byte-identity locator (C13 PR pin check: md5 and size of the public file equal"
                        " this copy); the held copy's own download is not documented")
        if c3:
            source = "egazette" if "egazette" in c3["host"] else "sci" if "supreme-court" in c3["host"] else "hc" if "high-court" in c3["host"] else "archive"
            url, retrieved = c3["final_url"] or c3["requested_url"], c3["retrieved_at"]
            title = title or c3["description"]
            prov["title"] = "crawler"
            if c3["group"] != "G5":
                note.append("title from the C13 acquisition register's description (not as printed; verify)")
            doc_type = "judgment" if c3["group"] == "G5" else "notification"
            if c3["access_eligibility"].startswith("HOLD"):
                holds.append("C13_HOLD_MARKING_TERM_FOUND")
            if c3["integrity"].startswith("PIN_MISMATCH"):
                ic = idchecks.get(h)
                if ic and ic["disposition"] == "IDENTITY_CONFIRMED_GAZETTE_ISSUE":
                    title, number, issue, authority = ic["title_as_printed"], ic["number"], ic["issue_date"], ic["issuing_authority"]
                    prov.update(title="llm", number="llm", issue_date="llm")
                    note[:] = [x for x in note if not x.startswith("title from the C13 acquisition register")]
                    note.append(f"identity confirmed by review (ROUTE_A_IDENTITY_CHECKS.json): printed Gazette id "
                                f"{ic['printed_gazette_id']} equals the locator; the C13 md5/size pin mismatch is a different "
                                f"rendition of the same issue. Title, number and date as printed. {ic['register_title_correction']}")
                else:
                    holds.append("C13_DOWNLOAD_PIN_MISMATCH_IDENTITY_CHECK_OUTSTANDING")
        if not url:
            holds.append("NO_EXACT_SOURCE_URL")
        # ---- text (pipeline rules)
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            pages = [page_text(pg)[0] for pg in pdf]
        n = len(pages)
        empty = [i + 1 for i, t in enumerate(pages) if len(re.sub(r"\s", "", t)) < MIN_CHARS_PER_PAGE]
        needs_ocr = n == 0 or len(empty) / n > OCR_SHARE
        marking = MARKING.search("\n".join(pages[:2]))
        if marking:
            holds.append("PRINTED_ACCESS_MARKING")
        ocr_doc = pocr.get(h) if needs_ocr else None
        ocr_pages_text = None
        if ocr_doc:
            otext = (Path(a.page_ocr_dir) / ocr_doc["page_ocr_sha256"][:2] / f"{ocr_doc['page_ocr_sha256']}.txt").read_bytes()
            if sha(otext) != ocr_doc["page_ocr_sha256"] or ocr_doc["pages"] != n or ocr_doc["failed_pages"]:
                raise SystemExit(f"{h}: page OCR does not re-hash, cover every page, or has failed pages")
            ocr_pages_text = re.split(r"^\[\[page \d+\]\]\n", otext.decode("utf-8"), flags=re.M)[1:]
            if not marking:
                marking = MARKING.search("\n".join(ocr_pages_text[:2]))
                if marking:
                    holds.append("PRINTED_ACCESS_MARKING")
            if ocr_doc["low_confidence_pages"]:
                holds.append("OCR_LOW_CONFIDENCE_REVIEW")
            note.append(f"text by targeted page OCR (image_ocr.py pages; configuration in IMAGE_OCR_SUMMARY.json): no usable "
                        f"text layer on {len(empty)} of {n} pages; mean confidence {ocr_doc['mean_page_confidence']}")
            needs_ocr = False
        if needs_ocr:
            holds.append("NEEDS_OCR_NOT_SERVED")
        jf = None
        if doc_type == "judgment":
            # the C13 description is '<court> <decision date> <index title>' from the source system's own index
            # (eCourts / e-SCR via the AWS Open Data mirror), the convention MKR-1's HC/SC records use
            dm = cm.INDEX_DESCRIPTION.match((c3 or {}).get("description") or "")
            if dm and url:
                is_sc = dm.group(1) == "Supreme Court of India"
                ix = cm.ecourts_index_fields(dm.group(3).strip(), url, is_sc)
                jf = {"court": dm.group(1), "title": dm.group(3).strip(), "issue_date": dm.group(2), **ix,
                      "neutral": cm.neutral_citation("[[page 1]]\n" + (pages[0] if pages else ""))}
                if ix["key_date"] and ix["key_date"] != dm.group(2):
                    note.append(f"index decision date {dm.group(2)} differs from the object key's date {ix['key_date']}; issue_date left null")
                    jf["issue_date"] = None
                title, issue, authority, source = jf["title"], jf["issue_date"], jf["court"], ("sci" if is_sc else "hc")
                prov.update(title="crawler", issue_date="crawler")
                note.append("title, court and decision date are the source system's index fields (as carried in the C13 "
                            "acquisition register's description); judges and outcome not parsed")
            else:
                holds.append("JUDGMENT_COVER_METADATA_PENDING")   # no index fields: judgment fields not yet parsed
        year = (issue or "0000")[:4]
        base = {"C13": "c13-" + slug(c3["target_id"].removeprefix("C13-")) if c3 else None,
                "C5": slug(f"{doc_type}-{title or ''}-{number or ''}" + (f"-{year}" if issue else ""), 100) if title else None}.get(src_kind) \
               or f"mkr2-{h[:16]}"
        did = base if base not in used_ids else f"{base}-{h[:8]}"
        used_ids.add(did)
        raw_path = f"data/raw/{source}/{year}/{h}.pdf"
        text = "\n".join(f"[[page {i + 1}]]\n{t}\n" for i, t in enumerate(ocr_pages_text if ocr_pages_text is not None else pages))
        meta = {
            "schema_version": "0.2.0", "doc_id": did, "doc_type": doc_type, "title": title or "(untitled; see curation_note)",
            "number": number, "issuing_authority": authority, "issue_date": issue, "effective_date": None,
            "status": "unknown", "status_note": None, "source": source, "source_url": url,
            "source_aliases": [], "retrieved_at": retrieved or "2026-11-24T00:00:00+00:00", "sha256": h,
            "raw_path": raw_path, "mime_type": "application/pdf", "page_count": n,
            "access_marking": marking.group(1) if marking else None,
            "text_method": None if needs_ocr else ("ocr" if ocr_doc else "pdf_text"),
            "ocr_confidence": ocr_doc["mean_page_confidence"] if ocr_doc else None,
            "ocr_low_confidence_pages": ocr_doc["low_confidence_pages"] if ocr_doc else [],
            "text_path": None if needs_ocr else f"data/text/{did}.txt", "text_quality": None if needs_ocr else "ok",
            "needs_ocr": needs_ocr, "pages_without_text": empty, "relations": [],
            "field_provenance": {k: v for k, v in prov.items() if k in ("title", "number", "issue_date")},
            "language": "en", "parent_doc_id": None, "original_filename": None,
            "curation_note": " ".join([CURATION] + note + [f"preserved at {pres.get(h)}" if pres.get(h) else ""]).strip(),
        }
        if not retrieved:
            meta["curation_note"] += " retrieved_at is the C12 preservation date (the register gives no download time)."
        if doc_type == "judgment":
            meta.update(court=None, bench=None, case_numbers=[], neutral_citation=None, reported_citations=[],
                        parties={"petitioner": [], "respondent": []}, judges=[], outcome=None,
                        statutes_cited=[], cases_cited=[], topics=[])
            if jf:
                meta.update(court=jf["court"], case_numbers=jf["case_numbers"], parties=jf["parties"],
                            neutral_citation=jf["neutral"], number=jf["case_numbers"][0] if jf["case_numbers"] else jf["neutral"],
                            source_record=jf["source_record"], language="en")
                meta["field_provenance"].update(court="crawler", **({"case_numbers": "rule", "parties": "rule"} if jf["case_numbers"] or jf["parties"]["petitioner"] else {}),
                                                **({"neutral_citation": "rule"} if jf["neutral"] else {}))
        tb = text.encode("utf-8")
        if not url:   # no record is staged with an invented URL: register row only
            out_rows.append({"sha256": h, "doc_id": did, "source_population": src_kind, "doc_type": doc_type,
                             "raw_path": None, "preservation_path": pres.get(h), "pages": n, "pages_without_text": len(empty),
                             "text_sha256": None, "meta_sha256": None, "holds": sorted(set(holds)), "route_a_outcome": "HELD",
                             "metadata_registers": []})
            continue
        errs = sorted(f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in validator.iter_errors(meta))
        if errs:
            invalid.append({"doc_id": did, "errors": errs[:5]})
        (stage / "data/meta").mkdir(parents=True, exist_ok=True)
        (stage / "data/meta" / f"{did}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if not needs_ocr:
            (stage / "data/text").mkdir(parents=True, exist_ok=True)
            (stage / "data/text" / f"{did}.txt").write_bytes(tb)
        out_rows.append({"sha256": h, "doc_id": did, "source_population": src_kind, "doc_type": doc_type,
                         "raw_path": raw_path, "preservation_path": pres.get(h), "pages": n, "pages_without_text": len(empty),
                         "text_sha256": None if needs_ocr else sha(tb), "meta_sha256": sha((stage / "data/meta" / f"{did}.json").read_bytes()),
                         "holds": sorted(set(holds)), "route_a_outcome": "HELD" if holds else "READY_FOR_STAGING",
                         "metadata_registers": [n_ for n_, v in (("ACQ-02", a2), ("ARMY-RULES-CHAIN-01", ch), ("C9", i9),
                                                                   ("AUTH-LEDGER", ms), ("C13-A7", c3)) if v]})
    Path(a.register).write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in out_rows), encoding="utf-8")
    summary = {"records": len(out_rows), "ready": sum(1 for x in out_rows if not x["holds"]),
               "held": sum(1 for x in out_rows if x["holds"]), "invalid": invalid}
    from collections import Counter
    summary["holds"] = dict(Counter(hd for x in out_rows for hd in x["holds"]))
    summary["by_population"] = dict(Counter((x["source_population"], x["route_a_outcome"]) for x in out_rows).items().__iter__()) if False else \
        {f"{k[0]}|{k[1]}": v for k, v in Counter((x["source_population"], x["route_a_outcome"]) for x in out_rows).items()}
    print(json.dumps(summary, indent=1))
    return 1 if invalid else 0


if __name__ == "__main__":
    raise SystemExit(main())
