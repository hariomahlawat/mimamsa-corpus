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

Steps 1, 2 (tooling and dry run only) and 4 (prepared) are now done locally; see section 9. No HF write was made. It is the governed route (ADR-0004, `docs/governance/CORPUS_REPOSITORY_GOVERNANCE.md` section 2)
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

## 9. Section 8 steps 1, 2 and 4: done locally, no network writes

### 9.1 Step 1: fresh reproduction (result)

A fresh rebuild of the successor from tool commit `0fe8f519` was run into an empty directory (`<SCRATCH>/repro2`),
not the earlier stage, with PyMuPDF 1.26.6 and the same inputs. It reproduced the successor byte for byte:

- GENERATION.json sha256 is `e7cb8225e0e15833f1b2504ad38654f61e0471b9219ec69e5c8266f4a118a3f7`.
- 14,875 of 14,875 files equal `SUCCESSOR_SHA256SUMS`, with 0 mismatched, missing or extra.
- The stage's own SHA256SUMS is identical, and the register is byte-identical to `SUCCESSOR_REGISTER.jsonl`.
- The build reported `strict_valid: true`, with 6,821 SITE_VERIFIED and 3,207 ASSERTED_BOUND receipts.

An independent second run with `--check` gave `check: OK` with no differences. The unchanged strict validator on the
fresh stage reported:

- 0 exchange, identity and receipt issues, and 0 missing originals;
- 6,821 SITE_VERIFIED and 3,207 ASSERTED_BOUND receipts, `strict_valid: true`;
- for the 113: G06 SITE_VERIFIED for all 113, 35 site-verifiable, and 78 refused only on G07 image accounting.

Its output is identical to the committed `VALIDATION_SUCCESSOR.json`. The comparison with the HF-materialised
predecessor reported `only_intended_differences: true`, and its output is identical to the committed
`COMPARISON_PREDECESSOR_SUCCESSOR.json`.

PyMuPDF printed "cannot create appearance stream" warnings on stderr. The same warnings appear in the earlier runs,
and they have no effect on the output bytes.

### 9.2 Command recipe (repeatable verbatim)

Placeholders:

- `<REPO>` is a checkout of this branch.
- `<SCRATCH>` is an empty scratch directory.
- `<PY126>` is a Python 3.11+ interpreter with PyMuPDF 1.26.6, which the byte-identical build requires (R-2).
- `<PY>` is any interpreter with the project requirements and pytest.
- The pinned inputs are local copies fetched from HF, each identified by its hash:

| Placeholder | What it is |
|---|---|
| `<INDEX>` | HF file index of `main` at `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (C14 originals) |
| `<CAS>` | content-addressed cache holding those originals |
| `<V7_RECORDS>` | v7 `records.jsonl`, sha256 `f4f1e4c3e91a50e0a87185c499382c6871281093bb96378d4805fab816ea87e2` (HF `217020db`) |
| `<V7_PAGES>` | v7 `pages.jsonl.gz`, sha256 `929c58b49574f1fdfa5c4b38aab8ce5a9780a7395ea02a56c7faa479a47aac9f` (HF `217020db`) |
| `<IMAGE_OCR_DIR>`, `<PAGE_OCR_DIR>` | the Stream A image-OCR and page-OCR text folders the committed P2 registers list |
| `<PRED_GEN>` | the predecessor GENERATION.json at HF `2a9eeef4`, sha256 `0591ee5b58fb2b4bbb93c3f37b0866f3fd6772e3a6ad3d3f8b983328ffc7806e` |
| `<PRED_STAGE>` | the predecessor downloaded at HF `2a9eeef4` and materialised in stage layout (`hf_receipts_transport.materialise`; exchange files under `exchange/`) |
| `<PARENT_TREE>` | a tree listing of HF `2a9eeef4` (`hf_branch_write.py tree --batch wp2_2026-12-07 --out <PARENT_TREE>`, read-only) |

Run every command from `<REPO>`. Each one is a single line.

```
# 1a. build (route B 1.1.0 at 0fe8f519, git archive into <SCRATCH>/src-0fe8f51903da)
<PY126> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/reproduce_route_b.py --repo <REPO> --commit 0fe8f519 --workdir <SCRATCH> -- --index <INDEX> --cas <CAS> --v7-records <V7_RECORDS> --v7-pages <V7_PAGES> --out <SCRATCH>/stage --register-out <SCRATCH>/SUCCESSOR_REGISTER.jsonl --relevance-decisions @P2/RELEVANCE_DECISIONS.jsonl --decorative-images @P2crlf/DECORATIVE_IMAGES.json --image-ocr @P2crlf/IMAGE_OCR_REGISTER.jsonl --image-ocr-summary @P2/IMAGE_OCR_SUMMARY.json --image-ocr-dir <IMAGE_OCR_DIR> --page-ocr @P2/PAGE_OCR_REGISTER.jsonl --page-ocr-summary @P2/PAGE_OCR_SUMMARY.json --page-ocr-dir <PAGE_OCR_DIR> --successor-of <PRED_GEN> --predecessor-hf-revision 2a9eeef413b85f845af8b34748a2db59d4754906

