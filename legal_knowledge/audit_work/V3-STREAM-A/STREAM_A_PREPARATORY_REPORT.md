# Version 3.0 Stream A (corpus engineering): preparatory report and execution plan

Prepared 2026-12-06 on branch `claude/v3-streamA-prep`, which starts at the corrected Cycle 16 head `88dfcc5d`. That head is preserved and unchanged.

**Status: preparatory and read-only.** Nothing was built, admitted, reprocessed, OCR'd, uploaded, moved or deleted. Codex's handover package, worktrees and generation-v5 outputs were only read. The three Version 3.0 documents are themselves "PROPOSED FOR OWNER APPROVAL. NOT AN EXECUTION AUTHORISATION". Execution waits for the owner's formal acceptance of the lexical development baseline (Roadmap WP-0) and for the decisions in §8.

Artefacts in this folder:
- `verify_codex_handover.py`: an independent, read-only verifier. Local locations come from a paths file kept outside the repository.
- `HANDOVER_VERIFICATION.json`: its sanitised summary (counts and named exceptions only).

Per-identity detail stays local: the local re-hash register and candidate links.

## 1. Handover receipt (Directive H1)

| Artefact | Receipt |
| --- | --- |
| Handover package (manifest JSON, MD, certificate, builder, test, plan): 6 files | **Received / verified.** All 6 match `C16_CORPUS_HANDOVER_SHA256SUMS` (that file has CRLF line endings, so it was verified with CR stripped). Manifest SHA-256 `a9567b95…fcd36f` |
| Manifest records | **Verified.** 8,422 records, 8,422 distinct well-formed SHA-256 values. Every record has a membership. Statuses are consistent with memberships: ADDITIONAL iff not MKR-1-selected; ALREADY_INCORPORATED iff selected |
| MKR-1 memberships | **Verified against primary evidence.** `OUTCOME_REGISTER.json` gives 4,314 records: 4,297 SERVED, 5 SERVED_NO_LEXICAL_PASSAGES and 12 EXCLUDED_SOURCE_DEFECT. Distinct binaries: 4,007 selected and 3,995 served (307 served records share a binary). The register stores `original_sha256 = null` for the 12 exclusions; their digests come from `UNOPENABLE_ORIGINALS.json` and match by doc id |
| C14 preservation (2,387) | **Verified against the pinned canonical tree** `f8a46dfa`: set equality. 813 LFS entries have an LFS digest equal to their content-addressed path. 1,692 small files are plain git blobs, identified by path only (no copy in the local cache; no download made) |
| C15 v7 candidates (2,383) | **Verified.** The cached register's own SHA-256 was re-checked. Set equality holds. C15 is a subset of C14, and 4 binaries are C14-only. Reference only |
| C13 acquisitions (63) | **Verified against the pinned tree** (`c13_a7_acquired`): set equality |
| Local collection (1,965) | **Verified in place.** Every recorded path was re-hashed: 1,965 OK, 0 missing, 0 mismatched. 1,889,520,054 bytes, equal to the manifest. The inventory set equals the handover set |
| Codex worktree `c16-local-corpus-reconciliation` | **Reference only, not touched.** Uncommitted `c16_ocr.py`, `c16_taxonomy.py` and tests are preserved in place. Recovery copies are in the `c16-recovery` worktree |
| Worktree-leftover bundles (3) | **Held.** Not unpacked; they need the owner's disposition (handover known gap) |

**Verdict: VERIFIED_WITH_NAMED_EXCEPTIONS.** The integrity checks all pass. The handover's own arithmetic holds:
- MKR-1 4,007, local 1,965, C13 63, C14 2,387 and C15 2,383.
- The union is 8,422 and the additional set is 4,415 (1,965 + 63 + 2,387).

## 2. Findings for Codex and the owner (H-G1 inputs)

