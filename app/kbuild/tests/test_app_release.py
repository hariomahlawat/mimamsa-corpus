"""Owner decision B6 (2026-12-10): application assets are bound to a separate application-release fingerprint
(app/b1/build/app_release.py) and are corpus-build (S1 inventory) inputs only where they influence corpus construction
or derived outputs.

* Mutation tests: an application-only asset (static UI, UI tooling, design sources, installer, solution) changes the
  application fingerprint and leaves the corpus inventory unchanged; an asset that a build stage executes or reads
  (glossary, Core/Hybrid code and project files) changes both; corpus-only code changes only the corpus inventory.
* Boundary tests: every application file has a declared class (app_only / both) that matches the corpus inventory,
  and no code executed by a corpus-build stage (Python stages and tools, the KBuildAccel/KBuildVerify project
  closure) names or references an application-only path. A mutated copy in which a stage starts to read one fails.
* Fail closed: missing required application files and project items outside the application roots are refused.
* Exposure: the offline kit (the application release package) records the fingerprint.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from mimamsa_kbuild import REPO, build_inputs
from test_build_inputs import GLOSSARY, _by_name, _included, flip_one_byte
from test_build_inputs import make_copy as corpus_copy

sys.path.insert(0, str(REPO / "app" / "b1" / "build"))
import app_release as AR  # noqa: E402
import c16_s4_offline_kit as KIT  # noqa: E402

APP_ONLY_MUTATIONS = [
    "app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js",
    "app/b1/src/Mimamsa.Web/wwwroot/assets/js/app.js",
    "app/b1/src/Mimamsa.Web/wwwroot/index.html",
    "app/b1/src/Mimamsa.Web/wwwroot/assets/app.css",
    "app/b1/src/Mimamsa.Web/wwwroot/assets/tokens.css",
    "app/b1/Mimamsa.B1.slnx",
    "app/b1/web/gen_tokens.py",
    "app/b1/web/package-lock.json",
    "app/b1/web/vendor.mjs",
    "app/design/tokens/design-tokens.json",
    "app/design/keymap.json",
    "app/design/policies/citation_resolution.json",
    "app/installer/windows/Install-MimamsaDev.ps1",
    "app/installer/windows/Invoke-MimamsaOfflineKit.ps1",
]
# (path, corpus group expected to change): influence corpus construction or derived outputs, or kept in the corpus
# inventory under the earlier owner directive (Web C#, Activation)
BOTH_MUTATIONS = [
    (GLOSSARY, "code:b1_src"),
    ("app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj", "code:b1_src"),
    ("app/b1/src/Mimamsa.Core/Search/Query.cs", "code:b1_src"),
    ("app/b1/src/Mimamsa.Hybrid/E5Embedder.cs", "code:b1_src"),
    ("app/b1/src/Mimamsa.Web/Program.cs", "code:b1_src"),
    ("app/b1/src/Mimamsa.Web/Mimamsa.Web.csproj", "code:b1_src"),
    ("app/b1/src/Mimamsa.Activation/Mimamsa.Activation.csproj", "code:b1_src"),
]
CORPUS_ONLY_MUTATIONS = [
    ("app/kbuild/mimamsa_kbuild/stages.py", "code:kbuild"),
    ("app/kbuild/verify/Program.cs", "code:kbuild"),
    ("app/b1/build/build_sample.py", "code:b1_build_sample"),
]
# Tokens naming an application-only path (path strings and path-join segments).
APP_ONLY_TOKENS = ["wwwroot", "Mimamsa.B1.slnx", "b1/web", "b1\\web", "app/design", "app\\design", '"design"',
                   "'design'", "app/installer", "app\\installer", '"installer"', "'installer'", "design-tokens",
                   "keymap.json", "browser_reserved_keys", "citation_resolution.json", "client_state_and_cache",
                   "gen_tokens", "vendor.mjs", "package-lock"]
# path-join forms of app/b1/web (a bare "web" string is too common: control-channel and installer role names in Core)
APP_ONLY_PATTERNS = [re.compile(r"""["']b1["']\s*[/,]\s*["']web["']""")]
# Reviewed mentions in build-executed code: (repository path, token, reason). Each must still occur (no stale entry).
ALLOWED_MENTIONS = [
    ("app/importer/mimamsa_importer/importer.py", "app/design",
     "docstring of cite(): names the design policy the code implements; the file is not opened"),
    ("app/importer/mimamsa_importer/importer.py", "citation_resolution.json", "same docstring"),
    ("app/b1/src/Mimamsa.Core/Citation/Citations.cs", "app/design", "header comment naming the implemented policy"),
    ("app/b1/src/Mimamsa.Core/Citation/Citations.cs", "citation_resolution.json", "same header comment"),
    ("app/b1/src/Mimamsa.Core/Search/Query.cs", "app/design",
     "header comment citing the design document (03_RESEARCH_WORKSPACE.md) for the query syntax; not opened"),
]
KBUILD_TOOL_PROJECTS = ["app/kbuild/accel/KBuildAccel.csproj", "app/kbuild/verify/KBuildVerify.csproj"]
EXEC_GROUPS = ("code:kbuild", "code:contract", "code:importer", "code:b1_build_sample", "code:restricted_material_tool",
               "code:miml_release_gate", "config:miml_index_pins", "model:b1_hybrid")
