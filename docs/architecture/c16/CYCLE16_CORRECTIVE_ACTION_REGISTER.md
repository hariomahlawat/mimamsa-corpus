# Cycle 16 consolidated corrective-action register

One row per finding identified during Cycle 16 Tranche B completion: Stage 4 integration, MKR-1 full-corpus construction, commissioning and testing. Findings from the independent review of #97 (consolidated Stages 1–3) and of the contract 2.1 additions (OG-6) are appended under §2 as they arrive.

**Columns.** Implementation closure means the fix is committed with a regression test and passing evidence. Independent acceptance is a separate column; it is never inferred from implementation closure.

Severity scale:
- **P1:** wrong result, or a safeguard bypassable.
- **P2:** a check could silently stop exercising what it claims to.
- **P3:** evidence quality or hygiene.
- **SRC:** a source-data defect, not a code defect.

## 1. Findings identified in this cycle (self-identified)

| ID | Severity | Component | Commit / file references | Root cause | Corrective implementation | Regression tests | Evidence of closure | Residual risk | Independent review |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S4-INT-01 | P2 | Offline test kit × site-side DELTA (`app/b1/build/c16_s3c_restore.py`) | Introduced by merging #98 (`ed23f96b`) with #100 (`532f2bd2`). Fixed in `f77c56c1`; G5 follow-up in `737f551f` | `export-media` copied only the FULL bundles. With `run --media`, `import_one` found no `delta` entry and silently fell back to FULL imports, so the offline-kit journey would stop exercising delta-applied generations | `export_media` copies each DELTA bundle together with its base and policy. `load_media` resolves them and **refuses** media that lack the G2, G3 and G5 deltas | `app/kbuild/tests/test_s4_integration_media.py` (resolves deltas; refuses media without them) | #101 CI 26/26 at `737f551f` (Linux and Windows); local kbuild 13/13 | An exported kit built before `f77c56c1` is refused, not misused. It must be re-exported | Pending (OG-6 / #101 review) |
| MKR1-J-01 | P2 | Acceptance journey graph control (`app/b1/tests/Mimamsa.Tests/Install/S3AcceptanceJourney.cs`) | Found in the first full-corpus commissioning run (55 checks passed before it). Fixed in `b793ac6c` | The "control" node for `GET /api/graph/node` was E1's **first** graph neighbour. At the 290 scale it happened to be shared. At full scale it was an unresolved reference attested only by E1. The application correctly withheld it (404) after E1's withdrawal, so the test's control assumption, not the product, was wrong | The control is now a neighbour connected to a node other than E1's or E2's. A neighbour attested only through E1 becomes an extra **Withheld** subject ("E1-only neighbour"), so the observed fail-closed behaviour is asserted from now on. No product change | The journey itself (fixture and real journeys in CI; the full-corpus run) | Full-corpus commissioning 124/124 (`COMMISSION_JOURNEY.json`); #101 CI 26/26 at `eb3fb565` | None known. The selection loop is bounded (25 neighbours) | Pending |
| MKR1-CFG-01 | P2 | Hash-pinned fetch plans (`.gitattributes`) | Fixed in `a7368f60` | `app/kbuild/specs/*.fetch.json` are pinned by sha256 in their specs (`config_sha256`), but were not marked `-text`. With `core.autocrlf=true` a Windows checkout could rewrite LF to CRLF and break the pinned hash. This is the same hazard as `config/restricted_material.json`, which was already protected | `app/kbuild/specs/*.fetch.json` and `*.sample.json` marked `-text` | `git ls-files --eol` shows `i/lf w/lf attr/-text` for every plan; the pinned plan still hashes to `d4b30c9c…` | Build dry runs with the pinned specs: `spec_issues` empty | Other hash-pinned inputs outside these patterns are not yet audited | Pending |
| MKR1-SRC-01 | SRC | Canonical corpus @ `f8a46dfa`: 12 preserved originals | Detected by build 1, S2 (`PDF_UNOPENABLE`). Record: `app/b1/evidence/c16_mkr1/UNOPENABLE_ORIGINALS.json` | All 12 are truncated at acquisition: no `%%EOF` trailer, PDFium reports a data-format error, and sha256 equals the canonical metadata. The metadata-only dry run cannot detect this | Excluded from MKR-1 as `EXCLUDED_SOURCE_DEFECT` and accounted in the outcome register. Originals unchanged. No re-acquisition (needs owner approval) | Outcome register checks: every selected document has one outcome; none missing; none unselected | `OUTCOME_REGISTER.json`, `ok: true` | 545 pages of Delhi High Court material are absent until re-acquired. The same defect class may exist in material not yet built | n/a (data) |
| MKR1-OBS-01 | P3 | S9 evidence label (`app/kbuild/mimamsa_kbuild/stages.py`, S9 `VERIFY.json` `acceptance_level`) | Observed in build 1 | The S9 label is a constant reading "REAL-SAMPLE … neither fixture nor actual full-corpus acceptance". The level is mislabelled for a full-corpus build, although the substance (no acceptance claimed) is right | **Not changed in MKR-1**: changing build code would change the byte-reproduced release. The MKR-1 evidence records the level as FULL-CORPUS development build. To be fixed for the next release spec | — | — | Readers of `VERIFY.json` alone may under-read the level | Pending |
| MKR1-EVL-01 | P3 | Evidence labels of the real-run drivers (`c16_s3_acceptance.py`, `S3AcceptanceJourney.cs`, `c16_s4_delta.py`) | Fixed in `b793ac6c` (journey and acceptance); the `c16_s4_delta.py` part is uncommitted at the time of writing | Labels were hard-coded "REAL-SAMPLE 290" | Optional `--level` (driver) / `acceptance_level` (context); defaults unchanged | CI 26/26 | `COMMISSION_JOURNEY.json` level FULL-CORPUS | — | Pending |

## 2. Independent review findings

| Review | Scope | Status |
| --- | --- | --- |
| #97 (consolidated Stages 1–3, head `fa69e18b`) | ChatGPT independent review requested by the owner | **Awaiting findings.** Stage 4 integration and MKR-1 continued in parallel, as authorised. Any material defect affecting the full build suspends the affected path; it is then corrected and the relevant evidence revalidated |
| OG-6: contract 2.1 additions (B04 §6 item 11, B06 PREPARE, `C16_LOCALLY_EXCLUDED_AT_SERVING`, `base_manifest_sha256` and fetch-plan field, C21 pooling extension proposal) | Independent review before final acceptance | **Awaiting review** |

## 3. What this register is not

It does not record legal approval, production approval, gate closure or merge authorisation. Every FG gate in `app/kbuild/config/GATE_STATUS.json` stays OPEN.
