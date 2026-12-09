# Owner decisions pending, morning of 2026-12-10

Prepared overnight under the owner's instruction of 2026-12-09: "Continue autonomously within the existing approved scope … adopt the conservative, reversible and fail-closed option wherever already authorised. Record your assumptions and continue unaffected work. Consolidate genuinely owner-dependent decisions for my review tomorrow morning."

**Update 2026-12-10:** the owner decided A (AUTH-LEDGER stays v0; a decision paper for A1–A7), B1–B10, C1–C3 and D (approval in principle, staged). See `CLOSURE_REGISTER.md`, section "Owner decisions, 2026-12-10". The text below is the overnight digest as submitted.

Nothing below has been decided for the owner. Where work continued, it used the default shown, and that default can be reversed. No merge into `main`, production activation, legal-authority promotion, destructive operation or relaxation of an acceptance gate was made.

## A. Authentication ledger: C6-01 v1 addendum (blocks R-v0001 and D-v0001)

Independent review of r2 (`baa6c29b…`): ACCEPT_WITH_CONDITIONS, with the conditions **not** discharged.

r3 is committed and pushed as `a52369fc` on `claude/v3-c4-r3-reclassify`:
- the r3 LF hash is `37498904…`;
- the proposed ledger-form conversion is `1f26300d…`, with 32 entry digests and `owner_decision` left empty;
- D6 is documentary only.

r3 discharges the conditions that an agent could fix (for example F-01, the ledger form). The rows below still need you.

| # | Decision | Entries affected | Default held overnight |
|---|---|---|---|
| A1 | **P-D3:** are JUDIS database prints primary court copies? | `ed7cf31f`, `eb442080`, `3b753548` | Not decided. r3 shows both outcomes; no class is promoted |
| A2 | **P-D2:** are born-digital signed e-Gazettes primary? | `138c1da0`, `7c12a7ec` | Not decided; both outcomes shown |
| A3 | **F-02 (P-A):** first-class record standard | `3b753548`, `6b495f14`, `4acdb1a8` | Open |
| A4 | **F-10 (P-B):** legacy image rows without a result field (B2 or B3) | the 7 anchor-creating court entries | Open. The new checks exist but are documentary only until a reviewed tools change makes them ledger inputs |
| A5 | **F-17 (P-C):** locator form | `eb442080` and the 10 items recorded under both URL forms | Open |
| A6 | Accept the substitution for the `682afce5` condition you named? (Its S.R.O. is listed in the 1988 note; the 1993 and 2003 notes are unchecked) | `682afce5` | Not accepted on your behalf |
| A7 | One ledger version, or separate Gazette and Supreme Court versions (the tranche plan expects separate PRs)? | all 32 | Kept together in r3; no version created |
| A8 | Write D-v0001 yourself after R-v0001 exists | — | Only you can do this |

## B. Corrective engineering (V3A findings)

| # | Decision | Finding | Default held overnight |
|---|---|---|---|
| B1 | 763 bound copies are quotable under the v1 flag although their identity derivative says not quotable | V3A-02 / V3A-03 | Unchanged pending your decision. The merged serving gate requires producer permission AND a complete source AND a bound derivative |
| B2 | Should a soft mask without /Matte be refused? It is currently accepted with colour-only binding | V3A-14 | Not changed. Refusing it would alter the image facts of the published D-3 generation |
| B3 | Admin attestation of, or rebuild of, the 2026-12-09 MIML indexes, so the strict-coverage pin can be committed | V3A-05 | Strict checks on the real store still exit 2 by design |
| B4 | Re-fetch with recorded response headers to explain the 19 MD5 mismatches | V3A-09 | Not fetched (external acquisition). The 19 stay held |
| B5 | Hold GS-0209/0216 (no upstream digest recorded)? Codex's call | V3A-09 | Listed for Codex; not changed |
| B6 | Should Web/wwwroot changes invalidate corpus builds? Every existing S1 digest would change | Build-input inventory | Not changed |
| B7 | Production-equivalent lifecycle testing to close V3A-16 (native growth of +0.21 MB per switch) | V3A-16 | Stays OPEN |
| B8 | Confirm the integration's refusal code `TEXT_NOT_BOUND` and its wording. Quoting is refused if the source is incomplete, the derivative is unbound, or OCR forbids it, in that order | V3A-02 × V3A-03 | Applied on the replacement branch (the stricter gate wins); Codex keeps the disposition |
| B9 | For information: a fail-open defect in the C4 MIML builder guard was fixed fail-closed. Before the fix, any error in its exit-time check left outputs unverified with exit 0 | C4 remediation | Fixed on the replacement branch with tests (`399de8b3`). **Decided 2026-12-10: owner accepted the fix as it is, without prior C4 review** |
| B10 | V3A-05 `CommittedPin` test: it refuses the store folder's name inside the pin file, and the local store folder name `miml` also occurs in the format string, so it fails whenever the real store is configured | V3A-05 | Not changed (acceptance material); listed for Codex |

