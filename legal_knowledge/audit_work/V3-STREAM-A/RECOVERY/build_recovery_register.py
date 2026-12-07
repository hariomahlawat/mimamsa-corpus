"""Recovery register for the 34 Delhi High Court PDF originals truncated at source in the MKR-2 corrected build.

Read-only over the build tree and the content-addressed HF caches. The only network access is an optional
metadata-only phase (--head): at most ONE HTTP HEAD per recorded source_url, on the recorded host only, at most one
request every 2 seconds, descriptive User-Agent without personal data, no body downloaded.

Usage (from any directory; Python 3.11, the data venv, isolated mode):

    python -I build_recovery_register.py --build <BUILD> --scratch <SCRATCH> [--extra-cas <SCRATCH>/v3exec/hfcache/cas]
                                         [--head | --head-evidence <file>]

  <BUILD>   the MKR-2 build root (holds cache/ and corrected-r3/build/<build id>/)
  <SCRATCH> scratch root; working files go to <SCRATCH>/v3exec/recovery

Outputs (next to this script): TRUNCATED_RECOVERY_REGISTER.jsonl. Local paths in the output are written as
placeholders (<BUILD>, <SCRATCH>, <REPO>). With --head the raw HEAD evidence is also saved to
<SCRATCH>/v3exec/recovery/head_evidence.json so later runs can reuse it with --head-evidence (no new requests).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

sys.dont_write_bytecode = True            # never write __pycache__ into app/

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 4))
BUILD_ID = "B-20261208-mkr2c-78d21136"
REVISION = "2a9eeef413b85f845af8b34748a2db59d4754906"
RULE_PATH = os.path.join(REPO, "app", "kbuild", "mimamsa_kbuild", "pdf_completeness.py")
MIRROR_HOST = "indian-high-court-judgments.s3.ap-south-1.amazonaws.com"
USER_AGENT = "MimamsaCorpusRecoveryCheck/1.0 (metadata-only HEAD; offline legal research corpus integrity audit)"
MIN_DELAY = 2.0
HEAD_PREFIX = 8192

OFFICIAL_PORTALS = [
    {"name": "High Court of Delhi judgment search", "url": "https://delhihighcourt.nic.in/",
     "lookup": "case type + number + year, or CNR; judgment/order date"},
    {"name": "eCourts High Court services (CNR search)", "url": "https://hcservices.ecourts.gov.in/",
     "lookup": "CNR"},
    {"name": "eCourts judgments portal (source copied by the AWS mirror)", "url": "https://judgments.ecourts.gov.in/",
     "lookup": "court + case number / CNR + date"},
]
OFFICIAL_ACCESS_NOTE = ("Per project records (crawler/opendata.py docstring; config/sources.yaml phase-4 note) the courts' "
                        "own judgment searches are CAPTCHA-gated and are not on the crawler allow-list. Not re-checked "
                        "in this run (no request to any host other than the recorded mirror URL).")


def load_rule():
    """Execute the F-2 rule module from source without importing the package (no bytecode written to app/)."""
    src = open(RULE_PATH, "rb").read()
    ns: dict = {"__name__": "pdf_completeness_f2"}
    exec(compile(src, RULE_PATH, "exec"), ns)
    return ns["classify"], hashlib.sha256(src).hexdigest()


class Store:
    def __init__(self, build: str, extra_cas: list[str]):
        self.cas = [os.path.join(build, "cache", "cas")] + extra_cas
        root = os.path.join(build, "cache", "index")
        hits = [os.path.join(root, d, REVISION + ".json") for d in sorted(os.listdir(root))
                if os.path.exists(os.path.join(root, d, REVISION + ".json"))]
        if len(hits) != 1:
            raise SystemExit(f"expected exactly one cache index for revision {REVISION}, found {len(hits)}")
        self.idx = json.load(open(hits[0], encoding="utf-8"))

    def path_for_sha(self, sha: str) -> str | None:
        for c in self.cas:
            p = os.path.join(c, sha[:2], sha)
            if os.path.exists(p):
                return p
        return None

    def blob(self, repo_path: str) -> bytes | None:
        e = self.idx.get(repo_path)
        if not e:
            return None
        p = self.path_for_sha(e["sha256"])
        if not p:
            return None
        data = open(p, "rb").read()
        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            raise RuntimeError(f"CAS blob hash mismatch for {repo_path}")
        return data

    def csv_rows(self, repo_path: str) -> list[dict]:
        b = self.blob(repo_path)
        return list(csv.DictReader(io.StringIO(b.decode("utf-8")))) if b else []


def pdfium_pages_and_text(data: bytes) -> tuple[int | None, list[str] | None, str | None]:
    import pypdfium2 as pdfium
    try:
        doc = pdfium.PdfDocument(data)
    except Exception as e:                  # noqa: BLE001 - the error text is evidence
        return None, None, f"{type(e).__name__}: {e}"
    try:
        texts = []
        for i in range(len(doc)):
            tp = doc[i].get_textpage()
            texts.append(tp.get_text_range())
        return len(doc), texts, None
    finally:
        doc.close()


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def byte_range_total(data: bytes) -> int | None:
    """Size of the complete signed file from the last signature /ByteRange [a b c d] (c + d), if present."""
    ms = list(re.finditer(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", data))
    if not ms:
        return None
    a, b, c, d = (int(x) for x in ms[-1].groups())
    return c + d


def case_regex(case_number: str) -> re.Pattern | None:
    """W.P.(C)/1019/2025 -> a tolerant regex for '<type> [No.] 1019/2025' in judgment text."""
    m = re.match(r"^(?P<t>.+?)/(?P<n>\d+)/(?P<y>\d{4})$", case_number.strip())
    if not m:
        return None
    letters = [ch for ch in m.group("t") if ch.isalnum()]
    t = r"[\s\.\(\)\-]*".join(re.escape(ch) for ch in letters)
    return re.compile(t + r"[\s\.\(\)\-]*(?:NO\.?\s*)?" + m.group("n") + r"\s*(?:/|OF)\s*" + m.group("y") + r"(?!\d)", re.I)


DATE_WORDS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER",
              "NOVEMBER", "DECEMBER"]


def date_regex(iso: str) -> re.Pattern:
    y, mth, d = iso.split("-")
    mw = DATE_WORDS[int(mth) - 1]
    dd = str(int(d))
    return re.compile(rf"(?:{mw}\s*0?{dd}\s*,?\s*{y}|0?{dd}(?:st|nd|rd|th)?\s*{mw}\s*,?\s*{y}|0?{dd}[\.\-/]0?{int(mth)}[\.\-/]{y})",
                      re.I)


def find_snippet(rx: re.Pattern, text: str) -> str | None:
    m = rx.search(text or "")
    if not m:
        return None
    return re.sub(r"\s+", " ", text[max(0, m.start() - 30): m.end() + 30]).strip()


def placeholder(obj, build: str, scratch: str):
    """Replace local roots by placeholders in every string of a JSON-able object (not in the serialised text)."""
    if isinstance(obj, dict):
        return {k: placeholder(v, build, scratch) for k, v in obj.items()}
    if isinstance(obj, list):
        return [placeholder(v, build, scratch) for v in obj]
    if isinstance(obj, str):
        out = obj
        for real, ph in ((build, "<BUILD>"), (scratch, "<SCRATCH>"), (REPO, "<REPO>")):
            for form in {real, real.replace("\\", "/"), real.replace("/", "\\")}:
                out = out.replace(form, ph)
        return out
    return obj


def do_heads(urls: list[str]) -> dict:
    import httpx
    ev = {}
    last = 0.0
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=False, timeout=30.0, http2=False) as cl:
        for u in urls:
            if u in ev:
                continue
            host = httpx.URL(u).host
            if host != MIRROR_HOST:
                ev[u] = {"skipped": f"host {host} is not the recorded mirror host"}
                continue
            wait = MIN_DELAY - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
            t = datetime.now(timezone.utc).isoformat(timespec="seconds")
            last = time.monotonic()
            try:
                r = cl.head(u)
                h = r.headers
                ev[u] = {"requested_at": t, "method": "HEAD", "status": r.status_code,
                         "content_length": int(h["content-length"]) if h.get("content-length") else None,
                         "etag": h.get("etag"), "last_modified": h.get("last-modified"),
                         "content_type": h.get("content-type"), "location": h.get("location")}
            except Exception as e:          # noqa: BLE001
                ev[u] = {"requested_at": t, "method": "HEAD", "error": f"{type(e).__name__}: {e}"}
            print(f"HEAD {u} -> {ev[u].get('status', ev[u].get('error'))}", file=sys.stderr)
    return ev


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True)
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--extra-cas", action="append", default=[])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--head", action="store_true", help="send the metadata-only HEAD requests (one per URL)")
    g.add_argument("--head-evidence", help="reuse a saved head_evidence.json instead of sending requests")
    a = ap.parse_args()
    build, scratch = os.path.abspath(a.build), os.path.abspath(a.scratch)
    work = os.path.join(scratch, "v3exec", "recovery")
    os.makedirs(work, exist_ok=True)
    classify, rule_sha = load_rule()
    st = Store(build, [os.path.abspath(x) for x in a.extra_cas])
    broot = os.path.join(build, "corrected-r3", "build", BUILD_ID)
    conv = json.load(open(os.path.join(broot, "S2", "CONVERTED.json"), encoding="utf-8"))["report"]["canonical"]
    targets = [(e["doc_id"], "TRUNCATED_AT_SOURCE", e) for e in conv["completeness_flagged"]] + \
              [(e["doc_id"], "PDF_UNOPENABLE", e) for e in conv["dropped"]]
    assert len(targets) == 34, len(targets)
    bundle = os.path.join(broot, "S8", "bundle")

    # Corpus inventories ------------------------------------------------------------------------------------------
    bdocs = {}
    with open(os.path.join(bundle, "data", "documents.jsonl"), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            bdocs[d["doc_id"]] = d
    man = {r["doc_id"]: r for r in st.csv_rows("data/manifest.csv")}
    raw = {}
    for p in [k for k in st.idx if k.endswith("raw_manifest.csv")]:
        for r in st.csv_rows(p):
            raw.setdefault(r["sha256"], []).append(r)
    for p in [k for k in st.idx if k.startswith("data/manifest_additions/") and k.endswith("_manifest.csv")
              and not k.endswith("raw_manifest.csv")]:
        for r in st.csv_rows(p):
            man.setdefault(r["doc_id"], r)
    metas = {}
    for k in st.idx:
        if k.startswith("data/meta/") and k.endswith(".json"):
            metas[k[len("data/meta/"):-5]] = json.loads(st.blob(k))
    # distinct originals: sha -> local path (bundle originals and canonical raw files)
    orig_path = {}
    for fn in os.listdir(os.path.join(bundle, "originals")):
        orig_path[fn.split(".")[0]] = os.path.join(bundle, "originals", fn)
    for k, v in st.idx.items():
        if k.startswith("data/raw/"):
            p = st.path_for_sha(v["sha256"])
            if p:
                orig_path.setdefault(v["sha256"], p)
    sha_docs: dict[str, set] = {}
    for did, m in metas.items():
        if m.get("sha256"):
            sha_docs.setdefault(m["sha256"], set()).add(did)
    for did, d in bdocs.items():
        sha_docs.setdefault(d["source_copy"]["sha256"], set()).add(did)
        for s in d.get("alternate_copy_sha256") or []:
            sha_docs.setdefault(s, set()).add(did)
    heads: dict[bytes, list[str]] = {}
    for sha, p in orig_path.items():
        with open(p, "rb") as f:
            heads.setdefault(f.read(HEAD_PREFIX), []).append(sha)

    def text_of(did: str) -> str:
        b = st.blob(f"data/text/{did}.txt")
        return b.decode("utf-8", "replace") if b else ""

    def info(did: str) -> dict:
        m, d = metas.get(did, {}), bdocs.get(did, {})
        cn = m.get("case_numbers") or (d.get("judicial") or {}).get("case_numbers") or []
        return {"doc_id": did, "issue_date": m.get("issue_date") or d.get("issue_date"), "case_numbers": cn,
                "court": m.get("court") or (d.get("judicial") or {}).get("court"),
                "sha256": m.get("sha256") or (d.get("source_copy") or {}).get("sha256"),
                "in_bundle": did in bdocs,
                "bundle_completeness": (d.get("source_copy") or {}).get("completeness")}

    rows = []
    for did, kind, conv_entry in targets:
        m = metas[did]
        sha = m["sha256"]
        p = orig_path.get(sha)
        data = open(p, "rb").read()
        assert hashlib.sha256(data).hexdigest() == sha
        cls = classify(data)
        pages, ptexts, perr = pdfium_pages_and_text(data)
        mrow, rrows = man.get(did), [r for r in raw.get(sha, []) if r.get("doc_id") == did] or raw.get(sha, [])
        url = m["source_url"]
        host = re.match(r"https?://([^/]+)", url).group(1)
        case_numbers = m.get("case_numbers") or []
        cnr = (m.get("source_record") or {}).get("record_id")
        idate = m.get("issue_date")
        own_text = text_of(did)
        crx = [r for r in (case_regex(c) for c in case_numbers) if r]
        own_case_snip = next((s for s in (find_snippet(r, own_text) for r in crx) if s), None)
        own_date_snip = find_snippet(date_regex(idate), own_text) if idate else None
        row = {
            "doc_id": did, "build_reason": "PDF_TRUNCATED_AT_SOURCE" if kind == "TRUNCATED_AT_SOURCE" else "PDF_UNOPENABLE",
            "case_numbers": case_numbers, "cnr": cnr, "issue_date": idate, "title": m.get("title"),
            "court": m.get("court"), "judges": m.get("judges"),
            "sha256": sha, "md5": hashlib.md5(data).hexdigest(), "bytes": len(data),
            "recorded_bytes_raw_manifest": int(rrows[0]["bytes"]) if rrows and rrows[0].get("bytes") else None,
            "sha256_agrees": {"meta": True, "manifest": (mrow or {}).get("sha256") == sha,
                              "raw_manifest": bool(rrows) and all(r["sha256"] == sha for r in rrows),
                              "bundle": (bdocs.get(did, {}).get("source_copy") or {}).get("sha256") in (None, sha)},
            "source_url": url, "host": host,
            "host_class": "THIRD_PARTY_MIRROR (AWS Open Data indian-high-court-judgments)" if host == MIRROR_HOST
                          else "OTHER",
            "source_system": (m.get("source_record") or {}).get("system"),
            "retrieved_at": m.get("retrieved_at"),
            "f2_classification": {k: cls[k] for k in ("class", "follows", "eof_markers", "last_eof_offset",
                                                     "bytes_after_last_eof", "eof_in_last_1024")},
            "pdfium": {"pages": pages, "error": perr},
            "signature_byterange_complete_bytes": byte_range_total(data),
            "own_text_identity": {"case_number_in_text": own_case_snip, "date_in_text": own_date_snip,
                                  "text_method": m.get("text_method"), "text_quality": m.get("text_quality")},
        }
        # Candidate complete copies ------------------------------------------------------------------------------
        cands: dict[str, dict] = {}
        for s in heads.get(data[:HEAD_PREFIX], []) if len(data) >= HEAD_PREFIX else \
                [s for s, pp in orig_path.items()]:
            if s != sha:
                cands.setdefault(s, {"found_by": set()})["found_by"].add("byte_head_match")
        for odid, om in metas.items():
            if odid == did or om.get("issue_date") != idate or om.get("court") != m.get("court"):
                continue
            ocn = om.get("case_numbers") or []
            if set(ocn) & set(case_numbers):
                cands.setdefault(om.get("sha256"), {"found_by": set()})["found_by"].add("same_case_number_metadata")
            elif crx and any(r.search(text_of(odid)) for r in crx):
                cands.setdefault(om.get("sha256"), {"found_by": set()})["found_by"].add("case_number_in_text_same_date")
        for s in (bdocs.get(did, {}).get("alternate_copy_sha256") or []):
            cands.setdefault(s, {"found_by": set()})["found_by"].add("alternate_copy_sha256")
        for odid, d in bdocs.items():
            if sha in (d.get("alternate_copy_sha256") or []):
                cands.setdefault(d["source_copy"]["sha256"], {"found_by": set()})["found_by"].add("lists_target_as_alternate")
        cand_rows = []
        for s, c in cands.items():
            if not s:
                continue
            op = orig_path.get(s)
            cr = {"sha256": s, "found_by": sorted(c["found_by"]), "doc_ids": sorted(sha_docs.get(s, [])),
                  "available_locally": bool(op)}
            if op:
                od = open(op, "rb").read()
                ocls = classify(od)
                opages, otexts, oerr = pdfium_pages_and_text(od)
                is_prefix = len(od) > len(data) and od[:len(data)] == data
                cr.update({"bytes": len(od), "f2_class": ocls["class"], "eof_markers": ocls["eof_markers"],
                           "pdfium_pages": opages, "pdfium_error": oerr, "target_is_byte_prefix": is_prefix,
                           "signature_byterange_complete_bytes": byte_range_total(od)})
                if ptexts and otexts:
                    agree = [norm_text(a_) == norm_text(b_) for a_, b_ in zip(ptexts, otexts)]
                    cr["page_text_agreement"] = {"target_pages": len(ptexts), "candidate_pages": len(otexts),
                                                 "pages_equal": sum(agree), "pages_compared": len(agree)}
                # identity evidence: case number + date from candidate metadata or text
                id_ev = []
                for odid in cr["doc_ids"]:
                    oi = info(odid)
                    otext = text_of(odid)
                    cn_meta = bool(set(oi["case_numbers"]) & set(case_numbers))
                    cn_txt = next((x for x in (find_snippet(r, otext) for r in crx) if x), None)
                    dt_meta = oi["issue_date"] == idate
                    dt_txt = find_snippet(date_regex(idate), otext) if idate else None
                    id_ev.append({"doc_id": odid, "case_numbers": oi["case_numbers"], "issue_date": oi["issue_date"],
                                  "in_bundle": oi["in_bundle"], "bundle_completeness": oi["bundle_completeness"],
                                  "case_number_match": "metadata" if cn_meta else ("text" if cn_txt else None),
                                  "case_number_text_snippet": cn_txt,
                                  "date_match": "metadata" if dt_meta else ("text" if dt_txt else None),
                                  "date_text_snippet": dt_txt})
                cr["identity_evidence"] = id_ev
                complete = ocls["class"] == "COMPLETE_TAIL" and opages is not None
                identity = any(e["case_number_match"] and e["date_match"] for e in id_ev)
                served = any(e["in_bundle"] for e in id_ev)
                pta = cr.get("page_text_agreement") or {}
                content = is_prefix or (ptexts is not None and pages == opages
                                        and pta.get("pages_equal") == len(ptexts))
                cr["verified_complete_copy"] = bool(complete and identity and content)
                cr["served_in_bundle"] = served
            cand_rows.append(cr)
        cand_rows.sort(key=lambda x: (not x.get("verified_complete_copy", False), x["sha256"]))
        row["candidates"] = cand_rows
        # same court + date rows whose original is not held at the pinned revision (cannot be checked offline)
        row["same_date_rows_without_local_bytes"] = sorted(
            [{"doc_id": odid, "case_numbers": om.get("case_numbers"), "recorded_sha256": om.get("sha256"),
              "recorded_bytes": int(raw[om["sha256"]][0]["bytes"]) if om.get("sha256") in raw and raw[om["sha256"]][0].get("bytes") else None}
             for odid, om in metas.items()
             if odid != did and om.get("issue_date") == idate and om.get("court") == m.get("court")
             and om.get("sha256") and om["sha256"] not in orig_path], key=lambda x: x["doc_id"])
        rows.append(row)

    # HEAD evidence ---------------------------------------------------------------------------------------------------
    urls = [r["source_url"] for r in rows]
    if a.head:
        hev = do_heads(urls)
        json.dump(hev, open(os.path.join(work, "head_evidence.json"), "w", encoding="utf-8"), indent=1)
    elif a.head_evidence:
        hev = json.load(open(a.head_evidence, encoding="utf-8"))
    else:
        hev = {}

    for r in rows:
        h = hev.get(r["source_url"])
        if h is not None:
            et = (h.get("etag") or "").strip('"')
            cmp = {"status": h.get("status"),
                   "content_length_equals_recorded_bytes": h.get("content_length") == r["bytes"] if h.get("content_length") is not None else None,
                   "etag_is_single_part_md5": bool(re.fullmatch(r"[0-9a-f]{32}", et)),
                   "etag_equals_md5_of_recorded_bytes": (et == r["md5"]) if re.fullmatch(r"[0-9a-f]{32}", et) else None,
                   "content_length_equals_signature_complete_size": (h.get("content_length") == r["signature_byterange_complete_bytes"])
                   if r["signature_byterange_complete_bytes"] and h.get("content_length") is not None else None}
            r["head"] = {**h, "comparison": cmp}
        else:
            r["head"] = None
        verified = [c for c in r["candidates"] if c.get("verified_complete_copy")]
        served = [c for c in verified if c.get("served_in_bundle")]
        best = (served or verified or [None])[0]
        hd = r["head"] or {}
        changed = bool(hd) and hd.get("status") == 200 and (
            hd["comparison"]["content_length_equals_recorded_bytes"] is False
            or hd["comparison"]["etag_equals_md5_of_recorded_bytes"] is False)
        if best:
            disp = "RECOVERED_IN_CORPUS"
            basis = (f"complete copy sha256 {best['sha256']} ({best['bytes']} bytes, F-2 {best['f2_class']}, PDFium "
                     f"{best['pdfium_pages']} pages); target is a byte prefix: {best.get('target_is_byte_prefix')}; "
                     f"identity by case number + date in " +
                     ", ".join(f"{e['doc_id']} (case:{e['case_number_match']}, date:{e['date_match']})"
                               for e in best["identity_evidence"] if e["case_number_match"] and e["date_match"]))
        elif changed:
            disp = "MIRROR_CHANGED_NEEDS_GOVERNED_FETCH"
            basis = "HEAD Content-Length or ETag differs from the recorded bytes/MD5"
        elif hd and hd.get("status") == 200:
            disp = "OFFICIAL_SOURCE_MANUAL"
            basis = ("no verified complete copy in the corpus; the mirror still serves the same object "
                     f"(Content-Length == recorded bytes: {hd['comparison']['content_length_equals_recorded_bytes']}, "
                     f"ETag == MD5 of recorded bytes: {hd['comparison']['etag_equals_md5_of_recorded_bytes']}); "
                     "the official Delhi High Court / eCourts searches are CAPTCHA-gated per project records: owner "
                     "manual acquisition")
        elif not hev:
            disp = "PENDING_HEAD"
            basis = "HEAD evidence not supplied"
        else:
            disp = "NO_KNOWN_COMPLETE_SOURCE"
            basis = f"no verified complete copy and the mirror HEAD did not confirm the object ({hd})"
        r["recovered_by"] = None if not best else {"sha256": best["sha256"], "bytes": best["bytes"],
                                                   "doc_ids": best["doc_ids"]}
        r["official_source"] = {"portals": OFFICIAL_PORTALS, "lookup_keys": {"court": "High Court of Delhi",
                                "case_numbers": r["case_numbers"], "cnr": r["cnr"], "decision_date": r["issue_date"]},
                                "per_document_official_url_in_corpus": None, "access_note": OFFICIAL_ACCESS_NOTE}
        r["disposition"] = disp
        r["disposition_basis"] = basis

    meta_row = {"_register": "TRUNCATED_RECOVERY_REGISTER", "build_id": BUILD_ID, "revision": REVISION,
                "rule_module": "app/kbuild/mimamsa_kbuild/pdf_completeness.py", "rule_module_sha256": rule_sha}
    out = os.path.join(HERE, "TRUNCATED_RECOVERY_REGISTER.jsonl")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            r["_provenance"] = meta_row
            f.write(json.dumps(placeholder(r, build, scratch), ensure_ascii=False, sort_keys=True) + "\n")
    from collections import Counter
    print(json.dumps(Counter(r["disposition"] for r in rows), indent=1))


if __name__ == "__main__":
    main()
