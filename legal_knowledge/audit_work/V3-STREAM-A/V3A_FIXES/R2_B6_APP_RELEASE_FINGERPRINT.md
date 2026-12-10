# R2-B6: application-release fingerprint and the corpus-build dependency boundary

Status: producer fix and evidence for independent rerun. This record closes nothing; the closure disposition stays
with Codex and the coordinator.

| Item | Value |
| --- | --- |
| Owner decision | B6 (2026-12-10): "Bind Web/wwwroot and other application assets to a separate application-release fingerprint. Include them in corpus-build fingerprints wherever they influence corpus construction or derived outputs. Document the dependency boundary." |
| Open item answered | `BUILD_INPUT_INVENTORY.md` section 5 item 5 and the closure-register row 3 open item ("owner choice whether Web/wwwroot should invalidate corpus builds") |
| Base | `305d045b` (`claude/v3-replacement-r1`) |
| Branch | `claude/v3-r2-b6-app-fingerprint` |
| Commit(s) | see the coordinator report (the commit that adds this file) |

## 1. Starting state (correction to the package brief)

The brief said Web/wwwroot was outside the corpus-build (S1) digest. At the base this is **not** the case. The
group `code:b1_src` (root `app/b1/src`) had **no** exclusion. It hashed all 128 files under it, including the 14
static UI files in `Mimamsa.Web/wwwroot` and, if present, an untracked vendored PDF.js under `wwwroot/vendor`.
`BUILD_INPUT_INVENTORY.md` section 2 states this ("Web incl. wwwroot"). `test_build_inputs.py` asserted it
(`web_asset:retrieval_ui`: a `research.js` change re-runs S1..S9).
Consequence: implementing B6 removes wwwroot from the corpus digest, so the corpus `code:b1_src` group digest changes
(section 5).

## 2. Which application assets influence corpus construction (read from code)

I found these by reading the build code. I did not assume them.

- **.NET tools run by build stages.** `KBuildAccel.csproj` (S6) references only `Mimamsa.Core`.
  `KBuildVerify.csproj` (S6 vectors, S9 checks) references `Mimamsa.Core` and `Mimamsa.Hybrid`. Core and Hybrid
  reference nothing in Web or Activation. The ProjectReference closure of the kbuild tools is therefore
  {KBuildAccel, KBuildVerify, Core, Hybrid}; the test `test_kbuild_tool_closure_is_core_and_hybrid_only` checks this.
- **Python stages and tools.** I searched `mimamsa_kbuild`, `mimamsa_contract`, `mimamsa_importer`,
  `build_sample.py`, `restricted_material.py`, the `miml_*` gate family, kbuild `config/` and `schemas/` for
  application paths: `wwwroot`, `Mimamsa.Web`, `Mimamsa.Activation`, `app/design`, `b1/web`, `installer`, `.slnx`,
  token and keymap file names, and path-join forms.
  - The only build-executed reference is the docstring of `mimamsa_importer.importer.cite()`. It names
    `app/design/policies/citation_resolution.json` as the policy implemented; the file is not opened.
  - `population.py` reads `app/b1/sample` and `app/b1/evidence`. It is a CLI dry-run helper, not a stage, and those
    files are not application assets.
- **Core C# comments.** Two Core files mention `app/design` in header comments: `Citation/Citations.cs` (the
  citation policy) and `Search/Query.cs` (design document 03). Neither opens the file.
- **Web runtime configuration.** No file is opened at run time from the repository. There is no `appsettings*.json`.
  The host serves `wwwroot` (Environment.WebRootPath) from the published application folder.

**Result.** No application-only asset influences corpus construction or derived outputs. The application code that
does influence them is `Mimamsa.Core` (including the embedded search glossary) and `Mimamsa.Hybrid`. Both already
were, and remain, corpus-build inputs. The boundary test (section 4) fails if a build stage starts to read an
application-only path.

