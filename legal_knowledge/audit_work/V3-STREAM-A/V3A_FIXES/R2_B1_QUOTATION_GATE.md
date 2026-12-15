# R2-B1: quotation gate for permission conflicts and unestablished completeness

Date: 2026-12-10. Branch `claude/v3-r2-b1-quote-gate`, base `305d045b` (consolidated replacement r1). Not pushed.
No HF write, no corpus-scale run. Nothing under `V3-INDEPENDENT-ASSURANCE/` was changed. Closure stays with Codex.

## 1. Owner decisions implemented (2026-12-10)

- **B1:** "Refuse quotation for all 763 copies with conflicting permission flags until reconciled. Uncertainty shall not
  confer quotation permission."
- **B8:** `TEXT_NOT_BOUND` and the stricter combined gate are approved. Also: "Sources of undetermined or unchecked
  completeness shall remain discovery-only unless their completeness is established."

## 2. Where the 763 comes from, and where each flag is read

- **The figure.** `WP2_G06_BINDING.md` section 5, item 1, on the corrected MKR-2 S4 tree (`95dfc4c6`):
  - 956 eligible copies are G06-bound;
  - the v1 `derived_text.quoting_permitted` is `true` for 763 of them;
  - the bound identity derivative says `quoting_permitted=false` for all 956.
- **Committed breakdown.** `D3/SERVED_DERIVATIVES.jsonl` (1,069 rows) splits the 956 bound copies as 763 `pdf_text`
  and 193 `ocr`. The v1 contract (`rules.py` `OCR_QUOTING`) forbids `quoting_permitted=true` on OCR text. So the
  763 are the bound `pdf_text` copies.
- **Flag 1: v1 producer flag.** This is `records/derived_text.jsonl` `quoting_permitted`.
  - It is read into `DocumentRecord.DerivativeQuotingPermitted`: by `GenerationStore.ReadDerived` for the memory
    store, and by `DiskTextStore` (the `docs.quoting_permitted` column) for the disk store.
  - At r1 it was the only permission signal in the gate.
- **Flag 2: C16 identity.** This is `corpus-v2/identities.jsonl`, using `research_eligibility.quoting_permitted` and
  the `text_derivatives[]` entry whose `derivative_text_sha256` is the bound text.
  - The route-B producer (`P2/build_route_b.py`, identity construction) writes `false` in both places for every
    copy, with basis `COMPLETENESS_NOT_CHECKED`.
  - Before this branch the application never read it. Only the contract's anchor check
    (`c16/rules.py` `C16_QUOTE_NOT_PERMITTED`) and `c16/evidence.verified_quote` used it.

## 3. What changed

**One decision, in the core model.** Every surface that the r1 gate covered reads it unchanged.

### 3.1 The rule in `Models.cs` (`DocumentRecord`)

- **New load-time fields.**
  - `IdentityQuoting` takes the values `PERMITTED`, `NOT_PERMITTED` or `UNKNOWN`. It is null when no C16 identity
    governs the copy.
  - `IdentityCompleteness` holds the identity's `representation.completeness`. It is `UNKNOWN` when that value is
    unreadable.
- **`QuotePermissionConflict`.** This is true when the v1 flag permits quotation and the identity signal does not
  affirmatively permit it (it denies, is missing or is unknown).
  - A G06-bound copy *requires* the identity signal.
  - A copy with a missing signal is refused.
- **`CompletenessEstablished`.** This holds only when every completeness signal that exists says `COMPLETE` and the
  `source_integrity` axis is not damaged:
  - the v1 `source_copy.completeness`;
  - for a C16 copy, the identity's `representation.completeness`.
- **`DiscoveryOnly`.** This is `SourceIncomplete || !CompletenessEstablished`.
- **`QuotingPermitted`.** All four conditions must hold:
  - the v1 flag permits quotation;
  - the identity permits it, where required;
  - the copy is not `DiscoveryOnly`;
  - the text is `DerivativeBound`.
- **`WholeWorkInferencePermitted`.** This is `!DiscoveryOnly`.

`QuoteRefusal` uses a fixed precedence, recorded in `SourceCompleteness.RefusalOrder`. The first applicable reason
wins:

| # | Code | Since |
|---|---|---|
| 1 | `SOURCE_INCOMPLETE` | V3A-03 (unchanged) |
| 2 | `TEXT_NOT_BOUND` | V3A-02 / r1 (unchanged) |
| 3 | `OCR_TEXT` | earlier (unchanged) |
| 4 | `QUOTE_PERMISSION_CONFLICT` | **new**, B1 |
| 5 | `SOURCE_COMPLETENESS_NOT_ESTABLISHED` | **new**, B8 |