## C. Acquisition scope

| # | Decision | Default |
|---|---|---|
| C1 | Allow-list the archive.org storage hosts (the 1956–1974 Army Rules amendment Gazettes are only there) | Not allow-listed |
| C2 | egazette search through form post-backs | Not used |
| C3 | Add D02/D04/D06 (NOTES excluded) to the MIML comparison set and rebuild | Not added |

## D. Exclusive full-build and lifecycle window

The window will be proposed only once the replacement Git, HF and signed-release pins are ready. D-3 Q1–Q4 are recorded. Held heavy runs:
- WP-1 corpus audit;
- F-2 S2 re-measure;
- real S8 gate;
- corpus-scale lifecycle N=20;
- clean full Release suite;
- MKR-2 build pinning the D-3 generation.

## E. Overnight progress

All of this is on development branches. Nothing was merged into `main`, activated or promoted.

- **V3A-11 is complete** (`63095a1e`, pushed).
  - A pinned read of our private dataset at `f8a46dfa` (integrity verification) covered 5,010 files and 669,921,304 bytes, all verified.
  - All 8,476 binaries now have an exact-bytes basis; 0 are unverified (it had been blocked on 907).
- **Consolidated replacement branch:** `claude/v3-replacement-r1` at `305d045b`, pushed.
  - 19 merges in total. All 21 producer branches are contained, including C4 r3 and V3A-11.
  - Integration found and fixed:
    1. The V3A-05 release gate was missing from the build-input inventory. It is now included (fail closed).
    2. A test-isolation flaw: the import-closure test failed in full runs only.
    3. The copy-link test fixtures were invalid under the stricter V3A-07 classifier. The 9 published copy links were re-read at `f8a46dfa` and pass 9/9 with unchanged classes.
    4. **A fail-open defect in the C4 MIML builder guard.** Any error in its exit-time check exited 0 and left unverified outputs. It now fails closed (item B9).
    5. A V3A-02 `research.js` syntax error.
- **Regression results:**

  | Suite | Result |
  |---|---|
  | .NET Release | 839/839 |
  | kbuild | 342 passed |
  | importer | 453 passed |
  | contract | 539 passed, plus the same 9 failures as base |
  | Stream A audit suites | all pass |
  | Repository `tests/` | the same 67 failures as base, plus 1 (item B10, which occurs only with the real store configured) |

  Six repository test modules were not run, because packages would need installing or the platform lacks `O_NOFOLLOW`.
- **Screen:**
  - Private-path grep: clean. Three producer records were changed to use placeholders.
  - MIML disclosure check: 0 failing across 319 files.
  - 12-word scan: fewer findings than base. The 7 new file-and-fingerprint pairs are C4's open residue in files it referred, and they are already on C4's pushed tip.
- **Codex handoff:** `CODEX_HANDOFF_REPLACEMENT_R1.md` has the exact Git, HF and D-3 pins.
- **Exclusive window: not proposed yet.** There is no signed-release pin, because the MKR-2 build is held for the window. Once you approve the window, I will give the IST times and resource caps.
- **Not done:** no installs, no HF write tonight, no AUTH-LEDGER action, and no acquisition outside approved scope.
