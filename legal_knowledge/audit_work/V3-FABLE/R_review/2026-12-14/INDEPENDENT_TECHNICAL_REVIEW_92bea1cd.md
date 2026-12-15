# Mimamsa V3 residual corrective candidate: preliminary independent technical review (2026-12-14)

**Signing remains on HOLD.** This review does not clear candidate `92bea1cd5e96b15c9c9354914c22fd00d9a24f76` for
signing or acceptance. The six residual corrections close the cases the independent review at `b83b8973` raised.
Independent adverse testing confirmed three further defects in the same boundaries, listed in section 3. Final
acceptance authority remains with Codex.

Reviewer: Fable (preliminary independent technical reviewer). Producer: Opus. No product code, test, threshold,
comparison index or corpus content was changed. No real-corpus build, HF access, signing, production activation, legal
authority promotion or protected evaluation was performed.

## 1. What was reviewed and how

| Item | Value |
|---|---|
| Candidate | `92bea1cd5e96b15c9c9354914c22fd00d9a24f76` (tree `a958ce6a17613ac0c8083642ed0b2e742fba1627`) |
| Code commit | `6643a3c3b32fb5526fd5d8a7a5f1ac471442ac91` |
| Previous candidate | `fbd469a5` |
| Previous independent findings | `b83b8973` (`FINAL-CORRECTIVE-REVIEW-2026-12-14.md`) |
| Producer record | `V3-STREAM-A/V3A_FIXES/SUCC_RESIDUAL_CORRECTIVE_2026-12-14.md` |

- The candidate differs from the code commit only by the producer record and its replay artefacts (4 files).
- The code commit differs from the previous candidate in 8 files: 4 product files, 4 test files. No existing test line
  was removed.
- All testing used one exported copy of the candidate tree in a disposable folder. The copy was not edited.
- Everything was synthetic and invented. The transport was the fixture's fake. There was no network access.
- I read the four changed product files in full, with the callers that reach them.
- Probe scripts and their outputs are in `probes/`. Each probe records what happened; none asserts a pass.

I did not repeat the complete regression, the .NET suites, N1000 or corpus N20. I ran the focused existing suites
only (section 5).

## 2. Disposition of the six corrections

| # | Correction | Disposition | Basis |
|---|---|---|---|
| 1 | Retained tree identities without an index entry | Corrected for the reviewed case. One residual gap confirmed (3.1). One related boundary gap confirmed (3.2). | K1, R2 |
| 2 | Durable quarantine | Corrected on the tested boundaries. Three hardening items (4.1). | K2, K3, K4 |
| 3 | Envelope and receipt-list eligibility | Corrected at function level. No stage-level test exists (4.2). | K5 |
| 4 | Staged-read register binding | Corrected. Limits stated in 4.3. | K6 |
| 5 | Malformed versus absent reconcile identity | Corrected. One rule difference noted (4.4). | R1, K7 |
| 6 | G06 parity rule version 2 | The reviewed adverse cases are closed. One oracle defect confirmed (3.3). | G1, G2, G3 |

### Results of the independent adverse tests

| Probe | What it did | Result |
|---|---|---|
| K1 | Forged tree identity with no index entry, Git and LFS, written before or after the instance loaded its state | Before (4 cases): all refused `BUILD_CACHE_CORRUPT` and listed live. After (4 cases): **accepted** in the 2 where the transport served matching bytes; refused `BUILD_INPUT_HASH` in the 2 where it served authentic bytes. |
| K2 | A quarantine forced between the tombstone check and publication | The fetch **returned the tombstoned content** and left a live object in the cache. The alias was pruned on save. |
| K3a | The quarantine ledger removed while the quarantined object remained | The content was **re-admitted** without refusal. |
| K3b | A torn final ledger line | Every cache instance refused `BUILD_CACHE_CORRUPT` (fail closed). |
| K4 | A separate real process quarantined content held by a stale reader, which then became the writer | Held. Reuse and read refused, both aliases stayed removed on disk and in memory, re-fetch refused `BUILD_CACHE_QUARANTINED`, object preserved in quarantine. |
| K5 | A denied archive member, by SHA-256 and by path, on a cold and a warm cache | Held in 4 of 4. Both containers withheld, 3 of 3 allowed members delivered, no returned file named or contained the denied member. |
| K6 | A register transition after a stage reader was constructed | The existing instance **still returned the bytes** on all three routes. A new reader refused `BUILD_REGISTER_STALE`. S1 was no longer fresh. |
| K7 | 20 identity shapes through the cache rule and the reconcile rule | 18 agreed. 2 disagreed: an identifier with a trailing newline. |
| R1 | Absent and 13 malformed identity shapes on each of the three dependency kinds | Held. 39 of 39 malformed states were `CORPUS_TREE_MALFORMED`. No two states shared a digest. |
| R2 | A forged retained entry for a path the revision does not list, under a prefix that is re-listed live | The live run **completed**. The forged entry stayed in the tree file. The reconcile verdict for the document **changed** (3.2). |
| G1 | The genuine fixture pair, then every single-file deletion, one-byte change, reversion and re-serialisation | Genuine accepted. 0 false acceptances across 39 files. |
| G1 | Every single-field change of the streaming ImportResult | 1 false acceptance: an unknown extra key in `accounting_digests`. |
| G2 | A receipt file removed while a surviving row still names it | Rejected, as required. |
| G3 | A real signed synthetic bundle whose quarantined document carries a candidate | The rule **rejected the genuine importer output** and **accepted the adverse output** (3.3). |

