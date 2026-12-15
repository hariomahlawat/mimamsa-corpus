# Mimamsa V3: final preliminary review and Release 1 readiness (2026-12-14)

**Preliminary disposition: the corrected integrity boundaries are ACCEPTED on the tested boundaries, with stated
limits. I found no release-blocking defect in the closure.** Signing remains on HOLD. This is the preliminary
reviewer's view; final acceptance remains with Codex and the release decision with the owner.

Reviewer: Fable. Producer: Opus. No product file, test, gate, threshold, index, register or corpus content was changed.
No real-corpus build, signing, HF access, protected evaluation or disputed-text remediation was performed.

## 1. What was reviewed

| Item | Value |
|---|---|
| Candidate | `1e6b88dd1c06e37b56ba02fd54fbc03f7e3a5282` (tree `c1b2614fda973deff7c4dabf0d13189831e00044`) |
| Executable code | `9aa351677d88fb4af49d071cefb9998f9700615c` |
| Baseline of the differential review | code `6643a3c3`, my findings at `fee5c008` |
| Producer records read | `SUCC_INTEGRITY_CLOSURE_2026-12-14.md`, `PROGRESSIVE_RELEASE_ASSESSMENT_2026-12-14.md` |

- The candidate adds only records, replay artefacts and one `.gitattributes` line to the code commit.
- The code commit changes 6 product files and the reconcile tool against the baseline. I read each diff in full.
- All testing used one exported copy of the candidate in a disposable folder, with synthetic content and a fake
  transport. The copy was not edited.
- I did not repeat the complete regression, the .NET suites, N200, N1000 or corpus N20.

## 2. Integrity closure

### 2.1 Disposition by invariant

| Invariant | Disposition | Independent basis |
|---|---|---|
| I1 identity authentication | **Accepted** | K1: all 8 cases refuse and list live; nothing indexed. |
| I2 reconcile dependency set bound to S1 | **Accepted** | R2 refuses in the cache and in the tool. C1, C2, C3 below. |
| I3 tombstone, publication and index as one transaction | **Accepted** | K2 refuses; the object is not live. |
| I4 quarantine state consistent or refused | **Accepted, one limitation** (3.1) | K3a and K3b refuse. C4 below. |
| I5 register consistency | **Accepted as a freshness model** (2.3) | K6 refuses on all three routes. C5 below. |
| I6 full-string identifiers | **Accepted** | K7: 0 disagreements in 20 cases. |
| I7 stage-level transport | **Accepted on the producer's test** | I ran the producer's S1 test; K5 still holds at function level. |
| G06 rule version 3 | **Accepted, with limits** (3.2) | G3 genuine output accepted, adverse output rejected. G1 sweeps: 0 false acceptances, 0 raises. |

### 2.2 Replay and new adverse tests

**Replay of my earlier probes.** The producer adapted the probes where an interface changed. I read the adaptation
diff; each change is interface-only. I ran the adapted probes on my pinned copy. My outputs are byte-identical to the
producer's replay outputs for all three sets (29 result lines).

| Earlier defect | At `92bea1cd` | At the candidate |
|---|---|---|
| 3.1 identity merged at the ownership claim (K1) | Accepted alternate bytes | Refused `BUILD_CACHE_CORRUPT`, listed live |
| 3.2 forged entry for an unlisted path (R2) | Live run completed; verdict changed | Live run refused; tool `CORPUS_TREE_UNLISTED` |
| 3.3 G06 and candidates of a quarantined document (G3) | Genuine rejected; adverse accepted | Genuine accepted; adverse rejected |

**New probes written for this review** (`probes/adv_closure.py`).

| Probe | What it did | Result |
|---|---|---|
| C1 | Between S1 and S2, forged metadata for a text-only document, made self-consistent in tree, index and object | Tool refuses `CORPUS_TREE_UNLISTED`. |
| C1 | The same, with the prefix record also rewritten to name it | Tool accepts the tree; consumer refuses `RECONCILE_LISTING_MISMATCH`. A later live listing refuses. |
| C2 | A listed dependency's identity substituted consistently; listing unchanged | Consumer refuses `RECONCILE_DEPENDENCIES_MISMATCH`. |
| C3 | S1 digest missing, report digest missing, digest with a trailing newline | All refuse `…_UNBOUND`. None passes. |
| C4 | A tombstone append torn at 4 distinct sampled offsets, then the explicit recovery | See 3.1. |
| C5 | Register changed with size and time preserved; ordinary change; change reverted; register removed | See 2.3. |

