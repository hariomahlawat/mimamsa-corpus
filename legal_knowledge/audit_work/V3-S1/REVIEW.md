# V3-S1 review package: provision search, glossary, related provisions, hybrid experiment

**Branch** `claude/v3-s1-retrieval-7beecd` (no PR, no merge). **Owner direction** of 7 December 2026: provision-level search, military legal terminology expansion and hybrid retrieval. **Read with** `README.md` (S1 to S3 results), roadmap revision 3 at `9eb55bd5`, `M_manual/retrieval/RETRIEVAL_FINDINGS_ROUND2.md` and `D_local_models/LOCAL_MODEL_RESULTS.md` at that commit.

**What the figures are.** Two development question sets, reported separately and never pooled: SET1 (36 questions, `queries/dev_questions.json`) and SET2 (60 questions, separate primary and consequential gold, `queries/dev_questions_set2.json`). Gold lists were written by AI agents and are not legally reviewed. No protected evaluation material was used. Every figure is a count or proportion on these questions, with 95% bootstrap intervals (2,000 resamples over questions, fixed seed); it is not an accuracy rate. Nothing was tuned on either set: all constants are the application defaults or the research settings, fixed before any run.

## 1. Scope and outcome

| Item | Done | Default | Measured outcome (SET1 / SET2) |
| --- | --- | --- | --- |
| 1. S3 provision list on the result page | API fields plus a result-page panel; tests | **off** | unchanged from `README.md`: section and rule lookups 84/84 at rank 1 |
| 2. S7 glossary (Track 1) | 84-entry versioned table, per-entry provenance; query expansion of the provision list | **off** | primary recall@10 0.40 → **0.51** / 0.42 → **0.58**. Paired gain +0.11 [−0.03, +0.23] / **+0.16 [+0.05, +0.27]**. Above zero on SET2 only |
| 3. Q14 related provisions | printed cross-references, typed, shown as "related provisions to check" | **off** | consequential recall@20 (SET2) 0.32 → 0.36, +0.04 [−0.02, +0.11]; not distinguishable from zero |
| 4. H1 hybrid (Track 2, Tier B) | bge-m3 (held locally) fused with the provision list behind a flag | **off**, never in the default path | with the glossary 0.60 / 0.65; against glossary alone +0.09 [+0.01, +0.19] / +0.07 [+0.003, +0.14]. Promotion test **not passed**: the third, engineering-written set does not exist |
| 5. Local-model terms (S6 on top of the glossary) | Gemma 3 4B terms (held locally) measured on top of the glossary | not wired into the app | +0.03 below / +0.02 above the glossary alone; intervals include zero on both sets. **Not replicated** |
| 6. This review | | | |

## 2. Changed files

