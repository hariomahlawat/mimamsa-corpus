# V3 successor: morning handover (checkpoint, not a closure)

Producer: Claude, the local engineering agent. Owner directive of 13 Dec 2026, consolidated autonomous overnight mandate.

**Nothing in this handover is an independent acceptance:**
- no merge to main;
- no HF write;
- no AUTH-LEDGER change;
- no production activation;
- no protected evaluation.

## A. Pins and branches
- **Baseline:** 773a689f, the signed candidate `R16-mkr2e-0be2b74d-20261210-21a0f1bb`, preserved and re-verified
  22,484/0/0 after the journey. Codex dispositions at 61917672.
- **Successor:** `origin/claude/v3-successor` = `67f0d147c1eb548f98a66e00388cbc1e48aecf3b`.
  - Commits: 6d9110cd, 25da1293, 974b1b2a, 90c8bf10, 817a0558, 4b22e3ba, 5be6cf74, 47fd0790, 400466e1, 67f0d147.
  - 67f0d147 is labelled "records: wording" but also carries the `c16-s3c-install.yml` FIXTURE-label CI change, swept in
    by `commit -am`. It was not rewritten.
- **Diagnostic-only, local:** `claude/v3-successor-lifecycle-diag` = successor 90c8bf10 + harness 612206fe + 7c3a90af.
- **Gate implementation identity:** 258a2116…, measured; no `tools/` change.

## B. Changes and records
(see `legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/SUCC_*.md`)

## C. Tests
- **.NET Release:** 890/890 at 47fd0790. .NET code is unchanged to 67f0d147.
- **Python at 67f0d147:**
  - contract 9F, importer 479P, parity 2F, kbuild 529P/1S, repo 6 collection errors;
  - every failure also occurs on clean 773a689f.
- **Targeted:** journal differential 31/31; CAS 18/18; C3 30/30; containment and gate 61/61.

## D. Journeys and lifecycle
- **Lifecycle (fixture):** N1000 and two N200 runs, all BOUNDED, gc_server False. Switch at 1,000 takes 1.85 s (was
  37.7 s).
- **FIXTURE restore journey (67f0d147):** 2 of 3 tests pass. It fails `acc_surface_inventory_fully_covered` because
  four research routes are never swept; this gap exists at 773a689f. The three earlier failures are preserved.
- **B7 corpus N20 (MKR1 FULL ↔ MKR2E FULL, successor code):**
  - BOUNDED, gc_server False, 0 hard failures.
  - Private −6.7 MiB/switch at a 1.6–2.2 GiB level.
  - Switch flat at 26–39 s (first switch 71 s cold).
  - 503 rate 0.36%, reader p99 70 ms.
  - jit_methods +82/switch, noted.
- **mkr1-ops (historical evidence only):** 120 of 121 checks pass.
  - Completed: install, FULL import and staging, DELTA import and application, live switch B→D with correct served sets,
    exclusions.
  - It stopped at the same research-route coverage check (D-withdrawn), so **backup, restore and rollback were not
    reached**.

## E. Successor build
- **One uninterrupted fresh-cache S0–S9 build** of exact pin 67f0d147: 22:45–01:05, exit 0, no resume. Every corpus
  file was fetched again (2.34 GB); new out-root.
- **Launch:** gate identity measured as 258a2116. Adaptive guard: 4.52 GiB available and 20.85 GiB commit headroom
  (rule: ≥ 4 and ≥ 8).
- **Bundle:** 22,484/0/0. **Byte-identical to the signed candidate**, including SHA256SUMS 9cc0e5a4 and the signature
  67b6f448.
- **`validate_bundle`:** development mode with the dev trust list, ok = True.
- **S8 public reconcile:** differs from Stage 1 only in `corpus_tree_sha256`, the open cache-history field.
- **Record:** `SUCC_BUILD_RECORD.md`.

## F. Adverse evidence and findings for Codex
- **10 gate-test regression:** caused by my kbuild pin-override refusal, then reverted. The pin override is still
  accepted for a DEVELOPMENT real-source build; this residual is open.
- **Research-route acceptance coverage gap:** pre-existing at 773a689f.
- **Residual switch growth:** about 1.2 ms per switch, from full re-verification on every read; kept by decision.
- **Attempts refused before any work, all preserved:** lifecycle attempt 1 (root name), journey attempt 1 (mistyped
  pin), Python suite attempt 1 (no worktree), B7 harness attempt 1 (missing data folder).
- **Corpus jit growth:** `jit_methods` +82/switch at corpus scale. Noted, not limited.

## G. Not done / next
1. **Research-route acceptance coverage.** Codex is asked to decide the expected disclosure behaviour of the four
   `/api/research/*` routes in the S3 surface sweep (routes are off by default). Until then:
   - the FIXTURE restore journey and mkr1-ops stop at that check;
   - backup, restore and rollback at MKR1 scale are unverified on the successor.
2. **Pin override:** decide on the residual. The gate tests currently depend on the override.
3. **`corpus_tree_sha256`:** decide the disposition of the cache-history field. Fresh and resumed caches both differ
   from Stage 1.
4. **Independent verification of everything here:** journal differential, CAS, C3 pin check, N200 controls and the
   corpus N20.
5. **Outstanding, not satisfiable by the producer:** offline isolated-target install, a reviewer-signed release, and a
   longer corpus run if jit growth matters.
6. **Not done:** no merge, no PR, no HF write, no AUTH-LEDGER change, no production activation, no protected
   evaluation. The successor branch is pushed for review only.
