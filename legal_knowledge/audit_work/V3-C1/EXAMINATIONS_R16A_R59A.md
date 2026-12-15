# Examinations: r.16A NOTES and r.59A (owner decision 2, 2026-12-07)

**This is not legal validation.** These are two AI-assisted examinations of locally held official sources. They are not a legal review, and they do not authenticate any source. AUTH-LEDGER stays at v0. When two models agree, that is not proof they are right (standing rule 7). No human reviewer has been appointed, as the owner directed.

## Method

The two examinations ran independently in separate subagents. Each read only held local files, and neither saw the other's work.
- **Examination A** worked page-image-first. It rendered pages to PNG and read them, then checked the text layer.
- **Examination B** worked text-layer-first. It surveyed every held Gazette PDF for "16A", "59A" and "NOTES", then checked page images.

Each was told to argue *against* the reading it found weaker. The plan was a third, adversarial pass on any point where they disagreed. They did not disagree on either question, so no third pass ran.

**Verification.** Every quotation below was re-matched by regex against the PDF text layer when this file was written (C1 session, 2026-12-07). The text layer is OCR of an older scan, so the Gazette quotations keep its errors ("Thee rules may bt called").

### Sources (all held read-only; none downloaded for this work)

| Ref | Instrument | Held file sha256 (prefix) | Pages used |
| --- | --- | --- | --- |
| G1979 | Gazette of India, Part II s.4, No. 30, 28 July 1979: S.R.O. 188 (Army (Amendment) Rules, dated 4 June 1979) | `7edc4de1` | 8, 9 |
| G1982 | Gazette of India, Part II s.4, No. 45, 13 Nov 1982: S.R.O. 246 (dated 12 Oct 1982) | `d283767e` | 9, 11 |
| G1993 | Gazette of India Extraordinary, Part II s.4, No. 13, 6 Dec 1993: S.R.O. 17(E) (Army (Amendment) Rules, 1993) | `e9bf2114` | 11, 12, 14, 16 |
| IC | India Code compilation of the Army Rules, 1954 (C1 source) | `48f52219` | 29, 30–32 |

The Gazette files are Stream A's held archive copies. They are the same files that ARMY-RULES-CHAIN-01 cites with `IMAGE_CHECKED` status.

## Question 1: are the r.16A "NOTES" statutory or explanatory?

**Conclusion (both examinations): the NOTES are statutory in origin, but in the compilation they are retained 1979 text that was not re-enacted in 1993. They are not part of the current rule 16A, and they are not India Code explanatory notes either.**

### Evidence

1. **Origin.** G1979 p.8 prints S.R.O. 188 (made under s.191 of the Army Act), which inserted rules 16A, 16B and 16C. Inside the inserted rule 16A it prints a caption and lettered items. The OCR text of p.8 reads: *"…on grant of Permanent Commission (Special List), whichever is the earliest. NOTES;— (a) A substantive Lieutenant Colonel (Time Scale) belong- ing to the Defence Research…"*. Items (a), (b) and (c)(1)–(2)(i)–(v) continue onto p.9. The wording matches IC pp.30–32 item for item, allowing for OCR. So the NOTES were made by the notification itself, as part of the rule as inserted.
2. **Substitution in 1993.** G1993 p.12, clause 3, reads: *"3. For rule 16A of the said rules, the following rule shall be substituted, namely :— "16A. Re irement of Officers.—(1) Officers shal be retired…"*. Clause 1(2) on the same page reads *"They shall come into force on the date of tfeii publication in the Official Gazette."* The publication date is 6 Dec 1993.
3. **No NOTES in the substituted text.** The substituted rule 16A runs from G1993 p.12 to p.14. It ends with *"…as applicable, shall conti- nue to be so governed."* and then clause 4 follows: *"4. In rule 16-B of the said rules, the word "com- pulsory" shall be omitted."* Pages 12–14 print no NOTES caption and none of the items (a)–(c). Both examinations checked this on the page images (A: `1993_p12/p14`; B: `r1993_p11/p14`). Both also searched the text layer of all 22 pages and found no "NOTES" in the substituted rule.
4. **The compilation keeps them.** IC p.29 prints the 1993 form of rule 16A (sub-rules (1)–(6), with the 1988 Explanation). IC p.30 then prints a centred "NOTES" caption followed by the 1979 items (a)–(c). In the C1 records this is one note item at held-text offsets 38385–42775, pages 30–32.

### Readings weighed (adversarial)