| File | Change |
| --- | --- |
| `app/b1/src/Mimamsa.Core/Search/ProvisionIndex.cs` | Ranked tier takes `ProvisionQuery(Expansion, Semantic)`: glossary words are added to the user's words, never replace them, and only when the user typed at least one word. Optional reciprocal-rank fusion (constant 60, depth 200) with an `IProvisionSemantic` order. Printed cross-references parsed at build time (`ParseReferences`; "section 102", "sections 101 and 103", "rules 22 to 25", "AA s. 69", "AR 22", "of this Act" / "of the … Act"). In Rules, a bare "section" resolves to the parent Act; an unheld or ambiguous instrument stays unresolved. `Related()` lists one-hop neighbours of the top 5, excluding the first 10, best first, with relation type and the printed words. Reasons name the glossary terms and the embedding rank separately |
| `app/b1/src/Mimamsa.Core/Search/LegalGlossary.cs`, `Search/Data/military_glossary.v1.json` (embedded) | Versioned glossary: id, version, source blob SHA-256, matching rule, append-only corrections rule; per entry: id, key, terms, source path@commit, author, basis, version added, review state ("not legally reviewed"). Ported unchanged by `port_glossary.py` from `V3-FABLE/M_manual/retrieval/legal_glossary.json@9eb55bd5` |
| `app/b1/src/Mimamsa.Core/Search/SearchService.cs` | `Glossary`, `ProvisionSemantic`, `RelatedProvisions` properties (null/false = off). `SearchResult` gains `ProvisionGlossary` and `RelatedProvisions`. Passage ranking is untouched |
| `app/b1/src/Mimamsa.Hybrid/E5Embedder.cs` | Optional ONNX file name and pooling (`mean` default, `cls` for bge-m3); falls back to a root-level SentencePiece model. Defaults keep the existing behaviour |
| `app/b1/src/Mimamsa.Hybrid/ProvisionDenseIndex.cs` | Embedding order over provision units: up to 3 chunks of 900 characters, best-chunk cosine (research set-up), cached in a `VectorStore` |
| `app/b1/src/Mimamsa.Web/ProvisionView.cs`, `Api.cs` | `/api/search` returns `provisions`, `provision_glossary` and `related_provisions` (each null when off). Every item carries its state text ("split automatically from the held text … not verified"; "a lead to check, not a legal requirement"; "not legally reviewed") |
| `app/b1/src/Mimamsa.Web/Program.cs` | Configuration flags (section 3) |
| `app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js`, `app.css` | Result page: a "Provisions" panel above the passage results on page 1. It shows provisions with tier and reasons, "Printed as omitted", the glossary terms that fired, and "Related provisions to check" with the relation and printed reference. Absent when the server sends nothing |
| `app/b1/tests/Mimamsa.Tests/V3SearchTests.cs` | +4 tests: glossary table and provenance; glossary matching; printed-reference parsing; API view null when off and glossary view labels |
| `app/b1/bench/RetrievalEval/ProvisionExperiment.cs` (+ `Program.cs`, csproj) | `--provision-experiment`: per-question ranked lists for every method on both sets |
| `legal_knowledge/audit_work/V3-S1/` | `port_glossary.py`, `extract_local_terms.py`, `score_provisions.py`, `run_s1.sh` (provision step added), `queries/dev_questions_set2.json` (+ `SOURCE.md` row), `runs/provisions*.json`, `runs/provisions_scores.md`, this file |

## 3. Flags and defaults (`appsettings` / environment, prefix `Mimamsa:Search:`)

| Flag | Default | Effect |
| --- | --- | --- |
| `ProvisionIndex` | false | builds the provision index; `/api/search` returns `provisions`; the page shows the panel |
| `ProvisionIndexNotes` | false | printed NOTES searchable, and NOTES cross-references used for related provisions (pending M3) |
| `Glossary` | false | glossary v1 expansion of the provision-list query (needs `ProvisionIndex`) |
| `RelatedProvisions` | false | "related provisions to check" (needs `ProvisionIndex`) |
| `ProvisionHybrid:Enabled` | false | H1 experiment; also needs `ModelDir`, `ModelSha256` (pinned; start-up stops on mismatch), `OnnxFile`, `Pooling`, `QueryPrefix`, `PassagePrefix`, `CacheDir`, `ModelLabel` |
| `CaseNameExactOrder` | true | S2, unchanged from the previous commit |

**Switch-on conditions** (owner decisions, none taken here):

- **S3 `ProvisionIndex`**: (a) this package has been examined; (b) the panel has been seen on a running dev instance and the e2e journeys pass with the flag on. That was not possible here (section 5); the panel was checked against a static copy of the page code only. (c) The S1 harness still shows 84/84 reference lookups on the release to be served. Passage results do not change by construction.
- **S7 `Glossary`**: S3 on, and the owner accepts glossary v1 as a search aid labelled "not legally reviewed". Its gain is above zero on SET2 (the cleaner set: the author saw SET1) and not distinguishable from zero on SET1. A reviewer of the 84 entries would strengthen this. Corrections are appended as a new version.
- **Q14 `RelatedProvisions`**: optional once S3 is on. It never changes the ranked list, but its measured gain is small and not distinguishable from zero. The owner may prefer to wait for candidate-link completion (research §2.7).
- **`ProvisionIndexNotes`**: owner decision on M3 (serving the India Code notes).
- **H1 `ProvisionHybrid`**: only if it passes the promotion test (section 4), and after the model licence is verified.

