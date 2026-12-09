# V3A fixes: C2_TREATMENT_EXPORT (V3A-04 P1, V3A-08 P2)

**Status:** corrective-action evidence for Codex's independent rerun. These are fixes plus evidence. Neither finding is closed here; closure belongs to Codex. Nothing here is a legal disposition, a legal validation or an AUTH-LEDGER operation. No examiner decision, treatment type, proposition or candidate state was changed.

- **Findings addressed:** V3A-04 (C2 treatment export), V3A-08 (C2 JSON Schema `modality_basis.enum`).
- **Branch:** `claude/v3a-04-c2-export-gate` (local only; not pushed).
- **Base:** `eb33cf5b` (`claude/v3-integration`).
- **Commits:** `15e0dc42` (code, tests, C2 docs); `f24ffaf5` (this report); a third additive commit (target provenance, after Codex's differential on `15e0dc42`) follows. See the addendum at the end.

## What changed

### V3A-04: treatment export held from commissioning and fails closed (`V3-C2/evstate/research_store.py`)

- `treatment_feed()` with no argument now raises `TreatmentExportHeld`. No default gate exists, and this package registers no verified release. `TREATMENT_EXPORT_COMMISSIONED = False`, and every exported item carries `commissioned: false` and `legal_validation: NONE`.
- With an explicit `TreatmentExportGate`, an edge is exported only when **every** binding holds. Otherwise it is held with named reasons, which `treatment_export_assessment()` returns for audit. The bindings are:
  - **Verified release:** `VerifiedRelease(release_id, documents{doc_id: sha256})`. Its canonical manifest SHA-256 must be pinned in `gate.verified_release_sha256`, and the release must name the bound doc with the bound source SHA-256.
  - **Source bytes:** read through `gate.read_source(release_id, doc_id)` and re-hashed (`SOURCE_BYTES_UNAVAILABLE`, `SOURCE_BYTES_HASH_MISMATCH`, `SOURCE_NOT_UTF8`).
  - **Exact quote:** the stored edge quote must equal `line[char_start:char_end]` of the decoded bytes at the bound line. Matching is verbatim: no whitespace or case folding. A CR before LF is the only character removed. The quote SHA-256 must match, and the quote must be at least 25 characters long.
  - **Target provenance (added after Codex's differential):** the target proposition's document must be named, by the bound `to_doc_sha256`, in the **same** pinned verified release, and its bytes re-hashed exactly like the source side (`TARGET_NOT_IN_RELEASE`, `TARGET_NOT_IN_RELEASE_AS_BOUND`, `TARGET_BYTES_UNAVAILABLE`, `TARGET_BYTES_HASH_MISMATCH`). There is no external-target exception; a target in a different verified release does not count.
  - **Identities:** `from_pid` must resolve to a stored proposition in the same family and on the same document as the edge. `to_pid` must resolve to a stored proposition, so `to_case`-only targets are `TARGET_UNRESOLVED`. The binding's `from_pid`, `from_doc_id`, `to_pid`, `to_doc_id`, `source_doc_id`, `line` and `family_sha256` (the bytes of the loaded family file) must all match.
  - **Final examiner decision:** the decision must be `SUPPORTED`, and `examiner_record_sha256` must equal the hash of the stored `ai_examination` record.
- **Fail-closed reasons:** these hold an edge even when every binding is present.
  - Every non-SUPPORTED decision: `EXAMINER_DECISION_<d>` for NOT_EXAMINED, NOT_SUPPORTED, WRONG_TYPE, PASSAGE_NOT_COURTS_OWN, HOLDING_LABEL_DOUBTFUL and DIFFERENT_STATUTE_OR_FORCE.
  - `FLAGGED_FOR_LEGAL_REVIEW`.
  - `RETYPED_BY_EXAMINER_PENDING_REVIEW`.
  - `NEGATIVE_TREATMENT_NEEDS_LEGAL_APPROVAL` (OVERRULES or DISAPPROVES).
  - `NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION:<edge>`: a positive edge is never shown while an unapproved OVERRULES or DISAPPROVES touches its propositions.
- **Qualifications and contrary evidence are preserved.** Every assessed or exported edge carries `examiner_explanation` and `qualifications`, a list of every other edge that shares a proposition with it. Each entry gives the edge's status (EXPORTED, HELD with its reasons, or WITHDRAWN_AFTER_EXAMINATION) and its examiner decision. Gated types appear only as `NEGATIVE_TREATMENT_PENDING_LEGAL_APPROVAL`.
- **Labels.** Only a fully bound SUPPORTED edge reads "AI examiner decision: supported; quote verified verbatim against source bytes in release …; not commissioned; not legally validated". Every other label reads "Research reading under review: … (not examined | AI examiner decision: <actual>; quote not verified against released source bytes; …)". Gated types are named only as "negative treatment pending legal approval". The review worklist uses the same labels and now carries `examiner_decision`.
- The SQL view `treatment_feed` is replaced by `treatment_kept_unverified`, so no SQL path is named or shaped as a feed. The append-only triggers, `legal_approval_id IS NULL` and the closed Legal Reviewer path are unchanged.

### V3A-08: strict schema (`V3-C2/evstate/manifest_schema.py`, `V3-C2/schema/knowledge_candidate_manifest.v2_1.c2.schema.json`)

- The structurally invalid document is the vendored research schema `fixtures/fable_9eb55bd5/knowledge_candidate_manifest.v2_1.schema.json`. Its `modality_basis.enum` is an object. The store's acceptance check reads it through the parity port. **The fixture is left byte-identical** because it is hash-pinned provenance, and a test asserts the pinned hash and that it fails `check_schema`.
- `manifest_schema.py` deterministically derives a corrected schema from the two pinned fixtures:
  - `modality_basis.enum` becomes an array of the `modality_rules.json` bases.
  - One `if`/`then` per basis restricts `modality` to that basis's `allowed_modalities`. A strict validator previously never saw this constraint, and the port did not enforce it.
  - `--check` compares the committed bytes with a rebuild. The file is `-text` in `.gitattributes` so the CRLF checkout does not break the byte check.
- `ResearchStore.load_manifest` now runs the ported research check (unchanged, for parity), then the strict Draft 2020-12 validation (`check_schema`, then `iter_errors`), then `runtime_modality_violations` (plain Python from `modality_rules.json`). If any of them reports a problem, nothing is written. If `jsonschema` is unavailable, the load is refused (`StrictSchemaUnavailable` becomes `StoreRefused`) rather than the check being skipped.
- All 10 pinned manifests (1,902 candidates) pass both the strict schema and the runtime rules. Loading, counts and states are unchanged.

### Not changed (deliberately)

- No examiner decision, treatment type, edge status, proposition or candidate state. The ported research tools (`ports/*`) and their parity behaviour are unchanged.
- The vendored fixture bytes, `PROVENANCE.json`, anything under `V3-INDEPENDENT-ASSURANCE/`, and any Codex worktree.
- No verified release is registered, and nothing commissions the export.
- **.NET parity:** at this base `app/` has no port of the C2 research store or treatment feed. A static search of `.cs/.py/.ts/.js/.sql` under `app/` for `research_store|treatment_feed|treatment_kept_unverified|TreatmentExportGate|examiner_decision` finds nothing. `GraphBuilder.cs` treatment candidates are A5/C16, a different path. The guard test `NoApplicationPort` fails if such a port appears, so that it must carry the same gate. No .NET code was changed.

## Tests (exact commands; Python `E:\Mimamsa-Data\venv\Scripts\python.exe`, jsonschema 4.26.0)

New files: `V3-C2/tests/test_treatment_export_gate.py` (25 tests) and `V3-C2/tests/test_manifest_schema.py` (10 tests). Both are registered in `tests/test_legal_audit_v3_c2.py`.

**Negative (must fail closed):**
- Codex's case for each of NOT_EXAMINED, NOT_SUPPORTED, WRONG_TYPE and PASSAGE_NOT_COURTS_OWN: an unresolved source id plus an invented quote. Each is supplied with a verified release and a binding that claims every field. Each must stay out of the feed, carry the decision, SOURCE_PROPOSITION_UNRESOLVED and QUOTE_NOT_VERBATIM_AT_LOCATOR reasons, and have a label without "AI-examined" or "quote verified".
- Each of the six adverse decisions alone, on an otherwise perfect edge.
- SUPPORTED with an unresolved source id; SUPPORTED with an invented quote.
- Binding failures:
  - no binding;
  - each of the 15 binding fields missing;
  - release not pinned, wrongly pinned or unknown;
  - release naming other bytes;
  - source bytes absent or altered;
  - non-UTF-8 source;
  - wrong line, wrong offsets, out-of-range offsets or a boolean offset;
  - a mismatch in each of the 9 identity, quote, family or decision fields;
  - a whitespace or case variant of the quote.
- Treatment conditions: target only `to_case`; flagged, retyped or HOLDING_LABEL_DOUBTFUL; a pending OVERRULES on a linked proposition.
- V3A-08:
  - unknown basis or modality;
  - JUDGMENT+MUST, MANUAL_ADVICE+MUST_NOT, MANUAL_COMMENTARY+MAY;
  - `legal_validation` APPROVED;
  - unknown state;
  - missing basis;
  - JUDGMENT+MUST, which the port alone accepts, is refused by the store with nothing written;
  - a strict validator that is unavailable refuses the load.

**Positive:**
- A fully bound SUPPORTED edge exports with its binding, release manifest hash, verbatim offsets, examiner explanation and `commissioned: false`.
- A CRLF source still verifies.
- Contrary and withdrawn linked edges ride along with an exported edge.
- The full 9-by-8 basis-by-modality grid: the strict schema and the runtime rules agree with `modality_rules.json` on every cell (positives and negatives).
- Positive status records.
- Every `V3-C2/schema/*.json` passes Draft 2020-12 `check_schema`.
- The K1 `candidates.v1` schema matches `candidates.admit` on the MUST/MUST_NOT grid. The one intended difference is that `BINDING_REGULATION_AUTHENTICATED` is rejected by admission only, because there is no authenticated-regulation register.

**Results**

| Command | Base `eb33cf5b` | After `15e0dc42` |
| --- | --- | --- |
| `python -m pytest -q --tb=no -p no:cacheprovider tests/test_legal_audit_v3_c2.py tests/test_schemas.py` (repo root) | 116 passed, 30 skipped, 1 failed | 148 passed, 30 skipped, 1 failed (271 subtests) at `15e0dc42`; **155 passed, 30 skipped, 1 failed (272 subtests)** with target provenance |
| `python -m unittest discover -s tests -t .` (in `V3-C2/`) | 125 run, OK, 30 skipped | 160 at `15e0dc42`; **167 run, OK, 30 skipped** with target provenance |
| `python -m unittest tests.test_treatment_export_gate tests.test_manifest_schema` (in `V3-C2/`) | n/a | 35 at `15e0dc42`; **42 run, OK** with target provenance |

- **The one failure is pre-existing:** `tests/test_schemas.py::test_format_checks_are_active` fails identically on the base. It is a venv format-extras matter, and it was not "fixed" by weakening anything.
- **The 30 skips are pre-existing:** they need `MIMAMSA_HELD_CORPUS` and the private units, which are not set here.

## Codex's adverse case against the fix

Synthetic reproduction script (scratch, not committed): `<SCRATCH>/v3a/C2_TREATMENT_EXPORT/tools/codex_case.py <V3-C2 folder>`.

- **Base:** all four dispositions produce `EXPORTED 1`, labelled "Research reading: follows (AI-examined; not legally validated)". The vendored schema raises `SchemaError` at `$defs/candidate/properties/modality_basis/enum`.
- **Fix:** all four dispositions are refused with `TreatmentExportHeld`. The held reasons are `EXAMINER_DECISION_<d>`, `SOURCE_PROPOSITION_UNRESOLVED`, `TARGET_UNRESOLVED` and `NO_EXPORT_GATE_HELD_FROM_COMMISSIONING`. Labels state "not examined" or the actual decision, plus "quote not verified against released source bytes". The corrected schema passes `check_schema`.

## Effect on the pinned 49 treatment edges (Fable `9eb55bd5`, families F03 F04 F05 F06 F11 F12)

The pinned input has 72 edges: 54 kept and 18 withdrawn. 49 kept edges reached the old feed; the other 5 are OVERRULES or DISAPPROVES. **Now 0 of 49 export**, because no export gate or verified release exists. The table shows the reasons other than the commissioning hold:

| Reasons other than the commissioning hold | Edges |
| --- | --- |
| None. Still held: needs verified release, source-byte, verbatim-quote and decision bindings | 24 |
| TARGET_UNRESOLVED (target case not held as a proposition) | 14 |
| NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION | 6 |
| NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION + TARGET_UNRESOLVED | 1 |
| EXAMINER_DECISION_WRONG_TYPE + FLAGGED_FOR_LEGAL_REVIEW + RETYPED_BY_EXAMINER_PENDING_REVIEW (F03-T02, F06-T04) | 2 |
| EXAMINER_DECISION_HOLDING_LABEL_DOUBTFUL + FLAGGED_FOR_LEGAL_REVIEW (F05-T08, F12-T17) | 2 |

The examiner decisions are unchanged: 50 SUPPORTED, 2 WRONG_TYPE and 2 HOLDING_LABEL_DOUBTFUL across the 54 kept edges. The test `PinnedEdges` asserts these counts.

## Residual limits and open items

- **No verified release or binding producer exists.** The 24 structurally clean edges can be exported only after three things happen:
  1. a corpus release is verified and pinned by manifest hash;
  2. a binder records each edge's line and character offsets against those immutable bytes;
  3. the quotes are confirmed verbatim.
- I did not run this against held corpus text because no release exists to bind to. That run is a focused read of about 20 judgment texts, well under 1 GB of I/O and minutes of CPU, but the coordinator must schedule it. Family quotes may be whitespace-normalised by the research tool, in which case the verbatim check will hold them. That is fail-closed, but those edges would need re-extraction rather than a relaxed match.
- **Binder and gate are caller-supplied.** The gate is a research-layer control. A caller that fabricates a release pin and a binding to bytes it also supplies can still export. Commissioning needs an external release authority (signed or pinned release manifest), which is outside C2.
- **Linked-edge holding is conservative:** any pending gated negative on either proposition holds the edge. The legal review queue has to resolve those; nothing here does.
- **Two schemas coexist:** the port parity path still reads the vendored (invalid) fixture, and the strict path reads the corrected copy. `build_schema` refuses to regenerate if the fixture enum stops being the dict copy of `modality_rules.json` bases.
- **No .NET port exists.** If one is added for display or export, it must implement the same bindings and reasons. The guard test fails until it is reviewed.
- **Heavy verification remaining:** an end-to-end rerun by Codex with the held corpus and private units (the 30 skipped tests). This is about 5 minutes and is read-only.

## Addendum (9 December 2026): target provenance, after Codex's differential on `15e0dc42`

Codex reported that a supported synthetic FOLLOWS edge, with its source fully bound but its **target document absent from the pinned release manifest**, still exported at `15e0dc42`. V3A-04 stays open; this addendum is the additive correction (no history rewrite).

- **Change (`research_store.py`):** new required binding field `to_doc_sha256`. After the release is verified, the target proposition's document must appear in the same release's manifest with exactly that SHA-256, and `read_source(release_id, target_doc)` bytes must re-hash to it. Hold reasons: `TARGET_NOT_IN_RELEASE`, `TARGET_NOT_IN_RELEASE_AS_BOUND`, `TARGET_BYTES_UNAVAILABLE`, `TARGET_BYTES_HASH_MISMATCH`. No external-target exception was added (see `C2_EXTERNAL_TARGET_POLICY_PROPOSAL.md`, a proposal only, not implemented).
- **Tests (`TargetProvenance`, 7 new):** Codex's control (supported FOLLOWS, source fully bound, target doc absent from manifest, held with `TARGET_NOT_IN_RELEASE`); the same with target bytes readable anyway; target named with other bytes; target bytes absent or altered; binding claiming another target hash; target present only in a *different* verified release (held); positive with the target in the same release (exports, binding carries `to_doc_sha256`). The incomplete-binding test now covers all 15 fields.
- **Counts:** see the results table (V3-C2 discover 167 OK, 30 skipped; repo-level 155 passed, 30 skipped, 1 pre-existing failure; base 116/30/1).
- **49 pinned edges, recomputed:** still **0 of 49 export**, same breakdown (24 / 14 / 6 / 1 / 2 / 2), because without a gate the target check is not reached. The effect is on what a future release must contain: each of the 24 structurally clean edges has a target on a different judgment from its source, so exporting all 24 needs 32 distinct documents in the one verified release (20 source documents, 15 target documents, overlapping), every one bound and re-hashed.
- **Residual:** the target check binds the target *document* bytes, not the target proposition's quote at its line; verifying target proposition quotes verbatim is a further step if Codex or the owner want it.