# 1b. independent rebuild compared byte for byte with 1a (prints "check": "OK")
<PY126> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/reproduce_route_b.py --repo <REPO> --commit 0fe8f519 --workdir <SCRATCH> -- --index <INDEX> --cas <CAS> --v7-records <V7_RECORDS> --v7-pages <V7_PAGES> --out <SCRATCH>/stage --register-out <SCRATCH>/SUCCESSOR_REGISTER.jsonl --relevance-decisions @P2/RELEVANCE_DECISIONS.jsonl --decorative-images @P2crlf/DECORATIVE_IMAGES.json --image-ocr @P2crlf/IMAGE_OCR_REGISTER.jsonl --image-ocr-summary @P2/IMAGE_OCR_SUMMARY.json --image-ocr-dir <IMAGE_OCR_DIR> --page-ocr @P2/PAGE_OCR_REGISTER.jsonl --page-ocr-summary @P2/PAGE_OCR_SUMMARY.json --page-ocr-dir <PAGE_OCR_DIR> --successor-of <PRED_GEN> --predecessor-hf-revision 2a9eeef413b85f845af8b34748a2db59d4754906 --check

# 1c. against the git-held manifest: GENERATION.json sha256, every file, the register
#     (sha256sum -c reads the stage-relative paths of SUCCESSOR_SHA256SUMS; 14,875 lines OK)
cd <SCRATCH>/stage && sha256sum -c <REPO>/legal_knowledge/audit_work/V3-STREAM-A/WP2/SUCCESSOR_SHA256SUMS --quiet && cd <REPO>
sha256sum <SCRATCH>/stage/exchange/GENERATION.json        # e7cb8225e0e15833f1b2504ad38654f61e0471b9219ec69e5c8266f4a118a3f7
cmp <SCRATCH>/SUCCESSOR_REGISTER.jsonl legal_knowledge/audit_work/V3-STREAM-A/WP2/SUCCESSOR_REGISTER.jsonl

# 1d. unchanged strict validator with the B01 by-hash lookup, and site simulation (repo = the export of 1a)
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/wp2_validate_generation.py --repo <SCRATCH>/src-0fe8f51903da --stage <SCRATCH>/stage --cas <CAS> --decorative-images <SCRATCH>/src-0fe8f51903da/legal_knowledge/audit_work/V3-STREAM-A/P2/DECORATIVE_IMAGES.json --image-ocr <SCRATCH>/src-0fe8f51903da/legal_knowledge/audit_work/V3-STREAM-A/P2/IMAGE_OCR_REGISTER.jsonl.crlf --image-ocr-summary <SCRATCH>/src-0fe8f51903da/legal_knowledge/audit_work/V3-STREAM-A/P2/IMAGE_OCR_SUMMARY.json --population legal_knowledge/audit_work/V3-STREAM-A/WP2/WP2_INVENTORY.jsonl --ledger 0 --out <SCRATCH>/VALIDATION_SUCCESSOR.json

