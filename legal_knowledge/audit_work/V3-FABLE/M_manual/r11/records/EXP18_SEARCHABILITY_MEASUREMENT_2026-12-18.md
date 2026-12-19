# exp18 searchability measurement (directive section 14), 18 December 2026

Fable ran the two frozen probe sets itself against 5396 (baseline) and 5399 (exp18 r3, a development build marked EXPERIMENT). The results match those Opus Engineering reported independently. Only searchability is measured here, not answer correctness. The probes are mechanically generated single tokens; they are not questions and not formal acceptance material.

## Probe sets (frozen before exp18 served)

- **Set 1:** 126 LOST and 150 CONTROL probes from scanned judgment pages. Almost all fall on C16-governed documents, which exp18 leaves untouched.
- **Set 2:** 258 LOST and 150 CONTROL probes, restricted to the 490 pages exp18 corrects. These are Gazette notifications, Entitlement Rules and Delhi and J&K High Court judgments.

How the probes are defined:

- **LOST probe:** a token that both the vision transcription and Tesseract read on the page, but that the stored text of the whole document lacks.
- **CONTROL probe:** a rare token present in all three.
- **A hit:** the right page appears among the first 25 search passages.

## Results (right page in the top 25)

| Set | Probes | 5396 | 5399 | Gained | Lost |
| --- | --- | --- | --- | --- | --- |
| 2 | LOST, 258 | 17 | 191 | 174 | 0 |
| 2 | CONTROL, 150 | 82 | 78 | 3 | 7 |
| 1, applied pages | LOST, 3 | 0 | 0 | 0 | 0 |
| 1, not applied | LOST, 123 | 1 | 1 | 0 | 0 |
| 1, applied pages | CONTROL, 18 | 4 | 5 | 1 | 0 |
| 1, not applied | CONTROL, 132 | 71 | 71 | 0 | 0 |

Applied versus not applied, counted at document level: the not-applied part of Set 1 is unchanged, which shows the build is otherwise stable. 13 Set 2 probes fall on pages that the MIML gate later excluded from exp18 (6 LOST and 7 CONTROL); their page hits are unchanged.

## Findings

1. **Demonstrated.** On the corrected pages, text that was missing becomes findable: 17 of 258 rises to 191 of 258 (7% to 74%), with no LOST probe lost.
2. **Demonstrated, a small regression.** CONTROL page hits fall from 82 to 78, with 7 lost and 3 gained. Opus's analysis:
   - search ranks by BM25 alone;
   - vision transcriptions carry fewer paragraph breaks, so passages on the corrected pages grow (mean 557 characters before, 640 after);
   - longer passages lose ties with shorter ones.

   The proposed remedy is a passage-length cap or keeping paragraph breaks. It should be a separate controlled experiment.
3. **Remaining LOST misses on applied pages: 61.**
   - **51 ranking.** The term is in the served text, but the page ranks below 25. The probes are chosen to be rare among vision-transcribed documents, not across the whole corpus.
   - **10 not in the served text.** Several are probe artefacts: parts of words split at line ends ("crosse", "finement") and printed page numbers. One is a printed misspelling kept as printed. The rest are not yet examined.
4. Set 1 needs exp18b, which covers the C16 documents.

## exp18b (C16 documents corrected; port 5398), measured by Fable on 19 December

exp18b adds the 1,540 corrected pages of the 196 C16-governed copies, mostly from AFT Guwahati. Those copies are served as EXPERIMENT_UNVERIFIED with quoting disabled.

Set 1:

| Probes | 5399 | 5398 | Gained | Lost |
| --- | --- | --- | --- | --- |
| LOST, 126 | page 1 | page 78 | 77 | 0 |
| CONTROL, 150 | page 76 | page 73 | 4 | 7 |

Opus reports Set 2 on 5398 as identical to 5399.

Of the 48 LOST misses that remain, 46 are pages ranked below 25 although the search returned 25 passages. The control losses show the same passage-length ranking effect as exp18. This is the case for the passage-split experiment (exp18c), which is to be judged on both sets, LOST and CONTROL together.

**Combined result.** Across both builds, 269 of 384 terms that were unfindable become findable at page level, up from 18. The cost is a loss of 7 control hits in each set.

## exp18c (exp18b plus passages split at about 1,000 characters; port 5397), measured by Fable on 19 December

| Set | Probes | exp18b (5398) | exp18c (5397) |
| --- | --- | --- | --- |
| 1 | LOST | 78 | 82 |
| 1 | CONTROL | 73 | 76 |
| 2 | LOST | 191 | 190 |
| 2 | CONTROL | 78 | 78 |

