# WP-2: derivative reconciliation for finding F-1C (2026-12-07)

**Scope.** Producer generation `CG-20261206-streama-c14-e4732b81` (GENERATION.json sha256 `0591ee5b…`), pinned at HF
dataset revision `2a9eeef4`. Finding F-1C (`P2/mkr2/pilots/PILOT_FINDINGS_2026-12-07.md`): 113 eligible C16 copies
refused by the site as `C16_RECEIPT_UNVERIFIABLE` because their G06 receipt names a derivative
`…@c15-candidate-v7-pagelist/page-rederive-1` that the site cannot find. 78 of them are also affected by F-1B (PDF
image accounting, WP-1, not addressed here).

**Nothing was published.** No HF write, no push, no merge. Contract 2.1, receipt verification, admission gates and
acceptance oracles are unchanged. The pinned generation was read, never modified.

Local paths are written as `<REPO>` (git export of this branch), `<SCRATCH>` (the WP-2 scratch root), `<BUILD>`.

## 1. Result in one paragraph

The 113 derivatives are **not missing from the generation**. Their bytes are in it, but under the wrong name.
Route B 1.0.0 stored every page-rederive derivative as `derivatives/<source copy sha256>.txt`, while B01, the central
build and the site look derivatives up by the derivative's own sha256.

All 113 have one disposition, `IN_GENERATION_PATH_BY_COPY_SHA_REPRODUCIBLE`. For each copy:
- the bytes are present and match the HF blob at `2a9eeef4`;
- they re-derive byte for byte from the v7 page list with the committed tool;
- the source identity matches;
- the G06 receipt is correct as it stands.

The pinned generation itself rebuilds byte for byte from the committed producer at `8c5b237b`.

A governed successor generation, `CG-20261207-streama-c14-95dfc4c6`, was built locally from committed tools. It
stores the derivatives at their by-hash paths and adds provenance records for them, and it differs from the
predecessor only where intended. It passes the unchanged strict validator. In a simulation with the unchanged build
and importer code, it makes G06 site-verifiable for all 113 copies:
- **35** become fully verifiable;
- **78** remain refused, only on G07, which is F-1B (WP-1).

## 2. Root cause: a layout defect, not missing bytes

The premise "the derivative bytes exist only in the v7 package" does not hold:

- **The v7 package holds no derivative files.** It holds `records.jsonl` (per page `page_text_sha256`) and
  `pages.jsonl.gz` (page texts). Route B *re-derives* the `[[page N]]` derivative from the page list with the build's own
  `mimamsa_kbuild.page_format.rederive` and the committed `app/kbuild/config/page_rederive.json`.
- **The derivative bytes are in the pinned generation.** Route B 1.0.0 (`P2/build_route_b.py`, producer commit
  `8c5b237b`) stages them as `derivatives/<SOURCE COPY sha256[:2]>/<SOURCE COPY sha256>.txt`. All 2,383 files under
  `derivatives/` are named this way; none is named by its own sha256. `image_ocr/` (2,237) and `page_ocr/` (279) are named
  by their own sha256. The HF tree at `2a9eeef4` lists the same 2,383 paths; for the 113 copies the local bytes match
  the HF git blob ids (checked offline from the cached tree listing).
- **Every consumer looks them up by the derivative's own sha256.** B01 section 1 (`derivatives/<sha256>.txt … by hash`),
  the central build's S1 (`_generation_derivatives`: fetch `<dir>/**/<sha>.txt`, sha256 = file name) and the site importer
  (text index by sha256) all key on the hash the G06 receipt names. The producer's own readers
  (`validate_reconstructed_generation.py`, `build_route_b_v1.py`) read by copy sha256, which is why the producer's strict
  validation passed.
- **Why only 113 surfaced.** S1 finds none of the 1,069 eligible copies' G06 derivatives by name (the predecessor
  simulation below: 1,745 of 2,808 needed derivatives found, exactly the P1b F-1A count). For 956 copies the release's
  v1 text for the doc (route B v1 records) is byte-identical to the G06 derivative, so the importer found it by hash
  anyway. The 113 are the copies whose v1 text is the page-OCR derivative instead: all 113 are Punjab and Haryana High
  Court copies whose native text layer is unreadable (route B note "native text layer unreadable (font encoding)"), so
  route B declared two derivatives (`NATIVE_TEXT_LAYER` page-rederive, verified by G06; `OCR_PAGE_IMAGE` page OCR, the
  readable text that v1 serves).

