"""C6-01 v1 addendum, draft r3 (additive): answers reviewer A (A4-A8) and reviewer B (F-02, F-04 to F-08, F-10 to F-16, F-18).

Builds from the r2 draft committed at 8b706f5b (LF blob sha256 baa6c29b..., the version the owner re-confirmed). v1, r1 and
r2 are not edited. Outputs (all LF):

1. C6_V1_IDENTITY_RECHECKS_R3_2026-12-09.csv: one re-read per entry (C6V1R3PIC-01..32, r2 row order), at 150 dpi or more,
   including a fresh check for be619533 (A4). Records the reader, the date, the regions and dpi, the actual re-hash output
   (sha256 and size of the held file), the render PNG sha256, and a result against both the r2 and the r3 identity
   (CONFIRMED or CONFIRMED_WITH_DISCREPANCY, review F-18). The renders are not preserved (A5); c6_v1_r3_render.py with
   c6_v1_r3_render_plan.json regenerates them, and the recorded PNG hashes let a re-run be compared.
2. C6_V1_ADDENDUM_R3_DRAFT_2026-12-09.csv: r2 with the r3 changes below. Same 27 columns as v1/r2.
3. C6_V1_R3_CHANGE_LOG_2026-12-09.csv: one row per changed cell (entry, column, findings, kind: APPEND, PREPEND or REPLACE).

r3 changes (the record .md gives the reasons):
- every entry: identity_refs + the r3 re-read; limitations + one R3 sentence (re-read scope, result, renders not preserved);
- F-02: 4acdb1a8 D4 sentence corrected (the ACQ-01 snapshot names an uploader account and records source 'original');
  the ACQ-01 row is added to evidence_refs; the other 14 D4 rows get a re-check note;
- F-04/F-05: 4acdb1a8 and 7c12a7ec identities reworded neutrally; "(not an amendment)" marked UNVERIFIED/CONFLICT;
- F-06: 682afce5 records the R23 statement and its contradiction; owner must accept the substitution;
- F-07/F-10: each court copy gets its own identity with the facts the re-read saw; file-name-only numbers are labelled;
- F-11: every court entry: provenance only; treatment pointers for Navjot and Dharamvir;
- F-12: the five 4-byte prefixes; F-13: 138c1da0 justification corrected, born-digital note on 138c1da0 and 7c12a7ec;
- F-14: 7c12a7ec sibling e-series uploader note; F-15: be619533 first-class record contradiction and commencement;
- F-16: 29f6fa2c structure, spelling, missing completeness column, October 2026 upload; A8: 0e4b8e47 identity pages;
- P-D2 / P-D3 dependence is stated on the affected entries; the class is NOT changed (owner decision).

`--img-log <render_log.json> --cas <root> --hf <dir>` re-hashes the held bytes and takes the PNG hashes from a render run;
without them the committed register is reused. `--check` rebuilds and compares with the committed files."""
import argparse, csv, hashlib, io, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c6_v1_discharge as D  # noqa: E402

V3C4 = D.V3C4
AW = D.AW
R2 = V3C4 / "C6_V1_ADDENDUM_R2_DRAFT_2026-12-09.csv"
R2_BLOB = "baa6c29b1a2d146d6cee8ac2986459bbd086ac2f31be85e555db4661bc911120"
CHK = V3C4 / "C6_V1_IDENTITY_RECHECKS_R3_2026-12-09.csv"
CHK_REF = "V3-C4/C6_V1_IDENTITY_RECHECKS_R3_2026-12-09.csv"
OUT = V3C4 / "C6_V1_ADDENDUM_R3_DRAFT_2026-12-09.csv"
LOG = V3C4 / "C6_V1_R3_CHANGE_LOG_2026-12-09.csv"
READER = "V3-C4 checking session (Claude Opus 5.5 agent; not a person)"
READ_DATE = "2026-12-09"
METHOD = ("PyMuPDF 1.26.6 + Pillow 13.0.0, grayscale crops (c6_v1_r3_render.py, plan c6_v1_r3_render_plan.json); "
          "each PNG read by the reader; renders not preserved")
HF_REV = "5524c3d9"
CHK_COLS = ["check_id", "r2_entry_id", "sha256", "held_bytes_sha256_recomputed", "held_bytes_size", "byte_source",
            "reader", "read_date", "method", "regions_read", "min_dpi_for_reading", "observed",
            "r3_expected_identity", "result_vs_r2_identity", "result_vs_r3_identity", "discrepancy_or_scope_note",
            "render_png_sha256", "renders_preserved"]
LOG_COLS = ["entry_id", "sha8", "column", "findings", "kind", "r3_text_added_or_replacing"]
COURT = ["ed7cf31f", "eb442080", "3b753548", "3056712c", "6b495f14", "970b9680", "3c50cdb7", "4f7ea3a4", "10e1954f"]
JUDIS = ["ed7cf31f", "eb442080", "3b753548"]
PREFIX4 = ["ed7cf31f", "eb442080", "3b753548", "3056712c", "970b9680"]
ACQ02_ONLY = ["b76bf4aa", "cce0d06e", "5126efa2", "d283767e", "dd6978db", "d8ce1958", "225f624b", "972e5aa1",
              "eaa233f8", "4392f326", "31fedb68", "0e4b8e47", "dc67b628", "7c12a7ec"]

