# Reassessment under the revised corpus and quotation policy (Fable, 18 December 2026)

## 1. The decision recorded

Owner decision of 18 December 2026: quotation by default, restriction by demonstrated exception, and transparency of source and authority throughout. In short: every document admitted to the usable knowledge base is ordinarily quotable; a secondary source does not by itself disqualify; provenance, authenticity, text integrity, legal authority, currency and applicability are assessed separately; historical and superseded documents stay quotable with a status indicator; commentary may be quoted with attribution; corrupted material is quarantined or corrected with originals kept; defective extraction is rectified and only the unreliable passages restricted, with access to the original page; discovery-only is exceptional or temporary and needs a specific recorded reason; the Army Rules, 1954 are authorised for conditional quotation; permission to quote does not establish applicability; limitations are shown by compact indicators.

The decision supersedes my earlier recommendations that restricted whole documents for secondary provenance or unverified amendment state. Those are withdrawn below. This record changes no register entry; engineering implements.

## 2. My earlier recommendations, reassessed

| Source | Earlier recommendation | Under the policy | Specific recorded reason for any restriction that remains |
| --- | --- | --- | --- |
| Army Rules, 1954 (typed compilation of 2015) | Conditional quotation, or discovery-only until an official print was found | Conditional quotation, as the owner has authorised. The discovery-only alternative is withdrawn | None at document level. Passage indicators: section 4 |
| Guide to Medical Officers, 2023 (within the 2023 Rules file) | Discovery-only for the whole Guide | **Withdrawn at document level.** Quotable, with OCR indicator and page-image link. Restrict the 16 sampled pages with demonstrated errors until re-extracted | 16 of 22 sampled pages have wrong numbers, labels or table values; list in section 3 |
| Entitlement Rules, 2023 (rules part) | Remain restricted | Quotable, with OCR indicator. Restrict the amounts passage on page 6; numbering indicator on four pages | Rupee sign read as a digit before two amounts; paragraph and sub-clause labels wrong on pages 8, 10, 14, 17 |
| Entitlement Rules, 2008 | Discovery-only page by page | Quotable, with OCR indicator. Restrict pages 1 and 2; rectify pages 9 to 23 | File number destroyed; an annexure reference misread; pages 9 to 23 have no text at all |
| Tribunal orders and judgments read by OCR (250 documents) | Check-the-image notice on numbers | Quotable. Take case number, date and parties from the court's own metadata. Restrict only pages with demonstrated corruption | One judgment page with a wrong date, a wrong percentage and damaged negations; one order page with its date and a case number dropped |
| Regulations for the Army, both typed volumes | None from me; shown as discovery-only by the application | Quotable. The owner designated them authoritative on 16 December | No defect demonstrated. No accuracy sample has been taken; that is a verification task, not a restriction |
| MIML commentary and notes | Usable in the application; external-disclosure controls kept | Quotable with attribution as commentary, kept visibly apart from the provision. Disclosure controls are unchanged | None |
| My supplementary statements, Manual-note layer | Keep out of answer arms | Unchanged, for a different reason: these are a researcher's paraphrases, not source text. The policy makes the note itself quotable, which is the better course | 7 material faults in 20 on independent check |
| Pension letters and instruments (24 files) | Qualify, restrict low-confidence pages | Quotable on ingestion, with OCR indicator where OCR-derived. The 14 pages below the confidence mark are verification priorities, not restrictions, because that score did not predict errors in either sample | None demonstrated yet |
| Acts as enacted, amending Acts, earlier codes | None from me; shown as discovery-only | Quotable with a historical or superseded status indicator | None |
| Unofficial copy of the 1961 pension regulations (not acquired) | "Not usable" | The reason I gave, secondary provenance, no longer stands as a bar to quotation. Acquisition is a separate question and still needs the owner's word: it is outside the official-sites crawl scope | Not held |

## 3. Demonstrated integrity defects (passage level)

Machine-readable lists, in the researcher's scratch area, for engineering: `ocr2/passage_restriction_candidates.jsonl` (33 pages) and `arq/typed_vs_gazette_candidates.jsonl` (104 word-level candidates; also committed as `ARMY_RULES_TYPED_VS_GAZETTE_CANDIDATES.jsonl`).

