# V3 integrity boundary closure: record (2026-12-14)

Directive: "Mimamsa V3 — Integrity Boundary Closure". It responds to Fable's independent technical review of candidate
`92bea1cd` at `fee5c008` (`legal_knowledge/audit_work/V3-FABLE/R_review/2026-12-14/INDEPENDENT_TECHNICAL_REVIEW_92bea1cd.md`
and `probes/`). The review files were read at that commit, and their SHA-256 values match the review:

| File | SHA-256 prefix |
|---|---|
| `adv_kbuild.py` | `cf529890` |
| `adv_reconcile.py` | `e8cd21d1` |
| `adv_g06.py` | `df4e677d` |

**Signing stays on HOLD.** None of the following was performed:
- a real-corpus build;
- a signing build;
- a merge to main;
- production activation;
- HF modification;
- protected evaluation;
- legal-authority promotion;
- C4 or disputed-text remediation.

All 199 C4 occurrences remain open and untouched. All content is synthetic and invented. The transport is fake, and no
network was used.

## Candidate pin

The candidate is the commit that adds this record, on `claude/v3-successor`. Its parent is code commit
**9aa35167** (`9aa351677d88fb4af49d071cefb9998f9700615c`). That commit consolidates:
- the closure code commit `71f3480c` (CI 13/13 green);
- the dependency-identity binding and forced boundary re-hash (addendum below).

This record adds documentation and synthetic replay artefacts only.

**CI at `9aa35167`: 12 of 13 jobs passed. `b1` (Linux) FAILED** (run 49251989745 family, job 151524117524):
- `V3aActivationLifecycleTests.RepeatedSwitchesInTheRealWebHostReleaseEverySlotAndPlateau` failed:
  `private_mb_external did not plateau`, first window max 340 MB, last window max 364.8 MB, tolerance 24, slope 2.491
  MB/switch.
- 889 of 890 tests passed.

`app/b1` is byte-identical between `92bea1cd`, `71f3480c` and `9aa35167` (`git diff` is empty), and the same job passed
at `71f3480c`. This is the **non-deterministic V3A-16 adverse result** recurring, as at `4aeb4532` (slope 3.412). It
was not caused by this change. It is preserved as adverse evidence (`closure/ci_9aa35167_b1_failed.log`, sha256
`b91bad98…`); it was **not** re-run until it passed, and the criterion was **not** relaxed. V3A-16 stays OPEN, and this
failure is a further data point for the controlled run sheet. Accepted components and thresholds are unchanged. This includes the
importer acceptance oracles other than the G06 parity rule, which the directive ordered corrected.

## Governing invariants and where each is enforced

Each invariant is enforced at the state transition that could break it, not at one caller.

### I1: identity authentication

Under live authority, no byte is downloaded or reused under an identity this process has not listed live. This holds
however the identity arrived: loaded state, another instance in the same process, or the disk merge that comes with the
writer-ownership claim.

Enforcement in `hf_fetch`:
- `fetch` authenticates every path before reuse.
- After `claim_cache`, `fetch` **re-authenticates the still-wanted paths with a forced live listing** (the merged disk
  state may have changed them).
- `_download` itself refuses any identity outside `_rs.authenticated`, or any identity that differs from the
  authenticated tree entry.
- `cached()` reuses nothing under live authority until this process has listed the path.

Affected callers:
- `fetch`
- `tree`
- `list_prefix` retained mode
- `publish_member` (archive members are content-addressed and gated by the authenticated container)
- `read`
- offline S1 (`authority="retained"`, which is unchanged: it is accepted only against the digest-chained S1 inventory)

### I2: the reconcile dependency set is bound to authenticated revision evidence, including absence

In the cache:
- Under a recorded prefix listing, no tree entry that the listing does not name is accepted.
- This is checked at load (`_CacheState.rev`), at every disk merge (`_merge_disk`), and at every `list_prefix`, both
  live (against the new listing) and retained (against the record).
- A violation refuses BUILD_CACHE_CORRUPT.

In the reconcile tool (`tools/legal_audit/miml_public_reconcile.py`, so the tool identity changes):
- It refuses UNVERIFIED **CORPUS_TREE_UNLISTED** when a tree entry under a recorded prefix is missing from that prefix's
  record.
