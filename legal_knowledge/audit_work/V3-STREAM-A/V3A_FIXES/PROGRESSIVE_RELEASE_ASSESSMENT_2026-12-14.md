# Progressive release: assessment under the owner's corpus management policy (2026-12-14)

**What this is.** This is a producer assessment and proposal under the owner's "Progressive Release and Corpus
Management Policy" (2026-12-14). It applies nothing.

**What it does not do.** It changes no gate, register, release or C4 record. It does not lift the signing HOLD,
authorise a real-corpus build, or approve disputed-text remediation. Codex retains independent dispositions, and the
owner retains decisions.

**Policy constraint (item 7).** No gate is weakened, no adverse evidence is suppressed, and no material is excluded
silently to manufacture a successful release.

## 1. Release blockers versus non-blocking corpus exceptions (policy items 1, 2 and 5)

**Proposed rule.** A finding blocks a release when it is **systemic**: it concerns integrity, disclosure, eligibility,
security or deployment of the release machinery or its outputs as a whole.

A finding is a **non-blocking corpus exception** when all four of these hold:
1. It concerns identifiable documents, copies or derivatives.
2. The build isolates it at that level through an enforced mechanism.
3. The isolation is demonstrated, together with its dependents.
4. It is recorded in the exception register (section 3) with re-admission criteria.

| Item (register reference) | Class | Basis |
|---|---|---|
| Integrity boundary closure (this cycle; candidate after `9aa35167`) | **Blocker until accepted** | Systemic: cache, reconcile and register integrity. Awaiting Fable, then Codex review. |
| Stage 1 build `R16-mkr2e-0be2b74d-20261210-21a0f1bb` | **Blocker until accepted** | AWAITING CODEX ACCEPTANCE. The signing HOLD stands. |
| V3A-16 activation lifecycle memory (OPEN) | **Blocker (deployment)** for a release that switches generations in production | Systemic deployment defect class. It is not a corpus exception. It recurred in ordinary CI at `9aa35167` (`private_mb_external` slope 2.491; app code identical to the passing `71f3480c`). The controlled run sheet is prepared (`closure/V3A16_LINUX_CONTROLLED_VERIFICATION_RUNSHEET.md`), not executed. |
| V3A-05 strict disclosure gate in the release path | **Systemic control, retained** | The disclosure gate must run on every release tree. It is the containment mechanism that section 2 relies on. |
| The 23 damaged originals (`held_copies.json`: 14 HELD_PENDING_RECOVERY, 9 COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS) | **Non-blocking corpus exception** | Already registered, enforced in the build and recorded with recovery requirements. |
| P2: 10 re-acquired instruments, ON_HOLD (permitted reuse unresolved) | **Non-blocking corpus exception**, if withheld | Document-level. Withholding needs registration and a dependency check (section 3). The reuse decision is the owner's. |
| Documents decided UNRESOLVED or INELIGIBLE by the reconcile rule | **Non-blocking** | Excluded by rule, with counts and doc ids in every reconcile record. |
| G06-quarantined copies (importer) | **Non-blocking** | Isolated per copy. Rule `/3` preserves the eligible documents and copies and withdraws the dependent candidates on every serving surface. |
| C4 occurrences (199 capped / 941 uncapped) | **See section 2:** non-blocking for the release bundle; a repository obligation kept separate | |

## 2. C4 reassessment for safe release isolation (policy item 6)

**The question.** Can the affected content and its dependent artefacts be withheld from a release without compromising
the remaining eligible corpus?

**Method.** The C4 occurrence set (the private crosswalk at `773a689f`, used read-only; only aggregates are recorded
here) was checked against everything that can carry content into a release or installation. The checks ran at the
candidate code `9aa35167` (clean detached checkout):

| Edge | Result |
|---|---|
| Affected tracked paths | 87: 86 under `legal_knowledge/audit_work/`, 1 under `legal_knowledge/verification_batches/` |
| S1 build code inventory (`build_inputs.code_inventory`; 521 files, all consumer groups) | **0** affected paths. No `legal_knowledge/` file is a code input. |
| S1 committed local inputs (15, including the three `legal_knowledge` C13 inputs the conversion reads) | **0** affected paths |
| App runtime: `Mimamsa.Web`, `Mimamsa.Core` and `Mimamsa.Activation` sources and the embedded resource | **0**. The references to `legal_knowledge/` are comments naming provenance. The admitted-rendition and evidence-state files those comments name are not in the affected set. |
| Tracked files outside `legal_knowledge/` that name an affected path | 2: the restricted-material register (it lists 2 of the paths as restricted, which is containment) and a store-tool path constant. Neither consumes the content. |
| Stage 1 release (C4 reconciliation record): mkr2e S1 inputs | VERIFIED absent |
| Stage 1 release: S8 Gate 5 strict disclosure gate | PASS with complete S7 path/byte coverage and 0 findings at gate identity `258a2116` |
| HF corpus revision `2a9eeef4` | 0 exact public witnesses for the 941. The affected paths are VERIFIED absent in 4 cached trees, and 2 LFS files remain unverified. |

