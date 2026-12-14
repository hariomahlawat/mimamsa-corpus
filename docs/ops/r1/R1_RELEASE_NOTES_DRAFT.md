# Mimamsa Release 1 (Research Edition, Windows): release notes. DRAFT, not a release

**Not supported in Release 1: repeated live generation switching.** The web service allows one change of the served
knowledge or model generation per service lifetime, whether that change is an activation, a rollback or a withdrawal.
Every change is followed by a controlled restart (see `R1_OPERATOR_RUNBOOK.md`), so updates cause a short planned
interruption.

**Why.** Memory retention under repeated in-process switching has not been qualified (V3A-16, open). Single-generation
operation is qualified separately through the Path B evidence.

**Enforced, not just documented.** The restricted profile is the default. The unrestricted mode is refused under the
production trust list. A further change in the same process is refused with `RESTART_REQUIRED`.

**Known limitations to state at release** (to be completed from the accepted Path B evidence):
- The memory profile in single-generation operation. P1 is pending; the P1a pilot was descriptive only.
- The availability cost of each update or rollback, which is the restart duration (P2 is pending).
- Excluded and withdrawn documents, as recorded in the exception register, which is pending owner adoption.
