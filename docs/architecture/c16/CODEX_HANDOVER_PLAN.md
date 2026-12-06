# Codex corpus-engineering handover: reconciliation plan (prepared; not started)

**Status.** Plan only, prepared during the MKR-1 build window under owner brief §14–§15. It is executed **after** independent review and Cycle 16 closure.

Nothing in this plan has been done yet. In particular, it has not:
- touched Codex's worktrees, processing state, preserved corpus artefacts or the local collection;
- started corpus acquisition, OCR or conversion;
- uploaded anything to Hugging Face;
- added any of these populations to MKR-1.

## 1. Populations to reconcile

These are the last established counts, from the owner brief. The populations **overlap**, so they must not be summed to obtain a corpus size.

| Population | Last established count | Known overlap to test |
| --- | ---: | --- |
| Cycle 14 preservation originals | 2,387 | v7 candidates; MKR-1 (sha256) |
| Cycle 15 v7 candidate records | 2,383 | MKR-1 build: 2,383 v7 candidate hashes carried as reference only (`V7_REFERENCE`, never served); `HELD_V7_CANDIDATE_SG1` = 0 at `f8a46dfa` |
| Local original collection | 1,965 | R6 held-only identities; MKR-1 |
| R6 transferable held-only identities | 1,822 | Local collection |
| Local access and evidence holds | 143 | All of the above |
| Legacy PDF paths requiring hash reconciliation | 1,631 | Local collection; preservation originals |

## 2. What the handover must establish, per item

The unit of account is the original's sha256. Doc ids and paths are attributes, never keys.

1. **Identity.** For each item: original sha256, byte size and MIME type. Derivative identities: text and page-marked text, OCR overlay, producer receipts.
2. **Location.** Physical storage location: the volume, path and custodian for each copy. Record whether each location is a working copy or a preservation copy.
3. **Provenance.** Exact repository and revision references: HF repo and commit, git commit and branch of the producing code. Also the checksum register and provenance register each item derives from.
4. **Overlap.** A set comparison against MKR-1's 4,302 served originals, the 12 excluded truncated originals, the 3 printed-access holds and the 18 additions-only documents. The output is one row per sha256 with a membership vector, not a sum.
5. **Processing state.** OCR and conversion status, as already completed by Codex. Completed work is reused, not repeated.
6. **Technical admission status** under the contract 2.1 strict validation. For the R6 producer package this uses **pinned-adapter classification re-projection** (OD-C16-B01-CLS-01, `mimamsa_kbuild/reprojection.py`). The richer producer classifications are kept separately as research candidates, and the independently verified held-only accounting is preserved until a specific admission decision is justified.
7. **External-storage authority.** Access-marking screening is **not** treated as permission to store externally (brief §14). Each item needs an explicit external-storage decision before any HF preservation.
8. **Outstanding gaps.** Source gaps and evidence gaps per item, including re-acquisition candidates. The 12 truncated Delhi High Court originals from MKR-1 (`UNOPENABLE_ORIGINALS.json`) join this list.
9. **Incremental-release eligibility.** Eligibility for an incremental (DELTA) release on MKR-1. The DELTA mechanism is demonstrated at scale in `app/b1/evidence/c16_mkr1/DELTA_EQUIVALENCE.json`.

## 3. Method (read-only first)

1. Codex, during low-resource time, supplies its own handover manifest: a list of registers, locations and revisions. No bulk movement.
2. Hash-only reconciliation against the manifest. Files are read in place, never moved or modified. Output: one reconciliation register (CSV and JSON) keyed by sha256, with the membership vector and items 1–9 above.
3. Discrepancies (missing files, hash mismatches, duplicate identities) are reported with dispositions, never silently resolved.
4. Separate decision records: legal, technical, access, provenance and external storage. They are never conflated into a single "eligible" flag.

## 4. Subsequent incremental releases (after MKR-1 acceptance)

Candidate content, in no committed order:
- eligible Cycle 14–15 preservation documents;
- eligible local-collection documents;
- the 18 previously unresolved additions-only documents (would need a reviewed adapter extension);
- re-acquired complete copies of the 12 truncated originals;
- outstanding statutory instruments and amendments;
- relevant AFT and judicial decisions.

Release numbering and composition follow the reconciled evidence. Each release is built as a DELTA on its predecessor and verified as MKR-1 was: byte reproduction, outcome register, FULL-versus-DELTA equivalence and refusals.

## 5. Owner decisions this plan will need

- External-storage authority, decided per population (§2.7).
- Whether re-acquisition of the 12 truncated originals from the official source is authorised.
- Whether the 18 additions-only documents justify the adapter extension.
- Admission decisions for the held-only R6 identities, made individually and on evidence.
