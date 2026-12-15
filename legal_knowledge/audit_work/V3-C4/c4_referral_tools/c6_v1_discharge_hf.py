"""C6-01 v1 addendum: D6/F-10 identity checks for the 10 entries held only on the Hugging Face corpus (additive r2).

The r1 run (c6_v1_discharge.py) could not check these 10 entries offline and gave each a "not discharged"
limitation. Their bytes were later fetched read-only from the project's HF corpus dataset at revision 5524c3d9...
and re-hashed. This tool:

1. writes C6_V1_IDENTITY_CHECKS_HF_2026-12-09.csv: checks C6V1PIC-22 onwards, one per entry, made with the same
   method and standard as the 21 Gazette checks. The held file is re-hashed to the entry key. Images are rendered
   with poppler from those bytes and read by the checking session: for court copies, the court, case number,
   parties and judgment date (the p.1 Date of Judgment field on JUDIS prints, otherwise the dated signature page); for ER 2023, the letter number, date and
   issuing Department, and the Appendix-I heading. The byte source (HF revision and HF path) comes from the fetch
   record kept with the bytes. Needs --held-dir and --img-dir; without them the committed register is reused.
2. writes C6_V1_ADDENDUM_R2_DRAFT_2026-12-09.csv, built from the v1 draft (not from r1), so r2 differs from v1 only
   by appended text in identity_refs and limitations. r2 = r1's treatment of the 22 local entries + the HF checks for
   the 10, which therefore no longer carry the r1 "not discharged" limitation. A check that is not CONFIRMED keeps
   the limitation with its reason. v1 and r1 are not edited.

`--check` rebuilds both outputs and compares with the committed files."""
import argparse, csv, hashlib, io, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c6_v1_discharge as D  # noqa: E402

CHK_HF = D.V3C4 / "C6_V1_IDENTITY_CHECKS_HF_2026-12-09.csv"
OUT2 = D.V3C4 / "C6_V1_ADDENDUM_R2_DRAFT_2026-12-09.csv"
CHK_HF_REF = "V3-C4/C6_V1_IDENTITY_CHECKS_HF_2026-12-09.csv"
REVISION = "5524c3d99b6a069249012fecea75093b875a22c7"

