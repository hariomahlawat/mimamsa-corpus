# R1 release exception register: format and first population (2026-12-15)

**Status.** Format decided under the standing delegated authority (exception-register format and implementation).
The register **records and federates**. It enforces nothing: held_copies.json, restricted_material.json, the
reconcile rules, Gate 5 and the signed exclusion store stay the enforcement points. No build, gate or release changed.

## Format

`exception_register/R1_EXCEPTION_REGISTER.jsonl` is an append-only, hash-chained JSONL file. Each line is one event:

- **Chain fields:** `seq`, `prev`, `entry_sha256`.
- **Event:** `OPEN` or `UPDATE`.
- **`entry_id`.**
- **Content fields:** `level`, `identifiers`, `reason_class`, `provenance`, `enforced_by`, `dependency_handling`,
  `readmission_criteria`, `decision_owner`, `status`, `source_record` (path and sha256 of the enforcing or deciding
  record), `note`.
- **Allowed values:**
  - level: document / copy / derivative / repository_path / aggregate;
  - status: EXCLUDED / SERVED_WITH_LIMITATION / ON_HOLD / IDENTITIES_PENDING / READMITTED / SUPERSEDED.

An exception's state is its latest event. Lines are never rewritten. `verify` detects edits, deletions, reordering,
duplicate OPENs and UPDATEs without an OPEN; tested on a copy. Restricted material is referenced by id and hash only.

**Two tiers.** Public entries carry identifiers that are already in the public repository. Classes whose identities
are private (the ineligible sets, and the C4 cohorts when added) are `aggregate` rows. Those rows reference the
private view by its sha256 and never list the identities.

## First population (28 entries)

| Class | Level | Entries | Status |
|---|---|---|---|
| Damaged or truncated held copies | copy | 23 | EXCLUDED |
| Restricted material (RM register) | document | 1 | EXCLUDED |
| Public-comparison ineligible: access_marking | aggregate (3) | 1 | EXCLUDED |
| Public-comparison ineligible: c5_provenance_undocumented | aggregate (31) | 1 | SERVED_WITH_LIMITATION |
| Public-comparison ineligible: host_not_allow_listed | aggregate (1) | 1 | SERVED_WITH_LIMITATION |
| P2 re-acquired instruments, reuse unresolved | aggregate (10) | 1 | **IDENTITIES_PENDING** |

Head `entry_sha256`: `a1bd4dfd…`. Tool and register hashes are in `exception_register/SHA256SUMS`.

## Adverse and open items

- **P2 identities.** The 10 P2 instruments are not yet bound to identities in any machine-readable record I could
  find. Until an UPDATE event binds them, the register cannot audit that class.
- **C4 cohorts.** The C4 repository-path cohorts are not yet entered.
- **Reconciliation.** The register is not yet reconciled against the R1 shipping candidate's delivered surfaces.
  `exception_view.py` does that per build. The register should bind that output for the R1 candidate when one is
  fixed.
- **Release acceptance is not affected.** Release acceptance and signing remain reserved to the owner.
