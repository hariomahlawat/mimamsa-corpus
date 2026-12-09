# V3A fix: BUILD_INPUT_INVENTORY

Status: fix and evidence for independent rerun. This record does not close any finding; Codex keeps the rerun and the
closure disposition.

| Item | Value |
| --- | --- |
| Finding | Owner directive from the S5-S9 verification of `eb33cf5b`. The kbuild S1 `INVENTORY.json` code inputs `code:b1_core` and `code:b1_hybrid` hashed only `*.cs`. As a result the embedded `Search/Data/military_glossary.v1.json`, the csproj files and other functional inputs were not S1 inputs. No V3A-01..16 ID covers this. It touches V3A-12's "capture full input lineage (including CRLF policy)" only for kbuild code inputs, and this fix does not claim to address V3A-12. |
| Base | `eb33cf5b` (`claude/v3-integration`) |
| Branch | `claude/v3-build-input-inventory` |
| Commit(s) | see the coordinator report (the commit that adds this file) |

## 1. How the inputs were enumerated (reproducible)

1. **Python import closure.** Import every `mimamsa_kbuild` module except `__main__`, every `mimamsa_importer` and
   `mimamsa_contract` submodule (`pkgutil.walk_packages`), and the S2 conversion module through
   `real_corpus._build_sample()`. Then list every `sys.modules` file under the repository. The result at the base was
   `app/kbuild/mimamsa_kbuild` (21), `app/contract/mimamsa_contract` (+`c16`) (30), `app/importer/mimamsa_importer` (10),
   `app/b1/build/build_sample.py` and `scripts/restricted_material.py`. The last two were **not** inputs before.
   This check is now the test `test_python_import_closure_of_the_build_is_covered`.
2. **MSBuild evaluation.** For every project under the roots, run `dotnet msbuild <proj> -getItem:Compile -getItem:EmbeddedResource
   -getItem:Content -getItem:None -getProperty:MSBuildAllProjects`. Core consumes 80 Compile items, 1 EmbeddedResource
   (the glossary) and 1 None item. Web consumes 13 Content items (wwwroot). No project item lies outside its project
   directory, and the only repository import is the project file itself. There is no Directory.Build.*,
   Directory.Packages.props, global.json or NuGet.Config in the repository or in any ancestor directory. This check is
   now the test `test_msbuild_evaluated_items_of_every_project_are_covered`, which needs the .NET SDK.
3. **Code that opens files.** Repository paths in kbuild were found with `grep -n "REPO\b|REPO /|KBUILD_DIR|__file__|parents\["`
   over kbuild, contract, importer, build_sample and restricted_material. Beyond the existing `LOCAL_INPUTS` and
   `CONVERSION_LOCAL_INPUTS`, the stages read `app/kbuild/schemas/PRODUCER_CLASSIFICATION_SUPPLEMENT_SCHEMA.json` (S2
   reprojection; not an input before) and `app/contract/schemas/**` (covered before).
   A grep of the C# file-opening code (`File.Read*`, `GetManifestResourceStream`, `FileStream`) shows that Core, Hybrid
   and Web read only site or model data at run time, with one exception: the embedded glossary. Model, tokenizer and
   vocabulary files live outside the repository. They are pinned by SHA-256 in the spec (`inputs.models`) and at run
   time (MODEL_EVIDENCE `embedder_identity`). The repository model pins are `app/b1/hybrid/MODEL_MANIFEST.json` and
   `manifests/*.json`.
4. **Build scripts.** `cli.build_accel` and `verify.build_verify_tool` run `dotnet build` on KBuildAccel and KBuildVerify,
   which reference Mimamsa.Core and Mimamsa.Hybrid. S5 and S9 run `mimamsa_importer` in the same process.

## 2. What changed