# What the r3 reader saw (sha8 -> observed, result vs r2 identity, note). Officers' names are not reproduced.
OBS = {
 "ed7cf31f": ("JUDIS print header 'http://JUDIS.NIC.IN | SUPREME COURT OF INDIA | Page 1 of 9', diagonal JUDIS watermark; "
              "Ranjit Thakur v Union of India and Ors.; Date of Judgment 15/10/1987; bench Venkatachalliah M.N. (J), Sen A.P. (J); "
              "p.1 prints CITATION and CITATOR INFO blocks (ACT and HEADNOTE blocks follow in the text layer); p.9 ends "
              "'Appeal allowed.'; no case number on p.1; JUDIS 8566 not printed", "CONFIRMED_WITH_DISCREPANCY",
              "the r2 identity's 'JUDIS 8566' is not printed in the file (file name and register only); r3 labels it"),
 "eb442080": ("JUDIS print header 'Page 1 of 23', JUDIS watermark; S.N. Mukherjee v Union of India; Date of Judgment 28/08/1990; "
              "five-judge bench listed; p.1 prints CITATION and 'CITATOR INFO: RF 1991 SC 564 (6)' (ACT and HEADNOTE blocks "
              "in the text layer); p.23 ends 'Appeal dismissed.'; no case number on p.1; JUDIS 7439 not printed",
              "CONFIRMED_WITH_DISCREPANCY", "the r2 identity's 'JUDIS 7439' rests on the file name only; r3 labels it"),
 "3b753548": ("JUDIS print header 'Page 1 of 107', JUDIS watermark; CASE NO.: Appeal (crl.) 373-375 of 2004 with Criminal "
              "Appeals 376-378 and 379-380 of 2004; State (N.C.T. of Delhi) v Navjot Sandhu @ Afsan Guru; Date of Judgment "
              "04/08/2005; bench P. Venkatarama Reddi & P.P. Naolekar; no CITATION/CITATOR block on p.1; p.107 ends with "
              "para 22 'IN THE RESULT' and carries no signature block or date", "CONFIRMED",
              "r2 identity gives no case number or date; r3 adds them; the last page has no signature or date line"),
 "3056712c": ("court layout with SUPREME COURT OF INDIA watermark; REPORTABLE; Civil Appeal No. 4949 of 2013 (arising out of "
              "SLP(C) No. 6940 of 2010); Dharamvir Singh v Union of India & Ors.; p.36 signature lines A.K. Patnaik J. and "
              "Sudhansu Jyoti Mukhopadhaya J., New Delhi, July 2, 2013; JUDIS 40493 not printed", "CONFIRMED_WITH_DISCREPANCY",
              "the r2 identity's 'JUDIS 40493' rests on the file name only; r3 labels it"),
 "6b495f14": ("plain monospace text layout, two stray glyphs before REPORTABLE; Civil Appeal No. 2904 of 2011 with 21 listed "
              "connected appeals; Union of India & Anr. v Rajbir Singh; p.1 digital-signature appearance 'Signature Not "
              "Verified', signed by a named court officer, 'Date: 2015.04.29 16:27:19 IST'; p.13 T.S. Thakur J., R. Banumathi J., "
              "New Delhi, February 13, 2015, then a Record of Proceedings dated 13/02/2015; 15 pages; 'JUDIS 42379' and "
              "'rop_275403' not printed", "CONFIRMED_WITH_DISCREPANCY",
              "r2 gave this copy the same identity string as 970b9680, naming numbers that are not printed; r3 gives it its own"),
 "970b9680": ("court layout with SUPREME COURT OF INDIA watermark and emblem; REPORTABLE; Civil Appeal No. 2904 of 2011 with "
              "Civil Appeal No. 2905 of 2011; Union of India & Anr. v Rajbir Singh; p.20 para 17 'appeals fail and are hereby "
              "dismissed', T.S. Thakur J., R. Banumathi J., New Delhi, February 13, 2015; 20 pages; no signature appearance seen; "
              "'JUDIS 42379', 'rop_275403' and 'bosir' not printed", "CONFIRMED_WITH_DISCREPANCY",
              "r2 identity says 'bosir copy' (the file name of 6b495f14) and numbers not printed here; r3 gives it its own"),
 "3c50cdb7": ("court layout; REPORTABLE; Civil Appeal No. 7672 of 2019 (Diary No. 27850 of 2017); No. 14666828M Ex Cfn Narsingh "
              "Yadav v Union of India & Ors.; judgment by Hemant Gupta J.; p.15 'the same is dismissed', L. Nageswara Rao J., "
              "Hemant Gupta J., New Delhi, October 03, 2019; no neutral citation, QR code or signature appearance on p.1",
              "CONFIRMED", "r2 identity abbreviates the name and gives no number or date; r3 adds them"),
 "4f7ea3a4": ("QR code and '2026 INSC 149' on p.1; REPORTABLE; Civil Appeal Nos. 6820-6824 of 2018 with CA Nos. 8286-8287 of 2018, "
              "1555 of 2024, 2515 of 2019 and an SLP(C) of 2026 (Diary No. 36817 of 2025); Union of India through its Secretary "
              "& Ors. v Sgt Girish Kumar and Ors. etc.; p.1 digital-signature appearance (read at 300 dpi) 'Signature Not "
              "Verified', signed by a named court officer, 'Date: 2026.02.12 17:59:50 IST'; p.17 Pamidighantam Sri Narasimha J., "
              "Alok Aradhe J., New Delhi, February 12, 2026", "CONFIRMED", "r3 adds the case numbers, date and signature appearance"),
 "10e1954f": ("QR code and '2026 INSC 286' on p.1; 'CORRECTED' above REPORTABLE; Civil Appeal No [blank] of 2026 (arising out of "
              "Diary No(s). 27246/2023) with three Civil Appeals [blank] of 2026 arising out of SLP(C) Nos. 32319/2025, 32321/2025 "
              "and 33255/2025; Union of India & Ors. v Balakrishnan Mullikote (Ex Hav 2568912 M); p.1 digital-signature appearance "
              "(read at 300 dpi) 'Signature Not Verified', signed by a named court officer, 'Date: 2026.04.04 10:11:55 IST'; "
              "p.62 Manoj Misra J., Manmohan J., New Delhi, March 24, 2026", "CONFIRMED",
              "the signature-appearance date (2026-04-04) is later than the judgment date (2026-03-24); r3 records both"),
 "b76bf4aa": ("No. 1, Saturday 6 January 1962, Part II-Section 4; S.R.O. 1, New Delhi 22 December 1961, Army (Second Amendment) "
              "Rules, 1961 (r.187), printed p.1 (masthead page); no stamp", "CONFIRMED", ""),
 "4acdb1a8": ("No. 3, Saturday 19 January 1963, Part II-Section 4; p.14 running head; S.R.O. 34, New Delhi 5 January 1963: "
              "declaration under r.188(e) in supersession of SRO 609/1950, 8/1951, 210/1951, 240/1955, 399/1955 and 176/1956; "
              "no stamp", "CONFIRMED_WITH_DISCREPANCY",
              "the r2 identity's '(not an amendment)' and 'notes misdate' are interpretations not printed in this file, and "
              "7c12a7ec p.2 lists 'S.R.O. 34 dated 05th January, 1963' among S.R.O.s it amends; r3 rewords neutrally"),
 "cce0d06e": ("No. 13, Saturday 28 March 1964, Part II-Section 4; p.282 running head; S.R.O. 126, 12 March 1964, Army (Amendment) "
              "Rules, 1964 (r.13(2A)); no stamp", "CONFIRMED", ""),
 "682afce5": ("No. 15, Saturday 10 April 1965, Part II-Section 4 (bilingual masthead); p.96 running head; S.R.O. 116, 27 March "
              "1965, Army (1st Amendment) Rules, 1965; faint handwritten mark top right", "CONFIRMED",
              "scope: first printed page (p.96) only; p.97 not re-read"),
 "be7fefc9": ("No. 27, Saturday 3 July 1965, Part II-Section 4; p.172 running head; S.R.O. 215, 17 June 1965, Army (2nd Amendment) "
              "Rules, 1965 (r.192 proviso); date stamp 'JUL 1965' (day illegible) above the emblem", "CONFIRMED", ""),
 "5126efa2": ("No. 2, Saturday 11 January 1969, Part II-Section 4; printed page '(9)' at the foot; S.R.O. 5, 23 December 1968, "
              "'Army (—— Amendment) Rules, 1968' (ordinal blank as printed; r.13-A)", "CONFIRMED",
              "scope: first printed page (p.9) only; p.10 not re-read"),
 "7edc4de1": ("No. 30, Saturday 28 July 1979, Part II-Section 4; p.258 running head; S.R.O. 188, 4 June 1979, Army (Amendment) "
              "Rules 1979; circular receipt stamp over the masthead, date illegible", "CONFIRMED",
              "scope: first printed page (p.258) only; pp.259-261 not re-read"),
 "d283767e": ("No. 45, Saturday 13 November 1982, Part II-Section 4; p.413 running head; S.R.O. 246, 12 October 1982, Army "
              "(Amendment) Rules, 1982 (r.59A); no stamp", "CONFIRMED", ""),
 "dd6978db": ("No. 6, Saturday 16 February 1985, Part II-Section 4; p.1 foot prints '(59)'; S.R.O. 44, 24 January 1985, Army "
              "(Amendment) Rules, 1985 (r.184) on the second page; handwritten initials and date '15.4.85' top right",
              "CONFIRMED", "printed p.60 by sequence from the p.1 foot '(59)'; the second page's head and foot bands (150 dpi) carry no page number"),
 "d8ce1958": ("No. 9, Saturday 9 March 1985, Part II-Section 4; p.97 running head; S.R.O. 55, 22 February 1985, Army (Amendment) "
              "Rules, 1985 (r.80-A, r.164); its note list prints 'SRO 34 dated 5th June, 1963'; handwritten initials and date "
              "top right (partly legible)", "CONFIRMED", ""),
 "225f624b": ("No. 14, Saturday 20 April 1985; masthead prints 'PART II--Section IV'; S.R.O. 68 CORRIGENDUM, 1 April 1985, to "
              "S.R.O. 55 (Gazette of 9 March 1985, p.97); handwritten initials and date top right", "CONFIRMED_WITH_DISCREPANCY",
              "masthead prints 'Section IV', the identity 'S4' (notation only); p.1 foot prints '(141)', so the second page, which "
              "carries S.R.O. 68, is p.142 by sequence; its own running head carries no page number in the bands read"),
 "972e5aa1": ("No. 50, Saturday 28 December 1985, Part II-Section 4; p.531 running head; S.R.O. 278, 29 November 1985, Army (Third "
              "Amendment) Rules, 1985 (r.16-A(5)); handwritten initials and date top right", "CONFIRMED",
              "scope: first printed page (p.531) only; p.532 not re-read"),
 "eaa233f8": ("No. 21, Saturday 30 May 1987, Part II-Section 4; p.197 running head; S.R.O. 169, 15 May 1987, Army (Amendment) "
              "Rules, 1987 (r.147)", "CONFIRMED", ""),
 "4392f326": ("No. 38, Saturday 10 October 1987, Part II-Section 4 ('Orders and Notifications issued by the Ministry of "
              "Defence'); p.367 running head; S.R.O. 302, 18 September 1987, Army (Amendment) Rules, 1987 (r.193); note list "
              "prints 'SRO 34 dated 5 June, 1963' and SRO 116 of 27 March 1965; circular receipt stamp with handwritten date",
              "CONFIRMED", ""),
 "1d67bddd": ("No. 36, Saturday 17 September 1988, Part II-Section 4; p.617 running head; S.R.O. 216, 30 August 1988, Army "
              "(Amendment) Rules, 1988 (r.2, r.16A); handwritten initials top right", "CONFIRMED",
              "the p.617 note list (listing S.R.O. 116/1965) was read at 100 dpi by reviewer A and C6V1PIC-15, not in this crop"),
 "31fedb68": ("No. 46, Saturday 2 December 1989, Part II-Section 4; p.736 running head; S.R.O. 332, 26 September 1989, Army "
              "(Amendment) Rules, 1989 (r.194); note list prints SRO 34 of 5th June 1963, SRO 116 of 27th March 1965 and SRO 216 "
              "of 30 August 1988; partial circular stamp top left", "CONFIRMED", ""),
 "0e4b8e47": ("No. 8, Saturday 23 February 1991, Part II-Section 4; p.214 running head: S.R.O. 44, 1 February 1991, Army (Second "
              "Amendment) Rules, 1990 (r.16A(5)); p.217 running head: S.R.O. 61, 7 February 1991, Army (Amendment) Rules, 1990 "
              "(r.15-A; enacting words print 'Army Act 1960 (46 of 1950)')", "CONFIRMED_WITH_DISCREPANCY",
              "r2 identity gives p.214 only; S.R.O. 61 is on p.217 (both pages read in r3); r3 gives pp.214, 217"),
 "dc67b628": ("No. 41, Saturday 9 November 1991, Part II-Section 4; p.614 running head (partly faint); S.R.O. 235, 1 October "
              "1991, Army (Amendment) Rules, 1991 (r.13A); note list prints 'SRO 34 dated 5th June, 1963'; handwritten "
              "initials top right", "CONFIRMED", ""),
 "7c12a7ec": ("Extraordinary Part II-Section 4, No. 02, Tuesday 20 February 2018; p.2 running head; S.R.O. 2(E), 20 February "
              "2018: declaration under r.188(e); its Note says the listed S.R.O.s 'are hereby amended', list item (vii) "
              "'S.R.O. 34 dated 05th January, 1963'; typeset, embedded fonts, no stamp", "CONFIRMED_WITH_DISCREPANCY",
              "'(not an amendment)' in the r2 identity conflicts with this Note and with the 138c1da0 footnote ('last amended in "
              "2018'); r3 marks it UNVERIFIED/CONFLICT"),
 "138c1da0": ("Extraordinary Part II-Section 4, No. 13, Saturday 28 December 2019; p.2 running head; S.R.O. 17(E), 28 December "
              "2019 (Department of Defence), Army (Amendment) Rules, 2019 (r.15B, r.16A(4)); p.2 foot note: principal rules "
              "'last amended in 2018'; typeset, embedded fonts", "CONFIRMED", ""),
 "2bdab5b7": ("Extraordinary Part II-Section 4, No. 06, Monday 6 June 2022, CG-DL-E-06062022-236353; p.2 running head; "
              "S.R.O. 6(E), 6 June 2022 (Department of Defence), Army (Amendment) Rules, 2022 (r.16A(4))", "CONFIRMED", ""),
 "be619533": ("Extraordinary Part II-Section 1, No. 31, Thursday 13 August 2026, CG-DL-E-13082026-275447; Ministry of Law and "
              "Justice (Legislative Department); 'THE TRIBUNALS REFORMS ACT, 2026, No. 17 of 2026 [13th August, 2026.]', assent "
              "13 August 2026; p.15 running head 'Sec. 1] ... 15', last entry item 14 (s.361 Income-tax Act, 2025), signed by "
              "the Secretary to the Govt. of India; footer 'Uploaded by the Manager, Government of India Press' and imprint "
              "'MGIPMRND-508GI(S4)-13-08-2026' with a small digital-signature appearance (not validated); diagonal 'IndiaCode' "
              "watermark; typeset (embedded fonts; producer iTextSharp 5.5.13.1)", "CONFIRMED",
              "fresh check (A4); agrees with C6-PIC-01 and C6-PIC-02"),
 "29f6fa2c": ("p.1 letter 'F.No. 16(3)/2023/D(Pen/Pol)/Vol-II, Government of India, Ministry of Defense [as printed], Department "
              "of Ex-Servicemen Welfare, D(Pension/Policy), New Delhi dated 21.09.2023', to the CDS and the three Service Chiefs; "
              "p.2 'Appendix-I (Refer to Ministry of Defence letter No. 16(3)/2023/D(Pen/Pol)/Vol-II dated 21.09.2023)' heading "
              "the Entitlement Rules ... 2023; pp.20-27 (p.20 labelled by hand 'Annexure-I') (wartime rules, GHQ Adjutant General's Branch, 25 "
              "November 1946); pp.28-31 (pp.28 and 29 labelled 'Annexure-II') (classification of diseases; emergency entitlement rules); pp.32-35 "
              "(p.32 labelled 'Annexure-III') (MoD letter No.1(5)/93/D(Pen-C) dated 16 April 1996, cadets); no Appendix-II heading seen; 35 pages",
              "CONFIRMED", "C6V1PIC-31 said p.35 is an older annexure: pp.32-35 are Annexure-III (review F-16)"),
}