The three existing reasons keep their order, and no existing refusal is weakened. The new reasons come last, so
every case that refused before keeps its reason. A copy that is both in conflict and of unchecked completeness
reports the conflict, which keeps B1 countable.

### 3.2 `GenerationStore.Load`

`IdentityRecords()` reads the materialised `corpus-v2/identities.jsonl`, or its shards. It uses the same method as the
V3A-02 admissions read-back:
- every file must re-hash to the generation's `c16.files` digest;
- if any is absent, altered or unreadable, the map is empty, every served C16 copy becomes `UNKNOWN`, and the load
  counts `C16_IDENTITIES_UNVERIFIED`.

A duplicate identity for one copy also gives `UNKNOWN`. The signals are attached to every served C16 copy, in the same
pass that sets `TextBinding`, so both the memory and the disk store paths get them. Discovery is untouched: the
document, pages, passages, search index and held copy all still load.

### 3.3 Surfaces

The surfaces are the existing ones; this branch adds no new route. Quotation already read `QuotingPermitted`, so these
surfaces needed no code change for the new reasons:
- snippet `quotable`;
- detail and text `quoting_permitted`;
- `/api/cite` `quotation_permitted`;
- Studio quote and export;
- Commander excerpts;
- graph quotes;
- statute relation evidence quotes.

The places that keyed **discovery-only** on `SourceIncomplete` now key on `DiscoveryOnly`. Each keeps its own wording:

| Place | Change |
|---|---|
| Search snippet (`Api.cs`) | `discovery_only` and `source_notice` |
| Citation (`Api.cs`) | `completeness_note`, and the citation qualifier (`SourceCompleteness.Qualify`, new not-established qualifier) |
| Candidate DTO (`Api.cs`) | extractor quotations withheld; new field `source_discovery_only`; `source_incomplete` is kept as the factual flag |
| Document detail (`Api.cs`) | `outcomes_withheld_notice` |
| `DerivativeProjection` (`Api.cs`) | adds `identity_quoting` and `quote_permission_conflict` |
| `CompletenessDto` (`Api.Completeness.cs`) | `use`, `notice`, plus `completeness_established`, `identity_completeness`, `identity_quoting`, `quote_permission_conflict` |
| Commander excerpts and form hits; Studio citation block (`Api.Workspace.cs`) | `discovery_only` and its notice; the excerpt notice comes from `QuoteRefusalNotice` |
| Statute list (`Api.Statutes.cs`) | `discovery_only` |
| Assessments (`Api.Graph.cs` and `EvidenceAssessor.QualifyIncompleteSources`) | a new overload takes a not-established predicate: findings become INSUFFICIENT_INFORMATION, quotations are dropped, and the not-established basis and blocker apply; the three-argument form behaves exactly as before |
| `research.js` | a "Completeness not established: discovery only" chip and banner, a copy-to-clipboard label, and text-view notices for both new refusal codes (passes `node --check`) |

### 3.4 Python build side

- **What enforces it.** The serving decision is made in the application only. No Python layer serves quotations.
  - The importer does not decide quotation.
  - `mimamsa_contract.c16.evidence.verified_quote` already requires the identity, the derivative and the anchor to
    agree.
- **New audit.** `app/kbuild/mimamsa_kbuild/release.py` gains `quote_permission_audit()`, which applies the same rule
  as `GenerationStore.IdentityQuoting`.
  - S4 writes it into the audit record `G06_BINDING.json` (not shipped) under `quote_permission`.
  - That record holds the conflict count and copies, identity and v1 quoting counts, completeness classes on both
    signals, and the copies that stay quotable.
  - The next build therefore measures B1 and B8 directly.
- **No contract or exchange format changed.**

## 4. Counts, before and after

These are measured on committed data only. The build's `derived_text.jsonl` and `identities.jsonl` are not in git.

| Population (D-3 predecessor `95dfc4c6`, 1,069 eligible) | r1 | this branch | refusal reason |
|---|---|---|---|
| bound `pdf_text`, v1 flag `true`, identity `false` | quotable (763) | **refused (763)** | `QUOTE_PERMISSION_CONFLICT` |
| bound OCR (v1 flag `false`) | refused (193) | refused (193) | `OCR_TEXT` (unchanged) |
| unbound (WP-2) | not served (113) | not served (113) | load removal (unchanged) |