## 3. Inventory (`WP2_INVENTORY.jsonl`, `WP2_INVENTORY_SUMMARY.json`)

Tool: `wp2_inventory.py` (read-only; `--check` recomputes and compares). Population rule: eligible effective admission,
G06 derivative not named in any generation folder, and not equal to the doc's v1 text in the reference release (P1b
bundle). It selects exactly **113** copies, of which **78** also carry F-1B and **35** are F-1C only, matching the pilot.

Per copy the inventory records: doc_id; source copy sha256 and size; every declared derivative (id, pipeline, method,
sha256, coverage, OCR engine) and which one the G06 receipt names; where each derivative's bytes are (generation path by
own sha256, generation path by copy sha256, HF tree at the pin with git blob check, the content-addressed HF caches,
the release bundle's text index) and whether they hash; the receipt artefact (present and hashing, producer tool and
commit, and whether the site's per-page hashes of the generation bytes equal the receipt payload); the reproduction
from the v7 page list; the source identity checks (original re-hashes, page count of the original = v7 page count =
coverage units, v7 record and receipt subject match); and generation membership (admission id, revision, decision).

| Disposition | Copies | Meaning |
|---|---|---|
| `IN_GENERATION_PATH_BY_COPY_SHA_REPRODUCIBLE` | **113** | G06 derivative bytes are in the pinned generation at `derivatives/<copy sha>.txt` (sha256 and HF blob verified); re-derived byte for byte from the v7 page list with the committed tool; every page equals the v7 `page_text_sha256`; the site's per-page hashes equal the receipt payload; source identity matches |
| `IN_GENERATION_PATH_BY_COPY_SHA_NOT_REPRODUCED` | 0 | |
| `V7_ONLY_REPRODUCIBLE` / `V7_ONLY_NOT_REPRODUCIBLE` | 0 | |
| `SOURCE_IDENTITY_MISMATCH` / `BYTES_ABSENT` | 0 | |

**Receipt naming.** The G06 receipt should keep naming the page-rederive derivative: it is the derivative G06 verified
(page hashes against v7), it is in the generation, and its coverage matches the identity. Re-pointing G06 at the
page-OCR derivative would be a different gate decision under a different rule (see section 7, D-3), not a
reconciliation.

## 4. Reproducibility of the pinned generation

`reproduce_route_b.py` runs route B exactly as committed at `8c5b237b` (code and repository inputs from
`git -c core.autocrlf=false archive`, the producer commit reported as `8c5b237b`, nothing else substituted) on the
pinned inputs (v7 records and pages at HF `217020db`, C14 originals at `f8a46dfa`, the committed P2 registers, the image
and page OCR texts). Result: **all 14,934 staged files and the route B register are byte-identical** to the pinned
generation (GENERATION.json `0591ee5b…`, 10,028 receipts, 2,383 derivatives, 2,237 image-OCR and 279 page-OCR texts),
`strict_valid: true`. So the 113 G06 derivatives are reproducible from committed tools and the pinned source bytes.

Two reproducibility findings (producer side; no effect on the bytes already published):

- **R-1 (checkout-dependent pins).** Route B 1.0.0 was run from a `core.autocrlf=true` checkout. It pinned
  `DECORATIVE_IMAGES.json` and `IMAGE_OCR_REGISTER.jsonl` by the sha256 of their CRLF checkout bytes (`0d8bc4f0…`,
  `d9aaa237…`), not of the committed LF blobs (the generation id hashes those bytes too). The other inputs were LF.
  `reproduce_route_b.py` passes the CRLF rendering of the committed blob (`@P2crlf/`), a deterministic transform, and
  says so. Future producer runs should read inputs from git blobs, not the working tree.
