# V3 integration record (local candidate, 2026-12-08)

Executes steps 3 to 5 of `V3_INTEGRATION_PLAN_2026-12-08.md`. Everything here is local:
- nothing was pushed;
- nothing touches `main` or PR #101;
- no HF write, network acquisition or production activation took place.

Paths: `<REPO>` is the repository worktree, `<DATA>` the data root, `<SCRATCH>` the scratch folder on C:.

## Outcome

**All five branches are merged** (update, same day; section 7). The S1 merge (`de2de5b8`) went in after the owner decided the safeguard-test conflict: "Narrow the check". The five-merge tip is the commit that adds this update; `de2de5b8` is the last merge.

First run, kept as history: the sequence stopped at merge 5. S1's merge resolved and built, but it failed one .NET gate, a real conflict between S1 and the Stream A C16 S3-B safeguard tests (section 3). The resolved merge was held on `claude/v3-integration-s1-candidate` (`644b9c93`).

## 1. Branch tips verified before merging

| Branch | Expected | Local tip |
|---|---|---|
| `claude/v3-streamA-exec` (base) | `4e3cfc03` | `4e3cfc03cf8fd9b2…` equal |
| `claude/v3-c2-evidence-state-128f01` | `f3e61bbe` | equal |
| `claude/v3-c3-golden-coverage-cd1bb5` | `f2680210` | equal |
| `claude/v3-c4-miml-store-1bf3aa` | `065a5b93` | equal |
| `claude/v3-c1-army-rules-2de9e7` | `0f492fd0` | equal |
| `claude/v3-s1-retrieval-7beecd` | `611ddfc1` | equal |

## 2. Merges (`--no-ff`, in plan order)

| # | Branch | Merge commit | Conflicts |
|---|---|---|---|
| 1 | C2 | `252e1386` | none |
| 2 | C3 | `d530c685` | none |
| 3 | C4 | `0cc87a63` | none |
| 4 | C1 | `aaa05fa1` | `.gitattributes` (resolved) |
| 5 | S1 | `de2de5b8` (merges candidate `4924f703` = resolution `644b9c93` + owner-approved check narrowing) | 3 .NET files (resolved); first gate run failed, passes after narrowing (section 7) |

### C1: `.gitattributes`

Both sides appended rules after the shared `config/restricted_material.json -text` line:
- **exec:** `app/kbuild/specs/*.fetch.json` and `*.sample.json -text`, because the kbuild fetch-plan hashes are pinned;
- **C1:** `legal_knowledge/audit_work/V3-C1/records/**` and `RULE_RECORDS_MANIFEST.csv -text`, because the C1 manifest pins the record hashes.

**Resolution.** Both blocks kept, exec block first. The patterns are disjoint.

**Check.** `git check-attr -a` was run before the merge over every tracked path of the exec tip (370 attribute lines) and of the C1 tip (326), and after the merge over every tracked path (587):
- every earlier line is present and unchanged;
- no line exists that neither side had, so no path gained, lost or changed an attribute.

The resolved file stays LF. The 217 C1 record and manifest files in the working tree hash (`git hash-object --no-filters`) to their blobs.

### S1: resolution on the candidate branch (four hunks)

1. **`Mimamsa.Core.csproj`.**
   - Exec added an ItemGroup: `InternalsVisibleTo` for Mimamsa.Tests and C16Calibration.
   - S1 added an ItemGroup: `EmbeddedResource` for `military_glossary.v1.json`.
   - Resolution: both kept, as two ItemGroups.
2. **`E5Embedder.cs`, constructor.**
   - Exec (C16 S3-E and C16-RR-04) has an init-settable `Pooling` set by object initializer, a `sentencePieceModel` parameter, tokenizer and external-data hashing, and loads from the hashed bytes.
   - S1 (V3 H1) has a get-only `Pooling` taken from a validated `pooling` constructor argument (`mean` or `cls`), plus the same SentencePiece root fallback.
   - Resolution: the exec body is kept whole, since it already covers S1's fallback. S1's `string pooling = "mean"` is added as the last parameter, validated as on S1 and assigned to `Pooling`. `Pooling` stays init-settable.
   - Effect: callers from both branches (`{ Pooling = … }` and `pooling: …`) compile and behave as before.
3. **`E5Embedder.cs`, pooling line.** The code is identical on both sides; exec's comment is kept.
4. **`Program.cs`.**
   - Exec added `HybridOpts()` and `HiddenVia(appBox)` (C16 Stage 3 in-process swap).
   - S1 inserted its provision-index and provision-hybrid block before `var search`, and the S2/S3/S7/Q14 options in the SearchService initializer.
   - Resolution: exec's code is kept. S1's block is kept, with its index and glossary construction moved into `ProvisionsFor(ix)` and `GlossaryFor(p)`. The configuration keys and defaults are unchanged.
   - Follow-ups outside the conflict hunk, needed to keep both behaviours:
     - `LoadSlot` (generation swap) gets the same S1 options, so a swapped-in generation does not silently drop them. Exec's own integration fixed the same kind of drift for `Admission`/`AdmitK`.
     - `ProvisionHybrid:Enabled` together with `Activation:Enabled` refuses to start (`SITE_EMBEDDING_REFUSED`). H1 embeds provision text on site, which owner safeguard SG (C16 S3-B) forbids under activation. With activation off, behaviour is unchanged.
     - The S1 start-up references (`provisionIndex`, `provisionSemantic`) are nulled with the other start-up references under activation.

