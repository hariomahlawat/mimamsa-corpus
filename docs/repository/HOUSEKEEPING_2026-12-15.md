# Repository consolidation and housekeeping record (15 Dec 2026)

**Scope.** This record covers preparation only, and none of it is destructive. Nothing was merged into `main`. No
branch, tag, pull request or evidence was deleted, closed or rewritten. The RC-3 tags and frozen packages are
untouched. Repository visibility and Hugging Face were not changed. No corpus was rebuilt.

The only remote change is a new branch, **`release/r1-integration`**.

Every proposed destructive step is listed in §9 for separate approval.

Inventory files, generated from `git for-each-ref` and `gh pr list` on 15 Dec 2026:
- [`inventory/branches.csv`](inventory/branches.csv), one row per remote branch with its classification;
- [`inventory/pull_requests.csv`](inventory/pull_requests.csv), all 93 pull requests.

## 1. Inventory

| Item | Count |
| --- | --- |
| Remote branches | 175 (`claude/` 155, `corpus/` 6, `codex/` 4, `review/` 3, `docs/` 2, `legal-knowledge/` 2, `assurance/` 1, `raw-data`, `main`) |
| Pull requests | 93 in total: 47 merged (into staging or stacked bases, **none into `main`**), 12 closed, **34 open** (31 of them drafts) |
| Tags | 5: `r1-rc1-app`, `r1-rc1-corpus`, `r1-rc3-app`, `r1-rc3-corpus`, `wp2-successor-tool-0fe8f519` |
| `main` | `21de3531`, 22 Nov 2026. It is behind every development line, and only one of its commits is not in RC-3 (§5) |
| Branches pointing at the same commit | 2 pairs: `claude/c16-s3-review` = `claude/c16-stage4`, and `claude/v3-r2-gate4` = `claude/v3-stage1-mkr2e` |

**Significant milestones** (from branch and tag dates):