- It refuses **CORPUS_TREE_INCOMPLETE** when a record names a path without a tree entry.
- It refuses CORPUS_TREE_MALFORMED when a record is malformed.
- It reports `corpus_listing_sha256`, the canonical digest of the three reconcile prefix listings. The value is null
  when the listing is unbound.

Across S1, S2 and S8:
- S1 records the digest of the listing it obtained live (`real_corpus.reconcile_listing_sha256`; INVENTORY
  `layout.reconcile_inputs.listing_sha256`).
- On a real-source PASS, S2 and the S8 signing reconcile require the report's digest to equal S1's.
  - RECONCILE_LISTING_UNBOUND when either side is absent or malformed.
  - RECONCILE_LISTING_MISMATCH when they differ.
- `corpus_listing_sha256` joins the S2/S8 equality set.

Tests show that the build and the tool compute the same function on the same cache:
`test_s1_listing_equals_the_reconcile_tool_listing_on_the_same_cache` and
`test_listing_digest_is_the_same_function_in_the_build_and_the_tool`.

### I3: tombstone check, publication and index admission are one transaction

`_publish(..., admit=...)` performs these steps under the per-SHA-256 object lock, which is the lock `quarantine()`
takes:
1. Checks the tombstone.
2. Publishes and verifies the object.
3. Admits the index entry.

`publish_member` checks inside the same lock. `fetch` refuses BUILD_CACHE_QUARANTINED if any content it is about to
return was tombstoned meanwhile.

### I4: quarantine state is consistent or refused

**Orphaned objects.** Every object held in `quarantine/` must be named by the ledger. A lost or truncated ledger with a
quarantined object refuses BUILD_CACHE_CORRUPT; it is never read as "no tombstones".

**Malformed complete line.** A malformed complete line refuses BUILD_CACHE_CORRUPT.

**Torn tail.** A torn final line first gets `TORN_SETTLE_SECONDS` (1 s) to complete, in case an append is in flight.
After that it refuses **BUILD_CACHE_QUARANTINE_TORN**.

**Recovery.** Recovery is explicit and runs under writer ownership: `recover_quarantine_ledger(cache)`.
- It acquires only the OS writer lock, because the ordinary claim would read and refuse the torn ledger.
- It preserves the ledger as found, byte for byte, as `QUARANTINE.jsonl.torn-<sha16>`.
- If the fragment contains a complete SHA-256 identifier, it **keeps the tombstone** and writes the action
  `recovered_from_torn_entry`.
- It drops only an identifier-less fragment, and only from the active ledger.
- It refuses, changing nothing, when a complete line is malformed or when any quarantined object would be left without
  a ledger entry.

Ledger appends are single `os.write` calls on an O_APPEND descriptor, followed by fsync. The tombstone line is still
written before the object moves, so a crash cannot leave an orphan object.

### I5: register consistency throughout the build transaction

`stages.RegisterBinding` re-verifies the staged register:
- The stamp is (mtime_ns, size, inode); the register is re-hashed on any change and at least every 0.5 s.
- It is checked at every staged read (`blob`, `blob_path`, the reader, the `register` property, `screen`) of every
  `Inputs` instance, **including instances constructed before a transition**.
- It is checked around every stage after S1. S2 to S9 are wrapped by `_register_bound`, which checks before the stage
  runs and again before the engine publishes its output.
- It is checked immediately before each signature: `_sign_copy` (S5) and `s8_sign`.

A mismatch refuses BUILD_REGISTER_STALE.

### I6: identifiers are validated on the full string

Identifier patterns use `\A…\Z` and `fullmatch` in:
- `hf_fetch`
- `population`
- `miml_integration`
- the reconcile tool

A trailing newline is no longer accepted. The cache's and the tool's tree-entry rules agree on an 18-shape battery
(`test_cache_and_reconcile_identity_rules_agree_on_every_shape`).

### I7: stage-level transport

This is the actual S1 transport-stage fixture the directive asked for: `stages.s1_fetch` run with
`producer_generation_transport` pins, two producer generations sharing one fetch cache, a denied receipt member in
generation 1, and a receipt shared by both generations.

- The denial is tested both by SHA-256 and by path.
- Two builds run on one cache (cold and warm).
- Generation 1's archive and receipt list are withheld from the inventory and from the staged S1 cache.
- No staged file names or contains the denied member.
- Generation 2, and the shared receipt, are delivered.
- The offline resume (`s1_fresh`) reproduces the inventory.