## 3. Additional confirmed defects

### 3.1 An identity merged from disk at the ownership claim is admitted without a live listing

- **What happens.** `fetch` authenticates the retained entries it holds in memory, then takes writer ownership.
  Taking ownership merges the tree file from disk. `tree()` then treats a merged entry as already known and does not
  list it. The download is verified against that merged, unlisted identity.
- **Confirmed.** K1, "after construction": the path was not listed live, the alternate bytes were indexed and the
  object entered the cache. This contradicts the stated invariant that no bytes are admitted under a retained identity
  this process has not listed live.
- **Consequence.** With an authentic transport the run refuses `BUILD_INPUT_HASH`. Admission of wrong bytes needs two
  things at once: a cache write between instance load and the ownership claim, and a transport that serves bytes
  matching the forged identity. This is the same class as the original finding, with a much narrower precondition.
- **Severity.** Low to moderate. It is a real breach of the stated invariant, with a narrow window.

### 3.2 A forged retained entry for an unlisted path survives a live run and changes the reconcile verdict

- **What happens.** A live prefix listing compares only the paths the listing returns. A retained entry under that
  prefix that the pinned revision does not list is neither refused nor removed. The build never requests it, so it is
  never authenticated. The reconcile tool reads every key of the tree file and treats the entry as listed.
- **Confirmed.** R2: the revision listed a text and no metadata record for a document. A forged metadata entry, with a
  matching index entry and cache object, was added at rest. The next connected run completed without refusal. The
  reconcile verdict for that document changed from unresolved (`no_metadata_record`) to ineligible
  (`host_not_allow_listed`). Requesting the forged path directly was refused `BUILD_CACHE_CORRUPT`, so the check
  exists but is not applied here.
- **Consequence.** An unresolved document fails the reconciliation; an ineligible one does not. A write to the fetch
  cache alone, with no transport compromise, can therefore turn a failing reconciliation into a passing one for a
  document that has a text and no metadata record. The build does not compare the reconcile dependency set with its
  own authenticated S1 inventory.
- **Limit of the evidence.** I did not check whether any such document exists at the real pinned revision. That needs
  real-corpus access, which is not authorised here.
- **Severity.** Moderate. It affects a release gate and needs only local cache write access.

### 3.3 The G06 rule does not model candidates of a quarantined document

- **What happens.** The importer withdraws the candidates of a document that has no served copy. The rule expects the
  candidate surfaces to be unchanged from the reference.
- **Confirmed.** G3, with a real signed synthetic bundle: the reference served one candidate of the quarantined
  document, and the streaming importer correctly withdrew it. The rule rejected that genuine output. When I restored
  the candidate on every serving surface of the streaming site, the rule accepted it.
- **Consequence.** The claim that the rule accepts exactly one site is false when a quarantined document has
  candidates. A regression that leaves such a candidate servable would pass the oracle, and a parity-enabled run on
  such a bundle would fail on correct behaviour. The product importer behaved correctly in this test.
- **Severity.** Moderate for the oracle. No product defect was shown.

## 4. Residual risks and limitations

### 4.1 Quarantine

- The tombstone check runs before the per-object lock is taken (K2). I could reach this only by forcing the
  interleaving. With one register per process and one writer per cache, the register denies the content first.
  Hypothesis for product reachability; confirmed as a coordination gap.
- The ledger is a single point (K3a). If it is lost, tombstones are silently empty although the quarantined object is
  still present under its SHA-256 name.
- A torn final line makes every cache use refuse until someone repairs the ledger by hand (K3b). The producer record
  describes only the transient case of a concurrent reader.

### 4.2 Envelopes

- The producer suite and my probes test `_transported_receipts` directly. No test runs S1 with a receipts transport,
  so the claim that withheld containers are never inventoried or staged rests on reading `_real_sources`.
- The real fetch plans pin two transports. Two generations sharing one cache were not tested.
- The containers stay indexed and readable in the private fetch cache, as the producer states.

### 4.3 Staged reads

- A reader already constructed keeps the register it loaded (K6). The exposure is bounded to the stage in flight:
  every stage constructs its own reader, a new reader refuses, S1 is no longer fresh, and S1 refuses a register that
  does not hash to the spec pin. I did not exercise a full engine run across a transition.
- The old staged hard link stays on disk (link count 2 in K6). The ledger records the count of other links, not where
  they are. Nothing removes them.

### 4.4 Reconcile identities

