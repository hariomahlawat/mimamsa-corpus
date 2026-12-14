# V3 successor: consolidated corrective package handover (2026-12-14)

Directive: "MIMAMSA V3 — Consolidated Corrective Engineering Directive". Engineering baseline 9db0a730. Branch
`claude/v3-successor`. **Signing stays on HOLD.** No signing build, real-corpus build, merge to main, production
activation, HF modification, legal-authority promotion or protected evaluation was performed. C4: all 199
occurrences remain unresolved and untouched. Offline target acceptance: not claimed.

## Candidate pin

The candidate is the commit that adds this record, on `claude/v3-successor`. Its parent is code commit **88af9149**:
CI green, see below. This record adds documentation only.

| Item | Commit |
|---|---|
| P1 CAS integrity contract | d4f9ac7d |
| P2 4.1 MIML subprocess containment (one environment snapshot) | b29f2794 |
| P2 4.2 corrected additive inputs digest | b2d9a2f9 |
| P2 4.3 C3 snapshot integrity | a20f2e79 |
| P2 4.4 versioned G06 expected-difference rule | 988f0f10 |
| P2 4.5 UX-11 expectation | 88af9149 |

## Architecture (P1)

One cache integrity contract in `app/kbuild/mimamsa_kbuild/hf_fetch.py` (module docstring is the specification; record
`SUCC_CAS_INTEGRITY_2026-12-14.md`):
- One shared state per resolved cache root.
- Live or retained tree authority for every reuse.
- Register screening on the actual sha before publication and on warm reuse, with quarantine (move, never delete)
  and alias blocking.
- `read()` re-verification.
- `publish_member` for receipt-archive members.

The CAS layout, the canonical transport contract and V3A-15 are unchanged.

## Disposition of the four CAS defects (old versus new, reviewer probes replayed unchanged)

| Defect | Old 9db0a730 | New |
|---|---|---|
| 1 two instances on one cache | persisted index/tree = [y.txt]; WinError 32 on fixed temp name under interleaving | both entries persisted; unique temp files; aliases share state; merge with other-process writes |
| 2 warm Git/LFS substitution | substitute inventoried fresh; S2 conversion took it | S1 refuses BUILD_CACHE_CORRUPT (same process) or re-fetches the authentic bytes (fresh process); offline retained authority refuses |
| 3 register change / interrupted batch | warm denied object returned; denied sibling persisted in CAS and index; conversion kept the denied derivative | denied on warm reuse and quarantined, every alias dropped; screened before publication; never indexed; fetch never returns it |
| 4 receipt archive | denied member written; non-owner created a missing member and rewrote a corrupt one | denied member neither written nor returned; corrupt object refused and left as found; non-owner refused, nothing created |

## P2 dispositions

- **4.1 MIML subprocess containment.**
  - One environment snapshot per build.
  - A real-source reconcile child gets the snapshot with every MIML override scrubbed; only overrides that the
    in-process TEST_SEAM names survive.
  - A late override refuses S0/S2/S4/S8 with BUILD_MIML_ENV_CHANGED.
  - The pin containment of 60c6a76d is kept.
  - Resumed S4/S8 builds pass under the snapshot (kbuild resume tests).
- **4.2 Inputs digest: implemented, corrected.**
  - Every real-source PASS requires a 64-hex tree digest, a 64-hex inputs digest and an integer count.
  - Absent and malformed values refuse with distinct codes.
  - The S2 record is validated before any S2/S8 comparison, so two absent or identically malformed values never pass.
  - Register, inventory and tool are bound separately.
  - Reviewer digest probe: the proposal accepted missing, malformed and well-formed values; the corrected code refuses
    missing and malformed.
  - On the three real cache listings the inputs digest is equal (4f1b9c5c…, 10,969 entries) while the tree digests
    differ (6c50fe77… / 58ec9e28…).
- **4.3 C3 snapshot integrity.**
  - The pin is the full id 81837328aecc…; an abbreviated or different pin refuses.
  - The checkout snapshot must exist and is recomputed against the immutable digest 21246faf….
  - Reviewer probe: old code accepted an absent snapshot and altered content; new code refuses with MISSING / MISMATCH.
  - Not regenerated.
- **4.4 Importer parity.**
  - G06 enforcement and the frozen S3-A reference are unchanged.
  - The versioned rule `c16-g06-expected-difference/1` accepts only the exact G06 quarantine of the reference outcome,
    across the result and the tree.
  - Bound control: no difference.
  - Alternate OCR selection and dropped page: explained.
  - Adverse mutations rejected: extra difference, still-served copy, serving or held surface, extra file, receipt.