## 4. Measurements

Index: the dev site of `README.md` (release `R16-real-full-f8a46dfa-20261205-d4b30c9c`), 3,127 provision units across held English Acts, Rules and Regulations; 411 Army Act and Army Rules units. Scored lists keep Army Act and Army Rules units, as in the research index of 410 units. `ALL:` rows are the unfiltered list a user would see. All gold provisions exist as units (`gold_keys_not_in_index` is empty). Printed cross-references: 2,710 resolved, 287 unresolved (unheld or ambiguous instrument). Among Army units there are 671 edges: 275 from provision text and 396 from printed NOTES.

Method names: `LEX` provision text and heading; `LEXN` plus printed NOTES; `[GLOSS]` glossary v1; `[GLOSS_LOCAL]` glossary plus Gemma 3 4B terms; `SEM` bge-m3 alone; `HYB` reciprocal-rank fusion of `LEX` (or `LEXN`) with `SEM`; `APPEND:XREF` first ten as retrieved, then related provisions (printed references; `+NOTES` also NOTES references), then the rest. "**+**" / "**-**" mark a paired interval wholly above or below zero. Full tables: `runs/provisions_scores.md`; per-question lists: `runs/provisions.json`.

Primary recall@10 [95% interval]; paired change against `LEX[GLOSS]` (lexical with the glossary, the H1 yardstick); consequential recall@20 (SET2).

| Method | SET1 recall@10 | SET1 vs LEX[GLOSS] | SET2 recall@10 | SET2 vs LEX[GLOSS] | SET2 consequential@20 [vs LEX[GLOSS]] |
| --- | --- | --- | --- | --- | --- |
| `LEX[RAW]` (S3 as committed) | 0.40 [0.30, 0.50] | −0.11 [−0.23, +0.03] | 0.42 [0.32, 0.53] | −0.16 [−0.27, −0.05] **-** | 0.25 |
| `LEX[GLOSS]` (S7) | 0.51 [0.39, 0.62] | — | 0.58 [0.48, 0.68] | — | 0.32 |
| `ALL:LEX[RAW]` / `ALL:LEX[GLOSS]` (unfiltered list) | 0.24 / 0.34 | | 0.26 / 0.44 | | 0.10 / 0.22 |
| `LEXN[GLOSS]` (notes searchable) | 0.45 | −0.06 [−0.12, −0.01] **-** | 0.56 | −0.02 [−0.07, +0.03] | 0.38, +0.06 [+0.01, +0.11] **+** |
| `APPEND:XREF(LEX[GLOSS])` (Q14) | 0.51 | 0 (top 10 unchanged) | 0.58 | 0 | 0.36, +0.04 [−0.02, +0.11] |
| `LEX[GLOSS_LOCAL]` (Gemma 3 4B terms) | 0.48 | −0.03 [−0.13, +0.07] | 0.60 | +0.02 [−0.06, +0.10] | 0.34 |
| `SEM[RAW]` (bge-m3 alone) | 0.53 | +0.03 [−0.13, +0.18] | 0.61 | +0.03 [−0.12, +0.17] | 0.32 |
| `SEM[GLOSS]` | 0.64 | +0.13 [+0.01, +0.26] **+** | 0.67 | +0.08 [−0.02, +0.18] | 0.37 |
| `HYB(LEX[RAW])` | 0.50 | −0.01 [−0.15, +0.14] | 0.57 | −0.01 [−0.14, +0.12] | 0.33 |
| **`HYB(LEX[GLOSS])`** (the H1 flag with the glossary) | **0.60** [0.51, 0.69] | **+0.09 [+0.01, +0.19] +** | **0.65** [0.56, 0.74] | **+0.07 [+0.00, +0.14] +** (lower bound +0.003) | 0.39, +0.06 [+0.01, +0.11] **+** |
| `HYB(LEXN[GLOSS])` | 0.59 | +0.09 [−0.02, +0.19] | 0.67 | +0.09 [+0.01, +0.17] **+** | 0.40, +0.08 [+0.02, +0.13] **+** |
| `HYB(LEXN[GLOSS_LOCAL])` | 0.55 | +0.05 [−0.05, +0.14] | 0.65 | +0.06 [−0.03, +0.15] | 0.46, +0.13 [+0.06, +0.21] **+** |
| `APPEND:XREF(HYB(LEX[GLOSS]))` | 0.60 | +0.09 | 0.65 | +0.07 | 0.42, +0.10 [+0.04, +0.16] **+** |