| ID | Finding | Effect | Proposed handling |
| --- | --- | --- | --- |
| SA-F1 | **54 preserved binaries are outside the 8,422 union.** The pinned tree's preservation area holds two sets the handover does not name: `c5_working_store` (48 PDFs, owner-approved C12 preservation; 47 outside the union) and `c12_acquired_not_ingested` (7 Supreme Court PDFs, C11 flagged exclusions; all 7 outside the union) | The "complete population" is understated by 54 binaries. Under the directive, each binary needs an observation and an outcome | Add both sets as observation sources with explicit outcomes. Ask Codex to confirm whether the omission was deliberate |
| SA-F2 | **Two local disposition generations.** The handover uses `LOCAL_INVENTORY` (27 Nov). The later `LEGAL_IDENTITY_ASSESSMENT` (28 Nov) is not referenced. 301 records differ, all in the conservative direction: 158 NEW, 130 NON_RELEVANT and 12 RELEVANCE_UNRESOLVED become IDENTITY_UNRESOLVED, and 1 NEW becomes ACCESS_RESTRICTED. That one record is already held (`HELD_ACCESS_MARKING_REVIEW`, all derivatives withheld) | Local counts depend on the generation chosen | Treat the later, more conservative generation as binding until Codex or the owner names the authoritative one. Record both as observations |
| SA-F3 | **Stale processing configuration.** The top-level `PROCESSING_CONFIGURATION.json` still says OCR `NOT_YET_RUN` with `eng+osd`. The actual runs used Tesseract 5.3.0, `eng+hin` (model hashes recorded), PyMuPDF 1.26.6 at 300 dpi, preprocessing `c16-ocr/2.1` | Derivative matching against the top-level digest would fail or mislead | Match derivatives by the per-run `OCR_CONFIGURATION.json` digests (`14323ea6…` pages, `1224c7ca…` images) |
| SA-F4 | **1,692 git-blob preservation files are path-identified only.** No local copy exists | Byte identity is not yet proven for those files | Pinned read-only verification (re-download at `f8a46dfa`, compare). This is a routine HF integrity operation, but schedule it, about 0.3 GiB, only with disk headroom |
| SA-F5 | **The MKR-1 outcome register has null digests for its 12 exclusions** | Joins on digest silently drop them | The MKR-2 register should carry the raw digest for every record, whatever its outcome |
| SA-F6 | **1 local file is an exact binary copy of a canonical-pin file that MKR-1 did not select** | A copy observation, not a new work | Link it as an alternate copy (a reversible candidate); no new identity |
| SA-F7 | **947 local files are internal normalised-text duplicates** (mostly DOCX/PDF renditions) | Must not be merged as one legal identity on text alone | Keep them as rendition candidates for review (Directive H2) |

## 3. The 4,415 additional originals against MKR-1 (step 3)

- **Exact-binary overlap with MKR-1's selection: 0.** No additional original carries a doc id that MKR-1 uses.
- **Local candidate links (non-binding):**
  - 1 `canonical_exact` (SA-F6).
  - 0 `canonical_text_match`.
  - 0 historical-recovery matches under `LOCAL_INVENTORY`; `LEGAL_IDENTITY_ASSESSMENT` reports 1.
  - The candidate list stays local. Nothing is merged.

| Population | Count | Format | State |
| --- | --- | --- | --- |
| C14 preservation | 2,387 | PDF, plus an in-tree `text.txt` for all 2,387 | `PRESERVED_NOT_APPLICATION_PROMOTED`. By collection: AFT Guwahati 685, PHHC recovery 489, tier-1 extension 1,206, statutory 5, curated SC 2. Already in the private canonical HF pin, so no new external transfer is needed |
| C13 acquisitions | 63 | PDF, complete, text layer on every page | Public official source, pin-verified, no marking found in the text layer |
| Local collection | 1,965 | 732 PDF, 1,233 DOCX | 143 local holds (141 unreadable or incomplete, 2 access-marking). 1,822 screened. No external-storage authorisation. R6 re-projection: 1,785 held, 37 rejected, 0 served |

Local dispositions (handover generation):
- NEW_DOCUMENT 1,004 (932 eligible after other gates, 72 withheld).
- IDENTITY_UNRESOLVED 762.
- NON_RELEVANT 166.
- RELEVANCE_UNRESOLVED 32.
- EXACT_DUPLICATE 1.

