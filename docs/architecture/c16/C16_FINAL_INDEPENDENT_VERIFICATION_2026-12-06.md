# Cycle 16 final independent verification and corpus handover closure

Date: 2026-12-06 (Asia/Calcutta)  
Scope: lexical development baseline only  
Corrected head: `88dfcc5d53c0a6d362fd71461b31f247dd3d9e75`  
PR: #101 (draft, unmerged)  
Conclusion: **ACCEPT WITH SPECIFIED CONDITIONS**

This report distinguishes fresh independent execution from inspection of committed evidence. It does not authorise a merge, production activation, gate closure, legal promotion, protected-holdout access, corpus rebuild, external upload, or semantic serving.

## 1. Environment and isolation

- Windows x64; PowerShell 7; .NET SDK `10.0.402`, runtime `10.0.15`.
- Python `3.13.14`; pinned repository requirements installed into an isolated worktree virtual environment.
- PostgreSQL 18 private development cluster at `127.0.0.1:55499`; disposable test databases and roles only.
- Detached worktrees:
  - reviewed baseline: `e7c9a7ab5261184f3b02558936a457075f569d2b`;
  - review-approved seam plus committed reproductions: `a337ba9f` (`1151a829` seams, then reproduction tests);
  - corrected: `88dfcc5d53c0a6d362fd71461b31f247dd3d9e75`;
  - Stream A P0 evidence: `a3217e54`.
- Full-scale scratch was placed at `C:\Mimamsa-Verification\c16-final-ops-20261206`; preserved MKR-1 inputs on E: were read-only. E: remained above the established 10 GiB floor.

Ancestry checks confirmed both `e7c9a7ab` and `1151a829` are ancestors of `88dfcc5d`.

## 2. Baseline versus corrected execution

### Baseline reproduction

Command (at `a337ba9f`):

```powershell
dotnet test app/b1/tests/Mimamsa.Tests/Mimamsa.Tests.csproj -c Release --filter "FullyQualifiedName~R3_01|FullyQualifiedName~R3_02|FullyQualifiedName~R3_03|FullyQualifiedName~R3_06" --logger "console;verbosity=minimal"
```

Result: 6 executed, 1 passed, 5 failed, 0 skipped. The failures reproduced the reviewed defects:

| Finding | Baseline result |
| --- | --- |
| R3-01 heartbeat failure fencing | FAIL: BEGIN-side state was written while the beat failure had not yet latched |
| R3-02 recovery/site-operation locking | FAIL: pointer changed from expected `R3` to `R4` while the site lock was held |
| R3-03 disconnect cleanup | FAIL: preparation survived the requesting connection disconnect |
| R3-03 same-epoch supersession | FAIL: delayed older PREPARE overwrote/defeated the newer preparation |
| R3-03 older-session cleanup | PASS already on the reproduction baseline |
| R3-06 poisoned-writer diagnostic | FAIL: `KEEPALIVE_STUCK` instead of `WRITER_POISONED` |

R3-04 and R3-05 were corrected in the commits that introduced their regressions; their corrected behavior is independently executed below. Their earlier failure evidence was inspected in the committed R3 logs, not independently rerun by rewriting or transplanting test oracles.

### Corrected focused execution

Corrected activation/control cases at `88dfcc5d`:

- R3-01, R3-02, R3-03 x3, R3-06;
- IR101-01a;
- IR101-02a, IR101-02d, IR101-02e.

Result: **10/10 passed, 0 skipped**. These prove heartbeat failure fencing, recovery locking, PREPARE generation/session binding through real pipes, poisoned-writer exit 4 and recovery, bounded first beat, and retained external lock behavior.

The corrected R3-04 and applicable RR-04 fixture-backed cases used a newly generated synthetic site from `app/b1/build/build_fixture_site.py`. Result: **14/14 passed, 0 skipped**, including exact signed-manifest read-to-use binding and external-data refusal.

The signed media and snapshot suites were run with the repository's KBuild helpers:

```powershell
python -m pytest app/importer/tests/test_snapshot_binding.py app/kbuild/tests/test_snapshot_binding_delta.py app/kbuild/tests/test_r3_05_importer_lock.py -q -ra
```

Result: **24/24 passed**: the 21 signed-media/snapshot mutation and static-control cases plus all 3 R3-05 platform/initialisation-locking cases. No skips or vacuous passes were reported.

