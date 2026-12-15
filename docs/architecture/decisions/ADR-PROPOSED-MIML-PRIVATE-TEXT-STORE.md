# ADR (proposed, not approved): private local text store for the Manual of Military Law files

- **Status:** **PROPOSED.** Draft for owner review. Not approved. Unnumbered on purpose: a number is assigned only if the owner accepts it. It authorises no corpus write, no Hugging Face write, no publication of manual text, no AUTH-LEDGER change, no production activation and no merge.
- **Date:** 2026-12-07.
- **Roadmap items:** C4 (admit the eight manual files to a private text store) and M1 (metadata and provenance), from `CONSOLIDATED_ENGINEERING_ROADMAP_FOR_OPUS.md` (research branch commit `e9c5777f`), which points to sections 0, 1, 3, 4 and 9 of `OPUS_DIRECTIVE_MANUAL_INCORPORATION.md` for the detail.
- **Implementation (development only):** `tools/legal_audit/miml_store.py`, `tools/legal_audit/miml_leak_guard.py`, `schema/miml/manual_metadata.schema.json`, tests `tests/test_miml_store.py` and `tests/test_miml_leak_guard.py`. Report: `legal_knowledge/audit_work/V3-C4/C4_M1_REPORT.md`.

## Context

The project holds eight Manual of Military Law (MML, "MIML" in the roadmap) files. They are user-supplied, their edition is not authenticated, and their access marking is undecided (`MML_Originals_Manifest.csv`, `WS-C-MML/mml_edition_status.csv`, `V3-FABLE/M_manual/ACCESS_MARKING_EVIDENCE.md`). The originals are preserved in the private HF dataset. Until now, extracted manual text has lived in ad hoc private folders on the build machine (`MML_REPRODUCIBILITY.md`; `build_private_units.py`). Nothing has defined:

- where the text lives;
- how it is addressed and checked;
- who may read it, and for what purpose;
- how search and RAG would use it;
- how it is backed up;
- how anyone can show that no manual wording has leaked into Git, logs, fixtures or prompts.

The owner's provisional direction is locator-only publication, designed so that full-text search, display and local model use can later be switched on per work and per role without a rebuild (directive update, 7 December 2026).

Fixed constraints, carried over unchanged:

1. **No manual wording outside the store.** None in Git, logs, diagnostics, test fixtures, prompts sent off the machine, or release artefacts. Committed material is limited to hashes, locators, counts, named states, headings of 60 characters or fewer, and tool versions.
2. **The manual is never the source of the law.** It never satisfies a legal-authority requirement and never reaches AUTH-LEDGER, which stays at v0.
3. **Default states.** All eight files stay `UNVERIFIED_MANUAL` / `USER_SUPPLIED` with edition authentication `NONE`. No code path may raise them.
4. **No "current" state** exists for a manual unit.
5. **Corrections append.** Nothing is overwritten or deleted.

## Options considered

| Option | Keeps wording out of Git | Integrity | Fits app later | Result |
| --- | --- | --- | --- | --- |
| Keep using ad hoc private folders | Only by habit | None recorded | No | Rejected: no audit, no access check |
| Commit encrypted text to Git or the HF dataset | Ciphertext in history for ever; key handling becomes a publication question | Good | Medium | Rejected: a corpus write and a redistribution decision the owner has not made |
| Store text in the application's PostgreSQL database | Yes | Transactional | Mixes restricted text into the shared operational database, its backups and its diagnostics | Rejected for now |
| **Chosen: a content-addressed file store on the local machine, outside every Git tree, with an append-only metadata ledger and one access-checked read path** | Yes, and refused by code | SHA-256 address, re-hashed on every read | Mirrors the ADR-0008 text-store pattern (manifest, verify-on-open, generation-independent objects) | Selected |

## Decision

### 1. Storage location (outside Git)

- The store root comes from `--root` or the environment variable `MIMAMSA_MIML_STORE`. **There is no default**, so nothing is written by accident.
- The code **refuses** a root inside any Git working tree. It walks up from the root looking for `.git`, and also refuses anything inside this repository. Derived text admitted into the store must also come from outside a Git tree.
- **Build machine:** the root is a folder on a local disk that is not synchronised and not inside a repository, cloud-sync folder or shared drive. Examples: a folder under the operator's private data directory, or a dedicated folder on a separate volume. The exact path is an operator choice and is never committed.
- **Offline machine:** the root sits on an **encrypted volume** (BitLocker, or LUKS on Linux), next to, but separate from, the application's data directory. Directive §9 requires encryption at rest. The design meets it with volume encryption, not code: Python cannot do it portably without new dependencies, and volume encryption also covers temp files and the ledger.

