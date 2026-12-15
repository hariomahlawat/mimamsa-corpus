"""V3A BUILD_INPUT_INVENTORY: every repository input that can change a build output or retrieval behaviour is hashed
into the S1 inventory, and a one-byte mutation of any input class invalidates S1 (so the resume rule re-runs S1..S9),
while reviewed exclusions, build artefacts and checkout line endings do not.

Unit tests hash one temporary copy of the input roots, changed in place per test and restored afterwards (no .NET
needed). The engine tests use the session CP-1 fixture build (`built`, .NET SDK required) and point
`stages.INPUT_REPO` at the changed copy; the session build is only read, except in the resume tests, which work on a
copy of it.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import copy_build, load_spec

from mimamsa_contract.c16 import build_spec as bs
from mimamsa_kbuild import REPO, build_inputs, engine, real_corpus, stages
from mimamsa_kbuild.cli import make_context, run_build
from mimamsa_kbuild.errors import BuildRefused
from mimamsa_kbuild.fsutil import sha256_bytes

ALL = [f"S{i}" for i in range(10)]
GLOSSARY = "app/b1/src/Mimamsa.Core/Search/Data/military_glossary.v1.json"

# (input class, repository path, group expected to change). One entry per class of input the build or retrieval reads.
MUTATIONS = [
    ("embedded_resource:search_glossary", GLOSSARY, "code:b1_src"),
    ("csproj:core", "app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj", "code:b1_src"),
    ("csproj:hybrid", "app/b1/src/Mimamsa.Hybrid/Mimamsa.Hybrid.csproj", "code:b1_src"),
    ("csharp:core_query", "app/b1/src/Mimamsa.Core/Search/Query.cs", "code:b1_src"),
    ("csharp:core_segmenter_table", "app/b1/src/Mimamsa.Core/Search/ProvisionSegmenter.cs", "code:b1_src"),
    ("csharp:core_glossary_loader", "app/b1/src/Mimamsa.Core/Search/LegalGlossary.cs", "code:b1_src"),
    ("csharp:hybrid_tokenizer", "app/b1/src/Mimamsa.Hybrid/E5Embedder.cs", "code:b1_src"),
    ("csharp:web_retrieval_runtime", "app/b1/src/Mimamsa.Web/Program.cs", "code:b1_src"),
    ("csproj:activation", "app/b1/src/Mimamsa.Activation/Mimamsa.Activation.csproj", "code:b1_src"),
    ("python:kbuild_stages", "app/kbuild/mimamsa_kbuild/stages.py", "code:kbuild"),
    ("python:kbuild_input_rule", "app/kbuild/mimamsa_kbuild/build_inputs.py", "code:kbuild"),
    ("csproj:kbuild_accel", "app/kbuild/accel/KBuildAccel.csproj", "code:kbuild"),
    ("csharp:kbuild_accel", "app/kbuild/accel/Program.cs", "code:kbuild"),
    ("csproj:kbuild_verify", "app/kbuild/verify/KBuildVerify.csproj", "code:kbuild"),
    ("csharp:kbuild_verify", "app/kbuild/verify/Program.cs", "code:kbuild"),
    ("schema:kbuild_reprojection", "app/kbuild/schemas/PRODUCER_CLASSIFICATION_SUPPLEMENT_SCHEMA.json", "code:kbuild"),
    ("config:kbuild_page_rederive", "app/kbuild/config/page_rederive.json", "code:kbuild"),
    ("config:kbuild_release_defaults", "app/kbuild/config/RELEASE_DEFAULTS.json", "code:kbuild"),
    ("python:contract", "app/contract/mimamsa_contract/c16/build_spec.py", "code:contract"),
    ("schema:contract", "app/contract/schemas/v1/document.schema.json", "code:contract"),
    ("fixture:contract_allowlist", "app/contract/fixtures/c16/v2_1/knowledge_rows/allowlist.json", "code:contract"),
    ("requirements:contract", "app/contract/requirements.txt", "code:contract"),
    ("python:importer", "app/importer/mimamsa_importer/importer.py", "code:importer"),
    ("requirements:importer", "app/importer/requirements.txt", "code:importer"),
    ("python:s2_conversion", "app/b1/build/build_sample.py", "code:b1_build_sample"),
    ("python:restricted_material_tool", "scripts/restricted_material.py", "code:restricted_material_tool"),
    ("model_manifest:hybrid", "app/b1/hybrid/MODEL_MANIFEST.json", "model:b1_hybrid"),
    ("model_manifest:candidate", "app/b1/hybrid/manifests/bge-m3.json", "model:b1_hybrid"),
    ("python:tokenizer_reference", "app/b1/hybrid/tokenizer_vectors.py", "model:b1_hybrid"),
]
# reviewed exclusions: a change must NOT change any digest (by design)
NOT_INPUTS = [
    "app/kbuild/tests/conftest.py",
    "app/kbuild/README.md",
    "app/kbuild/specs/cp1-fixture.spec.json",
    "app/kbuild/bench/scale_bench.py",
    "app/contract/tests/conftest.py",
    "app/contract/README.md",
    "app/importer/README.md",
    "app/b1/hybrid/HOLDOUT_PROCEDURE.md",
    # owner decision B6 (2026-12-10): the static UI is bound to the application-release fingerprint, not the corpus
    # digest (its mutation changes the application fingerprint: tests/test_app_release.py)
    "app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js",
]


def _local_input_paths() -> list[str]:
    return [rel for _n, rel in stages.LOCAL_INPUTS + [stages.PAGE_CONFIG] + real_corpus.CONVERSION_LOCAL_INPUTS]


def _ignore(_d, names):
    return [n for n in names if n in build_inputs.ARTEFACT_DIRS or n.endswith(build_inputs.ARTEFACT_SUFFIXES)]


def make_copy(dst: Path) -> Path:
    """A temporary repository holding every declared input root (excluded files included) and every local input."""
    for g in build_inputs.GROUPS:
        src = REPO / g.path
        if g.kind == "file":
            (dst / g.path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst / g.path)
        else:
            shutil.copytree(src, dst / g.path, ignore=_ignore)
    for rel in _local_input_paths():
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, dst / rel)
    # files MSBuild imports implicitly from the projects' ancestor folders (Directory.Build.*, global.json, ...)
    for e in build_inputs.code_inventory(REPO):
        if e["name"].startswith("msbuild_implicit:") and not (dst / e["path"]).exists():
            (dst / e["path"]).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / e["path"], dst / e["path"])
    return dst


def flip_one_byte(p: Path) -> None:
    """Change exactly one byte so that the LF-normalised content differs (never creating or removing a CR before LF)."""
    before = p.read_bytes()
    b = bytearray(before)
    if p.name.endswith(build_inputs.PROJECT_SUFFIXES):   # keep project XML well-formed: flip the case of a text letter
        import re
        m = re.search(rb">\s*([A-Za-z])", before)
        assert m, p
        b[m.start(1)] ^= 0x20
        p.write_bytes(bytes(b))
        return
    for i in range(len(b) // 2, len(b)):
        if b[i] not in (0x0A, 0x0D, 0x0C) and (i + 1 >= len(b) or b[i + 1] != 0x0A):
            b[i] ^= 0x01
            break
    else:
        raise AssertionError(f"no mutable byte in {p}")
    p.write_bytes(bytes(b))
    assert before.replace(b"\r\n", b"\n") != bytes(b).replace(b"\r\n", b"\n")


def _by_name(inv: list[dict]) -> dict[str, dict]:
    return {g["name"]: g for g in inv}


@pytest.fixture(scope="module")
def pristine(tmp_path_factory):
    """One copy per module (at <tmp>/outer/repo); tests change it only through `scratch`, which restores it."""
    root = make_copy(tmp_path_factory.mktemp("inputs") / "outer" / "repo")
    return root, build_inputs.code_inventory(root)


@pytest.fixture
def scratch(pristine, tmp_path):
    """(root, touch): `touch(rel)` saves the path (file, directory or absence) before the test changes it; everything
    touched is restored afterwards and the copy must hash as before."""
    root, inv = pristine
    saved: dict[Path, Path | None] = {}

    def touch(rel: str) -> Path:
        p = (root / rel).resolve()
        if p not in saved:
            if p.is_dir():
                saved[p] = tmp_path / f"save{len(saved)}"
                shutil.copytree(p, saved[p])
            elif p.is_file():
                saved[p] = tmp_path / f"save{len(saved)}"
                shutil.copy2(p, saved[p])
            else:
                saved[p] = None
        return p
    yield root, touch
    for p, b in reversed(list(saved.items())):
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
        if b is not None:
            shutil.copytree(b, p) if b.is_dir() else shutil.copy2(b, p)
    assert build_inputs.code_inventory(root) == inv, "scratch copy not restored"


# ------------------------------------------------------------------ enumeration and rule (no .NET needed)

def test_faithful_copy_hashes_like_the_repository(pristine):
    _root, inv = pristine
    assert inv == build_inputs.code_inventory(REPO)


def test_finding_reproduced_the_old_hand_list_missed_the_glossary_and_csproj(scratch):
    """Adverse case of the finding: the eb33cf5b rule (*.cs under Mimamsa.Core / Mimamsa.Hybrid) did not see the
    glossary or the csproj; the new rule does."""
    def old_rule(base: Path, pattern: str) -> str:
        parts = [f"{p.relative_to(base).as_posix()} {sha256_bytes(p.read_bytes().replace(b'\r\n', b'\n'))}"
                 for p in sorted(base.rglob(pattern), key=lambda x: x.relative_to(base).as_posix())
                 if p.is_file() and not any(s in ("bin", "obj", "__pycache__") for s in p.relative_to(base).parts)]
        return sha256_bytes("\n".join(parts).encode("utf-8"))
    root, touch = scratch
    core = root / "app/b1/src/Mimamsa.Core"
    old0, new0 = old_rule(core, "*.cs"), _by_name(build_inputs.code_inventory(root))["code:b1_src"]["sha256"]
    flip_one_byte(touch(GLOSSARY))
    flip_one_byte(touch("app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj"))
    assert old_rule(core, "*.cs") == old0                    # the defect: invisible to the old inventory
    assert _by_name(build_inputs.code_inventory(root))["code:b1_src"]["sha256"] != new0


def test_every_declared_group_is_present_and_nonempty(pristine):
    _root, inv = pristine
    names = [g["name"] for g in inv]
    assert names[:len(build_inputs.GROUPS)] == [g.name for g in build_inputs.GROUPS]
    for g in inv:
        assert g["files"] == len(g["entries"]) > 0
        assert g["sha256"] == sha256_bytes("\n".join(f"{r} {s}" for r, s in g["entries"]).encode("utf-8"))
    b1 = {r for r, _ in _by_name(inv)["code:b1_src"]["entries"]}
    assert {"Mimamsa.Core/Search/Data/military_glossary.v1.json", "Mimamsa.Core/Mimamsa.Core.csproj",
            "Mimamsa.Hybrid/Mimamsa.Hybrid.csproj"} <= b1


@pytest.mark.parametrize("label,rel,group", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_one_byte_mutation_changes_exactly_its_group(pristine, scratch, label, rel, group):
    _root, before = pristine
    work, touch = scratch
    flip_one_byte(touch(rel))
    after = build_inputs.code_inventory(work)
    b, a = _by_name(before), _by_name(after)
    assert a.keys() == b.keys()
    changed = sorted(n for n in a if a[n]["sha256"] != b[n]["sha256"])
    assert changed == [group], label
    g = next(x for x in build_inputs.GROUPS if x.name == group)
    entry = Path(rel).name if g.kind == "file" else Path(rel).relative_to(g.path).as_posix()
    diff = [e for e, f in zip(a[group]["entries"], b[group]["entries"]) if e != f]
    assert [e[0] for e in diff] == [entry]


def test_added_and_removed_files_under_a_root_are_inputs(pristine, scratch):
    _root, before = pristine
    work, touch = scratch
    new = touch("app/b1/src/Mimamsa.Core/Search/Data/query_lexicon.v1.json")   # a future lexicon nobody listed
    new.write_text('{"terms": []}\n', encoding="utf-8")
    a = _by_name(build_inputs.code_inventory(work))["code:b1_src"]
    assert a["files"] == _by_name(before)["code:b1_src"]["files"] + 1 and a["sha256"] != _by_name(before)["code:b1_src"]["sha256"]
    new.unlink()
    touch("app/b1/src/Mimamsa.Core/Search/Snippets.cs").unlink()
    assert _by_name(build_inputs.code_inventory(work))["code:b1_src"]["sha256"] != _by_name(before)["code:b1_src"]["sha256"]


@pytest.mark.parametrize("rel", NOT_INPUTS)
def test_reviewed_exclusions_do_not_change_the_inventory(pristine, scratch, rel):
    _root, before = pristine
    work, touch = scratch
    flip_one_byte(touch(rel))
    assert build_inputs.code_inventory(work) == before


def test_build_artefacts_and_line_endings_do_not_change_the_inventory(pristine, scratch):
    _root, before = pristine
    work, touch = scratch
    for d in ("app/b1/src/Mimamsa.Core/obj", "app/b1/src/Mimamsa.Core/bin", "app/kbuild/mimamsa_kbuild/__pycache__",
              "app/contract/mimamsa_contract/x.pyc"):
        touch(d)
    for junk in ("app/b1/src/Mimamsa.Core/obj/project.assets.json", "app/b1/src/Mimamsa.Core/bin/Release/x.dll",
                 "app/kbuild/mimamsa_kbuild/__pycache__/stages.cpython-312.pyc", "app/contract/mimamsa_contract/x.pyc"):
        (work / junk).parent.mkdir(parents=True, exist_ok=True)
        (work / junk).write_bytes(b"generated")
    g = touch(GLOSSARY)
    g.write_bytes(g.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))   # checkout-platform line endings
    assert build_inputs.code_inventory(work) == before


def test_binary_inputs_are_hashed_raw(pristine, scratch):
    """CRLF normalisation applies to text only: in a binary input (NUL byte) a CRLF -> LF change is a change."""
    _root, before = pristine
    work, touch = scratch
    p = touch("app/b1/src/Mimamsa.Core/Search/Data/table.bin")
    p.write_bytes(b"\x00\x01\r\n\x02")
    a = build_inputs.code_inventory(work)
    p.write_bytes(b"\x00\x01\n\x02")
    assert _by_name(build_inputs.code_inventory(work))["code:b1_src"]["sha256"] != _by_name(a)["code:b1_src"]["sha256"]


@pytest.mark.parametrize("rel", [
    GLOSSARY,                                                            # required embedded resource
    "app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj",
    "app/kbuild/verify/KBuildVerify.csproj",
    "app/b1/build/build_sample.py",                                      # single-file group
    "app/b1/hybrid/MODEL_MANIFEST.json",
    "app/b1/hybrid",                                                     # whole root
])
def test_missing_declared_input_fails_closed(scratch, rel):
    root, touch = scratch
    p = touch(rel)
    shutil.rmtree(p) if p.is_dir() else p.unlink()
    with pytest.raises(BuildRefused) as exc:
        build_inputs.code_inventory(root)
    assert exc.value.code == "BUILD_INPUT_MISSING" and exc.value.stage == "S1"


@pytest.mark.parametrize("item", [
    r'<ItemGroup><EmbeddedResource Include="..\..\..\..\outside_glossary.json" /></ItemGroup>',   # escapes every root
    r'<ItemGroup><EmbeddedResource Include="$(SolutionDir)lexicon.json" /></ItemGroup>',          # property-built path
    r'<ItemGroup><None Include="..\..\..\kbuild\tests\conftest.py" /></ItemGroup>',               # into an exclusion
    r'<Import Project="..\..\..\..\shared.props" />',
])
def test_project_items_outside_the_declared_roots_are_refused(scratch, item):
    root, touch = scratch
    p = touch("app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj")
    p.write_text(p.read_text(encoding="utf-8").replace("</Project>", f"  {item}\n</Project>"), encoding="utf-8")
    with pytest.raises(BuildRefused) as exc:
        build_inputs.code_inventory(root)
    assert exc.value.code == "BUILD_INPUT_UNDECLARED"


def test_project_items_inside_the_roots_are_accepted(pristine):
    root, _ = pristine
    p = root / "app/kbuild/verify/KBuildVerify.csproj"
    assert "..\\..\\b1\\src\\Mimamsa.Core\\Mimamsa.Core.csproj" in p.read_text(encoding="utf-8")   # cross-root reference
    build_inputs.code_inventory(root)


@pytest.mark.parametrize("where", ["app/b1/src", "app", "."])
def test_implicit_msbuild_files_in_the_repository_become_inputs(scratch, where):
    work, touch = scratch
    f = touch(f"{where}/Directory.Build.props")
    f.write_text("<Project><PropertyGroup><DefineConstants>X</DefineConstants></PropertyGroup></Project>\n", encoding="utf-8")
    rel = (Path(where) / "Directory.Build.props").as_posix()
    after = _by_name(build_inputs.code_inventory(work))
    assert f"msbuild_implicit:{rel}" in after
    flip_one_byte(f)
    assert _by_name(build_inputs.code_inventory(work))[f"msbuild_implicit:{rel}"]["sha256"] != after[f"msbuild_implicit:{rel}"]["sha256"]


def test_implicit_msbuild_file_above_the_repository_is_refused(scratch):
    work, touch = scratch
    touch("../nuget.config").write_text("<configuration/>\n", encoding="utf-8")    # beside the copy, outside it
    with pytest.raises(BuildRefused) as exc:
        build_inputs.code_inventory(work)
    assert exc.value.code == "BUILD_INPUT_UNDECLARED"


def _included(inv: list[dict]) -> set[str]:
    out = set()
    for g in inv:
        out |= {g["path"]} if g["kind"] == "file" else {f"{g['path']}/{r}" for r, _ in g["entries"]}
    return out


def test_python_import_closure_of_the_build_is_covered():
    """Enumeration method (Python): import every mimamsa_kbuild / mimamsa_importer / mimamsa_contract module and the S2
    conversion module; every repository file loaded (outside tests) must be an included input.

    Run in a fresh interpreter (replacement r1): in the shared pytest process, test modules collected earlier
    (test_s4_delta, test_s4_integration_media) import restore drivers from app/b1/build at module level, which put
    files that no build stage loads into sys.modules and made the result depend on which tests were collected."""
    script = (
        "import importlib, json, pkgutil, sys\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(REPO / 'app' / 'kbuild')!r})\n"
        "import mimamsa_kbuild, mimamsa_importer, mimamsa_contract\n"
        "for m in pkgutil.iter_modules(mimamsa_kbuild.__path__):\n"
        "    if m.name != '__main__':\n"
        "        importlib.import_module('mimamsa_kbuild.' + m.name)\n"
        "for pkg in (mimamsa_importer, mimamsa_contract):\n"
        "    for m in pkgutil.walk_packages(pkg.__path__, pkg.__name__ + '.'):\n"
        "        importlib.import_module(m.name)\n"
        "from mimamsa_kbuild import real_corpus\n"
        "real_corpus._build_sample()\n"
        f"repo = Path({str(REPO.resolve())!r})\n"
        "loaded = set()\n"
        "for mod in list(sys.modules.values()):\n"
        "    f = getattr(mod, '__file__', None)\n"
        "    if f and Path(f).resolve().is_relative_to(repo) and 'tests' not in Path(f).resolve().relative_to(repo).parts:\n"
        "        loaded.add(Path(f).resolve().relative_to(repo).as_posix())\n"
        "print(json.dumps(sorted(loaded)))\n")
    out = subprocess.run([sys.executable, "-I", "-B", "-c", script], capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr[-2000:]
    loaded = set(json.loads(out.stdout.strip().splitlines()[-1]))
    assert "app/b1/build/build_sample.py" in loaded and "scripts/restricted_material.py" in loaded
    assert loaded - _included(build_inputs.code_inventory(REPO)) == set()


def test_deferred_release_gate_imports_are_covered():
    """The V3A-05 gate is imported inside the S8 stage function (stages.py adds tools/legal_audit to sys.path and
    imports miml_release_gate), so the module-level closure above cannot see it. Every module the gate imports, and the
    committed pin it reads, must be an included input."""
    import ast
    inc = _included(build_inputs.code_inventory(REPO))
    src = (REPO / "app/kbuild/mimamsa_kbuild/stages.py").read_text(encoding="utf-8")
    assert '"legal_audit"' in src and "import miml_release_gate" in src
    tools = REPO / "tools" / "legal_audit"
    todo, seen = ["miml_release_gate"], set()
    while todo:
        name = todo.pop()
        if name in seen or not (tools / f"{name}.py").is_file():
            continue
        seen.add(name)
        for node in ast.walk(ast.parse((tools / f"{name}.py").read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                todo += [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                todo.append(node.module.split(".")[0])
    assert {"miml_release_gate", "miml_disclosure_check", "miml_index_pin"} <= seen
    assert {f"tools/legal_audit/{n}.py" for n in seen} - inc == set()
    assert "config/miml/index_pins.json" in inc


@pytest.mark.skipif(shutil.which("dotnet") is None, reason=".NET SDK not available")
def test_msbuild_evaluated_items_of_every_project_are_covered():
    """Enumeration method (.NET): MSBuild's own evaluation of every project under the roots (Compile, EmbeddedResource,
    Content, None items and every imported project file inside the repository) must be included inputs."""
    included = _included(build_inputs.code_inventory(REPO))
    from test_app_release import app_files
    app_only = {r for r, cls in app_files(REPO).items() if cls == "app_only"}
    projects = sorted(f for f in included if f.endswith(".csproj"))
    assert {"app/kbuild/accel/KBuildAccel.csproj", "app/kbuild/verify/KBuildVerify.csproj",
            "app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj", "app/b1/src/Mimamsa.Hybrid/Mimamsa.Hybrid.csproj"} <= set(projects)
    repo = REPO.resolve()
    seen_glossary = False
    for rel in projects:
        out = subprocess.run(["dotnet", "msbuild", str(repo / rel), "-nologo", "-getItem:Compile", "-getItem:EmbeddedResource",
                              "-getItem:Content", "-getItem:None", "-getProperty:MSBuildAllProjects"],
                             capture_output=True, text=True, timeout=300)
        assert out.returncode == 0, out.stderr[-400:]
        d = json.loads(out.stdout)
        files = [Path(i["FullPath"]).resolve() for items in d["Items"].values() for i in items]
        files += [Path(x).resolve() for x in d["Properties"]["MSBuildAllProjects"].split(";") if x]
        for f in files:
            if f.is_relative_to(repo):
                r = f.relative_to(repo).as_posix()
                # owner decision B6: an application-only asset (static UI Content items of Mimamsa.Web) is covered by
                # the application-release fingerprint instead; the boundary tests prove no build stage reads it
                if r in app_only:
                    continue
                assert r in included, f"{rel}: MSBuild consumes {r}, which is not a build input"
                seen_glossary |= r == GLOSSARY
    assert seen_glossary


# ------------------------------------------------------------------ the stage chain and the resume rule (.NET needed)

def _plan(out, mirror, dev_key, accel_tool):
    ctx = make_context(load_spec(), out, mirror, dev_key, accel_tool, apply=False)
    return engine.plan(ctx, engine.load_manifests(ctx), stages.FRESH, set())


def test_resume_reuses_everything_on_a_faithful_copy(built, mirror, dev_key, accel_tool, pristine, monkeypatch):
    monkeypatch.setattr(stages, "INPUT_REPO", pristine[0])
    assert _plan(built["out"], mirror, dev_key, accel_tool) == []


@pytest.mark.parametrize("label,rel,group", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_each_input_class_mutation_reruns_from_s1(built, mirror, dev_key, accel_tool, scratch, monkeypatch, label, rel, group):
    work, touch = scratch
    flip_one_byte(touch(rel))
    monkeypatch.setattr(stages, "INPUT_REPO", work)
    assert _plan(built["out"], mirror, dev_key, accel_tool) == ALL[1:], label


@pytest.mark.parametrize("rel", NOT_INPUTS)
def test_excluded_file_mutation_reuses_every_stage(built, mirror, dev_key, accel_tool, scratch, monkeypatch, rel):
    work, touch = scratch
    flip_one_byte(touch(rel))
    monkeypatch.setattr(stages, "INPUT_REPO", work)
    assert _plan(built["out"], mirror, dev_key, accel_tool) == []


def test_glossary_mutation_resume_end_to_end(built, mirror, dev_key, accel_tool, scratch, tmp_path, monkeypatch):
    """The owner's case: a glossary-only change. S0 is reused; S1 re-runs with the same input digest (spec + S0 output,
    by design) and a new output digest; S2's input digest changes and S2..S9 all re-run; only the code:b1_src group of
    the inventory differs; a second run reuses everything."""
    work, touch = scratch
    flip_one_byte(touch(GLOSSARY))
    monkeypatch.setattr(stages, "INPUT_REPO", work)
    out = copy_build(built["out"], tmp_path / "out")
    root = out / load_spec()["output_dir"]
    old = {s: json.loads((built["root"] / s / "STAGE.json").read_text(encoding="utf-8")) for s in ALL}
    res = run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False)
    assert res["ran"] == ALL[1:] and res["reused"] == ["S0"]
    new = {s: json.loads((root / s / "STAGE.json").read_text(encoding="utf-8")) for s in ALL}
    assert new["S0"] == old["S0"]
    assert new["S1"]["input_digest"] == old["S1"]["input_digest"]
    assert new["S1"]["output_digest"] != old["S1"]["output_digest"]
    assert new["S2"]["input_digest"] != old["S2"]["input_digest"]
    # Later input digests follow the previous stage's OUTPUT digest (contract 2.1 chain): a stage whose outputs the
    # glossary does not change (S2 here) passes on an unchanged digest, by design. The re-run decision is taken at S1,
    # so every stage after S1 re-ran regardless (asserted above), and the chain must still be valid.
    for i, s in enumerate(ALL[2:], start=2):
        assert new[s]["input_digest"] == bs.input_digest(load_spec(), s, new[ALL[i - 1]]["output_digest"]), s
    for i, s in enumerate(ALL):
        assert not bs.stage_manifest_issues(new[s], load_spec(), new[ALL[i - 1]] if i else None), s
    a = json.loads((built["root"] / "S1" / "INVENTORY.json").read_text(encoding="utf-8"))
    b = json.loads((root / "S1" / "INVENTORY.json").read_text(encoding="utf-8"))
    assert {k for k in a if a[k] != b[k]} == {"code_inputs"}
    assert sorted(g["name"] for g, h in zip(a["code_inputs"], b["code_inputs"]) if g != h) == ["code:b1_src"]
    again = run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False)
    assert again["ran"] == [] and again["reused"] == ALL


def test_missing_glossary_refuses_the_resumed_build_at_s1(built, mirror, dev_key, accel_tool, scratch, tmp_path, monkeypatch):
    work, touch = scratch
    touch(GLOSSARY).unlink()
    monkeypatch.setattr(stages, "INPUT_REPO", work)
    assert _plan(built["out"], mirror, dev_key, accel_tool) == ALL[1:]
    out = copy_build(built["out"], tmp_path / "out")
    with pytest.raises(BuildRefused) as exc:
        run_build(load_spec(), out, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False)
    assert exc.value.code == "BUILD_INPUT_MISSING" and exc.value.stage == "S1"