Database-backed corrected run:

```powershell
app/b1/bench/local/c16_ir_dbtests.ps1 -Filter 'FullyQualifiedName~GraphStoreTests|FullyQualifiedName~C16LockSessionTests' -Site '<absolute isolated fixture parent>' -Configuration Release
```

Result: **7/7 passed, 0 skipped**. This covers graph publication, statistics refresh, post-commit refresh failure and identical-publication retry, interrupted publication, eligibility, and staged-evidence revalidation on a connection separate from the advisory-lock session.

## 3. Full-corpus lifecycle

### Existing committed evidence inspection

`app/b1/evidence/c16_ir/R3_OPS_JOURNEY_fe544c04.json` was parsed independently. It contains 376 named checks, all successful, and no false checks. This is inspection of development evidence, not a fresh run.

### Fresh independent execution

Command at `88dfcc5d`:

```powershell
app/b1/bench/local/c16_mkr1_ops.ps1 `
  -Work 'C:\Mimamsa-Verification\c16-final-ops-20261206' `
  -Evidence 'C:\Mimamsa-Verification\c16-final-ops-20261206.json'
```

Inputs were the preserved development artefacts named by the script:

- devbase `B-20261205-mkr1-devbase-f8a46dfa` (3,712);
- devdelta `B-20261205-mkr1-devdelta-f8a46dfa` (DELTA, 4,302 served);
- preserved development signing key;
- isolated PostgreSQL 18 databases and isolated `siteA`/`siteB` resources.

Fresh result: **376/376 checks successful, journey exit 0**. Evidence file SHA-256: `3dd5fa658feb4c0a7fd2ee0b928962735b579ab545bd73b687e57ee196f559de` (214,937 bytes). The journey exercised switch, DELTA, backup, restore, rollback, retention, refusal, withdrawal and surface checks. It remains development-only and is not target-host commissioning or production activation.

## 4. Execution accounting and limitations

No selected test was silently skipped. Setup failures were corrected and rerun:

- Python 3.11 could not satisfy the repository's `networkx==3.7` requirement; Python 3.13 was used.
- Sandbox networking initially blocked dependency/NuGet restore; the pinned requirements and projects were restored with approved network access.
- The first KBuild test attempt used the verification helper instead of `KBuildAccel`, producing `BadImageFormatException`; the repository's correct helper was built and the full suite rerun successfully.
- An initial relative fixture-site path caused explicit `MIMAMSA_TEST_SITE`/`NO_ACTIVE_GENERATION` failures; the absolute generated site path was used and all affected tests rerun successfully.
- The private PostgreSQL cluster was initially stopped; it was started on its documented isolated port before DB execution.

Not executed independently:

- the entire 646-test C# suite;
- the complete 302-test importer/parity suites and 138-test kbuild suite;
- Linux OFD-lock behavior on a real Linux kernel/filesystem;
- target-host restricted-role commissioning;
- protected holdout, semantic web two-model/in-flight/rollback/restart evidence, and arbitrary ONNX external-data graph parsing.

These are either outside the final directive's focused scope, platform unavailable, or expressly fenced from lexical acceptance. The focused cases, 21 mutation cases, DB regressions, and full 376-check lifecycle were actually executed.

## 5. SA-F1 reconciliation: 54 omitted preserved binaries

The omission was an inventory-scope defect, not loss of custody: the 8,422-row consolidated handover union explicitly combined MKR-1, C14, C13 and the local collection, but did not enumerate the separate preservation namespaces. Stream A's pinned-tree comparison therefore found 54 binaries outside that union:

- `c5_working_store`: 48 preserved PDFs, of which one is already represented in the handover union and **47 are omitted unique binaries**. C12 records owner-approved private-HF preservation at commit `5524c3d99b6a069249012fecea75093b875a22c7`, byte-verification, provenance sidecars and package sums. The register classifies 5 as exact-anchor admission candidates, 42 as preserved candidates pending identity/relevance/copy-rendition review, and 1 as the already represented duplicate. The set includes the primary Army Rules Gazette, amendment S.R.O.s, Army Act amendment Acts including Act 37/1992, judgments, and other preserved material. Access-marking evidence is retained; the Entitlement Rules 2023 item remains held pending review.
- `c12_acquired_not_ingested`: **7 omitted Supreme Court PDFs**, preserved after earlier keyword-based deletion and flagged by later C11 T1 signals. They remain relevance-review observations; one requires OCR. None is automatically admitted.

