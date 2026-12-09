# V3 consolidated closure register (producer side)

**The one register** for reconciling producer work against Codex's corrective-action packages and the owner's
directives.

- **Maintained by:** the Stream A coordinating session.
- **Authority:** the findings are Codex's `V3-INDEPENDENT-ASSURANCE/DEFECTS.md` and `ASSURANCE.md`, on branch
  `codex/v3-independent-assurance` at `97af4ec9089022ed71bd9998f992ca2bd1d1fada`. The owner accepted them for
  corrective action on 2026-12-09.
- **Who closes what:** Codex owns the independent reruns and every closure disposition. Here a finding moves at most
  to **READY FOR CODEX** (a fix and its evidence are on an immutable pin). It is never marked closed by the producer.
- **Not changed here:** Codex's reproductions, adverse cases and acceptance criteria.

**Status values:**
- OPEN: not started.
- IN PROGRESS: a producer branch is active.
- PARTIAL: part of the required action is on a pin.
- READY FOR CODEX: the producer considers the scope complete and the evidence is pinned.
- CLOSED (Codex): only on Codex's disposition.
- HELD: needs an owner decision or a resource window.

## CA packages → V3A findings

**Approved by the owner on 2026-12-09.** The CA-01–CA-06 framework is accepted. V3A-01 to V3A-16 remain the canonical
independent finding IDs. Every finding gets its own reconciliation row in the next section, including any deferred
work. Codex retains all independent dispositions.

| CA | Package | V3A findings | Producer branch / pins | Status | Evidence achieved | Remaining (Codex criteria) |
|---|---|---|---|---|---|---|
| CA-01 | WP-1 byte-based image occurrence: inline, repeated and masked draws, and empty declarations | V3A-01 (P1), V3A-06, V3A-14; V3A-12 (runtime, partial) | `claude/v3a-01-wp1-occurrence` from `e99a368a`; R1/R2 runtime at `03658563` (pushed) | IN PROGRESS; V3A-12 PARTIAL | R1 B (zlib 1.3.1 gate) and R2 B (extractor runtime VERIFIED/UNVERIFIED/UNRECORDED) on `03658563`; R1 C proposal | Byte-derived empty/occurrence claims; inline, repeat, form and mask handling; reason codes per unsupported class; real-corpus empty-list audit (needs a **resource window**); portable memory cap (V3A-12) |
| CA-02 | WP-2 G06 bound to the exact served and indexed derivative | V3A-02 (P1) | importer IR-1/IR-2 `dfe9fae8`; D-3 successor `169d43a7` / `019c769c`; `claude/v3a-02-g06-binding` from `e99a368a` | PARTIAL | IR-1 quarantines unbound served text (7 tests). D-3 successor binds G06 to the served page OCR for 113 copies (identical rebuilds; 26+108 tests). Publication is waiting on owner D-3 Q1–Q4 (`D3_DECISION_Q1_Q4.md`). | Equality checks at S4, S5, activation and API; a negative test with a substituted OCR selection under a valid signature; unverified bytes kept out of verified paths; the D-3 generation published to HF and rerun by Codex |
| CA-03 | Incomplete-source quotation and synthesis restrictions, with explicit recovery links | V3A-03 (P1), V3A-07 | copy links `82ab8465`, `321810e0`, `684ca4cb` + HF `fc51640c` (`stream-a-mkr2`); `claude/v3a-03-incomplete-source` from `e99a368a` | PARTIAL | 9 recovery links ("linked, never merged") in schema, data and HF, re-verified by re-download. 22 manual-recovery items listed. | Completeness carried to snippet, detail, citation, export and API; fail closed on quotation and synthesis; conservative classifier; links that transfer no quotability |
| CA-04 | C2 treatment export gates | V3A-04 (P1), V3A-08 | `claude/v3a-04-c2-export-gate` from `eb33cf5b` | IN PROGRESS | — | Export held by default; binding to source, quote, identities and final decision; adverse outcomes fail closed; the schema fixed and checked strictly |
| CA-05 | Strict C4 disclosure coverage | V3A-05 (P1 for publication) | `claude/v3a-05-c4-strict-coverage` from `eb33cf5b`; re-examination `18792753` | PARTIAL | Comparison set completed (7,347 inputs with provenance and hashes; the 31 undocumented C5 copies excluded, owner direction 2). Both indexes rebuilt; C4 original preserved. Whole-revision strict gate 8 → 0 failing. The 12-word residue (941 matches, 93 files) referred to C4 for classification. | Pinned, authenticated index required in the release path; empty or wrong indexes rejected; coverage proof; canary tests on every output surface; C4 classification of the 941 (22 V3 files first) |
| CA-06 | Exact-release S5–S9, offline lifecycle and resource conditions | V3A-13, V3A-16; ASSURANCE "G / integrated release test coverage" | `e99a368a` (items 4–7 record); later lifecycle branch | PARTIAL / HELD | S5–S9 at eb33cf5b: signed bundle, REF_IMPORT, refusal codes and verdicts identical to corrected-r3; all digest changes trace to the S1 code inventory. Research install: 32/32 probes. Safeguards: 70/70 and 29/29 tests, with mutation runs. | Activation-enabled journeys on disposable infrastructure; production-equivalent swap lifecycle (V3A-16, stays OPEN); offline media install; resource-specific refusal diagnostics (V3A-13); Codex's own fresh-cache rebuild in a coordinated **resource window** |

