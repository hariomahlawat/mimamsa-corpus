"""Application-release fingerprint (owner decision B6, 2026-12-10).

    python -I app/b1/build/app_release.py [--repo <dir>] [--out <file>]

Owner decision B6: "Bind Web/wwwroot and other application assets to a separate application-release fingerprint.
Include them in corpus-build fingerprints wherever they influence corpus construction or derived outputs. Document
the dependency boundary."

This module defines that fingerprint. It reuses the corpus-build inventory rule of
app/kbuild/mimamsa_kbuild/build_inputs.py (every file under a declared root, read from the working tree, minus
generated build artefacts and reviewed exclusions; text hashed LF-normalised; MSBuild/NuGet/SDK files found from any
project directory upward become inputs, above the repository they are refused; project items outside the roots are
refused). It is deliberately kept OUTSIDE the corpus-build roots, so a change to this file or to an application-only
asset never changes the corpus (S1) digest.

Dependency boundary (BOUNDARY below; the record V3A_FIXES/R2_B6_APP_RELEASE_FINGERPRINT.md has the table):
* app_only: shipped with or used to produce the application, read by no corpus-build stage. In the application
  fingerprint only; a reviewed exclusion of (or outside) the corpus inventory.
* both: application code that a corpus-build stage also executes or reads (Mimamsa.Core, Mimamsa.Hybrid are linked
  by KBuildAccel/KBuildVerify), or that the corpus inventory keeps under an earlier owner directive (Mimamsa.Web
  C# and Mimamsa.Activation: "every functional retrieval input").
The boundary test (app/kbuild/tests/test_app_release.py) fails if a build stage starts to read an app_only path.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
_KBUILD = REPO / "app" / "kbuild"
if str(_KBUILD) not in sys.path:
    sys.path.insert(0, str(_KBUILD))

from mimamsa_kbuild import build_inputs as bi  # noqa: E402
from mimamsa_kbuild.errors import BuildRefused  # noqa: E402
from mimamsa_kbuild.fsutil import sha256_bytes  # noqa: E402

RULE = "mimamsa-app-release-fingerprint/1"
FORMAT = "mimamsa-application-release-fingerprint/1"

APP_GROUPS = [
    bi.Group("app:b1_src", "app/b1/src",
             "Mimamsa.Web (host, API, wwwroot static UI incl. a vendored PDF.js if present), Mimamsa.Activation, and the "
             "Mimamsa.Core / Mimamsa.Hybrid libraries they link (all published into the application)",
             required=("Mimamsa.Web/Mimamsa.Web.csproj", "Mimamsa.Web/Program.cs", "Mimamsa.Web/wwwroot/index.html",
                       "Mimamsa.Web/wwwroot/assets/app.css", "Mimamsa.Web/wwwroot/assets/tokens.css",
                       "Mimamsa.Activation/Mimamsa.Activation.csproj", "Mimamsa.Activation/Program.cs",
                       "Mimamsa.Core/Mimamsa.Core.csproj", "Mimamsa.Hybrid/Mimamsa.Hybrid.csproj")),
    bi.Group("app:b1_solution", "app/b1/Mimamsa.B1.slnx", "solution built before publish (offline kit)", kind="file"),
    # HK-2 (R1.1): files MSBuild imports implicitly; they set deterministic output, path mapping, lock files and the SDK
    bi.Group("app:msbuild_props", "app/b1/Directory.Build.props", "MSBuild properties for every app/b1 project (HK-2)", kind="file"),
    bi.Group("app:msbuild_targets", "app/b1/Directory.Build.targets", "MSBuild targets for every app/b1 project (HK-2)", kind="file"),
    bi.Group("app:sdk_pin", "global.json", ".NET SDK pin (HK-2)", kind="file"),
    bi.Group("app:web_tooling", "app/b1/web",
             "UI asset tooling: gen_tokens.py (writes wwwroot/assets/tokens.css), vendor.mjs and the npm pins "
             "(package.json, package-lock.json) that produce wwwroot/vendor",
             required=("gen_tokens.py", "vendor.mjs", "package.json", "package-lock.json")),
    bi.Group("app:design_sources", "app/design",
             "machine-readable design sources of shipped assets: design tokens (input of gen_tokens.py), keymap, "
             "reserved browser keys, client and citation-resolution policies",
             exclude=(("*.md", "design documentation"), ("tests/", "unit tests")),
             required=("tokens/design-tokens.json",)),
    bi.Group("app:installer", "app/installer",
             "installer and offline-kit runner scripts shipped with the application",
             required=("windows/Install-MimamsaDev.ps1", "windows/Invoke-MimamsaOfflineKit.ps1")),
]

# The dependency boundary: (repository-relative path prefix, class, reason). Every application-fingerprint file must
# fall under exactly the most specific prefix; the boundary test checks it against the actual corpus inventory.
BOUNDARY = [
    ("app/b1/src/Mimamsa.Core/", "both",
     "linked by KBuildAccel (S6) and KBuildVerify (S6/S9): search, glossary, segmenter, ranking; also shipped"),
    ("app/b1/src/Mimamsa.Hybrid/", "both", "linked by KBuildVerify (S6 vectors, S9 checks); also shipped"),
    ("app/b1/src/Mimamsa.Web/wwwroot/", "app_only",
     "static UI (HTML, CSS, JS, vendored PDF.js): served by the web host only; no build stage reads it"),
    ("app/b1/src/Mimamsa.Web/", "both",
     "web host and retrieval API C#, csproj: not executed by kbuild; kept in the corpus inventory under the earlier "
     "owner directive (every functional retrieval input)"),
    ("app/b1/src/Mimamsa.Activation/", "both",
     "activation tool: not executed by kbuild; kept in the corpus inventory under the same earlier directive"),
    ("app/b1/Mimamsa.B1.slnx", "app_only", "solution file: kbuild builds KBuildAccel/KBuildVerify projects directly"),
    ("app/b1/Directory.Build.props", "both", "imported implicitly by every app/b1 project, the kbuild ones included (HK-2)"),
    ("app/b1/Directory.Build.targets", "both", "imported implicitly by every app/b1 project, the kbuild ones included (HK-2)"),
    ("global.json", "both", "SDK pin read by every dotnet invocation in the repository (HK-2)"),
    ("app/b1/web/", "app_only", "UI asset tooling and npm pins: no build stage reads them"),
    ("app/design/", "app_only", "design sources of UI assets: no build stage reads them"),
    ("app/installer/", "app_only", "installer scripts: no build stage reads them"),
]


class AppReleaseRefused(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


def boundary_class(rel: str) -> tuple[str, str]:
    """(class, reason) of the most specific BOUNDARY prefix covering a repository-relative path."""
    hits = [b for b in BOUNDARY if rel == b[0] or (b[0].endswith("/") and rel.startswith(b[0]))]
    if not hits:
        raise AppReleaseRefused("APP_INPUT_UNCLASSIFIED", f"{rel} has no dependency-boundary class")
    p, cls, why = max(hits, key=lambda b: len(b[0]))
    return cls, why


def app_only_prefixes() -> list[str]:
    return [p for p, cls, _ in BOUNDARY if cls == "app_only"]


def _translate(exc: BuildRefused) -> AppReleaseRefused:
    code = exc.code.replace("BUILD_INPUT_", "APP_INPUT_")
    return AppReleaseRefused(code, exc.message)


def fingerprint(repo: Path = REPO) -> dict:
    """The application-release fingerprint record (deterministic; fails closed like the corpus inventory)."""
    repo = Path(repo).resolve()
    groups, projects = [], []
    roots = [((repo / g.path).resolve(), g) for g in APP_GROUPS if g.kind == "dir"]
    try:
        for g in APP_GROUPS:
            files, excluded = bi.group_files(repo, g)
            entries = [[rel, bi._digest(p.read_bytes())] for rel, p in files]
            projects += [p for _rel, p in files if p.name.endswith(bi.PROJECT_SUFFIXES)]
            groups.append({"name": g.name, "path": g.path, "kind": g.kind, "consumers": g.consumers,
                           "excluded": [pat for pat, _ in g.exclude], "excluded_files": excluded, "files": len(entries),
                           "sha256": sha256_bytes("\n".join(f"{r} {s}" for r, s in entries).encode("utf-8")),
                           "entries": entries})
        for p in projects:
            bi._check_project_paths(repo, p, roots)
        for p in bi._implicit_files(repo, {p.parent for p in projects if p.suffix.endswith("proj")}):
            rel = p.relative_to(repo).as_posix()
            sha = bi._digest(p.read_bytes())
            groups.append({"name": f"msbuild_implicit:{rel}", "path": rel, "kind": "file",
                           "consumers": "implicitly imported by MSBuild/NuGet/SDK for the application projects",
                           "excluded": [], "excluded_files": 0, "files": 1,
                           "sha256": sha256_bytes(f"{p.name} {sha}".encode("utf-8")), "entries": [[p.name, sha]]})
    except BuildRefused as exc:
        raise _translate(exc) from None
    for g in groups:
        if g["name"].startswith("msbuild_implicit:"):
            continue
        for rel, _sha in g["entries"]:
            boundary_class(g["path"] if g["kind"] == "file" else f"{g['path']}/{rel}")   # every file classified
    rule = rule_record()
    digest = sha256_bytes(json.dumps({"rule": rule, "groups": [[g["name"], g["path"], g["sha256"]] for g in groups]},
                                     sort_keys=True, separators=(",", ":")).encode("utf-8"))
    vendor = repo / "app/b1/src/Mimamsa.Web/wwwroot/vendor"
    return {"format": FORMAT, "record_kind": "application_release_fingerprint", "rule": rule, "sha256": digest,
            "wwwroot_vendor_present": vendor.is_dir() and any(vendor.iterdir()),
            "corpus_build_relation": "separate from the corpus-build (kbuild S1) inventory; files classed 'both' in "
                                     "the boundary are also corpus-build inputs (owner decision B6)",
            "groups": groups}


def summary(rec: dict) -> dict:
    """The compact form recorded in a release/kit manifest (group digests, no per-file entries)."""
    return {"format": rec["format"], "rule": rec["rule"]["rule"], "sha256": rec["sha256"],
            "wwwroot_vendor_present": rec["wwwroot_vendor_present"],
            "groups": {g["name"]: {"sha256": g["sha256"], "files": g["files"]} for g in rec["groups"]}}


def rule_record() -> dict:
    return {"rule": RULE, "base_rule": bi.RULE, "artefact_dirs": sorted(bi.ARTEFACT_DIRS),
            "artefact_suffixes": list(bi.ARTEFACT_SUFFIXES), "msbuild_implicit": list(bi.MSBUILD_IMPLICIT),
            "content_normalisation": "CRLF->LF for files without a NUL byte; others raw",
            "groups": [{"name": g.name, "path": g.path, "kind": g.kind, "excluded": [p for p, _ in g.exclude],
                        "required": list(g.required)} for g in APP_GROUPS]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=REPO)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    try:
        rec = fingerprint(a.repo)
    except AppReleaseRefused as exc:
        print(json.dumps({"ok": False, "code": exc.code, "message": exc.message}, indent=1))
        return 2
    data = json.dumps(rec, indent=1, sort_keys=True).encode("utf-8")
    if a.out:
        a.out.write_bytes(data)
    print(json.dumps({"ok": True, **summary(rec)}, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
