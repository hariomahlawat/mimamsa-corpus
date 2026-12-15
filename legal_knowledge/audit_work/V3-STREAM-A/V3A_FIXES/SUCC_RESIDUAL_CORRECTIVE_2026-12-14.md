# V3 residual corrective package: record (2026-12-14)

Directive: "Mimamsa V3 — Residual Corrective Engineering", which responds to the independent review at `b83b8973`
(`V3-INDEPENDENT-ASSURANCE/FINAL-CORRECTIVE-REVIEW-2026-12-14.md`). The previous candidate was `fbd469a5`.

**Signing stays on HOLD.** The following were **not** performed:
- real-corpus verification;
- a signing build;
- a merge to main;
- production activation;
- HF modification;
- protected evaluation;
- legal-authority promotion;
- C4 remediation.

All 199 C4 occurrences remain open and untouched.

## Candidate pin

The candidate is the commit that adds this record, on `claude/v3-successor`. Its parent is code commit **6643a3c3**, where
CI passed every job. This record adds documentation and synthetic replay artefacts only.

| Finding (review b83b8973) | Commit |
|---|---|
| 1 Retained tree identities without index · 2 Quarantine alias durability · 3 Archive envelope eligibility · 4 Staged-read register binding | 0ffc273d |
| 5 Malformed versus absent metadata identity | dec55b6d |
| 6 G06 parity oracle | 6643a3c3 |

## Replay of the reviewer's adverse cases

The replay script is `residual/replay_residual.py`. It uses only interfaces that exist in both versions, so the same
script serves as the differential. Outputs are `residual/replay_fbd469a5.jsonl` and `residual/replay_6643a3c3.jsonl`.
All content is synthetic and invented. The transport is fake and there is no network access.

| Case | fbd469a5 (previous) | 6643a3c3 (corrected) |
|---|---|---|
| F1 retained identity, no index, Git | ACCEPTED. No live listing. Alternate bytes were indexed and readable downstream. | REFUSED BUILD_CACHE_CORRUPT. Listed live; nothing indexed. |
| F1, LFS | ACCEPTED (same as Git) | REFUSED BUILD_CACHE_CORRUPT |
| F2 quarantine, then an unrelated write by a stale writer | ALIAS_RESTORED in the persistent index | ALIAS_STAYS_REMOVED. Object preserved in quarantine. |
| F3 archive containing a denied member | CONTAINERS_STAGED (archive and receipt list in the S1 output) | CONTAINERS_WITHHELD. Allowed members still delivered. |
| F4 old staged hard link (link count 2) after a register transition and quarantine | READABLE (bytes returned by the stage reader) | REFUSED BUILD_REGISTER_STALE. S1 not fresh, so normal invalidation applies. |
| F5 restricted document: metadata entry absent versus non-object | SAME_INPUTS_DIGEST (both PASS) | DISTINGUISHED. Absent gives PASS; malformed gives UNVERIFIED CORPUS_TREE_MALFORMED. |
| F6 G06 oracle: genuine output plus six adverse modifications | FALSE_ACCEPTANCES (all seven accepted) | ONLY_GENUINE_ACCEPTED (six rejected) |

The six F6 modifications are:
1. Restored decision eligibility.
2. Unchanged verdicts.
3. Stale resolved receipts.
4. Unchanged site accounting.
5. Unchanged result accounting.
6. A shared derivative removed while it is still referenced.

## Corrections

1. **Retained tree identities without an index entry.**
   - The retained tree entry of every requested path is authenticated against the live pinned listing, whether or not the
     path is indexed.
   - No bytes are downloaded and admitted under a retained identity that this process has not listed live.
   - Under the offline retained authority, that listing is refused, so a missing index entry refuses instead of trusting
     the retained tree.
   - Verified offline resume of a complete S1 is unchanged: no listing and no download (test).