# sha8: (issuer, numbers, parties_or_subject, date_observed, where_dated, images, result, note)
OBS = {
    "ed7cf31f": ("Supreme Court of India (JUDIS print header)", "none printed on p.1",
                 "Ranjit Thakur v Union of India and Ors.", "1987-10-15", "p.1 'Date of Judgment' field",
                 ["full_p1"], "CONFIRMED",
                 "JUDIS rendition (http://JUDIS.NIC.IN header, 'Page 1 of 9'); the JUDIS number 8566 is not printed "
                 "in the image and rests on the file name and register only"),
    "eb442080": ("Supreme Court of India (JUDIS print header)", "none printed on p.1",
                 "S.N. Mukherjee v Union of India", "1990-08-28", "p.1 'Date of Judgment' field",
                 ["full_p1"], "CONFIRMED",
                 "JUDIS rendition ('Page 1 of 23'); the JUDIS number 7439 is not printed in the image"),
    "3b753548": ("Supreme Court of India (JUDIS print header)", "Appeal (crl.) 373-375 of 2004 (with Criminal Appeal Nos. "
                 "376-378, 379-380 and 381 of 2004)", "State (N.C.T. of Delhi) v Navjot Sandhu @ Afsan Guru", "2005-08-04",
                 "p.1 'Date of Judgment' field", ["full_p1"], "CONFIRMED", "JUDIS rendition ('Page 1 of 107')"),
    "3056712c": ("Supreme Court of India, Civil Appellate Jurisdiction", "Civil Appeal No. 4949 of 2013 (SLP(C) "
                 "6940 of 2010)", "Dharamvir Singh v Union of India and Ors.", "2013-07-02",
                 "p.36 signature block (New Delhi, July 2, 2013)", ["full_p1", "full_p36"], "CONFIRMED",
                 "court watermark copy; JUDIS number 40493 is not printed in the image"),
    "970b9680": ("Supreme Court of India, Civil Appellate Jurisdiction", "Civil Appeal No. 2904 of 2011 (with "
                 "connected appeals)", "Union of India and Anr. v Rajbir Singh", "2015-02-13",
                 "p.20 signature block (New Delhi, February 13, 2015)", ["full_p1", "full_p20"], "CONFIRMED",
                 "court watermark copy"),
    "6b495f14": ("Supreme Court of India, Civil Appellate Jurisdiction", "Civil Appeal No. 2904 of 2011 (with "
                 "connected appeals)", "Union of India and Anr. v Rajbir Singh", "2015-02-13",
                 "p.13 signature block and record of proceedings dated 13/02/2015", ["full_p1", "full_p13", "full_p15"],
                 "CONFIRMED",
                 "plain-text rendition with a 'Signature Not Verified' digital-signature stamp on p.1 and the record "
                 "of proceedings appended; stays NON_PRIMARY (rendition)"),
    "3c50cdb7": ("Supreme Court of India, Civil Appellate Jurisdiction", "Civil Appeal No. 7672 of 2019 (Diary "
                 "27850 of 2017)", "Ex Cfn Narsingh Yadav v Union of India and Ors.", "2019-10-03",
                 "p.15 signature block (New Delhi, October 03, 2019)", ["full_p1", "full_p15"], "CONFIRMED",
                 "the entry's short name 'N S Yadav' corresponds to 'Narsingh Yadav' as printed"),
    "4f7ea3a4": ("Supreme Court of India, Civil Appellate Jurisdiction", "2026 INSC 149; Civil Appeal Nos. 6820-6824 "
                 "of 2018 (with connected appeals)", "Union of India through its Secretary and Ors. v Sgt Girish Kumar and Ors. etc.",
                 "2026-02-12", "p.17 signature block (New Delhi, February 12, 2026)", ["full_p1", "full_p17"],
                 "CONFIRMED", "neutral citation printed beside the QR code; 'Signature Not Verified' stamp on p.1"),
    "10e1954f": ("Supreme Court of India, Civil Appellate Jurisdiction", "2026 INSC 286; Civil Appeal No. ___ of "
                 "2026 (Diary 27246/2023, with connected appeals)", "Union of India and Ors. v Balakrishnan Mullikote "
                 "(Ex Hav)", "2026-03-24", "p.62 signature block (New Delhi, March 24, 2026)",
                 ["full_p1", "full_p62"], "CONFIRMED",
                 "'CORRECTED' printed on p.1, matching the entry's '(corrected)'; 'Signature Not Verified' stamp"),
    "29f6fa2c": ("Government of India, Ministry of Defense [sic, p.1; 'Defence' on p.2], Department of Ex-Servicemen Welfare, D(Pension/Policy)",
                 "F.No. 16(3)/2023/D(Pen/Pol)/Vol-II", "Entitlement Rules for Casualty Pensionary Awards 2023 and "
                 "Guide to Medical Officers 2023; Appendix-I heading cites the same letter", "2023-09-21",
                 "p.1 letter date; p.2 Appendix-I reference", ["full_p1", "full_p2", "full_p35"], "CONFIRMED",
                 "35 image-only pages; p.35 is an older annexure (endorsement list), not part of the 2023 letter; "
                 "stays NON_PRIMARY (publication copy)"),
}
COLS = ["check_id", "entry_id", "sha256", "held_bytes_rehashed", "byte_source", "issuer_or_court", "numbers_observed",
        "parties_or_subject", "date_observed", "where_dated", "expected_identity", "result", "images", "image_sha256",
        "render", "note"]
RENDER = "pdftoppm 25.07.0 -gray -png; full_pN = page N at 85 dpi"


