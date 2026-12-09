# V3 integration items 4–7 and the recovered-original linkage: results (2026-12-09)

Owner directive 2026-12-08 (third): continue items 4–7 in parallel with the disclosure examination. Keep the
Debug-only swap-rollback finding open. Complete the recovered-original linkage. Coordinate with Codex and preserve
immutable review references.

Integration tip examined: `eb33cf5b10b182f45d416bd882dd459c75c228a4`. Each item was run by a delegated agent and
spot-checked or re-run by the coordinating session; the per-item notes say which. Evidence stays in `<SCRATCH>` and is
not committed (it holds run logs with local paths).

## Item 4: integrated S5–S9 verification: PASS (no unexplained difference)

**Build:** a full S0–S9 build of the corrected MKR-2 inputs from the eb33cf5b checkout.
- Development key; scratch copy of the HF cache.
- S1 made 0 network requests.
- Outcome BUILT, chain valid.

**Compared with `corrected-r3`:** the comparison script was first self-tested on r3 against the rebuild, and
reproduced exact equality.
- **Stage digests:** S0 is equal. S1–S9 digests differ, and every difference traces to one cause: the S1 code-input
  inventory (`b1_core` 77→80 `*.cs`, `b1_hybrid` 5→6). These are the integration's search and provision-index code.
  - At every later stage only the input and previous-stage digests change.
  - 0 output files differ at S2–S8.
  - `VERIFY.json` is byte-equal.
- **Signed bundle:** 22,419 files, 0 differing paths. Same `SHA256SUMS` sha256 (`9649484f…`).
- **Served results:** `REF_IMPORT.json` is byte-equal.
  - 5,458 documents, 1,068 served C16 copies, 40,349 candidates.
  - Refusal codes are unchanged: `C16_SUBJECT_NOT_SERVABLE` 1,315, `C16_RECEIPT_UNVERIFIABLE` 1,
    `C16_IMAGE_OCR_DERIVATIVE_MISSING` 60.
  - Site `c16/verdicts.json` is equal for 2,383 copies and 4,390 legacy records.

**Gap found (open, for the owner):** the `b1_core` code-input digest covers `*.cs` only. The embedded resource
`Search/Data/military_glossary.v1.json` and `Mimamsa.Core.csproj` are not S1 inputs. A glossary-only change would
neither trigger a rebuild nor show in the digests. It changed nothing here.

## Swap-rollback finding: OPEN (not classified as harmless)

The test fails in Debug only. Findings:
- **Pre-existing.** It fails in Debug and passes in Release at both 4e3cfc03 and eb33cf5b. The host, activation and
  test files are unchanged between the two.
- **Deterministic.** The original test failed 4 out of 4 runs in Debug.
- **Moving the slot reads changes the result.** Moving only the test's `Host.Current!.Id` reads into a NoInlining
  helper makes Debug pass 4 out of 4. The sibling test, which already uses such helpers, passes.
- **Host state at the failure** (probe): resident [G1], prepared null, loads 2, releases 2. G2 had been released.
- **Heap dump.** Exactly two slots are live: current G1, and the released G2 (leases 0). G2 is referenced from a stack
  slot in the test method's own frame that is not a named local. This is consistent with a Debug-JIT temporary.
  `gcroot` did not walk stack roots in this dump, so it proves nothing either way.
- **Product review.** No product-side root was found: closures pass keys, not slots; there are no static slot
  collections; per-request references are cleared in `finally`.

**Confidence:**
- High that the test failure comes from the test frame.
- Only medium that production has no retention: the test rig does not use `AppServices` or `ActivationBoundary`
  slots, and a Release pass does not prove production is leak-free.

**Proposed follow-ups (not done):**
1. Route the test's slot read through a NoInlining helper, as the sibling test does.
2. Add a web-process swap test using real `AppServices` slots, so production references are exercised.

## Item 5: isolated V3 research installation: PASS, one search finding

**Installation:** eb33cf5b Release build with the corrected-r3 bundle, installed by the C16 site script under
`<SCRATCH>`.
- Full-corpus streaming import; activated, nothing refused.
- 5,458 derived texts, 40,349 candidates.
- Separate databases, loopback port only; the server is stopped.

**HTTP probes:** 32 of 32 passed (coordinator checked). They cover health, session-required (401), Admin and User
login and role, provision searches, refusal and access cases.

