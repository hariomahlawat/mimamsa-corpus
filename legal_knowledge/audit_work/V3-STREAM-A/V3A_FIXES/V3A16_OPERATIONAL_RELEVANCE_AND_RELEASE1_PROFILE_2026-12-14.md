# V3A-16: operational relevance of the 0.05 MiB/switch limit, and a proposed Release 1 deployment profile (2026-12-14)

**Status.** This is an assessment and a proposal for the owner. It changes no acceptance criterion and waives nothing.
- The original adverse GROWING result, all lifecycle evidence and V3A-16 itself remain as recorded. V3A-16 stays
  **open**.
- Nothing here is executed.
- Signing stays on HOLD. No product modification is proposed.

**Owner direction (2026-12-14).**
- Keep developing C3 r3 with replicate runs, but do not authorise a large corpus campaign yet.
- Assess how operationally relevant the 0.05 requirement is.
- Propose a Release 1 (R1) profile.
- Decide whether repeated live switching can be qualified separately without blocking the first Research Edition.

## 1. What a "switch" is operationally

- **A generation switch happens only when an offline knowledge release is activated or rolled back** (C16 knowledge
  release architecture §7; B06 activation journal).
  - Admin uploads and publication write to the `site` schema and do not create a generation (C16 release
    architecture, data class 4; CONTINUOUS_DOCUMENT_INGESTION).
  - Ordinary use therefore causes no switches.
- **Release cadence is not documented anywhere in the repository.** Releases arrive on removable media, are verified
  and are activated by Admin. The figures below assume monthly, weekly and daily cadences. **[OWNER: the expected
  cadence]**

## 2. Scale of the limit against the system

| Quantity | Value | Source |
|---|---|---|
| Origin of 0.05 MiB/switch | "a quarter of the +0.21 MiB/switch residual seen in Release N=60 … at most +10 MiB over 200 switches" | `LifecycleSummary.DefaultLimits` comment. The limit was set from a fixture measurement, not from an operational budget |
| Corpus web-process private memory | 1,592–2,199 MiB between switches; 2,685 MiB peak just after the first switch | B7 corpus N20 record |
| Peak during a live switch (both generations resident) | ≈ 2.2–2.4 GB | Offline install runbook §6 |
| Size of one resident generation | of the order of 1 GiB (the peak minus the steady level) | the same two records |
| Host | 15.8 GiB RAM (development desktop); the OG-1 target host is not yet measured | — |

**Accumulated growth at exactly the limit, if the process is never restarted.**

| Cadence (switches per year) | 12 | 52 | 365 |
|---|---:|---:|---:|
| At 0.05 MiB/switch | 0.6 MiB | 2.6 MiB | 18 MiB |
| At 1 MiB/switch | 12 MiB | 52 MiB | 365 MiB |

For comparison, the threshold that matters operationally:
- if an owner-set allowance G of unexplained growth before a restart were 256 MiB (about 1.6% of the current host),
  the per-switch rate that would reach it in a year is **21 MiB/switch at monthly releases, 4.9 at weekly and 0.70 at
  daily**;
- G is **[OWNER]**; 256 MiB is illustrative only.

**Assessment.**
- At any plausible release cadence, 0.05 MiB/switch is **one to two orders of magnitude below operational
  relevance** for an unrestarted process. It is about 1/20,000 of one generation.
- The failure that matters operationally is **retention of a whole generation**, or of handles or threads, on each
  switch. That would show up as roughly +1 GiB per switch.
  - The existing corpus N20 evidence already excludes this decisively.
  - The adverse run's `private_mb` slope 95% CI was −14.0 to +13.7 MiB/switch. B7 corpus N20 was BOUNDED, and handles
    and threads were flat.
  - `GenerationHost.ReleasedSlots()` weak references showed 0 released slots alive in the fixture runs
    (ACTIVATION_LIFECYCLE). This has not been shown at corpus scale.
- What the existing evidence **cannot** exclude is slow drift of roughly 1–14 MiB/switch over hundreds of switches.
  That matters only for a process that performs many switches without restarting.
- **The 0.05 limit therefore governs "unrestricted repeated live switching", not normal use.** This assessment does
  not change the limit. Whether a different limit should apply to any capability is an owner decision.

## 3. Proposed Release 1 deployment profile (Path B)

**Scope of R1.**
- Single-generation operation.
- Knowledge updates by authenticated offline release, with **at most one activation (or one activation plus one
  rollback) per web-process lifetime**, followed by a controlled service restart.
- Unrestricted repeated live switching is **not offered** in R1, and V3A-16 stays open against it (section 4).

**Not a substitute for correction.** The restart is a step in the update procedure, triggered by an activation. It is
not periodic, and it is not presented as fixing V3A-16.
- The earlier instruction "do not introduce periodic restarts as a substitute for correction" is respected:
  - V3A-16 is not closed by this profile;
  - no restart schedule is introduced;
  - the per-switch retention is still measured and reported before each restart (P3).