SCAN_SUFFIXES = (".py", ".cs", ".csproj", ".props", ".targets", ".json")


def app_files(repo: Path) -> dict[str, str]:
    """{repository-relative path: boundary class} of every file in the application fingerprint."""
    out = {}
    for g in AR.fingerprint(repo)["groups"]:
        if g["name"].startswith("msbuild_implicit:"):
            continue
        for rel, _ in g["entries"]:
            r = g["path"] if g["kind"] == "file" else f"{g['path']}/{rel}"
            out[r] = AR.boundary_class(r)[0]
    return out


def project_closure(repo: Path, roots=KBUILD_TOOL_PROJECTS) -> set[Path]:
    """The ProjectReference closure (project files) of the kbuild .NET tools."""
    todo, seen = [(repo / r).resolve() for r in roots], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for el in ET.parse(p).iter():
            if el.tag.rsplit("}", 1)[-1] == "ProjectReference" and el.get("Include"):
                todo.append((p.parent / el.get("Include").replace("\\", "/")).resolve())
    return seen


def boundary_violations(repo: Path) -> list[str]:
    """Ways a corpus-build stage could read an application-only asset (empty list = the boundary holds)."""
    repo = Path(repo).resolve()
    out = []
    app_only = {r for r, cls in app_files(repo).items() if cls == "app_only"}
    corpus = _included(build_inputs.code_inventory(repo))
    out += [f"app_only file is a corpus input: {r}" for r in sorted(app_only & corpus)]
    # (1) the .NET tools a build stage runs: no project in their closure may own an application-only file
    closure = project_closure(repo)
    for proj in sorted(closure):
        d = proj.parent.relative_to(repo).as_posix() + "/"
        out += [f"kbuild tool project closure includes {proj.relative_to(repo).as_posix()}, which owns app_only {r}"
                for r in sorted(app_only) if r.startswith(d)][:1]
    # (2) build-executed code and data must not name an application-only path
    scan = set()
    inv = _by_name(build_inputs.code_inventory(repo))
    for name in EXEC_GROUPS:
        g = inv[name]
        scan |= {g["path"]} if g["kind"] == "file" else {f"{g['path']}/{r}" for r, _ in g["entries"]}
    for proj in closure:
        d = proj.parent.relative_to(repo).as_posix() + "/"
        scan |= {r for r in corpus if r.startswith(d)}
    scan = {r for r in scan if r.endswith(SCAN_SUFFIXES) and r != "app/kbuild/mimamsa_kbuild/build_inputs.py"}
    allowed = {(p, t) for p, t, _ in ALLOWED_MENTIONS}
    for r in sorted(scan):
        text = (repo / r).read_text(encoding="utf-8", errors="replace")
        for t in APP_ONLY_TOKENS:
            if t in text and (r, t) not in allowed:
                out.append(f"{r} names application-only path token {t!r}")
        out += [f"{r} joins an application-only path ({pat.pattern})" for pat in APP_ONLY_PATTERNS if pat.search(text)]
    return out


def _copy_app_roots(dst: Path) -> Path:
    for g in AR.APP_GROUPS:
        src, to = REPO / g.path, dst / g.path
        if to.exists():
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        if g.kind == "file":
            shutil.copy2(src, to)
        else:
            shutil.copytree(src, to, ignore=lambda _d, n: [x for x in n if x in build_inputs.ARTEFACT_DIRS])
    return dst