Test: `test_actual_s1_withholds_envelopes_with_a_denied_member_across_two_generations_sharing_a_cache`.

### G06 parity rule `c16-g06-expected-difference/3`

`app/importer/mimamsa_importer/parity.py` applies the rule through `g06_problems(a, b, ta, tb)`.

**Withdrawal is per document.** A document is withdrawn only when it has no remaining governed copy (`withdrawn_documents`).

**Candidates of withdrawn documents are removed from every serving surface:**
- `verified.candidates`
- `records/candidates.jsonl` (by `source_doc_id`)
- generation `servable.candidates`
- `item_document.candidates`
- `candidate_evidence`
- `locally_excluded`

**Candidates of documents that are still eligible (for example through another governed copy) are preserved on every
surface.**

**Rows must match their owner.** The candidate rows must match their `item_document` owners.

**Accounting digests.** `c16.accounting_digests` must carry exactly the reference's keys. Non-site keys must be equal.
Unexpected or missing keys refuse.

**Malformed values.** A malformed `c16.copies` value is reported, never raised.

The new tests (`app/importer/tests/test_parity_g06_closure.py`, 27) use two real signed bundles:

1. **`candidate`.** A quarantined document carries a candidate.
2. **`multi`.** Documents A and B are both served.
   - A is G06-quarantined.
   - B shares A's substituted derivative (through a second governed copy).
   - Both documents carry candidates.

These tests include:
- positive controls, including the end-to-end MIMAMSA_IMPORTER_PARITY hook, which applies rule /3;
- Fable's G3;
- each of the five surfaces with a withdrawn candidate kept;
- each of the five surfaces with a preserved candidate removed;
- the shared derivative removed;
- the eligible document withdrawn;
- the eligible copy's receipts removed;
- an extra or missing accounting key;
- five malformed copy shapes;
- a single-file sweep over both fixtures.

## Replay of Fable's probes

Location: `closure/`.

The probes were adapted only where the new code changed an interface the probe called. The changes are listed in
`closure/ADAPTATIONS.diff`; the adapted probes are in `closure/probes_adapted/`. The adaptations are:
- **K2.** The probe's `_publish` wrapper now passes the new `admit` keyword through.
- **K3a.** The second construction is inside `refused()`, because the refusal now happens at load. The final
  observation reads the same root through the first instance.
- **R2.** The construction is inside the probe's `try`, and the tool's revision-level `Unverified` is recorded instead
  of raised.
- **G06.**
  - `explain` calls the rule's public sequence `parity.g06_problems`.
  - The bundle wrapper tolerates the `candidates=` keyword that `c16_cases.bundle` now passes.
  - One **added** observation, G2b, restores the directory entry of the kept receipt. The original G2 construction
    restores the file but not its parent `<dir>` entry, so the original G2 "kept" case is REJECTED in both versions for
    a reason unrelated to sharing.

Fable's original outputs remain the record of the previous adverse outcomes: `results_*.jsonl` at `fee5c008`, with
SHA-256 prefixes `d7b46d29`, `3b4eb70b` and `972d466a`. The probes were re-run against `92bea1cd` (detached worktree)
and against the candidate code commits `71f3480c` and **`9aa35167`** (clean detached worktrees). The outputs at
`9aa35167`, stored in `closure/replay_candidate/`, are identical to those at `71f3480c` and to the pre-commit
working-tree run:
- The G06 run against `92bea1cd` uses the **original** probe, because `g06_problems` does not exist there.
- The K and R runs use the adapted probes, which are interface-neutral at `92bea1cd`.

