# Army Rules 1954: reconciling Astra's Batch 001 review with Fable's discrepancy records, 18 December 2026

Status: an AI reconciliation by Fable. It is not human legal review, and no correction is approved. Astra's observations are treated as preliminary independent evidence. All 138 of Astra's records are themselves marked UNRESOLVED, with the reason "Incomplete page coverage. No Part B comparison.", and none of them is a clearance.

## Astra's evidence, preserved unchanged

- **Package:** `MIMAMSA_Astra_B001_Source_Review.zip`, sha256 `04b14b14840d52c20a80ae3d049d6ea442524dfd8a49da15468171103ae0ba56`, 5,338,878 bytes.
- **Contents:** 179 files:
  - 174 PNG extracts;
  - `pairs.csv` (36 paired Gazette-to-typed comparisons);
  - `mapping.csv`;
  - `stage1.jsonl` (138 observation records);
  - `SHA256SUMS.txt`;
  - `index.html`.
- **Where it is kept:** the original is stored byte-for-byte, with a checksum file for the extracted members, in the private data area (`verification/astra_b001_source_review/`). It is not committed here because it holds binaries and page images. It has been uploaded unchanged to the private HF dataset at `verification/astra/batch_001_source_review/`, commit e9e50391fae5d8a0d3231ea9d087348e8e663df1, with INNER_MANIFEST.csv, README.md and SHA256SUMS alongside it. Opus Engineering re-downloaded it at that pinned commit and reported 0 mismatches.
- **Coverage of the 138 records:**

  | Document | Records |
  | --- | --- |
  | Entitlement Rules 2023 | 50 |
  | 1954 Gazette (S.R.O. 484) | 37 |
  | Army Rules typed copy | 28 |
  | Entitlement Rules 2008 | 23 |

## Method

1. Each of Astra's 36 pairs was matched to Fable's 132 Army Rules discrepancy records (`ARMY_RULES_CORRECTION_CANDIDATES_V2`, of which 33 are meaning-changing). Matching used the typed-copy page, then the wording on both sides. 16 pairs were matched by hand.
2. Every pair without a match was checked by Fable against Astra's image extract.
3. Each affected rule was searched for in Fable's vision transcriptions of the 21 Army Rules amendment notifications held. Gazette wording was not substituted for typed wording anywhere.

## Results

| Outcome | Pairs | Meaning-changing |
| --- | --- | --- |
| Corroborated: Astra independently observed the same difference as a Fable record | 30 (+1 partly) | 23 of Fable's 33, plus 1 partly (see note) |
| New, found by Astra only | 3 (+ part of r.80(2)) | 2 (r.201, r.80(2)) |
| Attributable to a later amendment (no defect) | 1 | 0 |
| Gazette misprint, and an amendment the typed copy did not take in | 1 | yes, if read as current |
| Disagreement on what the page says | 0 | none |

The partly corroborated pair is r.80(2). Its "if nay" error was corroborated, and its "under jurisdiction" error is new.

**Fable's meaning-changing records not sampled by Astra: 10.** Astra's sample did not include them, so they are neither corroborated nor contradicted. They are r.61, r.62 (of/on), r.80 ("shall"), r.105 (sub-rule number), r.128, r.178 (or/of), r.204 (section number), r.13 (two items) and r.72.

**Genuinely new findings: 5.** Four come from Astra and one from this reconciliation:

1. **r.201 (new, meaning-changing).** The typed copy reads "commanding officer" where the 1954 Gazette reads "confirming officer". This is the prescribed officer for section 164(2). No held notification amends r.201. Notifications not held could not be checked, so this needs human review.
2. **r.80(2) (new, meaning-changing).** The typed copy reads "officers under jurisdiction" where the Gazette reads "officers under instruction". This governs who may be present in closed court. S.R.O. 55 of 1985 inserted r.80-A but does not amend r.80(2), and no other held notification does. Needs human review.
3. **r.11 (new, sense unaffected).** The typed copy omits "those" in the phrase "not less than those of".
4. **r.23(1) (new, sense unaffected).** The typed copy omits "the" before "evidence of the witnesses".
5. **r.160(3) (new, from the reconciliation).**
   - Astra's pair shows the 1954 Gazette printing "summary of abstract". This is an apparent misprint, and the Gazette wording must not be substituted.
   - S.R.O. 17(E) of 1993, item 29, omits "or abstract" from r.160(3).
   - The typed copy still reads "summary or abstract", so it has not taken in the 1993 amendment here, although it has done so for r.54.
   - Needs human review. Do not quote the typed r.160(3) as current text without an amendment indicator.

