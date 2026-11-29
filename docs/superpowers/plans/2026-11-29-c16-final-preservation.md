# Cycle 16 Final Preservation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a verified, externally-authority-gated, content-addressed Cycle 16 preservation package and sanitised assurance evidence without repeating corpus processing or authorising admission.

**Architecture:** Tighten the existing exchange exporter so only exact transferable observations can contribute relationships or taxonomy provenance, and so publication is gated by independent allowlists, strict validation, disjoint roots and rechecked input snapshots. Extend the B01 and preservation utilities to prove complete checksum/copy/reference coverage and typed revision-pinned deduplication, while keeping upload execution separately gated by an explicit owner-authorised allowlist.

**Tech Stack:** Python 3.11, pytest, Contract 2.1 reference validator, Git/GitHub Actions, Hugging Face revision-pinned HTTP/API reads.

**Spec:** PR #76 Review #6101443779.

## Global Constraints

- Do not repeat OCR, extraction or Word conversion.
- Do not upload content lacking explicit external-storage eligibility.
- Keep all 143 held documents and unassessed processing state local.
- No production admission, legal promotion, operational activation or paid infrastructure.
- Preserve prior verified packages until replacement acceptance.
- Git contains sanitised manifests and reports only, never restricted bytes or sensitive local metadata.

## Review Focus

- Held and transferable observations sharing one taxonomy node must not leak held aliases, paths or hashes.
- A relationship with mismatched inventory ID, source SHA or relative path must fail closed.
- Invalid reports, unexpected staged files, mutable inputs and output/input overlap must prevent publication.
- B01 verification must cover every checksum, exact expected copy identity, all outcomes and the active release.
- Remote deduplication must require matching identity type, byte count and SHA-256 at one immutable revision.

---

### Task 1: Transfer-bound relationships and taxonomy

**Files:**
- Modify: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_exchange_v21.py`
- Test: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/test_c16_exchange_v21.py`

**Interfaces:**
- Consumes: joined physical inventory, transferable inventory, raw subject/provision relationship rows.
- Produces: exact transferable relationship rows and taxonomy derived only from their bound observations.

- [ ] Add failing tests for mismatched relationship identity and a shared node with held/clean provenance.
- [ ] Run focused tests and confirm the expected failures.
- [ ] Bind inventory ID, SHA-256 and relative path as one observation; filter taxonomy inputs to transferable bound rows.
- [ ] Run focused and full Cycle 16 tests.
- [ ] Commit the task.

### Task 2: Fail-closed package publication and immutable inputs

**Files:**
- Modify: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_exchange_v21.py`
- Test: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/test_c16_exchange_v21.py`

**Interfaces:**
- Consumes: explicit package layout, all input paths and pre-consumption digests.
- Produces: published package only when strict validation passes, exact layout matches and inputs remain unchanged.

- [ ] Add failing tests for invalid report, unexpected staged payload, mutable input and output/input overlap.
- [ ] Run focused tests and confirm the expected failures.
- [ ] Add explicit expected-layout construction, strict-valid publication gate, protected-root checks and pre/post input digest checks including identity and relationship inputs.
- [ ] Run focused and full Cycle 16 tests.
- [ ] Commit the task.

### Task 3: Exact B01 checksum and copy coverage

**Files:**
- Modify: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_b01_verify.py`
- Create: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/test_c16_b01_verify.py`

**Interfaces:**
- Consumes: complete transfer package, `TRANSFER_SHA256SUMS`, expected copy-ID manifest and pinned B01 checkout.
- Produces: transcript bound to transfer digest, complete checksum verification, exact copy IDs/outcomes and active release ID.

- [ ] Add failing tests for checksum mismatch, missing/unexpected copy IDs and inactive release.
- [ ] Run focused tests and confirm the expected failures.
- [ ] Implement checksum parsing/verification and exact coverage assertions; label the result metadata/held-only compatibility.
- [ ] Run focused and full Cycle 16 tests.
- [ ] Commit the task.

### Task 4: Authorised preservation inventory, typed HF reconciliation and batches

**Files:**
- Modify: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_preservation_inventory.py`
- Create: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/test_c16_preservation_inventory.py`
- Create: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_preservation_upload.py`
- Create: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/test_c16_preservation_upload.py`

**Interfaces:**
- Consumes: explicit external-authority allowlist, verified transfer references, typed pinned HF inventory.
- Produces: exact per-type authorised/held/deduplicated counts and bytes, additive content-addressed batches, and a restartable read-back plan; upload execution rejects absent authority.

- [ ] Add failing tests for unreferenced/missing artifacts, held/sensitive entries, typed byte mismatch and missing authority.
- [ ] Run focused tests and confirm the expected failures.
- [ ] Implement exact reference recovery validation, typed revision-pinned reconciliation, safe batch manifests and upload/read-back state machine.
- [ ] Run focused and full Cycle 16 tests.
- [ ] Commit the task.

### Task 5: Execute bounded R5 verification and publish sanitised assurance

**Files:**
- Modify: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/README.md`
- Create: `legal_knowledge/audit_work/C16-LOCAL-CORPUS/C16_FINAL_PRESERVATION_REGISTER.md`
- Modify: `.github/workflows/c16-producer-ci.yml`

**Interfaces:**
- Consumes: final verified R5 outputs and exact local/HF accounting.
- Produces: sanitised GitHub assurance records and Claude handover instructions.

- [ ] Rebuild the exchange from existing verified evidence only and run exact B01 verification.
- [ ] Produce authorised/held/deduplicated counts, upload batches or a zero-upload authority-blocked report, and the pinned read-back procedure.
- [ ] Add new regression files to dedicated CI, update reproducibility documentation and sanitised closure register.
- [ ] Run full local verification, commit, push, monitor CI and post the isolated Claude handover on PR #76.