| Case | 92bea1cd | Candidate |
|---|---|---|
| K1 forged identity written after construction, merged at the claim (Git, LFS; alternate bytes served) | ACCEPTED. Alternate bytes indexed; no live listing. | REFUSED BUILD_CACHE_CORRUPT. Listed live; nothing indexed. |
| K1 the same, authentic bytes served | REFUSED BUILD_INPUT_HASH. No live listing. | REFUSED BUILD_CACHE_CORRUPT. Listed live. |
| K1 forged before construction (4 cases) | REFUSED BUILD_CACHE_CORRUPT | REFUSED BUILD_CACHE_CORRUPT (unchanged) |
| K2 quarantine between tombstone check and publication | RETURNED. Tombstoned SHA returned; object live in the CAS. | REFUSED BUILD_CACHE_QUARANTINED. Object not live. |
| K3a ledger lost while the quarantined object remains | READMITTED. Alias indexed, object live again. | REFUSED BUILD_CACHE_CORRUPT. Object stays in quarantine. |
| K3b torn ledger tail | REFUSED BUILD_CACHE_CORRUPT (no recovery path) | REFUSED BUILD_CACHE_QUARANTINE_TORN. Explicit, evidence-preserving recovery is tested separately. |
| K4 stale reader of another process after a real-process quarantine | Held | Held (unchanged) |
| K5 denied archive member (sha/path, cold/warm) | Held | Held (unchanged) |
| K6 reader constructed before a register transition: `blob` / `blob_path` / reader | BYTES_RETURNED on all three | REFUSED BUILD_REGISTER_STALE on all three |
| K7 identity rule, fetch cache versus reconcile tool (20 cases) | 2 disagreements. Expected SHA with a trailing newline accepted. | No disagreements. Newline rejected. |
| R1 / R1b | Held | Held (unchanged) |
| R2 forged retained metadata entry for an unlisted path | Live run COMPLETED; reconcile verdict changed by the forged entry. | Live run REFUSED BUILD_CACHE_CORRUPT. Tool UNVERIFIED CORPUS_TREE_UNLISTED. |
| G1 genuine pair and sweeps | Accepted. Accounting digest key added or changed: ACCEPTED (2 fields). 1 raise. | Accepted. 0 fields accepted; 0 raises. |
| G2 shared receipt, original construction | removed: REJECTED; kept: REJECTED | removed: REJECTED; kept: REJECTED (construction artefact, see G2b) |
| G2b kept with its directory entry restored | (not run: original probe) | ACCEPTED |
| G3 genuine import; quarantined document carries a candidate | Genuine streaming output REJECTED | Genuine output ACCEPTED |
| G3 adverse: the candidate kept on every serving surface | ACCEPTED | REJECTED |

## Producer self-review

### Concurrency

The cache lock order is unchanged everywhere: the object lock, then the cache lock. Quarantine, publication and admission
all take the object lock, which closes K2 and its later interleaving (quarantine after admission but before return).
`test_invariant_concurrent_fetch_and_quarantine_never_return_tombstoned_content` runs four fetchers and a quarantiner
over shared content. The invariant it checks: nothing tombstoned stays indexed or readable.

The ledger settle window waits under the object lock for at most 1 s. A concurrent append that completes inside the
window is accepted (`test_concurrent_append_in_flight_is_waited_for_not_refused`).

### Interrupted operations

The ledger is appended before the object moves, so a crash cannot produce an orphan. If an orphan nevertheless appears,
for example through an external ledger loss, it refuses BUILD_CACHE_CORRUPT. Recovery refuses rather than invent
evidence for it.

A torn append refuses until the explicit recovery runs. Recovery preserves the found ledger byte for byte and keeps any
tombstone it can identify.

A stage interrupted by a register transition publishes nothing (`test_a_transition_during_a_stage_publishes_nothing`).

### Retained state

Retained state is never trusted under live authority without a listing by this process, whether it was loaded, merged
or produced by another instance. Unlisted entries under a recorded prefix refuse at load, at merge and at listing. The
offline retained authority is unchanged and is still accepted only against the digest-chained S1 inventory.

### Consumer trust

S2 and S8 no longer accept a reconcile PASS computed over a dependency set that S1 did not authenticate.

**Residual.** The tool still derives its listing from the cache's prefix records. The binding is equality with S1's
live digest, not the tool listing HF itself. The cache then refuses any tree/record divergence.

### Limits (disclosed)

- **Shared receipts** (G2/G2b and the closure fixtures) are tested only on constructed site trees. Receipts are
  subject-bound and do not arise shared in a genuine bundle.
- **The G06 rule** is consulted only when the streaming importer quarantines.
- **K5:** a receipt archive whose member is denied stays in the private local fetch cache. It is withheld from the
  inventory and the staged S1 output and is never returned. Cleanup needs separate authorisation, as for quarantined
  objects.
- **Path-only denial** (K5, `deny=path`) leaves the member's bytes in the CAS for independently permitted aliases. This
  is the established policy.

## Behaviour change for real-source builds (disclosed)

