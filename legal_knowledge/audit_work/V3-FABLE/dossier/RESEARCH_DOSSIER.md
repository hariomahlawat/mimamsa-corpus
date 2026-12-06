# Research dossier

Sources, pins, assumptions and unresolved questions behind the V3 Fable work of 6 and 7 December 2026. Research only.

## 1. Pins

| Thing | Pin |
| --- | --- |
| Corpus dataset (Hugging Face, read-only) | commit `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` |
| Corpus release referred to | MKR-1 `R16-real-full-f8a46dfa-20261205-d4b30c9c` (4,314 documents) |
| This branch | `claude/mimamsa-v3-legal-reasoning-395718`; commits `59b89f41`, `7435b13f`, `b41dc9e7`, `2b30bb0e`, and the final commit of this session |
| `claude/v3-streamA-exec` (read, not merged) | `2c9863f4` at last fetch; coverage interface first read at `ae651e75` |
| `claude/v3-kbuild-streaming` (not read in detail) | `158f4163` |
| `codex/c16-local-corpus-reconciliation` (not read in detail) | `21e71171` |
| Lexical baseline and Codex verification named in the brief | `88dfcc5d`, `ada59274` (not re-run by me) |
| Curated taxonomy outputs | Local, `<DATA>/v3-exec/nomenclature/`; 7,536 edges; read-only; aggregates only in Git |
| Protected items file | SHA-256 `9b7cfea1…5d60a`; outside all repositories |

## 2. Primary sources read in full by the lead author

Held corpus renditions (Supreme Court Reports via the open-data bucket), verified by text hash in `B_pilot/span_anchors.json`.

| Source | Identifier in corpus | Read |
| --- | --- | --- |
| Union of India v. Parashotam Dass | `sc-2023-union-of-india-ors-2023insc265` | Full |
| Union of India v. Major General Shri Kant Sharma | `sc-2015-union-of-india-ors-2015insc206` | Judgment body; statutory extracts skimmed |
| Balkrishna Ram v. Union of India | `sc-2020-balkrishna-ram-2020insc26` | Full |
| S.N. Mukherjee v. Union of India | `sc-1990-s-n-mukherjee-1990insc257` | Passages on Articles 136(2), 226, 227(4) only |
| Armed Forces Tribunal Act 2007 | `act-armed-forces-tribunal-2007` | Sections 14, 30, 31, 33, 34 |
| Section records: Army Act ss.69, 75, 122, 127; BNSS s.521 and others | `data/sections/<doc_id>/` | As listed in `A1_coverage/SECTION_VERSION_COVERAGE.json` |

## 3. Sources read by subagents, not by the lead author

| Source | Who | Extent | Record |
| --- | --- | --- | --- |
| Official PDF of Parashotam Dass (Supreme Court site) | Verification subagent | Pages 1 to 26 | `SOURCE_VERIFICATION_REPORT.md` |
| Union of India v. Col. NC Isaac (Retd.), 2026 INSC 993 | Verification subagent | Pages 1 to 6 and 76 to 93 of 93 | Same |
| Research literature on legal retrieval, graphs, temporal modelling | Survey subagent | As marked [F] read / [S] secondary | `I_recommendations/RESEARCH_SURVEY_EVIDENCE.md` |

Anything from these is second-hand to me and is labelled so where used.

## 4. Sources not held and not read

| Source | Why it matters | How it is used here |
| --- | --- | --- |
| L. Chandra Kumar v. Union of India (1997, seven judges) | Basis for Balkrishna Ram and Parashotam Dass | Only as quoted in the three held judgments |
| Rojer Mathew v. South Indian Bank (2019, five judges) | Para 215 on Articles 226, 227(4), 136(2) | Only as quoted. Whether para 215 is in the majority opinion is unchecked |
| NC Isaac pages 7 to 75 | The Court's own treatment of Dharamvir Singh | Not used beyond the pages a subagent read |
| Army Act text before the 1992 amendment | Sections 75, 76, 127 as they stood | Not available; flagged |
| Gazette notification commencing the Army (Amendment) Act 1992 | Fixes the boundary date | Not obtained; the e-Gazette site failed certificate verification and was not bypassed |
| The held High Court judgments citing the pilot family (12 naming Parashotam Dass) | How the law is applied | Counted, not read |

## 5. Evidence locators