In C1 and C2 the unforged cache gave the same listing and dependency digests from the build and from the tool.

**Existing suites on the pinned copy.** 213 passed and 1 skipped (kbuild cache, closure, gate-integration and
transport suites); 52 passed (importer G06 suites); 25 passed with 21 subtests (reconcile tool). The skip is the
directory-junction case.

**Earlier safeguards.** No change between the baseline and the code commit in the application, the contract, the
installer, the stage engine, the build lock, the held-copies module, the importer, the frozen reference importer, the
release gate, the eligibility and disclosure tools, the configuration or the workflows. Ten existing test lines were
removed; each is a rename to rule version 3 or a call updated for a new parameter.

### 2.3 Is the register freshness model sufficient?

**Yes, under an enforced immutable build-input policy, and only under it.**

What C5 observed:

| Case | Staged read | Boundary check |
|---|---|---|
| Change preserving size and time, within 0.5 s | Not seen | Refused `BUILD_REGISTER_STALE` |
| The same, after 0.5 s | Refused | Refused |
| Ordinary change | Refused at the next read | Refused |
| Register removed | Refused | Refused |
| Change reverted between two boundary checks | Not seen | Not seen |

- Stages S2 to S9 are all wrapped with a boundary check at entry and before publication. Each signature in S5, S8 and
  S9 has its own check immediately before it.
- The producer's record states the two blind spots exactly. I found no undisclosed one.
- Why the blind spots are acceptable under the policy: the register is pinned by the spec and checked at S1. A build
  that ends with the active register equal to the pinned one has produced the output of its pinned inputs. A change
  that was reverted leaves no restriction in force that the output ignores.
- Why the policy must be enforced, not assumed: without it, a restriction added and then removed during a build is
  invisible. The checks detect a change; they do not lock the file.
- Minimum enforcement for Release 1, with no new code: build from a clean detached checkout at the pin, and record an
  empty `git status` before S0 and after S9. A restriction that arises after signing is a matter for the next
  release and the application's own denial path, not for this model.

### 2.4 Consequence for the existing Stage 1 build

A real-source reconcile at S2 or S8 now refuses unless S1 recorded the listing and dependency digests. The held Stage 1
build was produced before this code, so its inventory cannot carry them. By reading the code, signing it under the
candidate would refuse `RECONCILE_LISTING_UNBOUND`. I did not run this. Release 1 therefore needs a new build from S1
at the accepted pin, on a fresh cache, under a new clearance.

## 3. Non-blocking limitations and their containment

### 3.1 Torn-ledger recovery can drop a tombstone that the fragment identifies

- **Observed (C4).** The tombstone line is written with its keys sorted, so `sha256` is the last key. Recovery keeps a
  tombstone only when the fragment holds a complete `"sha256"` field. The fragment names the same SHA-256 in its
  `object` field at 135 of 284 truncation offsets. At 2 of the 3 sampled offsets of that kind, recovery dropped the
  tombstone, and a fetch without a register then returned the content. (The results file records `sampled: 5`; two
  of the five offsets coincide.)
- **The record overstates this.** It says recovery keeps the tombstone when the fragment contains a complete
  identifier.
- **Why it does not block.** A torn append means the quarantine never completed and the object never moved. Recovery
  is an explicit operator action that preserves the found ledger byte for byte. Every build fetch carries the
  register, which screens the content again by SHA-256 (K5, warm cache).
- **Containment.** After any ledger recovery, use a fresh cache for a release build. Correction for a later cycle:
  also read the identifier from the `object` field.

### 3.2 G06 rule version 3

- The rule still takes the quarantined copies from the streaming output. It checks that the difference is
  consistent, not that the right copies were quarantined.
- It applies only to a site with exactly one generation.
- Multiple served copies and a shared derivative are covered by the producer's two real signed bundles. I ran those
  tests; I did not derive that fixture independently.