- **R-2 (unpinned PyMuPDF).** The byte-identical rebuild needs PyMuPDF 1.26.6 (the version the Stream A OCR runs record).
  Under PyMuPDF 2.1, the version `requirements.txt` pins, identities, admissions and receipts differ (`--check`
  DIFFERS; not analysed further). Successor mode now records the PyMuPDF version in its configuration and report.

## 5. Successor generation

**Why a successor, not an edit.** A generation is immutable once preserved (B01 section 1), every record and receipt
is bound to its `corpus_generation_id`, and governance allows only new paths and versions. Adding by-hash files to
the pinned generation's folder would change what `e4732b81` contains; a build-side merge is not contract-valid
(`app/kbuild/mimamsa_kbuild/generations.py`). So the missing piece, derivative bytes at the B01 by-hash paths with
their provenance, ships as a new producer generation. The predecessor stays as it is.

**Design (route B 1.1.0, opt-in successor mode of `P2/build_route_b.py`).** Same inputs, same gate rules, same
population. Exactly three things change:

1. **New generation id.** `CG-20261207-streama-c14-<8 hex>`. The hash covers the predecessor's inputs, the
   predecessor GENERATION.json bytes and the tool version, so a successor can never reuse an id.
2. **Derivative layout.** Each page-rederive derivative is staged as `derivatives/<sha[:2]>/<sha>.txt`, its own
   sha256 (B01 section 1), and is content-addressed. `image_ocr/` and `page_ocr/` are unchanged.
3. **Provenance in the generation.** Each identity's `provenance.processing_history` (the contract's
   `processing_step`) records how each declared derivative was made. For the page-rederive derivative this is
   `EXTRACT_TEXT` by `mimamsa_kbuild.page_rederive` (`mimamsa-kbuild-page-rederive/1`, config sha256 `b596db98…`,
   the build commit). Its inputs are the source copy sha256 and the v7 `records.jsonl` and `pages.jsonl.gz` sha256;
   its output is the derivative sha256. For the page-OCR derivative it is `OCR` with the page-OCR configuration sha256.
   The manifest pins the predecessor: a git entry and an HF entry at `2a9eeef4`, "retained, unchanged". The receipts'
   producer is route B 1.1.0 at the build commit, and the configuration records PyMuPDF 1.26.6.

Contract 2.1, the receipt kinds and rules, the gate logic and the admission rule set (`c16-admission` 1.1) are
unchanged. Succession under `generations.py` holds: the successor governs every `(doc_id, sha256)` the predecessor
governs, with the same decisions, so no hold is dropped.

**Built locally** under `<SCRATCH>/succ/stage` with `reproduce_route_b.py` at commit `0fe8f519` (git archive, PyMuPDF
1.26.6). The result is `CG-20261207-streama-c14-95dfc4c6`, GENERATION.json sha256
`e7cb8225e0e15833f1b2504ad38654f61e0471b9219ec69e5c8266f4a118a3f7`. It holds 2,383 identities, 3,635 admissions,
1,069 eligible, 10,028 receipts, 2,324 derivative files, 2,237 image-OCR and 279 page-OCR texts (14,875 files;
`SUCCESSOR_SHA256SUMS`). There are 2,324 derivative files rather than 2,383 because identical derivative bytes of
different copies share one content-addressed file. The producer's own run reported `strict_valid: true` (6,821
SITE_VERIFIED, 3,207 ASSERTED_BOUND). An independent second run in `--check` mode at the same commit is
**byte-identical** (`check: OK`, every staged file and the register).

**Only the intended differences** (`wp2_compare_generations.py`, `COMPARISON_PREDECESSOR_SUCCESSOR.json`):

- All 2,383 identities are equal except the generation id and the processing history.
- All 3,635 admissions are equal except their ids, generation and receipt references.
- All 10,028 receipts match by (copy, gate, revision) and are equal except generation, config, producer and, for G05 and
  G10, the identity-derived hashes.
- The derivative contents are exactly the predecessor's, with 0 misnamed. The image-OCR and page-OCR texts are
  identical.

