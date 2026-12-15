# Release 1.1: prioritised improvement register

**What this is:** every item queued out of Release 1, ranked for planning R1.1.
- Baseline: **RC-3**. The application is tag `r1-rc3-app`, commit 13767a33. The corpus is tag `r1-rc3-corpus`, commit
  31f96492, generation `R16-mkr2g-0be2b74d-20261215-21b41146`.
- Sources:
  - `R1_DEFECT_REGISTER.md`, with R1-* and PE-* ids;
  - Fable's product evaluation, research increments 4–9 and re-tests;
  - the owner's POST-R1 corpus backlog.
- Items marked **(owner)** need an owner decision before work starts.
- Items marked **(Codex)** need Codex's governed review.

Nothing here is authorised for work by this register. R1.1 scope is set by the owner.

## Priority 1: legal research quality (the largest gap in Fable's evaluation)

Fable's Ask verdicts on RC-1: good 5 of 16, mixed 4, poor 7. After RC-3 the remaining weak cases are Q06, Q10 and
Q16, plus Q08's provisions.

| # | Item | Ids | Notes |
| --- | --- | --- | --- |
| 1.1 | Awareness of omitted, commencement and savings provisions in Ask: a question about an omitted provision, or about an offence before or after 1 July 2024, should surface the commencement and savings text and the omission | PE-15 (Q09, Q10) | the Statutes page already shows omissions; the data exists |
| 1.2 | Retrieve the operative provision, not the short-title section: AFT Act ss.30/31 for appeals and writs, Army Act s.39 for overstaying leave, Army Rule 13 for red-ink discharge | R1-D017, PE-13 remainder, Q04 remainder | provision-lane ranking by heading and subject |
| 1.3 | Ordering by authority: reasoned Supreme Court and High Court judgments above short single-bench orders; label orders given without reasons | PE-07, R1-C004 | Fable increment 9 aid; its data inputs need verification first |
| 1.4 | Model selection mostly undiscriminating (falls back to search rank) | R1-D007, PE-11 residual | model or prompt work; R1 shows a visible "not sorted" notice |
| 1.5 | Leading case absent for the disability-pension question | Q06 | probably 1.3 plus discovery-only status (see 2.1) |
| 1.6 | Contrary and limiting authority; second hop from a provision to its authority, showing pairs that may differ | PE-21, R1-C004 | never state which prevails |
| 1.7 | Prompting for incomplete questions | PE-19 | |
| 1.8 | Duplicate passages from two held copies of one instrument | PE-20 | |
| 1.9 | Labels for adjacent and unclear judgments (80 adjacent, 18 unclear) and for CAPF case law | R1-C004 **(owner: CAPF retention)** | |

## Priority 2: corpus quotability and integrity (governed; needs a corpus build)

| # | Item | Ids | Notes |
| --- | --- | --- | --- |
| 2.1 | C16 identity completeness for 128 register-complete AFT copies (currently not quotable) | R1-C001 **(Codex)** | the largest quotability gain |
| 2.2 | G06 binding repair for 74 High Court judgments withheld at import (14 of them register-complete) | R1-C002 **(Codex)** | |
| 2.3 | Discovery-only share (3,128 of 5,138); the Army Rules 1954 are discovery-only | PE-08 | follows from 2.1, 2.2 and completeness evidence |
| 2.4 | Relevance-filter correction ('invalidation' must also need a service term); never use a keyword match alone as the relevance test | R1-C003 | Fable increments 7 and 8 |
| 2.5 | Topic tags: posting, compassionate posting, pro rata pension, NOC or discharge for civil employment, premature retirement | R1-C003 | |
| 2.6 | 17 unreadable OCR texts (Delhi 2025, repairable from the native layer); 149 copies labelled 'ocr' that have native text | backlog | |
| 2.7 | R11 recommendations 3–4 (dpi scan heuristic, draw order); recording of hidden-offset text | backlog | |
| 2.8 | SC-3 law reports; SC-4 signature-chain validation; SC-5 | **(Codex)** | |
| 2.9 | Provision-level quoting; Army Rules appendices; Pension Regulations 2008 metadata (mislabelled as a judgment) | backlog **(Codex/owner)** | |
| 2.10 | Two Army Rules entries (compilation and Gazette copy); edition grouping by shared notification number | PE-28 remainder, PE-37 | |

## Priority 3: search

| # | Item | Ids |
| --- | --- | --- |
| 3.1 | Any-word matching inflates counts; better phrase and all-words defaults | PE-04 |
| 3.2 | Lookup by reported citation where only the neutral citation is recorded | PE-05 |
| 3.3 | A bare "rule N" should rank Rules first | PE-03 |
| 3.4 | Synonym and concept suggestions ("time limit" → the limitation section) | PE-06 |
| 3.5 | Wording for the source host of Supreme Court judgments (the official storage URL) | PE-09 remainder |

## Priority 4: UI/UX and operational usability

