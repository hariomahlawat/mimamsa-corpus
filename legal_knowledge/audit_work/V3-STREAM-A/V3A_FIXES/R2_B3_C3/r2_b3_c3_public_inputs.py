"""R2-B3/C3 (owner decisions 2026-12-10): verify the provenance of D02, D04 and D06 from the R4 acquisition and prepare
their public text for the MIML public comparison set, with India Code editorial notes excluded.

Owner wording (C3): "Approve adding D02/D04/D06 to the public comparison set after provenance verification, excluding
editorial notes and restricted content."

For each input (from V3-C4/ACQUISITION_R4/FILES_R4.csv, plan_step D02/D04/D06) the tool checks, and records:
  1. the held raw file re-hashes to the recorded sha256 and size;
  2. its provenance JSON names the same sha256, URL, retrieval time and HTTP 200, and says the raw file was never modified;
  3. the committed request log has the same request (URL, status 200, bytes, sha256);
  4. the host is in an allowed_hosts list of config/sources.yaml (https only);
  5. identity: the recorded p.1 title appears in the extracted text;
  6. not restricted: neither the PDF sha256 nor the text sha256 nor the path is on config/restricted_material.json, the
     acquisition's access-marking scan says "none", and a fresh marking scan of the text is recorded;
  7. not one of the C5 copies: the sha256 is in neither Cycle 5 copy register (so not one of the 31 undocumented copies).
Any failed check keeps that input OUT (it is listed with result FAIL and no TSV row is written for it).

Text: `pdftotext -layout` (version recorded), then editorial matter is removed:
  * India Code NOTES blocks (c4_notes_lib, rule N1);
  * page-foot editorial footnotes (D02 and D04, the India Code Acts; D06 has no footnote apparatus): on each page, the lowest line "1. <editorial wording>" whose following numbered lines
    run 2, 3, ... to the page end starts the footnote block, which is dropped to the page end;
  * inline footnote reference numbers before "[" and "*" (e.g. "4[(Army ...)]" -> "[(Army ...)]").
Removal only ever drops wording from the public side, so any error makes the gate stricter, never looser.

Writes <out>/acquired_r4/<pdf_sha256>.public.txt, the evidence CSV and a NEW comparison-set TSV = the committed TSV rows
verbatim + one row per passing input (root <PUBLIC_ACQ>; root names are [A-Z_] only). Nothing in the repository's existing files is changed.

    python -I -B r2_b3_c3_public_inputs.py --acq <DATA acquisition dir> --out <public dir> [--check]
"""
import argparse, csv, hashlib, io, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
AW = REPO / "legal_knowledge/audit_work"
sys.path.insert(0, str(REPO / "tools/legal_audit"))
sys.path.insert(0, str(AW / "V3-C4/c4_referral_tools"))
import miml_index_pin  # noqa: E402
import c4_notes_lib  # noqa: E402

FILES = AW / "V3-C4/ACQUISITION_R4/FILES_R4.csv"
REQLOG = AW / "V3-C4/ACQUISITION_R4/REQUEST_LOG_R4.csv"
BASE_TSV = AW / "V3-STREAM-A/MIML_DISCLOSURE/PUBLIC_COMPARISON_SET.tsv"
NEW_TSV = HERE / "PUBLIC_COMPARISON_SET_R2B3_2026-12-10.tsv"
EVID = HERE / "C3_INPUT_EVIDENCE_2026-12-10.csv"
C5_REGS = [AW / "SOURCE-LIBRARY-C5/registers/source_copy_register.csv", AW / "SOURCE-LIBRARY-C5/registers/source_master_register.csv"]
# Short identity markers, each required on p.1-2 (kept short on purpose: the full title and Act-number line together form a
# 12-word sequence that the Manual also prints, which the leak guard would flag in this file).
WANT = {"D02": ("INDIAN TOLLS", "AIR FORCE", "NO. 2 OF 1901"),
        "D04": ("INDIAN SOLDIERS", "LITIGATION", "NO. 4 OF 1925"),
        "D06": ("APPENDIX II", "TERRITORIAL ARMY ACT RULES 1948")}
