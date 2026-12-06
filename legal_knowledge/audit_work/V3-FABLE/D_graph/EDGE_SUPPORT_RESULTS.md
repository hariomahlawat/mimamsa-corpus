# Curated edge support test: preliminary result

Run 7 December 2026 with `edge_support_test.py`. Aggregates only.

**Question.** Where the curated collection files a judgment under a provision, does the held text of that judgment name the provision?

| Step | Count |
| --- | --- |
| Curated files with a resolved provision edge | 1,189 |
| Filename carries no date, so no match attempted | 740 |
| Dated, but no held corpus judgment with that date and a shared party word | 416 |
| Dated, more than one possible corpus match | 5 |
| Matched to exactly one held corpus judgment | 28 |
| Distinct judgment-to-provision edges tested | 17 |
| Provision named in the text | 14 |
| Not named | 3 |

| Basis of the edge | Named | Not named |
| --- | --- | --- |
| Explicit abbreviation in the filename | 5 | 2 |
| Inferred from folder context | 9 | 1 |

## What this does and does not show

- **The sample is far too small to rate the edges.** Seventeen edges. No rate should be quoted from it.
- **The larger finding is the matching itself.** By this crude match, very few curated files correspond to a judgment in the served corpus. Either the curated collection is mostly made of judgments the corpus does not yet serve, or the match (date plus one party word) is too weak. The local corpus reconciliation on `codex/c16-local-corpus-reconciliation` is the authoritative answer; this test should be rerun on its content-hash matches.
- Until curated files are reconciled to served documents, the navigation layer can describe the curated collection but can lift few search results.
- "Named in the text" is a weak signal. A judgment can name a section in passing. "Not named" is a stronger signal that the edge deserves a look, though the pattern can miss unusual forms of reference.

## Next step for Claude

Rerun with `nav_edge.doc_id` filled from the reconciliation's hash matches, report by basis, and set `strength` weights from the result instead of from my assumption.
