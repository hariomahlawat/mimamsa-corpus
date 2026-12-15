# CAS integrity correction: one contract for the four confirmed defects (V3 successor, 2026-12-14)

Directive: Consolidated Corrective Engineering Directive, Priority 1 (sections 3.1-3.5). Baseline 9db0a730. Signing remains on HOLD;
this is a screened development correction, not a release, and no real-corpus build was run. Synthetic content only.

## Architecture (unchanged CAS layout; one integrity boundary)

`hf_fetch.py` keeps cas/, trees/, index/ and the per-process OS writer lock. The module docstring "Cache integrity contract" is the
specification. In summary:

| Concern | Before | After |
|---|---|---|
| Writer state | per PinnedRepo instance: own tree/index dicts, own lock, own per-hash locks, fixed `<path>.partial` | one `_CacheState` per resolved cache root (path aliases share it): one RLock, one per-hash publication lock table, one tree/index per (repo, rev); a new instance merges what other processes wrote (contradiction refuses BUILD_CACHE_CORRUPT); temp files `tmp/<pid>-<thread>-<n>.partial`, stale ones removed at first writer claim |
| Warm reuse | index entry + CAS object self-consistent | well-formed index and tree entries that agree (size, LFS sha = index sha, explicit sha) and CAS bytes matching size, sha256 and git blob id; tree evidence is re-listed live once per process ("live" authority, default) or, for the offline S1 re-check only, the retained listing is used ("retained") and accepted solely through the recorded, digest-chained S1 inventory comparison; malformed/missing identity is never reused; a retained entry that contradicts the listing, or names an unlisted path, refuses |
| Retained prefix listings | trusted as recorded | re-listed live once per process and compared entry by entry; retained use requires completeness (every file has a well-formed tree entry) |
| Restricted register | checked pre-request on expected sha/path/doc; warm hits not screened on actual sha; post-hoc purge after a successful batch only | screened pre-request, on the actual sha of every download **before** publication/indexing, and on every warm reuse; a SHA restriction moves the object to `quarantine/<sha>` (preserved, logged in QUARANTINE.jsonl for authorised cleanup) and drops every index alias in every index file; a path/doc-id denial only skips that path |
| Byte consumption | `read()` returned CAS bytes | `read()` re-verifies size and sha256 (BUILD_CACHE_CORRUPT otherwise) |
| Receipt archive members | `write_bytes` straight to `cas_path` (no register, no ownership, rewrote corrupt objects) | register preflight on authenticated (path, sha) then `PinnedRepo.publish_member`: re-hash, screen, valid object accepted without writing, corrupt object refused and left as found, absent object published only under writer ownership through the single `_publish` path |

Callers: `stages._real_sources` passes `authority="retained"` for the offline re-check (both the per-generation and fallback
instances); `real_corpus.fetch_sources` passes it through. The canonical transport contract and V3A-15 archive checks are unchanged
(`rt.check_loose` etc. run before materialisation).

## Entry-point inventory (3.5)

| Entry point | Role | Status |
|---|---|---|
| hf_fetch.PinnedRepo.fetch / _download / _publish | only path by which a download enters CAS | corrected |
| hf_fetch.PinnedRepo.publish_member | only path by which an archive member enters CAS | new |
| hf_fetch.PinnedRepo.quarantine | only path that removes an object from usable state (move, not delete) | new |
| stages._transported_receipts | archive members | routed through publish_member |
| stages._real_sources (generation + fallback PinnedRepo) | S1 inventory, offline re-check | authority pass-through |
| real_corpus.fetch_sources | S1 canonical/v7 | authority pass-through |
| population.py (PinnedRepo at 196, 324; `canon._tree`/`_index` reads) | networked dry-run planner | unchanged; `_tree`/`_index` are now the shared dicts |
| stages S1 copy (`blobs[sha] = repo.cas_path(sha)`) | consumer | already re-hashes every blob (BUILD_INPUT_HASH) |
| miml_integration cache completeness report (line ~517) | read-only count, not consumption | unchanged; reconcile verifies every read |

No other module writes under the cache root.

## Differential against the reviewer's independent negative probes (3.5)

