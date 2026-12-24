# Army Rules, 1954: 31 passages compared for Astra and the owner (24 December 2026)

Prepared by Claude (AI). A comparison of texts, not legal review. The owner decides after Astra's examination.

- **What it is:** typed text, Gazette text, amendments, recommended wording and reason for each passage, with crops and full pages of both sources. It is on the private dataset under `verification/astra/batch_006_army_rules_31_comparison/`; commit and checks are in `tools_pkg/army_rules_31/`. The text itself is not in git.
- **Result:** for all 31 the Gazette page image shows the reading the 18 December review recommended. The typed reading is a copying error in each, on the evidence held.
- **Amendments:** the transcribed English pages of the 20 later notifications held were searched by rule number and by the words around each change. None introduces a typed reading. Amendments touch other parts of rules 13, 54, 62, 80 and 150. An amendment that is not held cannot be ruled out.
- **Page numbers corrected:** the earlier record gave Gazette page 38 for rule 54(7); it is page 22. Ten passages had no Gazette page; all now have one.
- **New, not among the 31:** rule 13(2A). The typed copy omits three words that S.R.O. 126 of 1964 has ("person or class of"). The earlier comparison used the 1954 Gazette, so errors in text inserted by later amendments were outside it. That text has not been compared systematically.
- **Not repeated:** rules 23, 54(4), 80 (another passage) and 201, settled by the owner on 18 December.

## Pension pages, version 2, unpacked

Folder `verification/astra/batch_005_v2_extracted/`, commit `44a0d673`: 363 images and 121 transcriptions in one folder per package, names and bytes as in the ZIPs, with checksums. The control key stays local. Checks are in `tools_pkg/extracted/`: 556 of 556 files match on re-download. The comparison (commit `699f94c0`): 93 of 93.

## Follow-up: text inserted by later amendments (candidates only)

A script compared the text of the held amending notifications with the typed copy (`tools_pkg/army_rules_amended_text_candidates.py`). It printed 103 differences; most are Gazette misprints, watermark text, spelling, or places a later amendment explains. The ones below could matter. The image check is reported below the table.

| Typed page | Amending notification | Gazette | Typed copy |
| --- | --- | --- | --- |
| 26 | S.R.O. 278 of 1985 | the tenure of that appointment | missing |
| 28 | S.R.O. 188 of 1979 | the Survey of India shall be retired | Survey of India as |
| 28 | S.R.O. 17(E) of 1993 | a maximum of 4 years | of 4 years |
| 29 | S.R.O. 17(E) of 1993 | their respective substantive ranks | the respective substantive rank |
| 30 | S.R.O. 188 of 1979 | 28 years | 27 years |
| 31 | S.R.O. 188 of 1979 | junior officers | officers |
| 33 | S.R.O. 205 of 1961 | this rule | his rule |
| 96 | S.R.O. 17(E) of 1993 | takes | taken |
| 97 | S.R.O. 17(E) of 1993 | at any stage | at any state |
| 97 | S.R.O. 17(E) of 1993 | prima facie | prime facie |
| 98 | S.R.O. 17(E) of 1993 | witness | witnesses |
| 191 | S.R.O. 17(E) of 1993 | so specified | as specified |
| 193 | S.R.O. 17(E) of 1993 | except those | except the |
| 193 | S.R.O. 17(E) of 1993 | or other officer | or officer |
| 197 | S.R.O. 17(E) of 1993 | the trial of | the trial or |
| 197 | S.R.O. 17(E) of 1993 | no such words | evidence against a person subject to the Act |
| 200 | S.R.O. 44 of 1985 | statements | statement |
| 200 | S.R.O. 44 of 1985 | prosecution or defence | prosecution on defence |

### Checked against the page images the same day (Claude, AI)

- **15 confirmed:** the Gazette image shows the Gazette reading in the table, and the held typed copy differs.
- **Page 26, not an error on this evidence:** the typed copy names a different post, so a later amendment probably replaced the text.
- **Page 30, open:** the 1979 Gazette has 28 years and the typed copy 27. A later amendment may have changed the figure.
- **Page 197, first words of rule 182, the reverse case:** the 1993 Gazette sentence lacks words it needs ("shall not be admissible in nor shall any"). The typed copy supplies them, but no held source gives them. Do not correct the typed copy here; look for a corrigendum.

"Confirmed" means the two texts differ, not that the Gazette wording is the present law: an amendment that is not held could explain a difference. With rule 13(2A) there are 16 passages to put to Astra and the owner in the same side-by-side form. Not yet prepared.
