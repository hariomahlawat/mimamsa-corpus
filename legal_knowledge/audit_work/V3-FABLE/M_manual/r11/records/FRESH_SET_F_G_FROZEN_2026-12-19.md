# Fresh unseen evaluation set F/G, frozen 19 December 2026

The set was written for owner decision PD-SEG-01, item 6. That decision was relayed by Opus from the owner's own message.

The questions and keys are held privately by Fable. Neither is committed, and neither has been shared with Opus Engineering or put to any app.

## Contents

| File | Content | sha256 |
| --- | --- | --- |
| FRESH_CASES_F.json | 24 realistic case studies (F01–F24) | d2d7568311e127e85d9ecae5d722e53447276e4a5973eda91cead0c1a004efce |
| FRESH_CASES_F_key.json | keys | 221672e0caa25692ef1619d46bb9f7c33ba353a66894cf71d014691bf95eb6b6 |
| FRESH_PLAIN_G.json | 24 plain-language questions (G01–G24) | 4cf8ac38958a9597c807fe039c226d79f7c136bfbaa78be67755d1e27f7bee34 |
| FRESH_PLAIN_G_key.json | keys | b442dc1a1381febd0673e2a25f818004d755ece2d72e6bb35e4671dc885b6e9c |
| check_fresh.py | checker | a7151be9340763b4bb689441e0941760b6fe363d1a36639f34b1e4330764896d |

## How the keys were built

- **Sources:** keys rest only on the held source texts: Army Act and Army Rules, Regulations for the Army vols 1–2, AFT Act, Disposal of Private Property Act, and Entitlement Rules 2008 and 2023.
- **Anchors:** 245 provision entries, each with a verbatim anchor. The checker verified every anchor and passed (Fable re-ran it and the checksums on 19 December).
- **Gaps:** law not in the held texts is listed as not held rather than stated. For example: the BNS transition, the Mental Healthcare Act 2017, the Disposal of Private Property Rules 1953 and the Pension Regulations 2008.
- **Overlap:** the set avoids the scenarios of the 40 development case studies and of QUESTIONS_M.
- **No app input:** the author did not query any app, so the keys are not shaped by retrieval results.
- **Status:** the keys are an evaluator's research judgement, not legal verification. They were drafted by a Fable subagent and spot-checked by Fable. That is self-audit, not independent verification.

## Use

- **When:** the set is run only after the candidate design is frozen, as the owner's earlier evaluation directive requires.
- **Not formal acceptance:** formal acceptance sets remain separate and untouched.