2. **Durable quarantine.**
   - An fsynced tombstone naming the SHA-256 is written to `quarantine/QUARANTINE.jsonl` before the object moves.
   - Every save, disk merge and ownership claim, from any instance or process, prunes the aliases of a tombstoned SHA-256.
   - `cached()` and `read()` refuse them.
   - Quarantined content is never re-published automatically (BUILD_CACHE_QUARANTINED). Re-admission needs separately
     authorised cleanup.
   - An unreadable or malformed ledger refuses (BUILD_CACHE_CORRUPT).
   - The ledger records the remaining hard-link count (staged copies). The ledger state is replaced as one atomic tuple.
   - Objects are moved, never deleted.
3. **Envelope and receipt-list eligibility.**
   - Member denial, whether by SHA-256 or by path, propagates to the containers.
   - The archive and its receipt list are withheld from the S1 output, so they are never staged, inventoried or read by a
     later stage.
   - Allowed members are delivered as before.
   - Canonical-envelope validation (V3A-15) is unchanged.
   - The envelope bytes remain only in the private fetch cache, where every run re-screens them.
4. **Staged-read binding.**
   - `stages.Inputs` is the stage reader for S2 to S8. It refuses construction (BUILD_REGISTER_STALE) unless the active
     restricted-material register is exactly the register that S1 staged under.
   - It screens every staged object by SHA-256, and reader paths by path, against the active register on every access
     route (`blob`, `blob_path`, `local`, `local_path`, `reader`), including the S2 fallback.
   - The planner's S1 to S9 invalidation and the quarantine evidence are unchanged.
5. **Reconcile identities.**
   - A genuinely absent tree entry projects as `[path, null]`.
   - A listed entry whose identity is malformed is UNVERIFIED (CORPUS_TREE_MALFORMED) before any digest exists, and also
     at every blob read. "Malformed" means not an object, or without a well-formed integer size and 40-hex blob id or
     64-hex LFS sha256.
   - The rule is tested to equal the build cache's own rule.
   - Producer and consumer: the kbuild consumer refuses the producer's malformed-identity report, and a genuine absence
     still projects and continues (tests).
6. **G06 rule version 2.**
   - The expected streaming site is derived from the frozen reference, file by file:
     - decision index;
     - materialised verdicts;
     - resolved receipts;
     - site accounting, where an unchanged C16 source fails;
     - records;
     - receipt and derivative files, removable only when no surviving row references them;
     - generation.json, including the file map hashed against the streaming bytes and the accounting digest.
   - Every rewritten file is compared byte for byte, in the reference's own serialisation.
   - The ImportResult accounting digest must hash the streaming file.
   - The frozen S3-A reference is unchanged.

## Independent invariants

These are stated independently of the individual cases, as tests.

- **F1:** after any live fetch, from any retained state (forged, partial or missing; 6 seeds), every indexed path carries
  the listed identity, or the fetch refused and admitted nothing.
- **F2:**
  - Concurrent writers on stale state never resurrect a quarantined alias in any index file.
  - Durability is also proven with a real child process as the quarantining writer.
- **F3:** for SHA-256 or path denial, no transport file handed to S1 contains the denied bytes, its SHA-256 or its name.
- **F4:** every staged access route refuses a SHA-256 that the active register restricts.
- **F5:** for every entry the reconciliation depends on, a non-object identity refuses, and its removal changes the digest.
- **F6:** deleting, corrupting, reverting or restoring any single file of the genuine site is rejected. The rule accepts
  exactly one site.

## Producer self-review of the affected boundary

I reviewed `hf_fetch` (listing, reuse, download, publication, member publication, quarantine, read, save, merge and claim),
`stages` (`_transported_receipts`, `_real_sources`, `s1_fetch`, `Inputs`), the reconcile tool (`Revision`, `corpus_inputs`,
`decide`) and `parity` (G06).

Defects found and fixed before the pin:
- The S2-fallback branch of `blob_path` was unscreened.
- The tombstone state was updated as two separate attribute writes. A concurrent reader could pair a new stamp with an
  old tombstone set.