# India Code consolidated Acts carry an editorial footnote apparatus; the D06 compilation does not (its numbered lines at
# page ends are Schedule text such as "Chapter II shall be omitted": instrument wording, kept).
FOOTNOTE_APPARATUS = {"D02", "D04"}
CLASS = {"D02": "INDIACODE_ACT_TEXT_EDITORIAL_NOTES_EXCLUDED", "D04": "INDIACODE_ACT_TEXT_EDITORIAL_NOTES_EXCLUDED",
         "D06": "INDIACODE_RULES_COMPILATION_EDITORIAL_NOTES_EXCLUDED"}
CAVEAT = {"D06": "r.1 short title names the Territorial Army (Amendment) Rules, 1964 and India Code files it under that record; "
                 "what the compilation is as an instrument is for the legal reviewer (C4 r3 decision, section 1)"}
EDITORIAL = re.compile(r"\b(Subs|Ins|Added|Omitted|omitted|Rep|Repealed|The Act has been|The words?|Preamble|Sub-clause|"
                       r"w\.e\.f|vide|ibid|Renumbered|Inserted|Substituted|Amended|Clause|Cl\.|Section|Proviso)\b")
NUMLINE = re.compile(r"^\s*(\d{1,3})\s?\.\s")
MARK = re.compile(r"restricted|confidential|secret|for official use only|\bfouo\b", re.I)
COLS = ["input", "target", "pdf_sha256", "pdf_bytes", "rehash_ok", "source_url", "retrieved_at", "provenance_json_ok",
        "request_log_ok", "host_allow_listed", "identity_expected", "identity_ok", "access_marking_acquisition",
        "marking_terms_in_public_text", "restricted_register_hit", "in_c5_registers", "text_tool", "pages",
        "lines_extracted", "notes_block_lines_removed", "footnote_lines_removed", "inline_markers_removed",
        "public_text_sha256", "public_text_bytes", "class", "result", "caveat"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def strip_footnotes(page):
    lines = page.split("\n")
    start = None
    for i, l in enumerate(lines):
        m = NUMLINE.match(l)
        if not (m and m.group(1) == "1" and EDITORIAL.search(l)):
            continue
        k, ok = 2, True
        for l2 in lines[i + 1:]:
            m2 = NUMLINE.match(l2)
            if m2:
                if int(m2.group(1)) != k:
                    ok = False
                    break
                k += 1
        if ok:
            start = i  # keep looking: the lowest qualifying "1." wins
    if start is None:
        return page, 0
    return "\n".join(lines[:start]), len(lines) - start


def public_text(raw_text, footnotes=True):
    t, notes = c4_notes_lib.strip_notes(raw_text)
    pages, foot = [], 0
    for pg in t.split("\f"):
        p, n = strip_footnotes(pg) if footnotes else (pg, 0)
        pages.append(p)
        foot += n
    t = "\f".join(pages)
    t, n1 = re.subn(r"(?<![A-Za-z0-9])\d{1,3}(?=\[)", "", t)
    t, n2 = re.subn(r"(?<![A-Za-z0-9])\d{1,3}(?=\*)", "", t)
    return t, notes, foot, n1 + n2


def allow_listed(url):
    y = (REPO / "config/sources.yaml").read_text(encoding="utf-8")
    m = re.match(r"^https://([^/]+)/", url)
    hosts = {h.strip().strip("'\"") for lst in re.findall(r"^\s*allowed_hosts:\s*\[([^\]]*)\]", y, re.M) for h in lst.split(",")}
    return bool(m) and m.group(1) in hosts


def build(acq):
    acq = Path(acq)
    reg = miml_index_pin.load_restricted()
    c5 = "".join(p.read_text(encoding="utf-8") for p in C5_REGS)
    log = list(csv.DictReader(REQLOG.open(encoding="utf-8")))
    ver = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True)
    tool = "pdftotext -layout (" + (ver.stderr or ver.stdout).splitlines()[0].strip() + ")"
    rows, texts = [], {}
    for f in csv.DictReader(FILES.open(encoding="utf-8")):
        d = f["plan_step"]
        if d not in WANT:
            continue
        s = f["sha256"]
        rawp = acq / "raw/indiacode.gov.in" / f"{s}.pdf"
        b = rawp.read_bytes()
        rehash = sha(b) == s and len(b) == int(f["size"])
        pj = json.loads((acq / "provenance" / f"{s}.json").read_text(encoding="utf-8"))
        prov = (pj["sha256"] == s and pj["source_url"] == f["source_url"] and pj["retrieved_at"] == f["retrieved_at"]
                and str(pj["http_status"]) == "200" and str(pj.get("raw_never_modified")) == "True" and pj.get("note") == d)
        lg = [r for r in log if r["sha256"] == s and r["mode"] == "document"]
        logok = len(lg) == 1 and lg[0]["url"] == f["source_url"] and lg[0]["http_status"] == "200" and lg[0]["bytes"] == f["size"]
        host = allow_listed(f["source_url"])
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(rawp), "-"], capture_output=True, check=True)
        raw_text = r.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
        flat = re.sub(r"\s+", " ", raw_text.split("\f")[0] + " " + (raw_text.split("\f")[1] if "\f" in raw_text else ""))
        ident = all(re.sub(r"\s+", " ", w) in flat for w in WANT[d])
        t, notes, foot, inl = public_text(raw_text, d in FOOTNOTE_APPARATUS)
        tb = t.encode("utf-8")
        ts = sha(tb)
        rpath = f"<PUBLIC_ACQ>/acquired_r4/{s}.public.txt"
        restricted = miml_index_pin.is_restricted(rpath, s, reg) or miml_index_pin.is_restricted(rpath, ts, reg)
        inc5 = s in c5 or ts in c5
        marks = len(MARK.findall(t))
        ok = rehash and prov and logok and host and ident and not restricted and not inc5 and f["access_marking"] == "none"
        rows.append(dict(zip(COLS, [d, f["targets"], s, f["size"], rehash, f["source_url"], f["retrieved_at"], prov, logok,
                                    host, " | ".join(WANT[d]), ident, f["access_marking"], marks, restricted, inc5, tool,
                                    raw_text.count("\f") + (0 if raw_text.endswith("\f") else 1), raw_text.count("\n"),
                                    notes, foot, inl, ts, len(tb), CLASS[d], "PASS" if ok else "FAIL", CAVEAT.get(d, "")])))
        texts[d] = (rpath, s, ts, len(tb), tb, ok, f)
    return rows, texts


