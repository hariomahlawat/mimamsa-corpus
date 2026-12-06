# C16 Stage 4 core: S4-02 record streaming and S4-01 site-side DELTA

| | |
| --- | --- |
| Branch | `claude/c16-s4-core` |
| Base | `claude/c16-stage4` (cut from the consolidated review head `fa69e18b`, under review as #97) |
| Draft PR | #100 |
| Host | development machine shared with Codex OCR. Tests run under Budget B (`dotnet build -m:2`, below-normal priority). Benches run one at a time under the `shared_host` budget (job object capped at 16.66%, 4 GiB) |
| Machine-readable | `S4_CORE_RESULTS.json`; J1 journey evidence `j1-fixture-local-windows.json`; real delta `real-sample-290-350-delta.json` |

Acceptance levels are kept apart (SG-5). **FIXTURE** means test fixtures and CI. **SYNTHETIC** means clones of the real 290 sample; it shows the mechanism and gives memory figures. **REAL-SAMPLE** means the real 290 build on this host only. Nothing here is a full-corpus claim, a production approval, contract acceptance or permission to merge.

## 1. S4-02: record-by-record streaming with bounded memory

### What changed

- **Contract (additive)**
  - New module `mimamsa_contract/recordstore.py`. `RecordStore` is a SQLite file in a private import work folder, with the page cache capped at 8 MiB.
  - `validate_bundle(..., record_store=store)` runs step 5 through `records_streaming`. Pass 1 reads each record file line by line, hashes the file as it reads, reports the same line-level issues, stores each validated line and builds the cross-record context.
  - Pass 2 replays the stored records in `LOAD_ORDER` through the unchanged `record_issues`.
  - Without `record_store`, `validate_bundle` is the unchanged in-memory reference.
  - New function `validate_reconstructed`: the state-level checks for S4-01.
- **Importer**
  - Records are read back one at a time from the store, in manifest file order and line order. The S3-A importer re-read and parsed the bundle files instead.
  - Verified documents (`_VerifiedDocs`) and verified derivatives (`_VerifiedDerivatives`) are indexed on disk. Passages and documents are re-read through small LRUs.
  - Research files are checked line by line. The splitting is proven equal to the reference's `splitlines`. The files are then copied by a re-hashing copy.
  - `records/*.jsonl` are written by streaming.
  - `c16.run` keeps only the key set of the verified v1 records.
  - The work folder is removed on every exit path.
- **Not changed:** `classification_issues`, `exchange_issues` and every other check. Full cryptographic verification is kept.

### Parity: no check weakened, every refusal identical

- **Reference.** `mimamsa_importer/reference_s3a.py` is the S3-A `_import_release` (fa69e18b) kept verbatim.
- **Hook.** With `MIMAMSA_IMPORTER_PARITY=1`, every FULL import also runs the reference on a copy of the site. The `ImportResult` must match field by field and the site tree byte for byte (`parity.py`).
- **Importer coverage (FIXTURE).** The whole importer suite under the hook gives **280 passed**. That covers every import in DA-01/03/04/35, E1–E10, N1–N5, the C16 e2e, the contract negatives N01–N54 and X01–X35 carried in bundles, the receipt negatives, classification, accounting and the crash points. CI runs the suite a second time under the hook (app-ci, importer job). `test_s4_parity.py` checks that the hook detects an injected difference.
- **Contract coverage (FIXTURE).** Every `validate_bundle` call in `test_bundle.py` runs the reference and the streaming path. Code, message, location, severity, order and counters must all be identical (conftest `_streaming_differential`). `test_s4_streaming.py` covers stored-line order and bytes changed while streaming.
- **Byte identity (SYNTHETIC, 4k).** The new and the S3-A importer staged the same 4,000-document bundle into site trees that are identical byte for byte (4,242 files).

Two behaviour differences exist, and both are strictly safer:

1. **A record file whose bytes change between step 2 and step 5** is refused as `CHECKSUM_MISMATCH` ("changed while records were read"). The reference parsed the changed bytes. This needs a race and appears in no fixture.
2. **A record line containing U+2028, U+0085 or similar separators inside a JSON string** is handled differently. The reference re-split the files with `str.splitlines` and failed with an uncaught JSON error. The store keeps the LF-delimited line that validation accepted. No fixture contains such a line.

### Memory and time

The import peak is the importer child process's peak working set (S3-A method, `scale_bench.py import-only`). The old and new importers ran on the same bundle, one after the other.

| Run | Level | S3-A importer (same bundle, same host, now) | S4 importer | Site trees | S3-A report figure |
| --- | --- | --- | --- | --- | --- |
| 4,000 documents | SYNTHETIC | 281.0 MB, 99.3 s | **87.5 MB**, 106.8 s | identical (4,242 files) | 225 MB (other bundle) |
| 10,000 documents | SYNTHETIC | 480.4 MB, 479.7 s | **121.2 MB**, 291.2 s | identical (10,190 files) | 480 MB |
| Real 290 (3,262 candidates) | REAL-SAMPLE | 177.6 MB, 29.4 s | **137.1 MB**, 23.2 s | identical (594 files) | 178 MB |

Durations are indicative only. The host was shared with Codex OCR, and the S3-A 10k import ran inside the bench right after the build.

Notes:

- The 4k bundle here used the bench default `--max-bytes 600000` (a 220-document pool, 765 MB of originals), so its originals are larger than S3-A's 4k bundle.
- The 10k bundle used `--max-bytes 300000` (a 167-document pool), as S3-A did. It was built on C:, not on E:, and deleted after measurement.
- **What still grows with N:** the compact per-item maps (ids, copy hashes, page counts), `generation.json` built as one dict, the C16 report's legacy list, and the C16 exchange (`corpus-v2/`, held as bytes by `exchange_issues`). The real sample's C16 population is empty.

**Slope.** The S3-A importer grew by about 33 KB per document between 4k and 10k: the parsed records, including every passage. The S4 importer grows by about 5.6 KB per document. The two points use different clone pools, so this figure is indicative.

At the real 290 sample, the peak is dominated by fixed costs: interpreter, modules, pypdfium2, and the C16 stage's registers, including the v7 candidate set of 2,383 hashes. That is why the gain there is smaller (−23%). At 10k the peak falls by 75%.

The peak is not yet flat. The residual linear term comes from the items listed in the next bullet. Flattening it needs `generation.json`, the C16 report and the item maps streamed through the same store, which is listed as open below.

### Not done in this PR (S4-02 remainder)

- **Build side (kbuild S2 conversion, S4 bundle writing, the A2 page map): not streamed.** The build's Python peak is unchanged except where S9 now uses the streaming importer. The 4k and 10k build figures in the JSON come from the unchanged build code.
- **No configured memory ceiling or clean hard stop in the importer** (plan task 6).
- **`exchange_issues` is not streamed** (plan task 4 for the C16 exchange). Its population is zero in Stage 4 (plan S4-03).
- **No 40k synthetic point.** Deferred to a later item by the coordinator, as are the two bullets above on the build side and the memory ceiling.

## 2. S4-01: site-side DELTA application (B01/B05/B06)

### Mechanism

The importer applies a signed DELTA by rebuilding the FULL state the delta stands for, then runs the unchanged import on that state (`mimamsa_importer/delta.py`). The steps:

- **D0.** The signed delta passes `validate_bundle`: signature, checksums, and `DOWNGRADE_OR_REPLAY` against the site's active sequence. Its `KNOWLEDGE_RELEASE.json` passes the C16 manifest rules and the component inventory.
- **D1.** The base generation is retained on the site (`C16_DELTA_BASE_NOT_RETAINED`). Under the default policy it is the ACTIVE release (`C16_DELTA_BASE_NOT_ACTIVE`, arch §8.1).
- **D2.** `base_manifest_sha256` equals the sha256 of the `KNOWLEDGE_RELEASE.json` bytes the site holds for that generation (`C16_DELTA_BASE_MISMATCH`).
- **D3.** The FULL base release media (`base_bundle`) pass signed validation (`C16_DELTA_BASE_INVALID`). They are FULL transport (`C16_DELTA_BASE_NOT_FULL`) and carry exactly the bound manifest (`C16_DELTA_BASE_MISMATCH`).
- **D4.** The reference `mimamsa_kbuild.delta.apply` runs. `delta.full_manifest` (the exact inverse of `make_delta`) rebuilds the full-state manifest, and the state is verified against it:
  - exact file set (`C16_DELTA_STATE_MISMATCH`);
  - every file hash (`KR_INVENTORY`);
  - authoritative result digests and counts, recomputed with the contract's digest definitions (`KR_RESULT_DIGEST`).
- **D5.** `validate_reconstructed` checks paths, checksums, the restricted register and every record (streamed) on the rebuilt state (`C16_DELTA_STATE_INVALID` plus the contract codes). Then steps 2–5 of the import run unchanged.

S9 now checks that `full_manifest(delta, base)` equals the build's own full-state manifest byte for byte (`BUILD_DELTA_INVERSE`), and that the state passes `full_state_issues`. So every delta kbuild signs is invertible at a site.

Withdrawals stay enforced exactly as for a FULL import. The rebuilt state goes through the same C16 stage, so a copy the site has withdrawn is materialised and MARKED (`locally_excluded`), never servable (S3-C mark-not-drop). The response boundary applies the current exclusion state on every request.

**Byte identity.** A delta-staged generation equals the FULL-imported generation of the same release in:

- every generation file;
- the vault;
- the C16 decision index;
- every `generation.json` field except its import provenance: `sums_sha256` (the SHA256SUMS digest of the signed bundle actually imported) and the added `delta` section (base id, `base_manifest_sha256`, delta manifest sha256, full manifest sha256, base policy, shipped files, unchanged kinds).

### Results

- **FIXTURE, kbuild tests (`app/kbuild/tests/test_s4_delta.py`, 11 tests).**
  - G1→G2→G3 applied at one site equals FULL imports at a second site.
  - The inverse is exact for both deltas.
  - The refusal matrix leaves the site unchanged.
  - A withdrawn copy is marked and not servable, whether the delta physically ships its bytes (copy A, new in G2) or it is carried from the base.
  - **Crash-point sweep** (7 points: `delta_after_apply`, `delta_after_state_verified`, `delta_after_state_validated`, `after_vault_object`, `after_c16_index`, `before_rename`, `before_active`). After each crash:
    - the private work folder is gone;
    - the base still serves;
    - at the delta points the site is byte-identical to before;
    - re-offering the same delta recovers (resumes at `before_active`, quarantines the residue at `before_rename`), and the result equals a FULL import of G2.
- **FIXTURE, J1 (`c16_s3c_restore.py run --acceptance`, local Windows): 771/771 checks** (545 before this PR).
  - Site A imports G2 from the G1→G2 delta (policy `active`) and G3 from the G2→G3 delta (policy `retained`, because the journey stages every release before the journal activates any).
  - Each import is compared byte for byte with a FULL import on a copy of the site: identical, 49 generation files each.
  - Every later phase runs on the delta-applied G2 and G3: B03/B04 staging, journal activation, prune, rollback to G3, exclusions E1/E2 with the 45-route surface sweeps, backup, destroy, restore and the restored-site sweeps.
  - **Delta after withdrawal (owner-emphasised: no resurrection).** On the restored site B, both withdrawals are in force: E1 by doc id (the admitted copy) and E2 by copy hash (the statute).
    - G5, a DELTA on the ACTIVE G4, arrives. Its full state carries both withdrawn copies again.
    - It is applied (byte-identical to a FULL import of G5 on a copy of the site), staged with the production `stage` command (`ACTIVE_DEGRADED`), and activated through the journal as an in-process swap with reader loops (0 mixed responses).
    - Two full 45-route surface sweeps then run: one on the running web after the swap, one on a freshly started web. Both cover 45 of 45 inventory routes with nothing missing.
    - The wider-surface and per-document checks also run.
    - Both copies stay withheld on every surface. In G5's `generation.json` both are `locally_excluded` and not `servable`.
    - Scope: G5 is a delta on G4, which already holds both copies, so ORIGINALS and RECORDS are UNCHANGED_FROM_BASE. The withdrawn copies come back through the delta's full state, not as shipped bytes. The case where the delta physically ships a withdrawn copy's bytes is covered at FIXTURE level in Python (G2 ships copy A after A was withdrawn: kbuild test and the J1 delta refusal matrix row), without the C# sweep.
  - CI `c16-s3c-install` runs the same journey, including the G5 phase, on Linux and Windows.

**Delta refusal matrix** (FIXTURE; J1 rows asserted in C#; each row runs on a site holding the base, and the site state is identical before and after):

| Row | Code |
| --- | --- |
| base release media not supplied | `C16_DELTA_BASE_NOT_RETAINED` |
| base generation not on the site (never imported or pruned) | `C16_DELTA_BASE_NOT_RETAINED` |
| wrong base media (the FULL G2 offered as G1) | `C16_DELTA_BASE_MISMATCH` |
| `base_manifest_sha256` not the held base (delta re-signed) | `C16_DELTA_BASE_MISMATCH` |
| base retained but not ACTIVE (policy `active`) | `C16_DELTA_BASE_NOT_ACTIVE` |
| tampered delta byte, not re-signed | `CHECKSUM_MISMATCH` |
| tampered delta signature | `SIGNATURE_INVALID` |
| shipped text flipped, re-signed | `KR_INVENTORY` |
| RECORDS changed and its hash forged into the re-signed delta manifest | `KR_RESULT_DIGEST` |
| forged UNCHANGED_FROM_BASE claim (kbuild test) | `C16_DELTA_STATE_INVALID` and/or `C16_SOURCE_ACCOUNTING` |
| same delta replayed after application | no-op, nothing rewritten |
| same release id, other bytes (kbuild test) | refused, generations never rewritten |
| older delta after a newer release is ACTIVE (downgrade) | `DOWNGRADE_OR_REPLAY` |
| delta after the site withdrew a copy it adds and a carried copy | accepted; both copies `locally_excluded`, `servable()` false |

**REAL-SAMPLE 290 → 350** (`real-sample-290-350-delta.json`, local only)

- **The rebuild.** The 350 delta was rebuilt from the existing cache: S1 reused 1,052 cached files (589 MB), made **0 HF requests** and downloaded 0 bytes. No HF writes.
- **S9.** It passed, including the new `BUILD_DELTA_INVERSE` check: 135 files (207.7 MB) shipped against 718 in the full state, the same as S3-A.
- **Site X.** The real 290 was imported and activated (137.2 MB, 25.5 s), then the 350 DELTA was applied with `base_bundle` = the 290 media. It staged 350 documents, 350 derived texts and 4,628 candidates; peak 153.8 MB, 75.1 s.
- **Site Y.** The real 290 was imported, then the FULL 350 state (the build's S7 full state, development-signed on a scratch copy exactly as S9 does). Peak 146.7 MB, 36.7 s.
- **Comparison: byte-identical except provenance.** The 364 generation files, `generation.json` apart from `sums_sha256` and `delta`, the vault and the C16 decision index all match.
  - Delta `base_manifest_sha256` = `97ed4472f1d38bc18198abfbe242509a2b238134de5382f8b59e45ffbb2d0f6e`.
  - Rebuilt full manifest sha256 `0e343eef…`.
  - Unchanged from base: KNOWLEDGE_ROWS, RESEARCH_AIDS.
- **Real refusals.** Each ran on a site with the real 290 ACTIVE, and the site was unchanged after each:

  | Case | Code |
  | --- | --- |
  | base media absent | `C16_DELTA_BASE_NOT_RETAINED` |
  | the FULL 350 offered as base media | `C16_DELTA_BASE_MISMATCH` |
  | `base_manifest_sha256` forged, re-signed | `C16_DELTA_BASE_MISMATCH` |
  | tampered original | `CHECKSUM_MISMATCH` |
  | forged RECORDS digest, re-signed | `KR_RESULT_DIGEST` |
- **Cleanup.** The build tree (1.4 GB) and both scratch sites were deleted after measuring; the result JSON is kept.

### Not done in this PR (S4-01 remainder)

- **The site does not keep release media itself.** The FULL base release media must be supplied (`base_bundle`), as the restore journey already does for re-imports.
- **C# retention protection (done in this PR).** `ActivationEngine.Protected` now keeps the base of any generation whose `generation.json` records `delta.base_release_id`, while that generation is staged (present, never activated) or activating (in flight), even beyond the retention limit. Once the delta has been activated, its base is ordinary history again. Tests in `InstalledRetentionTests`:
  - `The_base_of_a_staged_delta_is_never_pruned`;
  - `The_base_of_an_activating_delta_is_never_pruned_and_stays_protected_after_an_aborted_activation`;
  - `The_base_of_an_activated_delta_is_ordinary_history`.

  The existing rule is unchanged: a staged generation that was never activated is itself still prunable.
- **Delta chains:** the base must be FULL-transport media, matching kbuild's rule. A site that holds only a base's delta media cannot apply the next delta.
- **SG-1 bypass through a sidecar dropped in a later delta** is covered only by the unchanged C16 stage on the rebuilt state (the S3 tests `test_hold_survives_a_dropped_sidecar…` and `test_v7_candidate_relabelled…` exercise that stage). There is no delta-specific test.
- **No synthetic 10k + 1k delta memory point.**

## 3. Proposed additive 2.1 items (for the package's 2.1 list; the review branch's package is not edited)

1. **`base_manifest_sha256`.** The sha256 of the base release's `KNOWLEDGE_RELEASE.json` bytes, as covered by the base `SHA256SUMS` and signature. Golden values:
   - real 290 base: `97ed4472…` (S3-A §2);
   - fixture G1 `R16-cp1-fixture-20261127-00000001`: `20a6ce8c8d4dbe8f8d1c3f207e2a31395a30d58ff64700927a2eba214402fec5`;
   - fixture G2, the manifest rebuilt at the site from the G1→G2 delta, which equals the FULL G2 manifest and is G3's bound base: `ad6a7c369d28d7594c7f45a509ff2bead51cc0d4fb20c1940e34c564df054ad2`.

   2.0 semantics are unchanged.
2. **Site-side DELTA application rule.**
   - The full-state manifest a DELTA stands for is defined as the inverse of `make_delta`: UNCHANGED_FROM_BASE gives the base component and base accounting entry; DELTA transport gives base files ∪ shipped files, ordered by path bytes, transport FULL; SHIPPED reads "shipped in this release".
   - The base media must be FULL transport.
   - Base policy `active` (arch §8.1) by default. `retained` is an explicit opt-in used only by J1's stage-everything-first flow, and needs review.
3. **New refusal codes:** `C16_DELTA_BASE_NOT_RETAINED`, `C16_DELTA_BASE_NOT_ACTIVE`, `C16_DELTA_BASE_MISMATCH`, `C16_DELTA_BASE_INVALID`, `C16_DELTA_BASE_NOT_FULL`, `C16_DELTA_STATE_MISMATCH`, `C16_DELTA_STATE_INVALID`.
4. **`generation.json` import provenance for a delta.** `sums_sha256` is the digest of the imported delta's SHA256SUMS, and an additive `delta` section is added. These are the only differences from a FULL import's generation.
5. **Streaming validation's extra `CHECKSUM_MISMATCH`** for bytes changed while records are read. It is stricter, and occurs only under a race.


## 4. Disk and what remains

- The synthetic benches ran on C: and were deleted after measurement.
- The real 350 delta build (about 1.4 GB on E:, hard-linked to the cache) and its scratch sites were deleted after measurement. Peak scratch stayed under 8 GB.
- **Remaining, deferred to a later item by the coordinator:**
  - build-side streaming in kbuild (S2 conversion, S4 writing, A2 page map);
  - the importer memory ceiling with a clean hard stop;
  - the 40k synthetic point.
- **Also remaining:**
  - streaming `exchange_issues`, `generation.json` and the C16 report;
  - the 10k + 1k synthetic delta memory point;
  - keeping release media on the site;
  - delta chains from delta-only base media;
  - a C# 45-route sweep after a delta that physically ships a withdrawn copy's bytes (needs a site whose retained base lacks the copy).

## 5. Tests and CI

| Suite | Result | Level |
| --- | --- | --- |
| importer (normal) | 280 passed | FIXTURE |
| importer under the parity hook | 280 passed | FIXTURE |
| kbuild | 82 passed earlier; `test_s4_delta.py` now has 11 tests (4 delta, 7 crash points), all passing | FIXTURE |
| C# retention (`InstalledRetentionTests`) | 9 passed (3 new) | FIXTURE |
| contract `test_bundle.py` + `test_s4_streaming.py` | all pass except the 9 pre-existing local Windows host failures (symlink privilege, NTFS path hazards, case collision, 8.3 alias), which also fail on `fa69e18b` | FIXTURE |
| J1 local Windows | 771/771, including the G5 delta-after-withdrawal phase | FIXTURE |
| Real 290 → 350 delta | byte-identical except provenance; 5/5 refusals | REAL-SAMPLE |

**CI.** Green on the earlier heads `f9f9a767` and `532f2bd2`: app-ci, app-windows-poc, and c16-s3c-install on Linux and Windows. The final head's run ids are in the PR and the hand-back.

**Disposables.** No `c16s3c_*` or `c16s4core_*` databases or roles remain on the local cluster after the J1 runs (checked).