**Attributable to a later amendment: r.54(4).** The typed copy omits "or abstract". S.R.O. 17(E) of 1993, item 13, omits those words wherever they occur in rule 54, so the typed wording matches the amended rule. No correction is needed. The historical 1954 wording should carry an amendment indicator.

**Owner determination, 18 December 2026 (later the same day; superseded for both r.201 and r.80(2), where the owner adopted the Gazette wording, see Resolutions).** The owner stated that the typed copy is correct for r.201 and r.80(2).

- Both differences are recorded as AMENDMENT_ATTRIBUTABLE_PER_OWNER.
- The typed wording is treated as the current text, so these two items get no correction and no restriction.
- The 1954 Gazette wording is historical and needs an amendment indicator.
- The amending instrument is not held in the corpus. It should be recorded when it is found.

The separate "if nay" typing error in r.80(2) remains a proposed correction. With this change, the genuinely new meaning-changing findings that need correction come down to r.160(3) only.

## P0: the caution to the accused (r.23(3))

- **The defect:** the typed copy reads "You are obliged to say anything". The 1954 Gazette page reads "You are not obliged to say anything". The typed wording reverses the caution.
- **Evidence:**
  - Astra's extract p26, an independent visual reading of the Gazette image;
  - Fable's vision transcription of the same Gazette page;
  - the Gazette OCR text;
  - the Manual provision text.
- **Amendments:** no held amending notification touches rule 23.
- **Status:** CORROBORATED_PENDING_HUMAN_REVIEW, misleading_if_quoted = true.
- **Recommendation to Opus Engineering:** a passage-level restriction on the typed r.23(3) passage, effective immediately in development builds. It should show a notice pointing to the Gazette page. Do not silently insert "not" into the typed copy. Any correction needs the agreed approval route.

## Recommended treatment (revised after the owner's instruction "don't restrict anything unnecessarily")

- **Passage restriction: r.23(3) only.** The caution is reversed, and a reader cannot see that from the typed text.
- **Annotation showing the Gazette reading next to the typed text: all other discrepancy rows (41).** The typed passage stays quotable.
- **Amendment status indicator: r.160(3)** ("or abstract" omitted in 1993).
- **No treatment: r.54(4), r.201 and r.80(2).** These are attributable to amendments.

Two borderline items are marked `owner_question`:

- r.54(5): typed "as to his defence", Gazette "as to his character";
- r.204: typed "Section 169", Gazette "Section 179".

Both read naturally, so the error is invisible to a reader. Annotation is proposed for them.

Every row is a proposal. None is a verified correction, and none is integrated.

## Resolutions (18 December, after the owner's review)

The owner agreed that the 1954 Gazette is right on r.23(3) and on rule 54. The owner asked Fable to resolve the remaining items using judgement and public sources.

| Provision | Resolution | Treatment |
| --- | --- | --- |
| r.23(3) caution | The Gazette's "not obliged" is correct. It is supported by Astra p26, Fable's vision reading, the Gazette OCR and the Manual. No held amendment touches it. A Supreme Court headnote describes the caution in the same terms. | Show the Gazette reading, with a visible note that the typed copy omits "not". The typed original stays viewable. Restrict only in builds that cannot show the correction. |
| r.54(4), last words | **Provisional** (owner, evening): the Gazette's "as to his character" is preferred, subject to checking the amendments. This is the procedure after a guilty plea, where witnesses are heard in mitigation. The 1993 amendment to rule 54 concerns only "or abstract". In the same typed compilation, the matching provision for the other trial procedure reads "character" (p155). The India Code PDF is byte-identical to the typed copy and is not counted, and neither are secondary web copies. Of the 21 amending notifications held, only S.R.O. 17(E) of 1993, item 13 ("or abstract") touches rule 54, and it does not touch these words. Opus Engineering confirmed this from the Gazette page images. Correction: an earlier version of this note cited item (17) on PDF p7 of the S.R.O. 169/1987 file as a corrigendum to Army Rule 54(5). That page also carries a Navy corrigendum (Jt Secy (Navy), CGHQ No. LW/0219), and item (17) belongs to it, so it is not an Army Rules amendment and is excluded from amendment searches. Still open: notifications not held. | Same as r.23(3). |
| r.204 heading | A heading slip. Rule 203 sits under s.169 (execution of imprisonment) and rule 204 under s.179 (pardon and remission). The typed body of rule 204 itself says "section 179", and Army Act s.179 names "the prescribed officer". | Annotation only. |
| r.160(3) | The current text omits "or abstract", by S.R.O. 17(E) of 1993, item 29. The typed copy missed this amendment, and the Gazette's "summary of abstract" is a misprint. | Amendment status note. |
| r.201 | The Gazette's "confirming officer" is retained (owner, superseding the earlier note). The commanding officer and the confirming officer can be different officers. "Commanding officer" could point to the wrong authority for a petition after confirmation. Consistent with Army Act s.164(2), which refers to an officer superior in command to the one who confirmed. | Same as r.23(3). |
| r.80(2) "under jurisdiction" | The owner decided later the same day to use the Gazette's "officers under instruction". The typed wording is a slip: the compilation's own note to rule 80 refers to officers under instructions. | Same as r.23(3). |
| r.54(4) "or abstract" | Explained by the 1993 amendment, item 13; Opus confirmed this from the Gazette image. | The typed (current) wording is quotable as is. Any display of the 1954 wording carries an amendment indicator citing S.R.O. 17(E)/1993 item 13. |
| The other 40 rows | The Gazette reading is supported by two independent readings; these are typed-copy slips. | Annotation that shows the Gazette reading. |