| Document | Pages | Defect shown | Recommended handling |
| --- | --- | --- | --- |
| 2023 Rules file, Guide part | 37, 40, 41, 42, 47, 74, 85, 90, 100, 123, 130, 137, 154, 155, 159, 176 | Numbers, percentages, table values or labels differ from the print (example confirmed by me: a percentage printed 50 stored as 30 on page 137). The reader's table lists 16 failing pages; my first report counted 15 | Restrict until re-extracted and re-checked; show the page image |
| 2023 Rules file, rules part | 6 | Two amounts carry a spurious leading digit; a formula is garbled | Restrict the amounts passage; image link |
| 2023 Rules file, rules part | 8, 10, 14, 17 | Paragraph or sub-clause labels wrong or displaced; prose accurate | Quotable; numbering indicator |
| 2008 Rules | 1, 2 | File number destroyed; an annexure reference misread; paragraph numbers missing | Restrict; image link |
| 2008 Rules | 8 | Word errors about 8 per 100 | Quotable with OCR indicator; re-extract |
| 2008 Rules | 9 to 23 | No text; different letters with no record of their own | Rectify: extract, and split into their own records |
| One Jammu and Kashmir judgment of 2025 | 3 | A date, a percentage and three negation words wrong | Restrict the page; image link |
| One Guwahati order | 1 | Order date and one case number dropped; another scrambled | Cover fields from court metadata; restrict the page text |
| Six other Guwahati orders, one Punjab and Haryana judgment page | 1 or 3 | Case-number letters, ordinal suffixes, list numbering, reading order | Quotable with OCR indicator; cover fields from metadata |

These are samples. In the two samples 33 of 45 OCR pages failed and the stored confidence flagged none, so unsampled OCR pages with tables or amounts are likely to hold similar errors. Under the policy the answer is correction, not exclusion: section 5.

## 4. Army Rules: an independent print is held, and what it shows

Correction to my qualification record: I wrote that no independent print of the Rules was held. That was wrong. The library holds the Gazette of India notification of 27 November 1954 that made the Rules (88 pages, with Appendices I to V), and about twenty amendment notifications from 1961 to 2022. All are shown as discovery-only.

I compared the typed compilation with the 1954 Gazette text for the 108 rules that are not marked amended and that could be aligned (14,233 words of the typed copy):

| Measure | Result |
| --- | --- |
| Candidate real differences | 104, in 64 of the 108 rules |
| Typed word that is not a word the Gazette uses (near-certain typing errors) | 9: rules 4, 35, 39, 46 (two), 51, 110, 154, 188 |
| Negation or limiting word differs | 11: rules 23, 34, 38, 41 (two), 51, 79, 102, 116, 132, 141 |
| Number differs | 2: rules 19 and 105 (a third, rule 204, I first removed as a false match and that was wrong: the held copy heads the rule "Section 169" where the Gazette image has 179; see the correction candidates file) |
| Word present in the Gazette, absent in the typed copy | 25 |
| Other single-word differences (mostly singular for plural) | 57 |

**One confirmed material defect.** In rule 23 the caution put to the accused reads in the Gazette page image "You are not obliged to say anything"; the typed copy (its page 41) omits "not". I read the Gazette image myself. The Manual's text and the application's provision unit for rule 23 have the word; the defect is in the page text of the typed copy, which is what a quoted passage would show.

Confirmed by reading both texts in context, sense unaffected: rule 39 "provost-martial"; rule 46 "cote" for vote; "that" for "than" in rules 34, 41 (twice), 116 and 132; "no so tried" in rule 79. With rules 111 and 201 from the earlier record that makes eleven confirmed typing errors besides rule 23.

Limits: the Gazette text is itself OCR of a 1954 scan and has its own errors, so each candidate needs the Gazette page image before it is called a defect; a difference may also be an amendment the typed copy does not mark. The remaining negation candidates (rules 38, 51, 102, 141) read sensibly either way and are low risk; rule 105 is a sub-rule number and may be an amendment.

What this means for conditional quotation of the Rules:

1. It stands: most rules have no candidate or only trivial ones.
2. Rule 23 on page 41 of the typed copy must not be quoted from that page until corrected: quote the Gazette wording or the provision unit, with a defect indicator. The other rules with a candidate carry the compact "typed copy; differences from Gazette print not yet resolved" indicator.
3. The Gazette notification and the amendment notifications should themselves be quotable as historical instruments with a status indicator. That gives the application the 1954 wording and the appendices, and it is the material for amendment indicators.
4. The appendices are held after all, inside the Gazette notification.

