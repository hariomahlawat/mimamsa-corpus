# Mimamsa Release 1 (Research Edition, Windows): release notes. DRAFT r2, not a release

## Not supported in Release 1: repeated live generation switching

After its start-up load, the web service allows one change of the served knowledge or model generation: an
activation or a rollback. Before the next change, the service must be restarted (see `R1_OPERATOR_RUNBOOK.md`).

Each update or rollback therefore includes a planned interruption while the service restarts.

Document exclusions (withdrawals) are not generation changes and need no restart. Their operator command is still
open.

## Why

Memory retention under repeated in-process switching has not been qualified (V3A-16, open). Single-generation
operation is **to be qualified** through the Path B evidence P1–P6. Only the P1a pilot has run, and it was
descriptive only.

## Enforced, not just documented

- The restricted profile is the default.
- The unrestricted mode is refused unless development trust is configured.
- A further change within the same process is refused before anything is journaled, and the current generation keeps
  serving.

## Known limitations

These are to be completed from the accepted Path B evidence:
- **Memory in single-generation operation.** P1 is pending.
- **Interruption per update or rollback.** P2 is pending. About 35–66 s on the development host; not measured on the
  target.
- **Excluded and withdrawn documents.** These are recorded in the exception register, which awaits owner adoption.