- The producer record says the reconcile rule is tested to equal the cache rule. It differs for an identifier with a
  trailing newline: the cache patterns use `$` with `match`, which accepts it; the reconcile tool uses `fullmatch`.
  The cache side then fails closed on comparison, so I found no acceptance path.
- A malformed identity outside the dependency set does not change the inputs digest. This is by design; the full tree
  digest still differs.

### 4.5 G06 rule

- The rule takes the quarantined copies from the streaming output. It checks that the difference is consistent, not
  that the right copies were quarantined. If the importer quarantines nothing, parity passes without the rule.
- The rule refuses a site with more than one generation, so it applies only to a fresh site.
- The fixture has one served governed copy. Shared receipts, shared derivatives and several served copies are tested
  only by editing both trees, by the producer and by me.
- An extra unknown key in `accounting_digests` is not compared.
- A malformed `copies` value made the comparator raise `TypeError` instead of reporting. That is not an acceptance.

### 4.6 This review

- Synthetic fixtures only, on Windows with Python 3.13. No Linux run.
- My probes reuse the producer's fixture builders (fake transport, bundle harness). A fault common to those builders
  would not be visible to me.
- Preliminary review by one reviewer. Agreement between AI reviewers is not acceptance.

## 5. Answers to the additional review questions

1. **Disk state merged during ownership acquisition.** Yes. It can introduce a retained identity that this process
   never listed live, and a download is then admitted under it (3.1).
2. **A staged reader already constructed.** Yes, it keeps using the register it loaded. Existing guarantees bound this
   to the stage in flight (4.3). They do not stop that stage from finishing.
3. **Tombstone checks, publication and index updates.** Consistent across real processes and stale writers (K4). Not
   atomic within one process: the check is outside the object lock (4.1).

## 6. Preserved invariants

| Evidence | Result |
|---|---|
| Files unchanged between `fbd469a5` and `6643a3c3` | Canonical archive validation, MIML integration, stage engine, build lock, frozen S3-A reference, importer, C16 site logic, MIML release gate, eligibility module, workflow definitions |
| Existing test lines removed by the corrective commits | 0 |
| kbuild cache, publication, residual, receipts transport and reconcile-input suites | 128 passed, 1 skipped |
| Importer G06 rule and G06 binding suites | 25 passed |
| Reconcile tool suite | 25 passed, 21 subtests passed |
| Offline resume, ordinary warm substitution refusal, non-owner refusal | Covered by the suites above; not re-derived independently |

The skip is the directory-junction case. These are focused suites, not the complete regression.

## 7. Consolidated correction list

1. **Unlisted retained entries (3.2).** When a prefix is listed live, refuse a retained entry under it that the
   listing does not name. Alternatively, bind the reconcile dependency set to the build's authenticated S1 inventory.
2. **Identity at download (3.1).** Admit a download only under an identity this process listed live, checked after
   the ownership claim.
3. **G06 candidates (3.3).** Derive the candidate narrowing in the rule: verified candidates, the candidate records
   file, the servable and item-document sections and the candidate evidence. Add a fixture with a candidate.
4. **Hardening, not blocking on the evidence here.**
   - Take the tombstone check inside the per-object lock.
   - Treat a quarantined object without a ledger entry as a tombstone, or refuse.
   - Give a torn ledger tail a defined recovery.
   - Use full-string matching for identifiers in the cache.
   - Add a stage-level S1 test with a receipts transport and a denied member.
   - Compare unknown `accounting_digests` keys.

## 8. Verification tasks that need Codex

1. Reproduce 3.1, 3.2 and 3.3 independently at the pin, from the specification rather than from my scripts.
2. On the real pinned canonical revision: count documents that list a text and no metadata record (the precondition
   of 3.2), and check whether any G06-quarantined document carries candidates (the precondition of 3.3).
3. Run S1 with a receipts transport and a denied member, with two generations on one cache, and verify the inventory
   and the staged file set.
4. Run a register transition during a full engine run, including S8, and confirm no later stage consumes the output.
5. Check ledger append durability and the concurrent partial-line read on native Windows and on Linux.
6. Run the complete regression and CI at the pin. I ran 178 focused tests.
7. Exercise the G06 rule on a bundle with several served governed copies, a shared receipt and a shared derivative
   produced by the importer itself.

## 9. Disclosure screen

- The review and the probe files contain synthetic identifiers and repository paths only.
- A pattern screen found no e-mail address, credential, user name or private path.
- No manual text, restricted identity or private comparison evidence was read or reproduced.

## 10. Evidence

`probes/` holds the three probe scripts and their outputs. Each script takes the candidate checkout and a scratch
folder as arguments.

| File | SHA-256 (first 16) |
|---|---|
| `adv_kbuild.py` | `cf529890683d426e` |
| `adv_reconcile.py` | `e8cd21d1a237e7ae` |
| `adv_g06.py` | `df4e677d9b930d3e` |
| `results_kbuild.jsonl` | `d7b46d29b561d4ec` |
| `results_reconcile.jsonl` | `3b4eb70b312e33ec` |
| `results_g06.jsonl` | `972d466ad9e32cec` |