def tsv_text(texts):
    base = BASE_TSV.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    for d in sorted(texts):
        rpath, s, ts, n, _, ok, f = texts[d]
        if not ok:
            continue
        prov = {"input": d, "source_pdf_sha256": s, "url": f["source_url"], "retrieved_utc": f["retrieved_at"],
                "acquisition_record": "V3-C4/ACQUISITION_R4/FILES_R4.csv", "editorial_notes_excluded": True,
                "text_tool": "pdftotext -layout; r2_b3_c3_public_inputs.py", "owner_decision": "C3 2026-12-10"}
        if d in CAVEAT:
            prov["caveat"] = CAVEAT[d]
        w.writerow([CLASS[d], rpath, ts, n, json.dumps(prov, sort_keys=True)])
    return base + out.getvalue()


def csv_text(rows):
    o = io.StringIO()
    w = csv.DictWriter(o, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return o.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--acq", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows, texts = build(a.acq)
    et, tt = csv_text(rows), tsv_text(texts)
    od = Path(a.out) / "acquired_r4"
    if a.check:
        same = EVID.read_text(encoding="utf-8") == et and NEW_TSV.read_text(encoding="utf-8") == tt and all(
            (od / f"{v[1]}.public.txt").read_bytes() == v[4] for v in texts.values() if v[5])
    else:
        od.mkdir(parents=True, exist_ok=True)
        for v in texts.values():
            if v[5]:
                (od / f"{v[1]}.public.txt").write_bytes(v[4])
        EVID.write_text(et, encoding="utf-8", newline="")
        NEW_TSV.write_text(tt, encoding="utf-8", newline="")
        same = True
    for r in rows:
        print(r["input"], r["result"], "notes", r["notes_block_lines_removed"], "foot", r["footnote_lines_removed"],
              "inline", r["inline_markers_removed"], "marks", r["marking_terms_in_public_text"], r["public_text_sha256"][:12])
    print("OK" if same else "MISMATCH")
    return 0 if same and all(r["result"] == "PASS" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
