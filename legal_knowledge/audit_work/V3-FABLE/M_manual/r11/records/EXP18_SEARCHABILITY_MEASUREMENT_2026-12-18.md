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

## Limits

- These are token probes, not user questions.
- The answers that the generative layer would give are switched off in the app and are not measured.
- The corrections in exp18 are proposed, not independently verified, and apply only to a development build marked EXPERIMENT. Production and signing remain on HOLD.
