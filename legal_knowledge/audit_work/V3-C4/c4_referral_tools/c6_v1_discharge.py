"""Discharge the owner's conditions D4, D6 and D8 on the C6-01 v1 addendum draft (additive; nothing is incorporated).

Two outputs, both in V3-C4/:

1. C6_V1_IDENTITY_CHECKS_2026-12-09.csv (review D6). One fresh page-image check per locally held Gazette entry:
   the masthead (Gazette number, date, Part/Section) and the S.R.O. line, read from images rendered from the held
   bytes. The OBS table below is the human reading of those images; this tool adds the held-file sha256 (re-hashed,
   must equal the entry key) and the sha256 of each rendered image. Needs --cas and --img-dir; without them the
   committed register is reused as it stands.
2. C6_V1_ADDENDUM_R1_DRAFT_2026-12-09.csv. The v1 draft with, per entry: the D6 check appended to identity_refs,
   and the D4 and D8 limitations appended to limitations. Every other field is copied unchanged. The v1 draft
   itself is never edited. Validated with the C6-01 builder's own validate().

Images: poppler pdftoppm 25.07.0, 8-bit grey PNG; masthead = page 1 crop at 110 dpi, S.R.O. page in full at 85 dpi,
extra crops where the Part/Section or number line fell outside the first crop. Image hashes are reproducible only
with the same poppler build and parameters (recorded per row).

`--check` rebuilds both outputs in memory and compares with the committed files."""
import argparse, csv, hashlib, io, os, sys
from pathlib import Path

V3C4 = Path(__file__).resolve().parents[1]
AW = V3C4.parent
C6 = AW / "C6-01-PROVENANCE"
sys.path.insert(0, str(C6 / "tools"))
import build_addendum_plan as BAP  # noqa: E402

V1 = C6 / "addendum/authentication_addendum_v1_draft.csv"
V1_SHA = "2e5779f0df990a14fee97f363ed8246570f88dae7bb9c476fd15570688ab8f4c"
CHK = V3C4 / "C6_V1_IDENTITY_CHECKS_2026-12-09.csv"
OUT = V3C4 / "C6_V1_ADDENDUM_R1_DRAFT_2026-12-09.csv"
CHK_REF = "V3-C4/C6_V1_IDENTITY_CHECKS_2026-12-09.csv"