## 4. Reusable derivatives, registers and scripts (step 4)

**Derivatives available for reuse (all local, nothing uploaded):**
- Local OCR, PDF pages: 3,522 jobs, 3,522 completed, 0 errors (2 unreadable held, 1 marking hold).
- Local OCR, image second pass: 1,021 jobs, 0 errors (285 unreadable held).
- The R6 artefact set: 45,219 records, 2.25 GB (14,252 OCR text, 7,126 OCR coordinate, 1,886 native-text identity, 286 derivative and 19,690 processing-evidence records). R6 manifest `267a12aa…`.
- The C14 in-tree text derivatives (2,387).
- MKR-1's own derived text for 4,302 records.

**Registers:**
- LOCAL_INVENTORY, LEGAL_IDENTITY_ASSESSMENT, DOCUMENT_ACCESS_REGISTER (r2).
- The OCR processing registers (per configuration).
- The R6 producer transfer package: SAFE_INPUT_MANIFEST, PRODUCER_VALIDATION_REPORT, CONSUMER_DRY_RUN (1,822 admissions, 0 eligible), TRANSFER_SHA256SUMS.
- B01 consumer verifications R2–R6 (R6: held-only accepted, 1,785 held / 37 rejected / 0 served).
- Cloud preservation inventories R4–R6 and upload plans R5/R6 (not executed).
- taxonomy-v2 (legal taxonomy, provision–judgment crosswalk), canonical-index v1–v3, the C13 `HELD_COPIES.csv` and the MKR-1 `OUTCOME_REGISTER` / `UNOPENABLE_ORIGINALS`.

**Scripts, by reuse decision:**

| Script | Where | Reuse |
| --- | --- | --- |
| `app/kbuild/mimamsa_kbuild` (population, reprojection, delta, release, engine, verify, hf_fetch, netguard) | repository, CI-tested | **Primary build path for MKR-2.** Reuse as is; `reprojection.py` is the pinned consumer-side adapter (OD-C16-B01-CLS-01) |
| `c16_reconcile.py`, `c16_exchange_v21.py`, `c16_b01_verify.py`, `c16_preservation_inventory.py`, `c16_conversion_evidence.py`, `build_c16_corpus_handover.py` (+ tests) | Codex recovery worktree (C16-LOCAL-CORPUS) | Reference and reproducibility. Import only after review into a Stream A tools folder, never edited in place |
| `c16_ocr.py`, `c16_taxonomy.py` (+ tests) | uncommitted in Codex's worktree; copies in the recovery worktree | Needed to reproduce or extend the local OCR and taxonomy. Bring in by reviewed copy with recorded digests |
| `c16_preservation_upload.py` | recovery worktree | **Not to be run.** External transfer of local material is not authorised |
| `c16_word_conversion_pilot.ps1`, conversion pilots (50, smoke) | recovery worktree, generation-v5 | Evidence for the DOCX route; a conversion decision is needed before any local tranche |

## 5. Proposed composition of MKR-2 and later releases (step 5)

The order is chosen by readiness and custody, not by size. Every release is built as a FULL state and as a supported DELTA on the accepted MKR-1 base (H-G4).