# 1e. successor differs from the predecessor only where intended
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/WP2/wp2_compare_generations.py --predecessor <PRED_STAGE> --successor <SCRATCH>/stage --out <SCRATCH>/COMPARISON_PREDECESSOR_SUCCESSOR.json

# 2a. upload plan (dry run; writes WP2/HF_UPLOAD_MANIFEST_*, WP2/HF_UPLOAD_PLAN_*; local paths only in <SCRATCH>/hfplan)
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py plan --batch wp2_2026-12-07 --repo <REPO> --stage-b <SCRATCH>/stage --parent-tree <PARENT_TREE> --parent-tree-kind provided --work <SCRATCH>/hfplan
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py plan --batch wp2_2026-12-07 --repo <REPO> --stage-b <SCRATCH>/stage --parent-tree <PARENT_TREE> --parent-tree-kind provided --work <SCRATCH>/hfplan --check

# 2b. receipts transport (writes WP2/HF_TRANSPORT_*, WP2/HF_UPLOAD_PHYSICAL_*, WP2/HF_UPLOAD_DRYRUN_*; archive in <SCRATCH>/hfplan/transport)
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/hf_receipts_transport.py build --batch wp2_2026-12-07 --stage <SCRATCH>/stage --work <SCRATCH>/hfplan