M, F = "mast_p1", "full_p"
# sha8: (gazette_no, issue_date, part_section, sro_pdf_page, printed_page, sro, sro_date, subject, images, note)
OBS = {
    "b76bf4aa": ("No. 1", "1962-01-06", "Part II-Section 4", 1, "1", "S.R.O. 1", "1961-12-22",
                 "Army Rules amendment (r.187); s.191 Army Act", [F + "1"], ""),
    "4acdb1a8": ("No. 3", "1963-01-19", "Part II-Section 4", 2, "14", "S.R.O. 34", "1963-01-05",
                 "declaration under r.188(e) (command by Navy/Air Force officers); not an amendment",
                 [M, F + "2"], "Confirms the held instrument only; the S-REVD-002 identity mismatch with the "
                 "'S.R.O. 34 dated 5-6-1963' of later notes is not resolved by this check"),
    "cce0d06e": ("No. 13", "1964-03-28", "Part II-Section 4", 12, "282", "S.R.O. 126", "1964-03-12",
                 "Army (Amendment) Rules 1964 (r.13)", [M, F + "12"],
                 "running head year on p.282 prints poorly; masthead year 1964 is clear"),
    "682afce5": ("No. 15", "1965-04-10", "Part II-Section 4", 2, "96", "S.R.O. 116", "1965-03-27",
                 "Army (1st Amendment) Rules 1965 (r.13 table)", [M, F + "2", "part_p1", "hdr_p2"], ""),
    "be7fefc9": ("No. 27", "1965-07-03", "Part II-Section 4", 2, "172", "S.R.O. 215", "1965-06-17",
                 "Army (2nd Amendment) Rules 1965 (proviso to r.192)", [M, F + "2", "part2_p1", "hdr_p2"], ""),
    "5126efa2": ("No. 2", "1969-01-11", "Part II-Section 4", 1, "9", "S.R.O. 5", "1968-12-23",
                 "Army Rules amendment inserting r.13A", [F + "1"],
                 "the short title prints a blank ordinal ('Army (---- Amendment) Rules, 1968')"),
    "7edc4de1": ("No. 30", "1979-07-28", "Part II-Section 4", 6, "258", "S.R.O. 188", "1979-06-04",
                 "Army (Amendment) Rules 1979 (r.2, r.16A)", [M, F + "6"], ""),
    "d283767e": ("No. 45", "1982-11-13", "Part II-Section 4", 11, "413", "S.R.O. 246", "1982-10-12",
                 "Army (Amendment) Rules 1982 (r.59A)", [M, F + "11"], ""),
    "dd6978db": ("No. 6", "1985-02-16", "Part II-Section 4", 2, "60", "S.R.O. 44", "1985-01-24",
                 "Army (Amendment) Rules 1985 (r.184)", [M, F + "2"], ""),
    "d8ce1958": ("No. 9", "1985-03-09", "Part II-Section 4", 11, "97", "S.R.O. 55", "1985-02-22",
                 "Army (Amendment) Rules 1985 (r.80A, r.164)", [M, F + "11"], ""),
    "225f624b": ("No. 14", "1985-04-20", "Part II-Section 4", 2, "142", "S.R.O. 68", "1985-04-01",
                 "corrigendum to S.R.O. 55 of 1985", [M, F + "2"], ""),
    "972e5aa1": ("No. 50", "1985-12-28", "Part II-Section 4", 31, "531", "S.R.O. 278", "1985-11-29",
                 "Army (Third Amendment) Rules 1985 (r.16A)", [M, F + "31"], ""),
    "eaa233f8": ("No. 21", "1987-05-30", "Part II-Section 4", 5, "197", "S.R.O. 169", "1987-05-15",
                 "Army (Amendment) Rules 1987 (r.147)", [M, F + "5"], ""),
    "4392f326": ("No. 38", "1987-10-10", "Part II-Section 4", 21, "367", "S.R.O. 302", "1987-09-18",
                 "Army (Amendment) Rules 1987 (r.193)", [M, F + "21"], ""),
    "1d67bddd": ("No. 36", "1988-09-17", "Part II-Section 4", 9, "617", "S.R.O. 216", "1988-08-30",
                 "Army (Amendment) Rules 1988 (r.2, r.16A)", [M, F + "9"], ""),
    "31fedb68": ("No. 46", "1989-12-02", "Part II-Section 4", 12, "736", "S.R.O. 332", "1989-09-26",
                 "Army (Amendment) Rules 1989 (r.194 substituted)", [M, F + "12"], ""),
    "0e4b8e47": ("No. 8", "1991-02-23", "Part II-Section 4", 2, "214; 217", "S.R.O. 44; S.R.O. 61",
                 "1991-02-01; 1991-02-07", "two Army Rules amendments (r.16A; r.15A)", [M, F + "2", F + "5", "hdr_p2"],
                 "Part II-Sec. 4 read on the p.214 running head at 200 dpi (hdr_p2) and on the Hindi head of p.217; S.R.O. 44 is on printed p.214 (pdf p.2) and S.R.O. 61 on printed p.217 (pdf p.5); both short "
                 "titles print the year 1990 although both are dated 1991"),
    "dc67b628": ("No. 41", "1991-11-09", "Part II-Section 4", 2, "614", "S.R.O. 235", "1991-10-01",
                 "Army (Amendment) Rules 1991 (r.13A)", [M, "mast2_p1", F + "2"], ""),
    "7c12a7ec": ("No. 02 (Extraordinary)", "2018-02-20", "Part II-Section 4", 2, "2", "S.R.O. 2(E)", "2018-02-20",
                 "declaration under r.188(e); not an amendment", [M, "mast2_p1", F + "2"], ""),
    "138c1da0": ("No. 13 (Extraordinary)", "2019-12-28", "Part II-Section 4", 2, "2", "S.R.O. 17(E)", "2019-12-28",
                 "Army (Amendment) Rules 2019 (r.15B, r.16A)", [M, F + "2"], ""),
    "2bdab5b7": ("No. 06 (Extraordinary)", "2022-06-06", "Part II-Section 4", 2, "2", "S.R.O. 6(E)", "2022-06-06",
                 "Army (Amendment) Rules 2022 (r.16A)", [M, "mast2_p1", F + "2"],
                 "CG-DL-E-06062022-236353 printed; the entry stays non-primary (derivative re-render, review D3)"),
}

D4_FULL = ("D4 (owner condition, review D4): no record names the archive.org uploader, so the Public.Resource.Org "
           "attribution is unverified; integrity checks only, with no retrieval record and no retrieval date; "
           "ACQ-02 states that its scratchpad bytes are not the evidence of record")
D4_PART = ("D4 (owner condition, review D4): no record names the archive.org uploader, so the Public.Resource.Org "
           "attribution is unverified; ACQ-02 states that its scratchpad bytes are not the evidence of record")
