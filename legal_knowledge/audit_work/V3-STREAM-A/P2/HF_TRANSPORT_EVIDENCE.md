# HF batch 2: receipts transport archive and verification (evidence for Codex H-G1 / H-G2)

Status: prepared for independent examination. Not self-certified. T0_RESEARCH_ONLY; nothing released or promoted.

## 1. Why a transport adaptation was needed

Hugging Face refuses a commit when a folder would hold more than 10,000 files. Contract 2.1 requires every receipt
artefact at the flat path `registers/receipts/<sha256>.json` (`app/contract/mimamsa_contract/c16/receipts.py`,
`RECEIPT_PATH`; refusal code `C16_RECEIPT_PATH`). Generation `CG-20261206-streama-c14-e4732b81` has 10,028 receipts.
Part 7 of the first upload attempt was refused, and nothing from it landed. Parts 1–6 had already placed 8,137
receipts as loose files.

**Owner decision (2026-12-07): option 1, a deterministic receipts archive, strictly as a transport and storage
adaptation.** Contract 2.1, canonical receipt paths, generation identity, receipt contents, hashes, inventories and
admission semantics are unchanged. Contract 2.1 was not modified. This mechanism is to be used for future oversized
receipt populations.

## 2. Design

| Element | Location |
|---|---|
| Implementation | `hf_receipts_transport.py`: `build_archive`, `read_archive` (fail-closed reader), `materialise` (clean-directory reconstruction), plus the `build` / `upload` / `verify` commands |
| Tests | `test_hf_receipts_transport.py`: 32 tests, all synthetic |
| Validator run | `validate_reconstructed_generation.py`: calls the unchanged `rules.exchange_issues(mode="strict")`, `rules.record_issues`, `receipts.recompute_site_facts` and `receipts.resolve_receipts`, exactly as `build_route_b.py` does, over the reconstruction |
| Git-held transport manifest | `HF_TRANSPORT_v3a_2026-12-07.json`: archive HF path, sha256 `701fa388…31d4`, 18,237,440 bytes, format, 10,028 receipts, receipt-list sha256 |
| Git-held receipt list | `HF_TRANSPORT_RECEIPTS_v3a_2026-12-07.tsv`: sha256, bytes and canonical HF path of every receipt |
| HF archive | `legal_knowledge/producer_generations_transport/CG-20261206-streama-c14-e4732b81/registers_receipts.tar`, with copies of both manifests beside it, outside the generation folder, so the generation folder holds canonical paths only |

**Archive format.**
- POSIX ustar, uncompressed.
- One regular-file member per receipt, sorted by name.
- Member name = the canonical generation-relative path.
- Normalised metadata: mode 0644, uid/gid 0, empty uname/gname, mtime 0.
- No directory, link, device or PAX/GNU members.
- Two builds in separate processes were byte-identical.

**The reader refuses:**
- an archive hash mismatch;
- non-regular, non-normalised or extended-header members;
- unsafe or non-canonical names (absolute paths, `..`, backslashes, subfolders);
- duplicates and out-of-order members;
- content that does not hash to its name (corruption), or a conflict with the git-held list;
- missing or extra receipts.

**The materialiser:**
- writes only into a clean directory;
- takes every receipt from the archive;
- requires each loose receipt to be byte-identical to its archived copy;
- refuses any downloaded file outside the logical manifest, and any logical file it cannot reconstruct;
- checks every reconstruction path stays inside the staging root;
- re-reads the result from disk and requires exact equality with the logical upload manifest.

**Loose receipts.** The 8,137 loose receipts on the branch are preserved and documented as
`REDUNDANT_PARTIAL_TRANSPORT_COPY`. They are not a separate receipt population. No HF file was deleted.

## 3. Commit chain on `stream-a-mkr2` (main unchanged at `f8a46dfa`)

| Part | Commit | Parent | Files |
|---|---|---|---|
| 1 | `2044c0f9dce292bd7632ab7395751c39c4d85765` | `7575e44c7224` | 2500 |
| 2 | `d4434ea74409cc2484a0bb368101fa001390aa20` | `2044c0f9dce2` | 2500 |
| 3 | `8293c3fc939739f9fd2c41444903413273a3c9f5` | `d4434ea74409` | 2500 |
| 4 | `c2aab608df147aa7b0bf457f75ba2021c0ef05ab` | `8293c3fc9397` | 2500 |
| 5 | `88ff21e2fa3ed66889452dfda816d98e4b999617` | `c2aab608df14` | 2500 |
| 6 | `a10e32810857fa93f2a0639d5aeb615afc4659e0` | `88ff21e2fa3e` | 2500 |
| 7 | `2a9eeef413b85f845af8b34748a2db59d4754906` | `a10e32810857` | 6: archive, 2 manifest copies, 3 empty generation files |