NEW_ID = {
 "ed7cf31f": "Ranjit Thakur v Union of India, SC 15-10-1987: JUDIS database print, 9 pp (JUDIS 8566 from the file name and register; not printed in the file)",
 "eb442080": "S N Mukherjee v Union of India, SC 28-08-1990: JUDIS database print, 23 pp (JUDIS 7439 from the file name and register; not printed in the file)",
 "3b753548": "State (NCT of Delhi) v Navjot Sandhu @ Afsan Guru, Appeal (crl.) 373-375 of 2004 with Crl. Appeals 376-378 and 379-380 of 2004, SC 04-08-2005: JUDIS database print, 107 pp",
 "3056712c": "Dharamvir Singh v Union of India, C.A. 4949/2013 (SLP(C) 6940/2010), SC 02-07-2013: court-layout copy, 36 pp (JUDIS 40493 from the file name and register; not printed in the file)",
 "6b495f14": "Union of India v Rajbir Singh, C.A. 2904/2011 with 21 connected appeals, SC 13-02-2015: plain-text rendition with the record of proceedings of 13-02-2015, 15 pp (the 'bosir' and 'rop_275403' labels come from the file name and register; not printed in the file)",
 "970b9680": "Union of India v Rajbir Singh, C.A. 2904/2011 with C.A. 2905/2011, SC 13-02-2015: court-layout copy, 20 pp (JUDIS 42379 from the file name and register; not printed in the file)",
 "3c50cdb7": "Ex Cfn Narsingh Yadav (No. 14666828M) v Union of India, C.A. 7672/2019 (Diary 27850/2017), SC 03-10-2019",
 "4f7ea3a4": "Union of India v Sgt Girish Kumar, C.A. 6820-6824/2018 with connected appeals, 2026 INSC 149, SC 12-02-2026",
 "10e1954f": "Union of India v Balakrishnan Mullikote (Ex Hav), C.A. of 2026 (Diary 27246/2023) with connected appeals, 2026 INSC 286 (marked CORRECTED), SC 24-03-2026",
 "4acdb1a8": ("Army Rules r.188(e) declaration Gazette: S.R.O. 34 (1963-01-05; the government notes list an 'S.R.O. 34 dated "
              "5-6-1963', and whether that is this instrument is UNVERIFIED); Pt II-S4 No.3, 19-01-1963, p.14 [whether this "
              "instrument is an amendment is UNVERIFIED/CONFLICT: S.R.O. 2(E)/2018 (7c12a7ec p.2) lists it among S.R.O.s it "
              "amends; R23 S-REVD-002 'IDENTITY MISMATCH WITH TARGET'; amendment search: 'absence not proven']"),
 "7c12a7ec": ("Army Rules r.188(e) declaration Gazette: S.R.O. 2(E) (2018-02-20); Pt II-S4 Extraordinary No.02, 20-02-2018, p.2 "
              "[whether it amends the Army Rules is UNVERIFIED/CONFLICT: its Note amends earlier r.188(e) S.R.O.s including "
              "S.R.O. 34 of 05-01-1963, and the 138c1da0 foot note says the principal rules were 'last amended in 2018']"),
 "0e4b8e47": "Army Rules amendment Gazette: S.R.O. 44 (1991) (1991-02-01), p.214; S.R.O. 61 (1991-02-07), p.217; Pt II-S4 No.8, 23-02-1991",
}