## Per-finding reconciliation (canonical IDs V3A-01 to V3A-16)

Every finding is reconciled on its own row, whether or not work is deferred.

| V3A | Sev | CA | Codex required action (summary) | Producer work / branch | Status | Deferred? Reason | Evidence to hand Codex |
|---|---|---|---|---|---|---|---|
| V3A-01 | P1 | CA-01 | Derive empty and occurrence claims from PDF bytes; inline, repeat, nested-form and mask handling; quarantine unknown classes; real-corpus empty-list audit | `claude/v3a-01-wp1-occurrence` | IN PROGRESS | Real-corpus audit waits for the exclusive window | Synthetic adverse cases; audit script with resource estimate; the audit result after the window |
| V3A-02 | P1 | CA-02 | Bind source, selected derivative and locator; check equality at S4, S5, import, activation and API; substituted-OCR negative test | importer `dfe9fae8`; D-3 `169d43a7`/`019c769c`; `claude/v3a-02-g06-binding` | PARTIAL | D-3 publication waits for owner Q1–Q4 | IR-1 tests; D-3 checks; layer-by-layer equality tests; the served D-3 lineage in the window |
| V3A-03 | P1 | CA-03 | Carry completeness to snippet, detail, citation and export; fail closed on quotation and synthesis; alternates only once equivalence is established | copy links `684ca4cb` / HF `fc51640c`; `claude/v3a-03-incomplete-source` | PARTIAL | — | Surface-by-surface negative tests; how links are presented |
| V3A-04 | P1 | CA-04 | Hold treatment export; bind release, source, quote, identities and final decision; adverse outcomes fail closed | `claude/v3a-04-c2-export-gate` `15e0dc42`, report `f24ffaf5` (base `eb33cf5b`) | **OPEN** (Codex differential 2026-12-09: the four original adverse cases are held, but a fresh control still exports a supported FOLLOWS edge whose target document is absent from the pinned release manifest. Fix committed as `ef5df98a`: the target document must be in the same pinned verified release, with its bytes re-hashed; hold reasons `TARGET_NOT_IN_RELEASE*` / `TARGET_BYTES_*`; Codex's control added as a test, plus 7 target-provenance tests; coordinator re-run 155 passed. External targets are not implemented; a policy proposal for review is in `V3A_FIXES/C2_EXTERNAL_TARGET_POLICY_PROPOSAL.md`. Open item: the target proposition's quote is not yet verified at its line.) | Exporting the 24 cleanly bound edges needs a verified release and a binder run (light, to be scheduled) | Export held by default; Codex's synthetic case refused under all 4 dispositions; 25 gate tests; none of the 49 edges exports now (reasons listed); coordinator re-run 148 passed, 1 failure also present on the base |
| V3A-05 | P1 (publication) | CA-05 | Pinned, authenticated index in the release path; reject empty or wrong indexes; coverage proof; canaries on output surfaces | `18792753` + correction; `claude/v3a-05-c4-strict-coverage` | PARTIAL | — | Index manifest and pin; canary tests; whole-revision scan results |
| V3A-06 | P2 | CA-01 | Independent render occurrence and transform oracle; reason codes for masks, colour spaces, encodings, truncation, repeats and inline images | `claude/v3a-01-wp1-occurrence` | IN PROGRESS | Corpus-wide concordance waits for the window | Synthetic oracle tests; the 24-PDF disagreement set re-measured |
| V3A-07 | P2 | CA-03 | Conservative completeness classifier; structure, xref and revision checks | `claude/v3a-03-incomplete-source` | IN PROGRESS | — | Codex's three classifier cases as regression tests |
| V3A-08 | P2 | CA-04 | Fix the C2 schema (`modality_basis.enum`); strict schema checks and runtime parity | `claude/v3a-04-c2-export-gate` `15e0dc42` | READY FOR CODEX at candidate pin (Codex: the active schema validates under Draft 2020-12 at `15e0dc42`; final integration still to be checked) | The pinned vendored fixture is left byte-identical as provenance; a corrected generated schema sits beside it | Corrected schema passes `check_schema`; 10 schema tests; the 9×8 basis/modality grid agrees with the runtime rules; store refuses to load without `jsonschema` |
| V3A-09 | P2 | — (C3) | Reconcile HTTP metadata, blob hashes and identity; freeze metadata; regenerate dispositions | none yet | **DEFERRED** | After the P1 packages. Existing C3 holds and producer-unverified holds are kept, so nothing is admitted meanwhile. | — |
| V3A-10 | P2 | — (C1/S1) | Carry edition, as-of applicability and amendment uncertainty end to end; keep automated or related results qualified | `claude/v3-reference-resolution` (partly: unresolved and segmenter states made visible). Codex differential 2026-12-09 reproduced the year-qualified miss (`Army Rules 1954 rule 22`) and a wrong-kind control (`Army Act 1950 rule 22` resolves to Army Act s.22); both added as regression rows. | IN PROGRESS (partial scope) | Edition and as-of projection beyond the resolver is deferred to the app-integration work | Resolver matrix; API qualification tests |
| V3A-11 | P2 | — (H-G1) | Exact binary hashes or pinned retrieval; reject duplicates; pin line endings; better work-identity recall | `-text` on the pinned registers (`43b6c75a`); copy-link plan rejects CRLF | **DEFERRED** (partial) | The general P1 inventory fix comes after CA-01–CA-05. The fence is already in place: P1 checks pass on LF bytes rendered independently. | `43b6c75a`; LF re-render procedure |
| V3A-12 | P2 | CA-01 | Pin zlib and extractor runtimes; capture full input lineage; portable enforced memory budget | R1 B / R2 B `03658563` | PARTIAL | Portable (POSIX) memory cap deferred; Windows job cap exists | R1/R2 tests; R1 C proposal |
| V3A-13 | P3 | CA-06 | Resource-specific refusal diagnostics (cap, stage, evidence) | none yet | **DEFERRED** | P3; scheduled with the lifecycle work before the window | — |
| V3A-14 | P2 | CA-01 | Check mask and class support before the JPEG fast return; bind the mask contribution | `claude/v3a-01-wp1-occurrence` | IN PROGRESS | — | Synthetic JPEG with SMask, /Matte and colour-key cases |
| V3A-15 | P2 | — (H-G2) | Enforce a canonical USTAR envelope (magic, padding, no trailing bytes) when admitting a new archive pin | none yet | **DEFERRED** | No new archive pin is being admitted. A D-3 HF write that uses a transport archive must close this first; that is a pre-condition for D-3 publication. | — |
| V3A-16 | P2 | CA-06 | Find whether the retained reference is test/JIT or product; repeated switches with native-handle and process-memory observation | evidence at `<SCRATCH>/v3int/swap/` (heap dump, NoInlining experiments) | **OPEN** (owner: open until production-equivalent lifecycle testing) | Production-equivalent lifecycle test planned before the window | Experiments X1–X3, heap dump; the web-process repeated-swap test |