Reviewer probes copied unchanged from reviewer custody (checksums in `<SCRATCH>/corrective/REVIEWER_PROBE_COPIES_SHA256SUMS.txt`,
verified 9/9 and 27/27). Each case was run in isolation by `diff_harness.py` (executes the probe's own functions; the probes assert the
defective behaviour, so on corrected code a case stops at the assertion or refusal that marks the defect). Old = 9db0a730
(succ-diag), new = this working tree.

| Defect | Probe case | Old (9db0a730) | New |
|---|---|---|---|
| 1 shared state | priority_probe two instances | persisted index/tree = [y.txt] (x lost) | persisted [x.txt, y.txt] |
| 2 warm Git | compare_warm("git") | new inventory fresh; conversion took substitute | S1 refuses BUILD_CACHE_CORRUPT (probe line 87) |
| 2 warm LFS | compare_warm("lfs") | same | S1 refuses BUILD_CACHE_CORRUPT (line 87) |
| 3 register change Git | restricted_reuse("git") | warm returned; shared object remains | warm fetch under new register returns nothing (line 121) |
| 3 register change LFS | restricted_reuse("lfs") | same | same (line 121) |
| 3 interrupted batch | partial_failure() | denied sibling in CAS+index, reused | denied sibling absent from index (line 158) |
| 3 downstream | conversion_boundary() | conversion kept denied derivative (bundle guard refused later) | fetch does not return it (line 205) |
| 4 archive register | write_receipt() | member written to shared CAS despite denial | not returned / not written (line 174) |
| 4 archive non-owner | cas_archive_owner_replay (unchanged) | claim refused, yet archive created missing + rewrote corrupt member | child stops at its no-network assertion: live authority re-lists; see adapted run |
| 4 archive non-owner | adapted copy (child declares authority="retained"; records instead of asserting) | n/a (old code has no authority) | REFUSED BUILD_CACHE_CORRUPT; corrupt member left as found; missing member not created |

New contract tests `app/kbuild/tests/test_cas_integrity_contract.py`: 39 passed on new code. On old code 34 fail and 5 pass. Thirteen
failures are behavioural: entries lost with two instances (2), WinError 32 on the fixed temp name under interleaving, per-hash
publication locks not shared between instances, 6 contradictions or substitutes accepted without refusal, denied sibling persisted,
denied derivative fetched, denied archive member published. The other 21 fail only because the old API is missing (`_CACHES`, `authority=`, `publish_member`, `_rs`, the `cached` expected argument); for
those the behavioural evidence on old code is the reviewer probe column above. `test_cas_publication.py` gained one live-reader test;
its existing offline-reader script now declares `authority="retained"` (a deliberate contract change, not a relaxation: under the
default authority every reuse is re-listed).

Positive controls (new code): untouched cache stays S1-fresh offline and a live re-run downloads nothing with a byte-identical
inventory; path-only denial keeps a permitted alias; full archive extraction; identical content published once; different repo/rev
on one cache.

## Regression

Full kbuild suite (new code, `<SCRATCH>/corrective/diff/new/kbuild_full.txt`): 571 passed, 1 skipped, 2 failed. The two failures
(`test_msbuild_evaluated_items_*`) are environmental: untracked .NET restore output (`app/b1/src/*/obj/*.nuget.g.targets`) left in
this worktree by earlier `dotnet` runs is consumed by MSBuild evaluation. The same two tests pass in a clean checkout (2 passed,
succ-diag). CI at 88af9149: kbuild 584 passed, 6 skipped (platform/locality); see SUCC_CORRECTIVE_HANDOVER_2026-12-14.md.

## Evidence

`<SCRATCH>/corrective/CAS_DIFFERENTIAL_SHA256SUMS.txt` lists sha256 of every differential output, the harness, the verbatim
priority-probe block and the adapted probe. Reviewer originals untouched.

## Constraints that remain

- Live authority adds one listing request per reused path per process (batched by `_list`); a real-corpus S1 warm run therefore needs
  network to authenticate reuse, while the offline re-check stays network-free under the retained authority.
- Quarantined objects need authorised cleanup; nothing is deleted.
- A process that is not the writer and meets a SHA-restricted warm object denies delivery but cannot quarantine (logged
  QUARANTINE_PENDING); the owning writer quarantines on its next screen.
- No real-corpus or signing run was performed; real-release applicability requires the clearance steps in the consolidated handover.
