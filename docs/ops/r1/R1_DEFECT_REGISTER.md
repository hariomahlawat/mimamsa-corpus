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
| R1-D005 | S2 | AI research | When a question names no Act, the statute lane can choose another service Act: "soldier … overstaying leave" quoted the Air Force Act | OPUS (browser) | OPEN | candidate: map service nouns (soldier/sepoy → Army Act; airman → Air Force Act; sailor → Navy Act) in the agent's instrument resolution |
| R1-D006 | S2 | AI research | "Court of inquiry, cross-examination" shows BNSS/BSA provisions ahead of Army Rule 180 | OPUS (M1 run) | FIXED (pending corpus check) | procedure cues (court of inquiry, summary/abstract of evidence → Army Rules 1954); general criminal codes ordered after service instruments (R1-D010) |
| R1-D008 | S1 | Search | "Army Rule 180" (also "Army Rule 22", "rule 180 army", "Army Rules 180") returned zero results with a non-clickable "which instrument?" chip naming the Army Act and the Army Rules. This is the commonest way an officer cites a rule | FABLE-EVAL | FIXED (pending browser check) | a Rule or Regulation provision word now implies that kind of instrument when the typed words name none ("Army" + Rule → Army Rules); falls back to the old resolution if nothing is held |
| R1-D009 | S1 | AI research | Ask "Can a High Court hear a writ petition against an order of the AFT?": top quotations were BNSS appeal provisions and AFT Act s.1; no s.30/31, no judgment. Search "Rojer Mathew" finds 63 documents | FABLE-EVAL | FIXED (pending corpus check) | without an explicitly named instrument, statute-lane and plain-ranking candidates now alternate, plain first, so on-point judgments are not pushed below word-sharing provisions; AFT cue added |
| R1-D010 | S1 | AI research | Ask "A jawan has four red ink entries. Can he be discharged…?": E1 BNSS s.187 badged Quotation; E2 AFT Practice Rules r.33. Search finds Veerendra Kumar Dubey (2015) etc. | FABLE-EVAL | FIXED (pending corpus check) | general criminal codes (BNS/BNSS/BSA, IPC/CrPC/IEA) ordered after service-law instruments unless named; jawan cue → Army Act; interleaving as R1-D009 |
| R1-D011 | S2 | Statutes | Army Rules, any rule at 1366x768: banners and headers left about 40 px of the document; the header said "Section 10" for a Rule | FABLE-EVAL | FIXED (pending browser check) | the header says Rule/Regulation by instrument type; the notes, as-of control, version candidates and relationships fold into one collapsed "Amendment notes…" disclosure |
| R1-D012 | S2 | Statutes / search | The Statutes "Army (32)" list contained AFT orders (OA 10/2025, OA 7/2023): all 604 AFT orders (doc_type "order") were treated as statutory instruments | FABLE-EVAL | FIXED | `IsStatute` excludes tribunal and court orders; the one MoD executive order stays. Unit test R1EvaluationFixTests |
| R1-D013 | S3 | Display | Internal acquisition codes in titles ("C5-ACQ-19", "PR #23 archive_acq03:", "C5C-007") | FABLE-EVAL | FIXED | labels removed at load for display and search; corpus records unchanged. Unit test R1EvaluationFixTests |
| R1-D014 | S3 | Search | The placeholder example "OA 411/2021" returned no results (not in the corpus; it came from the dev fixture) | FABLE-EVAL | FIXED | example changed to "OA 10/2019", which is held (aft-guw-576) |
| R1-D007 | S3 | AI research | Model selection is mostly undiscriminating (falls back to search rank) | OPUS (M1 runs) | QUEUED-R1.1 | model-quality issue; no extended experimentation in R1 |
| R1-C001 | S2 | Corpus | 128 register-complete C16-governed copies are not quotable: identity completeness `NOT_CHECKED` | OPUS (counts) | QUEUED-R1.1 | governed identity change; fail-closed in R1 |
| R1-C002 | S2 | Corpus | 74 HC judgments (14 register-complete) withheld at import: `C16_SERVED_TEXT_NOT_G06_BOUND` | OPUS (counts) | QUEUED-R1.1 | G06 binding repair; fail-closed in R1 |
| R1-C003 | E | Corpus | Relevance-filter correction ('invalidation' needs a service term); topic tags for service subjects | FABLE-RES inc. 6–8 | QUEUED-R1.1 | |
| R1-C004 | E | AI research | Fable increment-9 aids: authority signal, ranked second hop, glossary subjects, adjacent/unclear labels | FABLE-RES inc. 9 | QUEUED-R1.1 | unverified data inputs; need review before integration |
| R1-Q001 | — | Deployment | Isolated Windows service-installation rehearsal and restore on the target host | owner | DQ-1 (outstanding) | no separate host; no system-wide changes on the owner's machine |
