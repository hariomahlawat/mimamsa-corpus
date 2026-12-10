# Stage 1 build plan: replacement signed development release (MKR-2 on the D-3 r2 generation)

Status: **prepared only.** No build stage beyond S0 and `--dry-run` was run, no corpus-scale run, no HF write, no push.
Owner direction: decision D of 2026-12-10 (staged window, `WINDOW_PLAN_STAGED_2026-12-10.md` on
`claude/v3-streamA-exec`). Stage 1 starts only when every window gate is met and recorded in `CLOSURE_REGISTER.md`.

Placeholders: `<REPO>` this worktree at the Stage 1 commit; `<DATA>` the data folder holding the venv (`<PY>` =
`<DATA>/venv/Scripts/python.exe`); `<BUILD>` the build folder on C:; `<SCRATCH>` a scratch folder on C:; `<STORE>` the
private MIML store (only ever passed to the repository's tools, never opened). Real paths are in a local, uncommitted
command file beside the worktree.

## 1. Inputs (pins)

| Item | Value |
|---|---|
| Git base | replacement r2 `32703e75`; Stage 1 commit = the tip of `claude/v3-stage1-mkr2d` (this file's commit) |
| Spec | **`app/kbuild/specs/mkr2e-0be2b74d.spec.json`**, spec sha256 (canonical) `83ea487f2e9023f87a55caf2305750ea98644fed56630f87b32b43dbcacc0b68` (was `9bf171e3…` before the R2 G4 plan update, section 1.4; supersedes `mkr2d-0be2b74d.spec.json`, `a3de62c7…`, which was never built; section 1.3) |
| Build id / release id | `B-20261210-mkr2e-0be2b74d` / **`R16-mkr2e-0be2b74d-20261210-21a0f1bb`** (was `…-e4f768c7`, section 1.4), release_sequence 4, FULL, DEVELOPMENT signing |
| Held copies | `app/kbuild/config/held_copies.json`, sha256 `fcf582af7ca52bccf49fe7001f6c4d45834843d6410a5bea2ba9441652b01573` (tool `mimamsa_kbuild.held_copies`; 23 entries; section 1.3) |
| Fetch plan | **`app/kbuild/specs/mkr2e-0be2b74d.fetch.json`**, sha256 `21a0f1bb2fd43c0913162dd59640ddab15226e4bb868387632037cc945ddb65d` (R2 G4: `mkr2d-0be2b74d.fetch.json` `e4f768c7…` plus `canonical.reconcile_inputs`, section 1.4) |
| Selection | unchanged: `mkr2-2a9eeef4.doc-ids.txt`, 5,471 documents; canonical pin `2a9eeef4` (owner pin 1.1, unchanged) |
| Producer generations (oldest first; the last ships) | `e4732b81` at `2a9eeef4`; `95dfc4c6` at `78d21136`; **`CG-20261209-streama-c14-ae63b116` at `0be2b74d4dfaa6157e8109f9310854e63c035770`, GENERATION.json `9fea65d72228baf17513c3edf5a345de16fdcd5ec4d9a6f8aea880a5931dc231`** |
| r2 transport | `…/CG-20261209-streama-c14-ae63b116/registers_receipts.tar` sha256 `114b4b08828687398a3bfeeeb86d1fb30c2bfec7ef565e2445b05f96bd0c9a48`, 10,141 receipts; list `HF_TRANSPORT_RECEIPTS.tsv` `01d9c39487c6beca0a62c8eeae8f492ed7ce9e1020f3ef2fd2f57da425d314d3`; manifest `D3/R2/HF_TRANSPORT_d3r2_2026-12-09.json` |
| HF main | `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`, never written |
| Restricted register / page-rederive config | `fc7ea07e…` / `b596db98…` (both unchanged from mkr2c and verified against the r2 files) |

### 1.1 How the plan and spec were made

The plan tool reproduces the mkr2c plan `a291a55b…` byte for byte from the mkr2c arguments (checked again here). The
new plan is the same command with a third `--receipts-transport` and the new name:

```
<PY> -I app/kbuild/specs/make_fetch_plan.py --name mkr2d-0be2b74d --doc-ids app/kbuild/specs/mkr2-2a9eeef4.doc-ids.txt \
  --revision 2a9eeef413b85f845af8b34748a2db59d4754906 --pin-record app/kbuild/specs/mkr2-2a9eeef4.pin.json \
  --manifest-sha256 data/manifest.csv 59e38ab2ba314f2297d8646a54f283e78c1394ca8c10226031ac789f153620da \
  --manifest-sha256 data/raw_manifest.csv 6a76e7a3b13b48b4b6963248983138aa62522389c6e70d6026ddad5a0eb3f270 \
  --manifest-addition data/manifest_additions/v3a_2026-12-07_manifest.csv 1f6a27993aa24c0bbe06f08a12ae3beeab29c8e4072e1aad5bf71a8ff17b21b6 \
  --manifest-addition data/manifest_additions/v3a_2026-12-07_raw_manifest.csv 98b8c1e61660c702dd97fa31a31b84dae86b2c7c6142b46b1dc0d3f747cd7140 \
  --receipts-transport legal_knowledge/audit_work/V3-STREAM-A/P2/HF_TRANSPORT_v3a_2026-12-07.json \
  --receipts-transport legal_knowledge/audit_work/V3-STREAM-A/WP2/HF_TRANSPORT_wp2_2026-12-07.json@78d211362c7b41e16929c8e9497c3d5a82b6eaf6 \
  --receipts-transport legal_knowledge/audit_work/V3-STREAM-A/D3/R2/HF_TRANSPORT_d3r2_2026-12-09.json@0be2b74d4dfaa6157e8109f9310854e63c035770 \
  --out app/kbuild/specs/mkr2d-0be2b74d.fetch.json
```

Plan diff against mkr2c: the `name`, plus one `producer_generation_transport` entry (the r2 archive above, at
`0be2b74d`). Spec diff against mkr2c (D-3 report section 9 applied for the r2 generation):

- `build_id`, `output_dir`: `B-20261210-mkr2e-0be2b74d`; `pinned_build_time` `2026-12-10T00:00:00Z`;
- `release.release_id` `R16-mkr2e-0be2b74d-20261210-e4f768c7`; `release_sequence` 3 → 4;
- `inputs.git` + `b0d624a70390b39983ce190f0d2471bbcc4cb234` (route B 1.2.1, the producer commit of `ae63b116`; an
  ancestor of r2);
- `inputs.hf` + `0be2b74d…` (stream-a-mkr2, batch `d3r2_2026-12-09`, parent `fc51640c`);
- `inputs.producer_generations` + third entry `ae63b116` at `0be2b74d` (the two earlier ones retained, unchanged);
- `inputs.tools[mimamsa_kbuild.fetch_plan].config_sha256` `a291a55b…` → `e4f768c7…`.

Nothing else changed (contracts, resources, stages, restricted register, page-rederive pin).

### 1.4 R2 G4 update (2026-12-10, branch `claude/v3-stage1-mkr2e`)

The S2 public-inventory reconcile reads every `data/text/<doc>.txt`, `data/meta/<doc>.json` and admission manifest at
`2a9eeef4`, not only the selection's. The plan was regenerated by the same command plus `--reconcile-inputs` and
`--name mkr2e-0be2b74d`, into `--out app/kbuild/specs/mkr2e-0be2b74d.fetch.json`.
- **Plan.** `e4f768c7…` → `21a0f1bb2fd43c0913162dd59640ddab15226e4bb868387632037cc945ddb65d`. The only plan diffs are `name`
  and `canonical.reconcile_inputs` (prefixes `data/manifest_additions/`, `data/meta/`, `data/text/`). The selection is
  unchanged at 5,471.
- **Spec.** The `fetch_plan` `config_sha256` → `21a0f1bb…`, and `release_id` → `R16-mkr2e-0be2b74d-20261210-21a0f1bb`.
  Spec sha `9bf171e3…` → `83ea487f…`.
- **Preflight.** `PLAN` → `mkr2e-0be2b74d.fetch.json`.

S1 fetches the reconcile inputs read-only, verifies them like every input and records them in
`INVENTORY.json` `layout.reconcile_inputs`. They are never selected, converted or bundled. Restricted items are
skipped before download.

### 1.2 Validation done (preparation, 2026-12-10)

| Check | Result |
|---|---|
| Plan tool reproduces mkr2c `a291a55b…` | byte-identical |
| `mimamsa_kbuild build --dry-run` on the new spec and plan | exit 0, `spec_issues: []`, 3 producer generations, 5,471 documents, stages S0-S9 to run, nothing written |
| S0 stage function alone (scratch output) | PASS: spec, support and context checks clean; plan and page-rederive pins match |
| HF light reads at `0be2b74d` (listing and two small files) | GENERATION.json sha256 `9fea65d7…` (4,124 B); archive LFS sha256 `114b4b08…`, 18,483,200 B; receipt list `01d9c394…`, 10,141 lines; heads: `main` `f8a46dfa`, `stream-a-mkr2` `0be2b74d` |
| V3A-15 `admit` on the **re-downloaded** r2 archive (the HF write's fresh-directory copy) | exit 0, `admitted: true`, `CANONICAL_USTAR`, 10,141 receipts. S1 repeats the envelope check on every read |
| The build's own S1 client (httpx2, IPv4 source) against HF, no shim | listing and a streamed download OK. (A plain hub call without IPv4 fails on this host; the build does not use one) |
| WP-1 audit `--plan` on the corrected-r3 tree | EMPTY 662 copies (21.9 MB), DECLARED 925 copies (502.8 MB): as in R2_B2_SOFTMASK.md |
| Preflight script (run in daytime) | works; FAILs as expected on free RAM (2.6 GiB), `MIMAMSA_MIML_STORE` unset in that shell, uncommitted files |

### 1.3 Held copies (R2, owner decision 2026-12-10 "Recover, hold the rest")

`mkr2e` is `mkr2d` plus one tool pin, `mimamsa_kbuild.held_copies` → `fcf582af…` (the committed register of the 23
release originals MuPDF must repair: 9 whose judgment is served complete under other doc_ids, 14 held pending
recovery). Build id, output dir and release id change from `mkr2d` to `mkr2e`; the fetch plan, selection (5,471),
generations, restricted register, page-rederive pin, resources and release_sequence 4 are unchanged (`mkr2d` was never
built, so its sequence is reused). S0 checks the register's pin and structure, S1 binds it into the inventory
(`local_inputs` `held_copies`), S2 holds exactly the listed (doc_id, sha256) pairs and reports them in
`S2/CONVERTED.json` (`report.canonical.held`, `held_register`). Record:
`V3A_FIXES/R2_HELD_DAMAGED_PDFS.md`.

Re-validated on the `mkr2e` spec (2026-12-10): `mimamsa_kbuild build --dry-run` exit 0, `spec_issues: []`, 5,471
documents, 3 producer generations, `held_copies`: 23 entries, all in the selection (9 / 14 by disposition), nothing
written.

## 2. Ordered commands for the window (22:00 to 03:30 IST)

Run from `<REPO>` unless stated. Every step stops the stage on failure; no gate is relaxed and nothing is retried
with a changed rule. Times and peaks are expectations from the recorded runs (mkr2c r3: `RUN_mkr2c-full-r3.json`).

### Step 1. Preflight (5 min; negligible RAM and disk)

```
git -C <REPO> status --porcelain                         # must print nothing
git -C <REPO> rev-parse HEAD                             # the Stage 1 commit
$env:MIMAMSA_MIML_STORE = "<STORE>"; Remove-Item Env:MIMAMSA_MIML_PIN -ErrorAction SilentlyContinue
$env:HF_HUB_DISABLE_XET = "1"
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/STAGE1/stage1_preflight.py --repo <REPO> --build-root <BUILD>/v3r2_stage1 \
     --scratch <SCRATCH> --dev-key <BUILD>/v3mkr2/dev-keys/release-dev.key --expect-head <Stage 1 commit> --out <SCRATCH>/PREFLIGHT.json
<PY> -I tools/legal_audit/miml_index_pin.py --root <STORE> verify    # both records verified, BUILT_BY_TOOL, pinned hashes
```

Preflight checks: free RAM ≥ 6 GiB; build root and scratch on C:; C: free minus the planned peak (19 GiB) ≥ 5 GiB;
E: free minus 0.2 GiB logs ≥ 10 GiB; no other python/dotnet/pdfimages/tesseract/codex process over 300 MB and no
process over 2 GiB; clean worktree at the expected commit; spec pins the plan; MIML store env set, pin override absent;
dev key present; HF `main` = `f8a46dfa`, `stream-a-mkr2` = `0be2b74d`, GENERATION.json pin verified (build's own
client; no token printed). Also confirm by message: Codex and Fable quiet, producer agents idle.

Abort: any FAIL. Nothing has been written except `<SCRATCH>/PREFLIGHT.json`.

### Step 2. WP-1 corpus audit with the B2 extension (expected 45 min, cap 100 min; about 2-2.5 GiB; < 5 MB out)

Read-only on the corrected-r3 build (same originals and declared lists as `ae63b116`: D-3 changed G06 bindings only).
2 workers: the record's estimate is about 1 GiB per worker, so 4 workers would take the whole 4 GiB budget with no
margin, and this script runs without a job object.

```
cmd /c "git -C <REPO> show 305d045b:app/importer/mimamsa_importer/pdf_images.py > <SCRATCH>\pdf_images_305d045b.py"
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp1_empty_list_corpus_audit.py --plan \
     --build <BUILD>/v3mkr2/corrected-r3/build/B-20261208-mkr2c-78d21136 --repo <REPO>
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp1_empty_list_corpus_audit.py --run \
     --build <BUILD>/v3mkr2/corrected-r3/build/B-20261208-mkr2c-78d21136 --repo <REPO> \
     --out <SCRATCH>/wp1-b2-audit --workers 2 --timeout 300 --population BOTH --base-pdf-images <SCRATCH>/pdf_images_305d045b.py
```

Record from `summary.json`: `DECLARED:b2_copies_newly_refused` (B2 measurement; predicts the drop in served C16
copies in step 4), `*:b2_copies_SMASK_NOT_BOUND`, `*:b2_copies_GSTATE_SMASK_NOT_BOUND`, EMPTY-list contradictions.

Abort: exit ≠ 0, host free RAM < 2 GiB, or past 100 min. Kept: `<SCRATCH>/wp1-b2-audit` (partial `copies.jsonl`).
The corrected-r3 tree is untouched.

### Step 2b (recommended). MIML gate early warning on the predecessor release tree (estimate 10-30 min, < 2 GiB; unmeasured)

The S8 gate (step 5) scans the whole release tree, including the text-store SQLite values, and any 12-word residue
match refuses signing. It has never run on a corpus-scale tree. Running it read-only on mkr2c's `S7/release` first
shows, before the 2-hour build, whether corpus judgment text trips it. A PASS here does not guarantee step 5 (the r2
generation adds page-OCR derivatives); a FAIL means step 4 will refuse at S8.

```
<PY> -I tools/legal_audit/miml_release_gate.py --tree <BUILD>/v3mkr2/corrected-r3/build/B-20261208-mkr2c-78d21136/S7/release \
     --out <SCRATCH>/miml-gate-precheck-mkr2c.json
```

On FAIL (exit 1): stop the stage, keep the report (paths, counts, hashes only), refer the findings through the C4
process. Do not set `MIMAMSA_MIML_PIN` and do not edit the pins.

### Step 3. F-2 S2 re-measure

There is no separate command. The build's S2 runs the V3A-07 classifier over every PDF original (4,302 PDFs in the
MKR-1 measure) and reports it in `S2/CONVERTED.json` (`report.canonical.completeness_flagged`,
`pdf_completeness_undetermined_not_flagged`). It is covered by step 4 (S2 took 551 s in mkr2c). Record both counts
after the build (mkr2c: 22 flagged; the stricter rule can only add UNDETERMINED report rows).

### Step 4. MKR-2 FULL build (expected 95-120 min; job peak 2.6-2.9 GiB of the 4 GiB cap; build tree peak about 17 GB on C:)

```
<PY> -I app/b1/build/c16_mkr1_run.py --name mkr2e-stage1 \
     --spec app/kbuild/specs/mkr2e-0be2b74d.spec.json --fetch-plan app/kbuild/specs/mkr2e-0be2b74d.fetch.json \
     --out-root <BUILD>/v3r2_stage1 --hf-cache <BUILD>/v3mkr2/cache \
     --dev-key <BUILD>/v3mkr2/dev-keys/release-dev.key --evidence <SCRATCH>/evidence
```

- The budget comes from the spec and is applied by the build itself: job object 4 GiB, 2 workers, BELOW_NORMAL CPU,
  LOW I/O, 16.66% CPU rate cap. The wrapper samples the whole process tree's RSS and disk every 2 s.
- `MIMAMSA_MIML_STORE` must be set in this shell (the wrapper passes the environment to the build child). Do not set
  `MIMAMSA_MIML_PIN`.
- The HF cache is the shared mkr2c cache (content-addressed, every file re-verified; only the `ae63b116` files are
  new, about 66 MB). A fresh cache is Codex's Stage 2 job.
- Run a host-RAM watcher beside it (local command file, `-Step watch`): free RAM is sampled every 30 s; three samples
  in a row below 2 GiB stop the wrapper's process tree.

Expected stage times (mkr2c r3): S1 797 s (less with the shared cache), S2 551, S3 171, S4 209, S5 1,166, S6 261,
S7 579, S8 305 + the MIML gate (estimate 10-30 min), S9 1,568. Build tree peak 16.9 GB; HF cache +0.1 GB.

Expected results (differences from mkr2c are the point of this build):
- G06 is bound for the 113 F-1C copies through `ae63b116`: 0 `C16_SERVED_TEXT_NOT_G06_BOUND`;
- served C16 copies = 1,068 minus step 2's `DECLARED:b2_copies_newly_refused` (B2); the `/Matte` copy stays refused;
- `S4/G06_BINDING.json` → `quote_permission`: the B1/B8 counts (R2_B1 measured 763 conflicts on committed data);
- `S2/CONVERTED.json`: F-2 counts (step 3); 12 `PDF_UNOPENABLE` drops as before; **23 held**
  (`held_by_reason` `HELD_SOURCE_DAMAGED_REPAIRED_XREF`: 23, `held_register.matched` 23, `not_matched` []), so the 22
  `completeness_flagged` of mkr2c and the NOT_CHECKED W.P.(C) 274/2009 copy are no longer converted or bundled;
- S1 digest differs from mkr2c (B6 detached `wwwroot` from the corpus inventory): expected for a fresh build.

Abort conditions: the wrapper exits 2 (a stage REFUSED: the refusal is in `BUILD_RECORD.json`), the RAM watcher fires,
C: free < 5 GiB or E: free < 10 GiB, or a Codex/Fable heavy job starts. Kept on abort: the whole build tree (every
complete stage with its manifest), `BUILD_RECORD.json`, the log, `RUN_mkr2e-stage1.json`, the cache. Nothing is
deleted. A resume re-runs from the first stage without a valid manifest, and only after the cause is fixed and
recorded. Never with a relaxed gate.

### Step 5. S8 real release gate (inside step 4)

S8 runs `miml_disclosure_gate` over the exact `S7/release` tree before signing. It needs both private detectors
pin-verified against the committed `config/miml/index_pins.json` (`6de7e9d1…` as hashed into the S1 inventory) and
refuses on any finding (`BUILD_MIML_GATE_FAILED`), or on a missing store, index or pin (`BUILD_MIML_GATE_UNVERIFIED`).
On PASS it writes `S8/MIML_DISCLOSURE_GATE.json` and signs with the development key. On refusal nothing is signed.
S0-S7 are kept, and the refusal details (paths, line numbers, check codes; no words) are in `BUILD_RECORD.json`.

### Step 6. S9 verify and the release record (S9 inside step 4; recording 5 min)

```
<PY> -I legal_knowledge/audit_work/V3-STREAM-A/P2/mkr2/corrected/reconcile_population.py \
     <BUILD>/v3r2_stage1/build/B-20261210-mkr2e-0be2b74d app/kbuild/specs/mkr2-2a9eeef4.doc-ids.txt <SCRATCH>/POPULATION_RECONCILIATION_mkr2e.json
Get-FileHash -Algorithm SHA256 <BUILD>/v3r2_stage1/build/B-20261210-mkr2e-0be2b74d/S8/bundle/SHA256SUMS   # bundle digest
<PY> -I app/b1/build/app_release.py --repo <REPO> --out <SCRATCH>/APPLICATION_RELEASE.json                 # B6 fingerprint
Get-FileHash -Algorithm SHA256 <BUILD>/v3r2_stage1/build/B-20261210-mkr2e-0be2b74d/S1/INVENTORY.json      # build-input digest
```

Record in the Stage 1 handoff: the Git SHA; the release id `R16-mkr2e-0be2b74d-20261210-21a0f1bb`; the
`S8/bundle/SHA256SUMS` sha256 and file count; the final stage manifest sha256 (`BUILD_RECORD.json`); the S1
`STAGE.json` `output_digest` and the `INVENTORY.json` sha256 (build-input digest: code inventory, local inputs,
pinned HF trees); the application-release fingerprint `sha256`. In the preparation tree this was
`8a973657e42108efb0b2c80c7e8fe94c1d9d12f4401d4107fcc3faf480f9fa22` (wwwroot vendor absent). It must be recomputed at
the build commit. Also record the S9 checks and served counts, the population reconciliation, the step 2 B2 counts,
the step 3 F-2 counts and the B1 `quote_permission` counts.

The reconciliation reports the held documents as `HELD_AT_S2:HELD_SOURCE_DAMAGED_REPAIRED_XREF` (expected 23, and
`held_at_s2` 23); a held document that is bundled is `HELD_BUT_BUNDLED` and exits 1.

Abort: S9 refusal or a population reconciliation exit 1. Then nothing is uploaded and everything is kept.

### Step 7. HF upload afterwards (listed only; not done tonight; a separate authorised write)

To `hariomahlawat/mimamsa-corpus`, branch `stream-a-mkr2`, parent `0be2b74d`, new paths only, under for example
`legal_knowledge/releases/R16-mkr2e-0be2b74d-20261210-21a0f1bb/`. **The release record only, not the bundle**:

- `STAGE1_RELEASE_RECORD.json`: Git SHA, spec and plan sha256, release id, bundle SHA256SUMS sha256 and file count,
  final stage manifest, build-input digest, application-release fingerprint, served counts, B1, B2 and F-2 counts;
- `SHA256SUMS`, `KNOWLEDGE_RELEASE.json` and `RELEASE.json` of the bundle; `SHA256SUMS.sig`; `S8/SIGNING.json`;
  `S8/dev-trust/trust_list.json` (public key only); `S8/MIML_DISCLOSURE_GATE.json` (counts and hashes only; screen it first);
- `S9/VERIFY.json`, `BUILD_RECORD.json`, `RUN_mkr2e-stage1.json` (local paths replaced), `POPULATION_RECONCILIATION_mkr2e.json`.

Never: the dev private key, the bundle originals or texts, the B2 audit `copies.jsonl` (stays local), or any store
material. Requirements: versioned and non-destructive; re-download at the new commit and SHA-256 compare against a
manifest held in git; `main` re-checked unchanged; HF commit recorded in git. **Prerequisite:** `P2/hf_branch_write.py`
has no batch for a release record. A batch (git-held file list and manifest, parent `0be2b74d`) must be added and
reviewed first. It is an audit tool, not product code.

## 3. Totals and window fit

| Step | Expected | Peak RAM | Disk (C:) |
|---|---|---|---|
| 1 preflight | 5 min | - | - |
| 2 WP-1/B2 audit | 45 min (cap 100) | about 2-2.5 GiB | < 5 MB |
| 2b gate early warning | 10-30 min (unmeasured) | < 2 GiB (estimate) | < 5 MB |
| 3 F-2 | in step 4 | - | - |
| 4-6 build S0-S9 | 95-120 min | job 2.6-2.9 GiB (cap 4) | about 17 GB tree + 0.1 GB cache |
| 6 recording | 5 min | - | - |
| **Total** | **about 2.7-4.3 h** | | C: 124 GiB free now; E: 17.6 GiB free, unused |

This fits 22:00-03:30 IST. Latest start for step 4 is 01:00 IST. If step 2 runs past 23:50, skip 2b and start step 4.

## 4. Blockers and risks

1. **Free RAM.** It was 2.6 GiB free of 15.8 GiB at preparation time, against a 6 GiB floor. Desktop applications
   must be closed before the window. Preflight fails closed otherwise.
2. **S8 MIML gate on a corpus-scale tree (risk, not proven).** It is the first time the strict gate meets judgment and
   page-OCR text. A 12-word residue match in any judgment refuses signing. Step 2b gives early warning. There is no
   override: findings go to the C4 referral process.
3. **B6 S1 digest change.** Fine for a fresh build: every stage runs. It only means mkr2c's tree cannot be resumed
   under r2 code.
4. **B1 S4 `quote_permission` audit.** It reads identities from the shipped generation (`corpus-v2/identities.jsonl`
   via S1). No extra input is needed, so this is not a blocker.
5. **HF auth.** The saved credentials work for the pinned reads, through the build's own client. The IPv4 shim is not
   needed by the build (its client binds an IPv4 source). It is needed only by plain hub calls. Not a blocker.
6. **Step 7 needs a new `hf_branch_write.py` batch.** This is audit tooling, not product code, and it is outside
   tonight's scope.
7. **B2 audit without a job object.** It is bounded by 2 workers and the RAM watcher. No code change is proposed.

No blocker needs a product-code change.