| Release | Proposed content | Why | Not included |
| --- | --- | --- | --- |
| **MKR-2** (first increment) | **Tranche B core:** the eligible C14 originals after item-level reconciliation (up to 2,387; AFT Guwahati and tier-1 first, PHHC recovery after a relevance filter). **Plus C13:** the 63 complete public SC acquisitions. **Plus Tranche A diagnosis:** the 5 Hindi gaps (MKR-1's 5 SERVED_NO_LEXICAL_PASSAGES records: the Hindi Army, Air Force, Navy, AFT and Disposal of Private Property Acts; confirmed in the P0 addendum), regenerating only the affected artefact if repair is justified | Originals are already in the private canonical pin (no new custody or transfer decision), public official sources, and derivatives exist. This is the largest gain for the least risk | The 12 truncated DHC originals (re-acquisition not authorised), all local material, the 18 additions-only records, and SA-F1 sets until reconciled |
| **MKR-3** | **Tranche A repair:** the 12 truncated DHC originals, if the owner authorises official-source re-acquisition (keeping old and new hashes, anchor mapping and impact). **SA-F1 sets** after their outcomes. **Tranche D (part):** the 18 additions-only records after the reviewed adapter extension | Each item needs a separate owner or reviewer decision | — |
| **MKR-4+** | **Tranche C:** individually authorised local items: PDFs first, DOCX after the conversion decision. Only for an offline-only (local-custody) release route, with every hold kept local | Needs item-level authorisation, an identity review of the unresolved set, and a custody route for the offline kit | The 143 holds, and anything without a destination authorisation |
| Later | Tranche D: priority official-source gaps (statutory amendments, golden-set gaps) after a scope and cost review | Driven by gaps, not volume | — |

## 6. Technical admission requirements (step 6)

1. **Contract.** Keep contract v1 plus the strict C16 sidecars, with no weakening of `classification_issues`. Producer label-based classifications enter only through the pinned re-projection adapter. The producer taxonomy is kept as reference-only research candidates.
2. **Identity.** Each admitted record needs an exact binary digest plus size, an observation (register and row pin, custody, custodian, allowed destinations) and a work/rendition link. Uncertain links are reversible candidates. Legal identity is never inferred from text, title or filename.
3. **Derivatives.** Match by source hash plus pipeline/configuration digest. Verify the derivative hash, page locators and quality. OCR pages below the confidence threshold go to the review list.
4. **Access.**
   - Every record needs access-screening evidence (C14 and C13 screening evidence must be confirmed or produced; local has r2).
   - Restrictions propagate to aliases, snippets, derived text and exports.
5. **Custody.** C14 and C13 are already in the private canonical store. Local items need an explicit digest-bound destination decision; missing permission means no transfer.
6. **Outcome register.** Every record carries its raw digest regardless of outcome (SA-F5). Counts are kept separately: works, copies, derivatives, searchable outcomes, holds and approvals.
7. **Build.** Pinned predecessor (MKR-1), sources, tools and outcome register; a signed development inventory; an independent rebuild digest (H-G3). Development keys only.
8. **No legal promotion.** Everything enters as T0_RESEARCH_ONLY; AUTH-LEDGER is unchanged.

## 7. Unresolved gaps and dependencies

| Gap / dependency | Blocks | Owner of the next step |
| --- | --- | --- |
| Formal owner acceptance of the lexical development baseline, after independent execution verification (deferred: Codex usage limits) | **All execution** | Owner / Codex |
| SA-F1 (54 unnamed binaries) and SA-F2 (authoritative disposition generation) | H-G1 | Codex confirmation, owner |
| 1,631 legacy path-only identities without trusted hashes | H-G1 completeness statement | Claude (read-only reconciliation against the pinned trees) |
| 1,692 path-identified git-blob preservation files (SA-F4) | Byte-level H-G1 for C14/C13 | Claude (pinned read, about 0.3 GiB) |
| C14/C13 access-screening evidence | H-G2 for MKR-2 | Claude (screening on existing text; holds stay held) |
| PHHC-recovery relevance filtering (keyword pass, logged rejects) | MKR-2 scope | Claude |
| **Build memory:** MKR-1 peaked at 3.47 GB against a 4 GiB stop with 4,314 records. MKR-2 may add up to about 2,450 | MKR-2 build | Claude (build-side streaming, measured on a bounded sample) or an owner decision on a higher cap |
| **Disk:** E: has about 16 GiB free, so about 6 GiB above the 10 GiB floor. MKR-1 needed 13.1 GiB on E: plus 11.1 GiB on C:. C: has about 268 GiB free | MKR-2 build | Owner: approve releasing superseded build or cache trees on E:, or placing build scratch on C: |
| 12 truncated DHC originals: official-source re-acquisition | MKR-3 repair | Owner authorisation (external download) |
| 18 additions-only: reviewed adapter extension | MKR-3 | Claude design, independent review |
| Local tranche: custody route, item authorisation, identity review (762–1,062 unresolved), DOCX conversion decision | MKR-4+ | Owner, reviewer |
| Worktree-leftover bundles (3) | Inventory completeness | Owner disposition |

## 8. Resource-aware execution plan (step 7)

The plan runs only after WP-0 (lexical baseline accepted) and the owner's authorisation of scope. Every phase is non-destructive and resumable. Each phase writes only to its own new folder and stops for review at its gate.

| Phase | Work | Resources and windows | Exit gate |
| --- | --- | --- | --- |
| **P0. Preflight** (can start now, read-only) | Record pins (canonical `f8a46dfa`, v7 `217020db`, c13 `9e3cf986`, MKR-1 release of record) and the handover receipt (§1). Disk and memory baseline. Codex confirmation on SA-F1/SA-F2 | Negligible | Receipt acknowledged |
| **P1. Definitive inventory** (H2) | Build the observation, binary, derivative, disposition and gap registers (CSV/JSONL, deterministic digest) from the handover plus SA-F1 sets, both local generations, the legacy 1,631 and C13 HELD_COPIES. Sanitised membership cross-tabs. Pinned read verification of the 1,692 git-blob files | CPU-light, below-normal priority. About 0.3 GiB pinned read to a new cache folder. No E: write beyond about 1 GiB | **H-G1**: balanced cross-tabs, each observation with one outcome or named exception, independent review of merges and non-merges |
| **P2. MKR-2 admission prep** (H3/H4) | Item-level reconciliation of C14 and C13. Access screening on existing text. PHHC relevance filter with a reject log. Derivative verification (hash, locators, quality). Hindi-gap diagnosis (5). Contract v1 plus sidecar records; negative cases (R6, partial, restricted) | Read-only on originals. Derivatives regenerated only where verification fails, item by item. No bulk OCR | **H-G2**: strict validation plus negative cases; no legal promotion |
| **P3. Build-capacity pilot** | Measure build memory and disk per record on a bounded sample (for example 300 C14 records over the MKR-1 base) under Budget A; decide streaming or cap | One exclusive window, about 1–2 h. Disk preflight; abort on drift | Measured headroom ≥ 20% under the cap, with disk planned above the floors |
| **P4. MKR-2 construction** (H6) | FULL and DELTA on the MKR-1 base. Signed development inventory; independent rebuild digest | Exclusive overnight window, Budget A. E: and C: preflight against the 10 / 5 GiB floors. Retained, candidate, scratch, backup and recovery space all counted | **H-G3** |
| **P5. Integration** | FULL/DELTA equivalence, wrong base, interruption, graph/lexical parity, withdrawals, drafts, restore; the full operations journey on MKR-2 | One exclusive window per run | **H-G4** |
| **P6. Review** | Codex adverse cases and independent disposition; the owner records technical acceptance | — | **H-G5** (no automatic closure) |
| **P7+. MKR-3 / MKR-4** | As in §5, each behind its own owner decisions | As above | H-G1–H-G5 per release; H-G6 (operations) is separate |

**Standing stops in every phase:**
- Abort on a breach of the 10 GiB floor (E:) or 5 GiB floor (C:), or of the 4 GiB memory stop.
- Abort on contention with another intensive job.
- No HF/Git upload of locally held material.
- No production keys; development keys only.
- No AUTH-LEDGER change.
- No access to the protected holdout.
- No change to acceptance oracles.

### Owner decisions needed before execution

1. Record the accepted lexical development baseline (after independent execution verification) and its residual limits.
2. Authorise the Stream A scope: MKR-2 as proposed in §5 (C14 plus C13 plus Hindi-gap diagnosis).
3. Disk: approve releasing superseded build or cache trees on E:, or using C: for build scratch.
4. Memory: accept build-side streaming work, or approve a higher memory cap for the MKR-2 build.
5. Name the authoritative local disposition generation (SA-F2), and dispose of the SA-F1 sets.
6. Later releases: authorise or decline official-source re-acquisition of the 12 truncated DHC originals; choose the custody route for local items.
