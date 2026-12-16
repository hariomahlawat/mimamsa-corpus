# Release 1: consolidated defect and improvement register

Baseline: **RC-1** (tags `r1-rc1-app` → acdc424e, `r1-rc1-corpus` → 31f96492; package `pkg-acdc424e`; generation
`R16-mkr2g-0be2b74d-20261215-21b41146`). Corrective work goes on `claude/r1-ai-research` after the baseline. The corpus
is frozen: corpus items are queued for R1.1 unless a material integrity defect needs a rebuild.

Severity:
- **S1:** material, meaning wrong or unsafe legal output, a broken core function, or data or security exposure.
- **S2:** significant quality or usability issue.
- **S3:** minor.
- **E:** enhancement.

Status:
- **OPEN**;
- **FIXED** (with commit and evidence);
- **QUEUED-R1.1**;
- **NOT-A-DEFECT** (with reason);
- **WONT-FIX-R1** (with reason).

Source:
- **OPUS:** found by the producer session;
- **FABLE-EVAL:** Fable's browser evaluation;
- **FABLE-RES:** Fable's research increments.

| ID | Sev | Area | Finding | Source | Status | Resolution / evidence |
| --- | --- | --- | --- | --- | --- | --- |
| R1-D001 | S2 | Reader | An Ask evidence item opened the reader on the page image, so the exact quoted span was not visible | OPUS (browser, RC-1 prep) | FIXED | de8a1e6f: Text view opens when a span is given. Browser: `shots/after/23_*` |
| R1-D002 | S2 | Layout | At 800–1024 px Ask kept the passage list at 440 px plus the document minimum, pushing the reader off screen | OPUS (browser) | FIXED | de8a1e6f: one-pane rule at ≤1279 px, passage list via the Results drawer. Browser: `shots/after/21_*` (before), `23_*`, `24_*` (after) |
| R1-D003 | S3 | Reader | A direct `/d/` load after a server restart threw "Cannot read properties of undefined (reading 'preview')" | OPUS (browser console) | FIXED | 2d29140b: stale active-tab guard. Browser: no new console error |
| R1-D004 | S2 | AI research | When a query named an Act ("Army Act 1950"), the statute lane ranked IPC/BNS sections first; for desertion it quoted the Disposal Act and Air Force Act | OPUS (M1 run) | FIXED | 2dd06f31: named-instrument preference. M1: Q3 now quotes Army Act s.38 |
| R1-D005 | S2 | AI research | When a question names no Act, the statute lane can choose another service Act: "soldier … overstaying leave" quoted the Air Force Act (also PE-13) | OPUS (browser) | FIXED | service-noun cues (soldier/sepoy/jawan/havildar → Army Act; airman → Air Force Act; sailor/seaman → Navy Act) order that Act's provisions first; ordering aid only. API: red-ink (jawan) question → Army Act first |
| R1-D006 | S2 | AI research | "Court of inquiry, cross-examination" shows BNSS/BSA provisions ahead of Army Rule 180 | OPUS (M1 run) | FIXED | procedure cues (court of inquiry, summary/abstract of evidence → Army Rules 1954); general criminal codes ordered after service instruments (R1-D010) |
| R1-D008 | S1 | Search | "Army Rule 180" (also "Army Rule 22", "rule 180 army", "Army Rules 180") returned zero results with a non-clickable "which instrument?" chip naming the Army Act and the Army Rules. This is the commonest way an officer cites a rule | FABLE-EVAL | FIXED | a Rule or Regulation provision word now implies that kind of instrument when the typed words name none ("Army" + Rule → Army Rules); falls back to the old resolution if nothing is held |
| R1-D009 | S1 | AI research | Ask "Can a High Court hear a writ petition against an order of the AFT?": top quotations were BNSS appeal provisions and AFT Act s.1; no s.30/31, no judgment. Search "Rojer Mathew" finds 63 documents | FABLE-EVAL | FIXED | without an explicitly named instrument, statute-lane and plain-ranking candidates now alternate, plain first, so on-point judgments are not pushed below word-sharing provisions; AFT cue added |
| R1-D010 | S1 | AI research | Ask "A jawan has four red ink entries. Can he be discharged…?": E1 BNSS s.187 badged Quotation; E2 AFT Practice Rules r.33. Search finds Veerendra Kumar Dubey (2015) etc. | FABLE-EVAL | FIXED | general criminal codes (BNS/BNSS/BSA, IPC/CrPC/IEA) ordered after service-law instruments unless named; jawan cue → Army Act; interleaving as R1-D009 |
| R1-D011 | S2 | Statutes | Army Rules, any rule at 1366x768: banners and headers left about 40 px of the document; the header said "Section 10" for a Rule | FABLE-EVAL | FIXED | the header says Rule/Regulation by instrument type; the notes, as-of control, version candidates and relationships fold into one collapsed "Amendment notes…" disclosure |
| R1-D012 | S2 | Statutes / search | The Statutes "Army (32)" list contained AFT orders (OA 10/2025, OA 7/2023): all 604 AFT orders (doc_type "order") were treated as statutory instruments | FABLE-EVAL | FIXED | `IsStatute` excludes tribunal and court orders; the one MoD executive order stays. Unit test R1EvaluationFixTests |
| R1-D013 | S3 | Display | Internal acquisition codes in titles ("C5-ACQ-19", "PR #23 archive_acq03:", "C5C-007") | FABLE-EVAL | FIXED | labels removed at load for display and search; corpus records unchanged. Unit test R1EvaluationFixTests |
| R1-D014 | S3 | Search | The placeholder example "OA 411/2021" returned no results (not in the corpus; it came from the dev fixture) | FABLE-EVAL | FIXED | example changed to "OA 10/2019", which is held (aft-guw-576) |
| R1-D015 | S3 | AI research | Rank cues incomplete: naik, lance naik, subedar (Army), corporal, sergeant (Air Force), petty officer, leading seaman (Navy) | FABLE-EVAL (RC-2 caution) | FIXED | RC-3 13767a33: added to `ServiceCues` |
| R1-D007 | S3 | AI research | Model selection is mostly undiscriminating (falls back to search rank) | OPUS (M1 runs) | QUEUED-R1.1 | model-quality issue; no extended experimentation in R1 |
| R1-C001 | S2 | Corpus | 128 register-complete C16-governed copies are not quotable: identity completeness `NOT_CHECKED` | OPUS (counts) | QUEUED-R1.1 | governed identity change; fail-closed in R1 |
| R1-C002 | S2 | Corpus | 74 HC judgments (14 register-complete) withheld at import: `C16_SERVED_TEXT_NOT_G06_BOUND` | OPUS (counts) | QUEUED-R1.1 | G06 binding repair; fail-closed in R1 |
| R1-C003 | E | Corpus | Relevance-filter correction ('invalidation' needs a service term); topic tags for service subjects | FABLE-RES inc. 6–8 | QUEUED-R1.1 | |
| R1-C004 | E | AI research | Fable increment-9 aids: authority signal, ranked second hop, glossary subjects, adjacent/unclear labels | FABLE-RES inc. 9 | QUEUED-R1.1 | unverified data inputs; need review before integration |
| R1-Q001 | — | Deployment | Isolated Windows service-installation rehearsal and restore on the target host | owner | DQ-1 (outstanding) | no separate host; no system-wide changes on the owner's machine |

