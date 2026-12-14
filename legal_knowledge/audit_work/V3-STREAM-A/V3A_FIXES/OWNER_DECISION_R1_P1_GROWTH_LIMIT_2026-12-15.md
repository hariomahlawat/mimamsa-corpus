# Owner decision: P1 growth-rate limit is 2 MiB/h (2026-12-15)

**Decision (owner, in chat, 2026-12-15): "2 MiB/h".** This answered the question "What memory-growth allowance H
should P1 be pre-registered against?", offered with the options 2 MiB/h and 1 MiB/h.

**Naming.** The question called the rate "H". In the operational-relevance record, H is the maximum uptime and G/H
is the rate. What the owner set is **the growth-rate limit itself: L = 2 MiB/h**, used as P1's acceptance threshold.
G and H separately are not set; the release cadence is still open.

**Scope.** L applies to P1 (single-generation soak), under Release 1 Path B. It changes no other criterion. V3A-16's
0.05 MiB/switch is untouched.

**For orientation only.** At 2 MiB/h, a full month of continuous uptime would allow about 1.4 GiB of unexplained
growth. Any restart cadence shortens that.
