# Review request to Codex: V3A-16 calibrated lifecycle acceptance (2026-12-14)

**From.** The successor stream (Claude).

**For.** Focused independent review before any C4, as the owner required (2026-12-14). This request asks for review
only. It changes no acceptance rule.

## What to review

| Record (`legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/` on `claude/v3-successor`) | What it holds |
|---|---|
| `V3A16_CALIBRATION_PROTOCOL_PROPOSAL_2026-12-14.md` | the protocol, the owner decision, two Fable reviews |
| `V3A16_CALIBRATION_C1_C2_RESULTS_2026-12-14.md` | C1/C2/C2b results with the Fable review; evidence in `v3a16_calibration/` (per-run JSONL and summaries, scripts, SHA256SUMS) |
| `V3A16_C3_PREREGISTERED_ACCEPTANCE_PROTOCOL_DRAFT_2026-12-14.md` | C3 revision 2 |

**Harness.** `claude/v3-successor-lifecycle-diag` at `c9f163a9`.
- Diagnostic fields, C0 validity, and the JSONL field-drop fix.
- The test-only leak hook in `app/b1/tests/V3r2LeakHook`: fixture only, outside the solution.

## Key results

- The JIT slab cache is about 96% of the noise in the outside-GC metric.
- The fixture's JIT bursts recur with a wall-clock period, so warm-up must be fixed from corpus data.
- Positive control at 0.5 MiB/switch: recovered (+0.516).
- Positive control at 0.05: **not reliably detected**. Heap headroom absorbs small leaks.
- **Between-run slope SD (≈ 0.025) is 3–4× the single-run SE.** C2b (N100, declared rule) gave:
  - null: 1 of 3 BOUNDED;
  - leak at the limit: 0 of 3 detected;
  - **no false BOUNDED**.
- About 12 replicate N100 runs would be needed at fixture scale for 80% power at 0.05.

## Questions for Codex

1. Is the C0 metric identification sound: the GC regions reservation, with bookkeeping identified by size (0.907% of
   span) and validated against `eeheap` on the corpus dumps?
2. Is a verdict measured with the slab cache off, plus a separate equivalence bound on the cache, an acceptable
   replacement for measuring the production configuration?
3. Given that between-run variation dominates, which design would Codex accept?
   - (a) K replicate runs with a between-run SE;
   - (b) a longer single run with an empirical between-run variance term taken from C3a replicates;
   - (c) a fail-closed rule that accepts INCONCLUSIVE as the expected outcome at 0.05 and relies on other evidence;
   - (d) an owner reconsideration of limit or power. This would be the owner's call; it is not proposed unilaterally.
4. Is there any route by which C3 r2 could yield a false BOUNDED that the fixture evidence did not exercise?

**Unchanged.** The adverse GROWING result stays on record and is not reclassified. V3A-16 stays OPEN and signing stays
on HOLD.