All counts are page hits. They match Opus's run.

The passage split is a partial remedy only. Set 2 CONTROL stays below the baseline's 82. The likely remaining cause is BM25 length normalisation. Any change to it affects ranking across the whole corpus, so it must be judged on development question sets as well as on these probes (see below).

## BM25 b grid on exp18c (pre-registered in PR 164; development sets only), 19 December

- **Rule, fixed in advance:** adopt a value of b only if both conditions hold:
  - no development set is worse than mkr3d;
  - both CONTROL probe sets are at or above mkr3d.

  Among the values that pass, the largest LOST gain wins.
- **Development sets:** fresh-60 (Y, 70 expected provisions) and QUESTIONS_M (61). Formal acceptance sets were not run.
- **Scorer:** `devret.py`. It counts an expected Army Act or Army Rules provision as found when a passage from its page is in the top 10 or top 25.

| Point | Y prov@10 / @25 | M prov@10 / @25 | Set 1 LOST / CONTROL (page) | Set 2 LOST / CONTROL (page) |
| --- | --- | --- | --- | --- |
| mkr3d (5396) | 9 / 16 | 24 / 39 | 1 / 75 | 17 / 82 |
| exp18c, b 0.75 | 7 / 16 | 21 / 36 | 82 / 76 | 190 / 78 |
| exp18c, b 0.6 | 8 / 16 | 21 / 38 | 81 / 76 | 190 / 77 |
| exp18c, b 0.5 | 8 / 16 | 21 / 38 | 81 / 76 | 190 / 77 |
| exp18c, b 0.4 | 9 / 16 | 21 / 40 | 80 / 78 | 190 / 78 |

**Result: no b is adopted.** Set 2 CONTROL stays below 82 at every point, and M@10 stays below mkr3d (21 against 24). Lowering b partly recovers M@25 and Y@10, but does not restore the baseline.

**Cause separated (exp18b, b 0.75, port 5398).** On both development sets, exp18b scores the same as mkr3d:

| Build | Y prov@10 / @25 | M prov@10 / @25 |
| --- | --- | --- |
| mkr3d | 9 / 16 | 24 / 39 |
| exp18b | 9 / 16 | 24 / 39 |

Only one provision's rank moves between the two, from 24 to 25. So:

- The corrected text costs nothing on the development questions.
- The loss seen with exp18c comes from the global passage split. For example, r.30 and r.116 drop out of the top 25 only in exp18c.

**Recommendation.** Keep the exp18b design: corrected text, standard passages, b 0.75. Treat the small Set 2 CONTROL dip (82 to 78) separately, by remedies limited to the transcribed pages:

- keep paragraph breaks in the transcriptions;
- or split passages only on corrected pages, leaving native-text passages unchanged.

Judge any such remedy by the same rule.

## exp18d (exp18b plus 1,000-character split on corrected pages only; port 5397), 19 December

| Build | Y prov@10 / @25 | M prov@10 / @25 | Set 1 LOST / CONTROL | Set 2 LOST / CONTROL |
| --- | --- | --- | --- | --- |
| mkr3d | 9 / 16 | 24 / 39 | 1 / 75 | 17 / 82 |
| exp18b | 9 / 16 | 24 / 39 | 78 / 73 | 191 / 78 |
| exp18d | 9 / 16 | 24 / 38 | 82 / 78 | 191 / 79 |

Probe counts are page hits; my run matches Opus's.

**Verdict under the pre-registered rule: fails, narrowly.**
- Set 2 CONTROL is 79 against the baseline's 82.
- M@25 is 38 against 39. The one development loss is M38 s.91, which moves from rank 24 to 26. It was already at rank 25 in exp18b.

**Diagnosis (preliminary; not part of the rule).** Six Set 2 CONTROL probes are found by mkr3d but not by exp18d, and three are found only by exp18d. In all six losses:
- the term is still on the corrected page;
- each single-word query matches 38 to 152 passages.

So these are rank-cut-off effects: the term now also appears on other, newly searchable pages, which compete for the top 25. No text is lost. The CONTROL condition therefore cannot reach the baseline exactly once lost text becomes searchable elsewhere.

Changing the rule after seeing results would be post-hoc. That needs a decision outside this measurement.

**Correction (Fable, later on 19 December): the diagnosis above is wrong. The original text above is kept unchanged.**