## 3. What changed

- **New `app/b1/build/app_release.py`: the application-release fingerprint.**
  - Format `mimamsa-application-release-fingerprint/1`, rule `mimamsa-app-release-fingerprint/1`.
  - It reuses the corpus-inventory rule from `build_inputs.py`:
    - every file under a declared root, read from the working tree;
    - generated artefacts excluded (`bin`, `obj`, `node_modules`, `__pycache__`, ...), plus reviewed exclusions;
    - text hashed LF-normalised;
    - MSBuild implicit files from any project directory upward become groups, and are refused above the repository;
    - project items outside the roots, into an exclusion or built from `$(...)` are refused.
  - It fails closed with `APP_INPUT_MISSING`, `APP_INPUT_UNDECLARED` and `APP_INPUT_UNCLASSIFIED` (a file with no
    boundary class).
  - It sits **outside** every corpus-build root on purpose. Editing it, or any application-only asset, cannot change
    a corpus digest.
  - Groups:

    | Group | Root | Reviewed exclusions | Required (fail closed) |
    | --- | --- | --- | --- |
    | `app:b1_src` | `app/b1/src`: Core, Hybrid, Web (C#, csproj, wwwroot incl. vendored PDF.js if present), Activation | artefacts only | Web csproj, Program.cs, wwwroot index.html, app.css, tokens.css; Activation csproj, Program.cs; Core and Hybrid csproj |
    | `app:b1_solution` | `app/b1/Mimamsa.B1.slnx` (file) | n/a | the file |
    | `app:web_tooling` | `app/b1/web` (gen_tokens.py, vendor.mjs, package.json, package-lock.json) | `node_modules` (artefact) | all four |
    | `app:design_sources` | `app/design` (design tokens, keymap, reserved keys, client and citation policies) | `*.md` (documentation), `tests/` | `tokens/design-tokens.json` |
    | `app:installer` | `app/installer` (installer and offline-kit runner scripts) | none | Install-MimamsaDev.ps1, Invoke-MimamsaOfflineKit.ps1 |
    | `msbuild_implicit:<rel>` | any Directory.Build.* / global.json / NuGet.Config found upward from the application projects | n/a | n/a |

  - Test-only files are not in the fingerprint: `app/b1/tests`, `app/design/tests`.
  - The record carries `wwwroot_vendor_present`. The vendored PDF.js is git-ignored and generated by `vendor.mjs`,
    and the fingerprint hashes it whenever it is present.
  - CLI: `python -I app/b1/build/app_release.py [--repo <REPO>] [--out <file>]`.
- **`app/kbuild/mimamsa_kbuild/build_inputs.py`.**
  - New `Group.detached`: subtrees bound to another fingerprint. They are not walked and not counted, so adding,
    removing or changing a file there leaves the corpus inventory byte-identical. A project item that resolves into
    a detached subtree is refused (`BUILD_INPUT_UNDECLARED`), like an exclusion.
  - `code:b1_src` detaches `Mimamsa.Web/wwwroot/`, with the B6 reason, and its record gains
    `"detached": ["Mimamsa.Web/wwwroot/"]`. The records of other groups keep their shape.
  - Why not a plain exclusion: an exclusion is counted (`excluded_files`). A new UI file, such as vendoring PDF.js,
    would then still change INVENTORY.json and so the S1 digest. The test
    `test_new_and_vendored_ui_files_are_app_inputs_only` checks this.
- **`app/b1/build/c16_s4_offline_kit.py`**, which packages the published application (`bin/web`, `bin/activation`):
  - Writes `APPLICATION_RELEASE.json` (the full fingerprint record) into the kit. SHA256SUMS covers it.
  - Adds `KIT_MANIFEST.json` → `application_release`: format, rule, digest, vendor flag, group digests.
  - Computes the fingerprint before `dotnet publish`, from the sources that publish reads. A refused fingerprint
    refuses the kit.
  - No signature format changed. The kit is SHA256SUMS-verified, not signed, and `Invoke-MimamsaOfflineKit.ps1`
    reads only `format`, `commit` and `configuration`.
  - The signed knowledge release (`KNOWLEDGE_RELEASE.json`, MKR-1, S8 signature) is unchanged and does not carry the
    application fingerprint, so the two stay separate as B6 requires.
- **`app/kbuild/README.md`**: S1 row notes the wwwroot detachment.

## 4. Dependency boundary

| Asset class | Path | Application fingerprint | Corpus-build (S1) fingerprint | Reason |
| --- | --- | --- | --- | --- |
| Static UI: HTML, CSS, JS, vendored PDF.js | `app/b1/src/Mimamsa.Web/wwwroot/` | yes | **no** (detached) | Served by the web host only. No build stage, kbuild tool or Python stage reads it (boundary test). |
| UI asset tooling and npm pins | `app/b1/web/` | yes | no | Produces tokens.css and the vendor folder; no build stage reads it. |
| Design sources (tokens, keymap, policies) | `app/design/` (minus `*.md`, `tests/`) | yes | no | Inputs of UI tooling and specifications of UI behaviour. Mentioned only in comments or docstrings of build code (reviewed allow-list). |
| Installer and kit runner scripts | `app/installer/` | yes | no | Shipped with the application; no build stage reads them. |
| Solution file | `app/b1/Mimamsa.B1.slnx` | yes | no | kbuild builds KBuildAccel/KBuildVerify directly. |
| Core library incl. embedded search glossary | `app/b1/src/Mimamsa.Core/` | yes | yes | Linked by KBuildAccel (S6) and KBuildVerify (S6/S9). Influences derived outputs. |
| Hybrid retrieval library | `app/b1/src/Mimamsa.Hybrid/` | yes | yes | Linked by KBuildVerify (S6 vectors, S9 checks). |
| Web host and retrieval API C#, csproj | `app/b1/src/Mimamsa.Web/` (minus wwwroot) | yes | yes | Not executed by kbuild. Kept in S1 under the earlier owner directive "every functional retrieval input" (assumption A1). |
| Activation tool | `app/b1/src/Mimamsa.Activation/` | yes | yes | As above (assumption A1). |
| kbuild, contract, importer code, schemas, config; build_sample; restricted_material; miml gate; model pins | (the corpus groups) | no | yes | Corpus construction only; unchanged. |
| Application-fingerprint rule | `app/b1/build/app_release.py` | rule record in the digest | no | Outside the corpus roots, so editing it cannot invalidate corpus builds. |

The boundary is enforced by tests rather than at build time (assumption A3). In
`app/kbuild/tests/test_app_release.py`:
- `test_boundary_classes_match_the_corpus_inventory`: every fingerprinted file is classed `both` exactly when it is
  a corpus input.
- `test_no_build_stage_reads_an_application_only_asset`: there are no application-only files in the corpus
  inventory, and no project in the kbuild tool closure owns one. The test also scans every build-executed file for
  application-only path tokens and path-join forms: the Python and data of the corpus groups, plus the C# and project
  files of the tool closure. Reviewed mentions are kept in an allow-list with reasons, and a stale allow-list entry
  fails the test.
- Negative tests show that the boundary test catches:
  - a stage constant naming `design-tokens.json`;
  - a `wwwroot` path in `real_corpus.py`;
  - a keymap path in the importer;
  - a `wwwroot` mention in Core C#;
  - a `"b1" / "web"` path join in contract code;
  - an application path in `RELEASE_DEFAULTS.json`;
  - KBuildVerify gaining a ProjectReference to `Mimamsa.Web`.

## 5. Effect on digests

Corpus inventory group digests, base `305d045b` against this branch (same machine, same working tree content apart
from this change):

| Group | Base | Branch | Change |
| --- | --- | --- | --- |
| `code:kbuild` | `ffc40bb1…` (31 files, 57 excluded) | changed (31 files, 58 excluded) | `build_inputs.py` edited; new test file counted as an exclusion |
| `code:b1_src` | `2ae0f0b2…` (128 files) | `db08e619…` (114 files) | the 14 wwwroot files detached; record gains `detached` |
| `code:contract`, `code:importer`, `code:b1_build_sample`, `code:restricted_material_tool`, `code:miml_release_gate`, `config:miml_index_pins`, `model:b1_hybrid` | — | identical | none |

- **Existing S1 digests therefore change.** Every build tree recorded under the base rule has a different S1 output
  digest under this code, and a resume would re-run S1..S9.
  - Cause 1: `code:b1_src` no longer hashes wwwroot. This follows from B6 and from the starting state in section 1,
    not from step 2: no new influencing asset was found.
  - Cause 2: `code:kbuild` changes, as it does for any edit to kbuild code.
  - No build tree or record was modified or recomputed.
- **From now on**, a wwwroot, UI-tooling, design-source, installer or solution change leaves the corpus inventory
  byte-identical, and the resume plan reuses every stage. `test_excluded_file_mutation_reuses_every_stage` covers
  `research.js` on the CP-1 fixture build.
- **Continuity check.** On this branch `app/b1/src` is unchanged from the base. Its application-fingerprint group
  `app:b1_src` digest is `2ae0f0b2…`, which equals the base corpus `code:b1_src` digest: the same 128 files under the
  same rule. The application fingerprint of
  this branch's tree is `152dbf47448a5b4a0240a905a1365f386002c3c66d4e69c71cb9b2eb1c2a58a1` (144 files: 114 `both`,
  30 `app_only`). This is the worktree without a vendored PDF.js.