- Repeated denials appended duplicate ledger lines.

Residual properties to note:
- A reader process that runs concurrently with a quarantining writer could read a partially written ledger line. It then
  fails closed (BUILD_CACHE_CORRUPT), never open.
- Envelopes stay in the private fetch cache, which is required for re-screening.

## Regression and CI

**CI at 6643a3c3** (runs 49235338898, 49235339148, 49235338913): all 13 jobs passed.

| Suite | Result |
|---|---|
| kbuild | 613 passed, 6 skipped (platform or locality) |
| importer | 500 |
| importer under parity | 500 |
| contract (3.11 / 3.12 / 3.13) | 548 each |
| .NET (Linux) | 890/890 |
| .NET (disk configuration) | 890/890 |
| .NET (Windows) | 890/890 |
| Playwright | 36 + 33 (Linux), 33 (Windows, UX-11 ok) |
| cp1-slice, design-tokens, windows-services, s3c (Linux, Windows) | pass |

**Local results**

| Suite | Result | Notes |
|---|---|---|
| kbuild | 616 passed, 1 skipped, 2 failed | The 2 failures are the known environmental msbuild failures: untracked `obj/` restore output in this worktree. They pass in CI. |
| importer under parity | 500 passed | |
| reconcile, eligibility and gate tool tests | 75 passed | |
| C3 | 35 passed, 1 skipped | The skip is the opt-in real-build check. |
| contract | | The local failures are identical to the 9db0a730 host-path limits. |

**Preserved and verified unchanged** by the passing suites and by no change to their code:
- activation journal;
- Workstation GC;
- C3 snapshot correction;
- MIML containment;
- UX-11;
- canonical archive validation (`receipts_transport`).

**V3A-16 stays open.** No N1000/N20 was repeated, because no dependency changed.

## Identities

- MIML gate implementation: **unchanged** `258a2116…` (miml-release-gate-5).
- Eligibility module: unchanged (LF `279b7997…`).
- C4 reconcile tool (LF-normalised, the basis the report itself records):

  | Commit | Identity |
  |---|---|
  | 9db0a730 | `fd087f25…` |
  | fbd469a5 | `c982bec6…` |
  | 6643a3c3 | **`aaf119f5…`** |

  Correction: the earlier handover quoted the 9db0a730 value on a raw-byte basis (`c124ed33…`).
- Build-input code changes: 8 files (kbuild, importer, tool and tests). Dependencies are unchanged.

## Disclosure screen

- The diff screen found no e-mail address, private path or credential pattern.
- Authenticated leak guard at 6643a3c3:
  - the same 199 pre-existing C4 findings in 87 files;
  - zero overlap with the 8 changed files;
  - output kept local only (fingerprint ids).
- The replay artefacts contain synthetic identifiers only.

## Evidence

`<SCRATCH>/corrective/residual/RESIDUAL_EVIDENCE_SHA256SUMS.txt` (sha256 `8fc4f31a3986c0e5…`) holds the checksums. It covers:
- the replay script and outputs;
- the full kbuild log;
- the importer parity log;
- the old-code test logs;
- gate identities;
- the changed-file list;
- the leak-guard output.

Earlier corrective evidence stays as recorded in `SUCC_CORRECTIVE_HANDOVER_2026-12-14.md`. No old report or adverse case
was replaced.

## Still required before signing

1. Preliminary independent review of this pin by Fable and ChatGPT, then Codex.
2. After independent integrity clearance only: an exact-pin fresh-cache real-corpus S0 to S2 run.
3. A V3A-16 disposition (controlled Linux run, independent corpus N20).
4. C4 closure of the 199 occurrences.
5. Owner clearance of the signing HOLD.

## Owner decisions

- Quarantined content is never re-admitted automatically. A register relaxation therefore needs authorised cleanup of the
  quarantined object before the content can be used again.
- Acceptance of the reconcile tool identity `aaf119f5…`.
