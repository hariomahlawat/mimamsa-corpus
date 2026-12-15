# V3A corrective action: C4_DISCLOSURE_COVERAGE (V3A-05)

- Finding addressed: **V3A-05** (P1 for publication). Closure disposition stays with Codex; nothing here marks it closed.
- Branch: `claude/v3a-05-c4-strict-coverage`, base `eb33cf5b` (`claude/v3-integration`). Commit SHA: see the
  coordinator report (the commit that adds this file).
- Owner decisions applied: no blanket regional exemption; the 40-word gate is not a substitute for the 12-word
  residue; the 31 C5 copies with undocumented provenance stay out of the public comparison set. Coordinator request
  (2026-12-09): an index whose public set holds an item on `config/restricted_material.json` is refused.

## What changed

| File | Behaviour |
| --- | --- |
| `tools/legal_audit/miml_index_pin.py` (new) | Private **index manifest** next to each artifact in the store (`disclosure_index.manifest.json`, `fingerprints.manifest.json`): artifact SHA-256, window `n`, key commitment `SHA-256("mimamsa-miml-key-commitment-v1" NUL artifact NUL key)`, manual source inventory (rendition id, original and derived SHA-256, from the store ledger) and its hash, recorded public comparison-set inventory (class, recorded path, SHA-256) and its hash, exclusion counts (never names), coverage counts (entries, renditions, per-rendition entries when built by the tool), build provenance (attestation `BUILT_BY_TOOL`/`RETROACTIVE`, tool commit, tool file hashes). **Committed pin** `config/miml/index_pins.json` holds the manifest SHA-256 per artifact (plus diagnostic hashes/counts). `verify()` refuses with a code: `MIML_NO_STORE`, `MIML_INDEX_MISSING`, `MIML_INDEX_MALFORMED`, `MIML_KEY_INVALID` (key not 32 bytes, incl. empty), `MIML_MANIFEST_MISSING`, `MIML_PIN_MISSING`, `MIML_PIN_MISMATCH`, `MIML_INDEX_HASH_MISMATCH`, `MIML_KEY_MISMATCH`, `MIML_WINDOW_MISMATCH` (9 / 12), `MIML_SOURCE_INVENTORY_MISMATCH` (store renditions differ from those covered), `MIML_PUBLIC_INVENTORY_UNRECORDED`, `MIML_RESTRICTED_IN_PUBLIC_SET` (checked against the current committed register by SHA-256, doc_id or hosted path), `MIML_EXCLUDED_CLASS_IN_PUBLIC_SET` (`C5_PROVENANCE_UNDOCUMENTED*`), `MIML_NO_COVERAGE` (no rendition, zero entries, a covered rendition with zero entries, `renditions_indexed` mismatch), `MIML_COVERAGE_MISMATCH`. `public_inputs()` applies the same rules when building (restricted and excluded inputs dropped and counted). `attest` writes a RETROACTIVE manifest for an artifact already in the store and requires the comparison-set TSV it was built from. |
| `tools/legal_audit/miml_disclosure_check.py` | `check` is strict by default: it verifies the pinned index before scanning. Exit codes: 0 PASS (only success), 1 FAIL, 2 UNVERIFIED (absent/empty/wrong/unpinned index, zero coverage), 3 DIAGNOSTIC ONLY (never a pass). `--require-index` accepted as a no-op. `--diagnostic`, `--allow-region` and a raised `--fail-at` can only give 3, never 0. Output separates `gate` (threshold result) from `diagnostic` (sub-threshold SHORT/SENTENCE counts). Staged/rev scans now include containers (zip, tar, gz, bz2, xz, sqlite, db) and extension-less files; `--paths` accepts directories, archives and databases. `build-index` writes the BUILT_BY_TOOL manifest with per-rendition coverage, records the public inventory, accepts `--public-manifest TSV --public-root NAME=DIR`, and prints the pin entry to commit. `load_index` refuses an empty index or a bad key even for diagnostics. |
| `tools/legal_audit/miml_leak_guard.py` | Same rule for the 12-word `fingerprints.json`: `scan` verifies against the pin (exit 2 otherwise); `--structural-only` exits 3 when clean (not a pass); `load_fingerprints` refuses an empty set or a bad key; `build` refuses a window other than 12, writes the manifest and prints the pin entry. Scans archive members and SQLite text (`container!member`); unscanned binary units are counted by extension; `--no-tracked` scans only `--extra` (release trees, logs, exports). |
| `tools/legal_audit/miml_surfaces.py` (new) | Expansion of output surfaces: ZIP and TAR (plain/gz/bz2/xz) members recursively (depth 3), lone gzip/bz2/xz streams, SQLite TEXT values per table (read-only, immutable; row-bounded chunks). Bounded member sizes. |
| `tools/legal_audit/miml_release_gate.py` (new) | Release gate: verifies BOTH artifacts, then over every file and member of a tree runs the manual file-hash and structural checks, the 12-word residue (ANY match fails) and the 9-word index (run >= 40 fails; shorter runs only in `diagnostic`). No region exemption, threshold cannot be raised. Exit 0 PASS / 1 FAIL / 2 UNVERIFIED. Report: paths, counts, run lengths, hashes only. |
| `app/kbuild/mimamsa_kbuild/stages.py` | **Release path**: `s8_sign` runs `miml_disclosure_gate()` over the exact S7 release tree before anything is signed; any refusal raises `BUILD_MIML_GATE_UNVERIFIED` / `BUILD_MIML_GATE_FAILED` (fail closed: no store, no index, no manifest, no pin -> no signed bundle). Store from `MIMAMSA_MIML_STORE`; pin = committed file; a `MIMAMSA_MIML_PIN` override is refused unless `signing_mode` is DEVELOPMENT (`BUILD_MIML_PIN_OVERRIDE`) and is recorded in `S8/MIML_DISCLOSURE_GATE.json` (`pin_source`), which is not shipped in the bundle. Covers FULL and DELTA (the gate runs on the tree that is signed). |
| `scripts/hooks/miml-pre-commit` | No skip and no region option: always strict. Still not auto-installed; the mandatory gate is the release path. |
| `config/miml/index_pins.json` (new) | Pin file with **no pins yet** (see residuals). |
| `tests/miml_synthetic.py` (new) | Synthetic private store (invented words, outside every Git tree), both artifacts built, attested and pinned to a temporary pin file. |
| `app/kbuild/tests/conftest.py` | Session fixture points every build test at the synthetic store and pin. |