### 3.3 Other limits carried forward

- The tool derives its listing from the cache's prefix records; the binding is equality with S1's live digest.
- A withheld receipt archive stays in the private fetch cache. Staged hard links of a later-restricted object are
  counted, not located.
- Fetch plans older than the current real plan lack reconcile inputs and now refuse at S2.
- CI at the code commit is reported as 12 of 13, with the Linux application job failing on V3A-16. I did not
  authenticate CI.
- Synthetic fixtures only, on Windows with Python 3.13. My probes reuse the producer's fixture builders.

## 4. Progressive-release assessment

### 4.1 Can the C4 repository findings be separated from release acceptance?

**Yes.** Containment is demonstrated for the Stage 1 tree and must be demonstrated again on the Release 1 tree.

- The producer intersected the private 87-file set with the 521-file code inventory, the 15 committed local inputs
  and the application sources: 0 in each.
- My earlier public check used the 93-file referral as a superset and found one build input on it. That file was
  rewritten after the referral scan. The producer's result means it is no longer in the open set. The two results
  agree.
- **Correction to my earlier reassessment (`b998f76f`).** I wrote that the release gate fails only at 40 words. That
  was wrong. The gate also fails on any 12-word residue fingerprint. Codex's zero-finding Gate 5 replay therefore
  covers the shipped unit at the referral's threshold. I withdraw the "blocker until rescanned" classification of
  that file.
- **One gap.** The gate scans the knowledge bundle. The application package and installer payload are a separate
  release surface, and the producer records them as unverified. They need the existing strict disclosure check, with
  the index required, on the Release 1 package.
- The repository obligation is unchanged: all 199 occurrences remain open.

### 4.2 Do existing mechanisms isolate defective documents and dependent records?

**Yes for the mechanisms I could test; one classification in the producer's table needs correcting.**

| Mechanism | Level | My evidence |
|---|---|---|
| Restricted-material register | document, copy, path | Tested: K4, K5, K6, C5. |
| Quarantine tombstones | copy | Tested: K2, K3, K4. |
| G06 quarantine with candidate withdrawal | copy and dependants | Tested: G3 on five serving surfaces. |
| Held-copies register | copy | Not tested by me; Codex evidence E11. |
| Bundle validation of candidates against bundled documents | dependant | Read in the contract code; not tested. |

- **Correction.** The producer classes documents decided UNRESOLVED by the reconcile rule as non-blocking. They are
  not. The reconcile result is FAIL when any document is unresolved, and the build refuses. Only INELIGIBLE and
  restricted documents are informational. That is the correct gate behaviour and should stay.

### 4.3 Is a minimal federated exception register sufficient?

**Yes, on four conditions.** It need not be a workstream.

1. It is generated mechanically from the registers already enforced, and is never itself an enforcement point.
2. It is checked both ways at release: every enforced exclusion appears, and every entry names its enforcing
   mechanism.
3. It holds identifiers, hashes, reason class, corrective requirement and re-admission criterion only. No wording.
4. It is part of each release record, so re-admission is visible as a difference between two releases.

### 4.4 How can unresolved documents be formally withheld without weakening a gate?

- **Use the enforced register.** An owner-authorised entry by document id in the restricted-material register makes
  the reconcile decide that document without reading it, as restricted, which is an informational count. The fetch
  skips it before download and staged reads refuse it. The register hash is pinned in the spec, so the decision is
  part of the build identity.
- **This fails in the safe direction.** A withheld document also leaves the public comparison set, so the disclosure
  gate subtracts less, not more.
- **Do not** remove `unresolved` from the failing set, add an allow-list of unresolved documents, or drop a document
  from a plan without a register entry.
- **Limits.** I established this by reading the reconcile rule, not by running it. The register does not distinguish
  "restricted" from "withheld pending evidence"; the exception register must carry that reason and the re-admission
  criterion.

### 4.5 Is Windows-first commissioning defensible while Linux V3A-16 is open?

**Yes, with conditions.**

- Codex's two independent Windows Workstation N200 controls were bounded at -0.013 and -0.015 MiB per switch against
  the unchanged 0.05 limit. The adverse results are on a shared Linux CI runner at N20.
