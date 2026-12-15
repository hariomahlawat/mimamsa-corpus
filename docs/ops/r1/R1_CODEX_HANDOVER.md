# Release 1 candidate: focused handover to Codex (15 Dec 2026)

This is a handover for review. It grants and requests no approval. Production signing, merges to `main`, legal-authority
promotion and HF modifications stay reserved to the owner.

## 1. Branches and what to review

| Branch | Head | Contents | Review focus |
| --- | --- | --- | --- |
| `claude/r1-corpus-sc1` | `31f96492` | Completeness register v3.2 (2,149); R11 every-page text-layer check; held copies v2 (247); mkr2g spec | R11 rule and its fail-closed paths (`mimamsa_kbuild/text_layer.py`, `real_corpus.py` S2 block); the isolation entries' evidence |
| `claude/r1-ai-research` | see the RC record | Agent statute lane, named-instrument preference, planner prompt, model time budget, quotable label, exact-span reader, narrow Ask layout, release notes r3 | `SearchService.AgentCandidates` and `NamedInstrument` (agent only; search responses unchanged); the claim verifier is unchanged |

## 2. Corpus generation (frozen by owner decision)

- `R16-mkr2g-0be2b74d-20261215-21b41146`, development-signed, S9 VERIFIED.
- Diff against mkr2e:
  - 224 documents removed (the isolated judgments; the 23 damaged copies were already absent);
  - 2,147 changed only in `source_copy.completeness`;
  - nothing else changed.
- Build evidence: `<SCRATCH>\mkr2g\evidence`. An aborted first run is preserved as
  `<BUILD>\v3r2_mkr2g_aborted1`: it was stopped at S5 by owner decision to add the 24, and it is not a result.

## 3. Points that need Codex specifically

1. **SC-4 signed whole-file copies (517 in v3.2):** signature chain, revocation and signing time are not validated. The
   rule relies on whole-file coverage only.
2. **C16 identity completeness (L2):**
   - 128 register-complete governed copies have identity completeness `NOT_CHECKED`, so they are not quotable;
   - updating the identity layer is a governed change, queued for R1.1.
3. **74 High Court judgments withheld at import** (`C16_SERVED_TEXT_NOT_G06_BOUND`):
   - 14 of them are register-complete;
   - the withholding is fail-closed and appears to be pre-existing (inferred from counts);
   - the binding repair is queued for R1.1.
4. **Provision-level quoting** (Fable increment 4) and the **three preliminary copies** (IPC, Evidence Act, Pension
   Regulations Part I) stay with Codex and the owner. They are not applied.
5. **The Install phase** (virtual service accounts, ACLs, firewall) needs an isolated host (PD-R1-B5-HOST). It was not
   run.

## 4. Verification done for this candidate (details in the RC record)

- **Corpus:**
  - S2: register applied 2,147, refused 2 (R11: the J&K pair), held 247 of 247 matched;
  - S9 VERIFIED;
  - import verified 5,138 documents with none refused.
- **Quotation counts on the served site:** 2,005 quotable, 3,128 discovery-only, reconciled in release notes §4.
- **AI research:**
  - local model, six reference questions, all PASS, no abstentions;
  - every item is a verifier-issued quotation or labelled discovery.
- **Browser:**
  - Ask → reader with the exact quoted span marked;
  - 1366 px and 1024 px layouts;
  - direct document URL loads without a script error.
- **Unit tests:** focused ResearchAgent, Provision and SearchService tests, 155 of 155 on a fixture site built from the
  dev fixture (not the holdout).
- **Package:** built and verified; ran from the package against the candidate site.
- **Backup, restore and rollback:** the S3-C restore journey on test data, ok, 133 of 133 checks.

## 5. Not done, by instruction or by gate

- Production signing: on HOLD.
- Merge to `main`, PR #101: not merged.
- Protected evaluation and holdouts: not accessed.
- No soak or extended model experimentation.
- No further full corpus rebuild.

## 6. RC-2 addendum: focused acceptance scope (15 Dec 2026)

RC-2 is RC-1 plus a corrective cycle that followed Fable's browser evaluation. The corpus is unchanged. Diff to review:
`git diff r1-rc1-app..<RC-2 commit> -- app/b1`. Please review only the following.

1. **`SearchService.AgentCandidates`.**
   - Interleaving: when no instrument is named, statute-lane and plain candidates alternate, plain first.
   - `GeneralCode` ordering puts the general criminal codes after service law.
   - `ServiceCues` maps service nouns and procedure names to an instrument.
   - `NamedInstrument(out explicitName)`: only an explicit name puts the lane first.
   - Check: these are ordering aids only. Every candidate still passes the caller's `Admit`, and the claim verifier is
     unchanged.
2. **Search identifier scoping.** In `SearchService`, a Rule or Regulation provision word adds that kind word to
   `ResolveInstrument` when the typed words name no kind. It falls back to the old resolution when the result is NotHeld.
3. **`DocumentRecord.IsStatute`.** Tribunal and court orders are excluded; this removes 604 AFT orders from the statute
   paths: search scoping, the statute lists and the provision index.
4. **`DocumentRecord.CleanTitle`.** Applied at load: it strips internal acquisition labels and replaces the untitled
   placeholder. The records and hashes are unchanged.
5. **`SearchService.NotHeldInstruments`.** A new `not_held` field in the Ask response, for display only.
6. **Commander `discovery_excerpt` (`Api.Workspace.ProvisionDto`).** Shown only when `!QuotingPermitted &&
   AgentDiscoveryAllowed(d)`, which is the existing Ask rule. Please confirm this matches the owner-approved discovery
   policy.
7. **UI only:** `assistant.js`, `pages.js`, `workspace.js`, `research.js`, `ui.js`, `app.js` and `app.css`.

Tests: 239 of 239 focused tests, including the new `R1EvaluationFixTests`. Fable's re-test results are in the register.
The package and its hash are in `<SCRATCH>\r1-rc\RC2_PACKAGE.json`.

### RC-3 delta (review together with §6)

`git diff 2f181044..13767a33 -- app/b1`:
- **`AgentCandidates(query, k, admit, question)`:** the service cue and any criminal-code mention are read from the
  user's question. Under a service cue, the general codes leave the statute lane and go last in the plain ranking. A
  code mention (`CodeMention`) switches this off. Every candidate still passes `Admit`.
- **`ServiceCues`:** more rank words.
- **CSS:** the Evidence panel gets its own column at 1280–1599 px.
- **UI:** label wording and focus after Esc.

The current candidate package is `pkg-13767a33`; `<SCRATCH>\r1-rc\RC3_PACKAGE.json` records it.