# Review D8 also listed 682afce5 as "absent from later Government NOTE lists". The held Gazettes contradict that:
# S.R.O. 116 dated 27-03-1965 appears in the NOTE lists printed in 1982 (p.413), 1985 (pp.60, 97, 531), 1987
# (pp.197, 367), 1988 (p.617), 1989 (p.736) and 1991 (pp.214, 217, 614). No D8 limitation is applied to 682afce5;
# the correction is recorded in C6_V1_CONDITIONS_DISCHARGE_2026-12-09.md.
D8 = {
    "4acdb1a8": "D8: S-REVD-002 records an identity mismatch with the target (DOCUMENTED_UNCERTAINTY); no amendment-"
                "chain inference may rest on this entry",
    "0e4b8e47": "D8: S.R.O. 61 is on printed p.217, not p.214; both instruments print the year 1990 in their short "
                "titles although dated February 1991",
    "31fedb68": "D8: historical wording only; the r.194 conflict between this Gazette and the Army Rules compilation "
                "stays open and is not resolved by this entry",
    "138c1da0": "D8 (review D2): the archive.org uploader field names an Indian Kanoon account (a commercial legal "
                "publisher), not a Government uploader; see the ACQ-01 metadata snapshot",
    "2bdab5b7": "D8 (review D2): the archive.org uploader field names an Indian Kanoon account (a commercial legal "
                "publisher), not a Government uploader; see the ACQ-01 metadata snapshot",
}
NOT_LOCAL = ("D6/F-10 not discharged for this entry: the held bytes are on the Hugging Face corpus only and were not "
             "available to the checking session; a fresh CONFIRMED page-image check is still required")

CHK_COLS = ["check_id", "entry_id", "sha256", "held_bytes_rehashed", "gazette_number", "issue_date", "part_section",
            "sro_pdf_page", "sro_printed_page", "sro_number", "sro_date", "subject_observed", "expected_identity",
            "result", "images", "image_sha256", "render", "note"]
RENDER = "pdftoppm 25.07.0 -gray -png; mast_p1 = p1 crop 110 dpi (top 42%); full_pN = page N 85 dpi; other crops 110-150 dpi"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def v1_rows():
    assert sha256(V1) == V1_SHA, "v1 draft changed; re-pin before discharging"
    return BAP.read(V1)


def build_checks(rows, cas, img):
    by8 = {r["sha256"][:8]: r for r in rows}
    out = []
    for i, (s8, o) in enumerate(OBS.items(), 1):
        r = by8[s8]
        sha = r["sha256"]
        held = Path(cas) / sha[:2] / sha
        assert sha256(held) == sha, f"held bytes for {s8} do not hash to the entry key"
        imgs = [f"{s8}_{n}.png" for n in o[8]]
        out.append(dict(zip(CHK_COLS, [
            f"C6V1PIC-{i:02d}", r["entry_id"], sha, "yes", o[0], o[1], o[2], str(o[3]), o[4], o[5], o[6], o[7],
            r["document_identity"], "CONFIRMED", "; ".join(imgs),
            "; ".join(sha256(Path(img) / n) for n in imgs), RENDER, o[9]])))
    return out


def csv_text(rows, cols):
    b = io.StringIO()
    w = csv.DictWriter(b, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return b.getvalue()


def build_draft(rows, checks):
    ck = {c["sha256"]: c for c in checks}
    out = []
    for r in rows:
        r = dict(r)
        s8, ev = r["sha256"][:8], r["evidence_refs"]
        add = []
        if r["sha256"] in ck:
            c = ck[r["sha256"]]
            assert c["result"] == "CONFIRMED"
            r["identity_refs"] = r["identity_refs"] + f"; I:{CHK_REF}#{c['check_id']}"
            add.append(f"D6: fresh page-image check {c['check_id']} CONFIRMED the masthead and S.R.O. line from "
                       "the held bytes (identity only; not authentication, signature or legal validity)")
        elif r["sha256"][:8] != "be619533":
            add.append(NOT_LOCAL)
        if "ACQ-02/" in ev:
            add.append(D4_FULL if r["first_class_record_ref"].startswith("ACQ-02/") else D4_PART)
        if s8 in D8:
            add.append(D8[s8])
        if add:
            r["limitations"] = r["limitations"] + "; " + "; ".join(add)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cas", help="content-addressed store root holding <sha[:2]>/<sha256>")
    ap.add_argument("--img-dir", help="folder with the rendered PNGs")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows = v1_rows()
    if a.cas and a.img_dir:
        checks = build_checks(rows, a.cas, a.img_dir)
        ct = csv_text(checks, CHK_COLS)
    else:
        ct = CHK.read_text(encoding="utf-8")
        checks = list(csv.DictReader(io.StringIO(ct)))
    draft = build_draft(rows, checks)
    dt = csv_text(draft, BAP.COLS)
    if a.check:
        ok = CHK.read_text(encoding="utf-8") == ct and OUT.read_text(encoding="utf-8") == dt
    else:
        CHK.write_text(ct, encoding="utf-8", newline="")
        OUT.write_text(dt, encoding="utf-8", newline="")
        ok = True
    errs = BAP.validate(draft)
    for e in errs:
        print("INVALID:", e)
    print(f"checks={len(checks)} entries={len(draft)} invalid={len(errs)} "
          f"draft_sha256={hashlib.sha256(dt.encode('utf-8')).hexdigest()} match={'yes' if ok else 'NO'}")
    return 0 if ok and not errs else 1


if __name__ == "__main__":
    sys.exit(main())
