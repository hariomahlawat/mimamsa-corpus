"""Build-input inventory of repository code and data (V3A BUILD_INPUT_INVENTORY).

Every repository file that can change a build output or retrieval behaviour is hashed into the S1 inventory
(`INVENTORY.json` -> `code_inputs`), so a change to any of them changes the S1 output digest, the S2..S9 input
digests, and makes the S1 freshness check fail: the resume rule then re-runs from S1 (B02 spec section 3).

Rule (generic, so that a new file under an input root is an input without anyone listing it):
* An input group is a ROOT directory (or a single file). Every file under a root is an input, read from the working
  tree (what `dotnet build` and the Python interpreter actually consume, tracked or not), except
  - generated build artefacts (directories in ARTEFACT_DIRS, files with ARTEFACT_SUFFIXES), and
  - the group's explicit, reviewed EXCLUSIONS (each with its reason below), and
  - DETACHED subtrees bound to another fingerprint (owner decision B6, 2026-12-10: the static UI under
    Mimamsa.Web/wwwroot belongs to the application-release fingerprint, app/b1/build/app_release.py); these are not
    walked or counted, so no change there touches this inventory.
* Text content (no NUL byte) is hashed LF-normalised (CRLF -> LF), so the digest does not depend on the checkout
  platform; binary content is hashed as is.
* MSBuild/NuGet/SDK files that MSBuild picks up implicitly (Directory.Build.props etc.) are discovered by walking up
  from every .NET project directory: inside the repository they become input groups of their own; above the
  repository (unpinnable machine-local configuration) the build is refused.
* Fail closed: a missing root, a missing REQUIRED file, or a .NET project item / import / project reference that
  resolves outside the declared roots (or through an MSBuild property) refuses the build (BUILD_INPUT_MISSING /
  BUILD_INPUT_UNDECLARED).

Every repository input is fingerprinted in S1 because S1 is the stage that takes the inventory and the stage-manifest
chain of contract 2.1 (`input_digest = H(spec, stage, previous output digest)`) has no per-stage input slot. The
`consumers` of each group record which later stages actually execute or read it, for a future finer resume rule.
"""
from __future__ import annotations

import fnmatch
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .errors import BuildRefused
from .fsutil import sha256_bytes

RULE = "mimamsa-kbuild-build-inputs/2"
ARTEFACT_DIRS = frozenset({"bin", "obj", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".vs", ".idea",
                           "node_modules", "TestResults"})
ARTEFACT_SUFFIXES = (".pyc", ".pyo")
# MSBuild / NuGet / SDK files read implicitly from a project's directory or any ancestor (compared case-insensitively)
MSBUILD_IMPLICIT = ("Directory.Build.props", "Directory.Build.targets", "Directory.Build.rsp", "Directory.Packages.props",
                    "Directory.Solution.props", "Directory.Solution.targets", "global.json", "NuGet.Config")
PROJECT_SUFFIXES = (".csproj", ".props", ".targets", ".projitems", ".fsproj", ".vbproj")
PATH_ITEMS = {"Compile", "EmbeddedResource", "Content", "None", "ProjectReference", "AdditionalFiles", "Analyzer",
              "Resource", "Page", "ApplicationDefinition", "Import"}


@dataclass(frozen=True)
class Group:
    name: str
    path: str                      # repository-relative root directory or file
    consumers: str                 # which stages / runtime read or execute it
    exclude: tuple = ()            # reviewed exclusions: (pattern, reason); "dir/" = subtree, else fnmatch on the rel path
    required: tuple = ()           # files that must exist (fail closed)
    kind: str = field(default="dir")
    # subtrees bound to ANOTHER fingerprint (owner decision B6: the application-release fingerprint): (subdir/, reason).
    # Not walked and not counted, so adding, removing or changing a file there leaves this inventory byte-identical;
    # a project item resolving into one is refused like an exclusion.
    detached: tuple = ()


