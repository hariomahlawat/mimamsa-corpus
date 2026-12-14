# V3 successor: consolidated handover for independent assurance (14 Dec 2026)

Producer: Claude, the local engineering agent. It is addressed to the independent reviewer (Codex) and the owner.

**This is not an acceptance.** None of the following happened:
- no merge to main;
- no HF write;
- no AUTH-LEDGER change (v0);
- no production activation;
- no protected evaluation;
- no repository visibility change.

## A. What to review, in order

1. **Pin containment** (60c6a76d; `SUCC_POST_CHECKPOINT_2026-12-14.md` §3). kbuild product change. The directive
   requires independent review before any new signed candidate.
2. **Inputs-digest proposal** (branch `claude/v3-successor-inputs-digest-proposal`, local, d45d804f;
   `SUCC_TREE_DIGEST_FORENSICS_AND_PROPOSAL.md` on that branch). It changes reconcile tool identity. Review it together
   with item 1 so that one fresh build can cover both, or reject it and keep cold per-build caches.
3. **Research route acceptance sweep** (13028564; §2). Test code only. Check that the expectations derive from the
   existing contract and that no assertion was weakened.
4. **CI fixes** (832a11b7, 6b0893b9; §5). One is a regression of this successor (cp1-slice import). The others are
   pre-existing dependency gaps.
5. **Earlier successor changes** (`SUCC_EVIDENCE_APPLICABILITY.md`): CAS publication, journal single-pass validation,
   Workstation GC, C3 pin-aware split.

## B. Pins, branches and preserved evidence

| Item | Identity | State |
|---|---|---|
| Signed candidate | `R16-mkr2e-0be2b74d-20261210-21a0f1bb`, pin 773a689f | Preserved; re-verified 22,484/0/0 after each journey |
| Successor build | pin 67f0d147; uninterrupted fresh-cache S0–S9 dev-signing | Preserved. Corpus bundle byte-identical to the signed candidate. This proves **corpus identity only, not complete code or build-provenance verification** |
| Successor branch | `claude/v3-successor` head: see §F | Pushed; no PR |
| Gate implementation identity | 258a2116… | `tools/` unchanged on the successor |
| Codex dispositions | 61917672 | Unchanged |

## C. Open items that stay open

- **C4 leak-guard findings:** 199 occurrences in 87 files. All pre-existing at 773a689f; the successor adds none.
  Dispositions stay open.
- **V3A-16:** BOUNDED, not closed. The N20 run is under Workstation GC. Independent N200 controls are outstanding.
  New adverse evidence: the in-repo plateau test failed once in Linux CI at 4aeb4532 (slope 3.412 MB per switch) on
  application code identical to two passing runs. See `SUCC_POST_CHECKPOINT_2026-12-14.md` §7.
- **Importer parity:** the frozen S3-A reference lacks the V3A-02 G06 check, which makes 2 parity diffs on every
  platform. An oracle decision is needed.
- **b1 e2e UX-11:** the expectation drifted after V3A-03 changed the warning wording. An acceptance expectation
  decision is needed.
- Offline installation on an isolated target, a reviewer-signed release test and a real-release MIML gate journey.
  The FIXTURE journeys are not real-release assurance.

## D. Evidence index (local custody; not published)

- `<SCRATCH>/successor/LEDGER.md`: the chronological ledger.
- `<SCRATCH>/successor/journey/` (J1, J2 and SHA256SUMS) and `<SCRATCH>/successor/mkr1ops/`.
- `<SCRATCH>/successor/pin/differential_old_code_67f0d147.txt`.
- `<SCRATCH>/successor/pydiag/contract_windows_diag.txt`.
- `<SCRATCH>/successor/treedigest/`: listing hashes, comparison and the three-cache inputs digest.
- `<SCRATCH>/successor/screen/<pin>/`: leak guard and diff screen.

## E. What a fresh signed candidate would need

1. Independent acceptance of A.1 (and A.2 if adopted).
2. A fresh uninterrupted cold-cache build at the reviewed pin.
3. A differential of the new bundle against the signed candidate. Corpus bytes are expected to be identical, because no
   corpus-producing code changed; the differential must show it.
4. Gate 5 pre-check and Codex GO, as before.

## F. Final state

- `origin/claude/v3-successor` = **4aeb4532** plus this record commit (see the ledger for the final id).
  - Since 67f0d147: 13028564 (research sweep), 60c6a76d (pin containment), 832a11b7, 6b0893b9 and 4aeb4532 (CI), plus
    records.
- `origin/claude/v3-successor-inputs-digest-proposal` = d45d804f. Review-only, based on 6b0893b9.
- Journeys:
  - J2 FIXTURE restore at 13028564: PASS 1028/1028.
  - MKR1 operations at 60c6a76d: PASS 565/565, with backup, restore and rollback reached.
- Tests:
  - full local kbuild 533 passed, 1 skipped;
  - pin differential: 5 adverse tests fail on old code, 13/13 pass on new;
  - Windows contract diagnosis 20/20.
- CI at 4aeb4532:
  - s3c ×2, cp1 ×2, kbuild, contract ×3, design-tokens and windows-services pass;
  - importer parity, b1-windows UX-11 and b1 (V3A-16 plateau, non-deterministic) fail.
- Screen: leak guard 199/87, all pre-existing, none in changed files; diff screen 0 hits.
- Nothing merged, no PR opened, no HF write, AUTH-LEDGER v0, no production activation.
