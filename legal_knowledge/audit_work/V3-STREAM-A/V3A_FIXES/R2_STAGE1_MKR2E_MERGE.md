# R2: Stage 1 candidate `mkr2e`. Merge of the correction branches, and G4 reconcile inputs (2026-12-10)

**Owner approval (2026-12-10, relayed by the coordinator).** Merge the R2 correction branches into one new Stage 1
candidate, then close G4.

**Branch.** `claude/v3-stage1-mkr2e`, based on `cec3d57c` (`claude/v3-stage1-mkr2d`). Not pushed.

## A. Merges, in the order given

| # | Merged commit | Branch | Merge commit | Conflicts |
| --- | --- | --- | --- | --- |
| 1 | `def19061` | `claude/v3-r2-held-damaged-pdfs`: held register, spec mkr2e, preflight SPEC | `622b83fc` | none |
| 2 | `16a16764` | `claude/v3-r2-gate-integration`: MIML binding, S2 reconcile, S4 pre-check, G5; includes C4 `c9ec86d0` | `99dfd489` | `app/kbuild/mimamsa_kbuild/stages.py` (2 hunks) |
| 3 | `422c2feb` | `claude/v3-r2-p4-gate-pdf-scan`: `miml-release-gate-2`, PDF text-layer scanning | `ed2b8f54` | none |
| 4 | `37979356` | `claude/v3-r2-b3-miml-index`: P3 summaries, candidate r3, G4 reconcile reads, rebuilt indexes, `config/miml/index_pins.json` | `5f1f6834` | none |

**Conflict resolution (merge 2).** Both sides were kept; nothing was dropped.
- Imports: `held_copies` and `miml_integration` are both imported.
- `SPEC_REPORT.json` keeps `miml_binding` and `held_copies_sha256`.
- `s0_fresh` is kept.
- The S0 check that the held register matches its pin (`context_issues`) is unchanged.
- The S2 held-copies pin check and the S2 reconcile both run: the reconcile first, then the inputs.

**Interface follow-up after merge 4 (commit `c33197a7`, separate so it can be reviewed or dropped on its own).**
C4's G4 reconcile (`6da80fa6`) adds `counts.decided_without_text` and a matching `{reason: [doc_id]}` list.
- **The problem.** The kbuild consumer refuses a PASS that carries any non-zero count it does not know. So every real
  build with an ineligible document would have refused. The suite showed this:
  `test_d_provenance_class_change_refuses` failed on the merged tree.
- **The change.** The count is now informational only under two conditions, otherwise the build refuses with
  `RECONCILE_COUNTS_INVALID`:
  - its lists match its count;
  - every id in them is also listed as ineligible, unresolved or restricted.

  So it can never stand in for an eligible document.
- **New test.** `test_decided_without_text_must_be_listed_in_a_non_eligible_bucket` (2 cases).
- **Reviewer's call.** This is a behaviour judgement on the consumer, not a textual conflict; it is recorded here for
  review.

**Pins after the merges.** Every spec pin matched the merged files, so no pin was changed by part A:

| Pin | File | sha256 |
| --- | --- | --- |
| `mimamsa_kbuild.fetch_plan` | `mkr2d-0be2b74d.fetch.json` | `e4f768c7…` |
| `mimamsa_kbuild.held_copies` | `app/kbuild/config/held_copies.json` | `fcf582af…` |
| `mimamsa_kbuild.page_rederive` | `app/kbuild/config/page_rederive.json` | `b596db98…` |
| `restricted_register_sha256` | `config/restricted_material.json` | `fc7ea07e…` |

- The gate version (`miml-release-gate-2`) and the index pins (`config/miml/index_pins.json`) are not spec pins. They
  are read at S0 (binding) and at S4 and S8 (gate).
- The S0 binding now also covers C4's changed `config/sources.yaml`, an eligibility register.

**Part A test runs** (`<DATA>/venv/Scripts/python.exe -B -m pytest -p no:cacheprovider`, on `c33197a7`):