GROUPS = [
    Group("code:kbuild", "app/kbuild",
          "S0-S9 stage code (mimamsa_kbuild); S2 reprojection schema (schemas/); S1-S9 config (config/); "
          "S6 KBuildAccel (accel/); S6 vectors and S9 B04 checks KBuildVerify (verify/)",
          exclude=(("tests/", "unit tests: executed by pytest, never by a build stage"),
                   ("bench/", "scale benchmark harness: not executed by a build stage"),
                   ("specs/", "build specs and fetch plans are pinned separately (S0 spec_sha256; S1 fetch_plan.sha256); "
                              "other specs belong to other builds"),
                   ("README.md", "documentation"),
                   (".gitignore", "VCS metadata"),
                   (".gitattributes", "VCS checkout attributes; content is hashed LF-normalised")),
          required=("mimamsa_kbuild/stages.py", "accel/KBuildAccel.csproj", "accel/Program.cs",
                    "verify/KBuildVerify.csproj", "verify/Program.cs",
                    "schemas/PRODUCER_CLASSIFICATION_SUPPLEMENT_SCHEMA.json")),
    Group("code:contract", "app/contract",
          "mimamsa_contract (every stage), schemas (S0, S2-S9), fixtures (allowlist / component contracts, fixture mirror), "
          "examples (release manifest template), requirements.txt (Python dependency pins)",
          exclude=(("tests/", "unit tests"), ("README.md", "documentation")),
          required=("mimamsa_contract/c16/build_spec.py", "schemas")),
    Group("code:importer", "app/importer",
          "mimamsa_importer (S5 reference import, S9 verification import, DELTA reconstruction); synthetic-exchange "
          "generators; requirements.txt",
          exclude=(("tests/", "unit tests"), ("README.md", "documentation"), ("RESULTS_DA.md", "documentation")),
          required=("mimamsa_importer/__init__.py",)),
    Group("code:b1_src", "app/b1/src",
          "Mimamsa.Core (linked by KBuildAccel S6 and KBuildVerify S6/S9; search, glossary, segmenter, ranking), "
          "Mimamsa.Hybrid (KBuildVerify; embedding/rerank retrieval), Mimamsa.Web C# and Mimamsa.Activation (site "
          "retrieval runtime: not executed by kbuild, fingerprinted per owner directive)",
          # Owner decision B6 (2026-12-10): application assets are bound to the separate application-release
          # fingerprint (app/b1/build/app_release.py) and stay in this inventory only where they influence corpus
          # construction or derived outputs. The static UI influences neither (boundary test in
          # tests/test_app_release.py), so it leaves the corpus digest.
          detached=(("Mimamsa.Web/wwwroot/", "static UI assets served by the web host only; no build stage reads "
                                             "them; bound to the application-release fingerprint (owner decision B6)"),),
          required=("Mimamsa.Core/Mimamsa.Core.csproj", "Mimamsa.Core/Search/Data/military_glossary.v1.json",
                    "Mimamsa.Hybrid/Mimamsa.Hybrid.csproj")),
    Group("code:b1_build_sample", "app/b1/build/build_sample.py", "S2 canonical conversion (real corpus) record logic",
          kind="file"),
    Group("code:restricted_material_tool", "scripts/restricted_material.py",
          "imported by build_sample (S2 canonical conversion)", kind="file"),
    # V3A-05 release-path gate (stages.py imports miml_release_gate from tools/legal_audit, which imports the other
    # miml_* modules). Added at integration (replacement r1): the inventory branch predates the gate. The whole miml_*
    # family is included (fail closed: a change to any of them invalidates the build); the remaining files are
    # stand-alone audit tools that no build stage and no miml_* module imports.
    Group("code:miml_release_gate", "tools/legal_audit",
          "V3A-05 strict MIML disclosure gate run on the release tree before signing (miml_release_gate and the "
          "miml_* modules it imports; miml_builder_guard is included as part of the same family)",
          exclude=(("check_csv.py", "stand-alone audit tool; not imported by a build stage or a miml_* module"),
                   ("check_provenance.py", "stand-alone audit tool; not imported by a build stage or a miml_* module"),
                   ("mml_extract.py", "stand-alone audit tool; not imported by a build stage or a miml_* module"),
                   ("validate.py", "stand-alone audit tool; not imported by a build stage or a miml_* module"),
                   ("provenance_baseline.json", "input of check_provenance.py only"),
                   ("tests/", "unit tests"), ("README.md", "documentation")),
          required=("miml_release_gate.py", "miml_disclosure_check.py", "miml_index_pin.py", "miml_leak_guard.py",
                    "miml_store.py", "miml_surfaces.py")),
    Group("config:miml_index_pins", "config/miml/index_pins.json",
          "V3A-05 committed index pin read by miml_release_gate (a changed pin changes what the gate accepts)",
          kind="file"),
    Group("model:b1_hybrid", "app/b1/hybrid",
          "pinned retrieval model manifests (MODEL_MANIFEST.json, manifests/) and the tokenizer/vector reference tools",
          exclude=(("*.md", "documentation"),),
          required=("MODEL_MANIFEST.json",)),
]


