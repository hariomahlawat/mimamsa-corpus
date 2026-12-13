# V3 successor: evidence-applicability assessment against the Codex baseline (61917672)

**Producer assessment for Codex.**
- It says which earlier independent evidence still applies to the successor and what needs differential or independent
  re-verification.
- It is not an acceptance or a disposition.
- Signed candidate `R16-mkr2e-0be2b74d-20261210-21a0f1bb` (pin 773a689f) and all Codex evidence are preserved unchanged.

## 1. Successor change set (773a689f → successor branch `claude/v3-successor`)

| Commit | Area | Files | Dependency boundary |
|---|---|---|---|
| 6d9110cd, 4b22e3ba | kbuild S1 fetch: CAS publication and cache ownership | `app/kbuild/mimamsa_kbuild/hf_fetch.py`, tests | S1 build-input inventory (`code:kbuild`), so every stage input digest from S1 on changes; no gate module changed |
| 25da1293 + reversal | Journey FIXTURE arrangement; driver-level override containment | `app/b1/build/fixture_miml.py`, `c16_s3c_restore.py`, `c16_cp1_slice.py`, `c16_s3_acceptance.py`; kbuild containment tests. The kbuild pin-override refusal added in 25da1293 was **reverted**: it broke 10 V3A-05 gate tests that rely on the pin override for synthetic real-layout builds. `miml_integration.py` is identical to 773a689f | Drivers only (`app/b1/build` is outside the kbuild inventory groups listed in §1? see the measured inventory in the build record); kbuild code is unchanged apart from tests |
| 974b1b2a | Activation journal: single-pass indexed validation | `app/b1/src/Mimamsa.Core/Activation/ActivationJournal.cs`, tests | Application (Core: activation tool and web host); kbuild inventory `code:b1_src` |
| 90c8bf10 | Web host Workstation GC | `app/b1/src/Mimamsa.Web/Mimamsa.Web.csproj` | Application (web host runtimeconfig); kbuild inventory `code:b1_src` |
| 817a0558 | C3 pin-aware regression | `legal_knowledge/audit_work/V3-C3/RECONCILE/c3_pin_check.py`, `test_c3_reconcile.py` | Test and audit tooling only; no product or build input |
| records | Producer records | `V3A_FIXES/SUCC_*.md` | none |
| CI | `c16-s3c-install.yml` FIXTURE label checks | workflow | CI only |

Not changed:
- importer, contract, schemas;
- disclosure gate modules (`tools/legal_audit`), signing, trust;
- corpus pins, spec and fetch plan.

## 2. Applicability by finding

| Finding | Codex disposition (61917672) | Successor effect | Re-verification needed |
|---|---|---|---|
| V3A-01, V3A-06, V3A-14 | Partial / component verified (image, mask fixtures; D-3 quarantine) | None: importer, gate and corpus unchanged | Earlier exact-pin fixture evidence still applies. The successor bundle's D-3 outputs should be diffed against 773a689f once built |
| V3A-02 | Partial (live activation, API, indexing, export remain) | Activation tool and web host changed (journal, GC) | Live activation and API verification on the successor application |
| V3A-03, V3A-04, V3A-07, V3A-10 | Partial / open (application-level restrictions, PDF completeness, statutory references) | None to the verified components | Application-level verification on the successor application |
| V3A-05 | Partial (signed-corpus S7/S8 verified) | S1 input digests change (`hf_fetch.py`); gate identity re-measured on the successor. **Producer finding:** `MIMAMSA_MIML_PIN` is accepted for DEVELOPMENT builds with a real pinned corpus source (gate design; use recorded as `pin_source` in the S0 attestation). Real Stage 1 builds are DEVELOPMENT-signed, so containment relies on the launchers and drivers; a kbuild refusal would need a decision on the 10 gate tests that depend on the override | Differential S7/S8 comparison of the successor build against 773a689f; Codex decision on the pin-override finding |
| V3A-08, V3A-15 | Component verified / verified | None | Earlier evidence still applies |
| V3A-09 | Residual retained (C3 cross-pin assertion) | Pin-aware split implemented as Codex proposed | Independent run of the historical and current-binding checks; the historical discrepancies keep their dispositions |
| V3A-11, V3A-12 | Partial | CAS publication now verified and coordinated (identity and collision; input lineage) | Independent review of `SUCC_CAS_PUBLICATION.md` and differential replay of the CAS tests and race probe |
| V3A-13 | Partial | None | Unchanged |
| V3A-16 | **Open** | Web host now Workstation GC; journal correction changes switch timing | Independent N200 controls on the successor (the producer's two N200 runs are BOUNDED); allocation attribution as before; N20 corpus run |

## 3. Earlier evidence that no longer represents the successor application

- Lifecycle timings and memory figures at 773a689f/612206fe describe the pre-correction application. They are retained
  as adverse and comparison evidence.
- The independent activation journey at 773a689f (1 passed) must be repeated on the successor application.

## 4. Outstanding requirements (not satisfiable by the producer alone)

- Independent assurance of all of the above.
- N20 corpus-scale lifecycle under the agreed resource conditions.
- Offline installation on an isolated Windows target.
- A reviewer-signed release test, which needs a reviewer key and procedure defined by Codex.
- Disposition of the `corpus_tree_sha256` cache-history field (resumed-reproduction finding).

Producer test results, journey results and the successor build record are appended in the handover.