Layout:

```
<root>/
  STORE.json                  format marker (miml-private-store-1) and schema version
  objects/<aa>/<sha256>       exact bytes, written once (temp → fsync → verify → rename), never overwritten
  ledger/events.jsonl         append-only metadata: admissions, state changes (no wording; long strings refused)
  fingerprints.json           keyed shingle fingerprints for the leak guard (stays in the store)
  tmp/                        write staging
```

### 2. Content addressing by SHA-256

- Every original and every derived rendition is stored under the SHA-256 of its exact bytes.
- **Admission rule A1:** before anything is stored, every one of the eight originals is hashed and compared with `MML_Originals_Manifest.csv`. A missing file or a single mismatch stops admission, and nothing is written.
- **Derived text (A3):** derived renditions from `tools/legal_audit/mml_extract.py` (the pinned toolchain) must match the derived hashes in `PILOT-01/mml_derived_manifest.json` before admission. A mismatch means: re-run `--verify`, and do not admit.
- **Reads:** every read re-hashes the bytes. A mismatch raises `IntegrityError` and the object is withheld. Error messages carry hash prefixes, never content.
- **Committed hashes:** the manifest's own hash is recorded LF-normalised, so it equals the Git blob hash on every platform. Windows `core.autocrlf` would otherwise change it (this showed up during implementation).
- **Provenance chain (directive §4):** unit → occurrence (`text_sha256`, locator) → rendition (derived sha256) → original sha256 → manifest row → preserved copy at a pinned dataset commit, plus tool versions. The schema records every link except unit and occurrence, which M1-P1..P4 parsing will add.

### 3. Access control

Three independent checks:

**(a) Operating-system controls**
- The store directory is readable only by the account that runs the build or the application service.
- POSIX: the code sets `0700` on directories and `0400` on objects.
- Windows: the operator applies an ACL, for example `icacls <root> /inheritance:r /grant:r "<service account>:(OI)(CI)F"`, and the volume is encrypted. The report records this as an operator step.

**(b) A single read path with a pure gate.** `PrivateTextStore.read_text(rendition, role, purpose)` is the only way to get text. It calls `may_read_text(role, purpose, publication)`:

| Publication mode (from the ledger) | LOCAL_BUILD (private index build) | DISPLAY | LOCAL_MODEL_CONTEXT |
| --- | --- | --- | --- |
| `LOCATOR_ONLY` (**default**) | Admin only | nobody | nobody |
| `TEXT_ADMIN` | Admin only | Admin | Admin |
| `TEXT_ALL_USERS` | Admin only | Admin, User | Admin, User |
| `WITHDRAWN` (per rendition or whole layer) | nobody | nobody | nobody |

**(c) Recorded decisions**
- `TEXT_ADMIN` and `TEXT_ALL_USERS` can be set only by Admin, and only with a `decision_ref` naming the owner's recorded access decision (directive §12, items 1 to 3).
- Whole-layer withdrawal is one action and overrides every per-rendition mode.
- The tool refuses to raise `edition_authentication`, `authenticity_state` or `legal_review` above their defaults, and refuses any value containing "current" or "in_force".
- The schema enforces the same rules again for metadata produced by any other tool: a raised state needs a `decision_ref`, and an Admin or BUILD event can only set default values on those axes.

This follows the two-role model (ADR-0002, `CONTINUOUS_DOCUMENT_INGESTION.md` §6): **admission is Admin-only CORPUS_INGESTION**, staged and invisible to Users. Publication of text is a separate switch, and it is not legal validation.

### 4. How search and RAG read it

- **Separate manual index.** Directive §2 and roadmap M4 call for a lexical index, plus local embeddings if they are used. It is built by an Admin job through `read_text(..., purpose=LOCAL_BUILD)`, written inside the private store (or another encrypted private folder), and never merged into the statute or judgment index.
- **Locator mode at query time.** The index returns unit ids, locators, headings of 60 characters or fewer, the authority class and states. No snippet is produced. The app builds snippets only after `read_text(..., purpose=DISPLAY)` succeeds for that user's role, so turning on text mode needs no rebuild (M4). In locator mode the index files may still contain tokens. They therefore have the same custody as the store and ship only in the optional manual component of the offline package (directive §9), with their own `SHA256SUMS`.
- **RAG and local models (roadmap M5, tier B).**
  - Manual text enters a model context only through `read_text(..., purpose=LOCAL_MODEL_CONTEXT)`, for a local model on the build or offline machine.
  - The context is per session and is wrapped as untrusted content, so the model treats it as data, not instructions.
  - It is never sent to a hosted model. The layer makes no outbound call, and a network-disabled test is part of M13.
  - A model never creates an edge or a requirement (standing rule 3).