# 2c. tests
<PY> -I -m pytest -q legal_knowledge/audit_work/V3-STREAM-A/P2/test_hf_wp2_batch.py legal_knowledge/audit_work/V3-STREAM-A/P2/test_hf_receipts_transport.py legal_knowledge/audit_work/V3-STREAM-A/P2/test_cover_metadata.py legal_knowledge/audit_work/V3-STREAM-A/WP2/test_wp2.py
```

In this run, 1d and 1e used the `<SCRATCH>/repro2` stage and export, and both wrote outputs equal to the committed
`VALIDATION_SUCCESSOR.json` and `COMPARISON_PREDECESSOR_SUCCESSOR.json` (see 9.1).

### 9.3 Step 2: upload tooling and the dry-run plan (nothing sent)

- **`P2/hf_branch_write.py`.** New batch `wp2_2026-12-07` (generation-only, receipts via transport, git-held files in
  `WP2/`).
  - **Parent.** The parent is `2a9eeef4`. Selecting the batch requires that batch `v3a_2026-12-07` is verified and
    ends there.
  - **What `plan` checks.**
    - The stage equals the git-held `SUCCESSOR_SHA256SUMS` exactly, and GENERATION.json equals the committed report.
    - Every declared exchange file is present.
    - No identity matches the restricted register.
    - Every target path, and the whole generation and transport folders, is absent from the parent tree.
  - **Parent-tree listing.** The tool's only tree listing is the read-only `tree` command (a network read). This dry run
    therefore used the provided cached listing of `2a9eeef4` (34,334 paths, sha256 `6c50fe77…`) and recorded it as
    `parent_tree.kind: provided`.
  - **Upload guard.** `upload` refuses unless the plan was rebuilt from a live `tree` listing
    (`--parent-tree-kind live`). That re-plan is a required precondition of the write.
  - **What `upload` sends.** It sends the physical list only, which is the non-receipt files plus the three transport
    files. It sends new paths only, in commits of at most 2,500 files, each pinned to the previous head starting at
    `2a9eeef4`.
  - **Verify.** `verify` for this batch is `hf_receipts_transport.py verify`.
- **`P2/hf_receipts_transport.py`.**
  - Its files now live in the batch's folder.
  - For a generation-only batch, `build` also writes the physical list and the dry-run summary, and records the
    loose receipts as `NONE`.
  - `_transport_files` checks the physical list against the hash the transport manifest records.
  - `verify` downloads exactly the physical list, with no loose receipts and no v1 records, then materialises and
    checks every logical file. It takes `--threads`.
  - Its own `upload` refuses this batch.
- **Line endings.** `WP2/.gitattributes` marks `HF_*` and `SUCCESSOR_*` as `-text`, so every checkout has the exact
  bytes the hashes pin. This matters because `core.autocrlf=true` is in use here, and the P2 transport files of batch 2
  are CRLF in this checkout.
- **Tests.** `P2/test_hf_wp2_batch.py` has 13 tests. P2 has 55 passing, including the existing transport and cover
  tests, and `WP2/test_wp2.py` has 7 passing.

**Dry-run upload plan.** The files are `WP2/HF_UPLOAD_PLAN_wp2_2026-12-07.json`, `HF_UPLOAD_MANIFEST_…tsv`,
`HF_UPLOAD_PHYSICAL_…tsv`, `HF_TRANSPORT_…json` and `.tsv`, and `HF_UPLOAD_DRYRUN_…json`.

| | Files | Bytes | sha256 |
|---|---|---|---|
| Logical generation (`HF_UPLOAD_MANIFEST`) | 14,875 | 55,528,708 | manifest `9d430e7c…` |
| of which receipts (travel in the archive) | 10,028 | 10,985,767 | |
| Physical upload (`HF_UPLOAD_PHYSICAL`) | **4,850** | **65,072,745** | list `4992fa78…` |
| derivatives / exchange / image_ocr / page_ocr | 2,324 / 7 / 2,237 / 279 | 16,597,619 / 23,026,077 / 2,659,656 / 2,259,589 | |
| transport: `registers_receipts.tar` | 1 | 18,237,440 | `9fc8a8f82f04de71ab6a44b45ed669f5bbe597fd021d0d8950e56ede43815406` |
| transport: `HF_TRANSPORT_RECEIPTS.tsv` | 1 | 2,290,515 | `0b6e67fb4293546f261fc7efec929ca22cc3fb0a8976b59a5ac18fc3dad86070` |
| transport: `HF_TRANSPORT.json` | 1 | 1,849 | `84d6c407…` |
| Commits (2,500 files each) | 2 | | |

The archive rebuilds byte-identically. The tool builds it twice in each run and compares the results, and a second
`build` wrote identical files.

**Write order for the owner:**

1. `hf_branch_write.py tree --batch wp2_2026-12-07 --out <PARENT_TREE>`
2. `plan … --parent-tree-kind live`. The manifest must still hash to `9d430e7c…`, because the plan's parent-tree record
   is the only thing that changes.
3. `hf_receipts_transport.py build`
4. `hf_branch_write.py upload --batch wp2_2026-12-07 --work <SCRATCH>/hfplan`
5. `hf_receipts_transport.py verify --batch wp2_2026-12-07 --work <SCRATCH>/hfplan --download-root <fresh> --recon <fresh> --threads 2`
6. Run `wp2_validate_generation.py` on the reconstruction, then commit the write record.

### 9.4 Step 4: prepared, not run

`MKR2_SUCCESSOR_SPEC_NOTE.md` holds the spec and fetch-plan additions:

- The successor goes after the predecessor, with manifest `e7cb8225…`, HF revision placeholder `<R_WP2>` and a
  transport entry.
- It also records the `make_fetch_plan.py` single-revision gap.

## 10. Files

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
| `HF_UPLOAD_PLAN_wp2_2026-12-07.json`, `HF_UPLOAD_MANIFEST_wp2_2026-12-07.tsv` | dry-run upload plan and logical manifest (section 9.3) |
| `HF_UPLOAD_PHYSICAL_wp2_2026-12-07.tsv`, `HF_UPLOAD_DRYRUN_wp2_2026-12-07.json` | the files that physically travel; dry-run totals |
| `HF_TRANSPORT_wp2_2026-12-07.json`, `HF_TRANSPORT_RECEIPTS_wp2_2026-12-07.tsv` | receipts transport manifest and receipt list (archive built locally, not committed) |
| `MKR2_SUCCESSOR_SPEC_NOTE.md` | step 4 spec and fetch-plan additions, prepared, not applied |
| `.gitattributes` | byte-exact checkout of the HF upload authorities |
| `../P2/hf_branch_write.py`, `../P2/hf_receipts_transport.py`, `../P2/test_hf_wp2_batch.py` | batch `wp2_2026-12-07` tooling and its 13 tests |
