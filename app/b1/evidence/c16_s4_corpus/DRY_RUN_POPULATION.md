# Dry-run population for the first full candidate release (S4-03 step 1)

**DRY RUN, for owner review before revision pinning. Not a build, not acceptance, not a pinned revision.**

## 0. Owner pin (2026-12-05)

| | |
| --- | --- |
| Revision | `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (`hariomahlawat/mimamsa-corpus`) |
| Status | `pinned_by_owner`, decided by the owner on 2026-12-05 ("Pin f8a46dfa"); OD-S4-02 |
| Scope | the first full candidate release (MKR-1), built from independently eligible canonical documents at this revision (4,314 of 4,345 here) |
| Build inputs | spec `app/kbuild/specs/real-full-f8a46dfa.spec.json`; fetch plan `app/kbuild/specs/real-full-f8a46dfa.fetch.json` (sha256 `d4b30c9cdecaf0714386e089f8c8e236deec7bac6735f4562b7ad629ed276a10`, the spec's `mimamsa_kbuild.fetch_plan` `config_sha256`); pin record `app/kbuild/specs/real-full-f8a46dfa.pin.json` |
| **Not authorised** | The pin is **not** authorisation to start the build. The build waits for a scheduled, bounded build window (OD-S4-01) **and** for the disk blocker to be resolved: about 24–26 GB is needed with the reproducibility rebuild (§4), and E: had about 8 GB free (earlier 2026-12-05 figure). **Superseded:** 35.1 GiB (37.7 GB) measured free on E: later on 2026-12-05 (owner figure about 36.4 GB); the build is authorised subject to green Stage 4 integration CI, a measured disk preflight, a recorded build window and suspended competing processing (STAGE4_EXECUTION_PLAN §4.2). No HF writes. |
| **Resolved 2026-12-05** | (1) the 18 additions-only documents (`UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER`) are **excluded** from MKR-1 (not in the fetch plan). (2) Deterministic page-marker reconstruction from existing verified text is **permitted** (OD-S4-03 (b)); no fresh OCR. Population unchanged at 4,314: the 9 `NO_USABLE_TEXT` items have no text to reconstruct from. |

This is not production approval, full-corpus acceptance, contract acceptance or merge permission.

| | |
| --- | --- |
| Dataset | `hariomahlawat/mimamsa-corpus` (private, read-only) |
| Revision counted | `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (resolved from `refs/heads/main`) |
| Revision status | **`pinned_by_owner`**: pinned by the owner on 2026-12-05 ("Pin f8a46dfa", OD-S4-02); see §0. The counts below were computed before the pin |
| Computed | 2026-12-05T09:26:15Z |
| Network | metadata only (manifests, additions, data/meta, OCR-overlay meta, v7 records.jsonl); 0 files downloaded (0.0 MB), 4,389 reused from the verified cache, 1 restricted path(s) skipped before download, HF writes 0. Reused files were fetched earlier through the same `PinnedRepo` path at the same commit (metadata only); a cold run downloads them |
| Tool | `python -m mimamsa_kbuild real-corpus --dry-run` (`app/kbuild/mimamsa_kbuild/population.py`) |

Aggregates only. No document text and no restricted identity appear here; the JSON beside this file lists eligible and not-served doc_ids (public documents) so a fetch plan can be generated once the owner fixes the revision.

## 1. Totals

| Population | Documents | Pages | Originals | Text | Metadata |
| --- | --- | --- | --- | --- | --- |
| All canonical documents (base manifest + additions) | 4,345 | 85,518 | 1,966.6 MB | 159.9 MB | 19.8 MB |
| **Independently eligible** | **4,314** | **85,314** | **1,957.5 MB** | **159.6 MB** | 19.7 MB |
| Not served: `EXCLUDED_RESTRICTED` | 1 | 0 | 0.0 MB | 0.0 MB | 0.0 MB |
| Not served: `UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER` | 18 | 184 | 5.5 MB | 0.3 MB | 0.1 MB |
| Not served: `HELD_PRINTED_ACCESS_MARKING` | 3 | 20 | 2.9 MB | 0.0 MB | 0.0 MB |
| Not served: `NO_USABLE_TEXT` | 9 | 0 | 0.6 MB | 0.0 MB | 0.0 MB |

