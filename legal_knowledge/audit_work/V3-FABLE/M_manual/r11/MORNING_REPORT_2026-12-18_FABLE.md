# Mimamsa R1.1: independent overnight report (Fable), morning of 18 December 2026

Scope: independent research and evaluation only. No product change, no corpus change, no model training, no paid service, no formal acceptance set opened. All gradings and checks below are AI work and are not legal approval.

## Summary

- **Whole-provision answers are better than clause extracts** when the right provision is retrieved: 40 of 45 acceptable against 33 (blind grading, confirmed against the key). Through the app's own retrieval it is 22 of 45; almost every failure is retrieval, not presentation.
- **Retrieval is the binding constraint.** On 28 fresh questions the app found the expected provision for 12 of 18 single-rule questions and 8 of 37 provisions on multi-issue questions. Splitting a question into its issues before searching raised a trial set from 7 to 31 of 40.
- **The 2023 Guide to Medical Officers should not be cleared for quotation.** 15 of 22 sampled pages fail the accuracy rule fixed in advance, mostly on numbers and tables; the page-confidence flag caught none of them.
- **Statement base grew by 119 tonight** (403 supplementary in all, base 1,684). None is independently checked yet.
- **Not done:** the fresh 60-question comparison of all four arms has not been run by engineering yet, so there is no new blind result for the structured-statement arm.

## 1. Comparative answer quality

Batch 2 (148 answers, graded blind, grades confirmed by engineering against its key). Scale: acceptable / incomplete / unsafe / nothing usable.

| Arm | Evidence | Acceptable | Incomplete | Unsafe | Median length |
| --- | --- | --- | --- | --- | --- |
| Clause extracts (earlier batch, same 45) | app retrieval | 19 | n/a | 0 | shorter |
| Whole provisions | app retrieval | 22 | 23 | 0 | 2,060 characters |
| Clause extracts (earlier batch) | correct provision supplied | 33 | n/a | 0 | shorter |
| Whole provisions | correct provision supplied | 40 | 5 | 0 | 3,415 characters (longest 12,046) |
| 7B model, verified | correct provision supplied | 9 | 13 | 8 | short |

- **Causes, whole provisions through the app:** 21 of 23 incomplete answers are missing evidence (retrieval); 2 should have abstained and did not.
- **Causes with the correct provision supplied:** 2 dropped a needed provision (cut-off at four items), 1 retrieval, 2 abstention. No incorrect interpretation, because nothing is interpreted.
- **Length is the cost.** Whole provisions are complete but long; an officer gets the answer inside two to twelve thousand characters with no order of importance.
- **The 7B model** gave 8 unsafe answers out of 45 even with the right text supplied; five took a fact the question had left open. The verifier rejected several answers I read as correct. I agree with keeping generation off.
- **Structured statements:** no new blind result. The planned four-arm run on my 60 fresh questions (clause extracts, whole provisions, statements, statements plus supplement) is agreed with engineering under four conditions (arms frozen before the questions are opened; one run; supplement pinned; the supplement arm reported as not blind because I wrote both). The answer key of 131 required points is frozen and unopened. Grading will be done when the lettered files arrive.
- **Limitation:** one grader, AI; "acceptable" means the needed text is shown and nothing wrong is said, not that a lawyer has approved it.

## 2. Retrieval on unseen questions

Two closed development sets, run once through the app's assistant on the frozen R1.1 build as an ordinary user. They are now spent as blind sets.

| Set | Result |
| --- | --- |
| 18 single-topic Army Rules questions | Expected provision in the six evidence items: 12. Only in the "also close" list: 1. Absent: 5 (plea of guilty, plea of previous trial, no-case submission, who may not sit, promulgation) |
| 10 multi-instrument questions (37 expected provisions) | In evidence: 8 of 37. No question fully covered. 3 more only in "also close" |

Systematic causes:

