# B01 classification validation: why the strict check refused R6, and the rule kept

**Branch:** `claude/c16-b01-classification`, from `claude/c16-s3-integration` at `0251b08d`.
**Scope:** the B01 site importer's label-reading check, `classification_issues` in
`app/importer/mimamsa_importer/c16.py`. Development work only. There is no HF write, no merge, and no change to the
oracle, AUTH-LEDGER or trust. Contract 2.0 semantics are unchanged, and so is the contract package.

Two commits on `claude/c16-b01-importer` (PR #85), on top of `c006d300`, changed this check:

| Commit | What it did | Disposition here |
| --- | --- | --- |
| `11c8e3c7` | Keyed observation groups on the canonical bytes of `graph_node_ref`. An unresolved node (`{"unresolved": ...}`) is a dict, so it is unhashable as a grouping key and crashed the check. Added a regression test | **Kept.** Cherry-picked (`-x`) with its test. The new check keeps the same keying |
| `da0775b6` | Replaced the byte comparison with a presence-only test: an observed path just needs some classification. It computed the expected relationships and a `semantic()` helper, then used neither. It also relaxed two test assertions (`C16_CLASSIFICATION_MISMATCH` dropped next to `C16_READING_AFT` and `C16_READING_AR`) | **Not adopted.** Reverted on PR #85. Here the strict rule is restored and extended |

## 1. Root cause: the producer does not emit the contract's classifications

The C16 producer is `legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_exchange_v21.py` on
`codex/c16-local-corpus-reconciliation`, at producer commit `61256c56`.

Its `project_relationships` does not call the pinned adapter, `adapters.classify_path`. Instead it re-projects PR #76's
own v5 subject and provision registers through `adapters._classification`, with its own rule and readings. The
contract fixes these outputs: section 8.3 (rules 1.1/1.2) and producer requirements R8 and R19.

This is not a matter of field order, normalisation, an adapter version or a missing category. It is a different
classification rule set. The strict byte comparison was right to refuse it.

### Measurements on the real R6 package

The measurements use the real R6 transfer package, read-only:

- Location: `E:\Mimamsa-Data\local-corpus-reconciliation\generation-v5\producer-contract-2.1-r6-transfer`
- Transfer inventory: `c8700429…e2cdc8`
- Generation manifest: `0712545f…edd61`

The figures come from `scripts/r6_replay.py`, and the output is in `R6_REPLAY.json`. Aggregates only: no path,
label or name from the owner's collection is recorded. The package has 1,822 identities, each with one local
observation, and 4,925 label-based relationships. Every relationship is bound to an exact observation.

**Subject classifications**

Rule `C16-FOLDER-SUBJECT` emits one relationship per path, to the leaf node. Node IDs are
`SUBJ:local:<slug of each folder>` joined with `__`. They are injective, so `A/Rules` and `B/Rules` stay distinct.

The producer differs in three ways:

| Difference | Count |
| --- | --- |
| Producer subject relationships, against the adapter's 1,822. The producer emits one per folder level | 4,345 |
| Producer node IDs that are folder slugs joined with `-`. This scheme is not injective: `a-b/c` and `a/b-c` collide | all 4,345 |
| Producer node IDs that are not contract IDs | 2,523 |
| Nested paths whose contract leaf node is absent | 1,634 of 1,822 |
| Subject relationships whose uncertainty text differs from the pinned rule's | all 4,345 |

Only 188 single-folder paths carry the contract leaf ID.

**Provision associations**

Rules `C16-FN-PROVLIST` and `C16-FOLDER-PROVLIST` apply. Under them, `<ABBR> <n>[, <n>…] –` gives one candidate per
number with matched text `<ABBR> <n>`. Ranges and unparsed labels stay unresolved candidates.

The producer's 580 associations differ as follows:

| Difference | Count |
| --- | --- |
| Associations under rule `C16-PROVISION-NAVIGATION`, which is neither a contract rule nor owner-confirmed (R8) | 580 of 580 |
| Associations whose lexicon reference is `C16-ABBREVIATION-LEXICON/2.0`, not the contract's lexicon | 580 |
| AA associations read as "Army Act, 1950", not the recorded reading "Army Act (repository alias 'army act')" | 389 |
| Associations whose matched text is the whole label, not `<ABBR> <n>` | 475 |
| Provisions the producer resolves but the pinned rules do not read. The adapter leaves 263 unresolved (`UNPARSED_PROVISION_LABEL` or a range) or yields none, for example `AA Sec 63 X v Y` with no dash | 488 |
| Resolved targets the adapter reads but the producer lacks | 11 |
| Resolved targets the two agree on | 92 |

**Other observations**

- Not one of the 1,822 observations is byte-identical to the pinned adapter's output.
- 654 identities have an unresolved `graph_node_ref` (`NOT_DETERMINED`). That is the crash `11c8e3c7` fixed.

### Codes the corrected check reports on R6

| Code | Documents |
| --- | --- |
| `C16_CLASSIFICATION_MISMATCH` | 1,822 |
| `C16_CLASSIFICATION_ALTERED` | 1,822 |
| `C16_CLASSIFICATION_FABRICATED` | 1,634 |
| `C16_CLASSIFICATION_UNAUTHORISED_RULE` | 551 |
| `C16_CLASSIFICATION_MISSING` | 342 |

No `C16_CLASSIFICATION_PROVENANCE` issue occurs: the producer's observation binding, R6 safeguard 1, holds.

### What `da0775b6` did

It made R6 pass by not comparing at all. Under it, every case in section 3 is admitted. That includes a fabricated
Army Rules candidate, a provision moved to another rule number, and a bare "AFT" disguised as an explicit AFT Act
reference.

## 2. The rule: mandatory pinned output, nothing else admitted

For each observation, keyed by (doc, copy, canonical subject node, collection, path, inventory id), the importer
recomputes `adapters.classify_path`.

**Mandatory.** Every relationship the pinned rules produce must be present and byte-identical in canonical form. That
covers:

- category, subject, target and basis;
- rule id and version;
- the full classification provenance: collection, path, inventory id, path component, matched text, and the
  abbreviation reading with its lexicon reference;
- verification, finding and legal-effect flags, review fields, temporal scope and uncertainty;
- the producer identity.

This is the original `c006d300` comparison. Nothing is relaxed.

**Extensions.** Contract 2.0/2.1 defines no way to admit extra label-based classifications:

- Section 8.3 fixes the rules' output.
- R8 says a new reading is a new rule version, confirmed by the owner before use. No register of confirmed versions
  exists.
- Section 12 lets a minor version add optional fields or enum values that consumers may refuse. It does not let
  them relax a rule.

So no semantics were invented, and every relationship outside the mandatory set is refused.

**Finer codes.** Each refusal now gets a specific code, alongside the umbrella code
`C16_CLASSIFICATION_MISMATCH`, which is still emitted for every affected observation:

| Code | Meaning |
| --- | --- |
| `C16_CLASSIFICATION_PROVENANCE` | The (collection, path, inventory id, subject node) is not an observation of the subject identity. The original byte comparison missed this: it compared each group with the adapter's output for that group's own path, so self-consistent classifications of a path never observed were admitted |
| `C16_CLASSIFICATION_MISSING` | A mandatory classification is absent |
| `C16_CLASSIFICATION_ALTERED` | A pinned-rule relationship stands in for a mandatory one: same category, basis, path and component, and the same target or matched text, but with different content |
| `C16_CLASSIFICATION_UNAUTHORISED_RULE` | The rule id or version is outside `PINNED_CLASSIFICATION_RULES`: (`C16-FOLDER-SUBJECT`, `C16-FOLDER-PROVLIST`, `C16-FN-PROVLIST`) at 1.1. A test pins this set to what the adapter emits |
| `C16_CLASSIFICATION_FABRICATED` | A pinned-rule relationship the rules do not produce for this path, including an exact duplicate |

The D1 and D2 reading checks (`C16_READING_AR`, `C16_READING_AFT`) and the taxonomy-alias checks are unchanged.
They remain as defence in depth.

## 3. Tests

**New file: `app/importer/tests/test_c16_classification.py`** (37 tests). Each adversarial case also runs through
`presence_only_da0775b6`, a copy of the weakened check, and asserts that it would have admitted the case.

| Directive case | Tests |
| --- | --- |
| Unresolved graph references | Pinned output on an unresolved node is accepted (no crash). An altered association on an unresolved node is still `ALTERED`. Relationships on a different unresolved node than the identity's give `PROVENANCE` + `MISSING` |
| Incorrect provision associations | AR 22 read as r.23, read as an Army Act section, or resolved then made unresolved: `ALTERED`. r.23 re-filed under a folder component: `FABRICATED` + `MISSING` |
| Missing mandatory classifications | Subject dropped, one of two provisions dropped, or everything dropped: `MISSING` |
| Fabricated extra classifications | Extra AR 99 under the pinned rule (D1 does not fire): `FABRICATED`. Exact duplicate: `FABRICATED`. Extra ancestor subject: `FABRICATED`. An extension under `C16-PROVISION-NAVIGATION` or rule version 1.2: `UNAUTHORISED_RULE`. Self-consistent classifications for an unobserved path: `PROVENANCE` |
| Altered classification provenance | path component, matched text, lexicon ref, inventory id, relative path, collection; plus uncertainty, producer and verification on the subject classification: `ALTERED`, `FABRICATED` or `PROVENANCE` |
| Incorrect AR and AFT interpretations | AR as Army Regulations: `ALTERED` + `READING_AR`. AR pointed at another instrument: `ALTERED` + `READING_AR`. Bare AFT read as the Act: `FABRICATED` + `READING_AFT`. Bare AFT disguised as `AFT Act 14` / `AFT ACT`, where D2 does not fire: `FABRICATED`. An explicit AFT Act reference read as the forum (association dropped): `MISSING` |
| R6 shape (synthetic paths and names; the shape follows `project_relationships` at `61256c56`) | Refused with `ALTERED`, `FABRICATED`, `UNAUTHORISED_RULE` and `MISSING`, the same four classes as the real R6. Re-projected through `classify_path`, it is accepted |
| Honest producers | Pinned output accepted for flat, nested, bare-AFT and AFT-Act paths |

**Changes to `app/importer/tests/test_c16_importer.py`** (end to end, through signed bundles):

- The two assertions `da0775b6` relaxed are kept and strengthened:
  - `{MISMATCH, FABRICATED, READING_AFT}`;
  - `{MISMATCH, ALTERED, READING_AR}`.

  Both codes still apply. Each case is a classification difference and a reading violation.
- A new test refuses a fabricated, D1-conformant extra association with a valid taxonomy node, an honest id and an
  honest manifest at bundle level (`FABRICATED`, no `READING_AR`), leaving the site untouched.

**Against the old checks.** The new file was run against the `classification_issues` of each earlier commit, swapped
in with a pytest plugin:

| Check | Failed | Passed | The passes |
| --- | --- | --- | --- |
| `da0775b6` | 30 | 7 | the 6 honest-producer tests and the reprojection test |
| `c006d300` | 31 | 6 | — |

Against `c006d300`, the finer codes do not exist, the unresolved node crashes, and the unobserved-path fabrication is
admitted.

**Suites (local, Windows host).** Importer: 280 passed. kbuild: 78 passed. Contract: 536 passed and 9 failed. The 9
are the path-hazard, case-collision and symlink tests in `test_bundle.py`, which need a POSIX filesystem: they cannot
create those paths on Windows. They touch no file this change modifies and run on Linux in CI, where they pass. The committed fixtures and the committed e2e site are byte-identical; `test_committed_e2e_site_is_the_importers_output`
passes.

## 4. R6 compatibility and the 1,822-copy held-only accounting

Nothing of the producer's was modified:

- the R6 evidence on `codex/c16-local-corpus-reconciliation`: `C16_FINAL_PRESERVATION_REGISTER.md` and
  `C16_PRESERVATION_ASSURANCE_R6.json`;
- `B01_CONSUMER_VERIFICATION_R6.json`, which records consumer `da0775b6`: 1,822 copies, 0 served, 1,785 held and 37
  rejected, copy identity set `a4bc3084…891caf`.

That evidence stays a true record of what happened at `da0775b6`. It cannot be carried forward unchanged, because it
was obtained with the weakened check. `scripts/r6_replay.py` (output in `R6_REPLAY.json`) shows:

| Run on this branch | Result |
| --- | --- |
| R6 as shipped, strict | **Refused** at bundle level, with the five classification codes above |
| R6 as shipped, with `classification_issues` stubbed out for analysis | Activated, 1,822 copies, 0 served, 1,785 held, 37 rejected, exact coverage, copy identity set `a4bc3084…891caf`. This equals the R6 evidence. The held-only accounting does not depend on the classification check, and nothing else in this branch changes it |
| R6 re-projected with the pinned adapter, strict | **Activated**, 1,822 copies, 0 served, 1,785 held, 37 rejected, exact coverage, copy identity set `a4bc3084…891caf`. Relationships: 2,188, of which 366 are provision associations, 263 of them unresolved candidates |

In the re-projection, identities, admissions, anchors, derivatives and accounting counts are byte-identical. Only
`relationships.jsonl`, `taxonomy.jsonl`, the GENERATION file list and the accounting's bound generation digest change.

So the exact 1,822-copy held-only accounting is preserved under strict validation once the classifications are the
contract's. The re-projection is analysis in a scratch copy, not a producer artefact, and is not offered as one.

## 5. Open item: a genuine producer-contract incompatibility

**OD-C16-B01-CLS-01.** The R6 producer (`c16_exchange_v21.py` at `61256c56`) emits classifications the contract does
not define:

- one subject per folder level, with non-injective hyphen-joined IDs;
- rule `C16-PROVISION-NAVIGATION`;
- whole-label matched text;
- AA read as "Army Act, 1950" with its own lexicon reference;
- 488 provision readings the pinned rules do not make.

B01 refuses such a package. That is correct, and it is not a defect of the validator. There are two
contract-consistent resolutions, and both need people outside this work:

1. **Producer side (no contract change).** Emit `adapters.classify_path` for every observation, together with
   `local_subject_nodes` and the provision taxonomy nodes. Section 4 shows this keeps the 1,822 / 1,785 / 37
   accounting. It also drops the producer's extra readings, which then stay in the producer's local registers only.
2. **Additive contract 2.1 item (owner and independent review).** If the extra readings are wanted (per-level subjects,
   a wider provision parser, the "Army Act, 1950" reading), they need all of the following:
   - new, owner-confirmed rule versions (R8);
   - a register of admitted rule ids and versions in the exchange, for example in GENERATION.json;
   - injective node IDs;
   - an adapter implementing them that B01 can pin and recompute.

   B01 would then admit those rules exactly as it admits the 1.1 rules today: by recomputation, never by presence.
   Until then, `PINNED_CLASSIFICATION_RULES` is the whole admitted set.

The R6 handover evidence (`B01_CONSUMER_VERIFICATION_R6.json`) should be regenerated by the producer against a
B01 revision carrying this check, once either resolution is in place.