Deliberately NOT changed: the 9-gram/12-gram algorithms, the 40-word threshold, region tagging, the private store
format, `config/restricted_material.json`, anything on `claude/v3-streamA-exec` (comparison-set tooling: proposal
below), the importer, `build-model-release` (model weights; not gated, see residuals). The real private store was
not read, written or attested.

## Tests (synthetic store and synthetic canaries only)

Commands (from the worktree; env `MIMAMSA_MIML_STORE` / `MIMAMSA_MIML_PIN` unset):

    python -I -m pytest -q tests/test_miml_disclosure_check.py tests/test_miml_leak_guard.py tests/test_miml_store.py tests/test_miml_release_gate.py
    python -I -m pytest -q app/kbuild/tests/test_v3a05_miml_gate.py --basetemp <SCRATCH>/pt
    python -I -m pytest -q app/kbuild/tests --basetemp <SCRATCH>/pt-all

Results on this branch (2026-12-09): MIML repository tests **69 passed, 1 skipped** (the skip is the
private-environment tracked-file fingerprint scan, which now fails rather than skips when the fingerprints are not
pin-verified); `test_v3a05_miml_gate.py` **11 passed**; full `app/kbuild/tests` **203 passed** (20 min 36 s, shared
host), i.e. every existing build test signs through the new S8 gate against the synthetic store.

Negative cases (must fail closed): absent index without and with `--require-index` and with `--diagnostic` (2);
empty index with empty key (2, `MIML_KEY_INVALID`); empty index with valid key (2, hash mismatch; `load_index`
refuses too); a different index with its own self-consistent manifest (2, `MIML_PIN_MISMATCH`); swapped key with a
re-pinned manifest (`MIML_KEY_MISMATCH`); missing pin / missing manifest; a rendition admitted after the build
(`MIML_SOURCE_INVENTORY_MISMATCH`); zero per-rendition coverage; build from a store without manual text; unrecorded
public set; index built with a public item that the register (by SHA-256 and by doc_id) lists as restricted
(`MIML_RESTRICTED_IN_PUBLIC_SET`, both artifacts); attest from a TSV holding an excluded C5 class or a restricted row;
`--allow-region` / raised `--fail-at` / `--structural-only` never exit 0; empty fingerprints (empty or valid key);
window other than 12; S8 without store, with a missing pin file, and with an empty index -> `BUILD_MIML_GATE_UNVERIFIED`,
no bundle; planted canaries in a copy of the real CP-1 release tree (JSONL, ZIP member, SQLite text) at 50 words (both
detectors) and 14 words (12-word residue only) -> `BUILD_MIML_GATE_FAILED`; production signing with a pin override.
Output surfaces with canaries: log, fixture JSON, ZIP bundle, tar.gz > zip nested, gzip CSV export, SQLite store; an
unscanned PDF is counted, not passed. Every report/refusal is asserted to carry no canary words.