- **Fixed mix of six items.** Every reply has about three Act or Rules passages, one Regulations paragraph and two judgment passages, all labelled relevant. On single-rule questions the Regulations and judgment slots are usually off the point; on multi-issue questions three statute slots cannot hold four provisions.
- **No issue split.** The three planned queries rephrase the whole question.
- **Trial of the split** (six of the new scenarios, open development material): whole question 7 of 40 listed provisions; one query per issue, merged, 31 of 40. Caveats: I wrote the issue questions knowing the provisions; the merged list is 15 to 24 items, so it needs ranking; provision detection was by heading match.
- **Plain procedural words** still miss the rule when the rule's heading uses a term of art (special plea, plea in bar, closing of prosecution case).
- **Not tested tonight:** abbreviations and historical applicability as separate sets (earlier results stand); the closed sets Q, V, W and all formal sets remain unopened.

## 3. Structured statements

| File | Records | Source | State |
| --- | --- | --- | --- |
| Five files to 17 December evening (offences, offence notes, trial rules 28 to 66, 75 to 94, 98 to 104 and 151 to 163) | 284 | Act, Rules, Manual notes | single extractor, unchecked |
| Army Act sections with none before (enrolment, privileges, unsound mind, property of deceased, execution of sentences; 33 sections) | 48 | Act text | single extractor, unchecked |
| Army Rules with none before (restrictions on activities, lost proceedings, death-sentence petitions, warrants, collective fines, prescribed officers; 17 rules) | 32 | Rule text | single extractor, unchecked |
| Manual notes under sections 38, 45, 63 | 39 | Manual commentary only, each statement says so | single extractor, unchecked |
| **Supplement total** | **403** | | none human-reviewed |

