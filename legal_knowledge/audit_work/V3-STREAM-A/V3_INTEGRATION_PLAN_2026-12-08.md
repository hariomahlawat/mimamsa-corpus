# Controlled integration of the five V3 engineering branches (plan, 2026-12-08)

Status: plan only. Integration starts after the corrected MKR-2 build is shown to reproduce byte for byte. The order
follows the owner direction of 2026-12-08: independent acceptance first, then controlled integration. Nothing here
merges into `main`. PR #101 stays unmerged, and the GitHub Actions upload gate (`docs/HF_SYNC_SAFEGUARD.md`) is
unchanged.

## The branches (all pushed; local equals remote)

Every branch is the shared base `5bdc8e68` (PR #77, contract 2.0 frozen) plus its own commits only.

| Branch | Tip | Own commits | Files changed from base | Areas |
|---|---|---|---|---|
| `claude/v3-c1-army-rules-2de9e7` (C1: Army Rules rule-level records) | `0f492fd0` | 4 | 234 | `legal_knowledge/audit_work` (231), `schema/section.schema.json`, `.gitattributes`, `tests/test_v3_c1_army_rule_records.py` |
| `claude/v3-c2-evidence-state-128f01` (C2/K: evidence states, candidate interfaces) | `f3e61bbe` | 2 | 38 | `legal_knowledge/audit_work` (37), `tests/test_legal_audit_v3_c2.py` |
| `claude/v3-c3-golden-coverage-cd1bb5` (C3: golden corpus coverage) | `f2680210` | 3 | 22 | `legal_knowledge/audit_work` |
| `claude/v3-c4-miml-store-1bf3aa` (C4/M1: MIML metadata, private store) | `065a5b93` | 4 | 16 | `tools/legal_audit`, `schema/miml`, `docs/architecture`, `legal_knowledge/audit_work` |
| `claude/v3-s1-retrieval-7beecd` (S1–S3: retrieval baseline, exact matching) | `611ddfc1` | 4 | 39 | `app/b1` (19), `legal_knowledge/audit_work` (20) |

Target: a new branch `claude/v3-integration`, cut from `claude/v3-streamA-exec` at the commit that holds the
reproducibility record. The exec branch is the base plus 262 commits (Stream A).

## Dry-run merge onto the exec branch (`git merge-tree`, no working-tree change)

| Branch | Result |
|---|---|
| C2, C3, C4 | clean |
| C1 | conflict in `.gitattributes` only |
| S1 | conflicts in `app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj`, `app/b1/src/Mimamsa.Hybrid/E5Embedder.cs`, `app/b1/src/Mimamsa.Web/Program.cs` |

## Sequence

1. **Precondition.** The reproducibility rebuild of `B-20261208-mkr2c-78d21136` is byte-identical: final manifest,
   all stage manifests and every bundle file.
2. **Independent acceptance per branch, before merging.** Codex reviews each branch against its own evidence, using
   the Codex review package for Stream A and each branch's report under `legal_knowledge/audit_work`. A branch with an
   open blocking finding is not merged.
3. **Merge order:**
   - C2, C3 and C4 (clean, documentation and tools);
   - C1 (resolve `.gitattributes` by keeping both sides' rules; check that no existing path's attributes change);
   - S1 (resolve the three .NET files by hand; the resolution is reviewed as its own commit).
   Each merge is a `--no-ff` merge commit naming the branch and tip.
4. **Gates after each merge:**
   - every Python suite the branch touches, and the kbuild, importer and contract suites;
   - `dotnet build` and the .NET tests after S1;
   - schema validation for C1's section schema;
   - C4's disclosure pre-commit check, which stays strict by owner decision.
   Any failure stops the sequence at that merge.
5. **After all five:**
   - a full kbuild suite run;
   - a fixture-site build;
   - a corrected-build S5–S9 rerun from the integration tip with `--from-stage`, to show that the integration changes no
     served count or verdict. If S1's `app/b1` changes alter a stage digest, that is expected and recorded, not hidden.
6. **Outcome.** The integration branch is pushed for owner review, with a record of:
   - the merges and conflict resolutions;
   - the test results;
   - the S5–S9 comparison.
   No merge into `main` and no production activation.

## Constraints carried forward

- No legal authority promotion.
- AUTH-LEDGER stays at v0.
- No protected holdout access.
- No relaxation of access restrictions.
- No modification of acceptance oracles.
- C3's acquisition package stays a proposal: integration does not authorise acquisition.