A real-source S2 or S8 reconcile now refuses RECONCILE_LISTING_UNBOUND unless S1 authenticated the reconcile prefix
listing. The plan must therefore name `canonical.reconcile_inputs`.
- The current real plan (`specs/mkr2e-0be2b74d.fetch.json`) names them.
- The older historic plans (mkr1, mkr2, mkr2c, mkr2d, the real samples) do not. A new build from them refuses at S2
  (fail closed).
- Existing releases and pins are unaffected.
- The synthetic real-layout fixture of `test_s3a.py` now names the reconcile inputs as mkr2e does.
- The reconcile stub used by kbuild tests computes `corpus_listing_sha256` exactly as the tool does.
- The C4 gate-integration helper records the prefix listings that S1's live `list_prefix` would write, and passes their
  digest to S2.

## Verification

Local runs on the working tree that became `71f3480c` (venv Python 3.13):

| Suite | Result |
|---|---|
| `app/kbuild/tests/test_cas_closure_contract.py` | 35 passed |
| `app/importer/tests/test_parity_g06_closure.py` | 27 passed |
| Full importer suite, `MIMAMSA_IMPORTER_PARITY=1` | 527 passed |
| Full kbuild suite | 637 passed, 1 skipped; failures explained below, then re-run |
| Reconcile tool and gate tests (`tests/test_miml_public_reconcile.py`, `test_miml_release_gate*.py`) | 52 passed |

The failures in the full kbuild run had two causes:
- **Build-input staleness.** Files edited during the run made the session's shared build fixture stale. After the
  edits, `test_build_inputs.py` and `test_s3a.py` were re-run alone (`test_build_inputs.py`: all passed except the
  local msbuild case; after the s3a fixture fix, `test_s3a.py`: 34 passed).
- **The plan requirement above.** The s3a real-layout errors were fixed in the fixture.

CI at `71f3480c` is recorded in the successor ledger.

Two kbuild tests (`test_msbuild_evaluated_items_*`) fail only in this local worktree. Its `app/b1/**/obj/` holds
untracked NuGet restore output from an earlier .NET build; they pass on a clean checkout (`92bea1cd` worktree) and in CI.

## Addendum: review of 71f3480c (dependency identities; register boundary)

A source review of the intermediate pin `71f3480c` raised one assurance question:
`corpus_listing_sha256` binds path membership, but not the authenticated Git/LFS identities and lengths of those paths.
CI at `71f3480c` passed 13/13, but that commit is superseded by the consolidated candidate.

### Verified: listed-identity substitution between S1 and S2 (confirmed, then closed)

**The probe.** `closure/probe_identity_substitution.py` runs on synthetic bytes with a fake transport. After S1, it
rewrites one already-listed metadata identity consistently: the tree entry, the index entry and the CAS object
together.

**At `71f3480c`** (`closure/probe_71f3480c.json`):
- the listing digest was unchanged;
- the S2 listing check reported nothing;
- the tool verified and read the substituted bytes;
- only `corpus_inputs_sha256` changed, and S2/S8 compare that value only with each other.

**Confirmed: the substitution can influence reconciliation.** The C4 real-tool case shows how:
1. The inventory is pinned at REV1, and REV2 admits a new eligible document. The authentic REV2 reconciles **FAIL**
   (missing).
2. The new document's metadata identity is substituted with a copy carrying an access marking.
3. C4's committed tool then reconciles **PASS**: the document is ineligible, and the listing digest is unchanged.
4. The `71f3480c` consumer check (listing only) accepts that report.

The test is `test_closure_substituted_identity_that_turns_fail_into_pass_refuses`.

**The correction (I2b).**
- **S1.** S1 records the digest of the **live-authenticated identities** of the complete reconcile dependency set:
  - The dependency set (`real_corpus.reconcile_dependency_paths`) is every `RECONCILE_PATH` the reconcile prefixes list,
    plus `data/manifest.csv`.
  - Each dependency is recorded as `[path, blob_id, lfs_sha256, size]`, or as `[path, null]` when it is legitimately
    absent.
  - S1 obtains the identities through `PinnedRepo.tree` before any byte is fetched.
  - Restricted entries are included as identity metadata only. Their bytes are never requested.
  - The record is INVENTORY `layout.reconcile_inputs.dependency_sha256` / `dependency_count`.
- **The tool.** The reconcile tool reports `corpus_dependency_sha256` / `corpus_dependency_count` (`dependency_paths`,
  `dependency_sha256`). It derives them from the bound prefix records with the same function. When the listing is
  unbound, both are null.