No passage needs to be blocked once the correction display exists. "VERIFIED_WITH_CORRECTIONS" for r.23(3) and r.54(4) rests on the owner's concurrence and is a technical check, not legal validation. Production integration still follows the approval and signing route, which remains on HOLD.

## The 46-row review (18 December, evening)

- **Package:** `MIMAMSA_Army_Rules_46_Review.zip`, sha256 `a437f4fc08043b71551f905f001019ac13b6c09e3e2d78375e84ee2a2fa61ba1`. It is preserved unchanged in the private data area and on the private HF dataset at `verification/astra/batch_001_owner_review_army_rules_46/`, commit 23005aa0a0bd019de780f646d8bf40550d988235. Opus re-downloaded it at that commit and found 0 mismatches. Fable then checked that the size (1,479,716 bytes) and the listed sha256 match the local copy.
- **What it holds:** one decision for each of the 46 rows, with 46 image extracts.
- **Coverage:** every row matched. On 41 rows it agrees with this register.

The five differences:

1. **r.80(2) "under instruction".** The review chooses the Gazette reading, whereas the owner's earlier note keeps the typed copy. Fable recommends the Gazette reading and puts the point to the owner, on three grounds:
   - the 1954 Gazette image reads "instruction";
   - the review chose the Gazette independently;
   - the typed compilation contradicts itself. Its note 2 to rule 80 (typed PDF p126) says the officers under instructions should be present in closed court, and a note at p81 also refers to them. "Under jurisdiction" appears only in r.80(2).

   **Owner decision (later):** use the Gazette wording. Treatment: SOURCE_ATTRIBUTED_CORRECTION_DISPLAY.
2. **r.54(4) "character".** The review cites an India Code copy reading "defence". That PDF is byte-identical to the held typed copy (sha256 `48f52219…`), so it is the same document and not independent evidence. The same compilation gives the parallel provision at p155 as "witnesses as to his character". No held amendment changes these words, so the owner-concurred Gazette reading stands.
3. **r.54 "or abstract".** The review's open question is answered by S.R.O. 17(E) of 1993, item 13. The typed omission is the amended text.
4. **r.160(3).** Both agree that the Gazette's "summary of abstract" is a misprint. As a further point, item 29 of the same 1993 notification later omitted "or abstract", so the right reading depends on the date in issue.
5. **r.23(1) article "the".** The review keeps both variants for retrieval. This is compatible with annotation.

**Practice point adopted from the review.** A correction display must quote the Gazette passage verbatim, from the Gazette transcription. It must not splice a corrected fragment into the typed text.

## Files

- `ARMY_RULES_ASTRA_B001_RECONCILIATION_2026-12-18.jsonl`: one row per Astra pair (36), plus one row per unsampled Fable meaning-changing record (10), giving 46 rows. Each row carries:
  - both readings;
  - Astra's image id;
  - Fable's record index;
  - category, materiality and outcome;
  - misleading_if_quoted.

## Limits

- The 21 held amending notifications are not a complete amendment history of the Army Rules. The new r.201 and r.80(2) findings stay open until the notifications not held are checked.
- Matching and checking were done by Fable, the same agent that made the original records. Only Astra's observations are independent.