- **Reading S (still operative):** the NOTES survive because the 1993 clause substituted only the rule's operative text. *Against:* "For rule 16A … the following rule shall be substituted" replaces the whole rule, and the 1979 NOTES were printed inside that rule. Nothing in G1993 saves them. Both examinations found this reading weaker.
- **Reading E (India Code editorial notes):** the NOTES are explanatory notes added by the compiler, like the "AA.s." notes elsewhere. *Against:* their text is in G1979, a statutory instrument. They have no "AA.s."/"AR" cross-reference style, and they make substantive provision ("shall be retired"). Both found this reading weaker.
- **Reading R (adopted):** the text is statutory in origin, displaced by the 1993 substitution, and retained in the compilation as legacy text.

### Confidence and residual doubt

- Origin: **high**. Displacement in 1993: **medium-high**.
- Not held: any 16A amendment between 1993 and 2019 other than those in ARMY-RULES-CHAIN-01. The 2019 amendment (S.R.O. 17(E)/2019, AR-034) and the 2022 amendment (S.R.O. 6(E)/2022, AR-035) are recorded in the chain, but the compilation does not reflect them. Their effect on rule 16A was not examined here.
- Whether a court or the Ministry treats the 1979 NOTES as surviving is a **legal question for review (roadmap C6)**. These examinations do not decide it.

### Effect in C1

- The NOTES item stays in `explanatory_notes`, outside rule text, as before.
- It is now marked `note_class: "statutory_origin_not_reenacted_1993"` with `note_class_basis` citing this file, through the committed `note_classes.json`.
- Every other note item gets `note_class: "explanatory"`. That is the compilation's default and is **not individually verified**.
- No MUST may rest on this item.

## Question 2: should r.59A have a Gazette-sourced "omitted" record?

**Conclusion (both examinations): yes. Rule 59A was inserted by S.R.O. 246/1982 and omitted by S.R.O. 17(E)/1993 with effect from 6 Dec 1993. The compilation prints nothing for it, so its record has `text: null` and draws its evidence from the Gazette.**

### Evidence

1. **Insertion.** G1982 p.11: *"S.R.O. 246.—In exercise of the poweis conferred by section 191 of the Army Act, 1950 (46 of 1950)… 2. In the Army Rules, 1954, after rule 59, following rule shall be inserted, namely :—• "59A. Accused competent witness for defence.— person accused of an offenco before a court martial shall be ft competent witness for the defence…"*. The instrument is dated *"New Delhi, the 12ih October, 1982"* and the Gazette issue is dated 13 November 1982. **No commencement is stated**, so the insertion's effective date is `null` (chain AR-017: NOT_STATED_PENDING_ADVICE, AQ-05).
2. **Omission.** G1993 p.16, clause 17: *"17. Rule 59-A of the said rules, shall be omitted."* Clause 1(2) on p.12 puts the instrument in force on publication, which is 6 Dec 1993 (chain AR-029: STATED_IN_INSTRUMENT).
3. **Not in the compilation.** In IC, rule 59 is followed directly by rule 60. No omission line for 59A is printed, unlike rules 25 and 172–176.
4. **Related (candidate only).** Clause 15 of G1993 substitutes rule 58. The examinations noted that the new rule 58 carries provisos that cover the same ground as 59A (the accused as a witness). This is recorded as a candidate relation for review. It is not an edge.

### Readings weighed

- **No record (the status quo):** the corpus is cut from the compilation, which prints nothing. *Against:* a manual-index id with no record looks like a gap. Owner decision 2 asks for the history to be held. A question about evidence given by the accused at a court martial held in 1983–1993 needs to know that 59A existed.
- **Gazette-sourced omitted record (adopted):** status `omitted`, text `null`, two history entries, and Gazette evidence with sha and page. Rule text is never reconstructed from OCR.
- **Not held:** S.R.O. 235/1991 (raised during the examinations as a possible intermediate amendment). It is not in the archive. If it touched rule 59A, the history is incomplete.

### Effect in C1

`gazette_sourced_records.json` (committed) defines `rules-army-rules-1954#r59a` with:
- `record_source: "gazette"`;
- `text: null` and status `omitted`;
- history `inserted` (S.R.O. 246/1982, effective `null`) and `omitted` (S.R.O. 17(E)/1993, effective 1993-12-06, STATED_IN_INSTRUMENT);
- `gazette_evidence` with file sha256 and pages.

The builder places the record after r59. The r.59A entry in `no_record_reasons.json` is withdrawn: it is kept and marked superseded, not deleted.
