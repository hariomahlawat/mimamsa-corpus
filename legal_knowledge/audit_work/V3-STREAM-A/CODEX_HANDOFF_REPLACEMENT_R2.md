# Codex handoff: consolidated replacement r2 (2026-12-10)

For independent verification. Codex owns every disposition; nothing here is a closure or an acceptance.

## Pins

| What | Pin |
|---|---|
| Git, replacement r2 | `claude/v3-replacement-r2` `32703e75bf0a7de171e6067b64a1f1f988dd4ee0` |
| Git, base (replacement r1) | `305d045b2d6aeaccb3ed439bb43614dc03ccfec1` (see `CODEX_HANDOFF_REPLACEMENT_R1.md`) |
| HF `stream-a-mkr2` | `0be2b74d4dfaa6157e8109f9310854e63c035770` (unchanged since r1; D-3 generation `CG-20261209-streama-c14-ae63b116`, GENERATION.json `9fea65d72228baf17513c3edf5a345de16fdcd5ec4d9a6f8aea880a5931dc231`) |
| HF `main` | `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9` (unchanged) |
| MIML index pins (private store) | disclosure index manifest `aed37d25b4fc04f58244b3f9ae881d8e3b4e0c17a23e955588318c3660a71a52`; fingerprints manifest `940eb092293a9f115ae994198b402951e8e09bdafd6c38baeb26f989cc7cc8be` (both BUILT_BY_TOOL at `305d045b`) |
| Signed development release | none yet: built in window Stage 1 (`WINDOW_PLAN_STAGED_2026-12-10.md`) |

## What r2 adds (record: `V3_REPLACEMENT_R2_RECORD.md` in the r2 tree)

| Owner decision | Branch tip | Findings | Your adverse cases / what to check |
|---|---|---|---|
| B1, B8 | `71be4b34` | V3A-02, V3A-03 | conflicting v1 vs identity permission refused (`QUOTE_PERMISSION_CONFLICT`); UNDETERMINED / NOT_CHECKED / missing completeness refused (`SOURCE_COMPLETENESS_NOT_ESTABLISHED`); refusal order exposed as `SourceCompleteness.RefusalOrder`; altered `identities.jsonl` makes every identity signal UNKNOWN |
| B2 | `aaaa52b4` | V3A-14 (V3A-01/06) | SMask without /Matte refused (`SMASK_NOT_BOUND`), graphics-state soft masks refused (`GSTATE_SMASK_NOT_BOUND`); your `jpeg_mask()` cases unchanged; corpus population measured in Stage 1 |
| B3, C3 | `a2105256` | V3A-05 | committed pins; strict checks exit 0 on the real store; empty/wrong-index and canary refusals; previous indexes preserved |
| B4, C1, C2 | `a68a7368` | V3A-09 inputs | 19 MD5 mismatches all explained by India Code's per-download watermark; proposal (not applied) to treat U1 as a stated limitation, returning 16 rows to OBTAINED. **Your decision**, with B5 (GS-0209/0216 held) |
| B6 | `cfa448db` | build integrity (V3A-12 lineage) | application-release fingerprint; wwwroot detached from the corpus digest; boundary tests |
| B10 | `aa7a0f2d` | V3A-05 | narrowed `CommittedPin`: **independent verification requested by the owner** |
| B9 | `399de8b3` (on r1) | C4 builder guard | owner accepted the fail-closed fix |

## Regression on this host

kbuild 395 passed, 1 skipped; importer 479; MIML modules with the real store 45; .NET Release without a database:
742 passed, 116 failed, the failing set identical by test id to r1 on the same host. Database-backed HTTP tests not
run (test cluster down).

## Window

Stage 1 (producer: replacement signed development release) proposed for 2026-12-10 22:00 to 2026-12-11 03:30 IST.
Please run nothing heavy in that interval. Stage 2 (yours) proposed for 2026-12-11 22:00 to 2026-12-12 06:00 IST,
or the time you choose.