- **[OWNER: confirm that activation-triggered restart in R1 is acceptable on these terms]**

**Procedure, using existing mechanisms (no product change).**
1. Verify the release bundle offline. The checks are: signature against the trust list, `SHA256SUMS`, the MKR-1 schema
   and strict C16 validation, and for a delta, base = ACTIVE.
   - Development keys only until signing leaves HOLD.
2. Stage, then run the smoke test. The old generation keeps serving.
3. Activate through the journal: a live switch, with admission stopped for about 4–5 s.
4. **Controlled restart of the web service.**
   - On start, the service refuses to serve until the journal shows no in-flight transaction and its loaded generation
     equals the journal head (B06 §3).
   - It therefore comes back only on the activated generation.
5. **Rollback** follows the same path: journal rollback, then a controlled restart. The previous generation's verified
   index is reopened without a rebuild (ADR-0007).

**Evidence required to qualify R1.** Each item is pre-registered before it runs. None reuses the C3 statistics as a
shortcut.

| # | Evidence | Acceptance (proposed, **[OWNER]**) | Estimated cost |
|---|---|---|---|
| P1 | **Normal-use memory stability.** Corpus scale, one generation, sustained reader load, no switches. A harness soak mode is needed (test code only) | A pilot (P1a, about 3 h) characterises the noise first. Then pre-register a growth limit in MiB/hour, derived from the owner's allowance G and maximum uptime H (e.g. G/H), and assess it with batch means over replicate soaks. Handles and threads use a step test. **Normal-use stability is required, not waived** | Pilot 3 h. Soak 2 × 24 h if the pilot noise allows it at that size, otherwise more; fixed before it runs |
| P2 | **Activation-and-restart cycles.** K = 10 cycles of activate, restart, verify, alternating A and B on the existing two-generation site | Every cycle: journal head = loaded generation; 0 mixed responses; the post-restart steady level (after its warm-up) falls inside the fresh-start band from P1a; restart time measured | About 10 × (33 s switch + 2–3 min restart and warm-up + 5 min reader probe) ≈ 1.5–2 h |
| P3 | **Retention visibility.** For every P2 cycle, record private memory, handles, threads and released slots before the restart | Reported in full; no acceptance gate. This keeps any per-switch retention visible rather than hidden by the restart | Included in P2 |
| P4 | **Rollback.** Activate, roll back, restart, then verify withdrawals, user data and journal | All checks pass; this is the existing OPS_JOURNEY scope, re-run on the R1 candidate | About 30 min |
| P5 | **Authenticated update refusal.** Tampered, unsigned, wrong-base and wrong-namespace bundles | All refused with nothing applied (existing fixtures N23–N28 and contract tests, re-run on the candidate) | Minutes |
| P6 | **Two-generation peak.** Peak memory during a live switch on the target host | Peak below the host's headroom with the owner's margin. Measured on the OG-1 host before deployment | One switch |

**Total machine time for R1:** about 2–3 days, dominated by P1. The corpus site already exists, so no corpus rebuild
is needed.

**Residual risks of R1.**
- Drift slower than P1 can resolve, over uptimes longer than the soak. This is mitigated by the restart at each
  activation, and by P1's rate limit being tied to the declared maximum uptime.
- One live switch per lifetime still runs the switch path. The per-switch retention is recorded (P3) but is cleared by
  the restart rather than proven absent.
- Each activation costs a restart outage, of a length measured in P2. Users see 503 during it.
- Operator error. The procedure must be in the runbook, and a restart skipped after an activation would leave the
  process in the unqualified regime.
- The host is a shared development desktop; the OG-1 target host is not measured.
- Development keys only.

## 4. Can unrestricted live switching be qualified separately (Path A)?

**Yes, as a separately named capability: "repeated live generation switching without restart".**
- It stays unqualified, with V3A-16 open, until the pre-registered C3/C4 replacement predicate (C3 r3), or a
  correction, establishes it.
- R1 does not depend on it, provided that:
  - the R1 runbook requires the restart after each activation or rollback;
  - the R1 release notes state that repeated live switching is not a supported mode;
  - nothing in R1's evidence claims the V3A-16 acceptance predicate is met.
- The original adverse GROWING result stays on record unchanged under both paths.

C3 r3 (Path A) and its cost are in the C3 r3 record. The comparison of the two paths is in section 5 of that record
once C2c is analysed.

## Correction (appended 2026-12-14 after Fable's review of C3 r3; the text above is left as first committed)

The proposed profile text "at most one activation, or one activation plus one rollback, per process lifetime" is
**wrong for the built profile**. The R1 enforcement (`claude/r1-restricted-profile`) allows **one in-process
generation change in total** (`MaxLiveSwitches = 1`; since 15c4cf9f it also bounds load attempts). An emergency
rollback after an activation is restart → rollback → restart, with the bad head served between the restarts unless an
offline rollback with the service stopped is shown to work (C3 r4 §4.1). The host for P6 is the development desktop;
OG-1 is unmeasured.