@pytest.fixture(scope="module")
def pristine(tmp_path_factory):
    root = _copy_app_roots(corpus_copy(tmp_path_factory.mktemp("apprel") / "outer" / "repo"))
    return root, AR.fingerprint(root), build_inputs.code_inventory(root)


@pytest.fixture
def scratch(pristine, tmp_path):
    root, fp, inv = pristine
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
    assert AR.fingerprint(root) == fp and build_inputs.code_inventory(root) == inv, "scratch copy not restored"


# ------------------------------------------------------------------ the fingerprint itself

def test_fingerprint_is_deterministic_and_copy_faithful(pristine):
    root, fp, _ = pristine
    assert AR.fingerprint(REPO) == AR.fingerprint(REPO) == fp
    assert fp["format"] == AR.FORMAT and len(fp["sha256"]) == 64
    names = [g["name"] for g in fp["groups"]]
    assert names[:len(AR.APP_GROUPS)] == [g.name for g in AR.APP_GROUPS]
    assert all(g["files"] == len(g["entries"]) > 0 for g in fp["groups"])


def test_app_fingerprint_covers_the_application_assets(pristine):
    files = app_files(pristine[0])
    for r in ("app/b1/src/Mimamsa.Web/wwwroot/index.html", "app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js",
              "app/b1/src/Mimamsa.Web/Program.cs", "app/b1/src/Mimamsa.Activation/Program.cs", GLOSSARY,
              "app/b1/web/package-lock.json", "app/design/tokens/design-tokens.json",
              "app/installer/windows/Install-MimamsaDev.ps1", "app/b1/Mimamsa.B1.slnx"):
        assert r in files, r
    assert not any(r.startswith("app/b1/tests/") or "/tests/" in r for r in files)   # test-only files excluded
    assert not any(r.endswith(".md") and r.startswith("app/design/") for r in files)


def test_corpus_inventory_no_longer_holds_the_static_ui_but_keeps_everything_else(pristine):
    root, _fp, inv = pristine
    b1 = {r for r, _ in _by_name(inv)["code:b1_src"]["entries"]}
    assert not any(r.startswith("Mimamsa.Web/wwwroot/") for r in b1)
    assert {"Mimamsa.Web/Program.cs", "Mimamsa.Web/Mimamsa.Web.csproj", "Mimamsa.Activation/Program.cs",
            "Mimamsa.Core/Search/Data/military_glossary.v1.json"} <= b1
    assert _by_name(inv)["code:b1_src"]["detached"] == ["Mimamsa.Web/wwwroot/"]
    assert _by_name(inv)["code:b1_src"]["excluded"] == [] and _by_name(inv)["code:b1_src"]["excluded_files"] == 0
    assert all("detached" not in g for g in inv if g["name"] != "code:b1_src")


# ------------------------------------------------------------------ mutation tests

@pytest.mark.parametrize("rel", APP_ONLY_MUTATIONS)
def test_app_only_mutation_changes_app_fingerprint_not_corpus(pristine, scratch, rel):
    _root, fp, inv = pristine
    work, touch = scratch
    flip_one_byte(touch(rel))
    after = AR.fingerprint(work)
    assert after["sha256"] != fp["sha256"]
    assert build_inputs.code_inventory(work) == inv, f"{rel} must not change the corpus-build inventory"


@pytest.mark.parametrize("rel,group", BOTH_MUTATIONS)
def test_influencing_asset_mutation_changes_both(pristine, scratch, rel, group):
    _root, fp, inv = pristine
    work, touch = scratch
    flip_one_byte(touch(rel))
    assert AR.fingerprint(work)["sha256"] != fp["sha256"]
    b, a = _by_name(inv), _by_name(build_inputs.code_inventory(work))
    assert sorted(n for n in a if a[n]["sha256"] != b[n]["sha256"]) == [group]


@pytest.mark.parametrize("rel,group", CORPUS_ONLY_MUTATIONS)
def test_corpus_only_mutation_leaves_app_fingerprint(pristine, scratch, rel, group):
    _root, fp, inv = pristine
    work, touch = scratch
    flip_one_byte(touch(rel))
    assert AR.fingerprint(work) == fp
    b, a = _by_name(inv), _by_name(build_inputs.code_inventory(work))
    assert sorted(n for n in a if a[n]["sha256"] != b[n]["sha256"]) == [group]