def build_checks(rows, held, img):
    by8 = {r["sha256"][:8]: r for r in rows}
    fr = {e["sha256"]: e for e in json.loads((Path(held) / "FETCH_RECORD.json").read_text(encoding="utf-8"))["entries"]}
    out = []
    for i, (s8, o) in enumerate(OBS.items(), 22):
        r = by8[s8]
        sha = r["sha256"]
        f = fr[sha]
        assert f["status"] == "MATCH" and f["hf_revision"] == REVISION and f["sha256_downloaded"] == sha
        assert D.sha256(Path(held) / f"{sha}.pdf") == sha, f"held bytes for {s8} do not hash to the entry key"
        imgs = [f"{s8}_{n}.png" for n in o[5]]
        src = f"HF corpus dataset @ {REVISION}: {f['hf_path']} ({f['bytes']} bytes)"
        out.append(dict(zip(COLS, [
            f"C6V1PIC-{i:02d}", r["entry_id"], sha, "yes", src, o[0], o[1], o[2], o[3], o[4], r["document_identity"],
            o[6], "; ".join(imgs), "; ".join(D.sha256(Path(img) / n) for n in imgs), RENDER, o[7]])))
    return out


def byte_source_limitation(c):
    path = c["byte_source"].split(": ", 1)[1].rsplit(" (", 1)[0]
    loc = ("the held_path in the copy register is a downloads/ path, not an HF path; the HF file was matched by file "
           "name and identity rests on the sha256 match" if path.startswith("legal_knowledge/preservation/") else
           "the held_path in the copy register is a downloads/ path, not an HF path; the HF file was found under "
           "judgment_originals by file name and identity rests on the sha256 match")
    return f"D6 byte source: HF corpus revision {REVISION[:8]}, {path}; {loc}"


def build_draft2(rows, gaz, hf):
    local = D.build_draft(rows, gaz)  # r1 treatment (adds NOT_LOCAL to the 10)
    ck = {c["sha256"]: c for c in hf}
    out = []
    for v1, r in zip(rows, local):
        r = dict(r)
        c = ck.get(r["sha256"])
        if c:
            tail = r["limitations"][len(v1["limitations"]):]
            assert D.NOT_LOCAL in tail
            rest = tail.replace("; " + D.NOT_LOCAL, "", 1)
            parts = [rest[2:]] if rest else []
            if c["result"] == "CONFIRMED":
                r["identity_refs"] = v1["identity_refs"] + f"; I:{CHK_HF_REF}#{c['check_id']}"
                parts.insert(0, f"D6: fresh page-image check {c['check_id']} CONFIRMED the court/issuer, numbers, "
                             "parties or subject and date from the held bytes (identity only; not authentication, "
                             "signature or legal validity)")
            else:
                parts.insert(0, D.NOT_LOCAL.split(":")[0] + f": check {c['check_id']} result {c['result']} - "
                             + c["note"])
            parts.insert(1, byte_source_limitation(c))
            r["limitations"] = v1["limitations"] + "; " + "; ".join(parts)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--held-dir", help="folder with <sha256>.pdf and FETCH_RECORD.json")
    ap.add_argument("--img-dir", help="folder with the rendered PNGs")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows = D.v1_rows()
    gaz = list(csv.DictReader(io.StringIO(D.CHK.read_text(encoding="utf-8"))))
    if a.held_dir and a.img_dir:
        hf = build_checks(rows, a.held_dir, a.img_dir)
        ct = D.csv_text(hf, COLS)
    else:
        ct = CHK_HF.read_text(encoding="utf-8")
        hf = list(csv.DictReader(io.StringIO(ct)))
    draft = build_draft2(rows, gaz, hf)
    dt = D.csv_text(draft, D.BAP.COLS)
    if a.check:
        ok = CHK_HF.read_text(encoding="utf-8") == ct and OUT2.read_text(encoding="utf-8") == dt
    else:
        CHK_HF.write_text(ct, encoding="utf-8", newline="")
        OUT2.write_text(dt, encoding="utf-8", newline="")
        ok = True
    errs = D.BAP.validate(draft)
    for e in errs:
        print("INVALID:", e)
    print(f"hf_checks={len(hf)} entries={len(draft)} invalid={len(errs)} "
          f"draft_sha256={hashlib.sha256(dt.encode('utf-8')).hexdigest()} match={'yes' if ok else 'NO'}")
    return 0 if ok and not errs else 1


if __name__ == "__main__":
    sys.exit(main())
