"""C16 Stage 4 S4-05: build and verify a self-contained OFFLINE TEST KIT for the isolated Windows host rehearsal.

    python -I app/b1/build/c16_s4_offline_kit.py build  --out <kit dir> --work <scratch dir> [--configuration Release]
                                                        [--no-build] [--wheelhouse <dir>] [--allow-dirty]
    python -I app/b1/build/c16_s4_offline_kit.py verify --kit <kit dir>

The kit packages what CI already runs for S3-C and the C16 S3 integrated acceptance (the J1 journey), so the same steps
run on an isolated offline Windows host without the repository, the build tools or a network:

  bin/web, bin/activation            dotnet publish (win-x64, framework-dependent) of Mimamsa.Web and Mimamsa.Activation
  source/                            `git archive` of the committed sources the drivers and journeys read (app/ without
                                     evidence, PoC and design; config/restricted_material.json; docs/ops/c16), plus the
                                     PREBUILT test assembly folder (source/app/b1/tests/Mimamsa.Tests/bin/<cfg>/net10.0)
  media/releases/G1..G4, releases.json  four development-signed releases + development trust lists (export-media)
  media/syn/                         the SYN fixture site and fixture_map.json (MIMAMSA_TEST_SITE / MIMAMSA_TEST_MAP)
  wheels/                            OPTIONAL: Python wheels for app/importer/requirements.txt (only if --wheelhouse given;
                                     this builder never downloads anything)
  Invoke-MimamsaOfflineKit.ps1       the host-side runner (verify, python env, journey, install, preflight, uninstall)
  APPLICATION_RELEASE.json           application-release fingerprint of the sources the application was published
                                     from (app/b1/build/app_release.py; owner decision B6); summary in KIT_MANIFEST.json
  KIT_MANIFEST.json                  what the kit is, from which commit, what it does NOT contain, prerequisites
  SHA256SUMS                         sha256 of every other file ("<sha>  <relative path>", sorted, '/' separators)

DEVELOPMENT KEYS AND TEST DATA ONLY: the releases are signed with the public development seed the test suites use; no
production key, trust list, operational data, restricted material or HF access is involved. Nothing here runs a drill.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import app_release  # noqa: E402  (owner decision B6: application-release fingerprint)

APP_RELEASE_FILE = "APPLICATION_RELEASE.json"
FORMAT = "mimamsa-offline-test-kit/1"
SOURCE_PATHS = ["app", "config/restricted_material.json", "docs/ops/c16"]
SOURCE_EXCLUDE = ["app/b1/evidence", "app/poc", "app/design"]
NOT_INCLUDED = [
    ".NET 10 SDK (offline installer; needed for `dotnet test` of the prebuilt test assembly)",
    ".NET 10 ASP.NET Core runtime (part of the SDK)",
    "PostgreSQL 18 server and client tools (offline installer; same major as pg_dump/pg_restore)",
    "Python 3.12 (offline installer)",
    "Python wheels for app/importer/requirements.txt unless wheels/ is present (prepare on the connected media machine: "
    "pip download --only-binary=:all: --platform win_amd64 --python-version 3.12 -r app/importer/requirements.txt -d wheels)",
    "any production key, operational trust list, operational database, real corpus or restricted material",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(cmd: list[str], cwd: Path = REPO, env: dict | None = None) -> str:
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(cmd[:4])} ...\n{(p.stdout + p.stderr)[-3000:]}")
    return p.stdout


def outside_repo(d: Path, what: str) -> Path:
    d = d.resolve()
    if d == REPO or REPO in d.parents:
        raise SystemExit(f"{what} must be outside the repository")
    return d


def write_sums(kit: Path) -> int:
    rels = sorted(p.relative_to(kit).as_posix() for p in kit.rglob("*") if p.is_file())
    lines = [f"{sha256(kit / rel)}  {rel}" for rel in rels if rel != "SHA256SUMS"]
    (kit / "SHA256SUMS").write_text("".join(x + "\n" for x in lines), encoding="ascii")
    return len(lines)


def verify(kit: Path) -> dict:
    kit = kit.resolve()
    sums = kit / "SHA256SUMS"
    if not sums.is_file():
        return {"ok": False, "error": "SHA256SUMS missing"}
    listed: dict[str, str] = {}
    for line in sums.read_text(encoding="ascii").splitlines():
        sha, _, rel = line.partition("  ")
        if len(sha) != 64 or not rel or rel.startswith("/") or "\\" in rel or ".." in rel.split("/"):
            return {"ok": False, "error": f"malformed or unsafe line: {line[:80]}"}
        if rel in listed:
            return {"ok": False, "error": f"duplicate entry: {rel}"}
        listed[rel] = sha
    present = {p.relative_to(kit).as_posix() for p in kit.rglob("*") if p.is_file()} - {"SHA256SUMS"}
    missing = sorted(set(listed) - present)
    extra = sorted(present - set(listed))
    bad = sorted(rel for rel, sha in listed.items() if rel in present and sha256(kit / rel) != sha)
    return {"ok": not (missing or extra or bad), "files": len(listed), "missing": missing[:20], "unlisted": extra[:20],
            "hash_mismatch": bad[:20], "sha256sums_sha256": sha256(sums)}


def application_release(kit: Path, repo: Path = REPO) -> dict:
    """Write the full application-release fingerprint into the kit and return the summary for KIT_MANIFEST.json.
    Taken from the working tree the application is published from (fails closed: APP_INPUT_* refuses the kit)."""
    try:
        rec = app_release.fingerprint(repo)
    except app_release.AppReleaseRefused as exc:
        raise SystemExit(f"application-release fingerprint refused: {exc.code}: {exc.message}")
    (kit / APP_RELEASE_FILE).write_text(json.dumps(rec, indent=1, sort_keys=True), encoding="utf-8")
    return app_release.summary(rec)


def build(a) -> int:
    kit = outside_repo(Path(a.out), "--out")
    work = outside_repo(Path(a.work), "--work")
    if kit.exists() and any(kit.iterdir()):
        raise SystemExit("--out must be empty or absent")
    kit.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    commit = run(["git", "rev-parse", "HEAD"]).strip()
    dirty = bool(run(["git", "status", "--porcelain", "--untracked-files=no"]).strip())
    if dirty and not a.allow_dirty:
        raise SystemExit("the working tree has uncommitted changes: commit first (the kit records one commit)")
    cfg = a.configuration
    app_summary = application_release(kit)   # before publishing: the sources dotnet publish reads
    log = lambda m: print(f"[{datetime.now():%H:%M:%S}] {m}", file=sys.stderr, flush=True)

    if not a.no_build:
        log("dotnet build (solution)")
        run(["dotnet", "build", "-c", cfg, "-m:2", "-nologo", "-v", "q", str(REPO / "app" / "b1" / "Mimamsa.B1.slnx")])
    for name, proj in (("web", "Mimamsa.Web"), ("activation", "Mimamsa.Activation")):
        log(f"dotnet publish {proj}")
        run(["dotnet", "publish", str(REPO / "app" / "b1" / "src" / proj / f"{proj}.csproj"), "-c", cfg, "-r", "win-x64",
             "--self-contained", "false", "-m:2", "-nologo", "-v", "q", "-o", str(kit / "bin" / name)])

    log("source snapshot (git archive of the commit)")
    spec = SOURCE_PATHS + [f":(exclude){x}" for x in SOURCE_EXCLUDE]
    tar_bytes = subprocess.run(["git", "archive", "--format=tar", commit, "--", *spec], cwd=str(REPO), capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as t:
        for m in t.getmembers():
            if not (m.isfile() or m.isdir()) or m.name.startswith("/") or ".." in Path(m.name).parts:
                raise SystemExit(f"unexpected archive member: {m.name}")
        t.extractall(kit / "source", filter="data")
    tests_bin = REPO / "app" / "b1" / "tests" / "Mimamsa.Tests" / "bin" / cfg / "net10.0"
    if not (tests_bin / "Mimamsa.Tests.dll").is_file():
        raise SystemExit(f"prebuilt test assembly missing: {tests_bin} (build {cfg} first)")
    shutil.copytree(tests_bin, kit / "source" / "app" / "b1" / "tests" / "Mimamsa.Tests" / "bin" / cfg / "net10.0")

    log("release media (four development-signed releases)")
    py = sys.executable
    run([py, "-I", str(REPO / "app" / "b1" / "build" / "c16_s3c_restore.py"), "export-media", "--work", str(work / "media-build"),
         "--out", str(kit / "media" / "releases")])
    log("SYN fixture site")
    run([py, "-I", str(REPO / "app" / "b1" / "build" / "build_fixture_site.py"), "--out", str(kit / "media" / "syn")])
    for leftover in ("bundle-r1", "bundle-r2"):
        if (kit / "media" / "syn" / leftover).exists():
            shutil.rmtree(kit / "media" / "syn" / leftover)

    wheels = 0
    if a.wheelhouse:
        src = Path(a.wheelhouse).resolve()
        for w in sorted(src.glob("*.whl")):
            (kit / "wheels").mkdir(exist_ok=True)
            shutil.copy2(w, kit / "wheels" / w.name)
            wheels += 1
    shutil.copy2(REPO / "app" / "installer" / "windows" / "Invoke-MimamsaOfflineKit.ps1", kit / "Invoke-MimamsaOfflineKit.ps1")

    manifest = {
        "format": FORMAT, "record_kind": "c16_s4_offline_test_kit",
        "purpose": "S4-05 isolated offline Windows host rehearsal: S3-C restore journey + C16 S3 integrated acceptance (J1), "
                   "development installer under virtual service accounts, ACL/DB probe matrices, filled-volume preflight",
        "level": "FIXTURE (development keys, test data); a run on the OG-1 target host is labelled as such by the operator",
        "commit": commit, "configuration": cfg,
        "application_release": app_summary, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "built_on": {"os": platform.platform(), "python": platform.python_version()},
        "keys": "development seed only (public test value used by the test suites); no production key",
        "contents": {
            "bin/web": "Mimamsa.Web publish (win-x64, framework-dependent)",
            "bin/activation": "Mimamsa.Activation publish (win-x64, framework-dependent)",
            "source": f"git archive {commit[:12]} of {', '.join(SOURCE_PATHS)} (excluding {', '.join(SOURCE_EXCLUDE)}) "
                      f"+ prebuilt source/app/b1/tests/Mimamsa.Tests/bin/{cfg}/net10.0",
            "media/releases": "G1..G4 development-signed releases and development trust lists (releases.json)",
            "media/syn": "SYN fixture site (site/, fixture_map.json)",
            "wheels": f"{wheels} wheel(s)" if wheels else "not included",
            "Invoke-MimamsaOfflineKit.ps1": "host-side runner",
            APP_RELEASE_FILE: "application-release fingerprint (separate from corpus-build fingerprints; owner decision B6)",
        },
        "prerequisites_not_included": NOT_INCLUDED,
        "never_on_the_development_host": ["power-loss drill", "destructive drills", "installer phases (services, virtual accounts, firewall)",
                                          "filled-volume VHDX preflight"],
        "runbook": "source/docs/ops/c16/OFFLINE_INSTALL_RESTORE_RUNBOOK.md",
    }
    (kit / "KIT_MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    n = write_sums(kit)
    v = verify(kit)
    size = sum(p.stat().st_size for p in kit.rglob("*") if p.is_file())
    print(json.dumps({"ok": v["ok"], "kit": str(kit), "files": n, "bytes": size, "commit": commit,
                      "sha256sums_sha256": v.get("sha256sums_sha256"), "kit_manifest_sha256": sha256(kit / "KIT_MANIFEST.json")}, indent=1))
    return 0 if v["ok"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--work", required=True)
    b.add_argument("--configuration", default="Release")
    b.add_argument("--no-build", action="store_true")
    b.add_argument("--wheelhouse")
    b.add_argument("--allow-dirty", action="store_true")
    v = sub.add_parser("verify")
    v.add_argument("--kit", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        return build(a)
    r = verify(Path(a.kit))
    print(json.dumps(r, indent=1))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