- **4.5 UX-11.**
  - Requires the INCOMPLETE_AT_SOURCE marker plus the discovery-only, quotation, inference and missing-pages
    conditions.
  - Passed in the Windows browser journey (CI).
  - Product unchanged.

## Regression and CI

**CI at 88af9149** (runs 49214455067, 49214455058, 49214454992): all jobs passed.

| Suite | Result |
|---|---|
| kbuild | 584 passed, 6 skipped |
| contract (3.11 / 3.12 / 3.13) | 548 each |
| importer | 490 |
| importer under parity | 490 |
| .NET (Linux) | 890/890 |
| .NET (disk configuration) | 890/890 |
| .NET (Windows) | 890/890 |
| Playwright | 36 + 33 (Linux), 33 (Windows, UX-11 ok) |
| cp1-slice, design-tokens, windows-services, s3c (Linux, Windows) | pass |

**Local results**

| Suite | Result | Notes |
|---|---|---|
| kbuild | 587 passed, 1 skipped, 2 failed | The 2 failures (`test_msbuild_evaluated_items_*`) are environmental: untracked .NET restore output (`obj/`) in this worktree. They pass in a clean checkout and in CI. |
| importer with parity | 490 passed | |
| contract | 539 passed, 9 failed | The 9 failures are Windows-host path-creation limits (case collision, symlink, reserved names, short-name alias). They are identical on 9db0a730, `app/contract` is unchanged, and Linux CI passes them. |

**Reconciliation**
- The 6 CI kbuild skips are platform or locality conditions: Windows-only checks on the Linux runner, and real
  receipt archives absent on the runner.
- One earlier local kbuild run showed 3 V3A-05 failures (NOT_RECONCILED at S8). That run coincided with concurrent
  edits to `legal_knowledge/` files read by the S0 eligibility basis. A clean rerun passed, and they did not recur in CI.
- **V3A-16 stays open.** The .NET 890/890 here does not resolve it: the earlier adverse 889/890 (private memory slope
  3.412 MB/switch) and the Windows N200 / Linux adverse results are preserved. N1000/N20 were not repeated because no
  dependency changed.

## Identities

- MIML gate implementation: **unchanged** 258a2116… (miml-release-gate-5, the Gate 5 PASS identity).
- Eligibility module: unchanged.
- **C4 reconcile tool: changed** (4.2) c124ed33… → c982bec6… (working-tree bytes). Any build pin must take the new
  tool identity, and this needs independent review before use.
- kbuild build-input set: kbuild, importer, test and tool files changed (list: `changed_files.txt`, 18 files).
  Dependencies are unchanged.
- The signed R16-mkr2e…/773a689f release, MKR-1, 46464edd, 88dfcc5d and the 67f0d147 build are untouched.

## Applicability of earlier evidence

Still applicable to code paths not changed:
- MKR1 operations journey at 60c6a76d (565/565).
- J2 fixture restore.
- Pin-containment differential.
- Windows N200 controls.

Superseded or needing re-run for the changed paths:
- Any S1/S2/S8 result produced through the old CAS or reconcile consumer, which includes the Stage 1 signing build
  inputs and the reconcile reports.
- Real-corpus warm runs now need network listing (live authority) for reuse; the offline re-check is unchanged.

## Verification required before signing

1. An independent review of this pin, the CAS contract and the C4 reconcile tool change.
2. A real-corpus S1→S2 run on a fresh cache under the new code, confirming one inputs digest and reconcile PASS
   identities. This is not authorised here.
3. A V3A-16 disposition.
4. C4 closure of the 199 occurrences.
5. Owner clearance to lift the signing HOLD.

## Evidence (checksums)

`<SCRATCH>/corrective/`:

| File | sha256 |
|---|---|
| `CORRECTIVE_EVIDENCE_SHA256SUMS.txt` (47 files) | 1f24a192… |
| `CAS_DIFFERENTIAL_SHA256SUMS.txt` | deb932c7… |
| `REVIEWER_PROBE_COPIES_SHA256SUMS.txt` | f26cc35b… |

- Reviewer originals stay in reviewer custody, unmodified.
- Adapted probe copies are labelled as such in `adapted/`.
- The leak-guard output, which holds private fingerprint ids, is kept local only. Its result: the same 199 pre-existing
  findings in 87 files, with no overlap with the changed files. The diff screen found no e-mail, private path or token.

## Owner decisions

- Whether to accept live tree authority (network listing on warm reuse) for real-corpus S1.
- Authorised cleanup of any quarantined cache objects (none created outside tests).
- Acceptance of the C4 reconcile tool identity change.
- Signing HOLD clearance (after independent review).
