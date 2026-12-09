# V3A09_C3_RECONCILE: corrective action for V3A-09 (C3 metadata, blob and identity reconciliation)

- **Finding addressed:** V3A-09 (P2). Closure stays with Codex. This record does not close the finding.
- **Branch:** `claude/v3a-09-c3-reconcile`. **Base:** `eb33cf5b` (claude/v3-integration). Commit SHA: the commit that adds this file. The coordinator's report gives the exact SHA.
- **No network access.** No source was downloaded again. The tool imports no network library. It reads only committed C3 records and stored blobs. No push, no Hugging Face writes, no admission and no AUTH-LEDGER operation.

## What changed

| File | Change |
| --- | --- |
| `legal_knowledge/audit_work/V3-C3/RECONCILE/c3_reconcile.py` | New. `freeze` reconciles every C3 item and writes a canonical, hashed snapshot. `dispose` regenerates the 70 dispositions from that snapshot only. |
| `.../RECONCILE/C3_FROZEN_METADATA.json` (+ `.sha256`) | The frozen snapshot of 35 items: 23 acquired files, 3 route A candidates and 9 research-held files. It also holds the pinned input hashes, the coverage missing set and the producer's dispositions. Content SHA-256 `21246faf936271bfb1a97c58d3e765adbd88d259cfc36a85447ee5cf0e3f0453`. |
| `.../RECONCILE/DISPOSITION_RECONCILED.json` / `.md` | The regenerated dispositions, with before and after counts and a reason for every hold. |
| `.../RECONCILE/test_c3_reconcile.py`, `tests/test_legal_audit_v3_c3_reconcile.py` | 19 tests (synthetic fixtures plus checks on the committed snapshot). |
| `legal_knowledge/audit_work/V3-C3/golden_coverage.py` | Records `corpus.metadata_dir_digest`, a digest of the exact metadata records read. The producer's run pinned only the outcome register, which is why the GS-0150/0151/0155 drift could not be explained. Classification logic is unchanged. |
| `.gitattributes` | `RECONCILE/*.json` and `*.sha256` are `-text`, so the pinned bytes do not change on a `core.autocrlf` checkout. |

The producer's files (`ACQUISITION/*`, `GOLDEN_COVERAGE.*`) are unchanged. The reconciled dispositions sit beside them and do not replace them.

### Checks per item (`freeze`)

- **HTTP metadata (request log):**
  - `H0`: the host is on the allow-list.
  - `H1`: exactly one 200 download row is logged for the exact source URL.
  - `H2`: logged bytes equal the claimed bytes.
  - `H3`: content type is `application/pdf`.
  - `H4`: the log time falls within 300 s after `retrieved_at`.
  - `H6`: for research rows only, the logged sha256 is unique.
  - `H5` (ETag, Last-Modified, Content-Length): **NOT_RECORDED**. The producer's logs never kept these headers. This is reported as a limitation, never counted as agreement.
- **Blob:**
  - `B1`: the blob is present under its sha256.
  - `B2`: the sha256 recomputed from the bytes equals the claim.
  - `B3`: the size equals the claim.
  - `B4`: the file starts with the PDF magic number.
- **Records:**
  - `C0`: the package citation equals the register citation.
  - `C1`: the package manifest equals the per-source manifest (sha256, bytes, URL, `retrieved_at`, identity status).
- **Upstream digest:**
  - `U1`: the producer's recorded India Code MD5 comparison. `false` counts as a **disagreement**. The declared MD5 value itself was never kept, so it is NOT_RECORDED.
  - For the S3 bucket, no ETag was recorded, so it is NOT_RECORDED.
