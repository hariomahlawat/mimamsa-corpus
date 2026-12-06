# Stream A: P0 preparatory addendum, after the owner's six decisions

Prepared 2026-12-06 on `claude/v3-streamA-prep`. It follows the preparatory report (`46464edd`) and the owner's direction in [PR #101 comment 7456050942](https://github.com/hariomahlawat/mimamsa-corpus/pull/101#issuecomment-7456050942).

**Status: P0, read-only.** Nothing was built, admitted, reprocessed, OCR'd, fetched, uploaded or moved. Formal WP-0 acceptance is still pending Codex's independent execution report. Until it is recorded, P1 and later phases do not start. `88dfcc5d` and `46464edd` are preserved.

New artefacts in this folder:
- `reconcile_local_generations.py` and its summary `LOCAL_GENERATION_RECONCILIATION.json`.
- `draft_sa_f1_dispositions.py` and its output `SA_F1_DRAFT_DISPOSITIONS.json`.

The per-identity detail stays local.

## 1. Preflight (P0)

| Item | Measured 2026-12-06 |
| --- | --- |
| Disk | E: 15.6 GiB free, so about 5.6 GiB above the 10 GiB floor. C: 267.4 GiB free (5 GiB floor). New scratch goes to C: (decision 3) |
| Host | 15.8 GiB RAM, 12 logical CPUs; 3.3 GiB free at measurement because of interactive applications. The 4 GiB build cap needs at least about 6 GiB free at window start: a preflight check, with no other intensive job running |
| Pins | Canonical `f8a46dfa`, v7 `217020db` and C13 `9e3cf986` tree caches are present. The MKR-1 release of record and its evidence are untouched |
| Local inputs needed by MKR-2 | **None.** C14 and C13 originals and C14 text derivatives are **not** in the local content-addressed cache (0 of 2,383 C15 originals or derivatives cached). MKR-2 therefore needs one pinned read from the private canonical store (C14 originals about 553 MiB, texts about 19 MiB, C13 about 29 MiB). That is a routine read of our own repository at a pinned commit, scheduled for P1 and written to a new cache on C:. Nothing local is sent out |

## 2. The two local generations (decision 5: the 301 differences)

| Fact | Evidence |
| --- | --- |
| Both generations hold the same 1,965 identities. The 28 Nov assessment adds only `access_disposition` and changes `secondary_flags` | `LOCAL_GENERATION_RECONCILIATION.json` |
| **The 28 Nov assessment was derived from the *interim* access screening** (agreement 1,965 / 1,965, written two minutes earlier). Screening v2 and r2 are byte-identical and came later the same day; they agree with it on only 1,666 | screening register digests and agreement counts |
| All 301 differences are caused by the access state: 300 by `ACCESS_SCREENING_INCOMPLETE`, 1 by `ACCESS_RESTRICTED` | field-difference counts |

**Reconciliation of the 301** (each is listed locally with its proposed handling):

| 27 Nov → 28 Nov | r2 access outcome | Count | Proposed handling at P1 |
| --- | --- | --- | --- |
| NEW → ACCESS_RESTRICTED | HELD (access marking) | 1 | Keep 28 Nov: held, all derivatives withheld |
| NEW / NON_RELEVANT → IDENTITY_UNRESOLVED | HELD (unreadable or processing error) | 71 + 7 | Keep 28 Nov: held |
| NEW / NON_RELEVANT / RELEVANCE_UNRESOLVED → IDENTITY_UNRESOLVED | SCREENED_NO_MARKING_DETECTED | 87 + 123 + 12 = **222** | Keep 28 Nov provisionally (owner decision). These 222 are **candidates to recover their 27 Nov disposition**, because the only reason for the downgrade was cleared by the later r2 screening. Each change needs the r2 evidence and a recorded reviewer decision; none is automatic |

Effect: the binding provisional state is the 28 Nov one (IDENTITY_UNRESOLVED 1,062, NEW 845, NON_RELEVANT 36). At most 222 items could later move back. Local material stays under offline custody either way. None of this affects MKR-2, which contains no local items.

## 3. The 54 SA-F1 binaries: draft dispositions (decision 5)

These are draft observations for the P1 inventory, not admissions. They join the C11 preservation inventory and the C13 recovery population; all 55 binaries are matched (one C5 copy was already in the handover union).

