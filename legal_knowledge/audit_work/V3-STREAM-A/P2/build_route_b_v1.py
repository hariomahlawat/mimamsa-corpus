"""V3 Stream A, P2 (design section 1a): canonical v1 records for the route B copies that hold an eligible C16 admission.

`release.source_accounting` serves an eligible C16 copy only when a v1 record exists for the same (doc_id, sha256).
This builds that record, in the established schema (schema/document.schema.json, v0.2.0), for exactly the copies whose
final route B decision is ADMITTED_AS_PRIMARY. Nothing else gets a record.

Sources, in order, and nothing else:
  * text: the route B derivative itself (the G06-verified page-format text), re-hashed against the register;
  * AFT: rules-only cover-page parsing of that text (cover_metadata.aft_cover);
  * HC and SC: the source system's own index fields carried in the v7 record (title, court, decision date), the
    convention MKR-1's HC/SC records use; the CNR and bench come from the source system's object key;
  * statutes_cited: the pipeline's own statute-reference rule (pipeline.judgments.statute_refs);
  * retrieved_at: no retrieval time was recorded for C14. The value is the commit date of the C14 git record that
    first names the HF revision holding the copy, so it is an upper bound; the curation note says so.
No field is inferred from a file name. What the rules cannot fill stays null or empty, with a reason code. Status is
`unknown`; no legal status, relation or authority is asserted. Every record validates against the schema; the run
fails on any invalid record.

    python -I build_route_b_v1.py --repo <repo> --register <ROUTE_B_REGISTER.jsonl> --stage <route B stage>
        --v7-records <records.jsonl> --revision-dates <C14_REVISION_RECORD_DATES.json> --out <dir> --summary <json> [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

CURATION = ("V3 Stream A route B v1 record (MKR-2 admission, eligible C16 admission in generation {gen}). "
            "T0_RESEARCH_ONLY; legal applicability not established.")
RULE = "V3A-ROUTE-B-V1/1.0"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build(a) -> tuple[dict[str, bytes], dict]:
    repo = Path(a.repo)
    sys.path[:0] = [str(repo), str(Path(__file__).resolve().parent)]
    import jsonschema
    from pipeline.extract import MIN_CHARS_PER_PAGE
    from pipeline.judgments import statute_refs
    import cover_metadata as cm

    schema = json.loads((repo / "schema/document.schema.json").read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
    report = json.loads((Path(a.register).parent / "ROUTE_B_REPORT.json").read_text(encoding="utf-8"))
    gen = report["corpus_generation_id"]
    reg = [json.loads(l) for l in open(a.register, encoding="utf-8")]
    elig = {r["sha256"]: r for r in reg if r["final_decision"] == "ADMITTED_AS_PRIMARY"}
    v7 = {}
    for l in open(a.v7_records, encoding="utf-8"):
        d = json.loads(l)
        if d["original_sha256"] in elig:
            v7[d["original_sha256"]] = d
    revdates = json.loads(Path(a.revision_dates).read_text(encoding="utf-8"))["revisions"]
    idents = {}
    for l in open(Path(a.stage) / "exchange" / "identities.jsonl", encoding="utf-8"):
        x = json.loads(l)
        idents[x["source_copy"]["sha256"]] = x
    pocr = {}
    if getattr(a, "page_ocr", None):
        for l in open(a.page_ocr, encoding="utf-8"):
            x = json.loads(l)
            pocr[x["copy_sha256"]] = x

    files, rows, invalid = {}, [], []
    for h, r in sorted(elig.items(), key=lambda x: x[1]["doc_id"]):
        d = v7[h]
        did = r["doc_id"]
        text = (Path(a.stage) / f"derivatives/{h[:2]}/{h}.txt").read_bytes()
        if sha(text) != r["derivative_sha256"]:
            raise SystemExit(f"{did}: derivative bytes differ from the register")
        # text method from the identity's derivatives; the page-OCR derivative replaces an unreadable native layer
        ders = idents[h]["text_derivatives"]
        methods = set(ders[0]["methods"]) if ders else set()
        text_method = "mixed" if methods >= {"NATIVE_TEXT_LAYER", "OCR_PAGE_IMAGE"} else "ocr" if "OCR_PAGE_IMAGE" in methods else "pdf_text"
        ocr_conf, ocr_low, text_note = None, [], None
        if r.get("readable_text") == "PAGE_OCR":
            po = r["page_ocr_sha256"]
            text = (Path(a.stage) / f"page_ocr/{po[:2]}/{po}.txt").read_bytes()
            if sha(text) != po or po not in {x["derivative_text_sha256"] for x in ders}:
                raise SystemExit(f"{did}: page-OCR text does not match the identity")
            text_method, ocr_conf, ocr_low = "ocr", pocr[h]["mean_page_confidence"], pocr[h]["low_confidence_pages"]
            text_note = (f"Text is the 300-dpi page OCR (Tesseract eng, mean confidence {ocr_conf}): the PDF's own text layer "
                         "is unreadable (font encoding). OCR text is search-only.")
        elif text_method != "pdf_text":
            text_note = ("Text includes OCR of page images (" + ("the scanning software's invisible OCR layer"
                         if (ders[0]["ocr_config"] or {}).get("engine") == "pdf-producer-ocr-layer" else
                         "C14 Tesseract eng OCR, confidence not recorded") + "). OCR text is search-only.")
        t = text.decode("utf-8")
        pages = re.split(r"^\[\[page \d+\]\]\n", t, flags=re.M)[1:]
        empty = [i + 1 for i, p in enumerate(pages) if len(re.sub(r"\s", "", p)) < MIN_CHARS_PER_PAGE]
        rev = d["hf_revision"]
        rd = revdates[rev]
        url = d["source_url"]
        prov: dict[str, str] = {}
        flags: list[str] = []
        notes = [CURATION.format(gen=gen)]
        if did.startswith("aft-"):
            c = cm.aft_cover(t)
            flags = c["flags"]
            source, court, bench = "aft", c["court"], c["bench"]
            if not court:
                court, bench = "Armed Forces Tribunal", "AFT Regional Bench Guwahati"
                prov.update(court="crawler", bench="crawler")
                notes.append("Court and bench from the carrier (the Regional Bench's own site): no printed heading found.")
            case_numbers, judges, parties = c["case_numbers"], c["judges"], c["parties"]
            issue, outcome = c["issue_date"], c["outcome"]
            pet, resp = (parties["petitioner"] or [None])[0], (parties["respondent"] or [None])[0]
            title = " ".join(x for x in [case_numbers[0] if case_numbers else None,
                                          f"{pet} v. {resp}" if pet and resp else pet or resp] if x) or "(untitled; see curation_note)"
            notes.append("Title composed from the printed case number and parties (the cover has no title line). "
                         f"Cover fields by rules {RULE}; date basis {c['issue_date_basis'] or 'none'}"
                         + (f"; gaps: {', '.join(flags)}" if flags else "") + ".")
            source_record = {"system": "aftrbghy.nic.in", "record_id": d["doc_id"], "collection": "judgement",
                             "act_id": None, "handle": None, "listing_raw_path": None}
            neutral, reported, language = None, [], "en"
            doc_type = "judgment" if c["printed_heading"] == "judgment" else "order"
            authority = "AFT Regional Bench Guwahati" if bench == "AFT Regional Bench Guwahati" else court
        else:
            is_sc = did.startswith("sc-")
            source = "sci" if is_sc else "hc"
            court = d["court_metadata"]
            title = (d["title_metadata"] or "").strip() or "(untitled; see curation_note)"
            issue = d["decision_date_metadata"]
            prov.update(title="crawler", issue_date="crawler", court="crawler")
            ix = cm.ecourts_index_fields(title, url, is_sc)
            case_numbers, parties, source_record, bench = ix["case_numbers"], ix["parties"], ix["source_record"], None
            neutral = cm.neutral_citation(t) if is_sc else None
            if neutral:
                prov["neutral_citation"] = "rule"
            if not is_sc:
                prov.update(parties="rule", case_numbers="rule")
                if ix["key_date"] and issue and ix["key_date"] != issue:
                    notes.append(f"issue_date left null: the index decision date {issue} and the object key's date "
                                 f"{ix['key_date']} disagree.")
                    issue = None
                    prov.pop("issue_date", None)
            reported, judges, outcome, language = [], [], None, "en"
            doc_type, authority = "judgment", court
            notes.append("Title, court and decision date are the source system's own index fields (eCourts / e-SCR via "
                         "the AWS Open Data mirror, recorded as third-party archival facsimile); judges and outcome not parsed.")
        if text_note:
            notes.append(text_note)
        statutes, _ = statute_refs(t, lambda *_: False)
        notes.append(f"Original preserved on HF at revision {rev}. retrieved_at is an upper bound: the commit date of the "
                     f"C14 git record {rd['commit'][:12]} that first names that revision; the download time was not recorded.")
        year = (issue or "0000")[:4]
        meta = {
            "schema_version": "0.2.0", "doc_id": did, "doc_type": doc_type, "title": title,
            "number": case_numbers[0] if case_numbers else neutral, "issuing_authority": authority,
            "issue_date": issue, "effective_date": None, "status": "unknown", "status_note": None, "status_as_of": None,
            "source": source, "source_url": url, "source_aliases": [], "retrieved_at": rd["date"], "sha256": h,
            "raw_path": f"data/raw/{source}/{year}/{h}.pdf", "mime_type": "application/pdf", "page_count": len(pages),
            "access_marking": None, "text_method": text_method, "ocr_confidence": ocr_conf, "ocr_low_confidence_pages": ocr_low,
            "relations": [], "field_provenance": prov,
            "court": court, "bench": bench, "case_numbers": case_numbers, "neutral_citation": neutral,
            "reported_citations": reported, "parties": parties, "judges": judges, "outcome": outcome,
            "statutes_cited": statutes, "cases_cited": [], "topics": [],
            "language": language, "parent_doc_id": None, "original_filename": None, "source_record": source_record,
            "text_path": f"data/text/{did}.txt", "text_quality": "ok", "needs_ocr": False, "pages_without_text": empty,
            "curation_note": " ".join(notes),
        }
        errs = sorted(f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in validator.iter_errors(meta))
        if errs:
            invalid.append({"doc_id": did, "errors": errs[:5]})
        mb = (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        files[f"data/meta/{did}.json"] = mb
        files[f"data/text/{did}.txt"] = text
        rows.append({"doc_id": did, "sha256": h, "source": source, "doc_type": doc_type, "meta_sha256": sha(mb),
                     "text_sha256": sha(text), "text_method": text_method, "raw_path": meta["raw_path"], "hf_revision": rev, "gaps": flags,
                     "filled": sorted(k for k in ("issue_date", "number", "court", "bench", "outcome")
                                      if meta[k]) + [k for k in ("case_numbers", "judges", "statutes_cited") if meta[k]]
                     + (["parties"] if meta["parties"]["petitioner"] and meta["parties"]["respondent"] else [])})
    by = Counter(r["source"] for r in rows)
    fill = {s: dict(Counter(f for r in rows if r["source"] == s for f in r["filled"])) for s in by}
    gaps = dict(Counter(g.split(":")[0] for r in rows for g in r["gaps"]))
    summary = {"record_kind": "v3_streamA_route_b_v1_records", "rule": RULE, "corpus_generation_id": gen,
               "records": len(rows), "by_source": dict(by), "fields_filled_by_source": fill, "aft_cover_gaps": gaps,
               "invalid": invalid, "files_sha256": sha("".join(f"{k} {sha(v)}\n" for k, v in sorted(files.items())).encode()),
               "rows": rows}
    return files, summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "register", "stage", "v7-records", "revision-dates", "out", "summary"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--page-ocr", help="P2/PAGE_OCR_REGISTER.jsonl (confidence of the page-OCR texts)")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    files, summary = build(a)
    out = Path(a.out)
    if a.check:
        differs = [k for k, v in files.items() if not (out / k).is_file() or (out / k).read_bytes() != v]
        print(json.dumps({"check": "OK" if not differs else "DIFFERS", "differs": differs[:10]}))
        return 1 if differs else 0
    for k, v in files.items():
        (out / k).parent.mkdir(parents=True, exist_ok=True)
        (out / k).write_bytes(v)
    Path(a.summary).write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=1))
    return 1 if summary["invalid"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