Recommended disposition:

1. Add all 55 physical preservation observations to the definitive observation/binary register, linking the one already-represented C5 binary rather than double-counting it; the corpus population increases by 54 unique binaries.
2. Preserve every existing restriction and provenance statement.
3. Treat the C5 statutory subset as high-priority admission candidates for the Army Rules/amendment-chain gap, but only after H-G1 identity/copy reconciliation and H-G2 access/admission review. No automatic MKR-2 scope change is authorised here.
4. Keep the remaining C5 items pending identity/relevance/rendition linking; keep ER-2023 held.
5. Keep all seven C12 items in relevance review; do not infer relevance from filenames or prior T1 signals and do not restart OCR in this closure task.

## 6. SA-F2 reconciliation: 301 local disposition differences

The two registers contain the same 1,965 identities. The later 28 November `LEGAL_IDENTITY_ASSESSMENT` was derived from the interim access screen (1,965/1,965 agreement), not the final r2 screen. Interim incompleteness conservatively changed 300 dispositions to `IDENTITY_UNRESOLVED`; one genuinely access-marked item became `ACCESS_RESTRICTED`. The final v2/r2 screens are byte-identical and agree with the 28 November access field on only 1,666 identities.

The 301 differences reconcile as follows:

| Earlier → later | Final r2 result | Count | Recommendation |
| --- | --- | ---: | --- |
| NEW → ACCESS_RESTRICTED | held, access marking | 1 | Keep held; withhold all derivatives |
| NEW → IDENTITY_UNRESOLVED | held unreadable/processing error | 71 | Keep held |
| NON_RELEVANT → IDENTITY_UNRESOLVED | held unreadable/processing error | 7 | Keep held |
| NEW → IDENTITY_UNRESOLVED | screened no marking | 87 | Candidate to restore the 27 Nov disposition after recorded review |
| NON_RELEVANT → IDENTITY_UNRESOLVED | screened no marking | 123 | Candidate to restore the 27 Nov disposition after recorded review |
| RELEVANCE_UNRESOLVED → IDENTITY_UNRESOLVED | screened no marking | 12 | Candidate to restore the 27 Nov disposition after recorded review |

Thus Claude's **222 restoration candidates** conclusion is supported: 87 + 123 + 12 = 222. It does not support automatic restoration or admission. The 79 held records remain held.

Authoritative-register recommendation:

- Use `LEGAL_IDENTITY_ASSESSMENT` for identity/provenance and its conservative baseline;
- overlay access status from the final byte-identical `access-screening-r2`/v2 register, which supersedes the interim access field;
- retain `LOCAL_INVENTORY` as the earlier disposition provenance and restoration source only for the 222 individually reviewed, r2-cleared candidates;
- materialise a new deterministic reconciliation register with both source pins, reason codes and reviewer decisions. Until that register is reviewed, the 28 November dispositions remain provisionally binding.

This combination preserves every access restriction while correcting the temporal mistake of treating interim access incompleteness as permanent identity uncertainty.

## 7. Acceptance recommendation and conditions

**ACCEPT WITH SPECIFIED CONDITIONS** — accept `88dfcc5d53c0a6d362fd71461b31f247dd3d9e75` as the Cycle 16 lexical development baseline, subject to all of the following continuing conditions:

1. Draft/unmerged status remains; no merge without explicit owner authorisation.
2. All FG/OG gates, production trust, legal promotion, AUTH-LEDGER state and HF upload restrictions remain unchanged.
3. Lexical scope only. Semantic serving remains disabled; IR97-01(c), OG-6, arbitrary external-data graphs and real two-model web evidence remain open.
4. Supported locking scope remains Windows and Linux with OFD locks; unsupported platforms fail closed.
5. Keep-alive recovery remains supervised-process recovery; no claim of a globally bounded command or zero late heartbeat under arbitrary I/O stall.
6. Graph publishing retains its owner-role requirement and statistics-sampling limitation.
7. SA-F1 observations must be added to the next definitive inventory without automatic admission.
8. SA-F2 must use the combined register rule above; the 222 restorations require item-level recorded review, and all 79 holds remain held.

No reproducible material defect was found in the corrected lexical scope, so no additional comprehensive review is initiated.
