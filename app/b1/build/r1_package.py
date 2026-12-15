"""R1 (Research Edition) B4: build and verify the offline Windows APPLICATION PACKAGE.

    python -I app/b1/build/r1_package.py build  --out <package dir> --pdfjs-dist <pdfjs-dist 6.5.438 dir>
                                                --model <model dir> --model-license <LICENSE file>
                                                [--configuration Release] [--allow-dirty]
    python -I app/b1/build/r1_package.py verify --package <package dir>

Contents (every file is listed in SHA256SUMS; `verify` recomputes them and refuses missing, extra or changed files):

  bin/web, bin/activation        dotnet publish (win-x64, framework-dependent) of Mimamsa.Web and Mimamsa.Activation,
                                 with the PDF.js 6.5.438 bundle vendored into bin/web/wwwroot/vendor/pdfjs (checked
                                 against its own SHA256SUMS: without it the browser app cannot start)
  model/<name>/                  the local research model, checked against its MODEL_SHA256SUMS before copying (the app
                                 also refuses a model whose files do not match), with LICENSE and NOTICE
  installer/                     the Windows development installer and its acceptance scripts (app/installer/windows)
  config/r1.appsettings.example.json  the R1 settings (assistant ON, generated synthesis OFF), no secrets
  docs/                          the R1 operator runbook and release notes
  APPLICATION_RELEASE.json       application-release fingerprint of the sources published (app_release.py)
  PACKAGE_MANIFEST.json          what this is, from which commit, what it does NOT contain, prerequisites
  SHA256SUMS                     "<sha256>  <relative path>" for every other file, sorted, '/' separators

NOT contained, by design: the corpus (delivered as a separately SIGNED release bundle and imported with the activation
tool), any key, trust list, password, database or restricted material, the .NET runtime, PostgreSQL. Nothing is
downloaded: every input is a local directory given on the command line.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c16_s4_offline_kit import REPO, application_release, outside_repo, run, sha256, verify, write_sums  # noqa: E402

PDFJS_VERSION = "6.5.438"
MODEL_SUMS = "MODEL_SHA256SUMS"
DOCS = ["docs/ops/r1/R1_OPERATOR_RUNBOOK.md", "docs/ops/r1/R1_RELEASE_NOTES_DRAFT.md"]
NOT_CONTAINED = [
    "the corpus: a separately signed release bundle, imported with Mimamsa.Activation (runbook)",
    "any production or development key, trust list, password, database or restricted material",
    "the .NET 10 runtime (ASP.NET Core) and PostgreSQL: prerequisites installed separately",
    "a production signature: this package is unsigned (Authenticode and release signing are owner gates)",
]


def log(m: str) -> None:
    print(f"[r1_package] {m}", flush=True)


def read_sums(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line.rstrip())   # sha256sum text ("  ") or binary (" *") form
        sha, rel = (m.group(1), m.group(2)) if m else ("", "")
        if not rel or ".." in rel.replace("\\", "/").split("/"):
            raise SystemExit(f"malformed line in {path}: {line[:80]}")
        out[rel.replace("\\", "/")] = sha.lower()
    return out


def check_tree(root: Path, sums_name: str, what: str, precompressed: bool = False) -> int:
    """Every file under root other than the sums file must be listed and match; every listed file must exist. With
    precompressed, the publish step's .gz/.br copies of a listed file are accepted (each .gz must decompress to the
    listed bytes; .br, which the standard library cannot read, is covered by the package SHA256SUMS)."""
    listed = read_sums(root / sums_name)
    present = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} - {sums_name}
    if precompressed:
        derived = {r for r in present if r.endswith((".gz", ".br")) and r[:-3] in listed}
        for r in derived:
            if r.endswith(".gz") and hashlib.sha256(gzip.decompress((root / r).read_bytes())).hexdigest() != listed[r[:-3]]:
                raise SystemExit(f"{what}: {r} does not decompress to the listed {r[:-3]}")
        present -= derived
    missing, extra = sorted(set(listed) - present), sorted(present - set(listed))
    bad = sorted(r for r, s in listed.items() if r in present and sha256(root / r) != s)
    if missing or extra or bad:
        raise SystemExit(f"{what} does not match its {sums_name}: missing {missing[:5]} unlisted {extra[:5]} changed {bad[:5]}")
    return len(listed)


def build(a) -> int:
    pkg = outside_repo(Path(a.out), "--out")
    if pkg.exists() and any(pkg.iterdir()):
        raise SystemExit("--out must be empty or absent")
    pdfjs, model, lic = Path(a.pdfjs_dist).resolve(), Path(a.model).resolve(), Path(a.model_license).resolve()
    meta = json.loads((pdfjs / "package.json").read_text(encoding="utf-8"))
    if meta.get("name") != "pdfjs-dist" or meta.get("version") != PDFJS_VERSION:
        raise SystemExit(f"--pdfjs-dist must be pdfjs-dist {PDFJS_VERSION} (found {meta.get('name')} {meta.get('version')})")
    if not (model / MODEL_SUMS).is_file():
        raise SystemExit(f"--model has no {MODEL_SUMS}")
    nmodel = check_tree(model, MODEL_SUMS, "the model folder")
    if not lic.is_file():
        raise SystemExit("--model-license is not a file")
    commit = run(["git", "rev-parse", "HEAD"]).strip()
    dirty = [x for x in run(["git", "status", "--porcelain", "--untracked-files=no"]).splitlines() if x.strip()]
    if dirty and not a.allow_dirty:
        raise SystemExit(f"the working tree has uncommitted changes ({len(dirty)}); commit them or pass --allow-dirty")
    pkg.mkdir(parents=True, exist_ok=True)
    app_summary = application_release(pkg)

    log("vendor PDF.js into wwwroot (app/b1/web/vendor.mjs)")
    run(["node", str(REPO / "app" / "b1" / "web" / "vendor.mjs"), str(pdfjs)])
    for name, proj in (("web", "Mimamsa.Web"), ("activation", "Mimamsa.Activation")):
        log(f"dotnet publish {proj}")
        run(["dotnet", "publish", str(REPO / "app" / "b1" / "src" / proj / f"{proj}.csproj"), "-c", a.configuration, "-r", "win-x64",
             "--self-contained", "false", "-m:2", "-nologo", "-v", "q", "-o", str(pkg / "bin" / name)])
    vend = pkg / "bin" / "web" / "wwwroot" / "vendor" / "pdfjs"
    if not (vend / "pdf.min.mjs").is_file():
        raise SystemExit("the published web application has no PDF.js bundle (wwwroot/vendor/pdfjs): the app would not start")
    npdf = check_tree(vend, "SHA256SUMS", "the vendored PDF.js bundle", precompressed=True)
    for dll in ("Microsoft.ML.OnnxRuntime.dll", "Microsoft.ML.OnnxRuntimeGenAI.dll"):
        if not any((pkg / "bin" / "web").rglob(dll)):
            raise SystemExit(f"the published web application lacks {dll} (local research model runtime)")

    log(f"model ({nmodel} files, checked against {MODEL_SUMS})")
    mdst = pkg / "model" / model.name
    shutil.copytree(model, mdst)
    check_tree(mdst, MODEL_SUMS, "the copied model")
    shutil.copy2(lic, pkg / "model" / "LICENSE")
    (pkg / "model" / "NOTICE").write_text(
        "The local research model is Qwen3-1.7B (Qwen team, Alibaba Cloud), licensed under the Apache License 2.0 (see LICENSE),\n"
        f"in the ONNX Runtime GenAI int4 CPU export ({model.name}) published as onnx-community/Qwen3-1.7B-ONNX.\n"
        "It is used unmodified. In Mimamsa it plans searches and selects passages only; it does not write answer text\n"
        "unless generated synthesis is switched on, which this release does not do.\n", encoding="utf-8")

    log("installer, configuration example and documents")
    shutil.copytree(REPO / "app" / "installer" / "windows", pkg / "installer")
    (pkg / "config").mkdir()
    (pkg / "config" / "r1.appsettings.example.json").write_text(json.dumps({
        "Mimamsa": {
            "Site": "<DATA>\\site", "RestrictedRegister": "<DATA>\\config\\restricted_material.json",
            "Text": {"Store": "disk", "Dir": "<DATA>\\work\\text-store"}, "Search": {"IndexDir": "<DATA>\\work\\search-index"},
            "Research": {"Agent": {"Enabled": True, "ModelPath": f"<APP>\\model\\{model.name}", "Synthesis": False}},
            "Feedback": {"Path": "<DATA>\\feedback\\feedback.jsonl"},
            "Db": "set through the environment or the service configuration, never in this file"}}, indent=2), encoding="utf-8")
    (pkg / "docs").mkdir()
    for d in DOCS:
        shutil.copy2(REPO / d, pkg / "docs" / Path(d).name)

    (pkg / "PACKAGE_MANIFEST.json").write_text(json.dumps({
        "what": "Mimamsa Research Edition R1: offline Windows application package (development build, unsigned)",
        "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "commit": commit, "dirty_files": len(dirty), "configuration": a.configuration,
        "application_release": app_summary, "pdfjs": {"version": PDFJS_VERSION, "files": npdf},
        "model": {"name": model.name, "files": nmodel, "license": "Apache-2.0"},
        "assistant": {"enabled": True, "generated_synthesis": False},
        "not_contained": NOT_CONTAINED,
        "prerequisites": ["Windows 10/11 x64", ".NET 10 ASP.NET Core runtime", "PostgreSQL 18", "a signed corpus release bundle",
                          "about 4 GiB free RAM for the local model while the assistant runs"],
    }, indent=1), encoding="utf-8")
    n = write_sums(pkg)
    r = verify(pkg)
    if not r["ok"]:
        raise SystemExit(f"the package does not verify after building: {r}")
    log(f"package ready: {n} files, SHA256SUMS {r['sha256sums_sha256']}")
    print(json.dumps({"ok": True, "package": str(pkg), "files": n, "sha256sums_sha256": r["sha256sums_sha256"], "commit": commit}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--pdfjs-dist", required=True)
    b.add_argument("--model", required=True)
    b.add_argument("--model-license", required=True)
    b.add_argument("--configuration", default="Release")
    b.add_argument("--allow-dirty", action="store_true")
    v = sp.add_parser("verify")
    v.add_argument("--package", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        return build(a)
    r = verify(Path(a.package))
    print(json.dumps(r, indent=1))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