- Every quote in every record is machine-checked as an exact substring of the text the app serves; 0 failures. That proves the anchor, not the reading.
- Statutory text, rule text and Manual commentary are in separate files with separate verdict labels. No judicial-interpretation records were added: I did not search judgments tonight.
- Each record carries its unit, quote, state and open question (for example: amended text not verified against the amending instrument; appointment titles as printed).
- **Independent check:** requested from engineering for all eight files (duplicates against the base, a seeded accuracy sample without my notes, separation of Manual records). Not yet done.
- **Still without statements:** Army Act sections 1, 4, 5, 7, 192 to 196; Army Rules 1, 3 to 10, 25, 190; Manual notes under most offence sections other than 38 to 41, 45, 48, 63; Regulations paragraphs; judgments.
- Base count is 1,684 (engineering's reconciliation; my earlier 1,839 was a counting artefact).

## 4. Corpus acquisition and qualification

- **Guide to Medical Officers 2023** (record: `records/GUIDE_MEDICAL_OFFICERS_2023_QUALIFICATION.md`):
  - Completeness: passes (contents, page run and last page agree; 13 text-less pages listed).
  - Source: official DESW site, Government letter effective 21 September 2023; no authority status assigned.
  - Extraction accuracy: **fails.** 22 pages sampled under a rule fixed in advance; 7 pass, 15 fail. Wrong page and paragraph numbers on all four contents pages, lost or wrong table values, a wrong percentage in a worked example (I confirmed this one against the image), lost comparison signs. Prose pages are clean.
  - Recommendation: keep it discovery-only; if quotation is wanted, re-extract with table handling and have a person proofread tables, contents and forms; clear prose pages by range.
- **Annexures to the 2023 Rules (16 pages):** legible by eye; OCR confidence 44 to 76; low-confidence, not quotable until read.
- **Acquisition routes (web search only, nothing downloaded):**
  - Pension Regulations for the Army 1961: no official copy online. The DESW page lists only the 2008 Parts I and II (which say they supersede 1961), the Air Force 1960 and Navy 1964 regulations, and the 2023 Rules with Guide. An unofficial copy exists on a private site; not usable as a source. Route: a copy from the owner or the pension authority, entered through Admin upload.
  - Regulations for the Medical Services of the Armed Forces 2010: found only on a commercial document site. Same route.
  - Leave rules: nothing by title on official sites; one Ministry of Defence file with "leave" in its name is a lead I did not open.
  - Entitlement Rules 1982 and Guide 2002: not on the DESW regulations page; the 1982 Rules exist only as pages inside the compendium already held.
- **Waiting on engineering:** path of the 28 metadata corrections; extracted text of the 24 pension files for the OCR review list.

## 5. Product usability (ordinary user, R1.1 build, view only)

What works:
- A provision page shows the text, the Manual's notes, a status word, Manual chapters that cite it, provisions it points to and related Regulations paragraphs. Omitted sections are marked.
- The assistant never states a conclusion it cannot support, and warns that discovery passages are not quotations.

Problems, in order of effect on an officer:
1. **No direct answer and no order of importance.** Six passages, about 3,000 characters, each labelled relevant, including ones that are not.
2. **Army Rules are never quotable.** All 52 Army Rules passages in 28 replies were "discovery only"; only the Act and the Tribunal Act were quotable (52 of 168 passages). For procedure questions the governing text is always the unquotable one.
3. **"Amended" with no detail.** The status says amended but not by what or when, so the officer cannot tell which text applied on his date.
4. **No judgments from the provision page.** Related judgments are reachable only by searching.
5. **Some Regulations links are loose** (a paragraph on civil and military court jurisdiction under the rule on hearing a charge).
6. **Repeated notice.** "No service named, Army law shown" appeared on 21 of 28 replies; it should be a one-time setting.
7. **Speed.** 12 to 20 seconds a question, nearly all in query planning.
8. **Missing facts are not asked for.** A question that turns on rank, date or active service gets the same six passages as one that states them.

## 6. Remaining substantive deficiencies

- Retrieval for multi-issue questions and for plain-language procedure questions (section 2).
- No tested way to present a whole provision briefly without dropping its conditions.
- Statements: all 403 supplementary records are single-extractor and unchecked; 145 base records sit in the human review queue; none is human-reviewed; no judgment-derived statements.
- Amendment history is not linked to instruments, so "governing version" cannot be answered.
- OCR documents: the confidence flag does not find pages with wrong numbers; no OCR document should be made quotable on that flag alone.
- Corpus gaps: Pension Regulations 1961, medical services regulations, leave rules, earlier Guides; Army Rules text remains discovery-only.
- Legal review: no Legal Reviewer is appointed; every status above is AI-reviewed at most.

## 7. Recommendations for consolidating R1.1

1. **Ship whole-provision display as the answer form, generation off**, with relevance ordering and a visible cut-off, and measure it on the fresh 60 before adoption.
2. **Add an issue split before retrieval** (one search per issue, merged and ranked) and fill evidence slots by score, not by document type. Test on the twelve scenarios in `records/ISSUE_FRAMEWORK_AND_DEV_SCENARIOS.md`, then on an untuned set.
3. **Ask for the deciding fact** (rank, date, active service, how the punishment was awarded) when the statements show the answer turns on it.
4. **Qualify the Army Rules copy for quotation** next; it is the largest single usability gain for procedure questions.
5. **Keep the 2023 Guide discovery-only** and adopt the page-sample accuracy check for every OCR document proposed for quotation.
6. **Run the independent check of the 403 supplementary statements** before any of them feeds a displayed answer; keep Manual-only records labelled as the Manual's view.
7. **Show what amended a provision and when**, from the footnotes already captured at section level.
8. **Owner decisions needed:** whether to supply copies of the 1961 Pension Regulations, the medical services regulations and the leave rules; who acts as Legal Reviewer.

## Disagreements and limits recorded

- Engineering's verifier and my reading disagree on several model answers (it rejected answers I graded acceptable); unresolved, and moot while generation is off.
- The supplement arm cannot be evaluated blind by me on the fresh 60; a second author's questions are needed for that.
- All retrieval figures here are from 28 questions and six scenarios: indicative, not acceptance results.
