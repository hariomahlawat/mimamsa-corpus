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

## Frozen sites (supplied by Opus; appended before any F/G run)

Both sites share:
- **Binary:** bin-L1F1-frozen, built from b29544182a1ded6540766876c087cc56a8cc2b5d.
  - Web dll cc66eb56fc4a55e4…, Core dll ce90d4653a690afa…, all-dll digest d5ff1c1fa6d72d49….
- **Site:** exp18e.
- **Vectors:** c4da2e708a7121c4….
- **Policy:** 7b29f67b7d0d3f25….
- **Settings:** planner off.
- **Freeze file:** FREEZE_L1F1.md, sha 02a695fe. The design is unchanged from d90aa994.

| Site | Port | Settings | Serve script sha |
| --- | --- | --- | --- |
| L1+F1 | 5397 | ClauseCap 10, MeaningAdmissible 1, other switches off | 48489297… |
| D6fb (baseline) | 5399 | all experiment switches off | f67e6851… |

- D6fb must reproduce the D6 replies scored earlier on the development sets before F/G runs. If it does not, the original D6 binary serves the baseline, and the difference is reported before F/G.

## Development-set verification of the frozen sites (done before F/G)

**D6fb (port 5399) reproduces D6 exactly.** All 104 case and Z replies are identical. Y (9/16) and M (25/38) are equal. D6fb is the baseline.

**L1+F1 (port 5397):**
- **Keyed provisions:** 11 gains over D6 and 0 losses.
- **Section-level issues covered:** 29 → 37.
- **Sibling harm:** cases 6 → 7, Z 2 → 2.
- **Y and M:** equal to D6.
- **Against L1 alone,** four replies differ (C08, C32, C34, Z64). In C08 the s.38 gain that L1 showed does not appear. F1 frees a meaning slot, and the reorder drops s.38 below the cap. This is noted here and was not acted on. The design stays frozen.

## Result of the one-shot F/G run (19 December)

The first launch failed on a module-path error before any item was asked, so nothing was consumed. It was rerun with the module path set. The frozen scripts were unchanged: fg_ask abe362c0…, fg_gate fb89bd83…, and FREEZE_L1F1 02a695fe.
- Both sites answered all 48 items, with 0 transport errors and 0 abstentions.

| Measure | D6fb | L1+F1 |
| --- | --- | --- |
| F keyed shown (of 54) | 16 | 17 |
| F keyed in first six | 16 | 16 |
| F issues covered (of 46) | 18 | 19 |
| F sibling harm | 1 | 1 |
| G keyed shown (of 24) | 8 | 8 |
| G keyed in first six | 8 | 8 |
| G issues covered (of 17) | 7 | 7 |
| G sibling harm | 0 | 0 |

- Keyed gains: 1 (F12 s.54). Keyed losses: 0.

**VERDICT: PASS (no loss).** Under PD-L1-01, L1+F1 becomes the development reference, by owner exception. The original pre-registered FAIL on sibling harm stays on record (32015bb3, a4348caa, 0b3b2fea).

**Reading of the result:**
- **No harm:** the fresh set confirms L1+F1 does no harm.
- **Small benefit:** it confirms only a small benefit. On the development sets L1+F1 gained 11 keyed provisions. On the fresh set it gained 1 of 78 keyed provisions, and the plain-question set did not change at all. The development gains therefore generalise weakly.
- **Coverage still low:** about 31% of fresh keyed AA/AR provisions are shown at all (25 of 78). The first-six problem (stream 7) and recall remain the main gaps.