- **S2 and S8.** On a real-source PASS, S2 and the S8 signing reconcile require equality with S1:
  - `RECONCILE_DEPENDENCIES_UNBOUND` when either side is absent or malformed;
  - `RECONCILE_DEPENDENCIES_MISMATCH` when they differ.

  The listing check runs first. `corpus_dependency_sha256` joins the S2/S8 equality set.
- **Unchanged:**
  - legitimate absence (bound as `[path, null]` and by the listing);
  - byte verification (the tool still verifies each read against the identity, and the cache still verifies at
    `read()`);
  - every existing reconcile binding: tree, inputs, listing, registers, inventory and tool.

**Controls.**
- **Positive:**
  - The unsubstituted cache passes with the same S1 values (real tool).
  - The S1 and tool dependency sets and digests are equal on the same cache.
  - Restoring the authentic identity restores equality.
- **Adverse** (each with the listing digest unchanged):
  - the FAIL→PASS substitution;
  - substituted metadata, text and admission-manifest identities (real tool);
  - unbound and mismatched dependency values;
  - each identity field (blob id, LFS sha256, size) and absence versus presence changing the digest.

### Verified: register-transition boundary during stage execution and before signing

**Finding.** At `71f3480c`, the S8 release-signature boundary used the reader's cached binding (`inp.register`). Within
the 0.5 s read window, that binding could be satisfied without re-hashing when a change preserved the file identity
(same size, same inode, modification time restored).

**Correction.** Boundary checks now always re-read and re-hash the register (`check(force=True)` via
`require_staged_register`). They run:
- at the start of every stage S2–S9;
- at the end of every stage S2–S9, before publication;
- immediately before every signature: S5 copies, the S8 release signature, and the S9 scratch verification signature,
  which is newly checked.

Tests use an identity-preserving change on a temporary copy of the register; the committed file is never touched:
- **During a stage:** nothing is published.
- **Before an S5 signature:** nothing is signed.
- **S8 end to end:** a copy of a complete build is re-run from S8, and the register changes after the signing
  reconcile.
  - Nothing is signed: a recording signer saw no call.
  - The previous S8 output is byte-identical to the original.
  - The positive control signs.

**Stated exactly, not overstated.** This is freshness checking at boundaries, not an atomic transaction:
- Each boundary check observes the staged register at the instant it runs.
- Staged READS re-hash when the file identity changes, and at least every 0.5 s. An identity-preserving change can go
  unseen by reads for up to that interval, but never by a boundary check
  (`test_boundary_checks_rehash_while_reads_use_the_stated_window` demonstrates both).
- Nothing holds the register still between checks. A transition reverted between two checks (A→B→A) is not observed.
- A few statements separate the last boundary check from the signature call, with no staged-input I/O between them.

The register is a committed repository input whose change is an owner action. These checks detect such a change at
every boundary; they do not lock it.

### V3A-16 (unchanged: OPEN)

The `b1` job passing in ordinary Linux CI (at `71f3480c` and at the candidate) does not resolve V3A-16's adverse memory
result. The non-deterministic plateau failure at `4aeb4532` stays preserved as adverse evidence. The controlled
procedure is prepared, not executed: `closure/V3A16_LINUX_CONTROLLED_VERIFICATION_RUNSHEET.md`. It needs an
owner-approved resource window on a disposable host.

### C4

The 199 occurrences remain open and untouched. No disputed-text remediation was done.

### Verification of the consolidated candidate `9aa35167`

| Check | Result |
|---|---|
| Full kbuild suite | 661 passed, 1 skipped. 2 failed: the `test_msbuild_evaluated_items_*` cases, which fail only in this worktree because of untracked `obj/` restore output; they pass on a clean checkout and in CI. |
| `test_cas_closure_contract.py` | 40 passed |
| Reconcile tool and gate tests | 52 passed |
| Importer suite under `MIMAMSA_IMPORTER_PARITY=1` | 527 passed (importer code unchanged since `71f3480c`) |
| Fable probe replay at `9aa35167` | Identical to `71f3480c` |
| Substitution probe | `closure/probe_9aa35167.json`: `RECONCILE_DEPENDENCIES_MISMATCH`, with the unsubstituted digest equal to S1. At `71f3480c` the dependency check was absent and the listing check alone accepted. |