Positive cases: verified PASS on the synthetic store; a full CP-1 build signs with `S8/MIML_DISCLOSURE_GATE.json`
recording `gate: PASS`, both artifacts verified, coverage > 0, SQLite units scanned.

## Codex adverse case reproduced

`python -I <SCRATCH>/v3a/C4_DISCLOSURE_COVERAGE/repro_v3a05.py <checkout>` (synthetic temporary store; scratch
script, not committed; base run against the integration checkout of `eb33cf5b`):

| Case | base `eb33cf5b` | this branch |
| --- | --- | --- |
| absent index, default | 0 | 2 |
| absent index, `--require-index` | 2 | 2 |
| empty valid index, empty key, `--require-index` | 0 | 2 |
| same, `--diagnostic` | n/a | 2 |

## Proposal for the comparison-set tooling (`claude/v3-streamA-exec`, not edited)

`MIML_DISCLOSURE/disclosure_rescan.py prepare` should (a) refuse `--held-pdf` specs whose class starts with
`C5_PROVENANCE_UNDOCUMENTED` (rather than relying on the caller passing only `documented` specs from
`c5_pdf_specs.py`), counting them under `excluded`; (b) keep the coordinator's new restricted-register filter; and
(c) emit the manifest in the TSV form `miml_index_pin.attest --public-manifest` and `build-index --public-manifest`
consume (class, path, sha256 columns). The build tools here enforce both rules independently, so a TSV that still
holds such rows is refused at attest/verify time.

## Residual limits and open items

1. **No pin is committed.** The private indexes are being rebuilt from the restricted-filtered set, so every strict
   check against the real store now returns 2 (`MIML_PIN_MISSING`, or `MIML_MANIFEST_MISSING`) until an Admin runs
   `miml_index_pin.py attest --artifact disclosure_index|fingerprints --public-manifest <TSV>` on the rebuilt
   artifacts (or rebuilds with `build-index` / `build`, which attest per rendition) and commits the printed pin
   entries. RETROACTIVE attestation records the store's current inventory and checks `renditions_indexed`, but cannot
   prove per-rendition coverage or the build-time public set beyond the TSV rows: a tool rebuild is preferable.
   Until then the coordinator's pre-commit command with this branch's tool fails closed; the base tool can be used for
   interim commits (as done for this commit).
2. Binary units other than archives and SQLite (PDF, images, model weights) are counted as `unscanned`, not text-
   scanned; a byte-identical manual original/derived file is still caught by hash. A PDF text-layer scan of release
   PDFs is not implemented (heavy; needs a pinned extractor).
3. ZIP/TAR containers are read into memory (bounded per member at 256 MiB); SQLite is read in place. Corpus-scale
   bundles have not been gated: the full CP-1 fixture bundle is. A real-corpus S8 gate run is heavy verification
   still to schedule (estimate: one pass of 9-gram and 12-gram BLAKE2b hashing over all shipped text, roughly the
   cost of the wide repository scan per GB of text, single process, < 2 GiB memory).
4. S8 freshness: a pin change alone does not force S8 to re-run on resume; use `--from-stage S8`.
5. The pin override (`MIMAMSA_MIML_PIN`) remains available for DEVELOPMENT builds and CLI checks; it is recorded in
   every report. Anyone able to edit the repository can also edit the committed pin: accountability is the Git
   history of `config/miml/index_pins.json`.
6. `build-model-release` (model weights) and the dev/test signing helpers in `app/b1/build` and
   `app/contract` are not gated.
7. Key handling: the key still lives inside the private artifact (as before); the commitment authenticates it.

## Pre-existing observations on the base

- The defect itself reproduces on the base (table above: 0 / 2 / 0).
- No other failure was observed. The base pre-commit tool skips extension-less files (e.g. the hook script) and all
  containers; this branch scans them.
- `RepositoryGuard.test_no_derived_manual_layout_or_file_copy_is_tracked` takes about 50 s here because tracked
  archives and databases are now expanded.
- This commit was checked with the BASE strict tool (`check --staged --require-index`, real store: 14 files scanned,
  failing 0). This branch's tool returns 2 (`MIML_MANIFEST_MISSING`) on the real store by design until the rebuilt
  indexes are attested and pinned.