**Validation with the unchanged strict validator** (`wp2_validate_generation.py`, `VALIDATION_SUCCESSOR.json`). The
calls are `rules.exchange_issues(strict)`, `rules.record_issues`, `receipts.recompute_site_facts` and
`receipts.resolve_receipts`, with the G06 derivative read at its B01 by-hash path. Result: 0 exchange issues, 0
identity issues, 0 receipt issues, 6,821 SITE_VERIFIED and 3,207 ASSERTED_BOUND, `strict_valid: true`. The same
validator on the pinned predecessor (`VALIDATION_PREDECESSOR.json`) gives 1,069 `C16_RECEIPT_UNVERIFIABLE` on G06, which
is the layout defect itself.

## 6. Site verification of the 113

This is a simulation with the unchanged consumer code, not a site import. The build's S1 rule
(`release.c16_derivative_needs` plus the rule "fetch `<dir>/**/<sha>.txt`, sha256 = file name") and S4 shipping (`text/<sha>.txt`)
fill the importer's text index. Then `mimamsa_importer.c16.byte_issues` and `site_facts` run, followed by
`receipts.resolve_receipts`. No v1 text is added, so a copy counts only through the generation's own files.

| | Pinned predecessor `e4732b81` | Successor `95dfc4c6` |
|---|---|---|
| Derivatives the eligible copies need / found by S1 | 2,808 / 1,745 | 2,808 / **2,808** |
| G06 of the 113 SITE_VERIFIED | 0 | **113** |
| The 113: verifiable (no item issue) | 0 | **35** |
| The 113: refused only on G07 `IMAGE_ACCOUNTING` (F-1B) | (78 refused on G06 and G07) | **78** |
| The 113: other refusals or byte issues | 35 refused on G06 | 0 |

The predecessor row reproduces the P1b pilot exactly: 1,745 derivatives fetched, 78 copies on G06 and G07, 35 on G06
alone.

**The site could verify 35 of the 113** from the successor: the copies without embedded images. The other 78 pass G06
and every other receipt except G07, which stays `C16_RECEIPT_UNVERIFIABLE` until WP-1 (F-1B) gives the importer PDF
image accounting. All 1,069 eligible copies' G06 derivatives become fetchable by hash, so the 956 that were served
through their v1 text no longer depend on it.

## 7. Decisions for the owner or producer

- **D-1 (producer/coordinator): adopt the successor.** Publishing the successor and pinning it in the MKR-2 spec is a
  new producer generation. Its records are those of the predecessor re-issued under the new id (same population, same
  decisions, same gate results, receipts re-issued by route B 1.1.0 from the same committed inputs, including the three
  ASSERTED_BOUND kinds: marking screen, relevance decision, duplicate resolution). That re-issue is the producer's to
  approve; nothing here decides it.
- **D-2 (coordinator): successor versus consumer-side lookup.** The alternative that needs no HF write is to let the
  central build's S1 also fetch `derivatives/<copy sha256>.txt` for an eligible copy and accept it only when its bytes
  hash to the G06 receipt's `derivative_sha256` (fail closed otherwise). That keeps every receipt check intact, but it
  writes route B 1.0.0's private naming into the consumer, against B01 section 1. WP-2 recommends the successor; the
  consumer change is not made here.