| Set | Content (from registers) | Proposed disposition |
| --- | --- | --- |
| `c5_working_store` (48; 47 new) | Army Rules 1954 Gazette (supports **42** Army Rules knowledge-base anchors); about 25 Army Rules amendment S.R.O.s; Army Act amendment Acts 19/1955, 13/1975 and **37/1992** (3 copies); Regulations for the Army 1987 Ch. V (India Code extract); SC judgments including **Dharamvir Singh 2013**, Ranjit Thakur 1987, S.N. Mukherjee 1990, Rajbir 2015 (3 copies), N.S. Yadav 2019, Jasbir 2022, Parashotam 2023, Anvar 2014 and two 2026 rulings; Entitlement Rules 2023 (marked HELD in its id); DHC Rules ch. 6; Rajya Sabha papers 1987. Owner-approved preservation; marking scan clean within the faint-marking limit | Observed. 6 are anchor sources and are admission candidates; the rest are admission candidates pending identity, relevance and copy/rendition linking against MKR-1 (several SC judgments may be other copies of MKR-1 works). The ER-2023 item stays held until its hold reason is reviewed |
| `c12_acquired_not_ingested` (7) | SC judgments 1970–2008, previously deleted for "no military keyword" but flagged by the C11 T1 signals (service body, rank against Union); 1 needs OCR | Observed: relevance review required |

**Recommendation for the owner (scope).** The C5 statutory set closes required coverage that MKR-2 otherwise leaves open:
- the 1992 omissions of ss.75–76 and s.127;
- the Army Rules amendment chain;
- the primary Army Rules Gazette.

It is already in the private canonical store, owner-preserved and screened. I recommend adding the **C5 statutory subset** (Army Rules Gazette, amendment S.R.O.s, amendment Acts) to MKR-2 once its H-G1/H-G2 checks pass, instead of waiting for MKR-3. This is a scope change, so it needs the owner's word. Without it, the C5 set goes to MKR-3 as planned.

## 4. Derivative and register reuse (no regeneration)

- **C14 / C15.**
  - 2,383 v7 records cover 10,739 pages.
  - Page maps: 2,263 `page-map-present` and 60 `mapped`. 59 records are `review-required` (an empty page, likely image-only) and 1 is `mapped-scope-limited`.
  - Every record has `relevance: unassessed` and `application_eligible: false`.
  - **Reuse:** the in-tree `text.txt` and the v7 page maps and per-page text hashes. P1 checks text bytes against the v7 `derivative_sha256` after the pinned read.
  - Only the 59 review-required records are candidates for targeted OCR of the affected pages, not whole documents.
  - Relevance: AFT Guwahati (685) is relevant by definition. The 1,674 HC records and the remaining SC records need the brief's keyword pass, run on existing text with a logged reject list. This is a text pass, not reprocessing.
- **C13 (63).** Every page has a text layer (manifest). Composition: 10 gazette statutory items, 7 other statutory items and 46 judgments (12 SC, 34 HC). **3 carry `HOLD_MARKING_TERM_FOUND`** and stay held pending review. No OCR is needed.
- **Local (MKR-4+ only).**
  - OCR outputs: PDF pages 3,522/3,522, images 1,021/1,021, 0 errors. Configuration digests `14323ea6…` and `1224c7ca…`, Tesseract 5.3.0 `eng+hin`, 300 dpi.
  - The R6 artefact set: 45,219 records.
  - taxonomy-v2: the legal taxonomy, the provision–judgment crosswalk and subject relationships, reusable as research candidates only.
  - All of these are reusable as they stand when that tranche opens.
- **Hindi gaps (5), confirmed.** The 5 SERVED_NO_LEXICAL_PASSAGES records are the Hindi versions of the Army Act, Air Force Act, Navy Act, AFT Act and Disposal of Private Property Act (`act-…-hi`). Diagnose them in P2 by checking text presence, extraction, passage generation and tokenisation in turn, and repair only the failing artefact.

## 5. Build memory (decision 4): bottleneck and streaming plan

**Measured.**
- MKR-1 build: process-tree working set 3.47 GB; the Python process alone 1.23 GB. Build 2 3.19 GB, devbase 3.15 GB, **devdelta 3.67 GB**.
- No per-stage memory was recorded.
- The 2-second working-set sampler can miss spikes and is not the committed memory the job object enforces (`PeakJobMemoryUsed` is declared in `resources.py` but never read).
- The importer peaked at 182 MB.

