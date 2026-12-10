# V3A fixes, package R2-B2: soft masks fail closed (V3A-14 follow-up, owner decision B2)

Status: code and tests on branch `claude/v3-r2-b2-softmask` (base `305d045b`), local, not pushed. No evidence was
regenerated, no HF write, no corpus-scale run. Nothing under `V3-INDEPENDENT-ASSURANCE/` and no contract file was
changed. Closure stays with Codex.

Owner decision B2 (2026-12-10): "Fail closed where the soft-mask contribution is not independently bound. Measure the
affected population before regenerating the relevant evidence."

## 1. Choice: refuse (not bind)

Binding the mask (hashing its decoded samples into the fact) was not chosen. Under contract 2.1 the G07 receipt
carries one `image_sha256` per listed image, and the producer hashes only the colour samples (PyMuPDF `extract_image`,
which ignores an SMask without /Matte). A site-side mask hash would have nothing in the receipt to be compared with,
so it could not bind anything without a contract 2.2 rule and a producer change. Default applied: **refuse**.

## 2. What changed

`app/importer/mimamsa_importer/pdf_images.py`
- `check_class`: an image XObject with an /SMask **without** /Matte now raises `SMASK_NOT_BOUND` (before: accepted,
  colour-only binding). /Matte keeps `SMASK_MATTE`; non-image SMask keeps `SMASK_INVALID`. An /SMask reference to a
  missing object is now `SMASK_INVALID` from `check_class` (before: refused later in `_image_bytes`, mislabelled
  `SMASK_MATTE`; the outcome, no fact, is unchanged). Applies to every filter, JPEG included.
- Render census: tracks the graphics-state soft mask. `gs` with an ExtGState whose /SMask is not /None puts a soft
  mask in force (saved/restored by `q`/`Q`, inherited by forms drawn in that state); an unresolvable or malformed
  /SMask value counts as in force (fail closed); an unknown ExtGState name or one without /SMask changes nothing.
  Every image occurrence records `gs_smask`; `analyse` reports `GSTATE_SMASK_NOT_BOUND` for any image painted with a
  soft mask in force. Reason: such an image's rendered result also depends on a soft mask that nothing binds. (Images
  painted *inside* a soft-mask group were already refused, `IMAGE_IN_SOFTMASK_GROUP`.)
- `REASON_CODES`: 31 -> 33 (`SMASK_NOT_BOUND`, `GSTATE_SMASK_NOT_BOUND`). The coordinator's brief said 27 codes; the
  base module at `305d045b` actually declares 31. The importer reports them as `C16_IMAGE_CLASS_<code>` (no c16 change
  needed).
- `census_summary`: adds `smask_draws` and `gstate_smask_draws` (the old `masked_draws` is kept).

`legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp1_empty_list_corpus_audit.py`: soft-mask population fields (section 4).
`legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp1_fixture_oracle.py`: also computes the PyMuPDF/Poppler oracle
for `MIXED_SMASK` and `MIXED_OBJSTM`.

Not changed: the contract and receipt schema, the producer, c16, membership walk and byte reproduction (every pinned
oracle hash is unchanged), Codex's files.

## 3. Tests

`app/importer/tests/test_c16_pdf_images.py` (Claude's WP-1 test module; Codex's oracles and adverse cases untouched):
- The pinned WP-1 fixture `MIXED` had object 16 carry `/SMask 17 0 R`. It is now built without that entry (`MIXED`),
  and the former bytes are kept as `MIXED_SMASK` (verified byte-identical to the base `MIXED`, and `matte_pdf()` and
  the object-stream variant byte-identical to the base ones). `H`, `ORDER_MIXED` unchanged. Independent oracle rerun
  (`wp1_fixture_oracle.py`, PyMuPDF 1.26.6 / MuPDF 1.26.11, Poppler): `MIXED`, `MIXED_SMASK` and `MIXED_OBJSTM` all
  give exactly `oracle(ORDER_MIXED)`; all `MEMBERSHIP_ORACLE`, `PRODUCER_HASHES` and new refused-hash entries agree.