## 6. Tests

Commands, run from `app/kbuild` with `<venv>\python.exe -B -m pytest -p no:cacheprovider ... -q --basetemp <SCRATCH>/...`.
.NET SDK present. The worktree was clean (no `bin`/`obj`) before and after, so the MSBuild coverage tests ran in a
clean state.

| Run | Tree | Result |
| --- | --- | --- |
| `tests/test_build_inputs.py tests/test_kbuild.py` | base `305d045b` (same worktree, detached) | **143 passed** (103 + 40), 205 s |
| `tests/test_build_inputs.py tests/test_app_release.py` | branch | **153 passed** (103 + 50), 294 s |
| `tests/test_kbuild.py` | branch | **40 passed**, 136 s |

- `test_build_inputs.py` has 103 tests on both base and branch. The `research.js` case moved from the `MUTATIONS`
  pair of tests (inventory group changes; plan re-runs S1..S9) to the `NOT_INPUTS` pair (inventory unchanged; plan
  reuses every stage on the CP-1 fixture build).
- `test_app_release.py` (new, 50 tests):
  - Determinism and copy faithfulness.
  - Coverage of the application assets, with test-only files and docs excluded.
  - The corpus inventory without wwwroot, with every other `code:b1_src` file kept.
  - Mutation tests:
    - 14 application-only mutations, each changing the application fingerprint and leaving the corpus inventory
      byte-identical: wwwroot JS, HTML, CSS and tokens; slnx; gen_tokens, package-lock and vendor.mjs; design tokens,
      keymap and citation policy; installer scripts.
    - 7 influencing or `both` mutations, each changing both fingerprints with exactly `code:b1_src` changed in the
      corpus inventory: glossary, Core csproj, Query.cs, E5Embedder.cs, Web Program.cs, Web csproj, Activation csproj.
    - 3 corpus-only mutations, each leaving the application fingerprint unchanged: stages.py, KBuildVerify
      Program.cs, build_sample.py.
    - A new vendored PDF.js file: application fingerprint changes and the vendor flag flips; corpus unchanged.
  - Artefacts (`node_modules`, `obj`, `bin`) and CRLF-only changes do not change the application fingerprint.
  - Fail closed:
    - 6 missing-input cases give `APP_INPUT_MISSING`;
    - an out-of-root project item gives `APP_INPUT_UNDECLARED`;
    - an unclassified file gives `APP_INPUT_UNCLASSIFIED`.
  - Boundary tests (section 4), including 6 negative stage-read cases and the ProjectReference case.
  - MSBuild evaluation of every application project (.NET).
  - Offline-kit exposure: `APPLICATION_RELEASE.json` is written, its summary equals the fingerprint, and the kit
    SHA256SUMS verify still passes.