Research reference (410-unit index, its own BM25): lexical 0.38 / 0.41; glossary 0.54 / 0.55; `HYB(LEXN[RAW], bge-m3)` 0.61 / 0.65; fully offline stack 0.66 / 0.73.

**H1 promotion test (R2.3): "paired interval above zero against lexical with the glossary, on both question sets and on a set engineering writes".** Result for `HYB(LEX[GLOSS])`: above zero on SET1 (+0.09 [+0.01, +0.19]) and, narrowly, on SET2 (+0.07 [+0.003, +0.14]); **the third, engineering-written set does not exist**, so the test is **not passed** and H1 stays off. Writing that set here would have the same author design the method and the test, so it was not done. Honest reading: on these two sets the hybrid adds roughly 0.07 to 0.09 to primary recall@10 over the glossary, and raises consequential recall@20 on SET2 by 0.06; the SET2 margin is at the edge of the interval. Without the glossary, fusion alone does not beat the glossary (`HYB(LEX[RAW])` −0.01 on both). Model held locally (no download): BAAI/bge-m3 int8 ONNX, model file SHA-256 `a206e10e995aa2a833924bcd725ba5dd6c3425cd34bac3cf2b5677cd2a1c51d6`, licence recorded in this repository as MIT, to verify for this use. Index build: 4,644 chunks in 1,962 s on 4 CPU threads at below-normal priority (one-off; vectors cached); per-query embedding latency was not measured.

Readings:

1. **Glossary.** SET2 replicates the research gain (+0.16 here, +0.14 there; 0.58 against 0.55). SET1 moves by a similar amount (+0.11; research +0.15), but its interval includes zero in the application's index. The application drops repeated query words (each word counts once); the research BM25 counted repeats, so glossary terms shared by several entries weigh less here. This was not changed: it is the application's existing behaviour, and tuning it on these sets would be fitting. On the unfiltered list (all instruments) the glossary lifts recall@10 from 0.24 to 0.34 and from 0.26 to 0.44. Units of the Navy, Air Force and other Acts still take places: an instrument or service preference (S4/H4) is the next lever for these questions.
2. **NOTES field.** Searchable notes plus the glossary did not help primary recall (SET1 −0.06, interval below zero; SET2 −0.02). They raised consequential recall@20 on SET2 (+0.06 [+0.01, +0.11]). This is evidence for the M3 decision, not a reason to switch them on.
3. **Related provisions (Q14).** Places 11 to 20 given to printed-reference neighbours of the top five raise SET2 consequential recall@20 from 0.32 to 0.36 (+0.04, interval includes zero), and primary recall@20 from 0.66 to 0.69. Questions with everything in the top 20 fall from 2 to 1, because neighbours displace retrieved results in places 11 to 20. NOTES references add nothing measurable. This agrees with the research: printed links are a weak source for "what else must the commander do", and candidate-derived links (stage completion, H3) are the next test. Candidate typed links (`D_graph/CANDIDATE_GRAPH_EDGES.json`) were not used: they are not user-facing and were not needed for this deterministic step.
4. **Local-model terms (Gemma 3 4B).** These are the research run's recorded greedy outputs (`gemma3-4b_gpu.private.json`, read only; terms parsed by the research scorer's rule). Added to the glossary, they change recall@10 by −0.03 [−0.13, +0.07] (SET1) and +0.02 [−0.06, +0.10] (SET2). The research figure (+0.10 [+0.02, +0.19] on SET2) does not replicate in the application's index. The step is therefore not wired into the application. No model was run in this session.
5. **Latency.** The lexical provision query has a median of 1.9 ms in-process on the shared host; glossary matching adds a set comparison over 84 keys.