- Changed expectations (B2): `JPEG + SMask without Matte` -> `SMASK_NOT_BOUND`, no fact (its producer hash moved to
  `PRODUCER_HASHES_REFUSED_B2`, still pinned); `test_jpeg_masks_are_checked_before_the_jpeg_return` updated.
- New adverse (no fact, with reason): `MIXED_SMASK` (fail-closed list, receipt `C16_RECEIPT_UNVERIFIABLE`), Flate +
  SMask without Matte, JPEG + SMask without Matte (empty declared list -> `C16_IMAGE_CLASS_SMASK_NOT_BOUND` +
  `C16_IMAGE_EMPTY_LIST_CONTRADICTED`), image under a `gs` soft mask, `gs` soft mask in force on a form's image,
  unresolvable ExtGState /SMask, dangling /SMask reference (`SMASK_INVALID`).
- New positive controls: `gs` soft mask ended by `Q`, reset by `/SMask /None`, ExtGState with only `/ca` - all give
  the producer hash; refused cases give exactly the unmasked image's producer hash in the oracle (refusal is a binding
  decision, not a reproduction failure).

| Run (venv CPython 3.13, zlib 1.3.1; `python -B -m pytest -p no:cacheprovider -q`) | Base `305d045b` | Branch |
|---|---|---|
| importer `app/importer/tests` | 453 passed | 479 passed (453 + 26 new) |
| `tests/test_c16_pdf_images.py` | 139 passed | 165 passed |
| branch `test_c16_pdf_images.py` against the base module | - | 18 failed, 147 passed (the B2 tests) |

Codex's `jpeg_mask()` via `wp1_codex_repro.py` (read-only `git show 97af4ec9`), base and branch identical: plain JPEG
site hash = producer; JPEG+SMask+/Matte no fact; JPEG+colour-key no fact. Codex's synthetic (drawn twice, declared
`[]`): unchanged (`C16_IMAGE_EMPTY_LIST_CONTRADICTED`, 1 occurrence). Codex's cases contain no SMask-without-/Matte case.

## 4. Measurement (owner: measure before regenerating) - NOT run

**What committed evidence already shows (light reads only):** not enough for an exact count.
- `WP1/WP1_REPORT.md` (P1b pilot = the 1,069 eligible copies: 662 empty lists, 406 SITE_VERIFIED, 1 /Matte): 55
  *Flate* images with an SMask among 1,293 PNG-hashed images. That is an image count, not a copy count, and JPEG +
  SMask was not counted separately (1,742 JPEGs total). `WP1_P1B_RESULTS.json` has per-copy image counts only.
- No committed per-copy census exists: the V3A-01 corpus audit (WP1_IMAGE_OCCURRENCE.md section 5) was prepared but
  never run; `D3_SUCCESSOR_R2.md` records served counts (1,068 of 1,069), not mask classes.
- Graphics-state soft masks: nothing committed counts them.
- So: at least 1 served copy is affected (55 SMask images exist among the 406), at most 406 of the served DECLARED
  copies; the exact number needs the audit below.

**Prepared run (scheduled window).** `<SCRATCH>` outside the repo; `<BUILD>` the corrected-r3 build used by the
V3A-01 plan (same originals and declared lists as the D-3 successor generation, which changed only G06 bindings:
"0 decisions changed").
```
git -C <REPO> show 305d045b:app/importer/mimamsa_importer/pdf_images.py > <SCRATCH>/pdf_images_305d045b.py
python -I <REPO>/legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp1_empty_list_corpus_audit.py --plan --build <BUILD> --repo <REPO>
python -I <REPO>/legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp1_empty_list_corpus_audit.py --run --build <BUILD> --repo <REPO> \
    --out <SCRATCH>/wp1-b2-audit --workers 4 --timeout 300 --population BOTH --base-pdf-images <SCRATCH>/pdf_images_305d045b.py
```
`<REPO>` = this branch. Inputs: `S8/bundle/corpus-v2/identities.jsonl`, `S5/site/generations/*/c16/verdicts.json`,
`S8/bundle/originals/<sha256>.pdf` (EMPTY 662 served copies, 21.9 MB; DECLARED 925 copies, 502.8 MB). Output:
`<SCRATCH>/wp1-b2-audit/copies.jsonl` and `summary.json` (counts, hashes, reason codes; under 5 MB). Estimate: as the
V3A-01 plan, 15-40 min wall on 4 workers, about 1 GB RAM per worker (4 GB total), plus at most one extra pre-B2
analysis per copy that carries a B2 reason (bounded by the DECLARED hashing time again, so up to about +20 min).
Read-only on the build; must not overlap a Codex run on the same tree. Free-disk floors are unaffected.

