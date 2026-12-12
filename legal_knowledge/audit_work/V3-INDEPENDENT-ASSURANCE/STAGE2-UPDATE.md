# V3 Stage 2 independent assurance update

12 December 2026. **Comprehensive acceptance withheld.** This update records independent verification and outstanding dispositions. The producer release and original evidence remain preserved.

## Exact candidate and verified evidence

- Stage 1 Git pin `773a689f7b8efe51a430b5c744646ba296e99ea2`. Producer closure register `2889066d4671e328f587e0f77787725dead2d2e8`. Development candidate `R16-mkr2e-0be2b74d-20261210-21a0f1bb`.
- Independently verified the development signature, 22,484 signed bundle files, and 19 returned evidence checksums. Signed SHA256SUMS digest `9cc0e5a49fef7e552d89a23dc51c18d6263c1f09b4f6068bbded01beb16bfd3e`. Production trust refuses the development signature. The producer's S9 disposition is SG-5 real-sample.
- Independently checked all ten stage manifests, the exact spec and fetch-plan hashes, the three producer-generation pins, S0 binding, and byte-identical S2 and signing-time reconciliation. S7 accounted for 22,472 byte-identical S4 outputs and 13 declared S8-only files. Gate 5 S8 passed with complete coverage, zero findings and no pin drift.
- For the 113 D-3 changes, the signed bundle and delivered reference site agree with the effective G06 receipt for all 102 served copies. The other 11 were explicitly quarantined for contradicted empty inline-image claims. The positive and valid-signature substitution controls passed in four importer and six build tests. Independent live application activation and API verification remain pending.

## V3A-16 remains open

Independent synthetic fixture runs at B7 harness pin `612206feb694e2150bdaeff6639a4fbc5539ee47` used separate reviewer roots and disposable loopback databases. All three completed 200/200 with no hard failures or unknown-generation responses.

| Run | Private MiB per switch | Native estimate MiB per switch | Harness verdict |
| --- | ---: | ---: | --- |
| Release, counters enabled | 0.035803 | -0.013522 | BOUNDED |
| Release, counters disabled | 0.189839 | 0.016329 | GROWING |
| Debug, counters disabled | 0.072113 | -0.005352 | GROWING |

The existing private-memory limit is 0.05 MiB per switch. In the adverse Release run, GC committed grew 0.173509 MiB per switch, while measured live GC heap size grew 0.003334. Independent parsing of the two retained synthetic memory maps showed 39.047 MiB more committed private memory, 0.984 MiB more committed mapped memory and unchanged committed image memory from switch 40 to 200. These measurements do not establish allocation-stack causation.

The initial dump analyzers lacked the required memory-region service or matching symbols. A second CDB analysis of the same isolated synthetic dumps verified the matching Microsoft public ntdll PDB and produced both address summaries. Total committed memory rose about 40.03 MiB. CDB reported the same rounded Windows heap reservation of 32.172 MiB at both points. This is consistent with the independent region comparison. No live instrumentation or rerun was needed. Raw dumps, full logs, keys and restricted material are retained locally.

## Canonical dispositions

| Finding | Independent disposition |
| --- | --- |
| V3A-01 | Partial. Exact-pin image fixture coverage passed and 11 actual D-3 copies were quarantined. Real-corpus empty-declaration audit remains. |
| V3A-02 | Partial. Signed bundle and delivered reference site read-back passed. Independent live activation, API, indexing and export evidence remains. |
| V3A-03 | Partial. Recovery-link evidence preserved. Live completeness, citation, quotation and export restrictions remain to verify. |
| V3A-04 | Component verified. C2 fixtures passed, including the absent-target adverse case. Application-level export remains to verify. |
| V3A-05 | Partial. Signed-corpus S7 and S8 evidence verified. Repository and downstream application and publication dispositions remain separate and open. |
| V3A-06 | Partial. Exact-pin image occurrence fixtures passed. Independent broad render and real-corpus coverage remain. |
| V3A-07 | Open. Preserved adverse PDF completeness cases require differential replay through the application. |
| V3A-08 | Component verified. Corrected schema and fixture parity passed, including C2 schema and export suite results of 42 tests and 200 subtests. |
| V3A-09 | Residual retained. C3 snapshot assertion explained by historical versus current input pins. See the separate pin-aware proposal. Historical source discrepancies retain their dispositions. |
| V3A-10 | Open. Independent replay of mandatory statutory reference and provenance cases remains. |
| V3A-11 | Partial. Existing binary pinning evidence preserved. Identity, omission and collision conditions remain. |
| V3A-12 | Partial. PDF runtime cases and exact input lineage verified. Portable enforcement and production-equivalent evidence remain. |
| V3A-13 | Partial. Eleven focused resource diagnostic cases passed. Actual constrained helper and integrated refusal remain. |
| V3A-14 | Component verified. Exact-pin mask fixture behavior passed. Real-corpus policy depends on the remaining occurrence audit. |
| V3A-15 | Verified for the delivered transport. All three actual pinned receipt archives independently repacked byte-identically as canonical USTAR. |
| V3A-16 | **OPEN.** Two independent N200 controls exceeded the private-memory slope limit. Allocation-level attribution and N20 corpus verification remain. |

An exact-pin database-backed activation journey passed independently against disposable databases on a dedicated loopback PostgreSQL instance (1 passed, 33 seconds). The scoped resource and exclusivity check measured 4.19 GiB available.

Fresh-cache reproduction and equivalence, offline installation, the full database-backed regression and remaining activation and recovery journeys, and N20 remain pending. The immediate host check measured 4.11 GiB available, below the 6 GiB reproduction floor and the mandatory 8 GiB corpus floor. Offline installation requires a dedicated isolated Windows target. These execution gates are independent of the allocation-attribution investigation.