The parent `7575e44c…` is the verified batch-1 revision. The tool refuses a later batch whose parent is not the
previous batch's recorded, verified final revision. Batch 2 also replaces 628 v1 metadata records that batch 1 added,
as versioned corrections; each is listed with its old and new sha256 in `HF_UPDATE_PATHS_v3a_2026-12-07.tsv`. No
original or text file was replaced.

## 4. Verification at `2a9eeef4` (`HF_WRITE_RECORD_v3a_2026-12-07.json`, `verification`)

- **Downloads.** Fresh-directory download of all 15,006 physical files and the 800 unchanged batch-1 v1 meta/text
  files. 0 mismatched or failed; HTTP 429 responses were retried by the client.
- **Tree comparison with the parent.**
  - 31,255 parent paths. None changed except the 628 listed corrections, and the replaced set equals the list.
  - 14,378 added paths, equal to the physical new paths.
  - The attributes file changed only by 255 appended LFS rules, all for uploaded paths.
- **Reconstruction.**
  - 14,934 logical generation files, 10,028 receipts from the archive, and 8,137 loose copies identical to them.
  - The reconstruction's `SHA256SUMS` (sha256 `13bfbad1…7e8f`) is byte-identical to the producer stage's.
- **Unchanged strict validation on the reconstruction** (`RECON_VALIDATION_v3a_2026-12-07.json`):
  - 2,383 identities, 3,635 admissions and 1,069 eligible;
  - all 10,028 receipt artefacts resolved;
  - 0 exchange issues, 0 identity-record issues and 0 receipt issues;
  - all 2,383 originals re-hashed;
  - generation id, eligible count and receipt count equal the producer report.
- **Negatives on the reconstruction** (`RECON_NEGATIVES_v3a_2026-12-07.json`): 19/19 as expected.
- **v1 check over the downloaded route B records** (`RECON_V1_CHECK_v3a_2026-12-07.json`):
  - all_ok, with all 1,069 records accepted and SG-1 clean;
  - the superseded generation refuses exactly its 441 unadmitted records;
  - a changed doc_id is refused, and so is an unpinned revision.

  A first run pointed the check at the whole download root, which also holds the 88 route A records outside the
  route B check's scope, so it refused 529 (441 + 88). Restricting the check to the route B rows gives the result
  above.
- **Build pin.** `MKR2_BUILD_INPUTS.json` (version 1.1) was updated to `2a9eeef4` only after all of the above passed.

## 5. Reproduce

```
python -I hf_receipts_transport.py build  --batch v3a_2026-12-07 --stage <route B stage> --work <dir>
python -I -m pytest -q test_hf_receipts_transport.py
python -I hf_receipts_transport.py verify --batch v3a_2026-12-07 --work <dir> --download-root <fresh> --recon <fresh>
python -I validate_reconstructed_generation.py --repo <REPO> --stage <recon> --cas <cas> --decorative-images DECORATIVE_IMAGES.json --image-ocr IMAGE_OCR_REGISTER.jsonl --image-ocr-summary IMAGE_OCR_SUMMARY.json --report ROUTE_B_REPORT.json --out <json>
python -I route_b_negatives.py --repo <REPO> --stage <recon> --cas <cas> --out <json> --decorative-images DECORATIVE_IMAGES.json --image-ocr IMAGE_OCR_REGISTER.jsonl --image-ocr-summary IMAGE_OCR_SUMMARY.json --image-ocr-dir <recon>/image_ocr
python -I check_route_b_v1.py --repo <REPO> --v1 <downloaded route B v1 records> --stage <recon> --cas <cas> --prior-stage <5be469e2 stage> --out <json>
```

## 6. Points for independent examination

1. The verifier, validator run and tests were written by the producer. An independent re-download and reconstruction,
   with the reader reviewed against the format statement, is the meaningful check.
2. **Line endings.** The git-held manifests are hashed as committed (LF). A checkout with `core.autocrlf=true`
   rewrites the working copy to CRLF, so read them with `git show <commit>:<path>` or with autocrlf off before hashing.
3. **Originals.** The v1 check and the validator read originals from the content-addressed cache of files downloaded
   from this dataset, re-hashing each. The 443 new originals were also re-downloaded at `2a9eeef4` and matched.
4. **Image-OCR texts.** The validator reads image-OCR texts from the reconstruction's `image_ocr/` folder, so those
   bytes came from HF.
5. **Branch housekeeping.** The loose partial receipts remain on the branch. Removing them would be a deletion, which
   needs owner approval, and none is proposed.