- **Conflict count: 763, as expected.** The computation is `D3/SERVED_DERIVATIVES.jsonl`: `g06_binds_served` and
  `text_method == "pdf_text"` give 763, and the identity side is `false` for every copy by the producer code. It
  stays 763 on the D-3 successor `ef6a2cc9`: the 113 become bound to page-OCR text with the v1 flag `false`, so their
  reason is `OCR_TEXT`, not a conflict.
- **Caveat.** The v1 flag is inferred here from `text_method` together with the contract's `OCR_QUOTING` rule; it was
  not read from the records. The S4 audit in 3.4 reads the flags themselves at the next build.
- **UNDETERMINED / NOT_CHECKED.**
  - UNDETERMINED is a classifier class (`pdf_completeness.py`) and is never written to a record: such copies keep
    `NOT_CHECKED`. The app therefore sees them as `NOT_CHECKED`.
  - An unrecognised value such as `UNDETERMINED` in a record stays fail-closed as `SOURCE_INCOMPLETE`, as under
    V3A-03.
  - All 1,069 route-B identities are `NOT_CHECKED`. Under B8, none of the 1,069 is quotable or a basis for whole-work
    inference.
  - The v1 completeness of these records is not in git. The F2 record says `NOT_CHECKED` is "most of the corpus". So
    on the real corpus, essentially **no** text stays quotable until completeness is established.
- **Exact v1 counts.**
  - What it needs: the build's `S4/tree` records, which are about 1,069 C16 copies plus the v1 documents. These are
    under `<SCRATCH>/v3int/s5s9/out/build/…` and not in git.
  - How to get them: the new S4 audit computes them at the next build. A read-only script over the existing S4 tree
    is also possible (JSONL reads only, seconds, no extra disk).
  - It was not run, because the package limits counting to committed data.

## 5. Tests

**New .NET tests:** `app/b1/tests/Mimamsa.Tests/R2B1QuotationGateTests.cs`, 19 cases.

| Case | What it checks |
|---|---|
| Conflicting flags (v1 `true`, identity derivative `false`; the 763 shape) | refused `QUOTE_PERMISSION_CONFLICT`; the copy is not discovery-only (completeness established) |
| Missing, unknown or unrecognised identity signal | refused |
| Identity permits but the v1 flag refuses | stays `OCR_TEXT` |
| `IdentityQuoting` rule on the committed fixture identity | permitted, derivative denied, eligibility denied, absent, mistyped, no derivative for the text |
| UNDETERMINED: identity `UNDETERMINED`, and v1 `UNDETERMINED` | the identity case is `SOURCE_COMPLETENESS_NOT_ESTABLISHED`; v1 `UNDETERMINED` is `SOURCE_INCOMPLETE` |
| NOT_CHECKED: v1 `NOT_CHECKED`, v1 missing, identity `NOT_CHECKED`, identity `UNKNOWN` | discovery-only, refused, whole-work inference withheld, notices and citation qualifier |
| Damaged integrity axis | refused |
| Fully permitted controls (`G06_BOUND` with identity permitted and complete; `NOT_C16_GOVERNED` complete) | still quotable, unqualified citation |
| Precedence | the order, and that the old reasons still win |
| Assessment on a not-established copy | INSUFFICIENT_INFORMATION, quotation removed, the new basis and blocker |
| Load on the committed `c16_b01` fixture | identity signals attached (fixture: `PERMITTED`, `NOT_CHECKED`); copy discovery-only; pages and passages still load; v1 copy has no identity signal |
| Altered materialised `identities.jsonl` | `C16_IDENTITIES_UNVERIFIED`; every signal `UNKNOWN`; copy still loads; not quotable |

**Existing producer tests given the signals the stricter gate now requires.** No assertion was changed or removed.
- `V3a02V3a03CombinedGateTests.Doc`: a `G06_BOUND` record now carries identity `PERMITTED` and the identity
  completeness equal to its v1 value.
- `C16V3a02G06BindingTests.TheProjectionOfAnUnverifiedDerivativeIsNeverQuotable`: `Completeness = "COMPLETE"`, and
  identity `PERMITTED`/`COMPLETE` for `G06_BOUND`.
- These are r1 producer tests, not Codex oracles.