def test_new_and_vendored_ui_files_are_app_inputs_only(pristine, scratch):
    _root, fp, inv = pristine
    work, touch = scratch
    touch("app/b1/src/Mimamsa.Web/wwwroot/vendor")
    v = work / "app/b1/src/Mimamsa.Web/wwwroot/vendor/pdfjs/pdf.min.mjs"
    v.parent.mkdir(parents=True, exist_ok=True)
    v.write_text("export const v = 1;\n", encoding="utf-8")
    a = AR.fingerprint(work)
    assert a["sha256"] != fp["sha256"] and a["wwwroot_vendor_present"] and not fp["wwwroot_vendor_present"]
    assert build_inputs.code_inventory(work) == inv


def test_artefacts_and_line_endings_do_not_change_the_app_fingerprint(pristine, scratch):
    _root, fp, _ = pristine
    work, touch = scratch
    for d in ("app/b1/web/node_modules", "app/b1/src/Mimamsa.Web/obj", "app/b1/src/Mimamsa.Web/bin"):
        touch(d)
        (work / d / "x.bin").parent.mkdir(parents=True, exist_ok=True)
        (work / d / "x.bin").write_bytes(b"generated")
    p = touch("app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js")
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert AR.fingerprint(work) == fp


# ------------------------------------------------------------------ fail closed

@pytest.mark.parametrize("rel", ["app/b1/src/Mimamsa.Web/wwwroot/index.html", "app/b1/src/Mimamsa.Web/Mimamsa.Web.csproj",
                                 "app/b1/web/package-lock.json", "app/design/tokens/design-tokens.json",
                                 "app/b1/Mimamsa.B1.slnx", "app/installer"])
def test_missing_application_input_fails_closed(scratch, rel):
    root, touch = scratch
    p = touch(rel)
    shutil.rmtree(p) if p.is_dir() else p.unlink()
    with pytest.raises(AR.AppReleaseRefused) as exc:
        AR.fingerprint(root)
    assert exc.value.code == "APP_INPUT_MISSING"


def test_project_item_outside_the_application_roots_is_refused(scratch):
    root, touch = scratch
    p = touch("app/b1/src/Mimamsa.Web/Mimamsa.Web.csproj")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "</Project>", '  <ItemGroup><Content Include="..\\..\\..\\..\\outside.js" /></ItemGroup>\n</Project>'), encoding="utf-8")
    with pytest.raises(AR.AppReleaseRefused) as exc:
        AR.fingerprint(root)
    assert exc.value.code == "APP_INPUT_UNDECLARED"


def test_unclassified_application_file_is_refused(monkeypatch, pristine):
    monkeypatch.setattr(AR, "BOUNDARY", [b for b in AR.BOUNDARY if b[0] != "app/design/"])
    with pytest.raises(AR.AppReleaseRefused) as exc:
        AR.fingerprint(pristine[0])
    assert exc.value.code == "APP_INPUT_UNCLASSIFIED"


# ------------------------------------------------------------------ the dependency boundary

def test_boundary_classes_match_the_corpus_inventory(pristine):
    root = pristine[0]
    corpus = _included(build_inputs.code_inventory(root))
    files = app_files(root)
    wrong = [(r, c) for r, c in files.items() if (c == "both") != (r in corpus)]
    assert wrong == []
    assert {c for c in files.values()} == {"app_only", "both"}


def test_kbuild_tool_closure_is_core_and_hybrid_only():
    closure = {p.relative_to(REPO.resolve()).as_posix() for p in project_closure(REPO)}
    assert closure == set(KBUILD_TOOL_PROJECTS) | {"app/b1/src/Mimamsa.Core/Mimamsa.Core.csproj",
                                                   "app/b1/src/Mimamsa.Hybrid/Mimamsa.Hybrid.csproj"}


def test_no_build_stage_reads_an_application_only_asset(pristine):
    assert boundary_violations(pristine[0]) == []
    assert boundary_violations(REPO) == []


def test_allowed_mentions_are_current():
    for path, token, _why in ALLOWED_MENTIONS:
        assert token in (REPO / path).read_text(encoding="utf-8"), (path, token)


