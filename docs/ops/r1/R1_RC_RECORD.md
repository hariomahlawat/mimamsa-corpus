# Release 1 candidate record (RC-1, 15 Dec 2026): development-signed, not a production release

This records a **candidate**. It is not a release approval, it closes no gate, and production signing is on hold.

The application package is built from the commit that contains this file. The package's identity (directory,
`SHA256SUMS` hash) is recorded outside the package in `<SCRATCH>\r1-rc\RC_PACKAGE.json` and in the ledger, because a
file inside the package cannot hold its own hash.

## 1. Components

| Component | Identity | Verification |
| --- | --- | --- |
| Corpus generation | `R16-mkr2g-0be2b74d-20261215-21b41146` (build B-20261215-mkr2g-0be2b74d, spec at `claude/r1-corpus-sc1` 31f96492) | S9 VERIFIED: central GRAPH and LEXICAL_INDEX VERIFIED, full-population parity, production mode refuses the development signature |
| Corpus diff against mkr2e | 224 documents removed (owner isolations); 2,147 changed only in `source_copy.completeness`; nothing else | Independent comparison of `documents.jsonl` |
| Candidate site | fresh isolated import, 410 s | 5,138 documents verified, refused [] |
| Application | `claude/r1-ai-research` (this commit) | see §2 |
| Local model | Qwen3 1.7B ONNX CPU int4, in the package, checked against MODEL_SHA256SUMS | the app also refuses a model whose files do not match |

## 2. Verification performed (proportionate; no soak, no extended experimentation)

| Check | Result |
| --- | --- |
| S2 register: applied / refused | 2,147 / 2 (R11 `TEXT_LAYER_OCR_LAYER`: the J&K pair) |
| S2 held copies | 247 of 247 matched (224 isolated + 23 damaged); not_matched 0 |
| Served quotation eligibility | 2,005 quotable (8 Acts, 1,986 judgments, 11 notifications); 3,128 discovery-only; reconciled in the release notes §4 |
| AI research on the candidate (local model, six reference questions) | PASS, no abstentions; 15 quotations and 19 discovery items; every item verifier-issued or labelled discovery |
| Statute lane comparison | off: statute evidence in 2 of 6 answers; on with the named-instrument preference: 6 of 6, desertion quotes Army Act s.38 |
| Focused unit tests (fixture site built from the dev fixture, not a holdout) | ResearchAgent, Provision, SearchService: 155 of 155 |
| R11 and register tests (`claude/r1-corpus-sc1`) | 70 passed |
| Browser (app from this branch, then from the package, on the candidate site) | sign-in; Search; Ask; reader with the exact quoted span marked; 1366 px and 1024 px layouts; Statutes and Commander render; direct document URL loads without a script error |
| Offline package | built and verified; the app ran from the package on the candidate site; the package verified unchanged afterwards |
| Backup, restore, rollback (C16 S3-C journey, test data, disposable databases) | ok, 133 of 133 checks (see below) |

The restore journey's 133 checks include:
- encrypted backup and its verification;
- destroying the site and restoring it, following the journal head;
- the restored site serving the same as the destroyed site, over 49 compared requests;
- rollback with prune;
- exclusions intact after the restore;
- refusal drills for a wrong key, tampering, truncation, and partial or stale media, each with the target left
  untouched.

## 3. Not verified for this candidate

- **Installation:** the Windows service installation (virtual accounts, ACLs, firewall) and the filled-volume preflight.
  Both need an isolated host (PD-R1-B5-HOST).
- **Restore on the owner's offline host:** FG-REAL-RESTORE-TEST stays open. The journey above is at fixture level.
- **Memory under repeated in-process generation switching** (V3A-16): not qualified. Release 1 allows one change per
  service start.
- **Legal correctness:** no legal review. AUTH-LEDGER is at v0.

## 4. Open decisions (owner)

- **Production signing:** on hold.
- **PD-R1-B5-HOST:** an isolated host for the install rehearsal.
- **R1.1 scope:** the release notes §6 queue.
