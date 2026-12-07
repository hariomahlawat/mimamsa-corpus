"""India Code (indiacode.gov.in public REST API) scoped acquisition for C3. Same API route as crawler/indiacode.py.

For each target: title search in the ACT collection, choose the CENTRAL record whose title equals the target (else record the
candidates and stop that item), read the record's metadata and ORIGINAL bundle, download the English PDF, hash it, and check
identity from the PDF's own first-page text (title words, year) plus the record metadata. Nothing is inferred from file names.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import acq_fetch as A

HERE = Path(__file__).parent
CONFIG = HERE.parents[3] / "config" / "sources.yaml"
BASE = "https://indiacode.gov.in/server/api"
import os
TEXT_DIR = Path(os.environ.get("MIMAMSA_ACQ_TEXT", "./acq_text"))

TARGETS = [
    ("GS-0007", "Army (Amendment) Act, 1992", 1992),
    ("GS-0008", "Territorial Army Act, 1948", 1948),
    ("GS-0013", "Reserve and Auxiliary Air Forces Act, 1952", 1952),
    ("GS-0020", "Inter-Services Organisations (Command, Control and Discipline) Act, 2023", 2023),
    ("GS-0037", "General Clauses Act, 1897", 1897),
    ("GS-0039", "Armed Forces (Special Powers) Act, 1958", 1958),
    ("GS-0040", "Armed Forces (Jammu and Kashmir) Special Powers Act, 1990", 1990),
    ("GS-0041", "Official Secrets Act, 1923", 1923),
    ("GS-0042", "Right to Information Act, 2005", 2005),
    ("GS-0043", "Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013", 2013),
    ("GS-0044", "Protection of Human Rights Act, 1993", 1993),
    ("GS-0045", "Prevention of Corruption Act, 1988", 1988),
    ("GS-0046", "Rights of Persons with Disabilities Act, 2016", 2016),
    ("GS-0047", "Cantonments Act, 2006", 2006),
    ("GS-0048", "Indian Soldiers (Litigation) Act, 1925", 1925),
    ("GS-0049", "Works of Defence Act, 1903", 1903),
    ("GS-0050", "Manoeuvres, Field Firing and Artillery Practice Act, 1938", 1938),
    ("GS-0051", "National Cadet Corps Act, 1948", 1948),
    ("GS-0060", "Pensions Act, 1871", 1871),
    ("GS-0070", "Indian Army Act, 1911", 1911),
    ("GS-0071", "Indian Air Force Act, 1932", 1932),
    ("GS-0072", "Navy (Discipline) Act, 1934", 1934),
    ("GS-0074", "Code of Criminal Procedure, 1898", 1898),
]


def norm(s):
    s = re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
    return re.sub(r"^the ", "", s)


def md(item, key):
    v = (item.get("metadata") or {}).get(key) or []
    return v[0].get("value") if v else None


def pdf_text(path: Path, pages=3) -> str:
    out = subprocess.run(["pdftotext", "-f", "1", "-l", str(pages), "-layout", str(path), "-"], capture_output=True, timeout=120)
    return out.stdout.decode("utf-8", "replace")


def main(only=None):
    fx = A.Fetcher(CONFIG, HERE / "request_log.csv")
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    manifest, notes = [], []
    for gid, title, year in TARGETS:
        if only and gid not in only:
            continue
        row = {"golden_id": gid, "wanted": title, "source": "indiacode.gov.in REST API"}
        try:
            q = f'dc.identifier.collection:ACT AND dc.title:"{re.sub(chr(94), "", title)}"'
            st, h, b = fx.get(f"{BASE}/discover/search/objects?query={urllib.parse.quote(q)}&size=20", f"{gid} title search")
            objs = json.loads(b)["_embedded"]["searchResult"].get("_embedded", {}).get("objects", [])
            recs = [o["_embedded"]["indexableObject"] for o in objs]
            hits = [r for r in recs if norm(r.get("name")) == norm(title)]
            cen = [r for r in hits if (md(r, "dc.identifier.state_name") or "").upper() == "CENTRAL"]
            hits = cen or hits
            if len(hits) != 1:
                row.update(result="NOT_OBTAINED", reason=f"{len(hits)} exact-title matches among {len(recs)} search results",
                           candidates=[(r.get("name"), md(r, "dc.identifier.state_name"), r["uuid"]) for r in (hits or recs)[:8]])
                manifest.append(row)
                continue
            rec = hits[0]
            uuid = rec["uuid"]
            row["record"] = {"uuid": uuid, "title": md(rec, "dc.title") or rec.get("name"), "act_number": md(rec, "dc.identifier.act_number"),
                             "act_year": md(rec, "dc.date.act_year"), "enact_date": md(rec, "dc.date.enact_date"),
                             "enforcement_date": md(rec, "dc.date.enforcement_date"), "repealed": md(rec, "dc.identifier.repealed"),
                             "ministry": md(rec, "dc.identifier.ministry_name"), "state": md(rec, "dc.identifier.state_name")}
            st, h, b = fx.get(f"{BASE}/core/items/{uuid}/bundles?embed=bitstreams&size=20", f"{gid} file list")
            files = []
            for bundle in json.loads(b).get("_embedded", {}).get("bundles", []):
                if bundle.get("name") != "ORIGINAL":
                    continue
                for bs in bundle.get("_embedded", {}).get("bitstreams", {}).get("_embedded", {}).get("bitstreams", []):
                    cs = bs.get("checkSum") or {}
                    files.append({"url": bs["_links"]["content"]["href"], "name": bs.get("name"), "size": bs.get("sizeBytes"),
                                  "md5": cs.get("value") if cs.get("checkSumAlgorithm") == "MD5" else None})
            if not files:
                row.update(result="NOT_OBTAINED", reason="record has no ORIGINAL file")
                manifest.append(row)
                continue
            # English PDF: India Code names English a<year>-<no>.pdf; the language is confirmed below from the text itself
            en = [f for f in files if (f["name"] or "").lower().startswith("a")] or files
            f0 = en[0]
            retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
            st, h, body = fx.get(f0["url"], f"{gid} PDF download", accept="application/pdf")
            if st != 200 or not body.startswith(b"%PDF"):
                row.update(result="NOT_OBTAINED", reason=f"download status {st}, not a PDF" )
                manifest.append(row)
                continue
            sha, p = fx.save(body)
            md5ok = (hashlib.md5(body).hexdigest() == f0["md5"]) if f0["md5"] else None
            txt = pdf_text(p)
            (TEXT_DIR / f"{sha}.first3pages.txt").write_text(txt, encoding="utf-8")
            low = norm(txt)
            core = re.sub(r",?\s*\d{4}$", "", norm(title))
            words_ok = all(w in low for w in core.split() if len(w) > 2)
            year_ok = str(year) in txt
            ascii_ratio = sum(c.isascii() for c in txt) / max(len(txt), 1)
            ident = "VERIFIED_FROM_OWN_TEXT" if (words_ok and year_ok and len(txt) > 200) else "UNVERIFIED"
            row.update(result="OBTAINED", source_url=f0["url"], sha256=sha, bytes=len(body), retrieved_at=retrieved, file_name_not_used_for_identity=f0["name"],
                       server_md5_matches=md5ok, identity_status=ident,
                       identity_evidence={"title_words_in_pdf_first_3_pages": words_ok, "year_in_pdf_text": year_ok, "pdf_text_chars_first_3_pages": len(txt),
                                          "latin_ratio": round(ascii_ratio, 2), "record_title_equals_target": True},
                       other_files_in_record=[x["name"] for x in files if x is not f0])
        except A.Refused as e:
            row.update(result="NOT_OBTAINED", reason=f"refused: {e}")
        except Exception as e:
            row.update(result="NOT_OBTAINED", reason=f"error: {type(e).__name__}: {str(e)[:160]}")
        manifest.append(row)
        print(gid, row.get("result"), row.get("identity_status") or row.get("reason"))
    out = HERE / "manifest_indiacode.json"
    old = json.loads(out.read_text()) if out.exists() else []
    keep = {r["golden_id"]: r for r in old}
    keep.update({r["golden_id"]: r for r in manifest})
    out.write_text(json.dumps(sorted(keep.values(), key=lambda r: r["golden_id"]), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