Base manifest rows 4,327; additions 18 (18 not in the base manifest); listed in the pinned tree: 4,345 metadata, 4,324 text and 4,057 raw files. Restricted items contribute only to the document count.

## 2. Excluded or held, by reason

| Reason (precedence order) | Documents | Rule |
| --- | --- | --- |
| `EXCLUDED_RESTRICTED` | 1 | restricted-material register (counted only; never downloaded or named) |
| `UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER` | 18 (12 of them have a C13 OCR overlay in the additions) | listed only in data/manifest_additions/; the pinned adapter (real_corpus) reads data/manifest.csv only |
| `NOT_ELIGIBLE_META_MANIFEST_DISAGREE` | 0 | metadata missing, or its sha256/raw path disagrees with the manifests (convert_canonical) |
| `HELD_PRINTED_ACCESS_MARKING` | 3 | printed access marking: STAGED, eligibility not decided (build_sample.document_record) |
| `NOT_ELIGIBLE_MIME` | 0 | not application/pdf (convert_canonical MIME_NOT_IN_SCOPE) |
| `HELD_V7_CANDIDATE_SG1` | 0 | the copy's sha256 is a Cycle 15 v7 candidate original: STAGED, never relabelled (SG-1, I-5) |
| `UNRESOLVED_ORIGINAL_ABSENT` | 0 | the raw original is absent from the pinned tree or its size differs from raw_manifest |
| `NO_USABLE_TEXT` | 9 | no text derivative in the pinned tree |
| `NEEDS_OCR_NOT_SERVED` | 0 | metadata says the text needs OCR (needs_ocr, no text method or no page with text): carried, not served (S4-03, OD-S4-03) |
| `UNRESOLVED_PAGE_COUNT` | 0 | no physical page count in the metadata |

Checks that need the original or text bytes run in S2 of the real build and are not predicted here: PDF opens (PDF_UNOPENABLE); text in [[page N]] format with pages inside the PDF (TEXT_NOT_PAGE_FORMAT_OR_PAGES_OUTSIDE_PDF); original sha256 re-verified on download. the 290 and 350 real samples converted with 0 drops on these checks (S3-A §1-§2).

## 3. Eligible population

**By source**

| | Documents |
| --- | --- |
| hc | 3,879 |
| indiacode | 63 |
| official_copies | 4 |
| sci | 368 |

**By document type**

| | Documents |
| --- | --- |
| act | 27 |
| judgment | 4,247 |
| notification | 16 |
| order | 1 |
| other | 3 |
| regulations | 5 |
| rules | 15 |

**By year band (issue date)**

| | Documents |
| --- | --- |
| 1950-1989 | 73 |
| 1990-1999 | 45 |
| 2000-2009 | 299 |
| 2010-2019 | 1,104 |
| 2020-2029 | 2,779 |
| unknown | 14 |

**By court**

| | Documents |
| --- | --- |
| Allahabad High Court | 309 |
| High Court of Delhi | 1,947 |
| High Court of Jammu and Kashmir | 410 |
| High Court of Punjab and Haryana | 1,213 |
| Supreme Court of India | 368 |
| not a court document | 67 |

Flags inside the eligible set (served, but noted): text quality `suspect` 77; at least one page without text 100.

Eligible doc_id list digest (sha256 of the sorted ids, one per line): `73629b73f366125ad9f44dacaead9d08d34643c5c5cfebe98b7592c3b5a98982`.

## 4. Estimated build time and disk

**ESTIMATE by linear extrapolation of S3-A measurements; not a measurement and not a FULL-CORPUS figure.**

| | Under the 2-of-12-CPU cap | Under a half-CPU window (6 of 12) |
| --- | --- | --- |
| Fetch (2,136.9 MB) | 0 h 49 min | 0 h 49 min |
| Build S2-S9 | 1 h 24 min to 4 h 07 min | 0 h 28 min to 4 h 07 min |
| Total | 2 h 13 min to 4 h 57 min | 1 h 17 min to 4 h 57 min |