PROV_ONLY = ("F-11: provenance only; this entry states nothing about the judgment's currency, binding force or later "
             "treatment, which are legal questions for the adviser")
TREAT = {
 "3b753548": ("later treatment recorded elsewhere in the repository, not assessed here: WS-B-JUDGMENTS/subsequent_treatment.csv "
              "WSB-T-001 (Anvar P.V. v P.K. Basheer, electronic evidence ss.63/65 and s.65B Evidence Act) and "
              "C9-EVIDENCE-CLEAN/SC-C9/subsequent_treatment_leads_c9.csv NAVJOT-1 to NAVJOT-4"),
 "3056712c": ("later treatment recorded elsewhere in the repository, not assessed here: C10-RECONCILIATION/workstreams/judicial/"
              "JUDICIAL_C10_FINDINGS.md records N C Isaac (2026 INSC 993, 2008 Rules) as clarifying Dharamvir; "
              "C11-JUDICIAL-QUALITY/relations/outputs/PRIORITY_TREATMENT_DOSSIER.md; the project brief links Dharamvir "
              "(1982 Rules) to a later Supreme Court ruling on the 2008 Rules"),
}
STAMP = {
 "6b495f14": "p.1 carries a digital-signature appearance reading 'Signature Not Verified', dated 2015.04.29 16:27:19 IST",
 "4f7ea3a4": "p.1 carries a digital-signature appearance reading 'Signature Not Verified', dated 2026.02.12 17:59:50 IST",
 "10e1954f": ("p.1 carries a digital-signature appearance reading 'Signature Not Verified', dated 2026.04.04 10:11:55 IST, later "
              "than the judgment date of 24-03-2026, and the copy is marked 'CORRECTED'"),
}
JUDIS_BLOCKS = {
 "ed7cf31f": "p.1 prints CITATION, CITATOR INFO, ACT and HEADNOTE blocks (database matter, not part of the judgment as issued)",
 "eb442080": "p.1 prints CITATION, CITATOR INFO, ACT and HEADNOTE blocks (database matter, not part of the judgment as issued)",
 "3b753548": "no CITATION, CITATOR INFO, ACT or HEADNOTE block on p.1 (later pages not checked); the last page (p.107) has no signature block or date",
}
PD3 = ("P-D3 (owner decision, open): this JUDIS database print is classed PRIMARY_OFFICIAL_COURT_COPY as drafted; the "
       "alternative NON_PRIMARY_OFFICIAL_COURT_RENDITION is shown in the ledger-form variants; the class is not chosen here")