- **Answer construction.** No answer to "what is the law" may take its conclusion from manual text (directive §5, layer L1c). Manual units are shown beside statute or evidence answers, labelled with their class.

### 5. Backup

- **Metadata:** the committed rendition records and the store ledger are backed up with the application database. They are metadata only, so normal backup custody applies.
- **Text store:** backed up **separately, under the same custody as the originals** (directive §9). Backups are encrypted and go to an owner-controlled offline medium, never to a cloud-sync target or the HF dataset. A backup is checked by re-hashing every object (`miml_store.py verify`).
- **Restore:** the store can always be rebuilt from scratch. Fetch the originals at a pinned dataset commit, run `mml_extract.py --verify`, then run `miml_store.py admit` and `admit-derived`. The objects are content-addressed, so a rebuild gives the same addresses, and the ledger shows the new admission events.
- **Deletion:** nothing is ever deleted. Withdrawal is a ledger event. Deleting a source copy still needs separate owner approval (`CORPUS_REPOSITORY_GOVERNANCE.md` §3).

### 6. Keeping manual wording out of everything derived

| Channel | Control |
| --- | --- |
| Git | Store root refused inside any Git tree. `miml_leak_guard.py` checks every tracked file in three ways: (1) **structural**: the layout of a derived rendition (`Lnnnnn\|` locators, `=== PDF_PAGE n / file=MML…` markers, `DOC_TEXT` header); (2) **file-hash**: bytes equal to any original or derived rendition in the committed manifests; (3) **fingerprint**: keyed BLAKE2b hashes of every 12-word shingle of the manual text, built locally into the store. Shingles also found in supplied public text are subtracted, because the manual reproduces the Army Act. Checks 1 and 2 run in the ordinary test suite. Check 3 runs wherever `MIMAMSA_MIML_STORE` is set |
| Logs and diagnostics | The store logs nothing. CLI output is counts, hashes and states. Exception messages carry ids and hash prefixes only. The ledger refuses strings longer than 200 characters. The guard's `--extra DIR` scans log, diagnostic and release folders |
| Test fixtures and test data | Tests use **synthetic stand-in text** made of invented words. The repository guard test runs over every tracked fixture |
| Snippets | None in locator mode. Snippets are built only after a successful `DISPLAY` read, never cached in shared caches (directive §9) and never written to diagnostics |
| Prompts sent off the machine | Manual text is reachable only through `read_text`, whose purposes are local only. No code path sends text to the network. A hosted-model integration must refuse any context carrying a manual unit; that is a test for M5 when it is built |
| Release artefacts | The manual layer is an optional snapshot component with its own `SHA256SUMS`. A locator-only snapshot can be checked with the guard before release |
| Guard reports themselves | Findings are `path:line`, check name and a 12-hex fingerprint id. The guard never prints the matched words |

**Limits of the guard, stated plainly:**
- A paraphrase or a copied quote shorter than 12 words is not caught.
- Check 3 needs the private store, so in CI only checks 1 and 2 run.
- The guard is a tripwire, not proof of absence. Reviewers still keep to the 12-word rule.

## Consequences

- C4's acceptance has two parts:
  - **"8 of 8 hashes"** is met when an authorised operator runs `miml_store.py admit` against the originals, then `verify`. The verify output reports `manifest_originals_admitted: 8 of 8`.
  - **"No manual text in Git, logs or fixtures"** is covered by the guard, with the limits above.
- M1's metadata (§3) and provenance (§4) are captured for renditions by `schema/miml/manual_metadata.schema.json` (version `miml-1.0.0`) and for state history by its `manual_state_event` records. Unit, occurrence and pointer tables follow when P1 to P4 parsing is built. They reuse the same id and state rules.
- Nothing here changes AUTH-LEDGER, acceptance oracles, release-of-record evidence, the HF dataset or the application's runtime behaviour.

## Decisions needed (owner)

1. Accept, amend or reject this ADR, and if accepted, assign it a number.
2. Confirm the operator setup on the build and offline machines: the store location, an encrypted volume, and the account ACL.
3. Authorise the one-off local admission run, which reads the originals at a pinned dataset commit or from the authorised local copy. This session did not run it; see the report.
4. Confirm the backup medium and custodian for the text store.
5. The access, redistribution and restricted-register decisions of directive §12 (items 1 to 3) remain open. Until they are made, publication stays `LOCATOR_ONLY`.