**Finding (for the owner and the search work):** the query `Army Rules 1954 rule 22` does not return
`rules-army-rules-1954#r22`, while `rule 22 of the Army Rules` does. This is a ProvisionIndex query-form gap. It does
not affect integrity.

## Item 6: application-level safeguard verification: PASS (with limits)

**Results** (coordinator re-read the logs):
- Safeguard test runs: 70 of 70 and 29 of 29 passed.
- Mutation runs of the narrowed DenseIndex check (the owner's "Narrow the check"): the unmutated run passes 2 of 2,
  and each mutation is caught by its own test.
- Static and runtime scans found no outbound network endpoint.

**Limits:**
- The activation-on HTTP journeys were not run, because they need an admin DB connection.
- A withdraw/reinstate probe left audit rows in the isolated research database. These are expected audit records.

## Item 7: research knowledge store and MIML application integration: scaffolding PASS (design, OFF by default)

Branch `claude/v3-app-integration-prep`, commit `ceaf56f6`, parent eb33cf5b. Six files are added:
- the design document `docs/architecture/V3_APP_INTEGRATION_RESEARCH_STORE_AND_MIML.md`;
- `Mimamsa.Core/Research/ResearchEvidenceStates.cs`;
- `Mimamsa.Core/Research/MimlLocators.cs`;
- `V3ResearchIntegrationTests.cs`;
- the access-matrix fixture;
- `tests/test_miml_app_access_parity.py`.

Nothing in the web host references the new namespace.

**Coordinator re-run:**
- .NET V3 test classes: 23 of 23 passed (Release).
- MIML Python tests: 46 passed, 1 failed. The failure is the repository-wide `test_no_manual_shingle_in_tracked_files`
  guard: the pre-existing 941-match residue referred to C4. ceaf56f6 adds **no** 12-word match (the same 93 files as
  eb33cf5b).
- Strict 40-word gate over the whole revision: failing 0. None of the new files appear.

**Open items:** O1–O10 are in the design document. Among them, O6: CI does not yet run the `test_miml_*` tests.

## Recovered-original linkage: DONE (independently verified)

Branch `claude/v3-streamA-copy-links`: 82ab8465, 321810e0, 684ca4cb.
- **New record kind:** `schema/copy_link.schema.json`. The truncated original is linked, never merged, to a verified
  complete copy already in the corpus.
- **Links:** 9 (7 → `ce55eaab…`, 2 → `e1eafb46…`).

**HF write:** commit `fc51640c9abbd1b6adc44c43015f2030ffcf4b91` on `stream-a-mkr2`, parent `78d21136`.
- Coordinator re-downloaded both files at the pinned commit and compared them with the git-held manifest:
  - `v3a_2026-12-08_copy_links.jsonl`: sha256 `5310d62c…`, 131,189 bytes, OK;
  - `v3a_2026-12-08_README.md`: sha256 `e6a78669…`, 1,979 bytes, OK.
- Tree compared with the parent: +2 paths, 0 removed. HF `main` is still `f8a46dfa`.
- The git copy of the links file is byte-identical to the uploaded one.
- The shared README was not modified.

**Tests:** 13 copy-link tests pass. `test_schemas::test_format_checks_are_active` fails identically on the base: the
venv lacks the format-checker extras. That is an environment gap, not a regression.

## Immutable references for Codex

| What | Ref |
|---|---|
| Exec branch (pushed with approval) | `03658563`, `37b0a629`, `14a728fc` |
| Exec branch, not pushed | `dfe9fae8` (D-3 IR-1/IR-2), `18792753` (MIML re-examination), this record |
| Integration tip | `eb33cf5b` |
| D-3 successor (not pushed; awaits owner Q1–Q4) | tool `169d43a7`, branch tip `019c769c`; generation `CG-20261208-streama-c14-ef6a2cc9` |
| Item 7 (not pushed) | `ceaf56f6` |
| Copy links (not pushed) | `684ca4cb`; HF `fc51640c` on `stream-a-mkr2` |
| MKR-2 corrected reference | final stage manifest `65bcd1c9…1fb19`, bundle SUMS `9649484f…` |

Every push needs fresh owner approval. No merge into `main`, no production activation, no legal authority promotion.