- Conditions:
  1. Release 1 declares Windows as its only supported platform. Linux is stated as unsupported.
  2. V3A-16 stays open. The adverse Linux results and the failing CI job stay in the record. The job is not made
     optional and not re-run until green.
  3. The independent corpus N20 on Windows passes at the release pin, with the measured memory requirement stated as
     an installation prerequisite.
- The controlled Linux run is a continuous-improvement obligation, not a Release 1 blocker, under those conditions.

## 5. Blockers and continuous-improvement obligations

**Mandatory before Release 1.**
1. Codex acceptance of the integrity closure at this candidate.
2. A new real-corpus build from S1 at the accepted pin, on a fresh cache, under the owner's clearance.
3. Gate 5 passing on that tree with complete coverage, and the fresh S2 and S8 reconcile passing with bound digests.
4. The strict disclosure check on the application package and installer payload.
5. Every unresolved document either resolved or withheld through the register.
6. The federated exception register generated and checked for that release.
7. Windows corpus N20 and the isolated offline installation with backup and restore.
8. The owner's release decision and signing.

**Continuous improvement, not blocking.**
- C4 repository remediation of the 199 occurrences.
- V3A-16 controlled Linux verification.
- Recovery of the 14 held copies; the reuse decision on the 10 re-acquired instruments; the HC and SC item review.
- The ledger-recovery correction (3.1) and the G06 limits (3.2).

## 6. Minimum tasks that need Codex

1. Independent disposition of I1 to I7 and G06 version 3, from the specification.
2. Confirm on a retained real build that S8 under the candidate refuses without S1 digests (2.4).
3. On the new build: authenticate S1 digests against the S2 and S8 reports, and replay Gate 5.
4. Repeat the C4 intersection on the 87 files at the final pin, and scan the installed package.
5. One synthetic run showing a register entry by document id turns an unresolved document into a restricted count.
6. Windows corpus N20 and the offline installation replay.
7. Authenticate CI at `9aa35167`, including the failed Linux job.

## 7. Recommended Release 1 acceptance checklist

| # | Check | Evidence required |
|---|---|---|
| 1 | Accepted code pin | Codex disposition naming the commit |
| 2 | Immutable inputs | Clean detached checkout; empty `git status` before S0 and after S9; spec, plan and register hashes |
| 3 | Fresh cache | New cache root; no ledger recovery performed on it |
| 4 | S1 authenticated | Inventory carries listing and dependency digests |
| 5 | Reconcile | S2 and S8 PASS; digests equal S1; zero unresolved |
| 6 | Disclosure | Gate 5 PASS, zero findings, complete S7 coverage, no pin drift; package scan PASS |
| 7 | Exceptions | Federated register generated; both-way completeness check; each withheld item has a register entry |
| 8 | Parity | Importer parity run recorded; rule version 3 where a quarantine occurs |
| 9 | Lifecycle | Windows corpus N20 within the unchanged limit; memory prerequisite stated |
| 10 | Installation | Offline install, backup and restore on the isolated target |
| 11 | Platform statement | Windows only; V3A-16 open; adverse Linux evidence referenced |
| 12 | Open obligations | C4 199 open; held copies; CI status with the failed job |
| 13 | Decision | Owner release decision; signing record |

## 8. Disclosure screen and evidence

- Paths, counts, commit ids, refusal codes and synthetic identifiers only. No Manual wording, source wording,
  fingerprint or private occurrence record was read or reproduced.
- A pattern screen found no e-mail address, credential, user name or private path.

| File in `probes/` | SHA-256 (first 16) |
|---|---|
| `adv_closure.py` | `8390d74dca16b5ad` |
| `results_closure.jsonl` | `3ab9e5bbb0776e27` |
| `replay_kbuild.jsonl` | `671a73f78a6cfb57` |
| `replay_reconcile.jsonl` | `abd5a0856c254c67` |
| `replay_g06.jsonl` | `af7c64ebd68f147c` |

The replay outputs were produced with the producer's adapted copies of my probes, which are in the candidate under
`V3A_FIXES/closure/probes_adapted/`.