| # | Item | Ids |
| --- | --- | --- |
| 4.1 | Reader with the Evidence panel open at 1366 px: the Original/Text switch is squeezed and the page needs a sideways scroll | R1-D016 |
| 4.2 | Statute headings run into the first words of the provision | PE-29 remainder |
| 4.3 | Section number in citations; last-page notice; "no hits" shown with a marked passage; on-screen meaning of "Partial" | PE-26, PE-27, PE-23 |
| 4.4 | Feedback free text and the admin view of it | PE-22 |
| 4.5 | Graph usability (form-based entry, internal status codes) | PE-32 |
| 4.6 | Word and PDF export from Studio | PE-35 |
| 4.7 | Admin conveniences: pick rather than type document ids, times in the log, actor names, account actions | PE-36 |
| 4.8 | Layout density, banner footprint, Ask results width | PE-38 |

## Priority 5: deployment qualification (outstanding; must be done before operational use)

| # | Item | Ids |
| --- | --- | --- |
| 5.1 | **DQ-1:** isolated Windows service-installation rehearsal (virtual service accounts, ACL probe matrix, database probes, firewall, reinstall and uninstall keeping data, filled-volume VHDX preflight) **(owner: host)** | PD-R1-B5-HOST |
| 5.2 | Restore on the owner's offline host (FG-REAL-RESTORE-TEST); RC-1 passed the fixture-level journey, 133 of 133 | OG-8 |
| 5.3 | Memory under repeated in-process generation switching (V3A-16); R1 allows one change per service start | V3A-16 |
| 5.3a | CI evidence for 5.3 (15 Dec 2026). PR #104 at `cf09ddc5`, run 49562280133 (`pull_request`): `V3aActivationLifecycleTests.RepeatedSwitchesInTheRealWebHostReleaseEverySlotAndPlateau` failed. `private_mb_external` first window 321.9 MB, last window 346.8 MB, tolerance 24 MB, slope 2.098 MB per switch. The `push` run 49562272312 of the same commit passed. Owner decision: track under V3A-16 and merge #104. The threshold is unchanged, and the test still runs on every b1 job, so further failures remain visible until V3A-16 closes | V3A-16 |
| 5.4 | Production signing **(owner: on HOLD)** | |
| 5.5 | **Web service database role.** In R1 the web service connects as the database owner, as in every accepted journey (S3-C, Mkr1 scale operations, S3 acceptance, V3r2 lifecycle), because it runs `EnsureSchemaAsync` (identity, policy, Studio, graph) at start and `<prefix>web` has no CREATE. For R1.1: move schema creation to setup or activation, run the web as `<prefix>web`, and extend the probe matrix to a started web service. Raised by the Codex review of PR #105. R1 mitigations: loopback-only listener; the service registry key is readable by SYSTEM and Administrators only | PR #105 |
| 5.6 | **Activation pipe and the maintenance identity.** The R1 web's activation pipe admits only its own service identity: `ControlChannelOptions.AllowedSids` is not set from configuration in `Mimamsa.Web/Program.cs`. An operator-run `Mimamsa.Activation` (activate, rollback) is therefore refused on a Windows service installation. The accepted journeys ran the web in-process or under the same identity. Fix: make the allowed SIDs configurable (for example Administrators, or a dedicated maintenance service SID), have Setup configure them, and prove it in the windows-services CI. Until then the guided Setup refuses corpus updates and rollbacks on a service installation (`GENERATION_CHANGE_UNAVAILABLE`); the bundle's `capabilities` will name `activation-pipe-maintenance-identity` once supported. Found by the Codex review of PR #105. | PR #105 |
| 5.7 | **Bundle text files and line endings.** The bundle copies its documents and root text from the working tree. The same commit therefore yields different bytes under `core.autocrlf=true` (CRLF) than in a freshly written working copy (LF): `6e0ed895` and `50ae6e06` differ in `README-FIRST.txt` and three docs only by line endings. Fix: pin `eol` for the shipped text files in `.gitattributes`, or have `offline_bundle.py` read shipped files from the git object store (`git show <commit>:<path>`). Then record the source commit in `BUNDLE.json`. | R1-RC3 reassembly |

## Not planned for R1.1 unless the owner decides otherwise

- **PE-16, synthesis:** off by design.
- **PE-17, local model latency:** no model experimentation.

## Added by repository housekeeping (15 Dec 2026)

See `docs/repository/HOUSEKEEPING_2026-12-15.md` §8.

| Item | Priority | What |
| --- | --- | --- |
| HK-1 | P2 (safeguard) | Port the crawler's `require_https` and fetch-time pinned-integrity check (`integrity_problem`), with their tests, from the unmerged ACQ pull requests #8/#17/#23, with the DESW allow-list (#9). Their branches are retained for this. (#7 was found already incorporated; see `D8_PROTECTION_PLAN.md` §5.) They were never carried into the release line. R1 is unaffected, because its build fetches from HF with pinned hashes |
| HK-2 | P5 (reproducibility) | Repository-wide `.gitattributes` line-ending policy, deterministic .NET build (`PathMap`, `ContinuousIntegrationBuild`), root `.gitignore` hardening. Changes package identity, so not on RC-3 |
| HK-3 | P3 (data quality) | Identical OCR text for two different Delhi HC writ petitions (C13-A1-OCR); duplicate c14_safety screenshot |
| HK-4 | P1 (evaluation integrity) | **COMPLETE (15 Dec 2026):** tracked C11/C12/C13/OCR/probe sets reclassified as development benchmarks by owner decision; see `docs/governance/DISCLOSURE_AND_EVALUATION_REGISTER.md` §2 |
