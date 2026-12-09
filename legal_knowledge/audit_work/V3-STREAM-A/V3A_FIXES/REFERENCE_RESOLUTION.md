# V3A fix area REFERENCE_RESOLUTION: explicit statutory references (owner directive 4; V3A-10 in part)

**Fix commit:** `9bd673d2`, on branch `claude/v3-reference-resolution`, base `eb33cf5b`.
- The fix's agent could not write report files, so the coordinating session committed this file in a later commit.
- Nothing is marked closed: Codex owns the dispositions.
- Disclosure check on the fix's staged files: 16 scanned, failing 0.

**Findings addressed:**
- owner directive 4 (statutory-reference resolution and a test matrix);
- **V3A-10**, in part: provision results carry source edition, as-of state and amendment uncertainty;
- the S1 segmenter limitation: an unsplit document is shown as unsplit;
- Codex's differential cases of 2026-12-09.

## 1. Root causes (confirmed on the base)

1. **A year was read as a rule number.** `Army Rules 1954` was taken as "rule 1954", leaving only `Army` as the
   instrument. The search then fell back to ranking, which surfaced unrelated items such as `act-army-1950#s20`.
2. **Wrong-kind references were mapped silently.** With the instrument found, the provision word was ignored, so
   `Army Act 1950 rule 22` returned `act-army-1950#s22`.
3. **One instrument lookup over all leftover words.** This broke several patterns:
   - "read with" queries;
   - queries naming two instruments;
   - abbreviation-plus-number forms (`AA 69`, `AR 22`, `302 IPC`);
   - ranges, `sub-rule (2)`, `proviso to` and Roman sub-clauses.
4. **Unsplit documents looked like missing provisions.** When a document had not been split into provisions, the
   reference looked as if no such provision existed.

## 2. What changed

| File | Change |
|---|---|
| `Search/Identifiers.cs` | Parses plural forms, sub-clauses of up to 6 characters, ranges, sub-elements before or after the provision, and abbreviation-plus-number in either order. A plural "Rules"/"Regulations" followed by a year is read as a title. A capitalised provision word is never a neutral-citation court code. |
| `Search/ProvisionReferences.cs` (new) | Gives every typed reference one outcome: resolved, ambiguous (with candidates, nothing pinned) or unresolved (with a reason). Takes instrument words per reference and inherits the instrument across "read with". Wrong kind gives `kind_mismatch`, with alternatives offered only as candidates. A sub-provision or proviso resolves to the whole provision, with `sub_resolved:false`. There is no IPC↔BNS, CrPC↔BNSS or Evidence Act↔BSA mapping. |
| `Search/ProvisionIndex.cs` | Adds `Lookup()`, a catalogue of which documents have been split, ranking on topic words only, and the tiers `reference` / `reference_candidate`. |
| `Search/ProvisionSegmenter.cs` | Adds `SegmentationDiagnostics`, which explains in plain words why a document was not split. The splitting rule itself is unchanged. |
| `Identifiers/LegalIdentifierResolver.cs` | Ambiguous results now list their candidates. A typed year must match the title year, or the issue or Act-number year. A cap on extra title words stops `Air Force Rules` matching the Disposal of Private Property Rules 1953. |
| `SearchService.cs`, `Web/Api.cs`, `Web/ProvisionView.cs` | `/api/search` gains `provision_references`. **V3A-10:** every item in `provisions` and `related_provisions` carries a `qualification` block and a `role`: `resolved_reference`, `ambiguous_candidate_not_pinned`, `ranked_lead` or `related_lead_not_a_requirement`. |
| `bench/RetrievalEval/ReferenceMatrix.cs` | Builds the inventory from statute records (re-hashed against `text_sha256`; IDs, titles and numbers only) and runs the matrix over the real split. |
| test fixtures | `provision_inventory.json` (research generation `R16-mkr2c-78d21136-20261208-a291a55b`: 51 statute documents, 42 split, 3,141 provision numbers) and a 94-row generated matrix. Expected IDs come only from the inventory, never from the resolver. |