## 3. The S1 gate failure (why S1 is not merged)

**Failing test.** `C16S3bServingTests.AConfigurationThatWouldEmbedPassagesUnderActivationIsRefusedAtStartUp` asserts that `Program.cs` contains exactly one `DenseIndex.Build(`, meaning a single on-site embedding path, used only in default mode. The S3 acceptance journey records the same check as `program_one_densebuild_default_path_only`.

**Cause.** S1's `Mimamsa.Hybrid.ProvisionDenseIndex.Build(` is a second on-site embedding path in `Program.cs`, so the count is 2.

**This is a real conflict.** S1 adds a new site-embedding path; the exec branch's safeguard test allows exactly one. Two ways to clear it were considered and not taken:
- relaxing the test or the acceptance check;
- renaming or moving S1's call so the text check no longer sees it.

Both need an owner or reviewer decision. The refusal under activation that the candidate adds keeps the safeguard's intent, but it does not satisfy the literal check.

**Every other test gives the same result as the baseline** (section 4).

## 4. Gates and results

Python: `<DATA>\venv\Scripts\python.exe -I -m pytest -q -p no:cacheprovider …`

| After | Command / suite | Result |
|---|---|---|
| C2 | `tests/test_legal_audit_v3_c2.py` (loads `V3-C2/tests` by path) | 99 passed, 30 skipped (held corpus or private units not present) |
| C3 | no test suite on the branch; AST parse of 7 `.py` files, JSON parse of 10 `.json` files and 222 `.jsonl` lines | all parse |
| C4 | `tests/test_miml_disclosure_check.py tests/test_miml_leak_guard.py tests/test_miml_store.py` | 42 passed, 1 skipped (`MIMAMSA_MIML_STORE` not set for the fingerprint scan) |
| C1 | `tests/test_v3_c1_army_rule_records.py` | 33 passed, 1 skipped (held text not on host) |
| C1 | C1 records validated against `schema/section.schema.json` with `pipeline.schemas.errors("section", r)` | 216 records, 0 invalid |
| C1 | schema-adjacent `tests/test_schemas.py tests/test_legal_audit_section_evidence.py tests/test_legal_audit_versioned_edges.py` | 39 passed, 3 failed; the same 3 fail on the exec tip `4e3cfc03` (see note) |
| C1 | `tests/test_pipeline.py`, `tests/test_indiacode.py` | not collectable: `pdfplumber` and `bs4` are not in the venv (environment; not installed) |
| S1 cand. | `app/kbuild/tests` | 192 passed |
| S1 cand. | `app/importer/tests` | 335 passed |
| S1 cand. | fixture site: `app/b1/build/build_fixture_site.py --out <SCRATCH>\fixture-site` | r1 and r2 activated, nothing refused |
| S1 cand. | `dotnet build app/b1/Mimamsa.B1.slnx -c Debug -m:2 --artifacts-path <SCRATCH>\root\artifacts-s1`, plus `bench/RetrievalEval` and `bench/HybridBench` | 0 errors |
| S1 cand. | `dotnet test … --no-build --filter "FullyQualifiedName!~HttpTests"` | 626 total, 543 passed, 83 failed |
| base (C1 tip) | the same build and test (`artifacts-base`) | 618 total, 536 passed, 82 failed |
| both | strict C4 disclosure check (`miml_disclosure_check.py check --require-index`, no `--allow-region`), private index present | integration tip: 310 changed files scanned, failing 0. S1 candidate: 349 scanned, failing 0. Classes SENTENCE 31 and SHORT 17, below the fail threshold |

Notes:
- **Schema-adjacent baseline failures.** These 3 failures exist before any merge:
  - `test_format_checks_are_active`: the format-checker dependency is missing;
  - `VersionedEdgesTail` (2 tests): the inputs are stale, and Windows path separators make the regenerated CSV differ.
- **.NET failure comparison.** The failure sets differ by exactly one test: the S1 candidate adds `C16S3bServingTests.AConfigurationThatWouldEmbedPassagesUnderActivationIsRefusedAtStartUp`. S1's 8 new tests all pass.
- **The 82 baseline failures do not come from the merges:**
  - 57 need `MIMAMSA_TEST_DB` (a Postgres DSN), which was not provided.
  - 25 are harness-layout failures caused by building outside the repository. Examples: `ActivationCrashTests` cannot find `Mimamsa.Activation.TestHost` under the artifacts layout, and `RegisterStartupTests` reports "app/b1/src/Mimamsa.Web not found". The others are `SqliteHandleReleaseTests`, one `C16S3dSwapTests` and two `C16RrActivationTests`.