| Period | Milestone | Where |
| --- | --- | --- |
| 21–22 Nov | Foundation: crawler, pipeline, schemas, first corpus. Crawler security fix (compromised `aftjabalpur.in` blocked) | `main` 21de3531; PR #7 |
| 23–24 Nov | Evidence verification C8; integration candidate C11; legal-knowledge staging | `legal-knowledge/v2.5-staging` (draft PR #1) |
| 25 Nov | C13 application proof of concept; intelligence-architecture review | `codex/c13-n01-poc`, `review/intelligence-architecture-pr53-*` |
| 26–29 Nov | C14 corpus reconciliation and cloud work package; C16 local corpus reconciliation | PRs #58–#65, #76 |
| 27 Nov – 6 Dec | C16 Tranche B: interfaces, importer, build, activation, Stage 3 (S3-A…E), Stage 4, MKR-1 | PRs #82–#101 (stacked) |
| 7–14 Dec | V3: successor tooling (tag `wp2-…`), R2 acquisitions, Stage 1 signing build, independent assurance, legal reasoning | `claude/v3-*`, `codex/v3-independent-assurance` |
| 15 Dec | Release 1: RC-1 (frozen baseline), RC-2, **RC-3 (frozen)**; Fable product evaluation | tags `r1-rc1-*`, `r1-rc3-*`; `claude/r1-ai-research`, `claude/r1-corpus-sc1` |

## 2. Branch classification

| Class | Count | Meaning and treatment |
| --- | --- | --- |
| default branch | 1 | `main`; kept |
| release candidate | 2 | `claude/r1-ai-research` (application, RC-3) and `claude/r1-corpus-sc1` (corpus spec, RC-3); kept until R1 is released |
| active | 2 | `claude/v3-successor` (producer records; also a test and CI change not in RC-3) and `claude/v3-fable-corpus-qualification` (Fable records, merged into the integration branch); kept |
| proposal pending | 2 | `claude/v3-successor-inputs-digest-proposal` and `claude/v3-r2-b7-lifecycle-harness`: unaccepted code proposals, decision in R1.1 |
| data branch | 1 | `raw-data`; see §8 |
| merged | 41 | head of a merged pull request; the content is in the integration branch |
| superseded (contained) | 101 | every commit is in `release/r1-integration`; no unique content |
| superseded / superseded (partly) | 2 + 4 | the change was carried forward in another form; see §3 |
| historical evidence | 19 | unique records or cycle work not in the integration branch; **preserve** |

In total, 146 of the 175 branches are fully contained in `release/r1-integration`.

## 3. Open pull requests

| PRs | Finding | Proposal |
| --- | --- | --- |
| #1 (`legal-knowledge/v2.5-staging` → `main`) | Head contained in the integration branch | Close as superseded by the R1 integration pull request, after that pull request merges |
| #82–#84, #86–#101 (C16 Tranche B / Stage 3–4 stack, 18 PRs) | Heads contained in the integration branch (through MKR-1, V3 and R1) | Close as superseded after the R1 merge. **#101 is listed as not merged in the R1 handover; closing it, not merging it, keeps that true** |
| #7 crawler security | Same change re-applied in the RC line (`ac40b4be`): host blocked, subdomain matching, guard test present | Close as superseded |
| #8, #9, #17, #23 (ACQ-01/02/03 and DESW stack) | Configuration carried forward through V3 R2-ACQ. **The crawler safeguards were NOT carried.** `require_https` (refuse non-HTTPS for marked sources) and `integrity_problem()` (fetch-time check of `expected_sha256`/`md5`/`bytes`/`served_sha256` before a file is stored) exist only on these branches. They are absent from `crawler/` on the integration branch, where `git grep` finds no `require_https` or `integrity_problem`. Their tests and documents (`ACQUISITION_RUNBOOK.md`, `ACQUISITION_MATRIX.md`, `tests/test_acquisition_config*.py`) were not carried either. R1 itself is not affected: the knowledge build fetches from Hugging Face with pinned SHA-256 (`app/kbuild/mimamsa_kbuild/hf_fetch.py`) | **Do not close as superseded.** Port the two safeguards and their tests into the crawler in R1.1 (item **HK-1**, §8). Then close, and keep archive tags |
| #85 (B01 importer) | Superseded by the C16 S3 importer (contained); the branch ends with a revert | Close as superseded |
| #58, #59, #62, #63, #65, #76 (C14 corpus reconciliation, adoption gate, cloud WP1, collection discovery; C16 local reconciliation) | 2 to 129 unique commits each, mostly `legal_knowledge/audit_work` records. #59 adds pipeline modules (`assessment_register.py`, `candidate_release_guard.py`, `candidate_workflow.py`, `instrument_scope.py`) that were not adopted. #62/#63 add a cloud workflow that was not adopted | Close without merging as historical; keep the branches through archive tags. **Owner/Codex to confirm** that none of the unadopted C14 code is needed for R1.1 |
| #64 (C14 walkthrough audit), #81 (C16 Tranche B plan) | Audit records and a plan that were not merged | Close as historical; keep archive tags |

The two closed pull requests whose heads are not contained (#36 C8 evidence, #45 C11 integration candidate) are
historical evidence. Keep their branches.

## 4. The integration branch `release/r1-integration`

| Commit | Content |
| --- | --- |
| `13767a33` (base) | `r1-rc3-app`, exactly |
| `5ef1237e` | merge of `r1-rc3-corpus` (`31f96492`). The application and corpus lines had diverged at `20c9654e` (25 and 15 commits) and touch **disjoint files**, so the merge has no conflicts |
| `9c111954` | merge of the documentation-only commits made on `claude/r1-ai-research` after the freeze (handover, registers) |
| `c9b79161` | reconciliation with `main` (§5) |
| `ea24e6ff`, `feb3589f`, `ef3fb11b` | assurance records from `claude/v3-streamA-exec`, `claude/v3-fable-corpus-qualification` (which also brings in `claude/mimamsa-v3-legal-reasoning-395718`) and `codex/v3-independent-assurance`. All of them are `legal_knowledge/audit_work` only; trial merges were clean |
| then | this housekeeping record, the README, the release index and the workflow (documentation only) |

**Deliberately not included**, because each changes executable code or tests compared with RC-3, or is an unaccepted
proposal:
- `claude/v3-successor`: `.gitattributes`, two workflow lines, and one test file `V3aActivationLifecycleTests.cs`;
- `claude/v3-r2-b7-lifecycle-harness`;
- `claude/v3-successor-inputs-digest-proposal`.

These are R1.1 candidates.

## 5. Reconciliation with `main`

`main` (`21de3531`) has a single commit that is not in RC-3. It holds documentation and state only:
- a `PROGRESS.md` entry;
- a newer `reports/ocr_review.md`;
- a new `state/wider_terms_hits.json`.

The one conflict was in `PROGRESS.md`. Both sides are kept, in date order, and **no line was removed from either
side** (checked with `git diff`). `reports/ocr_review.md` takes `main`'s version, since RC-3 never changed it.

No executable or build input changed. `main` is now an ancestor of the integration branch, so a later pull request
from it to `main` fast-forwards in content, with no conflicts.

## 6. Identity reproduction

| Identity | Check | Result |
| --- | --- | --- |
| Application source | git tree of `app/b1` on the integration branch vs `r1-rc3-app` | **identical** (`daffd7e0…`) |
| Corpus build tooling | git tree of `app/kbuild` vs `r1-rc3-corpus` | **identical** (`465cb3e6…`) |
| Whole tree vs `r1-rc3-app` | `git diff --name-only` | differs only in `app/kbuild` (the corpus line, as intended), `docs/ops/r1`, `legal_knowledge/audit_work`, `PROGRESS.md`, `reports/ocr_review.md`, `state/wider_terms_hits.json` and the new documentation. **None of these is a build input of the package** (`r1_package.py` reads `app/b1` only) |
| Corpus generation | Not rebuilt (housekeeping must not rebuild). The spec and tooling trees are identical to `r1-rc3-corpus`, which produced `R16-mkr2g-0be2b74d-20261215-21b41146` | identity by input; no rebuild |
| Offline package | Rebuilt from the integration branch into a scratch folder and compared file by file with `pkg-13767a33/SHA256SUMS` (339 files) | see below |

The package comparison was run three times.

1. **Plain checkout with this machine's `core.autocrlf=true`.** 41 of 339 files differ. Cause: git wrote CRLF line
   endings for the web assets, while the RC-3 build tree had LF in 125 files and CRLF in 668. The content of every
   file is identical once carriage returns are removed (checked byte for byte).
2. **Checkout with `core.autocrlf=false`.** 37 files differ, for the same reason in reverse.
3. **Checkout with the RC-3 build tree's exact line endings.** For all 793 files under `app/b1` and `docs/ops/r1`,
   the content was confirmed identical apart from carriage returns before the bytes were taken. Result: **325 of 339
   files are byte-identical.** All web assets, the model, the installer, the configuration and the vendored PDF.js
   match. The 14 that differ are:
   - the compiled assemblies `Mimamsa.Core`, `Mimamsa.Web`, `Mimamsa.Hybrid` and `Mimamsa.Activation` (`.dll`,
     `.exe`, `.pdb`). Each embeds the absolute build path of its PDB (`C:\…\r1-ai\…` against
     `C:\…\r1-integration\…`), and the deterministic module ID derives from it. File sizes are equal;
   - `Mimamsa.Web.staticwebassets.endpoints.json`, which holds the build-time `Last-Modified` headers;
   - `PACKAGE_MANIFEST.json`, which records the commit, the build time and `dirty_files`.

**Conclusion:**
- The integration branch reproduces the RC-3 application inputs exactly.
- The remaining differences come from the build environment: the build path, the time, and line endings in the
  checkout. None comes from the source.
- The frozen package `pkg-13767a33` stays the release artefact of record.
- A package rebuilt from any other path will not match its hashes for those 14 files. Two R1.1 actions would make
  rebuilds byte-reproducible:
  - add a `.gitattributes` line-ending policy;
  - add `-p:PathMap`/`ContinuousIntegrationBuild` to the .NET build.

  Both are listed in [DEVELOPMENT_WORKFLOW.md §6](DEVELOPMENT_WORKFLOW.md).
- The scratch package was not kept as an artefact.

## 7. Documentation prepared

- **`README.md`** was rewritten:
  - purpose and status;
  - repository layout;
  - where the data lives, now stating correctly that the repository and `raw-data` are public;
  - build, test and package commands;
  - boundaries.
- **`docs/releases/README.md`:** a release index covering RC-1, RC-2 and RC-3 identities, the R1 documents and the
  outstanding qualifications.
- **`docs/repository/DEVELOPMENT_WORKFLOW.md`:** the proposed workflow covering `main`, `release/*`, topic branches,
  tags, the path from change to release, safeguards, repository settings and line endings.
- **This record**, and the inventory CSVs.

## 8. Tracked artefacts, temporary files, duplicates and disclosure risks

This section comes from a read-only review of the 5,184 tracked files (about 487 MB). The key points were
spot-checked. No file was changed.

**Build artefacts and junk:**
- No compiled outputs are tracked: no `bin/`, `obj/`, `*.dll`, `*.exe`, `*.pdb`, `__pycache__`, `*.pyc` or
  `node_modules`.
- No PDFs, archives or databases are tracked.
- No temporary or editor files are tracked.
- The 15 tracked `.log` files are evidence logs, one of them hash-pinned. The one probable accident is the 0-byte
  `docs/architecture/poc/data/p7/cyclonedx-py.log`.

**Size:**
- The weight is research output under `legal_knowledge/audit_work/`: 180 `.jsonl` files (177 MB) and 706 `.csv`
  files (132 MB).
- The largest single file is `C11-JUDICIAL-QUALITY/extraction/outputs/PROPOSITIONS_V2.jsonl` (49 MB).
- 101 groups of byte-identical files exist. Most are deliberate frozen snapshots, for example the C10 inventory
  snapshot, the V3 successor registers and coding guides copied for each coder.
- **Proposal:** move bulky outputs to the Hugging Face dataset in a future cycle, but only after confirming that no
  manifest pins their repository path. This is listed as D9 and is never applied to evidence without approval.

**Possibly obsolete scripts:**
- `scripts/archive_sc_judgments_v29.py` has no references.
- About 22 versioned `scripts/*_v29`–`_v36.py` files are referenced only by
  `.github/workflows/sync-legal-knowledge-hf.yml`, so they are still live through that workflow.
- `scripts/ocr_judgments.sh`, `recheck_removed.py` and `collect_judgments.py` are referenced only from
  `PROGRESS.md`.
- **Proposal:** confirm with the owner, then retire under D9. No `tools/legal_audit/*` file is obsolete.

**Points to investigate (data quality, not housekeeping):**
- Two different Delhi High Court writ petitions have identical OCR text in `C13-A1-OCR/ocr_text/` (W.P.(C)
  16646/2024 and 3004/2025).
- Two `app/b1/evidence/c14_safety` screenshots are identical, which may be a wrong capture.
- Both are added to R1.1 as **HK-3**.

**Disclosure risks.** The repository is public, which the owner accepted on 11 Dec 2026:

| # | Finding | Risk | Proposal |
| --- | --- | --- | --- |
| P1 | **Evaluation ground truth and holdout sets are tracked:** C11 `holdout/ground_truth_{A,B}.csv`, C12 `holdout_v3/GROUND_TRUTH_V3.csv`, C13 `coding/truth/H-*-C13.csv`, OCR `ground_truth/GT01–GT06`, contract `golden.json` fixtures (68 paths match holdout or ground truth). The protected R1 holdout and the 50-question golden set are **not** tracked | Any of these sets still used as a *blind* holdout is no longer blind | **Owner/Codex:** confirm the sets are retired as blind holdouts and record that; future holdouts stay outside git. Removing them from history would be destructive and is not proposed |
| P2 | Manual of Military Law–derived paraphrase remains in git history (`V3-FABLE/M_manual/DISCLOSURE_FINDINGS.md` §6, already open for the owner). The current files are consistent with the remediation | Copyright and source-control risk in history | Owner decision; a history rewrite is destructive and owner-reserved |
| P3 | The owner's personal Gmail is the crawler `contact_email` (`config/sources.yaml`, and two snapshot copies). An advocate's contact details appear inside a public judgment's text in a C10 batch file | Personal data in a public repository | Owner: consider a project alias for the crawler contact (editing current files is non-destructive). The judgment text is public-source content; leave it |
| P4 | Absolute local paths: `E:\Mimamsa-Data` (258 lines, 131 files) and `E:\Dot Net Web Development` (85 lines, 9 files); `E:\Mimamsa-Protected-Eval` is *named* in 4 files. No user-profile path (these are already redacted to `<user>`) and no scratch paths | Reveals machine layout and secret file names (`secrets\pg_*.pw`, by name only) | Use variables in new scripts and records; leave hash-pinned evidence unchanged |
| P5 | Credentials: **none live**. Only throwaway CI, PoC and test passwords appear (`app-ci.yml`, `app-windows-poc.yml`, PoC install scripts, test literals). No `.env`, key or credential files. The `.der`/`.pem` files are public certificates | Low | None, beyond the `.gitignore` hardening (HK-2) |
| P6 | The `raw-data` branch holds raw source files in a public repository. Its README text called it private | These are official public documents, but the branch is public, not private as described | D7: owner decision |

**Line endings and ignore rules (HK-2, R1.1):**
- There is no repository-wide line-ending rule. The index is mixed: 217 CRLF files and 6 mixed files, in addition
  to the 4,737 LF files.
- The root `.gitignore` lacks `bin/`, `obj/`, `.env*`, `*.pw` and `secrets/`. Coverage comes from sub-directory
  ignore files today.
- **Proposal for R1.1:**
  - add `* text=auto eol=lf` with binary declarations, keeping the existing `-text` pins;
  - add the ignore rules;
  - add `PathMap` and `ContinuousIntegrationBuild` to the .NET build;
  - **do not renormalise** the frozen or pinned files.

**New R1.1 items from housekeeping:**
- **HK-1:** port the crawler `require_https` and fetch-time pinned-integrity checks, with their tests, from PRs
  #8/#17/#23.
- **HK-2:** line-ending policy, reproducible .NET build, `.gitignore` hardening.
- **HK-3:** the duplicate OCR text and the duplicate screenshot.
- **HK-4:** holdout retirement record (P1).

## 9. Proposed destructive or outward actions (each needs approval; none done)

| # | Action | Precondition | Preserves |
| --- | --- | --- | --- |
| D1 | Merge `release/r1-integration` into `main` by pull request (merge commit, no squash) | Codex acceptance of RC-3 **and** owner authorisation | All frozen commits stay reachable from `main` |
| D2 | Close 19 superseded pull requests (#1, #82–#84, #86–#101) with a comment pointing to the R1 merge | After D1 | Branches remain until D5 |
| D3 | Close #7 and #85 as superseded now; close #8, #9, #17, #23 only after HK-1 has ported their crawler safeguards | HK-1 merged for the ACQ stack | Archive tags first (D4) |
| D4 | Create annotated `archive/<branch>` tags for the 19 historical-evidence branches, the 6 superseded or partly superseded branches, and the 2 proposal branches | none (creating tags is additive, but it is an outward change, so it is listed) | Each tip stays reachable forever |
| D5 | Delete the remote branches that are fully contained in `main` after D1 (the 142 merged or superseded-contained branches) | After D1. Every tip is verified to be an ancestor of `main` by script just before deletion | Contained in `main`; also archive-tag any branch still named in a record |
| D6 | Close #58, #59, #62, #63, #64, #65, #76, #81 without merging, as historical | After D4, and once owner/Codex confirm that the unadopted C14 code is not needed | Archive tags |
| D7 | Decide the future of `raw-data`: keep it, make it private by moving it to a private repository, or retire it (see §8) | Owner decision. Changing visibility or deleting is owner-reserved | The Hugging Face dataset holds the central copy |
| D8 | Apply the repository settings in DEVELOPMENT_WORKFLOW §5 (branch and tag protection) | Owner | n/a |
| D9 | Remove obsolete tracked files listed in §8 (if any) | Owner; never evidence or originals | Git history |

**Branches kept indefinitely:**
- `main`;
- `raw-data` (pending D7);
- the release lines until R1 is released;
- every historical-evidence branch until its archive tag exists. Their content is never deleted, only the branch
  ref, and only after D4.

## 10. Final consolidation state (after RC-3 technical acceptance)

RC-3 technical acceptance is concluded: Codex gave ACCEPT WITH CONDITIONS at `d484e3f4`, and condition 1 is satisfied
apart from signing at `ccbe356c`. See `docs/ops/r1/R1_RC3_ACCEPTANCE_RECORD.md`.

`release/r1-integration` now also contains:
- the final Codex acceptance and media-closure records (`codex/v3-independent-assurance` at `ccbe356c`);
- the producer records, the media tool and the companions (`claude/r1-ai-research` at `fef3a3c6`).

Every development line named in §4 is contained in it.

### 10.1 Subtree equivalence with the frozen tags (git tree objects)

| Path | Integration branch | `r1-rc3-app` | `r1-rc3-corpus` | Result |
| --- | --- | --- | --- | --- |
| `app/b1` (application) | `daffd7e08a77` | `daffd7e08a77` | `84c28ff6d5a7` | **identical to the application tag** |
| `app/kbuild` (corpus build) | `465cb3e6640f` | `3765e9b31334` | `465cb3e6640f` | **identical to the corpus tag** |
| `app/contract`, `app/importer`, `app/installer`, `app/design`, `app/poc`, `crawler`, `pipeline`, `schema`, `config`, `scripts`, `requirements.txt`, `.github` | identical | identical | identical | identical to both tags |
| `tools` | `e743919b…` | `dd31af5a…` | `dd31af5a…` | Only **additions** under `tools/release/`: the media inventory tool, its adverse tests, and the pinned upstream licence texts. These are reviewed and closed by Codex (`5bbbb973` → `ccbe356c`). No existing file changed. Not a package input |

Everything else that differs from the tags is documentation or records:
- `docs/ops/r1`, `docs/releases`, `docs/repository`, `README.md`, `PROGRESS.md`;
- 367 added `legal_knowledge/audit_work` records, plus the append-only `V3-STREAM-A/CLOSURE_REGISTER.md` (136 lines
  added, none removed);
- `main`'s `reports/ocr_review.md` and `state/wider_terms_hits.json`.

**There is no executable or build-input difference** from the frozen tags in the application or the corpus build. No
rebuild was run for this check.

### 10.2 Disclosure review of the consolidated tree

- **The full tracked tree** was reviewed in §8. Its open owner decisions are unchanged:
  - P1: ground-truth and holdout sets that are tracked;
  - P2: manual-derived text in history;
  - P3: the personal contact address;
  - P4: absolute local paths;
  - P6: the public `raw-data` branch.
- **The 25 files added or changed since that review** were scanned for credentials, passwords, user-profile and local
  scratch paths, protected-evaluation references, e-mail addresses and security markings:
  - credentials, passwords, user-profile paths, scratch or data paths: **none**;
  - "restricted": refers to the *restricted operating profile*;
  - "SECRET" and 381 e-mail addresses: appear only inside verbatim upstream licence and notice texts in
    `THIRD_PARTY_NOTICES.md`. Licences require these attributions to be kept;
  - "holdout": appears once, in the handover statement that protected holdouts were **not** accessed.
- **No new disclosure risk.** The repository is public, which the owner accepted.

### 10.3 Final pull-request and branch-retirement plan

Per-branch actions are in [`inventory/retirement_plan.csv`](inventory/retirement_plan.csv), recomputed against the
integration head at consolidation. Remote branches total 176, including `release/r1-integration`:

| Proposed action | Branches |
| --- | --- |
| KEEP: `main`, `raw-data` (pending D7), `release/r1-integration`, `claude/r1-ai-research`, `claude/r1-corpus-sc1` | 5 |
| KEEP for R1.1 review: `claude/v3-successor`, `claude/v3-fable-corpus-qualification`, `claude/v3-successor-inputs-digest-proposal`, `claude/v3-r2-b7-lifecycle-harness` | 4 |
| Fully contained in the integration branch: create an `archive/<branch>` tag, delete the branch **only after** the merge to `main` and owner approval | 142 |
| Unique commits (historical evidence, or partly superseded): create an `archive/<branch>` tag and **keep the branch** until the owner decides | 25 |

**Pull requests:** 34 are open.

| PRs | Proposed action |
| --- | --- |
| **20** with heads contained in the integration branch: #1, #82–#84, #86–#101 | Close as superseded by the consolidation PR, **after** it merges. #101 then stays unmerged, as the handover states |
| #7 and #85 | Close as superseded |
| #8, #9, #17, #23 | Close only after R1.1 item **HK-1** ports their crawler safeguards (`require_https`, fetch-time pinned integrity) |
| #58, #59, #62, #63, #64, #65, #76, #81 | Close without merging, as historical, after their archive tags exist and the owner or Codex confirm that the unadopted C14 code is not needed |

**Execution order (each step owner-authorised; none done):**
1. Owner authorises the consolidation PR. Merge it with a merge commit, **not squash**, so `r1-rc3-app` and
   `r1-rc3-corpus` stay reachable from `main`.
2. Create the `archive/*` tags (D4).
3. Close the superseded pull requests (D2, D3, D6).
4. Delete the contained branches (D5). A script re-checks that each tip is an ancestor of `main` immediately before
   deleting it.
5. Decide `raw-data` (D7).
6. Apply branch and tag protection (D8).

**Not affected:** the RC-3 tags, the frozen package and its companions, the Hugging Face dataset, repository
visibility.

### 10.4 Preserved

- `docs/ops/r1/R1_1_IMPROVEMENT_REGISTER.md`, including HK-1 to HK-4, is unchanged and carried on the integration
  branch.
- R1.1 starts from `main` after consolidation, on `release/r1.1`, per DEVELOPMENT_WORKFLOW.md.