def _refuse(code: str, msg: str) -> None:
    raise BuildRefused(code, msg, "S1")


def _excluded(rel: str, exclude: tuple) -> bool:
    for pat, _why in exclude:
        if pat.endswith("/") and (rel + "/").startswith(pat):
            return True
        if not pat.endswith("/") and fnmatch.fnmatchcase(rel, pat):
            return True
    return False


def _artefact(rel_parts: tuple) -> bool:
    return any(s in ARTEFACT_DIRS for s in rel_parts[:-1]) or rel_parts[-1].endswith(ARTEFACT_SUFFIXES)


def _digest(data: bytes) -> str:
    """Text (no NUL byte) is hashed LF-normalised so the digest does not depend on the checkout platform; binary
    content (any NUL byte) is hashed as is."""
    return sha256_bytes(data if b"\0" in data else data.replace(b"\r\n", b"\n"))


def _walk(base: Path, detached: tuple = ()):
    skip = {base / d.rstrip("/") for d, _why in detached}
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in ARTEFACT_DIRS and Path(dirpath) / d not in skip)
        for f in filenames:
            yield Path(dirpath) / f


def group_files(repo: Path, g: Group) -> tuple[list[tuple[str, Path]], int]:
    """(included [(rel, path)], number of excluded files) for a group, in ordinal order of the relative path."""
    base = repo / g.path
    if g.kind == "file":
        if not base.is_file():
            _refuse("BUILD_INPUT_MISSING", f"declared build input {g.path} missing")
        return [(base.name, base)], 0
    if not base.is_dir():
        _refuse("BUILD_INPUT_MISSING", f"declared build-input root {g.path} missing")
    out, excluded = [], 0
    for p in _walk(base, g.detached):
        rel = p.relative_to(base).as_posix()
        if _artefact(tuple(rel.split("/"))):
            continue
        if _excluded(rel, g.exclude):
            excluded += 1
            continue
        out.append((rel, p))
    for r in g.required:
        if not (base / r).exists():
            _refuse("BUILD_INPUT_MISSING", f"required build input {g.path}/{r} missing")
    if not out:
        _refuse("BUILD_INPUT_MISSING", f"declared build-input root {g.path} holds no input file")
    return sorted(out, key=lambda x: x[0]), excluded


def _implicit_files(repo: Path, project_dirs: set[Path]) -> list[Path]:
    """MSBuild/NuGet/SDK files read implicitly by the .NET projects (any ancestor directory). Refuses above the repo."""
    wanted = {n.lower() for n in MSBUILD_IMPLICIT}
    seen: dict[Path, None] = {}
    repo = repo.resolve()
    for d in sorted(project_dirs):
        cur = d.resolve()
        while True:
            try:
                names = os.listdir(cur)
            except OSError:
                names = []
            for n in names:
                if n.lower() in wanted and (cur / n).is_file():
                    p = cur / n
                    if not p.is_relative_to(repo):
                        _refuse("BUILD_INPUT_UNDECLARED", f"an implicit MSBuild/NuGet/SDK file ({n}) above the repository "
                                                          "would change the .NET build and cannot be pinned")
                    seen[p] = None
            if cur.parent == cur:
                break
            cur = cur.parent
    return sorted(seen, key=lambda p: p.relative_to(repo).as_posix())