**The `qualification` block holds:**
- source document ID, title and copy sha256;
- Act number, issue and effective dates;
- the *recorded* status, its note and as-of date;
- `legal_applicability: NOT_ESTABLISHED`;
- evidence fidelity;
- `record_kind: AUTOMATED_SPLIT_NOT_VERIFIED`;
- notes on applicability and on amendments.

**Deliberately not changed:**
- the splitting rule (the first provision must be numbered 1–3; gaps over 25 are rejected);
- historical and current labels, and recorded statuses;
- the passage-tier instrument lookup;
- feature flags (the provision index stays off by default);
- related-provision linking.

## 3. Tests

The full suite was run with `dotnet test app/b1/Mimamsa.B1.slnx -c Release` on disposable databases, using the SYN
fixture site (`MIMAMSA_TEST_SITE`, `MIMAMSA_TEST_MAP`).

| Run | Result |
|---|---|
| Base `eb33cf5b` | 654/655. The one failure is `RR05`, a timing-dependent activation test; it passed in the run after the fix. |
| Fix `9bd673d2` | **763/763** (655 existing + 108 new) |
| `--filter ProvisionReference` | 108/108. The coordinator re-ran this independently: 108/108 with the SYN site set. Without `MIMAMSA_TEST_SITE`, 4 serving tests fail only because the site is not configured. |
| `RetrievalEval --reference-matrix` over the real split | 94/94 |

**Adverse rows that fail closed as expected:**

| Expected outcome | Rows |
|---|---|
| Wrong kind | AA-23, AA-24, AR-17, AF-05, NA-04, AFT-04 |
| Wrong year | AA-18, AR-18 |
| Instrument not held | AF-04, NA-06, NH-01, NH-02, REG-01, REG-02 |
| No instrument named | AA-01, AA-02, AR-04, AR-16, AMB-04 |
| Generic or several editions | AMB-01..03 |
| Held but not split | STR-01 |
| Missing from an incomplete split | CRPC-04, IEA-01, IEA-02 |
| IPC and BNS never cross-mapped | BNS-01..04, IPC-01..08, CRPC-01/02 |

The full row table is in `REFERENCE_RESOLUTION_MATRIX.md`.

## 4. Codex's differential cases

Codex's probe source was built unmodified against the base and the fix.

| Query | Base | Fix |
|---|---|---|
| `Army Rules 1954 rule 22` | not found | **found `rules-army-rules-1954#r22`** (matrix row AR-01) |
| `AR 22` | not found | **found** (AR-03) |
| `Army Act 1950 rule 22` | `act-army-1950#s22` (wrong kind) | **`kind_mismatch`**; s22 and AR r22 offered as candidates only (AA-23) |
| `rule 22 of the Army Rules`, `Army Rules rule 22` | found | found |

## 5. Corpus limits now shown instead of hidden

| State | Instruments | Reported as |
|---|---|---|
| Partly split | Evidence Act (1 unit); CrPC (147 units, last 484); Navy Regulations Parts I–IV; several AFT Rules; Finance Act 2017 | `provision_not_found` (incomplete split) |
| Not split | 2 of the 3 Army (Amendment) Act 1992 copies; Disposal of Private Property Rules 1953 (first heading is 7); BNSS, BSA and Army Act schedules; `rules-amendment-accounts-cadre-rrs` | `structure_unavailable`, with the splitter's reason |
| Not held | Air Force Rules, Navy Rules, Regulations for the Army | `instrument_not_held`, with no fallback |

## 6. Open items

- **Splitter repair.** Excerpts starting above 3, gaps over 25, the Evidence Act, CrPC and Navy Regulations. The
  rule change needs a check across the whole corpus (about a minute and under 1 GB per inventory run, plus manual
  sampling).
- **Judgement calls for review:**
  - `narrowed_by_kind` (`Army Rule 22` resolves to the Army Rules);
  - the cap on extra title words;
  - treating a capitalised name ending in Act or Rules as an instrument.
- **Passage tier.** It still does one instrument lookup per query, so a "read with" query may show a "not held" chip
  there.
- **Sub-provisions and provisos** are not split; `sub_resolved:false` is returned.
- **AMB-03** returns ambiguous with 0 candidates.
- **No HTTP-level rerun** against an installed site built from this branch yet.