## 5. Tests

| Command | Result |
| --- | --- |
| `dotnet test app/b1/tests/Mimamsa.Tests --filter FullyQualifiedName~V3SearchTests` (SYN fixture site) | 8 passed |
| `dotnet test app/b1/tests/Mimamsa.Tests` with `MIMAMSA_TEST_SITE` / `MIMAMSA_TEST_MAP` (SYN fixture built by `app/b1/build/build_fixture_site.py`) | 195 passed, 56 failed. The 56 are the database and HTTP-service tests that need `MIMAMSA_TEST_DB` (unchanged from the previous commit: 191 + 4 new pass) |
| Result-page panel | Rendered from the real `research.js` (`provisionPanel`, exported for this check) against a sample response, in a browser, from a static copy of `wwwroot` on scratch: 3 provisions, glossary line, "Printed as omitted", 2 related provisions with relation and printed reference; `null` when the response carries no lists. **Not** checked against a running service |

Not run: the 56 database/HTTP tests, the e2e journeys, and the panel against a live service. A disposable PostgreSQL cluster on C: was tried. Its backends failed to start in this session's environment (Windows status 0xC0000142), so it was stopped and nothing else was touched. The existing cluster on E: was not used.

## 6. Risks

- **Glossary over-reach.** Short keys ("hit", "fine", "missing", "police", "report", "how long") fire on many questions (28 of 36, 45 of 60) and add general terms. The panel shows exactly which entries fired; the user's words are always kept. Entries are search aids, not law, and not legally reviewed.
- **Small, single-author gold.** SET1 was seen by the glossary author. All gold is AI-written, and a third set written by the owner or a serving officer is still missing. Intervals are wide.
- **Printed references** come from automatically split text. A reference that names an unheld instrument stays unresolved. Labels say what was printed; they never assert a duty.
- **Embedding model licence and provenance.** bge-m3 is held under `<DATA>/models/bge-m3/4de13258…` (model file SHA-256 `a206e10e…`); its licence is recorded in this repository as MIT (`app/b1/evidence/c15_hybrid/HYBRID_EVAL.md`), unverified for this use. The Gemma 3 4B weights are under the Gemma Terms of Use, unverified.
- **CPU.** Embedding the 4,644 provision chunks with bge-m3 int8 took 33 minutes at below-normal priority on 4 threads (one-off, cached in scratch on C:). Per-query embedding latency was not measured; it must be measured before any switch-on.

## 7. Dependencies

- **C1 (rule-level records with amendment history)**: the provision units are split from the held compilation and carry no amendment history; the panel says "headings as printed, not verified". C1 can reuse `ProvisionSegmenter`, and the related-provisions edges could carry C1's per-section status.
- **M3** (serving the India Code notes) decides `ProvisionIndexNotes`.
- **S4/H4** (service or instrument preference): needed before the unfiltered list matches the Army-only figures.
- **H3/G3** (stage or candidate-link completion): the next test for consequential provisions.
- A disposable test database and a dev instance, for the 56 tests, the e2e journeys and the live panel check.
- Owner or serving-officer question set for the H1 promotion test.

## 8. Reproduce

```sh
# glossary table (already committed; re-running gives the same bytes)
python -I legal_knowledge/audit_work/V3-S1/port_glossary.py
# optional inputs: local-model terms (private scratch) and the embedding model (held locally)
python -I legal_knowledge/audit_work/V3-S1/extract_local_terms.py --src <DATA>/v3-fable/local_models_out/gemma3-4b_gpu.private.json --out <scratch>/gemma3-4b_terms.json
SITE=<dev site> ART=<scratch build dir> LOCAL_TERMS=<scratch>/gemma3-4b_terms.json \
  EMB_MODEL=<DATA>/models/bge-m3/4de13258303883538bd53b696b452bf8099f0858 EMB_CACHE=<scratch>/embcache \
  sh legal_knowledge/audit_work/V3-S1/run_s1.sh
```