@pytest.mark.parametrize("rel,line", [
    ("app/kbuild/mimamsa_kbuild/stages.py",
     'DESIGN_TOKENS = REPO / "app" / "design" / "tokens" / "design-tokens.json"\n'),
    ("app/kbuild/mimamsa_kbuild/real_corpus.py", 'UI = "app/b1/src/Mimamsa.Web/wwwroot/assets/js/research.js"\n'),
    ("app/importer/mimamsa_importer/importer.py", 'KEYS = "app/design/keymap.json"\n'),
    ("app/contract/mimamsa_contract/c16/build_spec.py", 'NPM = Path("x") / "b1" / "web" / "package.json"\n'),
    ("app/b1/src/Mimamsa.Core/Search/Query.cs", '// reads wwwroot/assets/app.css\n'),
    ("app/kbuild/config/RELEASE_DEFAULTS.json", None),
])
def test_boundary_test_catches_a_stage_reading_an_app_only_path(scratch, rel, line):
    root, touch = scratch
    p = touch(rel)
    if line is None:   # data consumed by a stage naming an application-only path
        d = json.loads(p.read_text(encoding="utf-8"))
        d["ui_asset"] = "app/b1/web/gen_tokens.py"
        p.write_text(json.dumps(d), encoding="utf-8")
    else:
        p.write_text(p.read_text(encoding="utf-8") + line, encoding="utf-8")
    assert boundary_violations(root) != []


def test_boundary_test_catches_a_kbuild_tool_linking_the_web_project(scratch):
    root, touch = scratch
    p = touch("app/kbuild/verify/KBuildVerify.csproj")
    s = p.read_text(encoding="utf-8")
    ref = '<ProjectReference Include="..\\..\\b1\\src\\Mimamsa.Hybrid\\Mimamsa.Hybrid.csproj" />'
    assert ref in s
    p.write_text(s.replace(ref, ref + '\n    <ProjectReference Include="..\\..\\b1\\src\\Mimamsa.Web\\Mimamsa.Web.csproj" />'),
                 encoding="utf-8")
    v = boundary_violations(root)
    assert any("Mimamsa.Web.csproj" in x for x in v), v


@pytest.mark.skipif(shutil.which("dotnet") is None, reason=".NET SDK not available")
def test_msbuild_evaluated_items_of_application_projects_are_covered():
    """MSBuild's own evaluation of every application project: every consumed repository file (Compile, Content incl.
    wwwroot, EmbeddedResource, None, imported project files) is in the application fingerprint."""
    files = set(app_files(REPO))
    repo = REPO.resolve()
    seen_ui = False
    for rel in sorted(f for f in files if f.endswith(".csproj")):
        out = subprocess.run(["dotnet", "msbuild", str(repo / rel), "-nologo", "-getItem:Compile", "-getItem:EmbeddedResource",
                              "-getItem:Content", "-getItem:None", "-getProperty:MSBuildAllProjects"],
                             capture_output=True, text=True, timeout=300)
        assert out.returncode == 0, out.stderr[-400:]
        d = json.loads(out.stdout)
        consumed = [Path(i["FullPath"]).resolve() for items in d["Items"].values() for i in items]
        consumed += [Path(x).resolve() for x in d["Properties"]["MSBuildAllProjects"].split(";") if x]
        for f in consumed:
            if f.is_relative_to(repo):
                r = f.relative_to(repo).as_posix()
                assert r in files, f"{rel}: MSBuild consumes {r}, which is not in the application fingerprint"
                seen_ui |= r.startswith("app/b1/src/Mimamsa.Web/wwwroot/")
    assert seen_ui


# ------------------------------------------------------------------ exposure in the application release package

def test_offline_kit_records_the_application_fingerprint(tmp_path):
    kit = tmp_path / "kit"
    kit.mkdir()
    summary = KIT.application_release(kit)
    full = json.loads((kit / KIT.APP_RELEASE_FILE).read_text(encoding="utf-8"))
    assert summary == AR.summary(full) and summary["sha256"] == AR.fingerprint(REPO)["sha256"]
    KIT.write_sums(kit)
    assert KIT.verify(kit)["ok"]
    src = Path(KIT.__file__).read_text(encoding="utf-8")
    assert re.search(r'"application_release":\s*app_summary', src), "KIT_MANIFEST.json must carry the fingerprint"
