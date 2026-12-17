# R1.1: finding provisions by meaning (experiment of 17 December 2026)

## Why
On 24 unseen plain-English questions the assistant showed the right provision for 7. Its provision lookup matched words only, and a short phrase table bridged a few everyday expressions. The table did not generalise. The application already had an embedding layer, but only for the search page, off by default, and never passed to the assistant.

## Set-up
- Pool: all 5,348 provision units of library df58eee5 (every service, every criminal code).
- Questions: written by a separate author from the Act and Rules alone. Development: 60 Act, 30 Rules, 45 service. Held back: 60 Act, 50 Rules, 45 service (counts only; never read by the developer). Transfer: 96 questions of an earlier study by another author, not used to choose.
- The method was fixed on development questions before the held-back questions were scored. Formal acceptance sets were not used.
- Models already held locally: multilingual-e5-small, arctic-embed-m-v2 (int8), bge-m3 (int8). Nothing was downloaded.

## Chosen method
1. bge-m3 (int8, CPU) embeds every clause of a provision, led by the provision's heading, and the Manual's notes to that provision where the installation holds them. A provision scores its best text. Manual wording is used to match only; it is never shown, logged or committed.
2. Order: law of the question's service, or of every service, first; another service's law and the general criminal codes after. Nothing is excluded.
3. Four places: three provisions of Acts or Rules and one regulation. One heading matched by the existing phrase table, when there is one, keeps the first place.
4. Service from context: the question's vector is compared with short scenes of Navy, Air Force, Army and neutral service life. Named instruments and rank words still decide first.

## Results: right provision among the four provision places
| Questions | Words only | Chosen |
|---|---|---|
| Development, Act and Rules (90) | 17 | 51 |
| Transfer (96) | 28 | 64 |
| **Held back, Act and Rules (110)** | **14** | **65** |
| **Held back, service (45)** | **9** | **24** |

In the first three on the held-back 110: 12 to 53, 44 gained and 3 lost (McNemar p < 0.0001).

Whole answers through the application code, held back: shown 17 to 64 of 110; service questions 12 to 27 of 45; another service's provision in the first three 31 to 1 of 110. Median retrieval time 46 ms to 110 ms.

Service shown only by context: 0 to 16 of 21 recognised; none given the wrong service; none of 13 neutral questions given a service.

Reused words do not explain the gain. Of the 110 questions, 87 share no content word with an expected heading (general words such as officer or offence ignored): 12 to 47 shown. The other 23: 5 to 17. Overlap with a section's body text was not measured.

## What did not help
- Fusing word search with meaning at equal or half weight (no gain).
- e5-small (no better than words alone); the Manual's narrative chapters; heading-only vectors.

## Limits
- Four in ten unseen questions still miss the expected provision.
- On the 73 earlier practice questions, 4 lose a graded passage from the first three. Those questions had shaped the phrase table.
- A separate everyday-word list written by the developer reached 45 of 60 held-back Act questions in the first three (29 here) but 22 of 50 Rules questions when ranked alone (25 here in whole answers). It was searched over the Act and Rules only, was adjusted on development questions, and is hand-written; it is kept as a comparison arm and not adopted.
- All expected answers are Acts or Rules, so effects on questions answered only by Regulations were not measured.
- Whole-answer runs had no local language model; the application uses one to plan searches. The closed test on the running application measures that.
- The held-back questions were scored twice for this method (once offline, once for the final build), counts only.
- No signal tried separates hits from misses well (best area under the curve about 0.74), so with meaning search on the reply carries no "may not answer" warning. A notice for nearly tied provisions was tried and removed: in the closed check it appeared on 4 of 17 hits and 3 of 9 others.

## Independent closed check (separate evaluator, build 1690f804, not blind)
- 24 unseen plain-English questions: 14 good, 1 mixed, 9 poor (before: 7, 0, 17). Two went backwards. These questions are now development material.
- 22 service questions: 15 pass. Failures included questions that state no service, and a Coast Guard question answered with Navy law.
- Changes made after it: the reply says when no service is stated, and names the governing Act of another force when it is not held. These have not yet had a closed check.
- Seven passages instead of six recovered 1 more of 159 development questions and was not adopted.

## Second independent closed check (build 15d32246, not blind)
- 26 further unseen plain-English questions: expected provision in the first three passages on 17, later among the passages on 1, only in the "also close" list on 1, nowhere on 7. Three of the four Army Rules questions were missed.
- The earlier service set again: 19 of 22 pass (before 15; no longer a clean check of the notices). A new service set: 11 of 14.
- All 4 questions stating no service carry the line saying so, and all 4 about other forces name the right Act as not held. The Navy shown only by a trade word was missed on both sets.

## "Also close to your question"
The reply now lists the next three closest Act or Rules provisions by heading, under the passages. On 159 development questions the passages show the expected provision for 106 and the list alone has it for 15 more. No passage is displaced. The closed check found less: 1 of 8. The list is not evidence and is not counted as shown.