- No .NET source was changed, so no .NET test project was run. The offline kit itself was not built: that needs
  `dotnet publish` and release media (not light).


## 7. Assumptions

- **A1.** "Web/wwwroot and other application assets" is read as the static UI plus non-code application assets:
  UI tooling, design sources, installer scripts and the solution file.
  - The Web host C# and the Activation tool stay in the corpus inventory as well. This is the conservative choice:
    it keeps the earlier owner directive "every functional retrieval input" and changes the corpus rule least.
  - If the owner wants them out of the corpus digest as well, detach `Mimamsa.Web/` and `Mimamsa.Activation/` in
    `code:b1_src`; they are not in the kbuild tool closure. Then move their entries in `BOTH_MUTATIONS` and
    `MUTATIONS` to the application-only lists, and restrict the MSBuild coverage test to the corpus projects.
- **A2.** The application release package in this repository is the offline kit (`c16_s4_offline_kit.py`); no other
  application release manifest exists. The installer's own install record (`mimamsa-dev-install-record/1`, written
  by `InstallConfig.cs`) does not carry the fingerprint. Adding it there means a C# change and an installer
  parameter, which I propose rather than make (open item 2).
- **A3.** The boundary is enforced by tests, not by an S1 refusal. A text scan at build time would refuse builds on
  comments, and it would make the corpus build depend on the application-fingerprint module.