I compared the two sites, each queried in its own process, for the six lost Set 2 CONTROL terms:
- **No competition.** Each term matches exactly the same number of documents and passages on mkr3d and exp18d. For example, "mayapuri" matches 38 documents and 38 passages on both.
- **Real cause: longer target passages.** On the target page, the passage that contains the term is longer in exp18d: 265, 536, 509, 503, 513 and 583 characters on mkr3d against 647, 893, 709, 869, 946 and 685 on exp18d. The term occurs once in each. BM25 length normalisation therefore ranks the target lower.
- **Why the passages are longer.** The transcriptions mark fewer paragraph breaks, so the 1,000-character split still leaves passages of 650 to 950 characters.

The earlier check behind the wrong diagnosis queried only exp18d; its claim about competition was not tested.

**Owner decision PD-SEG-01 (relayed by Opus from the owner's own message, 19 December).** The owner adopted exp18d as the development reference, subject to Codex review and CI, as an explicit exception to the acceptance criteria. That decision was taken on the wrong explanation above, and the owner should know this.

**Frequency-adjusted CONTROL set (owner item 5).**
- **Definition:** CONTROL probes whose term matches the same number of documents on mkr3d and on the experiment site.
- **Size:** 124 of 150 probes in Set 1 and 133 of 150 in Set 2.
- **Files:**
  - `control_fadj_18d.json`, sha256 7d6575b7…;
  - `fadj_control.py`, which builds the set per experiment site.

Retrospective page hits on the adjusted set (informative only):

| Build | Set 1 adjusted (of 124) | Set 2 adjusted (of 133) |
| --- | --- | --- |
| mkr3d | 70 | 79 |
| exp18b | 70 | not run |
| exp18d | 74 | 76 |

So exp18d's Set 2 loss persists on terms whose frequency did not change. That fits the length explanation.

**s.91 regression (owner item 4).** Opus found, and Fable confirmed from a separate process, that for M38 the research view shows the same six evidence items in the same order on mkr3d and exp18d. Item E1 is the Army Act page 30, which carries s.91. The search page also shows that page in its Army Act group on both sites.

So the rank move from 24 to 26 in `devret.py` changes nothing the user sees. The scorer's flat top-25 cut-off is stricter than the grouped display. The scorer stays frozen; read its results with that in mind.

A remedy that addresses the cause without question-specific tuning is a shorter target length on corrected pages only, near the native median of about 530 characters. It would be judged on both CONTROL sets, reported independently.

## E2 (exp18e: corrected-page passages capped at 530 characters; native passages unchanged; port 5397), scored by Fable on 19 December

Comparison is against mkr3d (5396). Each site was queried from its own process.

| Measure | mkr3d | exp18d | E2 | Gate |
| --- | --- | --- | --- | --- |
| Y prov@10 / @25 | 9 / 16 | 9 / 16 | 9 / 16 | pass |
| M prov@10 / @25 | 24 / 39 | 24 / 38 | 25 / **38** | **fail (@25)** |
| Case studies @3 / @6 | 23 / 27 | 23 / 31 | 23 / 31 | pass |
| Z @3 / @6 | 43 / 52 | 45 / 52 | 45 / 52 | pass |
| Set 1 CONTROL (original, of 150) | 75 | 78 | 92 | pass |
| Set 2 CONTROL (original, of 150) | 82 | 79 | 95 | pass |
| Set 1 CONTROL (frequency-adjusted, of 124) | 70 | 74 | 80 | pass |
| Set 2 CONTROL (frequency-adjusted, of 133) | 79 | 76 | 91 | pass |
| Set 1 LOST (of 126) | 1 | 82 | 99 | reported |
| Set 2 LOST (of 258) | 17 | 191 | 211 | reported |

**Verdict under the pre-registered gate: E2 fails, on one measure only.** M prov@25 is 38 against 39.

The single cause is M38 s.91, whose flat rank moves from 24 to 29. In the research view, E2 still shows Army Act page 30 (s.91) as the first evidence item for M38, as mkr3d does. So the failing provision is still on screen, as it was for exp18d.

Under the agreed procedure this result goes to the owner. The gate is not relaxed by the agents.

On every other measure E2 is at or above mkr3d, and above exp18d on both CONTROL sets and on LOST.

**Not changed by E2.** The research-view evidence is the same as exp18d's for 102 of 104 items. The three keyed losses persist: C21 para 168, Z40 s.90, Z62 s.137. All the pages involved are native, so corrected-page passage length is not their mechanism (Opus's observation, confirmed by the identical evidence).

## Limits

- These are token probes, not user questions.
- The answers that the generative layer would give are switched off in the app and are not measured.
- The corrections in exp18 are proposed, not independently verified, and apply only to a development build marked EXPERIMENT. Production and signing remain on HOLD.