## Fable RC-1 product evaluation (15 Dec 2026)

Source: `claude/v3-fable-corpus-qualification` 1324ac2c, `legal_knowledge/audit_work/V3-FABLE/P_product_eval/2026-12-15/`.
- 38 findings, none Critical.
- Fable's Ask verdicts on RC-1: good 5 of 16, mixed 4, poor 7.

The verification below ran on the head build, serving a copy of the candidate site on port 5197, signed in as evaluser
and evaladmin.

| PE | Sev | Disposition | Resolution / evidence |
| --- | --- | --- | --- |
| PE-01 | S1 | FIXED (R1-D008) | API: "Army Rule 180/22/13", "rule 180 army", "Army Rules 180" and "AR 180" give the chip "Rule N · Army Rules, 1954" and 43–151 documents |
| PE-02 | S2 | FIXED (R1-D014) | placeholder OA 10/2019 → 2 documents |
| PE-03 | S2 | QUEUED-R1.1 | a bare "rule 180" still searches all instruments; this is by design, since no instrument is named. Ranking Rules first for a "rule" word is an enhancement |
| PE-04 | S2 | QUEUED-R1.1 | any-word matching and result counts: a search design change |
| PE-05 | S2 | QUEUED-R1.1 | lookup by reported citation where only the neutral citation is recorded |
| PE-06 | E | QUEUED-R1.1 | synonym and concept suggestions |
| PE-07 | S2 | QUEUED-R1.1 | ordering by court level (overlaps Fable increment 9's authority signal) |
| PE-08 | S2 | QUEUED-R1.1 | the discovery-only share is the frozen corpus state (R1-C001, R1-C002) and cannot change without a rebuild |
| PE-09 | S3 | FIXED (part) | "(untitled; see curation_note)" is replaced by the document number. The amazonaws host is the official SCI storage URL actually fetched, so it is shown as is; better wording is queued for R1.1 |
| PE-10 | S2 | FIXED | at 1100–1599 px the opened filter panel takes a column and the results move right (browser, 1366x768) |
| PE-11 | S1 | FIXED | lane interleaving (R1-D009, R1-D010). An undiscriminating selection is now headed "Retrieved passages (search order)" with a visible "Not sorted by relevance" notice. API: the red-ink question returns the Army Act, Amarendra Kumar Pandey and Narain Singh |
| PE-12 | S1 | FIXED (R1-D009) | API: the AFT writ question returns S Jayakumar Nair, the AFT Act, Balwant Singh v AFT, Maj Gen Shri Kant Sharma (two passages) and Gursewak Singh |
| PE-13 | S2 | FIXED (R1-D005) | service-noun cues |
| PE-14 | S2 | FIXED | Ask states "Not in this library: Coast Guard Act …" (API field `not_held`). The same applies to Army, Navy and Air Force Orders cited by number |
| PE-15 | S2 | QUEUED-R1.1 | omitted-provision awareness in Ask; the Statutes page already shows the omission |
| PE-16 | E | WONT-FIX-R1 | synthesis is off by design in R1 |
| PE-17 | E | WONT-FIX-R1 | latency of the local CPU model; no model experimentation in R1 |
| PE-18 | S3 | FIXED | Esc cancels a running question wherever the focus is |
| PE-19 | E | QUEUED-R1.1 | prompting for incomplete questions |
| PE-20 | S3 | QUEUED-R1.1 | duplicate passages from two held copies of one instrument |
| PE-21 | E | QUEUED-R1.1 | contrary authority |
| PE-22 | S2 | QUEUED-R1.1 | feedback free text and the admin view of it |
| PE-23 | S3 | QUEUED-R1.1 | an on-screen explanation of the "Partial" badge (a tooltip exists) |
| PE-24 | S2 | FIXED (R1-D011) | browser: the text of rule 180 is on the first screen at 1366x768 and 1024x768; the contents stay beside the text down to 900 px |
| PE-25 | S2 | NOT REPRODUCED | head build at 1366x768: the Evidence panel sits beside the document and the toolbar is visible |
| PE-26 | E | QUEUED-R1.1 | the section number in citations |
| PE-27 | S3 | QUEUED-R1.1 | a notice on the last page; "no hits" shown while a passage is marked |
| PE-28 | S2 | FIXED (R1-D012, R1-D013) | API: 108 statutes, no tribunal orders, no internal codes. The two Army Rules entries (compilation and Gazette copy) remain: they are separate held copies, queued for R1.1 |
| PE-29 | S3 | FIXED (part) | the label now reads "Rule 180". Headings running on into the text come from extraction: R1.1 |
| PE-30 | S2 | FIXED (part) | internal codes are gone from candidate labels and version ids. New wording: "Corpus revision", "Access rules version", "Meaning-based search is not included in this release". The AUTH-LEDGER disclosure stays (governance) |
| PE-31 | E | FIXED | the as-of control now sits inside the folded provision notes |
| PE-32 | E | QUEUED-R1.1 | Graph usability |
| PE-33 | S2 | FIXED (part) | Commander shows the same labelled discovery excerpt as Ask, under the same rule (`AgentDiscoveryAllowed`) (browser, /c/court-of-inquiry). Linking judgments is queued for R1.1 |
| PE-34 | S3 | FIXED | an empty title now gives a message. The version line and the Updated column read the API's camelCase dates (browser verified) |
| PE-35 | E | QUEUED-R1.1 | Word and PDF export |
| PE-36 | E | QUEUED-R1.1 | admin conveniences |
| PE-37 | S3 | QUEUED-R1.1 | edition grouping by shared notification number |
| PE-38 | E | QUEUED-R1.1 | layout density |

## Fable RC-2 re-test (pkg-2f181044) and RC-3 corrections

Re-test record: `claude/v3-fable-corpus-qualification` 8ff82c42, `.../P_product_eval/2026-12-15/RC2_RETEST.md`.

**Fable's verdicts on RC-2**
- **FIXED:** PE-01, 02, 10, 11, 14, 24, 28, 31, 33, 34 (empty title).
- **FIXED (label only):** PE-29.
- **PARTLY:** PE-12, PE-13, PE-30, PE-09.
- **FIXED with a remainder:** PE-18 (focus after Esc).
- **STILL REPRODUCED:** PE-25, with the left search column open.

**Ask verdicts on RC-2**
- Q04 moved from poor to good, and Q14 to good.
- Q15 is acceptable.
- Q16 and Q08 moved from poor to mixed.
- Q06 is unchanged: one passage, and the leading case is absent.
- Q10 has not improved. This is PE-15, queued for R1.1.

RC-3 corrections (app `13767a33`, package `pkg-13767a33`, SHA256SUMS 410dd38d…, verify ok):

| Item | Resolution | Evidence (RC-3 package on the candidate-site copy) |
| --- | --- | --- |
| PE-25 | from 1280 to 1599 px the opened Evidence panel takes its own column | browser, 1366x768, left search column open, `/d/act-army-1950?p=19`: panel left 1046 px, toolbar right 1038 px, no overlap |
| PE-12 / Q08 | the service or tribunal cue is read from the user's question, not only the planned sub-query. Under such a cue the general criminal codes leave the statute lane and go last in the plain ranking | API: the AFT writ question gives E1 AFT Act, E2 Maj Gen Shri Kant Sharma, E3 Ranbir Singh Rathaur, E4 Inderjeet Kumar, E5 Army Rules; no BNSS |
| Fable caution (codes not hidden) | a criminal code mentioned by any name (IPC, CrPC, BNS, BNSS, BSA, Sanhita, Evidence Act…) switches the cue rule off | API, "A soldier committed theft in March 2024. Is he charged under the IPC or the BNS?": Army Act plus the BNS/IPC correspondence table (3 passages) |
| R1-D015 | rank cues added: naik, lance naik, subedar, rifleman, gunner, sapper, signalman (Army); corporal, sergeant, warrant officer (Air Force); petty officer (Navy) | unit tests 239 of 239 |
| PE-30 remainder | the search run line shows "word search only" in place of "semantic search not part of B1" (the API value is unchanged and asserted by C16 tests); "T0 Research only" now reads "Research only: not legally reviewed". The AUTH-LEDGER disclosure stays (governance) | build plus tests |
| PE-18 remainder | after a cancel, focus returns to the question box | code |
| PE-09 remainder | the storage host shown as source is the actual official fetch URL | QUEUED-R1.1 (wording) |
| PE-13 remainder | Army Act s.39 absent for Q16; two judgments concern other uniformed forces | QUEUED-R1.1 (ranking quality) |

**Fable regression addendum** (RC2_RETEST.md §5, on RC-2):
- **Q11, second trial:** mixed → good. BNSS double-jeopardy provisions are kept, Army Act s.121 is now E2, and Purushottam and CrPC s.300 are retained. **No regression** from ordering the codes after service law.
- **Q10:** not a regression; this is still PE-15.
- **Ranks:** sepoy, jawan and soldier all routed to the Army Act; no rank-related miss.

Fable's only remaining pre-release item, PE-25, is fixed in RC-3 (evidence above). RC-3's code-mention rule keeps Q11's behaviour.

**Fable RC-3 confirmation** (RC2_RETEST.md §6, commit 249fafa4, pkg-13767a33, 1366x768):
- **PE-25:** FIXED. All toolbar buttons are visible with the search column open.
- **Q08:** improved and acceptable for R1. No BNSS; AFT Act, then the SC decision on ss.30/31, Ranbir Singh Rathaur and Inderjeet Kumar.
- **Criminal-code caution:** no regression (Q11 and Q10 unchanged from RC-2).
- **Fable's conclusion:** "RC-3 can go to Codex acceptance".

New R1.1 items from this confirmation:

| ID | Sev | Area | Finding | Source | Status |
| --- | --- | --- | --- | --- | --- |
| R1-D016 | S3 | Reader | With the Evidence panel open at 1366 px, the Original/Text switch is squeezed ("Ori") and the page needs a sideways scroll at fit-width | FABLE-EVAL (RC-3) | QUEUED-R1.1 |
| R1-D017 | S2 | AI research | Q08: AFT Act ss.30/31 (the appeal provisions) are not retrieved themselves; s.1 is shown instead | FABLE-EVAL (RC-3) | QUEUED-R1.1 |

Corpus metadata item (2026-12-16; raised by Fable from the T12 review, extended by a check of all titles carrying a research reference):

| ID | Sev | Area | Finding | Source | Status |
| --- | --- | --- | --- | --- | --- |
| R1-D018 | S2 | Corpus metadata | Six notifications still carry a research working title ending in an internal reference (C5C-nnn), with number and issue date null although the text prints both. Three titles are also misleading: they say "possible Army Rules amendment", and none is one | FABLE-EVAL; text of the held copies | OPEN: correct through the metadata correction route, next corpus revision |

Printed in the held text, for the correction (values to be re-read from the original before they are recorded):

| doc_id | Printed number | Printed date | What the text is |
| --- | --- | --- | --- |
| c13-g1-ar-post2022-246457 | S.R.O. 19(E) | 12 June 2023 | Air Force Act 1950, s.12: women eligible for enrolment as Agniveervayu. Title misleading |
| c13-g1-ar-post2022-254308 | S.R.O. 15(E) | 17 May 2024 (title says 22 May) | Navy Act 1957, s.184: Naval Ceremonial, Conditions of Service and Miscellaneous (Amendment) Regulations, 2024. Title misleading |
| c13-g1-ar-post2022-273809 | S.R.O. 10(E) | 24 June 2026 | Jan Vishwas (Amendment of Provisions) Act 2026, s.1(2): commencement of serial number 16. Title misleading |
| c13-g1-bns-comm-252353 | S.O. 850(E) | 23 February 2024 (title says 24 February) | BNS 2023 commencement |
| c13-g1-bnss-comm-252354 | S.O. 848(E) | 23 February 2024 (title says 24 February) | BNSS 2023 commencement |
| c13-g1-bsa-comm-252352 | S.O. 849(E) | 23 February 2024 (title says 24 February) | BSA 2023 commencement |

The dates in the titles may be the Gazette publication dates; the notification date is the printed one above. Until the
correction, the answer screen derives the service of a listed document from the Act its passage names (derived, not recorded).

| ID | Sev | Area | Finding | Source | Status |
| --- | --- | --- | --- | --- | --- |
| R1-D019 | S2 | Corpus metadata | `ca01-cda-army-pension-part-i` is the Pension Regulations for the Army, Part I (2008), but is recorded as a judgment with the title "(untitled; see curation_note)" and no date. It is therefore not treated as regulations anywhere (provision lookup, labels, editions notice) | Held copy, p. 3 and pp. 126 to 135; Fable | OPEN: correct with the next corpus revision |

| ID | Sev | Area | Finding | Source | Status |
| --- | --- | --- | --- | --- | --- |
| R1-D020 | S1 | Statute notices | For the BNS, BNSS and BSA the app states "No commencement notification for this code is identified in this library" and the reasoning view says the date is not established. Untrue: S.O. 850(E), 848(E) and 849(E) of 23 February 2024 are held (R1-D018). The sentence was fixed text; the library was never searched. Affects RC-3 | Found while answering Fable's question on T03 to T05 | FIXED on the R1.1 branch (read from the notification's text, exceptions included, source of the date stated). RC-3 is frozen and unchanged |

Sweep of the 5,027 documents recorded as judgment or order, for other misfiled documents (asked for by Fable, 2026-12-16). Test: no court, no parties and no date; or an unusual id; or a placeholder title; or an opening page that reads as a gazette, cause list or memorandum.

| ID | Sev | Area | Finding | Status |
| --- | --- | --- | --- | --- |
| R1-D019 (extended) | S2 | Corpus metadata | Only `ca01-cda-army-pension-part-i` lacks court, parties and date together, and only it is a regulation filed as a judgment. It was not shown in any recorded answer run | OPEN |
| R1-D021 | S3 | Corpus metadata | `aft-guw-1032` is a tribunal cause list, not a decision | OPEN |
| R1-D022 | S3 | Corpus metadata | `xorder-armed-forces-tribunal-act-removal-of-difficulties-order-2008` is a statutory order of the Government. The type `order` is also used for court orders, so code that tests for "judgment or order" treats it as case law | OPEN |

Limit: the opening-page test is a word pattern, not a reading of every document.