- New `app/kbuild/mimamsa_kbuild/build_inputs.py` sets a **generic rule** in place of the hand list. Each input group is a
  root directory or a single file. Every file under a root is an input, read from the working tree (tracked or not,
  because that is what `dotnet build` and Python consume). Two kinds of file are skipped: generated artefacts (`bin`,
  `obj`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.vs`, `.idea`, `node_modules`, `TestResults`,
  `*.pyc`, `*.pyo`) and each group's **reviewed exclusions**, each recorded with its reason in code:

  | Group | Root | Reviewed exclusions |
  | --- | --- | --- |
  | `code:kbuild` | `app/kbuild` | `tests/`, `bench/`, `specs/` (spec and fetch plan pinned separately: S0 spec_sha256, S1 fetch_plan.sha256), `README.md`, `.gitignore`, `.gitattributes` |
  | `code:contract` | `app/contract` | `tests/`, `README.md` |
  | `code:importer` | `app/importer` | `tests/`, `README.md`, `RESULTS_DA.md` |
  | `code:b1_src` | `app/b1/src` (Core incl. glossary and csproj, Hybrid, Web incl. wwwroot, Activation) | none |
  | `code:b1_build_sample` | `app/b1/build/build_sample.py` | n/a |
  | `code:restricted_material_tool` | `scripts/restricted_material.py` | n/a |
  | `model:b1_hybrid` | `app/b1/hybrid` (MODEL_MANIFEST.json, manifests/, tokenizer/vector reference tools) | `*.md` |
  | `msbuild_implicit:<rel>` | any Directory.Build.props/targets/rsp, Directory.Packages.props, Directory.Solution.*, global.json or NuGet.Config found from any .NET project directory upward | n/a |

- **Fail closed** (`BuildRefused` at S1):
  - `BUILD_INPUT_MISSING`: a missing root, single-file input or REQUIRED file. The REQUIRED files are the glossary, the
    Core, Hybrid, KBuildAccel and KBuildVerify csproj files, accel/verify `Program.cs`, the kbuild stage code, the
    reprojection schema, `build_spec.py`, `schemas/`, the importer package and `MODEL_MANIFEST.json`.
  - `BUILD_INPUT_UNDECLARED`: a .NET project item, `Import` or `ProjectReference` that resolves outside every declared
    root, into a reviewed exclusion, or through an MSBuild property (`$(...)`), which cannot be pinned. The same code
    covers an unparseable project file and an implicit MSBuild/NuGet/SDK file **above** the repository.
- Content hashing: text (no NUL byte) is hashed with CRLF converted to LF, so the digest does not depend on the
  checkout. Binary content is hashed raw. Previously everything was CRLF-normalised.
- `INVENTORY.json` gains `code_input_rule`, which records the rule itself. Each `code_inputs` entry now holds `name`, `path`,
  `kind`, `consumers` (the stages or runtime that use it), `excluded` patterns, `excluded_files` count, `files`,
  `sha256` and per-file `entries`. The per-file entries show which file changed.
- `stages.py`: `CODE_INPUTS` and `_code_digest` were removed. `collect_inventory` calls `build_inputs.code_inventory(INPUT_REPO)`.
  `INPUT_REPO` (default `REPO`) is also used for `LOCAL_INPUTS`, so that tests can point the inventory at a mutated copy.
- `app/kbuild/README.md` S1 row updated.

**Stage attribution (design decision).** Every repository input goes into the **S1** inventory. S1 is the stage that
takes the inventory, and the contract 2.1 chain (`input_digest = H(spec_sha256, stage, previous output_digest)`) has
no per-stage input slot. So a change to any input:
- changes the S1 output digest;
- fails the S1 freshness check (`s1_fresh`);
- makes the resume rule re-run S1..S9 while reusing S0. S0's digests and S1's input digest stay unchanged by design.

The `consumers` field records which later stage actually reads each group. Examples: the glossary is consumed by S6
(KBuildAccel links Core) and by S6/S9 (KBuildVerify links Core and Hybrid). That field prepares for a finer rule, but
the rule is not finer yet. Downstream input digests follow upstream **outputs**. A stage whose outputs an input does not
change passes on an unchanged digest: S2 → S3 for a glossary change. The stages still re-run, because the decision is
taken at S1.

**Deliberately not changed:**
- The contract 2.1 build_spec digest chain.
- The resume rule.
- Existing build trees and records.
- `LOCAL_INPUTS` semantics.
- Model files outside the repository, which remain pinned through the spec and model evidence.

**Retrieval runtime decision.** Mimamsa.Web (including wwwroot) and Mimamsa.Activation are fingerprinted per the owner
directive ("every functional retrieval input"), although no kbuild stage executes them. As a consequence, a Web or UI
edit makes a resumed corpus build re-run from S1. If the owner prefers otherwise, they can be moved to the reviewed
exclusion list with that decision recorded.

## 3. Tests

Command (from the repository root; `--basetemp` outside the repository):

```
<venv>\python.exe -I -m pytest app/kbuild/tests/test_build_inputs.py app/kbuild/tests/test_kbuild.py -q --basetemp <SCRATCH>/pt-all -p no:cacheprovider
```

Results on the branch: **142 passed** in 533 s (`test_build_inputs.py` 102, `test_kbuild.py` 40), .NET SDK 10.0.402
present. I also ran the remaining kbuild test files on the branch: `pytest app/kbuild/tests --ignore
test_build_inputs.py --ignore test_kbuild.py` gave **152 passed** in 390 s. That makes 294 kbuild tests passing in
total, with no regression.

`test_build_inputs.py` contents:

**Adverse case of the finding.** `test_finding_reproduced_the_old_hand_list_missed_the_glossary_and_csproj`
re-implements the eb33cf5b rule. It shows that a glossary and csproj mutation leaves that rule's digest unchanged, and
that the new `code:b1_src` digest changes.

**Positive tests (input classes, 30).** In `test_one_byte_mutation_changes_exactly_its_group`, a one-byte change
(XML-safe for project files) changes exactly the expected group and exactly the expected entry. Each class is also
tested in `test_each_input_class_mutation_reruns_from_s1`, where the resume plan on the CP-1 fixture build becomes
S1..S9. The classes:
- **Embedded resource:** search glossary.
- **Project files:** Core, Hybrid, Activation, KBuildAccel and KBuildVerify csproj.
- **C# (Core):** query parser, provision segmenter tables, glossary loader.
- **C# (Hybrid):** tokenizer/embedder.
- **Web:** Web host, retrieval UI JS asset.
- **kbuild:** stage code, the input rule itself, accel/verify C#, reprojection schema, page-rederive and release-defaults config.
- **Contract:** Python, schema, allowlist fixture, requirements.
- **Importer:** Python, requirements.
- **S2 and helpers:** S2 conversion `build_sample.py`, `restricted_material.py`.
- **Model pins:** model manifest, candidate model manifest, tokenizer reference tool.

**Other positive tests.**
- A new untracked lexicon file under Core is an input, and so is the deletion of a source file.
- Binary inputs are hashed raw.
- Implicit `Directory.Build.props` at `app/b1/src`, `app` and the repository root becomes an input group, and its mutation changes it.
- Cross-root `ProjectReference`s are accepted.
- Faithful copy: identical inventory, and the resume plan reuses every stage.
- Python import closure and MSBuild-evaluated items are covered.
- **End to end (glossary only):**
  - S0 is reused and its manifest is identical.
  - S1 re-runs with the same input digest and a new output digest.
  - S2's input digest changes, and S1..S9 all re-run.
  - Every later input digest follows the previous output digest, and the chain is valid.
  - `INVENTORY.json` differs only in `code_inputs`, and there only in `code:b1_src`.
  - A second run reuses all stages.

**Negative tests (fail closed).**
- A missing glossary, Core csproj, KBuildVerify csproj, `build_sample.py`, `MODEL_MANIFEST.json` or the whole
  `app/b1/hybrid` root gives `BUILD_INPUT_MISSING` at S1.
- A missing glossary in a resumed real run: the plan becomes S1..S9 and the build is refused at S1 with
  `BUILD_INPUT_MISSING`.
- Each of the following gives `BUILD_INPUT_UNDECLARED`:
  - a project `EmbeddedResource` outside the roots;
  - a property-built path `$(SolutionDir)`;
  - a `None` item pointing into `app/kbuild/tests/`;
  - an `Import` outside the repository;
  - `nuget.config` above the repository.

**Designed non-changes.** Mutations of the 8 reviewed-excluded files (kbuild tests/README/specs/bench, contract
tests/README, importer README, hybrid procedure doc) leave the inventory unchanged and the plan reuses every stage.
Build artefacts (`obj`, `bin`, `__pycache__`, `*.pyc`) and CRLF/LF-only changes of text inputs leave the inventory unchanged.

**Pre-existing state on the base.** `test_kbuild.py` on an export of `eb33cf5b` (`git archive eb33cf5b app config
scripts docs`) gives 40 passed in 166 s. No pre-existing failure.

## 4. Effect on existing build records

- The S1 `INVENTORY.json` has a new shape (`code_input_rule`, new group names and fields) and covers more files. Every
  existing build will therefore have a **different S1 output digest** under this code, and so will its S2..S9 chain.
  This includes `corrected-r3` (`<BUILD>/corrected-r3/build/B-20261208-mkr2c-78d21136`), `corrected-rebuild` and the
  CP-1 fixture builds. A resume of one of these trees with this code would fail `s1_fresh` and re-run S1..S9. For
  `corrected-r3`, the committed `RUN_mkr2c-full-r3.json` records S1 at about 797 s and the whole build at several
  hours. **The existing trees and records were not modified.** They remain valid records of what they hashed, but their
  S1 digests do **not** prove which glossary, csproj, wwwroot, reprojection schema, `build_sample.py` or
  `restricted_material.py` content was in effect. The `inputs.git` commits in `mkr2c-78d21136.spec.json` are
  descriptive (CP-1 stack, receipts, route-B tool), not the build's working tree. For those records, that content
  can only be established from the commit the build was run at (`RUN_*.json`), not from the inventory.
- The `corrected-r3` tree itself was not located on this machine (its `<BUILD>` root was not found under `E:\` or
  `C:\Mimamsa-Scratch`), so the digest difference is stated from the format change. It was not recomputed against
  that tree. Codex or the coordinator can confirm this read-only by comparing that tree's `S1/INVENTORY.json`
  `code_inputs` with `build_inputs.code_inventory(<REPO>)`. The resume plan (`engine.plan`, as used by the CLI dry
  run) would be expected to list S1..S9. I have not run that against the tree.

## 5. Residual limits and open items

1. **Tool binaries are not hashed.** `KBuildAccel.dll` and `KBuildVerify.dll`, whether passed by `--accel-tool` or
   `MIMAMSA_KBUILD_ACCEL`, are fingerprinted by their sources only. A stale prebuilt DLL built from older sources
   (for example, before a glossary edit) would go undetected. Recommendation: build the tools from the inventoried
   sources inside S1, or record their SHA-256 together with a source-digest stamp. Path-dependent build output must be
   handled first.
2. **External toolchain and packages are not pinned:**
   - .NET SDK version (there is no global.json);
   - NuGet transitive resolution (there is no packages.lock.json);
   - user- and machine-level NuGet.Config (`%APPDATA%`), which is outside the ancestor walk;
   - Python third-party versions (only `requirements.txt` content is hashed, not the installed environment);
   - zlib, PyMuPDF and similar runtimes (see V3A-12).
3. **Text normalisation.** For a text file, a change consisting only of CRLF↔LF is invisible by design. For a text
   resource where the line-ending bytes themselves matter, that would be a residual. No such input is known: the
   glossary is JSON.
4. **Finer resume.** Per-stage input attribution would need a contract change (a per-stage input slot) and is not
   done. Every repository change re-runs from S1. This is conservative, and it is costly at corpus scale.
5. **Run-time-only retrieval inputs.** Web and Activation are included (see section 2). The owner may move them to a
   reviewed exclusion.
6. **Heavy verification remaining.** No full corpus build was run. Confirming at corpus scale would mean a dry run of
   the `mkr2c-78d21136` spec against `corrected-r3`, which is read-only and costs an S1 offline re-hash of the fetch
   cache (several minutes and about 2.3 GB read). A full S1..S9 rebuild would take hours and must be coordinated with Codex.
