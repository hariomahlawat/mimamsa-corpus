# Release 1: consolidated handover to Codex for focused acceptance of RC-3 (15 Dec 2026)

> **Outcome (15 Dec 2026):** Codex ACCEPTED RC-3 WITH CONDITIONS (d484e3f4). Condition 1 (release media) is satisfied apart from signing (ccbe356c). Conditions 2 to 4 are open. See `R1_RC3_ACCEPTANCE_RECORD.md`.

This is a handover for review. It grants and requests no approval. The following stay reserved to the owner:
- production signing (**on HOLD**);
- merges to `main` (PR #101 is not merged);
- legal-authority promotion (AUTH-LEDGER stays at v0);
- HF modifications;
- deployment on the target host.

Per the owner's instruction, no further development, corpus rebuild or repeat verification happens before Codex
acceptance. **RC-3 is frozen.**

## 1. Frozen identities

| Component | Identity | How to check |
| --- | --- | --- |
| Application | tag `r1-rc3-app` → `13767a33acf8ccc908243781e2d99e468c47623c`, branch `claude/r1-ai-research` | `git rev-parse r1-rc3-app^{}` |
| Corpus spec | tag `r1-rc3-corpus` → `31f964922727050ca81df5862079c9e328eff1b5`, branch `claude/r1-corpus-sc1`; unchanged from RC-1 (`r1-rc1-corpus`) | |
| Corpus generation | `R16-mkr2g-0be2b74d-20261215-21b41146`, development-signed, S9 VERIFIED | `records/documents.jsonl` sha256 `e4ea11067200b63256b4ef7bad1c8273774e9e917622db70a701eb852ea087ff` in `<SCRATCH>\r1-candidate\site` |
| Offline package | `<SCRATCH>\r1-pkg\pkg-13767a33`: 339 files, `SHA256SUMS` sha256 `410dd38d6db66add755608c2703076aa23b5680919cc720e3ca8178b68531178`; files set read-only | `r1_package.py verify --package …`: ok, no missing files, no hash mismatches (re-verified at freeze) |
| Local model | Qwen3 1.7B ONNX CPU int4, inside the package and checked against `MODEL_SHA256SUMS` | the app refuses a mismatching model |
| Record | `<SCRATCH>\r1-rc\RC3_PACKAGE.json` | |
| Earlier baselines kept | RC-1: `r1-rc1-app` acdc424e and `pkg-acdc424e` (SHA256SUMS 7a18948e…). RC-2: `pkg-2f181044` (89b33485…) | superseded; not modified |

The documentation commits after `13767a33` (registers, records, this handover) change no code.

## 2. How RC-3 came about

1. **RC-1** was assembled on the frozen mkr2g corpus. It is described in `R1_RC_RECORD.md` and `R1_RELEASE_NOTES_DRAFT.md`.
2. **Fable's independent browser product evaluation of RC-1**, on an isolated instance (a copy of the candidate site with
   its own database and test accounts):
   - record: branch `claude/v3-fable-corpus-qualification` 1324ac2c, folder
     `legal_knowledge/audit_work/V3-FABLE/P_product_eval/2026-12-15/`;
   - 38 findings, none Critical;
   - Ask verdicts: good on 5 of 16 questions, mixed on 4, poor on 7;
   - search was fast and exact.
3. **Corrective cycle**, recorded in `R1_DEFECT_REGISTER.md` with evidence for every item:
   - RC-2 (`2f181044`) came first;
   - Fable then re-tested it (8ff82c42);
   - RC-3 (`13767a33`) followed;
   - Fable confirmed RC-3 (249fafa4): *"From my side RC-3 can go to Codex acceptance."*
4. **Disposition of the 38 findings:**
   - 17 fixed in full or in part, PE-25 included (fixed in RC-3);
   - 2 won't-fix for R1 (synthesis, model latency);
   - 19 queued for R1.1.
5. **Result:**
   - Fable's three first-rank items are fixed: "Army Rule N" search, unranked statute passages leading Ask, and the
     statute reader showing no rule text on the first screen.
   - Q04, Q14 and Q11 are now good. Q08 and Q16 are mixed or acceptable. Q15 is acceptable.
   - No regression: the criminal codes are still shown where the question concerns them (Q10, Q11).

## 3. Review scope: what changed since RC-1

Review `git diff r1-rc1-app..r1-rc3-app -- app/b1` (commits bb045559, 0f38bbdc, 45a11736, f6fac467, 13767a33).

### 3.1 Logic that needs Codex's judgement