**Diagnosis** (inference, with the code lines confirmed):
- About 2.2 GB of the peak sat in .NET child processes.
- `verify.py` `_run` launches KBuildVerify **without** `child_env`, so it has **no `DOTNET_GCHeapHardLimit`**.
- KBuildVerify loads the generation with `TextStoreOptions.Memory` (all corpus text in RAM) while the Python parent still holds the exchange, the population and the documents.
- KBuildAccel is capped at half the budget.

**Estimate for MKR-2 on the current code (not measured).** About 4.4–5.4 GB, scaling by pages or by records. That is above the 4 GiB cap, and DELTA would be higher. **The streaming work is therefore a prerequisite for MKR-2, not an optimisation.**

**Changes, in order of expected gain.** Every change must reproduce the current build byte for byte: identical bundle files, full-state digest, stage manifests, `VERIFY.json`, `SHA256SUMS` and `RELEASE.json` on the fixture, real-290 and MKR-1 inputs, using the `REPRODUCIBILITY.json` method.

1. **Bound S9's children.**
   - Launch KBuildVerify through `child_env` so it gets the heap cap; consider the disk text store.
   - Release the Python state before `central_b04` and the accelerator step.
   - A heap out-of-memory must refuse the build cleanly.
2. **S6.** Release `pop` and the derived data before the accelerator child starts.
3. **S2 streaming.** Write documents and derived text line by line; doc ids are already enforced to be sorted. Keep only the pages the A2 candidates need.
4. **Streamed `concat_digest` and `_jsonl_count`.** The digest is the same by definition.
5. **Lazy `Inputs`** (exchange blobs as paths, population as an iterator).
6. **Streaming strict validation in S9** (S4-02 task 4), with a differential test of the issue list.

**Instrumentation.**
- Read `PeakJobMemoryUsed`.
- Record per-stage, per-process peaks at 0.25–0.5 s, tagged by stage.

**Capacity pilot (P3).**
- Sizes: MKR-1 plus 0, about 600, about 1,200 and all 2,450 additions, stratified by source and page count.
- Modes: FULL and DELTA, on the current code and on the streamed code.
- Acceptance: projected committed peak at most 80% of 4 GiB, and a clean refusal when the hard stop is hit.

This is development work on the build tool and needs no corpus input. It can proceed with fixtures before WP-0 only as code changes on a branch, without running real-corpus builds. I have **not** started it in this session.

## 6. Coverage against statutory and judicial requirements

Registers read: the MKR-1 outcome register, the C13 acquisition manifest, the C14 execution registers, `SOURCE-LIBRARY-C5/reports/D4_AMENDMENT_AND_SUPERSESSION.md` and the AUTH-LEDGER source master register. No holdout material was read.

**Statutory.**
- **MKR-1 holds:**
  - the core Acts: Army, Air Force, Navy, AFT, Disposal of Private Property, BNS, BNSS, BSA, IPC, CrPC and Evidence Act;
  - Army Rules 1954 and the Disposal of Private Property Rules;
  - 13 sets of AFT rules;
  - the Navy Regulations and the Navy Pension Regulations;
  - 16 AFT notifications and the BPRD comparison tables.
- **MKR-2 (C13) adds:**
  - the Army Act as enacted;
  - the BNS, BNSS and BSA commencement notifications;
  - the 1950 interim rules;
  - post-2022 Army Rules amendment candidates;
  - Repealing and Amending Acts;
  - S.R.O. 2(E)/1955, among others.
- **The C14 statutory items need identity reconciliation.** Registers give no titles for D05–D07. C14-D01 (the CA01-ACT19-1955 carrier) comes from a **non-official host** and must not be admitted as an authoritative copy without official corroboration.

