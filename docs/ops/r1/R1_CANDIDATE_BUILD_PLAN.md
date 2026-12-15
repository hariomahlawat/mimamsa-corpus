# R1 consolidated candidate build (mkr2g): plan

Date: 2026-12-15. Development-key build only; production signing stays on HOLD. Branch `claude/r1-corpus-sc1`.

## What it carries

One full-corpus generation that brings together everything qualified and checked so far, so there is no intermediate
rebuild for each increment:

| Input | Value |
|---|---|
| Spec | `app/kbuild/specs/mkr2g-0be2b74d.spec.json` (release_sequence 6, DEVELOPMENT, release `R16-mkr2g-0be2b74d-20261215-fd8e06b2`) |
| Fetch plan | `mkr2e-0be2b74d.fetch.json` (unchanged: 5,471 selected, pin `2a9eeef4`) |
| Completeness register v3.2 | `config/completeness_register.json`, pin `21b41146…`, 2,149 entries (v3's 2,247 less 98 isolated) |
| Held copies v2 | `config/held_copies.json`, pin `2440ce91…`: the 23 damaged copies + 224 general-law judgments isolated by owner decisions 2026-12-15 ("Isolate them": 106, Fable 3cc4c36b; "Isolate the 94 too": 94, Fable 5fa0874b; "Isolate the 24": 24, Fable 66ee734b; reason `HELD_NOT_MILITARY_LAW_ITEM_REVIEWED`) |
| Evidence | `config/completeness_evidence.jsonl` (`completeness_evidence` rows copied verbatim; one per entry) |
| R11 | `mimamsa_kbuild.text_layer` (commit `cf4ba262`): every page of every listed copy must be native text |

Register v3 by class: 8 Acts (`S_COMPILED_ACT_WITH_ARRANGEMENT`, qualified by both CQ-1 and Fable SC-2), 1,676
`J_JUDGMENT_PAGE_I_OF_N` (CQ-1 / Fable SC-1), 39 `J_JUDGMENT_PAGE_I_OF_N_UNLABELLED_COVER` (SC-1b), 524
`W_SIGNED_WHOLE_FILE` (SC-4; certificate chain, revocation and signing time NOT validated; flagged for Codex).

Not included: SC-3 (165 SC law reports, end-anchor weakness), SC-5 (provisional), Acts beyond the eight,
Army Rules 1954 (PARTIAL_EXTRACT, pending decision PD-R1-EXTRACT-QUOTING), anything Fable withdrew (correction1).

## Checks already done (read-only, against the mkr2e generation `B-20261210-mkr2e-0be2b74d`)

- R1/R3 for all 2,247: same original sha, bytes, page_count; not truncated, held, restricted or staged.
- R2: the served `text_sha256` equals the qualified `derived_text_sha256` for every entry; text method `pdf_text`.
- R11 on the real originals, every page (after Fable review 3c5c82bf: zero-opacity and white text count as hidden; untraced
  extracted text is UNDETERMINED): 2,245 NATIVE_TEXT; 2 J&K copies (hc-jkl-2026-wp-c-1082 and -1087, zero-opacity text on
  page 1) are OCR_LAYER and will stay discovery-only; the copy Fable withdrew is detected as OCR_LAYER (pages 1-2).
- Focused tests: `test_r11_text_layer` + `test_cq1_completeness_register`, 47 passed; mkr2g dry run `spec_issues []`.

## Sequence

1. Let mkr2f (68-entry register, running since 09:50) finish. Do not stop it. Check: S2 `completeness_established` 68,
   only those 68 documents differ from mkr2e, S9 PASS. It validates the CQ-1 wiring at full scale; it is not the
   candidate and is not imported for release.
2. Preconditions for mkr2g: clean checkout of `claude/r1-corpus-sc1` at the planned head; no web server or LLM running;
   one heavy job only. RAM guard (adaptive, owner 2026-12-13): free RAM >= observed peak 2.84 GiB + 1 GiB.
   Disk guard: observed final tree 13.3 GB + 5 GB floor = 19 GB free on C: (after mkr2f, about 24 GB is expected).
3. Build: `c16_mkr1_run.py --name mkr2g --spec ...mkr2g... --fetch-plan ...mkr2e... --out-root C:\Mimamsa-Build\v3r2_mkr2g
   --hf-cache C:\Mimamsa-Build\v3mkr2\cache --dev-key <dev key> --evidence <SCRATCH>\mkr2g\evidence`. About 95 min.
4. Post-build acceptance (from the build's own reports, no new test programme):
   - S2 `held` lists 247 copies (23 + the 224 isolated, each with its reason), `held_register.not_matched` = [];
   - S2 `completeness_register.applied` + `not_applied` = 2,149; every `not_applied` has a reason; expected R11 refusals exactly the 2 J&K copies above;
   - `completeness_register_text_layer` lists exactly the R11 refusals;
   - documents.jsonl: `COMPLETE` count = applied; every other record byte-identical to mkr2e;
   - S9 PASS.
5. Import into a NEW isolated site (`<SCRATCH>\r1-candidate\site`), never an existing site. M1 counts: quotable =
   applied copies that also pass G06 binding and the OCR rule; zero quotable outside the register; record any
   C16-governed copies that stay non-quotable (identity L2-L4 not yet written) as expected.
6. App on the candidate site: Ask flow shows Quotation items for qualified documents; discovery-only elsewhere.
7. Rebuild the R1 application package from the R1 app head; M5 end-to-end on the package with the candidate site; M6
   RC record (development-signed). Production signing remains an owner decision.

## Known gaps carried into the candidate

- C16-governed copies: identity links L2-L4 are not written by this register, so they stay non-quotable.
- OCR labels: the app's OCR refusal still keys on `text_method`; R11 covers only register copies. Copies outside the
  register are discovery-only, so the gap has no effect in this candidate.
- Agent selection quality with the 1.7B model is weak (disclosed in the app); one 16-minute outlier is undiagnosed.