1. **`SearchService.AgentCandidates(query, k, admit, question)`**, used only by the research agent:
   - When no instrument is named, statute-lane and plain candidates alternate, plain first. An explicit name ("Army Act
     1950") puts the statute lane first (`NamedInstrument(out explicitName)`).
   - `ServiceCues` maps service nouns, ranks and procedures to an instrument (soldier → Army Act; court of inquiry → Army
     Rules; AFT → AFT Act).
   - The general criminal codes (BNS, BNSS, BSA, IPC, CrPC, IEA; `GeneralCode`) are ordered after service law. Under a
     service cue taken from the **user's question**, they leave the statute lane and go last in plain ranking.
   - Any mention of a code (`CodeMention`: IPC, CrPC, BNS, BNSS, BSA, Sanhita, Evidence Act…) switches this off.
   - **Check:**
     - these change order and inclusion only;
     - every candidate still passes the caller's `Admit`, which applies quotation and discovery eligibility and boundary
       exclusion;
     - the claim verifier is unchanged.
2. **Identifier scoping in `SearchService`:**
   - A Rule or Regulation provision word adds that kind word to `ResolveInstrument` when the typed words name no kind.
   - If the result is NotHeld, it falls back to the earlier resolution.
   - The same logic holds when the query is empty.
3. **`DocumentRecord.IsStatute`:** tribunal and court orders are excluded. Before this, all 604 AFT orders (doc_type
   "order") counted as statutes, in search scoping, the statute lists and the provision index. Only one MoD executive
   order remains a statute.
4. **`DocumentRecord.CleanTitle`:** applied at load. It strips internal acquisition labels ("(C5-ACQ-nn)", "(C5C-nnn)",
   "PR #23 archive_acq03:") and replaces the "(untitled…" placeholder with the document number. Records, hashes and the
   import are unchanged; only the titles held in memory change.
5. **`SearchService.NotHeldInstruments`:** a new display-only Ask response field, `not_held`. It is filled when a named
   Act, Rules, Regulations or Code, or a numbered Army/Navy/Air Force Order, resolves to nothing held. Wording: "absence
   here does not mean the instrument does not exist".
6. **Commander `discovery_excerpt` (`Api.Workspace.ProvisionDto`):**
   - set only when `!QuotingPermitted && AgentDiscoveryAllowed(d)`, which is the same rule Ask already uses for discovery
     excerpts;
   - labelled "Discovery only … not a quotation";
   - **Please confirm this matches the owner-approved discovery policy.**

### 3.2 UI only (no data or eligibility effect)

- **Files:** `assistant.js`, `pages.js`, `research.js`, `workspace.js`, `ui.js`, `app.js`, `app.css`, `index.html`.
- **Ask:**
  - a visible "Not sorted by relevance" notice and the heading "Retrieved passages (search order)" when the model does not
    discriminate;
  - a "Not in this library" notice;
  - Esc cancels from anywhere, and focus returns to the question box.
- **Statutes:**
  - Rule and Regulation labels;
  - the notes and the as-of control fold into one disclosure;
  - contents beside the text down to 900 px.
- **Layout:**
  - at 1100–1599 px the filter panel takes its own column;
  - at 1280–1599 px the Evidence panel takes its own column.
- **Studio:**
  - an empty title gives a message;
  - reads the camelCase dates.
- **Wording:**
  - "word search only" (the API value "not part of B1" is unchanged and asserted by C16 tests);
  - "Research only: not legally reviewed";
  - "Corpus revision";
  - "Access rules version".
  - The AUTH-LEDGER v0 disclosure is retained on purpose.
- **Example in the search box:** a held case number, OA 10/2019.

### 3.3 Earlier R1 changes, already in RC-1 (included for completeness)

- **Statute lane and named-instrument preference:** 91420ff2, 2dd06f31.
- **Planner prompt:** 928c3863.
- **Exact-span reader and narrow Ask layout:** de8a1e6f, 2d29140b.
- **Corpus side (`claude/r1-corpus-sc1`):**
  - R11 every-page text-layer check, f0c8b2df;
  - completeness register v3.2 (2,149 entries);
  - held copies v2 (247 = 224 owner isolations + 23 damaged).
- **Review focus on the corpus side:**
  - the fail-closed paths of R11;
  - the evidence for each isolation entry.

## 4. Verification on record (not repeated, by instruction)

| Check | Result | Build |
| --- | --- | --- |
| Corpus build S2 / S9; diff against mkr2e | register applied to 2,147, refused for 2 (R11, J&K); held copies 247 of 247 matched; S9 VERIFIED; 224 documents removed (isolations); otherwise only `source_copy.completeness` changed | mkr2g |
| Candidate import | 5,138 documents verified, refused [] | mkr2g |
| Served quotation eligibility | 2,005 quotable; 3,128 discovery-only (reconciled in release notes §4) | RC-1 |
| Backup, restore and rollback journey (C16 S3-C, test data, disposable databases) | ok, 133 of 133 checks; RC-2 and RC-3 change no storage, import or restore code | RC-1 |
| Focused unit tests (fixture site built from the dev fixture, not the holdout) | 239 of 239, including `R1EvaluationFixTests` | RC-3 |
| Search API on the real corpus | "Army Rule 180/22/13" and their variants resolve to the Army Rules (43–151 documents); the Statutes list shows 108 instruments with no tribunal orders and no internal codes | RC-2 / RC-3 |
| Ask on the real corpus (one run each) | AFT writ question: AFT Act, Maj Gen Shri Kant Sharma, Ranbir Singh Rathaur, Inderjeet Kumar, with no BNSS. Red-ink question: Army Act, Amarendra Kumar Pandey, Narain Singh. Coast Guard question: "Not in this library". IPC/BNS question: codes kept | RC-2 / RC-3 |
| Browser (1366 and 1024 px) | rule 180 text on the first screen; filter and Evidence columns with no overlap (measured); Commander discovery excerpts; Studio message | RC-2 / RC-3 |
| Independent evaluation (Fable) | re-tests on RC-2 and confirmation on RC-3: no regression | RC-2 / RC-3 |
| Package | built, verified, run from the package against a copy of the candidate site, and re-verified at freeze | RC-3 |

## 5. Points that need Codex specifically

1. The six logic items in §3.1, especially the eligibility neutrality of items 1 and 6.
2. **SC-4 signed whole-file copies (516 in the frozen register v3.2, of which 495 meet the final quotation policy; corrected from 517 after Codex acceptance d484e3f4, recount of `app/kbuild/config/completeness_register.json` at `r1-rc3-corpus`. The build plan's 524 is the pre-isolation register v3):** the signature chain, revocation and signing time are not
   validated. SC-4 is evidence about the file carrier, not legal authentication. It must not be used to resolve legal applicability.
3. **C16 identity completeness:** 128 register-complete governed copies are not quotable because their identity
   completeness is `NOT_CHECKED`. This needs a governed change (R1.1 item 2.1).
4. **74 High Court judgments withheld at import** (`C16_SERVED_TEXT_NOT_G06_BOUND`), 14 of them register-complete. They
   are withheld fail-closed; the repair is R1.1 item 2.2.
5. **Provision-level quoting**, and the three preliminary copies (IPC, Evidence Act, Pension Regulations Part I): not
   applied.

## 6. Remaining limitations (also in release notes §5)

**Research and corpus**
- Research quality is uneven. Ask still answers some questions weakly:
  - Q06: the disability-pension leading case is absent;
  - Q10: offence date against the 1 July 2024 changeover;
  - the operative appeal sections (AFT Act ss.30/31) are not retrieved themselves.
- The local model often does not discriminate between passages. This is disclosed on screen.
- 3,128 of the 5,138 documents are discovery-only, including the Army Rules 1954. Their exact text is labelled as not
  a quotation.

**Product scope**
- No synthesis. Answers take 35–65 s on CPU, and one question runs at a time.
- No legal review: AUTH-LEDGER is v0, and nothing is legally verified.

**Deployment**
- One generation change per service start (V3A-16).

## 7. Outstanding deployment qualifications (must be done before operational use)

- **DQ-1, isolated Windows service-installation rehearsal:**
  - covers virtual service accounts, the ACL probe matrix, database probes, the firewall, reinstall or uninstall
    keeping data, and the filled-volume VHDX preflight;
  - the owner has no separate host, so it is deferred by owner decision;
  - it must not be run on the owner's development machine, because that would make system-wide changes.
- **Host prerequisites (added after the Codex media differential 5bbbb973), checked within DQ-1 before the first start:**
  - the .NET and ASP.NET Core x64 runtimes at the `runtimeconfig.json` versions;
  - the **Microsoft Visual C++ v14 x64 Redistributable**, which ONNX Runtime and GenAI import (`vcruntime140*.dll`, `msvcp140*.dll`). Confirm `HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64` `Installed=1` and record its version; if it is absent, install Microsoft's latest supported v14 x64 redistributable from offline media;
  - Windows 10 or Server 2016 or later, for the UCRT.

  None of these is shipped. See `MEDIA_INVENTORY.json` `host_prerequisites`.
- **FG-REAL-RESTORE-TEST:** restore on the owner's offline host. The journey above was at fixture level.
- **Production signing:** on HOLD. The package and the generation are development-signed.

## 8. Where things are

| Item | Location |
| --- | --- |
| RC-3 record, and the RC-2 record it extends | `docs/ops/r1/R1_RC2_RECORD.md` (RC-3 section) |
| RC-1 record | `docs/ops/r1/R1_RC_RECORD.md` |
| Release notes draft | `docs/ops/r1/R1_RELEASE_NOTES_DRAFT.md` (written at RC-1; does not yet describe the RC-2/RC-3 corrections) |
| Defect and improvement register, with evidence | `docs/ops/r1/R1_DEFECT_REGISTER.md` |
| Prioritised R1.1 register | `docs/ops/r1/R1_1_IMPROVEMENT_REGISTER.md` |
| Fable's evaluation, re-test and confirmation | branch `claude/v3-fable-corpus-qualification` (1324ac2c, 8ff82c42, 249fafa4), `.../P_product_eval/2026-12-15/` |
| Evaluation instance | `http://127.0.0.1:5197`, running from `pkg-13767a33` on a disposable copy of the candidate site; local only |
| Producer ledger | `<SCRATCH>\successor\LEDGER.md` |

## 9. Not done, by instruction or by gate

- Production signing: on HOLD.
- Merge to `main` (PR #101): not merged.
- Legal-authority promotion: none.
- Protected evaluation and holdouts: not accessed.
- System-wide changes: none.
- Corpus rebuild after mkr2g: none.
- Soak or extended model experimentation: none.