- **Identity (claimed citation against the source record's own metadata; file names are never read):**
  - `I1`: the producer's own-text identity status.
  - `I2`: the record title equals the claimed title, after dropping the `, N of YYYY (Rep., ...)` tail on India Code repealed-Act records.
  - `I3`: "Act N of YYYY" in the citation equals the record's act_number and act_year.
  - `I4`: the record's act_year equals the year in the claimed title.
  - `I5`: the record is the CENTRAL record, which is the producer's own stated rule for the Act-search route.
  - `I6` and `I7`: for judgments, the neutral-citation year equals the claimed year, and the party tokens appear in the file's own text.
  - `I8`: for research-held files, research's log names the same golden id.
- **Compound source:**
  - `P1`: a citation that names more than one instrument (declared in the tool for GS-0046) is complete only when every instrument is held.

### Regeneration rules (`dispose`)

- The snapshot's hash is verified against the pin, which is the sidecar or `--expect-sha256`. A mismatch is refused (exit 2).
- Disagreements are re-derived from the frozen check results. The snapshot's own summary lists are not trusted.
- An unknown result, or a required check that is missing, counts as a disagreement.
- An OBTAINED row stays OBTAINED only if every check agrees. Otherwise it becomes `HELD_RECONCILIATION_DISAGREEMENT`, listing the specific reasons.
- No row is ever improved. A rank guard refuses any move toward admission. NOT_OBTAINED, OBTAINED_IDENTITY_UNVERIFIED (the producer-unverified hold, GS-0071), HELD_BY_RESEARCH and HELD_ELSEWHERE_PER_RESEARCH rows are passed through unchanged.
- The run is refused if the producer's rows do not equal the frozen coverage's MISSING set, or if an acquired item points to a golden id outside the 70.

## Result (real C3 records; stored blobs re-hashed; research blobs re-hashed)

| Disposition | Before | After |
| --- | ---: | ---: |
| OBTAINED | 22 | 2 |
| HELD_RECONCILIATION_DISAGREEMENT | 0 | 20 |
| OBTAINED_IDENTITY_UNVERIFIED | 1 | 1 |
| HELD_BY_RESEARCH | 9 | 9 |
| HELD_ELSEWHERE_PER_RESEARCH | 6 | 6 |
| NOT_OBTAINED | 32 | 32 |

Every blob check (B1 to B4) and every HTTP log check (H0 to H4) agreed for all 23 acquired files, the 3 route A candidates and the 9 research-held files. The disagreements are in upstream-digest and identity metadata only.

Changed dispositions (OBTAINED → HELD_RECONCILIATION_DISAGREEMENT):

| Golden id | Reasons |
| --- | --- |
| GS-0007 | U1 MD5 mismatch. I3: the citation says Act 37 of 1992, but the record says act_number 46, act_year 1950. I4: act_year 1950 against 1992. I5: the record state is null, not CENTRAL. |
| GS-0044 | U1 MD5 mismatch. I4: the record's act_year is 1994, but the claimed title year is 1993. |
| GS-0046 | U1 MD5 mismatch. P1: partial compound source. Only the Act was acquired; the exemption notification was not. |
| GS-0072 | I2: the record title is "The Indian Navy (Discipline) Act, 1934, ..." but the claim is "Navy (Discipline) Act 1934". No upstream digest was recorded. |
| GS-0008, 0013, 0020, 0037, 0039, 0040, 0041, 0042, 0043, 0045, 0047, 0048, 0049, 0050, 0051, 0060 | U1 MD5 mismatch only. |

- **Unchanged and still OBTAINED (candidate only):** GS-0209 and GS-0216 (S3 bucket judgments). Every recorded check agrees. The limitations are stated: no ETag, Last-Modified or Content-Length was recorded, and no upstream digest.
- **Existing holds kept:**
  - GS-0071 stays OBTAINED_IDENTITY_UNVERIFIED (I1: unverified scan).
  - GS-0046's partial compound source is held.
  - The route A candidates stay EXACT_URL_NOT_CONFIRMED (R1: none equals the held copy).
- **Unreferenced blobs in the acquisition store:** `1eeb226c…` and `44e60243…`. No record names them, and they are listed in the snapshot. Nothing was done with them.
- **Coverage drift:** GS-0150, GS-0151 and GS-0155 are not among the 70 MISSING rows in either run, so the dispositions do not depend on them. Their coverage status remains unchecked until the coverage run is repeated with the new metadata digest.

## Tests

`E:/Mimamsa-Data/venv/Scripts/python.exe -I -m pytest -q -p no:cacheprovider tests/test_legal_audit_v3_c3_reconcile.py` gives **19 passed**.

- **Codex adverse case reproduced:** `test_codex_adverse_upstream_md5_mismatch_with_verified_identity_is_held`.
  - The setup is the producer's record shape: `server_md5_matches=false` with `VERIFIED_FROM_OWN_TEXT`, which the producer disposed OBTAINED. The row is now held with reason U1.
  - On the base's committed records, 19 MD5-mismatch rows are disposed OBTAINED. All 19 are now held (`test_committed_snapshot_regenerates_committed_dispositions`).
- **Other negative tests:**
  - Record number or year disagrees with the claimed identity (the GS-0007 pattern).
  - Record is not the CENTRAL record.
  - Logged bytes differ from the claim.
  - Tampered blob.
  - Missing blob.
  - Partial compound source.
  - Tampered snapshot: refused.
  - A re-hashed snapshot with the failing check deleted is still held (required check absent).
  - The summary list is emptied: still held.
  - Pin mismatch: refused.
  - Disposition rows differ from the MISSING set: refused.
  - Existing holds are never admitted, even when their bytes exist and all checks agree.
  - CLI without a pin: exit 2.
  - File name changes do not change any check.
- **Positive tests:**
  - All checks agree: OBTAINED, with NOT_RECORDED limitations listed.
  - The committed snapshot re-generates the committed dispositions byte for byte.
  - The committed inputs match the snapshot's LF-normalised pins.
  - The coverage tool's metadata digest changes when a record changes.

Reproduce the snapshot (read-only on the blobs). The run is deterministic: two runs gave the same content hash.

```
python -I legal_knowledge/audit_work/V3-C3/RECONCILE/c3_reconcile.py freeze --blob-dir <SCRATCH>/v3-acq/raw \
  --research-raw <DATA>/v3-fable/acquisition/raw/indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com \
  --research-log <DATA>/v3-fable/acquisition/request_log.csv
python -I legal_knowledge/audit_work/V3-C3/RECONCILE/c3_reconcile.py dispose
```

## Deliberately not done, residual limits

- **Nothing was re-fetched.** So the 19 MD5 mismatches are not explained. It is possible the host stamps each download: two route A records with equal sizes but different hashes are consistent with that. This is not shown, and no hold is lifted on that basis. Resolving them needs the declared MD5 values and a re-fetch with validator headers recorded, which is an owner-approved network run.
- **GS-0044, GS-0072 and GS-0007 are held on metadata disagreements only.** Whether the bytes are the cited instrument is a reviewer question. No legal identity was inferred, from file names or otherwise.
- **GS-0209 and GS-0216 stay OBTAINED** although no upstream digest was recorded. Absence of a digest is reported as a limitation, not treated as a disagreement. Codex may prefer to hold these too; the rule is one line in `dispose`.
- **GS-0046 is the only declared compound source.** Other multi-part citations (for example GS-0052, GS-0056) are NOT_OBTAINED and unaffected.
- **The coverage register was not re-run.** That would be a 4,314-record metadata scan, which needs the coordinator's go-ahead (light resources; about a minute of I/O). Re-running it would record the new `metadata_dir_digest` and settle the GS-0150/0151/0155 drift.
- **Pre-existing failures on the base:** no tests existed for C3 at the base. The adverse behaviour (19 MD5-mismatch rows disposed OBTAINED) is present in the base's committed `ACQUISITION/DISPOSITION.json` and `MANIFEST.json`.
