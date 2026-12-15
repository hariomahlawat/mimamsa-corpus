# Release 1.0: outstanding-task classification (2026-12-15, under the owner's R1.0 directive)

Rule: only demonstrated material defects and essential operational requirements are RELEASE BLOCKERS. Status is
given as of this record; the restartable ledger tracks progress.

## RELEASE BLOCKER

| # | Item | Status |
|---|---|---|
| B1 | **AI research in the app (M1/M2).** Question → plan → retrieve → select, including contrary → verified quotations → disclosures or abstention. The model is local, and the endpoint and UI are flag-gated | Core, endpoint and local model done (`claude/r1-ai-research`). Real-corpus demonstrator running. UI pending |
| B2 | **Exclusion, withdrawal and re-admission command** (`accept-exclusion`) | r3 done, with 37 tests; the r2 full suite passed 1005/1005. Pending: a focused check of the r3 deltas, an end-to-end rehearsal on an isolated site, and a merge into the R1 branch |
| B3 | **R1 restricted Windows profile:** one generation change, then a restart | Done (22475218). Merge with B1 and B2 pending |
| B4 | **Offline package:** app, ONNX runtimes, model weights with Apache LICENSE and NOTICE, verification checksums | Model pinned (`models\qwen3-1.7b.SHA256SUMS`). Packaging pending |
| B5 | **Offline install, backup, restore and rollback,** exercised once on an isolated target | Pending |
| B6 | **Operator runbook and release notes** | Runbook r3 and §4 r3 done. Additions pending for the AI and model and for feedback |
| B7 | **Unqualified capabilities disabled or restricted:** repeated live switching refused; AI synthesis OFF pending PD-AI-02 | Done or in place |
| B8 | **Controlled-deployment acceptance proposal:** limits, monitoring, residual risks (P1 INCOMPLETE; the P1a adverse signal) | Pending (M6) |

## RELEASE ENHANCEMENT (include if ready; not blocking)

- **User feedback capture.** The directive lists it in the R1 scope; it is small, so it is planned for R1.
- **Exception register:**
  - automated derivation from enforcement records (`exception_view.py`), run on the R1 candidate;
  - binding of the P2 identities.
- **AI quality:**
  - an optional Qwen3-4B profile;
  - constrained JSON decoding (`SetGuidance`);
  - entailment or NLI support checks (after PD-AI-02).
- **Citation navigation polish and export of research answers into the workspace.**
- **A targeted memory and performance check** under a representative workload (bounded, not a soak).

## POST-RELEASE

- **Memory and switching:**
  - V3A-16 repeated live-switching qualification (suspended; findings kept);
  - the P1 memory soak campaign (needs owner authorisation).
- **Corpus:** C4 repository remediation, document recovery, OCR improvement and corpus enrichment (separate stream).
- **AI and hardware:** a GPU (CUDA) model profile and DirectML evaluation.
- **Tooling:** a Python cross-read of .NET-written exclusion stores (needs `jsonschema`).

Reserved items (signing, activation, thresholds, HF, merge to main, restricted remediation, protected eval) remain
in `PENDING_DECISIONS.md`.