- **A4.** The vendored PDF.js (`wwwroot/vendor`, git-ignored) is hashed when present and flagged
  (`wwwroot_vendor_present`). It is not required, so the fingerprint works in a fresh worktree. A kit built without
  it shows `false`.
- **A5.** `test_build_inputs.py` was changed in two places as a direct consequence of B6. Neither is a Codex
  acceptance oracle; both belong to the producer suite of `3c23d177`.
  - The `web_asset:retrieval_ui` entry (`research.js`) moved from `MUTATIONS` (expected to re-run S1) to
    `NOT_INPUTS` (expected to reuse every stage). The application-side assertion that it changes the application
    fingerprint is in `test_app_release.py`.
  - The MSBuild coverage test now accepts a consumed file classed `app_only` in place of a corpus input. The new
    `test_msbuild_evaluated_items_of_application_projects_are_covered` requires every MSBuild-consumed file of every
    application project to be in the application fingerprint.

## 8. Open items

1. Owner confirmation of A1 (Web C# and Activation in both fingerprints, or application-only).
2. Proposal: record the application fingerprint in the installed site's install record by passing
   `APPLICATION_RELEASE.json` to `Install-MimamsaDev.ps1` and storing its digest in `mimamsa-dev-install-record/1`.
   This is a C# and installer change, and has not been made.
3. A pre-existing behaviour, out of scope and unchanged: a counted exclusion still changes the corpus inventory when
   files are added or removed under it. For example, a new test file under `app/kbuild/tests` changes
   `excluded_files` of `code:kbuild` and so the S1 digest. The same `detached` mechanism could be applied if the
   owner wants test-only additions not to invalidate corpus builds.
4. The published binaries (`bin/web`, `bin/activation`) are covered by the kit's SHA256SUMS, not by the source
   fingerprint. Reproducible-publish equivalence, from source fingerprint to binaries, is not claimed.
