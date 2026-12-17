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

## What did not help
- Fusing word search with meaning at equal or half weight (no gain).
- e5-small (no better than words alone); the Manual's narrative chapters; heading-only vectors.

## Limits
- Four in ten unseen questions still miss the expected provision.
- On the 73 earlier practice questions, 4 lose a graded passage from the first three. Those questions had shaped the phrase table.
- A separate everyday-word list written by the developer reached 45 of 60 held-back Act questions in the first three (29 here) but 22 of 50 Rules questions when ranked alone (25 here in whole answers). It was searched over the Act and Rules only, was adjusted on development questions, and is hand-written; it is kept as a comparison arm and not adopted.
- All expected answers are Acts or Rules, so effects on questions answered only by Regulations were not measured.
- The held-back questions were scored twice for this method (once offline, once for the final build), counts only.
- The "may not answer" warning now appears when no provision stands out in similarity. It is weak: 23 of 71 development misses flagged, 12 of 115 hits.

## Configuration
Off unless `Mimamsa:Research:Agent:Meaning:ModelDir`, `ModelSha256` and `CacheDir` are set together with the improved assistant. Refused with activation on, as any embedding on site is. The vector file (about 62 MB) is prepared in advance; without it the first start takes about 40 minutes. The model file is 569 MB.
