# Provenance and reuse record: explanatory notes in the held India Code Army Rules document

**Purpose.** Owner decision 1 (2026-12-07, relayed by the coordinating session): India Code explanatory notes may be indexed and displayed *separately* once their source provenance, edition and permitted reuse are recorded. This is that record. It was written before any record carrying note text was committed.

**This record is not legal validation and does not authenticate the document.** AUTH-LEDGER stays at v0.

## 1. Source file

| Item | Value | Evidence |
| --- | --- | --- |
| Corpus doc_id | `rules-army-rules-1954` | held metadata record `data/meta/rules-army-rules-1954.json` |
| Raw file sha256 | `48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727` | re-hashed by the C1 builder on every run |
| Held text sha256 | `94b464018d4c36fd62d1713bee6adbf48b4d711e04098125085c1da2904d5976` (pymupdf text layer, `pdf_text`) | same |
| Source URL | `https://indiacode.gov.in/server/api/core/bitstreams/a7bf1768-b4b2-4729-98de-c1cf0da72b9e/content` | held metadata |
| Original filename | `armyrules1954.pdf` | held metadata |
| Retrieved | 2026-11-21T14:23:11Z | held metadata |
| Pages | 214 (page 214 blank) | PDF |
| Access marking | none found | held metadata `access_marking: null`; C1 search of the text layer |

## 2. Publisher record (India Code listing, held raw JSON)

Held listing `data/raw/indiacode/1950/9da416b5fecb3136daf5963b06522786eefc5aa5dd0ace9fa4a167308cfcc39c.json` (sha256 prefix `9da416b5`), item `059789cd-ce11-4078-bf8d-5c7a0b99d85a`, handle `123456789/509254`:

| Field | Value |
| --- | --- |
| title / rule_description | Army Rules,1954 |
| rule_id | RU_CEN_28_38_00001_1521803852337 |
| parent Act | The Army Act, 1950 (act number 46; act_id AC_CEN_28_38_00012_195046_1517807323368) |
| ministry / department | Ministry of Defence / Department of Military Affairs |
| collection | RULE |
| date issued | 1954-11-27 |
| entry_date (India Code) | 2018-03-23 |
| date accessioned (repository) | 2026-07-10T21:40:07Z |
| repealed | false |

## 3. Edition

- **No edition, "as amended up to" or compilation date is printed in the document.** The first page reproduces the 1954 notification (S.R.O. 484, 27 November 1954) and then the rules.
- PDF metadata: created and modified 2015-07-23 by Microsoft Word 2013; no title or author.
- The text includes amendments at least to S.R.O. 17(E) of 6 December 1993 (rules 25 and 172–176 printed as omitted by it) and prints an ORDER signed 17 December 1987 under rule 27(3). Amendments of 2019 and 2022 recorded in ARMY-RULES-CHAIN-01 (AR-034, AR-035) have **not** been checked against this text.
- **Working edition label:** "India Code PDF of the Army Rules, 1954 (annotated departmental compilation, file created 2015-07-23; India Code entry 2018-03-23), retrieved 2026-11-21, sha256 48f52219…". The amendment date it is current to is **not determined**.
- The document is an annotated edition. After many rules it prints NOTES (explanatory, with abbreviations such as "AA.s." and "AR"), and in one place it prints an ORDER. These are printed in the same typeface as the rules and are not marked as statutory or non-statutory. The issue raised for r.16A shows that a NOTES block can, in places, hold text made by a notification (see `EXAMINATIONS_R16A_R59A.md`).

## 4. Reuse basis as stated on the source

| Where looked | What it states about reuse |
| --- | --- |
| PDF pages 1–214 (text layer searched for copyright, reproduction, licence, "India Code" and similar wording) | **Nothing.** No copyright line, licence or reuse condition is printed. |
| PDF metadata | Nothing. |
| Held India Code listing record (fields above) | No rights, licence or copyright field. |
| India Code website terms of use | **Not held locally and not fetched** (no external downloads in this phase). Not verified. |

**Reuse basis recorded:** the source states no reuse terms. The document is published by the Government of India on its official India Code portal, without an access marking. Permission to index and display the notes *separately* rests on **owner decision 1 (2026-12-07)**, not on any licence stated by the source. If a later check of the India Code terms of use finds a restriction, this record must be updated and the display reconsidered.

## 5. Conditions applied in C1

1. Notes are held only in `explanatory_notes`, labelled "notes printed in the official publication; not rule text". Each note is an exact slice of the held text at recorded offsets, and none is ever placed in `text`.
2. Editorial notes and appended material (r.147A, r.27) are held in their own labelled fields.
3. No Manual of Military Law (MML) file was read or used. The overlap between these notes and the manual's notes (Fable, `M_manual/ACCESS_MARKING_EVIDENCE.md`) was measured by Fable, not here. Only the India Code text is committed.
4. Notes are explanations printed in a publication. They are not law, and they cannot support a MUST (standing rule 5).

## 6. Open

- India Code terms of use: to be checked when acquisition or network access is approved (through the C3 session and Fable).
- The date the edition is current to is undetermined.
