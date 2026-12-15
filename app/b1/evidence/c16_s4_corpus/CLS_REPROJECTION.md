# OD-C16-B01-CLS-01: consumer re-projection of the R6 producer exchange

- **Decision applied:** OD-C16-B01-CLS-01 (owner, 2026-12-05): adopt producer re-projection using the pinned adapter; keep the producer's richer classifications separately, without bypassing strict admission validation.
- **Scope:** development work on our (consumer) side. No change to `classification_issues`, the importer, the contract package, Codex's producer script, its artefacts, branches or worktree, or `E:\Judgements`. No HF write, no oracle, holdout, AUTH-LEDGER or trust change. This is not contract acceptance (the new 2.1 item 12 goes to independent review) and not production approval.
- **Code:** `app/kbuild/mimamsa_kbuild/reprojection.py`; schema `app/kbuild/schemas/PRODUCER_CLASSIFICATION_SUPPLEMENT_SCHEMA.json`; tests `app/kbuild/tests/test_s4_reprojection.py` (18, synthetic R6-shaped package, signed-bundle imports).
- **Real-package run:** `scripts/r6_reproject.py`, output `CLS_REPROJECTION.json` (aggregates and digests only; no path, label or name from the owner's collection). Input read-only: the R6 transfer package (`E:\Mimamsa-Data\local-corpus-reconciliation\generation-v5\producer-contract-2.1-r6-transfer`, transfer inventory `c8700429…e2cdc8`, generation manifest `0712545f…edd61`); its tree digest is identical before and after the run.

## 1. What the re-projection does

1. Every label-based relationship (basis FOLDER_PATH or FILENAME_PATTERN) is replaced by `adapters.classify_path` for every `local:` observation; the local subject taxonomy comes from `adapters.local_subject_nodes`; resolved provision targets take their `PROV:`/`INSTCODE:` nodes, with parents, from the producer taxonomy. A target missing from the producer taxonomy refuses (`REPROJECTION_TAXONOMY_MISSING`): the consumer never invents taxonomy.
2. Every other record and file is kept byte for byte. `GENERATION.json`'s file list is recomputed and the accounting register's bound generation digest is rebound (nothing else in it changes). If any other transported file bound the producer generation digest, the step would refuse.
3. The producer's own label-based relationships and taxonomy nodes go verbatim into a **supplementary register** (`supplementary/producer_classifications/`), reference only, outside `corpus-v2/` and `registers/`.
4. The output records `REPROJECTION.json` (decision, tool, producer digests of every replaced file) and `REPROJECTED_SHA256SUMS`.

## 2. Results on the real R6 package

| Check | Result |
| --- | --- |
| Producer package, strict `classification_issues` (unchanged) | refused: MISMATCH 1,822, ALTERED 1,822, FABRICATED 1,634, UNAUTHORISED_RULE 551, MISSING 342 (as in the B01 report) |
| Re-projected package, strict `classification_issues` | **no issue** |
| Re-projected relationships | 2,188 (from 4,925 producer label relationships), of which 366 provision associations, 263 unresolved candidates; 0 non-label relationships to keep |
| Taxonomy | 389 nodes (producer: 500) |
| Equal to R6_REPLAY's re-projection counts (2,188 / 366 / 263) | yes |
| Byte-identical to the producer: identities, admissions, anchors, reviewed records, derivatives, registers other than the accounting | yes (296 files unchanged; 4 replaced; 4 added) |
| Accounting register | differs only by the rebound generation digest (`0712545f…` → `0f079ac7…`) |
| Generation manifest | `0f079ac70a7e60867b0911d73f2e36164305e6533a2e4ee5f7b99a439693fe4a` |
| Supplement | 5,425 entries (4,925 relationships, 500 taxonomy nodes), 39 of them byte-equal to a pinned-adapter record; entries sha256 `49362b6b…3e9efe`; `supplement_issues` empty |
| Non-equivalent supplement entries present in the admitted set | 0 |

## 3. Strict import and accounting parity

Signed development bundle as in `r6_replay.run_import` (development key generated in memory, isolated temporary site, `mode="development"`), built from `reprojection.bundle_extra_files`:

| Run | Activated | Copies | Served | Held | Rejected | Exact coverage | Copy identity set |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Re-projected, strict, without the supplement | yes | 1,822 | 0 | 1,785 | 37 | yes | `a4bc3084…891caf` |
| Re-projected, strict, with the supplement | yes | 1,822 | 0 | 1,785 | 37 | yes | `a4bc3084…891caf` |
| Supplement tampered after signing | **refused** `CHECKSUM_MISMATCH`, site unchanged | – | – | – | – | – | – |
| Supplement tampered, then re-signed | yes | 1,822 | 0 | 1,785 | 37 | yes | `a4bc3084…891caf` |

- The verdicts of the three activated runs are identical (verdicts digest `506b441f…72fa`), so the supplement, honest or altered, does not affect admission.
- Parity with `R6_REPLAY.json` `reprojected_strict` (activated, copies, served, held, rejected, exact coverage, identity-set digest): **all equal**. The **1,822 / 0 served / 1,785 held / 37 rejected** accounting and its identity-set digest `a4bc3084480b7f7b84b960f9547c7af182732328daa1b9f0740f8f6278891caf` are preserved under strict validation.
- No file under `supplementary/` is materialised into the generation (0 in every run).

## 4. Tamper policy: refused (and why)

- **Package level:** any change to the register (entry bytes, an effect other than NONE, a changed producer record with consistent file digests, a dropped entry, a wrong manifest digest) gives SUPPLEMENT_DIGEST / SCHEMA / ENTRY_DIGEST / COUNT; `load_supplement` raises and the register is not used at all. On R6: SUPPLEMENT_DIGEST and SUPPLEMENT_SCHEMA. The admitted exchange is untouched and still passes strict validation.
- **Bundle level:** SHA256SUMS and the signature cover the register like any file, so a change after signing refuses the whole bundle and leaves the site untouched.
- **Why refuse, not ignore:** ignoring would hide tampering and create a partial-trust path; refusing the register while admission never reads it keeps both properties. A supplement entry can never become an admitted relationship: admission does not read it, and copying any non-equivalent entry into `relationships.jsonl` is refused by the unchanged strict check (test `test_a_supplement_entry_can_never_become_an_admitted_relationship`).

## 5. Importer behaviour (no importer change)

The importer files belong to the parallel `claude/c16-s4-core` stream and are not touched here. With the importer as it is:
- the register's digest is verified through the signed SHA256SUMS (every bundle file);
- the C16 stage reads only `corpus-v2/` and `registers/`, and `_materialize` writes only records, derived texts, research files and the C16 directories, so the register is never admitted, served or used for eligibility.

A dedicated site-side register check is listed as an open point of the 2.1 item, not needed for safety.

**Transport note.** `bundle_extra_files` carries only the register files a site reads (accounting, typed receipt artefacts, candidate sets). R6's producer-side summaries `registers/TYPED_GATE_RECEIPT_REGISTER.json` and `registers/exact_candidate_set.sha256` stay in the package; shipped under `registers/` a site refuses them as stray receipt artefacts (`C16_RECEIPT_PATH`), which a first run of this script showed. `r6_replay.run_import` likewise ships only the accounting register.

## 6. New contract 2.1 item (for independent review)

**Item 12 (proposed):** consumer re-projection and the producer classification supplement: `docs/architecture/c16/interfaces/C21_PRODUCER_REPROJECTION_SUPPLEMENT.md`. It defines no admission semantics; it records the consumer-derived generation rules and the reference-only transport namespace. It is not accepted.

## 7. Open points

1. The re-projection is a kbuild step and a CLI-less library today (used by the evidence script and tests); wiring it into S1/S2 for producer generations is part of the full-corpus build once a strict producer exchange is preserved on HF (after the Codex handover).
2. `B01_CONSUMER_VERIFICATION_R6.json` on the producer branch still records consumer `da0775b6`; the producer may regenerate it against this consumer path.
3. The R6 package was read from local disk because it is not on HF; a release build will read producer exchanges only from pinned HF revisions (plan §2.6).