**Assessment.** The C4 occurrences are **repository content** (Git, pushed to the public GitHub repository by owner
decision). They are **not release content**:
- No affected file is an input to the build or to the app runtime.
- The content-level disclosure gate independently found nothing in the Stage 1 release tree.

Withholding them therefore requires **no change** to the release and removes nothing from the eligible corpus.
Containment rests on two systemic controls that stay mandatory on every release:
- the strict disclosure gate (V3A-05, S8 Gate 5) with complete coverage;
- the restricted-material register.

Under policy item 5, the C4 occurrences are **not a blocker for a release bundle** that passes those controls.

**What stays open (policy item 6, "preserve separate repository remediation obligations").** The C4 dispositions remain
open for Codex review through the owner, unchanged and not applied:
- the 39 public labels need an authenticated witness;
- the 581 and 127 cohorts need review;
- the 194 Manual-derived occurrences, together with the one proposed span, need an owner decision;
- the 2 LFS files;
- the leak-guard test, which stays failing until these are disposed.

Mixing repository remediation into a release build remains prohibited, as the Stage 1 clearance required.

**Limits.**
1. **Paths, not lineage.** The path check covers the files themselves. It does not cover derived lineage, for example
   wording copied into another file. That is covered at content level by the Gate 5 scan of each release tree, which
   must therefore run on every future release. C4 also recorded 876 copied-form occurrences within the repository
   (direction unverified).
2. **Earlier build.** The mkr2c S7 generated-form edge (29 occurrences) is an earlier build. It was corrected in P3 and
   is clean at `773a689f`, and it remains an adverse lineage case.
3. **App packaging and deployment.** These were UNVERIFIED in the C4 record. This assessment adds the source-level
   checks above, but no installed package was inspected.

## 3. Persistent exception register (policy item 3): proposal

**Design.** One register federates the registers that are **already enforced**. It does not replace them, so no
enforcement point changes. Every entry records:
- **level:** document, copy, derivative, or repository path;
- **identifiers:** doc_id and/or sha256, path;
- **reason class:** damaged, truncated, restricted, provenance-unresolved, reuse-unresolved, disputed-text,
  parity-quarantined or ineligible;
- **provenance:** source URL and retrieval or receipt;
- **enforcing mechanism and point:** for example `held_copies.json` at S1/S2, `restricted_material.json` everywhere, the
  reconcile rule at S2/S8, G06 at import, Gate 5 at S8;
- **dependency handling:** which candidates, graph edges, derivatives and receipts are withdrawn with it, and what is
  preserved;
- **corrective requirement and re-admission criteria;**
- **owner of the decision** and **status**, with history kept append-only.

Restricted or disputed content is referenced only by identifiers and hashes, never by text.

**Re-admission.** Re-admission happens only through a later authenticated incremental release (policy item 4). The
build's S1–S9 path re-verifies the item, and the entry records the release that re-admitted it.

**Proposed first population.** This is derived mechanically from what is already registered:
- 23 held copies;
- 1 restricted-register item;
- the P2 10 (ON_HOLD);
- the reconcile UNRESOLVED/INELIGIBLE sets per release record;
- the C4 cohorts as repository-path aggregates, with the private crosswalk referenced by its SHA256SUMS only.

**Not done.** No register file was created. The format, the location (a private versus a public repository, given
that C4 entries reference restricted-derived material) and the decision owners are owner decisions.

## 4. Path to the first Research Edition (policy item 8)

The remaining steps, in dependency order, each with its own owner or Codex approval:
1. **Integrity-closure acceptance.** Fable differential review, then Codex.
2. **Stage 1 acceptance.** Codex acceptance of the Stage 1 build, or a rebuild at the accepted closure pin under a new
   clearance.
3. **V3A-16.** Either the controlled Linux run passes, or the owner scopes the first Research Edition to a deployment
   that does not depend on repeated production generation switching. That is a deployment decision, not a relaxation of
   the finding.
4. **Exception register.** Adoption, with the first population as above.
5. **Offline isolated-target installation**, with backup and restore. This is outstanding and cannot be satisfied by the
   producer.
6. **Release decision.** Owner and Codex release decision and signing. The signing HOLD stands until then.

Corpus enrichment continues in later cycles:
- the C4 repository remediation;
- recovery of the 14 held copies;
- the P2 reuse decision;
- the HC/SC item review.