**Judicial.**
- MKR-1 has 4,235 judgments, all from the High Courts and Supreme Court (HC 3,867, SC 368); **it contains no AFT judgments**.
- MKR-2 adds AFT Guwahati (685 of the 1,121 linked on that bench's index), PHHC recovery 489, tier-1 extension 1,206 (mostly Delhi, Allahabad and J&K HC), curated SC 2, and the C13 judgments (12 SC, 34 HC).

**Golden test set.** It is **not in the repository** (PROGRESS records that it was never supplied), so the acceptance criterion "every golden-set source present" cannot be measured. It is an owner input.

**The five supersession cases:**

| Case | State after MKR-2 as approved | With the C5 statutory subset |
| --- | --- | --- |
| Field punishment ss.75–76 omitted 1992 | Amended Army Act text only; Act 37/1992 not admitted; effective date unresolved (no commencement provision) | Primary Act 37/1992 present |
| s.127 omitted 1992 | as above | as above |
| IPC → BNS from 1 July 2024 | Complete (codes, tables and commencement notifications) | — |
| Dharamvir Singh vs the September 2026 ruling on the 2008 Rules | Dharamvir present. The later ruling (identified in registers as 2026 INSC 993) is **absent**; a local copy is held with authentication pending. Entitlement Rules 1982 and 2008 are absent | unchanged |
| 2023 SC ruling on HC writs against AFT orders | Present (2023 INSC 265, matched on neutral citation) | — |

**Gaps, ranked by consequence.** All need later owner-authorised official-source acquisition; nothing was fetched.

1. **AFT judgments: 10 of 11 benches missing, including the Principal Bench.** This is the brief's largest-volume priority-1 source. The central portal returned 503 in C14.
2. **The golden test set** (owner input).
3. **The 2026 ruling on the 2008 Entitlement Rules; Entitlement Rules 1982 and 2008; Pension Regulations for the Army 2008; Guide to Medical Officers.** The SC search page uses a CAPTCHA, so it is reported, not bypassed. `desw.gov.in` is not on the allow-list, and adding it needs the owner.
4. **Regulations for the Army 1987** (only a Chapter V extract is held).
5. **The amendment chain:** admit the C5 instruments; obtain the Army Act notifications (s.9 active service) and the 31 C13 instruments that failed on a disallowed redirect host.
6. **Air Force Rules 1969, Regulations for the Air Force 1964, naval discipline rules.**
7. **Thin SC coverage after 2021**, and the related orders (2014 Ram Avtar, the October 2026 clarification).
8. **HC gaps:** P&H 2016–23 is thin; no HCs beyond the four held; replacement of the 12 truncated Delhi HC copies is MKR-3 (approved).
9. **The historical layer:** Indian Army Act 1911, MML editions.

For the first research edition, gaps 1 and 3–5 matter more than corpus size: they are where a commander's question would most likely fail.

## 7. MKR-2: resource allocation and execution sequence (after WP-0)

| Step | Phase | Work | Resources |
| --- | --- | --- | --- |
| 1 | P1 | Definitive inventory: observation, binary, derivative, disposition and gap registers; both local generations; the 54 SA-F1 observations; the 1,631 legacy paths; exclusion digests kept | CPU-light, below normal. Output under 1 GiB on E: |
| 2 | P1 | Pinned read of C14, C13 and C5 (about 0.6 GiB), byte-verifying the 1,692 path-identified files | New cache on C: |
| 3 | P1 | **In parallel, as code-only work:** streaming changes 1–4 and instrumentation, with byte-identity tests on fixtures and real-290 | Development; no corpus build |
| 4 | **H-G1** | Balanced cross-tabs, named exceptions; Codex confirms SA-F1/SA-F2 | — |
| 5 | P2 | C14/C13 item reconciliation; text-hash check against v7; relevance pass with a reject log; access screening of C14 on existing text; the 3 C13 marking holds; Hindi-gap diagnosis; C14-D0x identity (D01 non-official) | Text-only passes, below normal. Targeted OCR only on the review-required pages of the 59 records, if needed |
| 6 | **H-G2** | Strict validation, negative cases (R6, partial, restricted); T0 only | — |
| 7 | P3 | Capacity pilot (§5) | One exclusive window. Scratch on C: (about 25 GiB reserved); E: read-only except evidence |
| 8 | P4 | MKR-2 FULL and DELTA on the MKR-1 base; signed development inventory; independent rebuild digest | Exclusive overnight window, 4 GiB cap, below normal, low I/O. Preflight E: ≥ 10 GiB and C: ≥ 5 GiB after the planned peak (MKR-1 used 13.1 + 11.1 GiB; plan about 1.3–1.6× on C:). Abort on drift |
| 9 | **H-G3 / H-G4** | Rebuild digest; FULL/DELTA equivalence; interruption; graph/lexical parity; withdrawals; restore; the operations journey | One exclusive window per run |
| 10 | **H-G5** | Codex adverse cases; owner technical acceptance | — |

**Blockers and dependencies:**
- WP-0 formal acceptance.
- Build memory: streaming changes 1–2 are a hard prerequisite for P4.
- A golden test set from the owner.
- The scope decision on the C5 statutory subset (§3).
- Codex's SA-F1/SA-F2 confirmation.

The AFT and pension-layer gaps (§6) need owner-authorised acquisition and, for `desw.gov.in`, an allow-list change. They do not block MKR-2.
