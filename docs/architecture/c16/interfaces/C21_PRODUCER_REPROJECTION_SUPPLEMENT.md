# Contract 2.1 item 12 (proposed): consumer re-projection and the producer classification supplement

- **Status:** PROPOSED additive 2.1 item, **for independent review** (owner decision 14 of 2026-12-05: contract 2.1 additions go to independent review before final acceptance). Not accepted. No 2.0 schema, rule, fixture or document changes. `classification_issues` is unchanged.
- **Origin:** owner decision **OD-C16-B01-CLS-01** (2026-12-05): adopt producer re-projection using the pinned adapter; keep the producer's richer classifications separately, without bypassing strict admission validation.
- **Reference code:** `app/kbuild/mimamsa_kbuild/reprojection.py`; schema `app/kbuild/schemas/PRODUCER_CLASSIFICATION_SUPPLEMENT_SCHEMA.json`; tests `app/kbuild/tests/test_s4_reprojection.py`; real-package evidence `app/b1/evidence/c16_s4_corpus/CLS_REPROJECTION.md`.

## 1. Why a contract slot is needed

Two things the frozen contract does not define:

1. **A consumer-derived generation.** The re-projected exchange is the producer's generation with its label-based relationships and the local subject taxonomy recomputed by the pinned adapter. Its `GENERATION.json` file list changes, so its digest changes, and the accounting register's bound `generation_manifest_sha256` must be rebound. Contract 2.0 assumes the producer writes `GENERATION.json`; it does not say who may derive one.
2. **A reference-only register in a release.** Under `registers/` every file other than the accounting register, candidate sets and the integrity register is treated as a receipt artefact and refused when malformed (importer `c16.run`). The supplement therefore cannot live there, and 2.0 names no other place for non-admitted producer data.

No admission semantics are proposed. The supplement admits nothing.

## 2. Proposed rules

**R12.1 Re-projection (consumer side, deterministic).**
- Input: a producer exchange package (exchange, registers, derivatives), read-only.
- Every relationship with `evidentiary_basis` in {FOLDER_PATH, FILENAME_PATTERN} is replaced by `adapters.classify_path` for every `local:` observation of every identity; the local subject nodes are `adapters.local_subject_nodes`; resolved provision targets take their `PROV:` and `INSTCODE:` nodes (with parents) from the producer taxonomy. A resolved target missing from the producer taxonomy refuses (`REPROJECTION_TAXONOMY_MISSING`): the consumer never invents taxonomy.
- Relationships on any other basis, identities, admissions, anchors, reviewed records, receipts and derivatives are byte-identical.
- `GENERATION.json`'s file list is recomputed; the accounting register's bound generation digest is rebound, and nothing else in it changes. If any other transported file binds the producer's generation digest, re-projection refuses (`REPROJECTION_GENERATION_BOUND_ELSEWHERE`).
- The output carries `REPROJECTION.json` (decision, tool, producer transfer-inventory digest, producer and re-projected digests of each replaced file) and `REPROJECTED_SHA256SUMS`.
- The result is then subject to the **unchanged** strict validation (`exchange_issues(mode="strict")`, `classification_issues`, receipts, accounting).

**R12.2 Supplement (reference only).**
- Path in a package and in a release bundle: `supplementary/producer_classifications/SUPPLEMENT.json` and `.../entries.jsonl`, transported as RELEASE.json files of kind `other`, outside `corpus-v2/` and `registers/`.
- Record kinds: `producer_classification_supplement` (manifest) and `producer_classification_supplement_entry`, format `mimamsa-producer-classification-supplement/1`.
- Every entry carries the producer record verbatim, its canonical sha256, and provenance (producer generation digest, transfer inventory digest, producer file and line, file digest); `status` is `REFERENCE_ONLY_NOT_ADMITTED`, and `admission_effect`, `serving_effect` and `eligibility_effect` are the constant `NONE`.
- The manifest binds the entries file by sha256, the schema by its canonical-JSON digest, and both the producer's and the re-projected relationship/taxonomy digests.

**R12.3 Consumer obligations.**
- A site never reads the supplement for admission, eligibility, serving, search or graph building, and never materialises it into a generation. (Today: B01 reads only `corpus-v2/` and `registers/`; `_materialize` writes records, derived texts, research files and the C16 directories only.)
- Its bytes are verified as part of the signed bundle: SHA256SUMS covers every file, so a change after signing refuses the whole bundle (`CHECKSUM_MISMATCH`).
- A reader that does use it (reference display, producer feedback) must run the supplement checks (`supplement_issues`) and **refuse the whole register** on any issue; it is never partially used.

**R12.4 What does not change.** `PINNED_CLASSIFICATION_RULES`, the five classification refusal codes, `exchange_issues`, the receipt rules and the accounting rules are untouched. A richer producer reading can still only become admissible through R8 (an owner-confirmed rule version with an adapter B01 pins and recomputes), never through the supplement.

## 3. Tamper policy (chosen: refuse)

| Where | Change | Result |
| --- | --- | --- |
| Package, before bundling | any byte of entries, a changed effect, a changed producer record with consistent file digests, a dropped entry, a wrong manifest digest | `supplement_issues` lists SUPPLEMENT_DIGEST / SCHEMA / ENTRY_DIGEST / COUNT; `load_supplement` raises; the admitted exchange is identical and still passes strict validation |
| Signed bundle | any byte after signing | whole bundle refused, `CHECKSUM_MISMATCH`, site untouched |
| Re-signed bundle with a different supplement | consistent signature | admission, verdicts and accounting identical to the bundle without a supplement |

Refusal rather than silent ignoring: ignoring would hide tampering and invite a partial-trust path; refusing the register while leaving admission independent keeps both properties.

## 4. Open points for the reviewer

1. Whether `supplementary/` should be a named namespace in the knowledge release manifest (a component with kind `REFERENCE_ONLY`) so B04 inventories it; today it is an uncomponented `other` file covered only by SHA256SUMS.
2. Whether a dedicated importer check (R12.3 bullet 3 at the site) is wanted in B01 now; it is not needed for safety because nothing at the site reads the register.
3. Whether the producer should emit the re-projected exchange itself (B01 report §5 option 1), making R12.1 a fallback only.