fetch is bounded by transfer (2 workers, 8 MiB/s cap, HF latency), not by CPU, so it does not shrink. The build part shrinks by at most 3x (6 vs 2 CPUs) and only where it is CPU-bound and parallel: the measured 290 build used 239.8 CPU-seconds of Python in 1,644.6 s wall, so much of its time was waiting (fetch, .NET helpers, throttling). The upper bound is therefore the cap figure.

| Disk | Estimate |
| --- | --- |
| HF fetch cache | 2,136.9 MB |
| One build tree | 11,130.1 MB to 11,950.1 MB |
| Cache plus two build trees (reproducibility rebuild) | 24,397.2 MB to 26,037.0 MB |
| Floors | the fetch plan keeps 10 GiB free on the cache volume; the build budget keeps a 5 GiB floor |
| Free on the cache volume at the dry run | 9,966.1 MB (shared host; other streams use the same volume) |

Basis (S3-A measured): real_290_fetch_bytes_per_second 719612, real_290_first_build_seconds_per_document_excluding_fetch 3.449, real_290_repro_build_seconds_per_document_excluding_fetch 1.175, synthetic_10000_seconds_per_document_excluding_fetch 0.177; build tree / originals ratios {'real_290': 6.1, 'real_350_delta': 5.69, 'synthetic_10000': 6.04}; measured under 2 of 12 logical CPUs (16.66% hard cap), 4 GiB memory stop, below-normal priority, shared host (S3-A header). The low build figure uses the warm-cache reproducibility rate, the high one the first cold build on a busy host; neither includes S9 site work growing faster than linearly, which S3-A did not measure.

## 5. Comparison with the samples and the v7 candidates

| Set | Documents | Present at this revision | Eligible at this revision | Same sha256 as the sample |
| --- | --- | --- | --- | --- |
| Real sample 290 (`3864faf3…`) | 290 | 290 | 290 | 290 |
| Real sample 350 (290 + 60) | 350 | 350 | 350 | n/a |
| **This population** | 4,345 | 4,345 | **4,314** | |

Decisions for the 290 at this revision: {'ELIGIBLE': 290}. For the 350: {'ELIGIBLE': 350}.

v7: 2,383 candidate originals (Cycle 15, `V7_REFERENCE`); 0 canonical copies share a v7 hash and are held under SG-1. The eligible population is 14.9× the 290 sample by documents and 7.5× by pages (290: 11,352 pages).

## 6. Codex material (deferred to the handover)

None of it is in the first-release population (0 documents). The handover is a separate later activity.

| Material | Size | Status |
| --- | --- | --- |
| Cycle 15 v7 candidate package `cycle15-v7` (`217020db…`, branch `cycle15-candidates`) | 2,383 records, 2,383 candidate originals, application_eligible true: 0 | V7_REFERENCE: held, served 0; any canonical copy with a v7 hash is HELD_V7_CANDIDATE_SG1 |
| HF `legal_knowledge/preservation/c14_*` (5 packages) | 4,774 files (2,387 PDF), 600.2 MB | legal_knowledge/preservation/c14_* (Codex Cycle 14 collections; the v7 candidates are built from them). Not in data/manifest.csv; not in the population |
| C16 local corpus (R6) | 1,822 identities, not on HF | the owner's local collection (R6 transfer package, local only); held-only accounting 1,822 / 0 served / 1,785 held / 37 rejected; enters after the handover through a re-projected strict exchange (OD-C16-B01-CLS-01) |

Also outside the population (not attributed to Codex): other preserved packages under `legal_knowledge/preservation/` (3 packages, 249 files, 69.9 MB).

## 7. What the owner is asked to do

Done: the owner pinned the revision on 2026-12-05 (§0). Original request: 1. Review these counts. 2. Fix (or replace) the revision `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` for the first full candidate release; this tool does not pin it. 3. Then the full fetch plan and spec are generated from `eligible_doc_ids` at that revision, the spec-level dry run is run, and the build is scheduled in the agreed window (OD-S4-01).

Open points for the owner: the additions-only documents (`UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER`) need either a small adapter extension to read `data/manifest_additions/` and the C13 OCR overlays (existing OCR text, no new OCR) or stay out of the first release; items `NEEDS_OCR_NOT_SERVED` stay out under OD-S4-03.
