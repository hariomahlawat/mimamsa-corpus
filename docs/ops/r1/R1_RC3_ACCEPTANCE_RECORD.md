# R1 RC-3 technical acceptance: closing record (15 Dec 2026)

**RC-3 is a conditionally accepted technical baseline. It is not an operational release.** The technical acceptance
phase is concluded. Production signing and operational commissioning remain **on HOLD**. Nothing here authorises
signing, deployment, activation, a merge to `main`, or presenting the material as legally authoritative.

## Accepted identities

| Component | Identity |
| --- | --- |
| Application | tag `r1-rc3-app` → `13767a33acf8ccc908243781e2d99e468c47623c` |
| Corpus build specification | tag `r1-rc3-corpus` → `31f964922727050ca81df5862079c9e328eff1b5`; generation `R16-mkr2g-0be2b74d-20261215-21b41146` |
| Offline package | `pkg-13767a33`: 339 files, `SHA256SUMS` sha256 `410dd38d6db66add755608c2703076aa23b5680919cc720e3ca8178b68531178`, read-only |
| Signed corpus bundle (development key) | manifest sha256 `8272975eed6202dd0a9f5802809ecc0276ab2f8269f553749a9c3101cce2c9da` (22,048 entries) |
| Release-media companions, kept beside the package and bound to it | `MEDIA_INVENTORY.json` `f6b17049160961a0c7f8d2544f2137f00f79cea4d0d9485d6151dca528ac5162`, `THIRD_PARTY_NOTICES.md` `77ee544305d1feaf643f009168c9f2e012b08b9b624d62e9dd75d765a6f9519e`, `SHA256SUMS` `36684a5291be22785ee48f7d7604e5776aef3bbbd97cfd62c962439785da0fd0` |

## Independent acceptance trail (Codex, branch `codex/v3-independent-assurance`)

| Commit | Record | Disposition |
| --- | --- | --- |
| `d484e3f4` | `R1-RC3-INDEPENDENT-ACCEPTANCE-2026-12-15.md` | **ACCEPT WITH CONDITIONS** for the frozen technical candidate; operational commissioning withheld |
| `5bbbb973` | `R1-RC3-MEDIA-DIFFERENTIAL-2026-12-15.md` | Condition 1 open: F1 licence notices, F2 Visual C++ prerequisite, F3 output isolation |
| `7f313ca8` | `R1-RC3-MEDIA-CLOSURE-REVIEW-2026-12-15.md` | F1 and F2 closed; F3 open (temporary-output aliasing) |
| `ccbe356c` | `R1-RC3-MEDIA-F3-CLOSURE-2026-12-15.md` | **F3 closed. Condition 1 is satisfied apart from signing** |

The producer responses are in `R1_RELEASE_MEDIA_ACCEPTANCE.md`. Codex's independent product evaluation (Fable) is
recorded in `R1_DEFECT_REGISTER.md` and in `R1_CODEX_HANDOVER.md` §2.

## Conditions

| # | Condition (from `d484e3f4`) | Status |
| --- | --- | --- |
| 1 | Release-media acceptance: opaque-unit inventory, third-party notices, model provenance kept with the media, SC-4 count | **SATISFIED apart from signing** (`ccbe356c`). The companion hashes must be bound to the signed media when signing is authorised. The ONNX weight is disposed by authenticated provenance, and the residue scan still records `NOT_SCANNED_TOO_LARGE`, which is not a content-scan PASS |
| 2 | Isolated Windows qualification (DQ-1): service identities, ACL and firewall, filled-volume and isolation preflight, backup and actual offline restore, exclusion and rollback under production trust, restart and resources. **This now also covers the host prerequisites:** .NET and ASP.NET Core x64 runtimes, Visual C++ v14 x64 runtime, UCRT | **OPEN.** Needs a separate host, which the owner does not have; must not run on the development machine |
| 3 | Restricted operating profile: Windows only, offline, restricted activation with a restart after each change, Workstation GC, synthesis off, no development trust or development-signed releases on the operational host | **OPEN.** Confirm at installation. V3A-16 and the P1 extended soak are not qualified |
| 4 | Owner authorisation to sign, deploy and activate | **OPEN / HOLD** |

## Limits that stay attached to this baseline

- **Research use only.** Exact-span agreement is textual fidelity, not legal correctness or authority. AUTH-LEDGER is
  v0.
- **Research quality is uneven.** Cross-instrument, historical and situational questions are weak. Keep the
  limitation visible at the point of use.
- **SC-4 is evidence about the file carrier, not legal authentication.** 516 register entries, of which 495 meet the
  quotation policy.
- **Concurrent retargeting of the media tool's output directory** is outside the F3 closure. Generate companions only
  into a reviewer-controlled directory, with the package read-only.

## Next

- **Repository consolidation:** `release/r1-integration` → `main` by pull request. This needs owner authorisation.
- **R1.1 work** follows `R1_1_IMPROVEMENT_REGISTER.md`.
- **Signing, DQ-1 and commissioning** wait for the owner.