- **Build output stayed on C:.** The tests find the repository by walking up from their binaries. So the output went under `<SCRATCH>\root`, whose top-level folders are directory junctions to the worktree's top-level folders. Nothing was built on E:.

## 5. Not run, and why

- **S1-dependent gates on a five-merge integration tip (first run).** The first run stopped at S1. Superseded: section 7 reruns them on the narrowed candidate, whose tree equals the five-merge tip apart from this record.
- **Plan step 5, the corrected-build S5–S9 rerun with `--from-stage`.** Not in this brief's scope, and blocked by S1.
- **.NET tests that need a database** (HttpTests, plus 57 others that need `MIMAMSA_TEST_DB`). No disposable DB was provided, and `mimamsa_b1*` databases must not be touched.
- **The 25 .NET tests that depend on the in-repository build layout.** They need a build inside `<REPO>` on E:, which is below its disk floor.
- **C3's `golden_coverage.py` reproduction.** It needs the corpus metadata directory. C3 has no unit tests.
- **The kbuild, importer and contract suites after each individual merge**, as plan step 4 lists them. Merges 1 to 4 touch no `app/` code; kbuild and importer ran once, on the S1 candidate tree.
- **Python suites needing `pdfplumber` or `bs4`.** These packages are not installed, and no package was installed.

## 6. Constraints honoured

- No legal authority promotion, and AUTH-LEDGER is untouched.
- No acceptance oracle, golden set, legal content or evidence record was edited.
- No push, no HF write, no network acquisition.
- C3's acquisition package remains a proposal.

## 7. Update: owner decision on the S1 safeguard conflict, and the fifth merge

**Decision.** The owner was offered two options: "narrow the check" (match the exact passage-index call, and add a second check that the provision embedding runs only with activation off), or "hold S1". The decision, relayed by the coordinating session, verbatim: "Narrow the check".

**Change** (commit `4924f703`, on top of the resolution `644b9c93`):
- **Narrowed passage-index check, in both places:**
  - `C16S3bServingTests.AConfigurationThatWouldEmbedPassagesUnderActivationIsRefusedAtStartUp`;
  - `S3AcceptanceJourney`, key `program_one_densebuild_default_path_only` (key name kept).

  Both now count `(?<![A-Za-z0-9_])DenseIndex\.Build\(`. The count must still be exactly 1, and it still means that only the default-mode (activation off) path builds and embeds passages. Nothing else in either check changed.
- **New provision check:**
  - Source: `ProvisionDenseIndex.Build(` occurs exactly once in `Program.cs`, and the start-up guard is called. This is in the new unit test and in the new journey key `program_one_provision_densebuild_activation_off_only`.
  - Behaviour: the "provision hybrid + activation" refusal is factored into `VerifiedVectors.RefuseProvisionSiteEmbedding(activationEnabled, provisionHybridEnabled)`, with the same config keys and the `SITE_EMBEDDING_REFUSED` message. `Program.cs` calls it.
  - New test `C16S3bServingTests.AProvisionHybridThatWouldEmbedProvisionsUnderActivationIsRefusedAtStartUp`: it throws with activation on and provision hybrid on; it does not throw with activation off or provision hybrid off; and the guard comes before the single provision embedding call.
- **`app/b1/evidence/c16_s3_integration/INTEGRATION_REPORT.md`:** only the "No passage embedding on the site under activation" row was updated.
- **Not edited:** the recorded journey evidence JSON files from earlier runs.

**Merge.** `de2de5b8` merges `claude/v3-integration-s1-candidate` (`4924f703`) with `--no-ff`. It is clean: apart from this record, its tree equals the candidate's tree.

**Gates** (same environment as section 4):

| Gate | Result |
|---|---|
| `dotnet build app/b1/Mimamsa.B1.slnx` (artifacts under `<SCRATCH>\root\artifacts-s1n`) | 0 errors |
| .NET tests, `FullyQualifiedName!~HttpTests` | 627 total, 545 passed, 82 failed. The failure set is identical to the base's 82 (57 `MIMAMSA_TEST_DB`, 25 out-of-repo build layout); nothing new fails. Both refusal tests pass |
| `app/kbuild/tests` | 192 passed |
| `app/importer/tests` | 335 passed |
| Strict C4 disclosure check on the five-merge tip (`check --require-index --paths`, the 354 files changed since `4e3cfc03`; no `--allow-region`) | failing 0 (SENTENCE 31, SHORT 17) |

**Still not run:** the database-backed tests, the in-repository-layout tests and plan step 5's S5–S9 rerun, for the reasons in section 5.
