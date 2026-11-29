# Cycle 16 R2 follow-up closure

Review authority: independent follow-up Review `6098863933` on PR #76.

## Corrective revisions

- Producer: `b0e1cc26268e4121294cc13c18192f993f518451`.
- B01 consumer: `da0775b6bcf8ec930e0e9d4609f394a25e078d48`.
- Contract 2.1 reference: `1e3060def474d8486d853b62bd5a25d9bc04372b`.
- Hugging Face reconciliation revision: `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`.

## Observation closure

1. **Access recomputation.** Export validates every current OCR job and every source/embedded-image occurrence, reads durable positive holds, recomputes document and derivative access dispositions, and requires exact equality with the supplied access register before partitioning. Access and identity-assessment inputs can no longer replace source identity or native restriction fields.
2. **Isolated publication.** Transfer and quarantine roots must be disjoint and non-nested. A build occurs in fresh sibling staging roots, verifies an explicit exact file set, then atomically publishes it. Stale files in a reused destination are removed by replacement and cannot enter `TRANSFER_SHA256SUMS`.
3. **Evidence and input binding.** Cache validation binds configuration, processing key, image identity, PDF page identity, source bytes, rendered bytes, and exact artefact hashes. The complete physical inventory and every embedded occurrence are rehashed before consumption. Contract, producer and B01 checkouts must be at the requested revision and clean.
4. **Actual consumer and focused CI.** The exact R4 package was imported by the real B01 signed-import workflow. It activated 1,822 governed copies, served zero, held 1,785, rejected 37, quarantined zero, and returned no refusal or contract error. `.github/workflows/c16-producer-ci.yml` runs the dedicated Cycle 16 regression suite directly.
5. **Complete preservation inventory.** The local inventory contains 43,333 records and 2,246,529,803 bytes: 1,965 originals, 14,252 OCR text files, 7,126 coordinate files, 19,690 processing-evidence files, 286 transfer derivatives, seven exchange files and seven assurance files. Digest: `8fe5c8500e401c680abdf5f302abf3243497acd6c08ca2e65afbe9ce0d913b79`.

## Final R4 package

- Physical population: 1,965 = 1,822 transferable + 143 local quarantine.
- Contract populations: 1,822 identities/admissions, 3,457 anchors, 4,925 transferable relationships and 500 taxonomy nodes.
- Candidate provision associations remain accounted at 669; the unsupported bare-`AFT` reading is retained only in local unresolved evidence rather than promoted as an Act provision relationship.
- Transfer payload entries: 298.
- Transfer inventory digest: `c2f1740c4694ad7a263be7898de747f3c62b0af69cba24995fb541550e19f522`.
- B01 generation digest: `662d73d25be826b088cb759f01aee0e3ab831c854ef23131b6b632fcda63c84b`.

No OCR, extraction or Word conversion was repeated. No Hugging Face upload, application admission, publication, merge or legal promotion occurred. External-storage eligibility has not been independently confirmed; therefore every original remains either `HELD_LOCAL` or `PENDING_EXTERNAL_STORAGE_ELIGIBILITY`, and the uploaded count is zero.
