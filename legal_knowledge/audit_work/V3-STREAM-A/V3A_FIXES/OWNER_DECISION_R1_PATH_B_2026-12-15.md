# Owner decision: Release 1 follows Path B (2026-12-15)

**Decision (owner, in chat, 2026-12-15): "Approve Path B".** This answered the question: "Do you approve Path B for
Release 1: one generation change per restart, with a restart for each update or rollback?"

**What it covers** (C3 r4.1 §4, §6; consolidated report §6, §8 item 1):
- Release 1 serves one generation per process. At most one in-process generation change is allowed; the RESTRICTED
  profile is the default and is enforced by code (`claude/r1-restricted-profile`, 22475218).
- Every activation and every rollback is followed by a controlled restart. Emergency rollback is
  restart → rollback → restart. The availability cost is accepted.
- Repeated live switching is NOT part of Release 1. V3A-16 stays OPEN, as a separate qualification for that
  capability.

**What it does not cover:**
- **Still open with the owner:** the P1 allowances G and H, the reading of V3A-16, the C3a parameters and
  C3a-S1, the exception register, the isolated-target host, and any AI model. The expected release cadence was not
  stated.
- **Not touched:** the signing HOLD, Codex acceptance of the R1 candidate and its Path B evidence (P1–P6),
  production activation, and merge to main. No acceptance criterion or threshold is changed.