| Suite | Result |
| --- | --- |
| `app/kbuild/tests` | 468 passed, 1 skipped |
| `tests/test_miml_release_gate.py`, `test_miml_release_gate_pdf.py`, `test_miml_disclosure_check.py`, `test_miml_leak_guard.py`, `test_miml_public_reconcile.py`, `P2/mkr2/corrected/test_reconcile_population.py` | 103 passed, 1 skipped |
| `mimamsa_kbuild build --dry-run` on the mkr2e spec with `mkr2d-0be2b74d.fetch.json` | exit 0; `spec_issues: []`; spec sha `9bf171e3…`; 5,471 documents; held copies 23; stages S0-S9; nothing written |

## B. G4: S1 fetches the reconcile's inputs

**The problem.** The real reconcile was UNVERIFIED on the Stage 1 cache. Eligible texts that have pinned-inventory rows
were never fetched, because the fetch plan fetches only the selection.

**The fix.** The plan can now name `canonical.reconcile_inputs`:
- `prefixes` = `data/manifest_additions/`, `data/meta/`, `data/text/`;
- a `purpose`.

`plan_issues` accepts exactly these prefixes. Given that, S1 (`real_corpus.fetch_reconcile_inputs`) does the following:
- lists the prefixes at the pinned canonical revision, read only;
- keeps every top-level `data/text/<doc>.txt`, every `data/meta/<doc>.json`, `data/manifest.csv` and every
  `data/manifest_additions/*_manifest.csv`. Whole prefixes are used so that a newly admitted eligible document can never
  be missed;
- fetches them with the same `PinnedRepo.fetch`: verified against the pinned tree, with restricted items skipped before
  download (by doc_id and path) and counted separately;
- records them in `INVENTORY.json` → `layout.reconcile_inputs` (path, sha256, bytes, restricted count).

They are **not** added to the `hf` files, the listing or the blobs. So they are never selected, converted, bundled or
signed, and the selection stays at 5,471. The reconcile reads them from the same content-addressed cache.

**Plan, spec and release id (old → new):**

| Item | Old | New |
| --- | --- | --- |
| Fetch plan | `app/kbuild/specs/mkr2d-0be2b74d.fetch.json` `e4f768c7a0b7bdf687c3cb3bf9be72235b5bbdcf1db4be14693e7be6e7ce5076` | `app/kbuild/specs/mkr2e-0be2b74d.fetch.json` `21a0f1bb2fd43c0913162dd59640ddab15226e4bb868387632037cc945ddb65d` |
| Spec `fetch_plan` `config_sha256` | `e4f768c7…` | `21a0f1bb…` |
| `release.release_id` | `R16-mkr2e-0be2b74d-20261210-e4f768c7` | `R16-mkr2e-0be2b74d-20261210-21a0f1bb` |
| Spec sha256 (canonical) | `9bf171e3…` | `83ea487f2e9023f87a55caf2305750ea98644fed56630f87b32b43dbcacc0b68` |
| Preflight `PLAN` | `mkr2d-0be2b74d.fetch.json` | `mkr2e-0be2b74d.fetch.json` |

- The new plan was generated by the committed tool (`app/kbuild/specs/make_fetch_plan.py`), using the `mkr2d` command
  from `STAGE1_BUILD_PLAN.md` §1.1 plus `--reconcile-inputs` and `--name mkr2e-0be2b74d`.
- The plan diff is `name` and `canonical.reconcile_inputs` only.
- No other spec field changed. The held, page-rederive and restricted pins are unchanged.

**What the new plan adds, counted against the existing shared cache.** Read-only: the cached pinned tree listing at
`2a9eeef4` (the prefix listings are cached), no network, no fetch.