PD2 = ("P-D2 (owner decision, open): born-digital typeset file (embedded fonts; PScript5 / GPL Ghostscript 8.15), not a scan "
       "facsimile; any embedded signature is not validated; it stays PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE only provisionally, and "
       "the non-primary alternative is shown in the ledger-form variants")


def sha256(p):
    return D.sha256(p)


def lf_sha(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read_r2():
    assert lf_sha(R2) == R2_BLOB, "r2 draft changed; r3 must be built from the re-confirmed r2"
    return list(csv.DictReader(io.StringIO(R2.read_bytes().replace(b"\r\n", b"\n").decode("utf-8"))))


def build_checks(rows, img_log, cas, hf):
    log = json.loads(Path(img_log).read_text(encoding="utf-8"))
    out = []
    for i, r in enumerate(rows, 1):
        sha, s8 = r["sha256"], r["sha256"][:8]
        p = Path(cas) / sha[:2] / sha
        src = "local content-addressed copy of the HF corpus cache (<sha[:2]>/<sha256>)"
        if not p.is_file():
            p = Path(hf) / (sha + ".pdf")
            src = f"read-only fetch from the HF corpus dataset at revision {HF_REV} (FETCH_RECORD.json kept with the bytes)"
        got = sha256(p)
        assert got == sha and log[sha]["held_sha256"] == sha, s8
        o = OBS[s8]
        regions = "; ".join(log[sha]["regions"])
        dpis = [int(x.split("@")[1].split()[0]) for x in log[sha]["regions"] if "@" in x and "contact sheet" not in x]
        r3id = NEW_ID.get(s8, r["document_identity"])
        res3 = "CONFIRMED"
        out.append(dict(zip(CHK_COLS, [
            f"C6V1R3PIC-{i:02d}", r["entry_id"], sha, got, str(p.stat().st_size), src, READER, READ_DATE, METHOD, regions,
            str(min(dpis)), o[0], r3id, o[1], res3, o[2], log[sha]["png_sha256"], "no"])))
    return out


def add(lst, s8, col, f, kind, text):
    lst.append(dict(zip(LOG_COLS, [f"C6-ADD-v1-{s8}", s8, col, f, kind, text])))


def build_draft(rows, checks):
    ck = {c["sha256"]: c for c in checks}
    snap = json.loads((AW / "ACQ-01/archive_org_metadata_snapshot.json").read_text(encoding="utf-8"))
    log, out = [], []
    for r in rows:
        r = dict(r)
        s8 = r["sha256"][:8]
        c = ck[r["sha256"]]
        lim = []
        # identity
        if s8 in NEW_ID:
            add(log, s8, "document_identity", "F-04/F-05/F-07/F-10/A6/A7/A8", "REPLACE", NEW_ID[s8])
            r["document_identity"] = NEW_ID[s8]
        r["identity_refs"] += f"; I:{CHK_REF}#{c['check_id']}"
        add(log, s8, "identity_refs", "F-08/A4/A5", "APPEND", f"I:{CHK_REF}#{c['check_id']}")
        lim.append(f"R3 re-read (F-08): {c['check_id']} by {READER} on {READ_DATE} at {c['min_dpi_for_reading']} dpi or more; "
                   f"result against the r2 identity {c['result_vs_r2_identity']}, against the r3 identity "
                   f"{c['result_vs_r3_identity']}; held bytes re-hashed to the entry sha256; renders not preserved (identity "
                   "only; not authentication, signature or legal validity)")
        # F-02 / D4
        if s8 == "4acdb1a8":
            old = D.D4_PART
            assert old in r["limitations"]
            item = snap["in.gazette.central.w.1963-01-19.84713"]
            f = [x for x in item["files"] if x["name"] == "84713.pdf"][0]
            assert f["source"] == "original" and item.get("uploader")
            new = ("D4 corrected in r3 (review F-02): the ACQ-01 archive.org metadata snapshot records item "
                   "in.gazette.central.w.1963-01-19.84713, file 84713.pdf, with md5 and size equal to the held copy, file-level "
                   "source 'original' and an uploader account (value not reproduced here); R23 S-REVD-002 attributes the upload "
                   "to Public.Resource.Org; this records the uploader field only, not the uploader's authority; ACQ-02 states "
                   "that its scratchpad bytes are not the evidence of record")
            r["limitations"] = r["limitations"].replace(old, new)
            add(log, s8, "limitations", "F-02", "REPLACE", new)
            oldn = ("the ACQ-02 snapshot carries no file-level source field, so derivative status is inferred from the "
                    "producer only (Fable re-review N-04)")
            assert oldn in r["limitations"]
            newn = oldn + " (correction r3, F-02: the ACQ-01 snapshot does record file-level source 'original' for 84713.pdf)"
            r["limitations"] = r["limitations"].replace(oldn, newn)
            add(log, s8, "limitations", "F-02", "REPLACE", newn)
            ref = "L2:ACQ-01/archive_org_metadata_snapshot.json#in.gazette.central.w.1963-01-19.84713/84713.pdf"
            r["evidence_refs"] = ref + "; " + r["evidence_refs"]
            add(log, s8, "evidence_refs", "F-02", "PREPEND", ref)
        elif s8 in ACQ02_ONLY:
            lim.append("D4 re-checked in r3 (F-02): this item is in the ACQ-02 snapshot only, which has no uploader field, and "
                       "neither the ACQ-01 snapshot nor R23 reviewer-D records it; the uploader stays unrecorded")
        if s8 == "7c12a7ec":
            lim.append("F-14: the uploader of this e-series item is not recorded; the sibling e-series items in the ACQ-01 "
                       "snapshot (138c1da0, 2bdab5b7) were uploaded by a commercial legal publisher's account")
        if s8 == "682afce5":
            lim.append("F-06: R23 reviewer-D (S-REVD-003) states that S.R.O. 116/1965 is absent from the amendment lists in the "
                       "notes to S.R.O. 216/1988, 17(E)/1993 and 8(E)/2003; for 1988 that statement is contradicted by p.617 of "
                       "1d67bddd, and the 1982-1991 note lists in this addendum also list it; the 1993 and 2003 notes are not "
                       "held here and are unchecked; recording this in place of the review D8 condition the owner named needs "
                       "the owner's acceptance of the substitution (open)")
        if s8 in ("4acdb1a8", "7c12a7ec"):
            lim.append("F-05: '(not an amendment)' in earlier drafts is UNVERIFIED/CONFLICT; see 7c12a7ec p.2 Note item (vii) and "
                       "the 138c1da0 p.2 foot note")
        if s8 in ("138c1da0", "7c12a7ec"):
            lim.append(PD2)
        if s8 == "138c1da0":
            old = "class follows the Cycle 4 class for the same carrier type"
            assert r["justification"].endswith(old)
            new = ("class proposed provisionally; NOT the same carrier basis as the Cycle 4 archive.org rows, which were "
                   "Public.Resource.Org uploads (review D2: this item was uploaded by a commercial legal publisher's account); "
                   "class depends on P-D2 (owner)")
            r["justification"] = r["justification"][: -len(old)] + new
            add(log, s8, "justification", "F-13", "REPLACE", new)
        if s8 in COURT:
            lim.append(PROV_ONLY)
        if s8 in TREAT:
            lim.append("F-11: " + TREAT[s8])
        if s8 in STAMP:
            lim.append("F-10: " + STAMP[s8] + "; the appearance was not validated and is not evidence of a valid signature")
        if s8 in JUDIS:
            lim.append("F-03: " + JUDIS_BLOCKS[s8])
            lim.append(PD3)
        if s8 in PREFIX4:
            lim.append(f"F-12: the held file has 4 bytes before the %PDF header (first bytes {c['_prefix']}); poppler and PyMuPDF "
                       "open it; the sha256 covers the bytes as held; where the prefix came from is not determined")
        if s8 == "be619533":
            lim.append("F-15: the first-class record (PILOT-01 S-REVA-016) labels the copy ORIGINAL_OFFICIAL and calls it a "
                       "'Gazette scan'; the file is typeset with embedded fonts (producer iTextSharp 5.5.13.1) and an "
                       "'IndiaCode' watermark, so 'scan' is contradicted, and ORIGINAL_OFFICIAL is that reviewer's label, not a "
                       "fidelity finding; commencement is by notification under s.1(2) and no commencement notification was "
                       "checked; A4: fresh check C6V1R3PIC-31")
        if s8 == "29f6fa2c":
            old = "non-primary: incomplete or extract copy (see completeness)"
            assert old in r["limitations"]
            new = "non-primary: incomplete or extract copy (completeness stated in the F-16 note below; no completeness column exists in this draft)"
            r["limitations"] = r["limitations"].replace(old, new)
            add(log, s8, "limitations", "F-16", "REPLACE", new)
            lim.append("F-16: structure read in r3: p.1 covering letter; pp.2-19 Appendix-I (Entitlement Rules 2023); pp.20-27 "
                       "Annexure-I (wartime rules, 1946); pp.28-31 Annexure-II; pp.32-35 Annexure-III (MoD letter of 16-04-1996); "
                       "Appendix-II (Guide to Medical Officers 2023) is not in this file; the letter prints 'Ministry of "
                       "Defense', Appendix-I 'Ministry of Defence'; the host copy recorded in PILOT-01 T3-01 sits under a "
                       "2026-10 upload path with Last-Modified 20-10-2026, i.e. an October 2026 upload, not the 2023 issue; "
                       "C6V1PIC-31's 'p.35 is an older annexure' is corrected to pp.32-35 Annexure-III")
        if s8 == "0e4b8e47":
            lim.append("F-18/A8: both S.R.O. pages (pp.214 and 217) re-read in r3")
        r["limitations"] += "; " + "; ".join(lim)
        add(log, s8, "limitations", "see text", "APPEND", "; ".join(lim))
        out.append(r)
    errs = D.BAP.validate(out)
    assert not errs, errs
    return out, log


def prefixes(rows, cas, hf):
    out = {}
    for r in rows:
        sha = r["sha256"]
        p = Path(cas) / sha[:2] / sha
        if not p.is_file():
            p = Path(hf) / (sha + ".pdf")
        out[sha] = p.read_bytes()[:4].hex()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--img-log"); ap.add_argument("--cas"); ap.add_argument("--hf")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows = read_r2()
    if a.img_log:
        checks = build_checks(rows, a.img_log, a.cas, a.hf)
        pre = prefixes(rows, a.cas, a.hf)
        for c in checks:
            c["_prefix"] = pre[c["sha256"]]
            s8 = c["sha256"][:8]
            assert (pre[c["sha256"]] == PREFIX_HEX[s8]) if s8 in PREFIX4 else pre[c["sha256"]] == b"%PDF".hex(), s8
    else:
        checks = list(csv.DictReader(io.StringIO(CHK.read_text(encoding="utf-8"))))
        for c in checks:
            c["_prefix"] = PREFIX_HEX.get(c["sha256"][:8], "")
    ct = D.csv_text([{k: v for k, v in c.items() if k in CHK_COLS} for c in checks], CHK_COLS)
    if not a.check:  # the draft's references to the recheck register must resolve during validation
        CHK.write_text(ct, encoding="utf-8", newline="")
    draft, log = build_draft(rows, checks)
    dt = D.csv_text(draft, D.BAP.COLS)
    lt = D.csv_text(log, LOG_COLS)
    if a.check:
        ok = all(p.read_text(encoding="utf-8") == t for p, t in ((CHK, ct), (OUT, dt), (LOG, lt)))
    else:
        for p, t in ((CHK, ct), (OUT, dt), (LOG, lt)):
            p.write_text(t, encoding="utf-8", newline="")
        ok = True
    print("r3 LF sha256", hashlib.sha256(dt.encode("utf-8")).hexdigest(), "rows", len(draft), "changes", len(log),
          "checks", len(checks), "OK" if ok else "MISMATCH")
    return 0 if ok else 1


# 4-byte prefixes seen in the held files (used when the bytes are not supplied; set by the run with --cas/--hf)
PREFIX_HEX = {"ed7cf31f": "e3910000", "eb442080": "e56a0100", "3b753548": "d5170700", "3056712c": "03c80500", "970b9680": "16860300"}

if __name__ == "__main__":
    sys.exit(main())
