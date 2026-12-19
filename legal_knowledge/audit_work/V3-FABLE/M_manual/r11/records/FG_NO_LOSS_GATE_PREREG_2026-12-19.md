# Fresh F/G no-loss gate for L1+F1 (PD-L1-01), pre-registered 19 December 2026

**Owner decision PD-L1-01, 19 December:** L1 (per-clause lanes, cap 10) with F1 is approved as the development reference, **conditional on the frozen fresh F/G evaluation showing no loss**.
- The original pre-registered result stays a FAIL on sibling harm, as recorded at 32015bb3, a4348caa and 0b3b2fea. This approval is an exception, recorded separately.
- If F/G fails, D6 remains the development reference and the reasons are reported. Nothing is tuned against F/G.

This record freezes the design and criteria **before** any F/G item is asked of any site. The F/G questions and keys are not disclosed here, only their hashes.

## Frozen inputs

| File | sha256 |
| --- | --- |
| FRESH_CASES_F.json (24 case studies) | d2d7568311e127e85d9ecae5d722e53447276e4a5973eda91cead0c1a004efce |
| FRESH_CASES_F_key.json | 221672e0caa25692ef1619d46bb9f7c33ba353a66894cf71d014691bf95eb6b6 |
| FRESH_PLAIN_G.json (24 plain questions) | 4cf8ac38958a9597c807fe039c226d79f7c136bfbaa78be67755d1e27f7bee34 |
| FRESH_PLAIN_G_key.json | b442dc1a1381febd0673e2a25f818004d755ece2d72e6bb35e4671dc885b6e9c |
| fg_ask.py (asks each item once; one retry only on a transport error) | abe362c01085143e7439acfa166630eb1419e1468f49cc8e73d3f46913207312 |
| fg_gate.py (scorer and verdict) | fb89bd83fe534f5f924f429113c8c7f9bb3e39a3db8bc4b5ddb6c75a7f62b6bf |
| devret_index_v3.json (provision-page index) | ca8bf41e9a4015a3882447c095a14a61b894fb0b7f26bdb30314360354b7e34f |

The two sites are D6 and frozen L1+F1, both on D6 vectors c4da2e70. Opus will supply binary hashes, DB names and settings before the run, and they are recorded here when supplied. Neither site may change after that.

## Measures

The measures cover Army Act and Army Rules keyed provisions only, credited at section level by the gate_sec2 rule:
- the item's own heading; otherwise
- the last heading on the page before the item's start offset; otherwise
- the provision continuing from earlier pages.

Each measure is computed separately for F and for G:
- keyed provisions shown, over all shown items (up to 10);
- keyed provisions within the first six items;
- issues covered (issues with at least one AA or AR provision, at least one shown);
- sibling harm, using the six sibling groups of the development gate, unchanged.

## Verdict rule: PASS only if every condition holds

| # | Condition |
| --- | --- |
| 1 | No transport errors on either site, otherwise the run is invalid. An invalid run is reported and repeated only for the failed transport. |
| 2 | For F and for G: L1+F1 keyed shown ≥ D6. |
| 3 | For F and for G: L1+F1 keyed in the first six ≥ D6. |
| 4 | For F and for G: L1+F1 issues covered ≥ D6. |
| 5 | For F and for G: L1+F1 sibling harm ≤ D6. |
| 6 | Zero keyed losses: no provision shown by D6 is absent from L1+F1. |

## Reported, not gated

- Abstentions.
- The misleading-provision measure that the owner asked for (PD-L1-01 item 6). It is not yet designed, so it cannot gate this run. Once frozen, it will be applied to both sites' saved replies.

## Known limits, fixed now

- Two keyed refs (r.172 and s.169A) are absent from the provision-page index. Neither site can be credited for them, so the effect is the same for both.
- AI-authored set and key, with Fable self-audit. This is not independent legal verification.
- One run only. Any result is final for PD-L1-01.