Not a separately numbered finding: the S1 segmenter note (an excerpt starting at s.17 gives no structured provision)
is tracked under V3A-10 / `claude/v3-reference-resolution`.

## Exclusive full-build and lifecycle-verification window (to be proposed)

**Owner direction (2026-12-09):** propose the window only when all of the following hold:
- replacement Git, HF and signed-release pins are ready;
- D-3 Q1–Q4 are recorded.

**The proposal will give:**
- start and end in IST;
- exact pins;
- prerequisites for an isolated database and target;
- confirmation that competing heavy jobs are paused;
- documented free-RAM, disk and job caps.

**Scope (Codex-run):**
- S5–S9;
- offline install;
- activation, withdrawal and rollback;
- crash and recovery;
- production-equivalent resource reclamation;
- the actual served D-3 lineage;
- a reviewer-signed synthetic substitution test.

The producer does not start the independent run.

## Owner directives of 2026-12-09 → register

| # | Directive | Maps to | Status |
|---|---|---|---|
| 1 | C4 to classify all 941 residual matches (V3 files first) | CA-05 | Assigned once the referral register is pushed |
| 2 | Keep the 31 undocumented C5 copies out of the comparison set | CA-05 | Done (`18792753`); also to be a coded rule on the CA-05 branch |
| 3 | Glossary and every functional retrieval input in the build-input inventory and fingerprint chain, with mutation proof | CA-06 / build integrity | IN PROGRESS (second wave) |
| 4 | Statutory-reference resolution fix plus a test matrix | V3A-10, S1 segmenter | IN PROGRESS (second wave) |
| 5 | Activation-enabled safeguard tests on disposable infrastructure | CA-06 | IN PROGRESS (second wave) |
| 6 | Real application integration of item 7 | CA-04/CA-05 consumers; ASSURANCE "Integrated application readiness" | IN PROGRESS (second wave) |
| 7 | Swap-rollback finding open until production-equivalent lifecycle testing | V3A-16 / CA-06 | OPEN; lifecycle test in second wave |
| 8 | D-3 Q1–Q4 submitted with options | CA-02 | Submitted (`D3_DECISION_Q1_Q4.md`) |
| 9 | One consolidated closure register | this file | Maintained |

## Immutable pins (producer)

| Ref | Commit | On GitHub |
|---|---|---|
| R1/R2 runtime | `03658563` | yes |
| Integration items 1–3 | `37b0a629`, `14a728fc` | yes |
| D-3 importer IR-1/IR-2 | `dfe9fae8` | pushed 2026-12-09 (approved) |
| MIML re-examination | `18792753` | pushed 2026-12-09 (approved) |
| Items 4–7 record | `e99a368a` | pushed 2026-12-09 (approved) |
| Integration tip | `eb33cf5b` | yes |
| Item 7 scaffolding | `ceaf56f6` | pushed 2026-12-09 (approved) |
| Copy links | `684ca4cb` (+ HF `fc51640c`) | pushed 2026-12-09 (approved) |
| D-3 successor | `019c769c` (tool `169d43a7`) | pushed 2026-12-09 (approved) |

The "pushed" entries are confirmed in the commit that adds this register.