| Group | Listed | Restricted (skipped) | Fetchable | Already in selection | Added by reconcile inputs | Added, not yet in cache |
| --- | --- | --- | --- | --- | --- | --- |
| `data/text` | 5,481 | 1 | 5,480 | 5,471 | **9** | **9** |
| `data/meta` | 5,502 | 1 | 5,501 | 5,471 | 30 | 0 |
| Admission manifests | 7 | 0 | 7 | – | – | 0 (all held) |

- The 9 texts are the six SC judgments the reconcile needs and three HC judgments.
- The one restricted document (text and meta) is never downloaded. C4's tool (`6da80fa6`) decides restricted documents
  without reading any blob.
- After an S1 run with this plan, every reconcile input except the restricted pair is expected to be held. Before it,
  `cache_coverage` reported text 5,471/5,481 and meta 5,480/5,481.
- No real fetch was run.

**Tests (B):**

| File | Test | Checks |
| --- | --- | --- |
| `app/kbuild/tests/test_r2_reconcile_inputs.py` | `test_plan_reconcile_inputs_must_name_exactly_the_prefixes` | Only the exact prefixes are accepted |
| same | `test_reconcile_inputs_are_fetched_verified_and_kept_apart` | A reconcile-only document is fetched, cached and verified, but not in the selection's files. A nested non-corpus text is excluded. A restricted document is never opened, and its skip is counted apart |
| same | `test_a_tampered_reconcile_input_refuses_at_s1` | Refuses with `BUILD_INPUT_HASH` |
| same | `test_reconcile_only_blob_is_recorded_but_never_selected_or_bundled` | Whole synthetic real-layout build. The input is recorded in `INVENTORY.json` `layout.reconcile_inputs`. It is absent from `hf` files, from the S2, S3, S4, S7 and S8 stage outputs, from `SHA256SUMS` and from every bundle file. Converted count = selection |
| `app/kbuild/tests/test_r2_gate_integration.py` | `test_g4_a_missing_reconcile_input_still_refuses_at_s2` | C4's real tool, cas blob absent → UNVERIFIED `CORPUS_BLOB_NOT_CACHED` → `BUILD_PUBLIC_INVENTORY_NOT_RECONCILED` |

**An existing test was adapted, not weakened.** `test_r2_held_copies.py::test_committed_register_and_specs` (from
`def19061`) asserted that the mkr2e spec differs from mkr2d only by its ids and the held-copies pin, with the same plan
pin. The owner-approved plan change broke it. The test still asserts that everything else in the spec is equal. In
addition it now asserts:
- each spec's plan pin is the sha256 of its plan file;
- the two plans differ only by `name` and `canonical.reconcile_inputs`, with the exact prefixes;
- the release id ends with the new plan pin's first 8 hex characters.

**Part B test runs**, on the branch tip; commands as in part A. Base `cec3d57c`: kbuild 395 passed, 1 skipped.

| Suite | Result |
| --- | --- |
| `app/kbuild/tests` | 473 passed, 1 skipped (468 after part A, plus the 5 G4 tests) |
| Gate, reconcile and P2 tests (as in part A) | 103 passed, 1 skipped |
| `mimamsa_kbuild build --dry-run` on the mkr2e spec with `mkr2e-0be2b74d.fetch.json` | exit 0; `spec_issues: []`; spec sha `83ea487f…`; 5,471 documents; new `RECONCILE_INPUTS` source line; held copies 23; stages S0-S9; nothing written |

**Disclosure check** on the branch tip, run with the merged tree's own tool and pins (`--require-index`). Run on the commit that adds this record; the result is in the coordinator handoff, not in this file, because the file is part of the checked tree.

## Open items

- **Consumer change for review.** The `decided_without_text` acceptance (`c33197a7`) is a behaviour judgement for the
  reviewer.
- **No real fetch was run.** The added reconcile inputs (9 texts) are fetched on the next real S1. Until then the real
  reconcile on the shared cache stays UNVERIFIED.
- **Real S1 with the new plan.** A real S1 lists the three prefixes at `2a9eeef4` (already cached in the shared cache)
  and fetches about 9 texts, a few hundred KB.