- **D-3 (producer): which derivative G06 should bind for unreadable native layers.** For all 113, G06 verifies the native
  text layer that route B itself found unreadable (vocabulary overlap below 0.5 with the page OCR); the readable,
  served text is the page-OCR derivative, which no G06 receipt covers. Keeping G06
  as is (WP-2's disposition) is correct for reconciliation. Whether G06 should instead verify the page-OCR derivative is
  a gate-rule decision (new admission revision, new receipts), not a WP-2 change.
- **D-4 (producer): route B v1 records.** The 628 route B v1 records (P2-6 batch 1) say in their curation text that
  they rest on an eligible admission in `e4732b81`. If the successor becomes the current generation, those texts cite
  the predecessor (still retained and pinned); regenerating them against the successor is optional and the
  producer's call.
- **D-5 (producer): R-1 and R-2.** Pin PyMuPDF for producer tools (or record it, as successor mode now does) and read
  pinned inputs from git blobs.
- **F-1B (WP-1)** is untouched: 78 of the 113 stay refused on G07 (`IMAGE_ACCOUNTING`) until the importer recomputes PDF
  image occurrences.

## 8. Publication (for the coordinator)

Nothing below was done. It is the governed route (ADR-0004, `docs/governance/CORPUS_REPOSITORY_GOVERNANCE.md` section 2)
for a routine HF write, after D-1.

1. **Rebuild and check** on the publishing machine from this branch's commit `0fe8f519` (tool) with PyMuPDF 1.26.6:
   `python -I WP2/reproduce_route_b.py --repo <REPO> --commit 0fe8f519 --workdir <SCRATCH> -- <inputs as in section 4>
   --out <stage> --register-out <SCRATCH>/SUCCESSOR_REGISTER.jsonl --successor-of <predecessor GENERATION.json>
   --predecessor-hf-revision 2a9eeef413b85f845af8b34748a2db59d4754906`. Then run the same command with `--check`. The
   GENERATION.json sha256 must be `e7cb8225…`, and every file must match `SUCCESSOR_SHA256SUMS` and
   `SUCCESSOR_REGISTER.jsonl`. Run `wp2_validate_generation.py` and `wp2_compare_generations.py`; both must pass.
2. **Upload as new paths only** under `legal_knowledge/producer_generations/CG-20261207-streama-c14-95dfc4c6/`, in the
   same flat layout as the predecessor (exchange files at the folder root, `registers/receipts/`, `derivatives/`,
   `image_ocr/`, `page_ocr/`). Parent the write on `2a9eeef4`, the verified head of batch `v3a_2026-12-07`. Do not
   touch any predecessor path.
   - `P2/hf_branch_write.py` needs a new batch entry and a generation-only plan: its present plan reads
     `ROUTE_B_REPORT.json` and also stages v1 records. Point the new plan at `WP2/SUCCESSOR_REPORT.json` and
     `SUCCESSOR_SHA256SUMS`, and require every path to be absent from the parent tree.
   - The 10,028 receipts exceed the 10,000-files-per-folder limit. Ship them as the deterministic receipts transport
     archive under `legal_knowledge/producer_generations_transport/CG-20261207-streama-c14-95dfc4c6/`
     (`P2/hf_receipts_transport.py`, owner decision 2026-12-07 option 1), with a new batch entry.
3. **Verify** by re-downloading at the pinned new commit into a fresh directory. Compare every file with
   `SUCCESSOR_SHA256SUMS` held in git, check that every parent path is unchanged (same blob ids), materialise the receipts
   from the archive and re-run `wp2_validate_generation.py` on the reconstruction. Record the HF commit id, parent, paths,
   manifest and result in this folder.
4. **Pin for MKR-2.** Add the successor to the build spec's `producer_generations` after the predecessor, oldest first
   (`generations.py`: the last ships, the earlier is a retained governance input), with its manifest sha256 `e7cb8225…`,
   the new HF revision and a receipts transport entry in the fetch plan. Then confirm with a pilot that the site serves
   the 35 and refuses the 78 only on G07.

## 9. Files

| File | What |
|---|---|
| `wp2_inventory.py` | inventory and dispositions (read-only, `--check`) |
| `WP2_INVENTORY.jsonl`, `WP2_INVENTORY_SUMMARY.json` | the 113 with dispositions; summary and tool pins |
| `reproduce_route_b.py` | runs route B exactly as committed at a commit (git archive, LF blobs; CRLF rendering where 1.0.0 pinned checkout bytes) |
| `../P2/build_route_b.py` | route B; successor mode added (tool 1.1.0, opt-in); default behaviour unchanged |
| `wp2_validate_generation.py` | unchanged strict validation with the B01 by-hash lookup; build S1 and site importer simulation |
| `VALIDATION_PREDECESSOR.json`, `VALIDATION_SUCCESSOR.json` | validation and simulation results |
| `wp2_compare_generations.py`, `COMPARISON_PREDECESSOR_SUCCESSOR.json` | successor differs from the predecessor only where intended |
| `SUCCESSOR_REPORT.json`, `SUCCESSOR_REGISTER.jsonl`, `SUCCESSOR_SHA256SUMS` | successor build record and manifest (git-held authority for an HF write) |
| `test_wp2.py` | 7 tests |
