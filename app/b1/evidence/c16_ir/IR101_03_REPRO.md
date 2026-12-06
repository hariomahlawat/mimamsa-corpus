# C16-IR101-03: DELTA import, activation and pruning through an enforceable site-operation protocol

**Finding.** Nothing coordinated a DELTA import, which checks its base at D1 to D3 and publishes minutes later, with retention (`ActivationEngine.Prune`) or activation. In addition, `GenerationCatalog.DeltaBase` returned null on every exception, so a staged delta whose record could not be read was classified as "no base". That is a fail-open retention decision.

## Reproduction (pre-fix, a6dba5e1)

**C#.** [IR101_03_PreFixDeltaBaseRepro.cs.txt](IR101_03_PreFixDeltaBaseRepro.cs.txt) failed **4/4**. With R5 a staged delta on R1 and its `generation.json` damaged in any of four ways, Prune removed `R1,R2,R5`. R1 is the base the delta was bound to.

**Python.** The barrier tests in `app/kbuild/tests/test_ir101_03_site_operations.py` stop the importer at the `delta_after_state_validated` hook, after D1 to D3 have passed and the state is rebuilt. Run against pre-fix code they failed **2/2** ([IR101_03_PREFIX_PYTHON_RUN.txt](IR101_03_PREFIX_PYTHON_RUN.txt)):
- The base was pruned at the barrier, and the delta was still published (`staged=True`) over a base no longer on the site.
- Under policy `active`, ACTIVE was switched away from the base at the barrier, and the delta was still published.

## Root cause

- The importer held no durable claim on its base, so Prune had no way to see an in-progress import.
- The base conditions were checked once, early, and never at publish.
- No serialisation rule was shared between the Python importer and the C# activation tool.
- DeltaBase mapped "unreadable" to "FULL import".

## Correction

The protocol is described in `SiteOperations.cs` (C#) and `mimamsa_importer/siteops.py` (Python), which are mirror images.

- **Shared serialisation.** `SITE_OPERATION.lock` sits at the site root. The lock is an OS byte-range lock at offset 2^30, the same offset in both languages.
  - The importer holds it while it reserves a base, and again while it re-checks the base and renames the generation into place.
  - Prune holds it for its whole decision and removal.
  - Waits are bounded. Under contention the importer refuses (`SITE_OPERATION_CONTENDED`, and the unpublished generation is quarantined) and Prune removes nothing.
- **Durable import reservation.** `import-reservations/<release_id>.json` is written under the lock before the base is checked or read. The owner holds a byte-range lock on the file for the life of the import, and the OS drops that lock if the process dies.
  - Prune keeps the base of every live reservation.
  - A live reservation for the same release refuses a second import.
- **Recovery of abandoned reservations.** If a reservation's lock can be taken, its importer is dead. Prune or the next import moves the reservation to `quarantine/import-reservations/` under the site lock; it is never deleted.
- **Recheck at publish.** Under the lock, immediately before the rename, the importer re-checks:
  - D1/D2: the base is retained and its manifest still equals `base_manifest_sha256`;
  - under policy `active`, that the base is still the ACTIVE release.

  If any check fails the import is refused (`C16_DELTA_BASE_NOT_RETAINED`, `C16_DELTA_BASE_MISMATCH` or `C16_DELTA_BASE_NOT_ACTIVE`), and nothing is published. On success the reservation is released, because the staged generation's delta record protects the base from then on.
- **Fail-closed classification.** `DeltaBase` returns `(Known, Base)`. A record that is missing (outside the file-less B06 simulation harness), unreadable, not an object, or has a malformed `delta` section is Unknown. Prune then removes nothing and logs why. An unreadable live reservation does the same.
- **Linearisation.** A prune falls wholly before the publish (the re-check refuses) or wholly after it (the delta record protects the base). An activation switch between the re-check and the rename cannot be told apart from one just after the publish, which is permitted. The staged generation is a complete FULL state, and its base stays protected while it is staged or activating.

## Regression tests

**C#.** `C16IrSiteOperationTests` covers:
- six malformed-record variants;
- a live reservation protecting its base, and an abandoned one being recovered;
- an unreadable live reservation;
- Prune removing nothing under a held site lock;
- a barrier-ordered prune against a publish, in both orders;
- the Python and C# constants matching.

The existing `InstalledRetentionTests` still pass.

**Python.** `test_ir101_03_site_operations.py` covers:
- the two reproductions above;
- the reservation being durable, visible to another process (a subprocess probe) and released at publish;
- a publish refused while another process holds the site lock;
- a concurrent import of the same release being refused, and an abandoned reservation being recovered by the next import.

The existing DELTA suites (`test_s4_delta.py`, `test_snapshot_binding_delta.py`) still pass. Their crash matrix still leaves the site byte-identical: `configure_site` creates the lock file, and reservations are removed on every exit.

## MKR-1 release of record

Unaffected. This is site-side coordination, and no release bytes change.