New fields: per copy `b2.reasons`, `b2.only_b2_reasons`, `b2.image_classes` (distinct listed images by `check_class`
code, `SMASK_NOT_BOUND` = soft mask without /Matte), `b2.smask_draws`, `b2.gstate_smask_draws`, and with
`--base-pdf-images`: `b2.pre_b2_reasons`, `b2.pre_b2_hashes_equal_declared`, `b2.b2_newly_refused`. Summary:
`<POP>:b2_copies_SMASK_NOT_BOUND`, `<POP>:b2_copies_GSTATE_SMASK_NOT_BOUND`, `<POP>:b2_copies_only_b2_reasons`,
`<POP>:b2_copies_newly_refused` (the exact number of copies that were SITE_VERIFIED before B2 and are not now),
`<POP>:b2_images_SMASK_NOT_BOUND`, `<POP>:b2_draws_image_smask`, `<POP>:b2_draws_gstate_smask`. Smoke-tested on
synthetic PDFs only (`MIXED_SMASK`, a `gs` soft-mask PDF: newly refused true; `MIXED`: no B2 reason).

## 5. Which published artefacts would change, and when

- Under refusal, **no producer artefact is wrong**: the D-3 successor generation `CG-20261209-streama-c14-ae63b116`
  (identities' `embedded_images`, the G07 receipts, HF `stream-a-mkr2`) still states truthfully what the producer
  hashed. B2 changes only the site's verdict: affected copies become `C16_RECEIPT_UNVERIFIABLE` plus
  `C16_IMAGE_CLASS_SMASK_NOT_BOUND` / `..._GSTATE_SMASK_NOT_BOUND` and are not served. Nothing on HF needs rewriting.
- Records whose served counts become stale once an importer with B2 is adopted (re-measure, not regenerate):
  `D3_SUCCESSOR_R2.md` ("1,068 served"), `WP1/WP1_REPORT.md` / `WP1_P1B_RESULTS.json` (406 SITE_VERIFIED),
  `P2/mkr2/corrected/MKR2_CORRECTED_BUILD_RECORD.md`. They drop by `DECLARED:b2_copies_newly_refused`.
- Regeneration of the D-3 generation's image facts for the 1,069 copies is needed **only if** the owner wants the
  affected copies served again: that requires a contract 2.2 rule binding the mask (e.g. a separate mask hash per
  occurrence), a producer change emitting it, and a successor generation for exactly the copies with
  `b2_newly_refused = true` (plus any `GSTATE` cases). If that count is 0, nothing needs regenerating.
- EMPTY-list copies: a copy whose PDF lists or paints any image is already quarantined by V3A-01
  (`C16_IMAGE_EMPTY_LIST_CONTRADICTED`); B2 only adds a class code there, no change to served state.

## 6. Assumptions and open items

1. Graphics-state soft masks are inside B2's scope ("any image whose rendered result depends on a soft mask"); kept
   as a separate code so the audit can show their effect apart. If the owner wants only the image /SMask rule, the
   `gs` tracking can be dropped without touching the rest.
2. The `gs` tracking is strict on the census surfaces it already reads (page, forms, annotation appearances, patterns,
   Type 3 glyphs, soft-mask groups start with no mask in force; images there were already refused unless listed).
   Text-render clipping, transparency group knockout and blend modes are not soft masks and are out of scope.
3. The /SMask-to-missing-object case is relabelled `SMASK_INVALID`; outcome unchanged (no fact before and after).
4. Exact counts await the scheduled audit (section 4). Owner decision on any mask binding (contract 2.2) stays open.
5. `WP1_IMAGE_OCCURRENCE.md` section 1 and residual 1 ("soft mask without /Matte stays accepted") are superseded by
   this record; that file is left as the historical record of V3A-14.
