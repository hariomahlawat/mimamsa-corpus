# Staged exclusive window: plan and prerequisites (2026-12-10)

**Owner direction (2026-12-10, decision D):** "Approval in principle is granted for the exclusive execution window.
Resolve the remaining engineering prerequisites, consolidate the approved corrections, establish the exact input pins
and coordinate resource availability with Codex and Fable. Use a staged window: first construct the replacement signed
development release; thereafter conduct independent reviewer-controlled reproduction and exact-release lifecycle
verification. Maintain all existing RAM, disk, isolation and disclosure safeguards."

Nothing here starts a run. Stage 1 starts only when every Stage 1 gate below is met and recorded in
`CLOSURE_REGISTER.md`. The producer never starts Stage 2 (Codex controls it). No merge into `main`, production
activation, legal-authority promotion or protected evaluation in either stage.

## Host and caps (measured 2026-12-10 05:19 IST)

| Resource | Value | Cap / floor used in the window |
|---|---|---|
| RAM | 15.8 GiB total | build job object 4 GiB (Budget A), 2 workers, below-normal CPU and I/O priority; abort if free RAM < 2 GiB |
| CPU | 12 logical | at most half (6) for any producer job |
| E: | 18 GiB free (306 GiB) | floor 10 GiB; **no build output on E:** (only logs < 100 MB) |
| C: | about 125 GiB free | floor 5 GiB; build root, caches and scratch sites on C: |

MKR-1 used 13.1 GiB and 11.1 GiB of disk; the plan for MKR-2 is 1.3–1.6× that, all on C: (≤ 40 GiB peak), so both
floors hold with a wide margin. P1b measured 1.646 GiB peak for 3,314 documents; the linear projection for the
5,471-document MKR-2 selection is about 2.7 GiB (68% of the 4 GiB cap).

## Stage 1: replacement signed development release (producer-run)

**Proposed:** earliest start **2026-12-10 22:00 IST**, end by **2026-12-11 03:30 IST**. If any gate below is not met by
20:00 IST, it moves to the next night at the same times. Outside Indian working hours.

**Gates (all required before start):**
1. Consolidated replacement r2 pushed and screened: r1 `305d045b` plus R2-B1 (quotation gate incl. UNDETERMINED /
   NOT_CHECKED discovery-only), R2-B2 (soft-mask fail closed), R2-B6 (application-release fingerprint), R2-B10
   (`aa7a0f2d`) and R2-B3/C3 (index pins). Regression suites re-run on r2 with no new failures against r1.
2. B3: `config/miml/index_pins.json` holds authenticated pins; strict checks on the real store exit 0.
3. Pins fixed in the register: Git r2 SHA; HF `stream-a-mkr2` `0be2b74d4dfaa6157e8109f9310854e63c035770` (D-3
   generation `CG-20261209-streama-c14-ae63b116`, GENERATION.json `9fea65d7…`); HF `main`
   `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` unchanged; MKR-1 base and `88dfcc5d`, `46464edd` preserved.
4. Codex and Fable confirm no heavy job of theirs overlaps the window (coordination note below); producer agents idle.
5. Preflight script: disk floors after the planned peak, free RAM ≥ 6 GiB at start, development keys only, no
   `mimamsa_b1*` or active installation touched, isolated scratch database and site names (`v3r2_*`).

**Sequence (each step stops the stage on failure; nothing is retried with a relaxed gate):**

| # | Step | Finding | Estimate |
|---|---|---|---|
| 1 | Preflight and pin capture | — | 5 min |
| 2 | WP-1 real-corpus empty-list audit, extended to count the soft-mask-without-/Matte population (B2 measurement) | V3A-01, V3A-06, V3A-14 | 15–40 min, ≤ 4 GiB, 2 workers |
| 3 | F-2 S2 re-measure over 4,302 PDFs (completeness classes incl. UNDETERMINED) | V3A-07 | ≤ 60 min CPU, ~2 GiB |
| 4 | **Decision point (recorded, not owner-gated):** affected copies from steps 2–3 are refused at import (fail closed); no published evidence is regenerated in the window. A regeneration proposal, if needed, follows with the measured population | B2 | — |
| 5 | MKR-2 FULL build on the MKR-1 base, pinning the D-3 generation, under the 4 GiB job cap | CA-02, CA-06 | 60–90 min |
| 6 | Real S8 release gate with the pinned indexes (refuses signing on any finding) | V3A-05 | one pass, < 2 GiB |
| 7 | Sign with development keys; S9 verify; record the bundle digest, application-release fingerprint (B6) and build-input digest | V3A-12, B6 | 10 min |
| 8 | HF upload of the release record to `stream-a-mkr2` (versioned, non-destructive), re-download at the pinned commit and SHA-256 verify; record the HF commit in git | governance | 15 min |

**Stage 1 output:** the signed development release pin (bundle SHA-256 + HF commit + Git SHA), handed to Codex in a
new handoff file. No activation outside disposable scratch sites.

## Stage 2: independent reproduction and exact-release lifecycle (Codex-controlled)

**Proposed:** earliest **2026-12-11 22:00 IST to 2026-12-12 06:00 IST**, or as Codex schedules it. The producer pauses
all heavy work and provides only read access to pins and records.

Scope (Codex decides method and acceptance):
- Codex's own fresh-cache rebuild and digest comparison against the Stage 1 pin;
- exact-release S5–S9, offline-media install, activation, withdrawal, rollback, crash and recovery;
- **B7:** production-equivalent swap lifecycle at corpus scale (N=20, 40–60 min, 2–4 GiB RAM, 3–4 GiB disk),
  repeated generation switches, and the native-retention investigation (Release, N ≥ 200 with private-bytes and
  handle sampling; residual: +0.21 MB per switch at N=60 with a flat GC heap);
- clean full .NET Release suite on an idle host (the loaded-host flakes of 2026-12-09 are to be re-checked);
- the served D-3 lineage and a reviewer-signed synthetic substitution test.

Producer preparation for B7 (before Stage 2): a documented N ≥ 200 switch harness on the lifecycle branch with
private-bytes, GC-heap and handle sampling per switch, run only at fixture scale; no tool installs without asking.

## Coordination

- **Codex:** this plan and the r2 handoff are committed on `claude/v3-streamA-exec`. Codex confirms Stage 2 timing
  and that it runs nothing heavy during Stage 1.
- **Fable:** asked to keep heavy jobs out of both windows.
- Both stages log start, end, peaks and any abort in `CLOSURE_REGISTER.md`.