Every pilot proposition resolves to document id, text hash, page, line range, character offsets and a verbatim quote with its own hash: `B_pilot/evidence/spans.jsonl` (57 spans). `resolve_spans.py --verify` rechecks all of them; last run, zero mismatches.

Paragraph numbers follow the held rendition. They differ between renditions: Balkrishna Ram cites Shri Kant Sharma's summary as para 36; the Supreme Court Reports number it 34.

## 6. Assumptions

1. Corpus metadata is right about identity (neutral citation, date, court) unless a text contradicts it. Two neutral citations are disputed; see section 8.
2. The Supreme Court Reports rendition reproduces the judgment text faithfully. Not compared word for word with the Court's own PDFs.
3. Bench strength is the number of judges in the bench line of the held copy.
4. A larger bench's disapproval displaces a smaller bench's proposition from the date of the later decision. Effect on earlier acts is not modelled.
5. The curated taxonomy outputs under `<DATA>/v3-exec/nomenclature/` are the ones the brief describes; counts matched (7,536 edges).
6. Golden register items marked `RECALLED_UNVERIFIED` (21 judgments) are my recollection and may be wrong in name, year or point. Eight earlier recollections were corrected on verification.

## 7. Errors made and corrected during this work

Recorded because they bear on how far to trust the rest.

| Error | How found | Fixed |
| --- | --- | --- |
| Eight held judgments listed as not held (a lookup hid Supreme Court rows) | Verification subagent's neutral citations | Register and README corrected |
| BNSS section 520 given for the successor to CrPC section 475 | Held section record | Corrected to 521 |
| "Thomas Vaidyan (2019)" as a separate decision | Verification subagent | It is an appeal disposed of within Parashotam Dass |
| Shri Kant Sharma para 20 (Article 227(4)) not extracted | Blind extraction trial | Added; log entry 7 |
| S.N. Mukherjee's Article 227(4) statement not extracted | Adversarial review | Added; log entry 8 |
| Proposition P-PD-3 worded wider than its quote | Adversarial review | Reworded; log entry 9 |
| Section 14 marked as preserving writ power | Adversarial review | Set to neutral; log entry 10 |
| A paragraph number guessed in a protected item | Self-check | Replaced by a line locator |

## 8. Unresolved questions

**Legal, for an adviser**

1. Does Parashotam Dass dispose of Shri Kant Sharma's statement that Article 227(4) is a constitutional bar? How does S.N. Mukherjee's statement sit with Rojer Mathew para 215?
2. Are the passages relied on in Balkrishna Ram ratio, given that the question for decision there was transfer under section 34?
3. What is the effect of Parashotam Dass on writ petitions dismissed as not maintainable before 21 March 2023?
4. Shri Kant Sharma paras 11 to 12 say section 33 does not exclude the High Court under Articles 226 and 227. Is that the Court's own analysis?
5. What exactly does NC Isaac decide about Dharamvir Singh and the 2008 Rules?
6. For conduct before 1 July 2024 dealt with afterwards, which procedural code governs delivery of a soldier to military custody?

**Identity and text**

7. Neutral citation of Parashotam Dass: 2023 INSC 265 (corpus) or 264 (some secondary sources). Of S.N. Mukherjee: 1990 INSC 257 (corpus) or 260.
8. The held Army Act record prints the commencement of the 1992 omission of section 75 as "6-9-192". Presumably 1992; unconfirmed.
9. Parashotam Dass para 33 reads "Sections 31 and 32" in one place and "30 & 31" in another.
10. Balkrishna Ram para 10 prints "orders of the High Court" where the Tribunal is meant. Is the slip in the Court's own PDF?

**Corpus and engineering**

11. How many curated-collection files match served documents by content hash?
12. Does the application's search share the baseline's failures on the 38 developer queries?
13. Is there any Supreme Court treatment of Parashotam Dass after March 2023? None found; the Court's search portals could not be queried.

## 9. Access notes

- Hugging Face: read-only, saved credential, IPv4 forced. Nothing uploaded or modified. No credential displayed, logged or committed.
- No existing protected holdout, answer key or oracle was opened, in any branch.
- No change to any other branch, to shared application state, to the corpus, or to AUTH-LEDGER.
- Commercial aggregators were not used as authority. Where a subagent met one, the item is marked as a lead.
- Local working data (corpus text, trial outputs) is under `<DATA>/v3-fable/`, outside Git.
