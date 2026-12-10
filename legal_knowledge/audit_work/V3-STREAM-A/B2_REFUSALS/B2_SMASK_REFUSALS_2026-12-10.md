# B2 soft-mask refusals: the 22 copies (2026-12-10)

Owner instruction (2026-12-10): record the 22 additional soft-mask refusals separately, preserving their source evidence
and future recovery pathway. This record changes nothing; it lists what owner decision B2 ("Fail closed where the
soft-mask contribution is not independently bound") refuses.

## Population

- **22 copies**: 21 Delhi High Court, 1 Punjab and Haryana High Court. All are PDF originals with a non-empty declared
  embedded-image list.
- Every one was **served before B2**: the pre-B2 site's image hashes equalled the declared list, so G07 was SITE_VERIFIED.
- Under B2, each is refused with `SMASK_NOT_BOUND` (importer code `C16_IMAGE_CLASS_SMASK_NOT_BOUND`): at least one listed
  image carries a soft mask without `/Matte`, which the G07 receipt does not bind.
- For all 22 the B2 code is the **only** reason. They have no other image-account or source issue.
- Graphics-state soft masks: 0 in this population.
- The EMPTY-list population is unaffected.
- Per copy, in `B2_SMASK_REFUSALS_2026-12-10.jsonl` (sha256 `459e3b167774a9bc5eabbd6b96493ee0c3efa415eb0e489693ae885b0a32033e`):
  - `doc_id`, the source copy's sha256 (re-verified), bytes and pages;
  - pre- and post-B2 reasons, and the image classes;
  - image-soft-mask draws, graphics-state soft-mask draws and the declared image count;
  - the Poppler census.
  - It holds no text.

## Source evidence

| Item | Value |
|---|---|
| Audit | `V3A_FIXES/wp1_empty_list_corpus_audit.py --run --population BOTH --workers 2`, Stage 1 step 2, 2026-12-10 11:20 IST |
| Code | `claude/v3-stage1-mkr2d` `cec3d57c` (base r2 `32703e75`, B2 importer). The pre-B2 comparison module is `app/importer/mimamsa_importer/pdf_images.py` at `305d045b` |
| Release tree measured | mkr2c corrected-r3 build `B-20261208-mkr2c-78d21136`: originals from its signed bundle, served state from its S5 site verdicts |
| Audit output (local, `<SCRATCH>/v3r2_stage1/wp1-b2-audit/`) | `copies.jsonl` sha256 `a4d298a544c63eaa3e34016c62facb57188898f7e944ce337db93286bff952e2`; `summary.json` sha256 `8a9fd23f5d6e21919364fd85721f724853e491bd0963a0816f7b30f0b3e73f5b` |
| Summary counts | DECLARED: `b2_copies_newly_refused` 22, `b2_copies_only_b2_reasons` 22, `b2_draws_image_smask` 57, `b2_draws_gstate_smask` 0. EMPTY: 0 newly refused |
| Originals | Preserved, unchanged, in the corpus and the HF canonical pin. B2 changes only the site's served state, never the source copy |

## Future recovery pathway

These copies stay refused, discovery-only for image facts and not served, until the soft mask is bound. Per
`V3A_FIXES/R2_B2_SOFTMASK.md` §1 and §5, recovery requires all of the following:

1. **Contract 2.2 rule:** bind the mask, for example a separate decoded-mask hash for each image occurrence carrying `/SMask`
   without `/Matte`. This is an owner and Codex contract decision.
2. **Producer change:** emit that mask hash in the G07 image facts. Today PyMuPDF `extract_image` hashes colour samples only.
3. **Successor generation for exactly these 22 copies:** a regenerated G07 receipt, through the D-3 successor process, with HF
   writes versioned on `stream-a-mkr2`.
4. **Site re-verification:** the importer recomputes the mask hash and compares it. Only then is G07 SITE_VERIFIED again.
5. **Codex acceptance** of the rule, the producer change and the regenerated copies, with planted negatives.

Nothing in this pathway is started or authorised by this record. Until it completes, the copies' text remains subject to
the other gates (B1/B8 quotation rules, completeness).
