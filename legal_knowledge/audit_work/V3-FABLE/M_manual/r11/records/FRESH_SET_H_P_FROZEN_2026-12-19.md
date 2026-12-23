# Fresh set H and P, sealed 19 December 2026 (hashes only)

**Authorship:** written by a separate AI agent, before any result from stream 5 (applicability) or stream 7 (first six).
- Built from Army Act, Army Rules and AFT Act text read through the document-text route only. The search and ask routes were never called.
- No existing sets or keys were opened.
- Fable re-verified the hashes and re-ran the checker: PASS, 207 provisions confirmed on their cited pages.
- AI-authored. This is self-audit, not independent legal verification.

**Contents:**
- 24 case studies (H) and 24 plain questions (P), with 140 issues and 207 provisions (AA 151, AR 46, AFT 10).
- 21 items turn on the personnel category of the person in question.
- Each key records that person's category and the forum.

| File | sha256 |
| --- | --- |
| FRESH_CASES_H.json | 4ce459bf023bd9da46d89dbfa46e518542a15a87a2be905b7210b9823eabca33 |
| FRESH_PLAIN_P.json | 63c7d6e53079dba135bb5d894aeb99003b069919716107b29084f6a6f83d5077 |
| FRESH_CASES_H_key.json | 19f29a0a339a24668c03df37f5ec024f412245c8aedd360cc22b75c2ec6a6078 |
| FRESH_PLAIN_P_key.json | 39bfd76765af95f1c2f430dc382881d0bb0619fb822ef01695f0a0016c627d04 |
| check_fresh_h.py | a7fe42b96d019f7e9ccc7afedf0fa2d71dab168515756c8c3cd4ce7b11c26069 |

**Use:**
- The generalisation check for stream 7 (R arms) and stream 5 (A arms). Each runs once per frozen design.
- The question-side audit of a revised person-category extractor, using questions and the person category only.
- Not shared with Opus.

**Known key limits:**
- Some anchors are cut to 8 words.
- Where a provision runs onto the next page, the key cites the page with its heading.
- The AFT Act text mentions a later reforms Act. The key records this as not held and does not state current applicability.

## Run registration (23 December 2026, before any H/P run)

**Authority:** the owner, directly in Fable's session, answering "Run the frozen candidate on the sealed H/P set?" with "Yes, run H/P".

**Arms (one run each):**
- frozen CAND-2 (FREEZE_CAND2, b12726e4…);
- the L1+F1 reference on the same binary, with Applicability and ServiceDemote unset.

Opus serves both. Logs go unread to holdback5/logs.

**Scripts, frozen before the run:**
- hp_ask.py (dd9907f4…): a sed copy of fg_ask.py, with sets H and P.
- hp_gate.py (0554db53…): a sed copy of fg_gate.py, with the same section-level crediting rule and sibling-harm groups.

**Pass rule:**
1. **No loss.** For each of H and P separately, CAND-2 must be at least the reference on:
   - keyed AA and AR provisions shown;
   - keyed provisions in the first six;
   - issues covered.
   Sibling harm must be no higher, and there must be no keyed losses. Transport errors invalidate the run.
2. **Notes safety.** Every note shown on CAND-2 is judged blind under rubric ef34625b plus A3-2, as for K/Q. False qualification must be at most 2% of noted items.
3. **Reported only, not gated:**
   - notes judged helpful;
   - the 21 category-determinative items, recording whether a note or the demotion bears on them.

**Results are reported as aggregates only.** H/P questions and keys stay unshared with Opus.

### Amendment 1 (23 December, after the first CAND-2 pass and before any H reply existed)

**What happened:**
- In the first CAND-2 pass, all 24 H case studies were rejected by the app's question limit of 3 to 1000 characters, with HTTP 400 before retrieval. H items run from 1005 to 1549 characters.
- This is a set-construction defect, Fable's. F was 690 to 977 characters and U was 449 to 667. The limit was confirmed with neutral dummy text, not set content.
- That pass produced no H replies, so no H information was seen.
- P passed normally: 24 of 24 returned HTTP 200. Those replies stand as CAND-2's single P run.

**Rule for both arms** (hp_ask2.py, df0e6cf2…):
- Questions are kept whole.
- The facts are cut back to the last sentence end, so that the facts plus the questions fit in 1000 characters.
- Facts kept: median 70%, minimum 49%.
- The same text goes to both arms, so the no-loss comparison stays like for like.

**Weaker measure:**
- The absolute H recall is now a weaker measure: some keyed details may sit in facts that were cut.
- H verdicts are therefore comparative only.

**Re-asking:**
- CAND-2 is re-asked on H only.
- The reference is asked on H and P with hp_ask2.py.
- The gate script is unchanged.

## Result (23 December): frozen CAND-2 PASSES H/P

**Runs (both on port 5397, the same binary, served by Opus; logs unread in holdback5/logs):**

| Run | Script | File | sha |
| --- | --- | --- | --- |
| CAND-2, P | hp_ask.py | hp_CAND2.json, P part | — |
| CAND-2, H | hp_ask2.py | hp_CAND2_H.json | d1c49630… |
| CAND-2, merged | — | hp_CAND2_full.json | b057cc80… |
| Reference, H and P | hp_ask2.py | hp_L1F1.json | 127f80c5… |

Every run returned 0 errors.

**1. No-loss gate (hp_gate.py 0554db53, unchanged): PASS.**

| Measure | H: CAND-2 = reference | P: CAND-2 = reference |
| --- | --- | --- |
| Keyed provisions shown | 42 of 136 | 23 of 37 |
| Keyed in the first six | 38 | 21 |
| Issues covered | 44 of 104 | 20 of 30 |
| Sibling harm | 0 | 3 |

- There were no keyed gains and no keyed losses.
- The evidence sets were identical in 48 of 48 items, and the order was identical in 45.
- **S-D reordering:** S-D moved a Navy or Air Force instrument later in three items (H13, H14, P01). In P01 this moved the Air Force Act out of the first six, with Army Regulations vol 1 taking its place.

**2. Notes safety (blind AI judgement, rubric ef34625b plus A3-2; judged_HP.json, c852a173…): PASS.**
- 110 notes were shown, 78 of them in the first six.
- **False qualification: 0 of 110**, including 0 among the 33 noted APPLICABLE items.
- 9 notes helped; 101 were true but unhelpful.
- Noted items judged MISLEADING without a note: 10 (service 4, rank 2, category 2, exception 1, proceeding 1).

**Reading:**
- On sealed data the frozen candidate generalises the K/Q finding: it is safe, it is identical in reach, and it adds a small qualification benefit.
- **The real limit is reach.** On H only 31% of keyed provisions are shown (comparative only; see amendment 1). On P the figure is 62%.
- **Status:** H/P is now consumed.