def _check_project_paths(repo: Path, proj: Path, roots: list[tuple[Path, Group]]) -> None:
    """Every path a project file names (items, imports, project references) resolves inside a declared root."""
    try:
        tree = ET.parse(proj)
    except ET.ParseError:
        _refuse("BUILD_INPUT_UNDECLARED", f"project file {proj.relative_to(repo).as_posix()} is not parseable XML")
    for el in tree.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag not in PATH_ITEMS:
            continue
        for attr in (("Project",) if tag == "Import" else ("Include", "Update")):
            for value in filter(None, (v.strip() for v in (el.get(attr) or "").split(";"))):
                if tag == "Import" and value.startswith("Sdk"):
                    continue
                where = f"{proj.relative_to(repo).as_posix()} {tag} {attr}={value!r}"
                if "$(" in value or "@(" in value or "%(" in value:
                    _refuse("BUILD_INPUT_UNDECLARED", f"{where}: path built from an MSBuild property cannot be pinned")
                stem = value.replace("\\", "/").split("*", 1)[0]
                target = (proj.parent / stem).resolve() if stem else proj.parent.resolve()
                inside = [(r, g) for r, g in roots if target == r or target.is_relative_to(r)]
                if not inside:
                    _refuse("BUILD_INPUT_UNDECLARED", f"{where}: resolves outside every declared build-input root")
                r, g = inside[0]
                rel = target.relative_to(r).as_posix() if target != r else ""
                if rel and _excluded(rel, g.exclude + g.detached):
                    _refuse("BUILD_INPUT_UNDECLARED", f"{where}: resolves into an excluded path of {g.name}")


def code_inventory(repo: Path) -> list[dict]:
    """The `code_inputs` of the S1 inventory: one entry per group with per-file digests (fail closed)."""
    repo = Path(repo).resolve()
    out = []
    projects: list[Path] = []
    roots = [((repo / g.path).resolve(), g) for g in GROUPS if g.kind == "dir"]
    for g in GROUPS:
        files, excluded = group_files(repo, g)
        entries = [[rel, _digest(p.read_bytes())] for rel, p in files]
        projects += [p for _rel, p in files if p.name.endswith(PROJECT_SUFFIXES)]
        rec = {"name": g.name, "path": g.path, "kind": g.kind, "consumers": g.consumers,
               "excluded": [pat for pat, _ in g.exclude], "excluded_files": excluded, "files": len(entries),
               "sha256": sha256_bytes("\n".join(f"{rel} {sha}" for rel, sha in entries).encode("utf-8")),
               "entries": entries}
        if g.detached:   # recorded only where used, so the records of the other groups keep their shape
            rec["detached"] = [pat for pat, _ in g.detached]
        out.append(rec)
    for p in projects:
        _check_project_paths(repo, p, roots)
    for p in _implicit_files(repo, {p.parent for p in projects if p.suffix.endswith("proj")}):
        rel = p.relative_to(repo).as_posix()
        sha = _digest(p.read_bytes())
        out.append({"name": f"msbuild_implicit:{rel}", "path": rel, "kind": "file",
                    "consumers": "implicitly imported by MSBuild/NuGet/SDK for the .NET projects", "excluded": [],
                    "excluded_files": 0, "files": 1, "sha256": sha256_bytes(f"{p.name} {sha}".encode("utf-8")),
                    "entries": [[p.name, sha]]})
    return out


def rule_record() -> dict:
    """The rule as recorded in the inventory (a change of the rule changes the S1 digest too)."""
    return {"rule": RULE, "artefact_dirs": sorted(ARTEFACT_DIRS), "artefact_suffixes": list(ARTEFACT_SUFFIXES),
            "msbuild_implicit": list(MSBUILD_IMPLICIT), "content_normalisation": "CRLF->LF for files without a NUL byte; others raw"}
