# Leak-check indexes: fourth rebuild, verified Gazette pages (PD-MIML-02). PREPARED, NOT RUN

**Why.** exp18 found 53 vision-corrected pages of eight Army Rules Gazette notifications whose clean text trips the MIML
release gate (MANUAL_SHINGLE): the Manual reproduces the same rules. Those pages are held on the uncorrected (garbled)
text. The pages are listed in `PAGES_PD_MIML_02.json`:

| Notification | Pages |
| --- | --- |
| S.R.O. 484/1954 | 35 |
| S.R.O. 17(E)/1993 | 10 |
| S.R.O. 188/1979 | 3 |
| S.R.O. 205/1961, 215/1965, 246/1982, 169/1987, 332/1989 | 1 each |

**Owner decision, 18 Dec 2026 evening (PD-MIML-02, approved):** "Independently verified Gazette wording may be included in
the public inventory, even where identical wording appears in MIML. Public statutory material does not become restricted
merely because a textbook reproduces it. Establish independent Gazette provenance and retain page-level evidence.
Preserve all existing protections against disclosure of genuinely restricted Manual content."

**Gazette provenance.** All eight source copies are archive.org scans of the Gazette of India, Central (the
`in.gazette.central.*` collection), pinned by sha256 in the corpus. The wording therefore comes from the Gazette itself,
independently of the Manual.

**Status: not verified.**
- All 53 transcriptions are `CLAUDE_VISION_TRANSCRIPTION`, `NOT_INDEPENDENTLY_VERIFIED`.
- Astra's Batch 001 stage 1 read 37 rows of the 1954 notification and left all of them UNRESOLVED.
- A blind verification batch for these pages (Batch 004) was requested from Fable on 18 Dec.

**Procedure once Batch 004 returns:**
1. Map Astra's findings to PROPOSED corrections with `tools/corrections/astra_findings.py map`.
2. Approve them with `astra_findings.py approve`, an attributable step that records who approved and on what basis.
3. Run `leak_index_r7.py candidate`. It keeps the r6 list (8,512 rows, `c533bfbd…`) unchanged. It adds one
   `GAZETTE_VERIFIED_PAGE_TEXT` row per page that satisfies every one of these conditions:
   - it is on the PD-MIML-02 list;
   - it comes from a Gazette notification copy;
   - it has exactly one live APPROVED entry;
   - that entry is independently verified and cites Batch 004;
   - its text hashes to the pinned value.

   Each row's provenance records the source URL, the copy sha256, the PDF page, the correction id, the verification
   batch and the approval. Every page that is not added is listed with its reason.
4. Run `leak_index_r7.py preserve`, which copies the current indexes with tag `2026-12-18-r6` and checks the hashes.
5. Rebuild both indexes with the unmodified repository tools and re-pin `config/miml/index_pins.json`.
6. Run the pinned reconcile. Page rows fall outside the corpus-text scope and are counted as `not_in_scope`.
7. Restore the corrections in a later experiment build and confirm the gate passes on exactly these pages.

**Unchanged:** the gate, the eligibility rule, the allow-list, the 40-word limit and the restricted register. No Manual
wording is read into, or written to, this repository.
