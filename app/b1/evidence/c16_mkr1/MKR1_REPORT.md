# MKR-1: first full canonical knowledge release (development build)

| | |
| --- | --- |
| Release | `R16-real-full-f8a46dfa-20261205-d4b30c9c` (sequence 1, FULL, lexical-only, **development-signed**) |
| Source | `hariomahlawat/mimamsa-corpus` @ `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (owner pin, OD-S4-02); v7 reference package @ `217020db…` (never served) |
| Spec / plan | `app/kbuild/specs/real-full-f8a46dfa.spec.json` (sha256 `17b3baf7…fe04a`), fetch plan `d4b30c9c…6a10`, both byte-unchanged since the pin; authorisation record `real-full-f8a46dfa.authorisation.json` |
| Code | branch `claude/c16-s4-integration` (draft PR #101); build 1 from `1c0d64ca` |
| Level | **FULL-CORPUS development build** on the shared development host. Not target-host, production, legal or contract-2.1 acceptance. Every FG gate stays OPEN. No HF writes |

## 1. Preconditions (owner §6)

All four held before the build (`BUILD_WINDOW.json`, `PREFLIGHT.json`):

| Precondition | Evidence |
| --- | --- |
| Stage 4 integration CI green (Linux and Windows) | #101 at `737f551f`: 26/26 |
| Measured disk preflight | PASS: E: 36.10 GiB free − 13.12 GiB planned = 22.98 GiB (floor 10 GiB); C: 33.74 − 11.13 = 22.61 GiB (floor 5 GiB) |
| Window and budget recorded | 2026-12-05 17:45 → 2026-12-06 09:00 IST; spec budget: 2 workers, 4 GiB hard stop, below-normal CPU, low I/O, 32 GiB tree, 5 GiB floor |
| Competing intensive processing suspended | 30 s process sample: nothing above 50 % of one core; no OCR, conversion or journey running |

## 2. Build, accounting and reproducibility

| Item | Build 1 (E:) | Build 2 (C:, independent clean) |
| --- | --- | --- |
| Outcome | BUILT, S0–S9 | BUILT, S0–S9 |
| Wall time | 4,421 s (S1 fetch 3,043 s, cold) | 3,643 s (own fresh cache, cold) |
| Peak process-tree RSS | 3.47 GB (4 GiB hard stop) | 3.19 GB |
| Peak disk | build tree 13.6 GB, cache 1.7 GB | build tree 13.3 GB, cache 1.7 GB |

Stage timings, build 1 (s): S0 0.1 · S1 3,043.1 · S2 154.7 · S3 56.3 · S4 42.1 · S5 336.0 · S6 78.1 · S7 84.0 · S8 16.6 · S9 574.7.

**Reproducibility (`REPRODUCIBILITY.json`): byte-identical.** All 8,325 bundle files have the same path, size and sha256. The full-state digest is `5c68000b…8860` for both builds. `SHA256SUMS`, `SHA256SUMS.sig` (signature bytes), `RELEASE.json`, `KNOWLEDGE_RELEASE.json`, the S0–S9 stage manifests and S9 `VERIFY.json` are identical. Build 2's temporary tree was removed after the evidence was committed. Its log is kept on E:.

**S9 verification (build 1).** Every component was verified:
- GRAPH: exact re-derivation over all 4,302 documents, 19,101 nodes, 40,933 edges, 0 structural issues.
- LEXICAL_INDEX: postings re-derived over the full population, 64 query-parity checks, SQLite quick check, source digest equals site.
- KNOWLEDGE_ROWS: re-derived and compared.
- TEXT_STORE: source digest equals site.
- Source accounting: recomputed and equal.
- Accelerators: rebuilt byte-identically on a fresh site.
- v7 candidate sets: clean.
- Production mode refuses the development signature.

**Document accounting (`OUTCOME_REGISTER.md` / `.json`).** Every one of the 4,314 selected documents has exactly one outcome:

| Outcome | Documents |
| --- | ---: |
| SERVED | 4,297 |
| SERVED_NO_LEXICAL_PASSAGES (Hindi editions of five Acts; the English lexical tokenizer indexes nothing) | 5 |
| EXCLUDED_SOURCE_DEFECT (truncated preserved originals, `UNOPENABLE_ORIGINALS.json`) | 12 |
| **Selected** | **4,314** |

Further results:
- No document is missing from the release, and no unselected document was shipped.
- Every shipped document has its original and its derived text.
- No shipped document carries legal approval: all are `T0_RESEARCH_ONLY`, with `legal_applicability: NOT_ESTABLISHED`.
- Pages: 85,314 expected, 84,769 converted. The difference is the 545 pages of the 12 truncated originals.

**The 12 truncated originals**:
- They are Delhi High Court judgments from 2025–26, from the AWS Open Data mirror of eCourts.
- None has a `%%EOF` trailer, and PDFium reports "Data format error".
- Their sha256 equals the canonical metadata, so the canonical copy itself is incomplete.
- The metadata-only dry run could not see this.
- Disposition: excluded and accounted for. Re-acquisition from the official source is a later incremental item and needs owner approval.

## 3. Commissioning on an isolated development installation (`COMMISSION_JOURNEY.json`)

**Run.** The unchanged acceptance path was used: `c16_s3_acceptance.py real-sample`, then `S3AcceptanceRealSample`.
- Isolated site, private development cluster 127.0.0.1:55499.
- Disposable `c16s3c_acc*` databases, all dropped.
- `mimamsa_b1*` and every other existing database untouched. No services installed.

**124/124 checks.** They cover:
- install with measured preflight;
- hardened database probe matrix;
- signed exclusion channel;
- release-media path safety;
- streaming import (signature, sums, digests);
- B03 rows and B04 component staging (KNOWLEDGE_ROWS, LEXICAL_INDEX, TEXT_STORE, GRAPH all VERIFIED; outcome `ACTIVE_DEGRADED`, lexical-only as declared);
- bound staging marker;
- journal init;
- web start in activation mode;
- baseline;
- withdrawal of a judgment (by doc id) and a statute (by copy hash) through the signed channel;
- the full route sweep (both withdrawn copies withheld, content-free, on every route; the control served);
- the vector phase.

| Step | Time |
| --- | ---: |
| Install | 3.6 s |
| Streaming import | 218 s |
| PostgreSQL staging | 128 s |
| Web start | 37.8 s |
| Baseline | 4.5 s |
| Surface matrix | 1.4 s |
| Vector phase | 217 s |

**Journey defect found at full scale and corrected (`b793ac6c`).** The graph-node control was E1's *first* neighbour. At full scale that neighbour is an unresolved reference attested only by E1. The application correctly withholds such a node once E1 is withdrawn, so the 404 was right and the control choice was wrong. The control is now a neighbour still connected to other material. An E1-only neighbour is an additional **withheld** subject, which turns the behaviour into an asserted safeguard. The first run passed 55 checks before reaching it.

## 4. Performance (shared development host; not target-host or capacity claims)

**Host.** Windows 11, 12 logical CPUs, 15.8 GB RAM. Service and load generator both ran below-normal with affinity 6 of 12 CPUs. Disposable databases.

**Import and revalidation (`SERVING_SITE.json`).**
- Streaming FULL import of 4,302 documents: 227 s, peak working set **182 MB**. The REAL-SAMPLE 290 figure was 137 MB. *Corrected 2026-12-06 (C16-IR101-06):* record payloads are streamed, but memory is not O(1); identifier and cross-record indexes grow at roughly 11 KB per document on these two points (measurements unchanged).
- Full marker revalidation (17 bound files, 466 MB re-hashed): 1.2 s.

**Load test (1, 10 and 25 users).** Closed loop with no think time. Same harness, mix and settings as the REAL-SAMPLE `LOAD_TEST.md`. Files: `load-test-full-corpus-memory.json`, `load-test-full-corpus-disk.json`. **0 errors and 0 pool errors in every profile.**

| Engine | Users | req/s | p50 | p95 | p99 | search p95 | graph p95 | statutes p95 | working set max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| memory | 1 | 94.6 | 2.3 | 38.5 | 46.1 | 34.5 | 25.8 | 3.1 | 3.18 GB |
| memory | 10 | 279.2 | 14.6 | 116.9 | 264.3 | 154.6 | 56.0 | 23.0 | 3.85 GB |
| memory | 25 | 284.0 | 27.1 | 370.7 | 671.5 | 514.3 | 113.4 | 54.2 | 4.22 GB |
| disk | 1 | 105.7 | 2.7 | 37.8 | 45.0 | 28.3 | 25.5 | 3.3 | 1.75 GB |
| disk | 10 | 319.4 | 18.5 | 102.2 | 138.7 | **97.9** | 66.2 | 30.8 | 1.44 GB |
| disk | 25 | 324.3 | 46.5 | 240.7 | 343.4 | 267.4 | 132.0 | 80.8 | 1.66 GB |

Latencies are in ms.

**Start-up.**
- Memory engine: 66.5 s (generation load and re-hash 50.2 s, index build 11.7 s).
- Disk engine: 49.2 s (re-hash 20.8 s, index build 24.3 s; the shipped index was not adopted in this run).

**Against the existing criteria** (on a much smaller host than the reference 16 cores / 64 GB):

| Criterion | Result |
| --- | --- |
| Search p95 < 1 s at 10 concurrent | met (memory 155 ms, disk 98 ms) |
| ADR-0007 disk search p95 ≤ 300 ms at 10 readers | **met at full corpus** (98 ms); previously not met on synthetic data |
| Graph depth-1 p95 well under 100 ms at 10 readers | met (56 / 66 ms) |
| Metadata p95 < 300 ms at 25 users | met (54 / 81 ms) |

**Regressions and observations against REAL-SAMPLE 290:**
- Throughput roughly halves (284 against 552 req/s at 25 users, memory engine).
- Single-user search p50 rises from 4.5 ms to 22 ms (17 ms on disk).
- The memory engine holds the whole corpus in RAM (3–4 GB).
- Under 25 concurrent users the disk engine is better on every operation's tail. ADR-0007 keeps `memory` as the operational default; changing it needs owner authorisation.
- Build-side memory headroom is thin: a 3.47 GB peak against a 4 GiB stop. A larger corpus needs either a higher cap or more streaming on the build side.

## 5. Refusal matrix on the MKR-1 bundle (`REFUSAL_MATRIX.json`)

FULL-CORPUS, isolated scratch sites. **13/13 refused**, with the site unchanged after each; the release itself still imports and activates as the baseline.

| Class | Variants | Codes |
| --- | --- | --- |
| Tampered | original, text, accelerator component, signature; each without and with re-signing | `CHECKSUM_MISMATCH`, `KR_INVENTORY`, "claimed original not present", `SIGNATURE_INVALID` |
| Incomplete | missing file, missing component | `MISSING_FILE`, `KR_*` |
| Incompatible | contract major version | `INCOMPATIBLE_CONTRACT` |
| Stale | the same release offered again (no-op, nothing rewritten); a new release id at an equal sequence | refused |

## 6. Incremental release (DELTA) at meaningful scale (`DELTA_EQUIVALENCE.json`)

**The release pair.** Two isolated development releases were built from the same pinned revision. They are demonstration only: nothing outside the approved population is involved, no Codex corpus is used, and neither is ever served as MKR-1.
- **Base `R16-mkr1-devbase-…-ab2655a3`** (FULL, sequence 1): MKR-1's selection minus every 2026 judgment. 3,712 selected, 3,700 served. Built in 1,543 s.
- **DELTA `R16-mkr1-devdelta-…-d4b30c9c`** (sequence 2): adds 602 judgments and 6,783 pages to reach the MKR-1 population (4,302 served). Built in 1,861 s.
- S9 confirmed `base_plus_delta_equals_full_state`.
- **Transport:** 1,206 files and 605 MB, against 2.19 GB for the FULL release, about 72 % less.

**Site-side results** (`c16_s4_delta.py real-sample`):

| Step | Time | Peak working set |
| --- | ---: | ---: |
| Base import (3,700 docs), site X | 194 s | 167 MB |
| DELTA applied (→ 4,302 docs), site X | **529 s** | 299 MB |
| Base import, site Y | 141 s | 168 MB |
| FULL import of the target, site Y | 221 s | 276 MB |

**Equivalence.** The DELTA-applied generation is byte-identical to the FULL one except for provenance. All 3,786 generation files were compared and 0 differ. The vault and the C16 decision index are identical. `generation.json` differs only in `delta` and `sums_sha256`, by design.

**Refusals.** All five were refused on a site holding the base as ACTIVE, with the site tree and state unchanged after each:

| Case | Code |
| --- | --- |
| Base media absent | `C16_DELTA_BASE_NOT_RETAINED` |
| Wrong base (the FULL target offered as base) | `C16_DELTA_BASE_MISMATCH` |
| Forged `base_manifest_sha256`, re-signed | `C16_DELTA_BASE_MISMATCH` |
| Tampered original | `CHECKSUM_MISMATCH` |
| Forged full-state digest, re-signed | `KR_RESULT_DIGEST` |

The per-row labels in this file read "REAL-SAMPLE", as recorded: they came from a hard-coded constant, since fixed (MKR1-EVL-01). The record's level is FULL-CORPUS.

**Finding: DELTA trades transport for site time.** Applying the DELTA took about 2.4× the FULL import time (529 s against 221 s), because the site reconstructs and fully re-verifies the target state. That trade is right for constrained transport; DELTA should not be described as faster to install. Any optimisation must keep the full re-verification.

## 7. Switch, backup, restore, rollback and retention at full scale (`OPS_JOURNEY.json`)

**Setup.** The opt-in journey `S3cRestoreJourneyTests.Mkr1ScaleOperations` was driven by `c16_s3_acceptance.py mkr1-ops` (local helper `c16_mkr1_ops.ps1`).
- It ran on isolated installs from the dev pair: devbase (FULL) → devdelta (DELTA, 4,302 served).
- Disposable `c16s3c_mk*` databases and roles were used, all dropped afterwards.
- Development keys and test data only.

**Result: run 4, on the final code `293a166e` (CI 26/26): 376/376 checks.** Run 3, on the first keep-alive version (`aa17f9c9`), also passed 376/376 and is kept as `OPS_JOURNEY_run3_aa17f9c9.json`.

| Step | Run 4 | Run 3 |
| --- | ---: | ---: |
| Streaming import of B / stage B | 205 s / 109 s | 205 s / 109 s |
| D applied from its DELTA (stage-only) / stage D | 389 s / 88 s | 381 s / 88 s |
| Web start (activation mode) | 33.2 s | 38.8 s |
| **Live switch B→D with concurrent readers** | **68.7 s** | 52.1 s |
| Admission stopped (journal BEGIN → OPEN) | **5.2 s** | 4.3 s |
| Mixed responses during the switch | **0** | 0 |
| Peak web working set during the switch | **2.10 GB** (from ≈ 1.0 GB serving B) | 2.44 GB |
| Withdrawal (D-only judgment by id; B statute by copy hash), signed channel | 1.8 s; full surface matrix enforced | same |
| Encrypted backup / verify-backup | 35.0 s / 5.9 s; media 1.59 GB | 34.2 s / 5.9 s |
| Restore into a fresh database and site, end to end | 761 s | 708 s |
| — of which the restore command | 88 s | 86 s |
| — re-import and staging of B and D from release media | ≈ 640 s | 623 s |
| — recover | 5.8 s | 5.7 s |
| Rollback D→B (live) | 45.2 s | 48.1 s |
| Re-activation B→D (live) | 36.0 s | 36.0 s |
| Retention (`prune --keep-previous 2`) | keeps active D and previous B | same |

**What run 4 checked:**
- The restored journal and exclusion store are byte-equal to the originals.
- User rows equal the backup. The user's Studio document and note, the local Admin upload and the site config file are all present.
- Both withdrawn copies are marked not servable on the restored site.
- The restored library equals D minus the 2 withdrawn documents.
- After rollback to B, both withdrawn copies are still withheld on every route checked, both in process and after a fresh web start. Rollback does not resurrect excluded material.
- Re-activation of D re-passes the surface matrix.

**Defect found by this journey: MKR1-ACT-01 (P1).**
- The first full-scale switch fenced its own writer: the lease went stale during PREPARE. It failed safe, with nothing journaled.
- Fixed by a scoped, authorised writer keep-alive, `90cf8dea`. The follow-up `293a166e` closed a gap between scopes found on the Windows runner.
- **Independent review is required.** See the corrective-action register.

**Interpretation.**
- The 503 counts are large, about 65–75k per switch, because closed-loop readers without think time re-send immediately.
- The journal bounds the period with admission stopped at about 4–5 s. For the rest of the switch the old generation served normally.
- Restore is dominated by re-importing and staging the retained generations from release media, so that media must be kept with the backup set.

## 8. What this report is not

It is not target-host evidence, production approval, legal approval, contract 2.1 acceptance, gate closure or merge permission. Every FG gate stays OPEN.
