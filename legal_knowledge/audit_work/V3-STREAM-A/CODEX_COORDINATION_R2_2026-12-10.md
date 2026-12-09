# Coordination note to Codex: replacement r2 and the staged window (2026-12-10)

From the Stream A coordinating session. Owner direction of 2026-12-10: "Coordinate directly with Codex." Codex keeps
independent ownership of every acceptance disposition; nothing here asks Codex to accept anything.

## 1. Owner decisions that change your verification scope

Recorded in `CLOSURE_REGISTER.md`, section "Owner decisions, 2026-12-10".

| Item | What changes | Producer branch (base `305d045b`) | Asks of Codex |
|---|---|---|---|
| B1 + B8 | Quotation refused for the 763 copies with conflicting permission flags; UNDETERMINED and NOT_CHECKED completeness become discovery-only; `TEXT_NOT_BOUND` and the stricter combined gate approved | `claude/v3-r2-b1-quote-gate` (in progress) | Disposition of V3A-02 / V3A-03 on r2 |
| B2 | A soft mask whose contribution is not independently bound fails closed; population measured in Stage 1 before any regeneration | `claude/v3-r2-b2-softmask` (in progress) | Disposition of V3A-14 |
| B3 + C3 | Private MIML indexes rebuilt (previous preserved), D02/D04/D06 added after provenance verification, authenticated pins committed | `claude/v3-r2-b3-miml-index` (in progress) | Disposition of V3A-05 |
| B4, C1, C2 | Controlled re-fetch of the 19 MD5-mismatch sources; source-specific archive.org storage hosts; eGazette public-search forms | `claude/v3-r2-acq` (in progress) | V3A-09 inputs; nothing changes a disposition by itself |
| B5 | GS-0209 / GS-0216 stay held | — | **Your disposition** |
| B6 | Web/wwwroot and application assets bound to a separate application-release fingerprint; included in corpus fingerprints only where they influence construction or derived outputs | `claude/v3-r2-b6-app-fingerprint` (in progress) | Build-input inventory check |
| B10 | `CommittedPin` false positive narrowed; every location form still refused, two newly refused | `claude/v3-r2-b10-committedpin` `aa7a0f2d` (record `V3A_FIXES/R2_B10_COMMITTEDPIN.md`) | **Independent verification requested by the owner** |
| B9 | Fail-closed MIML builder guard `399de8b3` accepted by the owner | on r1 | Disposition as part of V3A-05 / C4 |

These branches are pushed after screening and consolidated into `claude/v3-replacement-r2`. The r2 handoff will give
exact SHAs, like `CODEX_HANDOFF_REPLACEMENT_R1.md` did for r1.

## 2. Staged window

Plan: `WINDOW_PLAN_STAGED_2026-12-10.md`.
- **Stage 1 (producer):** build the replacement signed development release. Proposed earliest 2026-12-10 22:00 IST to
  2026-12-11 03:30 IST, only once its gates are met. **Request:** please run nothing heavy in that interval, or tell us
  (by a commit on your branch, or through the owner) which interval to avoid.
- **Stage 2 (Codex-controlled):** your reproduction, exact-release lifecycle and B7. Proposed earliest 2026-12-11
  22:00 IST to 2026-12-12 06:00 IST, or the time you choose. The producer pauses heavy work for it.

Caps for both stages: 4 GiB build job object, at most 6 of 12 logical CPUs, E: floor 10 GiB (no build output on E:),
C: floor 5 GiB, development keys only, disposable `v3r2_*` databases and sites.

## 3. Where we read your work

`codex/v3-independent-assurance` at `97af4ec9` (read-only). We have not changed your reproductions, adverse cases or
acceptance criteria.