**New Python tests:** `app/kbuild/tests/test_r2b1_quote_permission.py`, 3 tests. They cover the identity rule, the
audit counts (conflict 2 of 6, completeness classes, 1 quotable control) and the route-B shape (every v1-quotable copy
conflicts; 0 quotable).

**Commands.** Run on Windows with the project venv. The synthetic site is `<DATA>/v3a-f2-syn`. The PostgreSQL test
cluster was not running and was not started, because that needs the secrets files.

```
dotnet test app/b1/tests/Mimamsa.Tests -c Release   # MIMAMSA_TEST_SITE=<DATA>/v3a-f2-syn/site, MIMAMSA_TEST_MAP=<DATA>/v3a-f2-syn/fixture_map.json
python -B -m pytest -p no:cacheprovider -q app/kbuild/tests --basetemp <SCRATCH>/...
```

**Results**

| Suite | Base `305d045b` | Branch |
|---|---|---|
| .NET, full, no DB | 839 total: 736 passed, 103 failed | 858 total: **755 passed**, 103 failed |
| .NET focused (R2B1, combined gate, G06 binding, V3A-03, TextStore, C16 importer site) | n/a | 94 passed; the 4 failures are DB-required HTTP tests |
| kbuild `tests/` (full) | r1 record: 342 passed, 1 skipped (clean checkout) | 344 passed, 1 skipped, 1 failed (see below) |
| kbuild targeted (`test_r2b1_quote_permission.py`, `test_v3a02_g06_binding.py`) | n/a | 9 passed |
| `node --check research.js` | passes | passes |

**kbuild failure, environmental.** The failure is `test_build_inputs.py::test_msbuild_evaluated_items_of_every_project_are_covered`:
MSBuild consumes `app/b1/src/*/obj/*.nuget.g.targets`. Those `obj/` files exist only because this worktree was built
in place for the .NET runs. r1 measured 342 passed on a clean checkout. The 342 earlier tests plus the 3 new ones
make 345, and the run had 344 passed and 1 failed. No code path in this branch touches MSBuild inputs.

**The 103 .NET failures are identical by test id on base and branch.**
- 99 are `MIMAMSA_TEST_DB … is required`.
- 4 are start-up tests whose expected message is not found on this host: three `RegisterStartupTests` and one
  `V3ResearchLayerStartupTests`. They also fail on base.

## 6. Assumptions (conservative and reversible)

1. **"Established" means `COMPLETE` on every completeness signal.**
   - For a C16 copy this includes the identity's `representation.completeness`. The schema reserves `COMPLETE` for
     evidenced work completeness, and the adapter never derives it from v1.
   - So no current C16 copy can be established until a producer records evidenced completeness.
   - v1 `COMPLETE` (byte completeness against a carrier) is accepted for non-C16 copies, because it is the only
     positive value v1 has.
2. **"Discovery-only" has the V3A-03 meaning.** That is no quotation **and** no whole-work inference: outcomes are
   withheld and assessments are INSUFFICIENT_INFORMATION. The brief's "no synthesis that quotes" is the narrower
   reading; the wider one was chosen as fail-closed.
3. **A conflict is only "v1 permits, identity does not".**
   - When the v1 flag already refuses, the existing `OCR_TEXT` reason is kept, so no existing reason changes.
   - The S4 audit still reports the identity counts in both directions.
4. **Refusal code names.**
   - `QUOTE_PERMISSION_CONFLICT` and `SOURCE_COMPLETENESS_NOT_ESTABLISHED` follow the `SOURCE_INCOMPLETE` /
     `TEXT_NOT_BOUND` style.
   - The new reasons are appended after `OCR_TEXT`, which keeps the r1 order unchanged.

## 7. Open items

- **DB-backed HTTP rerun.** These need the private test cluster: `V3a03IncompleteSourceHttpTests`, the Studio and
  Commander journeys, and `/api/cite`.
- **Measure B1/B8 on the real build.** Use the next S4 `G06_BINDING.json` `quote_permission`, or a read-only pass over
  the existing S4 tree (seconds; needs the coordinator's go-ahead).
- **Policy consequence for the owner.** With the route-B identities and a corpus that is `NOT_CHECKED` almost
  everywhere, the application currently offers **no** quotation and withholds whole-work inference nearly everywhere.
- **Reconciliation paths.** Lifting this needs the producer or legal side to act:
  - for B1, reconcile the v1 and identity permission flags;
  - for B8, record evidenced completeness.
  - This branch does not change either signal.