Listing first any Army Rule whose heading prints the number of a section shown ("Prescribed Authorities under Section 97") was tried. Offline it took the list from 13 to 15 of 39 development misses; in the application it gained one question and lost one. Not adopted.

Service words learned from the statutes themselves (words only one service's law uses) were tried for questions that show the Navy by a trade word. They recognised no further development question and were noisy. Not adopted.

The Manual's cross-references were tried as a score for provisions one link from the first three. On 186 questions the smallest boost gained 5 and lost 3; larger ones lost more than they gained on the transfer set. Not adopted. Three linked provisions recovered 10 of 71 misses, the next three by rank 24.

## Written answers (model synthesis), evaluation only
26 development questions, graded by the separate evaluator (not blind). Words only: 6 written, of which 1 acceptable, 3 usable with caution, 2 unacceptable. Meaning: 7 written, 0, 2 and 5. The rest were abstentions or malformed replies. One answer stated seven years where the governing section says one year or three months; the figure stands in another passage it cited, so the sentence check passed it. Written answers stay off.

## Configuration
The assistant searches by meaning only when the improved assistant is on and `Mimamsa:Research:Agent:Meaning:ModelDir` and `ModelSha256` are set. Exactly one of two modes applies.

- **Site:** set `VectorsFile`, `VectorsSha256` and `TokenizerSha256`.
  - The vector file is prepared on a build machine with `Mimamsa.Web --build-meaning <file>`, which prints its SHA-256.
  - The site never embeds provision text. Only the user's question is embedded, as for the passage semantic layer.
  - The same file serves the start-up generation and every generation swapped in later. The file is read once, checked against its pin, and must hold every text of that generation.
  - Otherwise that generation is served by words only, and the reason is logged. For example, a new generation whose text changed needs the file rebuilt (`--build-meaning` extends the file and keeps the old vectors), and the pin updated.
  - This is the mode for activation sites.
- **Development:** set `CacheDir`.
  - Missing vectors are embedded at start-up, and start-up waits for them (about 40 minutes for 15,255 texts on CPU when the cache is empty).
  - This mode is refused with activation on (SITE_EMBEDDING_REFUSED).

Pins, model and packaging:
- The model file and its SentencePiece tokenizer are pinned by SHA-256.
- The model is released once, when the service stops.
- The vector file is private installation data because it includes Manual notes. It is distributed with the corpus, not with the application package.
- The 569 MB model is a second model folder beside the language model. Package support for that folder is a follow-up in `build/r1_package.py`.

Check, 17 December, development library R16-mkr3c (5,145 documents):
- A pinned vector file was written from the development cache: 15,255 texts, 0 embedded, sha256 `c171c5a7…`.
- A second app served from that file returned identical evidence (text, offsets, also-close list, notices) to the cache-mode app on all 60 development questions.

## Service abbreviations (17 December)
The separate evaluator rewrote the 90 development questions as a unit officer would write them (sha256 554b96bf…, 6c9cd24c…). Before seeing them, we fixed a general list of 67 service abbreviations (cff7614d…). Results are first place / in four, in the app's ordering:

| Questions | Result | Called Navy or Air Force |
| --- | --- | --- |
| Original | 28 / 51 | 3 of 90 |
| Abbreviated | 27 / 50 | 11 of 90 |
| Abbreviated, expansion appended to the question | 28 / 48 | 4 of 90 |
| Abbreviated, expansion used only to decide the service | 27 / 52 | 4 of 90 |
| Transfer set (96), expansion used only to decide the service | 38 / 64, unchanged | 3, unchanged |

- **Adopted:** expansion used only to decide the service. It is never used for ranking.
- **Not adopted:** expansion appended to the question for ranking.
- **What did not move:** The rewrites also moved towards the service's own terms. That helps the word ranking (8/17 to 17/35) but leaves meaning ranking about where it was.

## Offline distribution (17 December)

The application package (`app/b1/build/r1_package.py build`) can carry search by meaning, given four inputs together:
`--meaning-model` (the bge-m3 folder), `--meaning-license`, `--meaning-vectors` (the file written by
`Mimamsa.Web --build-meaning` on a build machine) and `--meaning-vectors-sha256`, with `--meaning-generation` recorded.

- Only the four files pinned in `app/b1/hybrid/manifests/bge-m3.json` are copied, each checked before and after copying.
- The vector file is checked against the SHA-256 given. The configuration example then sets `Improved`, the model and
  tokenizer pins, `VectorsFile` and `VectorsSha256` (site mode; provision text is never embedded on site).
- `PACKAGE_MANIFEST.json` records the model repo, revision and licence and the vector file, its hash and corpus generation.
- The vectors belong to one corpus generation. A new corpus needs a new vector file, and the app refuses a file that lacks
  any provision text of the loaded corpus. Carrying the vectors inside the signed corpus bundle instead is a later step:
  it touches the corpus signing format, an owner gate.