## 5. Priorities for correction, replacement and verification

| Order | Task | Why first |
| --- | --- | --- |
| 1 | Correct or restrict rule 23 in the typed copy (done as to finding; one word, meaning reversed). Then compare the 97 amended or unaligned rules, which this comparison did not reach, against the Gazette and the amendment notifications | A reversed caution was found in the first 108 rules; the rest are unchecked |
| 2 | Re-extract the two Entitlement Rules editions and the Guide at higher resolution with table handling, then re-check the 16 plus 8 failing pages and a fresh sample | Pension and disability answers depend on numbers from these pages |
| 3 | Extract and split pages 9 to 23 of the 2008 Rules file | Text is simply missing |
| 4 | Link each amendment notification to the rules it changes; mark rules 173 to 176 omitted | Supplies the amendment indicators the policy asks for |
| 5 | Take cover fields of OCR orders and judgments from court metadata | Removes the commonest OCR error class without reading a page |
| 6 | Accuracy sample of the two Regulations volumes against any printed copy | No defect shown, none looked for |
| 7 | Remaining 91 Army Rules candidates | Mostly trivial; clears the indicator from 64 rules |

## 6. Documents restricted without a recorded defect

From the application's own listing, 82 native-text documents marked reliable are not quotable and I know of no integrity defect in any of them: the Army Rules compilation; both Regulations volumes; the Gazette notification of the Rules and about twenty amendment notifications; the Army Act as enacted and the 1950 interim rules; the 1955 and 1992 amending Acts; the Penal Code, the 1973 Procedure Code and the Evidence Act; the Inter-Services Organisations Act; the Tribunal's procedure, practice and other rules and its bench notifications; the Disposal of Private Property Rules, 1953; the Navy regulations; three official comparison tables of the old and new codes; schedules of four Acts. Under the policy each needs either a recorded reason or release for quotation. This list is for engineering's audit; I have not examined each for completeness.

## 7. What the policy does not change, as I read it

Stated so that it can be corrected if I have read it too narrowly: acquisition scope and the need for the owner's approval before external downloads; the external-disclosure controls on MIML; formal acceptance sets; release, signing and publication safeguards; AUTH-LEDGER at version 0; and the rule that quotation is not a finding of current applicability.

## 8. Addendum, 18 December: three-way comparison of the Army Rules

The typed copy was compared with two witnesses at once: the 1954 Gazette text and the Manual's text of the same rule. Where both agree against the typed copy, the typed copy is wrong. 132 rules could be aligned (30 could not, mostly rules with tables or later substitution).

- **109 errors in the typed copy**, on 67 pages and in 67 rules, are listed in `ARMY_RULES_CORRECTION_CANDIDATES_2026-12-18.jsonl` with the page in the held copy.
- **26 change the meaning or a reference.** Examples: rule 23, "not" omitted from the caution (Gazette image read); rule 204, heading cites section 169 for 179 (Gazette image read); rule 54, "defence" for "character"; rule 29, "pension" for "person"; rule 4, "change" for "charge"; rules 128 and 203, "and" for "any"; rule 150, "of" for "or" between two section numbers; rules 80, 86 and 162, a verb missing.
- 83 are typing errors that leave the sense intact.
- All are errors in the source copy, a born-digital compilation. None is an extraction error. The held wording must be preserved and the discrepancy recorded beside it.
- Only rules 23 and 204 were read from the Gazette page image. The other 107 rest on agreement of two texts, one of which is itself OCR.
- 210 further differences are places where the typed copy and the Manual agree against the Gazette text (Gazette OCR noise or a later amendment); 53 are unresolved.

The same comparison showed defects in the application's provision records for the Rules: a stray footnote digit "1" inside the text in 28 places, the letter "l" for the sub-rule number "(1)" in 20, and the table in rule 13 out of order. These are for engineering.

The commentary in the typed copy: 143 "NOTES" blocks, 35,499 of the copy's 64,246 words. Start and end anchors for each block are in the scratch area (`arq/notes_spans.json`); they are not committed because the notes are Manual commentary.
