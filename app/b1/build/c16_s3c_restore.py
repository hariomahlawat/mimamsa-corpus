"""C16 Tranche B Stage 3 S3-C: the REAL RESTORE TEST on development/test data (B07 + B08; FIXTURE acceptance level, SG-5).

    python -I app/b1/build/c16_s3c_restore.py run --work <dir outside the repo> [--configuration Release] [--evidence <json>]
    python -I app/b1/build/c16_s3c_restore.py setup-site --site <dir>                              (called by the journey)
    python -I app/b1/build/c16_s3c_restore.py import --site <dir> --release <name> --context <json> [--stage-only]
    python -I app/b1/build/c16_s3c_restore.py import-delta --site <dir> --release <name> --context <json> [--stage-only] [--policy active|retained]
    python -I app/b1/build/c16_s3c_restore.py exclude --site <dir> --sequence <n> [--doc D]... [--sha S]...
    python -I app/b1/build/c16_s3c_restore.py export-media --work <dir> --out <dir>                (C16 S4 offline test kit)

C16 S4 (offline test kit, S4-05): `run --media <dir>` uses release media exported earlier by `export-media` (the four
development-signed releases and their development trust lists, with releases.json) instead of building them, so the
journey runs on an offline host without the kbuild build tools; `run --tests <Mimamsa.Tests.dll>` runs the prebuilt
test assembly instead of the test project. Without these options the behaviour is unchanged.

Environment (never printed): MIMAMSA_TEST_DB (Npgsql DSN of the application role, owner of the disposable c16s3c_*
databases), MIMAMSA_TEST_PG_ADMIN (role administrator), MIMAMSA_PG_BIN (pg_dump/pg_restore), MIMAMSA_TEST_SITE (a SYN
site whose data seeds the source database). Development keys only; nothing touches an operational site, database, key or
trust list; no HF access.

The driver builds four development-signed releases with B02 (G1 = cp1-fixture, G2..G4 = cp1-slice content under distinct
release ids and sequences) and hands them, as RELEASE MEDIA, to the C# journey (Mimamsa.Tests S3cRestoreJourneyTests),
which: installs a site (layout, measured preflight, hardened database, I-3 migration on a clone), imports and STAGES each
release with the production `stage` command, activates through the journal, prunes (retention), rolls back, accepts
exclusions, serves; takes an encrypted backup; continues (activation and exclusion after the backup) and copies the
append-only stores separately; DESTROYS the site; restores onto a fresh isolated installation; re-imports the journal-head
release from media, stages it, recovers; and proves the restored site serves exactly what the destroyed site last served,
with every exclusion intact. Negative drills (wrong key, tampering, truncation, partial and stale media) run first.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
for p in (REPO / "app" / "contract", REPO / "app" / "importer", REPO / "app" / "kbuild"):
    sys.path.insert(0, str(p))

import c16_cp1_slice as cp1  # noqa: E402  (the CP-1 driver: development keys, exclusion store, B02 builds)


def build_releases(work: Path) -> dict:
    # V3A-05 gate: these CP-1 fixture-mirror releases are built under the FIXTURE-ONLY MIML arrangement (fixture_miml.py);
    # kbuild refuses that arrangement for any real pinned corpus build
    from fixture_miml import fixture_miml
    with fixture_miml(work):
        return _build_releases(work)


def _build_releases(work: Path) -> dict:
    from mimamsa_kbuild.cli import build_accel, run_build
    from mimamsa_kbuild.fixture_mirror import prepare
    key = work / "keys" / "release-dev.key"
    key.parent.mkdir(parents=True, exist_ok=True)
    key.write_text(cp1.DEV_RELEASE_SEED + "\n", encoding="ascii")
    accel = build_accel(work / "tools")
    out = {}
    plan = [("G1", "positive", "cp1-fixture.spec.json", None), ("G2", "cp1", "cp1-slice.spec.json", None),
            ("G3", "cp1", "cp1-slice.spec.json", 3), ("G4", "cp1", "cp1-slice.spec.json", 4),
            # C16 S4-01: G5 (a DELTA on G4) arrives AFTER both withdrawals on the restored site; it is applied, staged and
            # activated there, and the 45-route sweep must still withhold both withdrawn copies
            ("G5", "cp1", "cp1-slice.spec.json", 5)]
    mirrors = {}
    for name, exchange, spec_file, seq in plan:
        mirror = mirrors.get(exchange)
        if mirror is None:
            mirror = work / f"mirror-{exchange}"
            prepare(mirror, exchange=exchange)
            mirrors[exchange] = mirror
        spec = json.loads((REPO / "app" / "kbuild" / "specs" / spec_file).read_text(encoding="utf-8"))
        if seq is not None:   # the same content under a distinct release id and sequence (a later release)
            spec["release"]["release_id"] = spec["release"]["release_id"][:-8] + f"{seq:08d}"
            spec["release"]["release_sequence"] = seq
            spec["build_id"] = spec["build_id"] + f"-s3c{seq}"
            spec["output_dir"] = spec["output_dir"] + f"-s3c{seq}"
        run_build(spec, work / f"out-{name}", mirror=mirror, dev_key=key, accel=accel, apply_budget=False)
        root = work / f"out-{name}" / spec["output_dir"]
        out[name] = {"release_id": spec["release"]["release_id"], "release_sequence": spec["release"]["release_sequence"],
                     "bundle": str(root / "S8" / "bundle"), "trust": str(root / "S8" / "dev-trust" / "trust_list.json"),
                     "expected_activation": json.loads((root / "S9" / "VERIFY.json").read_text(encoding="utf-8"))["expected_activation"]}
        # C16 S4-01: G2 and G3 are also built as DELTAs (G2 on G1, G3 on the FULL G2); site A imports them FROM the
        # deltas (`import --prefer-delta`), so every later journey phase runs on delta-applied generations
        base = {"G2": ("G1", "active"), "G3": ("G2", "retained"), "G5": ("G4", "active")}.get(name)
        if base is not None:
            dspec = json.loads(json.dumps(spec))
            dspec["release"].update(base_mode="DELTA", base_release_id=out[base[0]]["release_id"])
            dspec["build_id"] += "-delta"
            dspec["output_dir"] += "-delta"
            run_build(dspec, work / f"out-{name}d", mirror=mirror, dev_key=key, accel=accel, apply_budget=False,
                      base_bundle=Path(out[base[0]]["bundle"]))
            droot = work / f"out-{name}d" / dspec["output_dir"]
            # base policy: G2's base G1 is ACTIVE when it is imported; G3's base G2 is staged but not yet activated
            # (the journey imports every release before the journal activates any), so it is applied as "retained"
            out[name]["delta"] = {"bundle": str(droot / "S8" / "bundle"), "base": base[0], "policy": base[1]}
    return out


def export_media(work: Path, out: Path) -> dict:
    """C16 S4: build the releases (G1-G5) and copy them, with their development trust lists, under `out` (relative paths in
    releases.json). Development keys and test data only."""
    import shutil
    releases = build_releases(work)
    out.mkdir(parents=True, exist_ok=True)
    index = {}
    for name, r in releases.items():
        shutil.copytree(r["bundle"], out / name / "bundle", dirs_exist_ok=False)
        (out / name / "dev-trust").mkdir(parents=True, exist_ok=True)
        shutil.copy2(r["trust"], out / name / "dev-trust" / "trust_list.json")
        index[name] = {**{k: r[k] for k in ("release_id", "release_sequence", "expected_activation")},
                       "bundle": f"{name}/bundle", "trust": f"{name}/dev-trust/trust_list.json"}
        # S4 integration (#98 offline kit x #100 DELTA): carry the DELTA bundle too, otherwise `run --media` would
        # silently fall back to FULL imports and the journey would stop exercising delta-applied generations
        if r.get("delta"):
            shutil.copytree(r["delta"]["bundle"], out / name / "delta-bundle", dirs_exist_ok=False)
            index[name]["delta"] = {"bundle": f"{name}/delta-bundle", "base": r["delta"]["base"], "policy": r["delta"]["policy"]}
    (out / "releases.json").write_text(json.dumps(index, indent=1, sort_keys=True), encoding="utf-8")
    return index


def load_media(media: Path, work: Path) -> dict:
    """C16 S4: release media exported by `export-media` (paths made absolute); writes the development release key the
    acceptance refusal matrix re-signs with, as build_releases does."""
    key = work / "keys" / "release-dev.key"
    key.parent.mkdir(parents=True, exist_ok=True)
    key.write_text(cp1.DEV_RELEASE_SEED + "\n", encoding="ascii")
    index = json.loads((media / "releases.json").read_text(encoding="utf-8"))
    out = {}
    for name, r in index.items():
        out[name] = {**r, "bundle": str((media / r["bundle"]).resolve()), "trust": str((media / r["trust"]).resolve())}
        if r.get("delta"):
            out[name]["delta"] = {**r["delta"], "bundle": str((media / r["delta"]["bundle"]).resolve())}
    # G2, G3 and G5 must arrive with their DELTA bundles (S4-01); media exported before the integration lacks them
    missing = [n for n in ("G2", "G3", "G5") if n in out and not out[n].get("delta")]
    if missing:
        raise SystemExit(f"release media lacks DELTA bundles for {missing}; re-run export-media with this build")
    return out


def setup_site(site: Path) -> None:
    from mimamsa_importer import configure_site
    configure_site(site, exclusion_channel="signed")
    (site / "trust").mkdir(parents=True, exist_ok=True)
    (site / "trust" / "TRUST_LIST.json").write_text(json.dumps(cp1.register_trust_list(), sort_keys=True), encoding="utf-8")
    cp1.append_exclusion(site, 1, [])


def import_one(site: Path, release: dict, stage_only: bool, *, releases: dict | None = None, name: str | None = None,
               prefer_delta: bool = False, work: Path | None = None) -> dict:
    if prefer_delta and release.get("delta"):
        import c16_s4_delta as s4d
        return s4d.import_compared(site, releases, name, stage_only, work)
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import import_release
    reg = register_from_bytes(cp1.REGISTER_PATH.read_bytes(), "config/restricted_material.json")
    trust = parse_trust_list(json.loads(Path(release["trust"]).read_text(encoding="utf-8")))
    r = import_release(Path(release["bundle"]), site, trust_list=trust, mode="development", register=reg,
                       exclusions=cp1.exclusion_state(site), stage_only=stage_only)
    ok = r.staged if stage_only else r.activated
    return {"ok": bool(ok), "release_id": r.release_id, "staged": r.staged, "activated": r.activated, "refused": r.refused_reasons}


def import_delta(site: Path, releases: dict, name: str, stage_only: bool, work: Path, policy: str | None = None) -> dict:
    """C16 MKR-1 (additive): apply release `name` FROM ITS DELTA at `site` WITHOUT the FULL comparison import on a site
    copy that `import --prefer-delta` makes (at full-corpus scale that copy doubles disk and time; FULL-vs-DELTA
    equivalence is measured separately by c16_s4_delta.py real-sample). The importer's private work folder (where the
    full state is rebuilt) is placed under the journey's work directory, not the OS temporary folder."""
    import time
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import ImporterError, import_release
    rel = releases[name]
    d = rel["delta"]
    pol = policy or d["policy"]
    reg = register_from_bytes(cp1.REGISTER_PATH.read_bytes(), "config/restricted_material.json")
    trust = parse_trust_list(json.loads(Path(rel["trust"]).read_text(encoding="utf-8")))
    tmp = work / "import-work"
    tmp.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        r = import_release(Path(d["bundle"]), site, trust_list=trust, mode="development", register=reg,
                           exclusions=cp1.exclusion_state(site), stage_only=stage_only,
                           base_bundle=Path(releases[d["base"]]["bundle"]), delta_base=pol, work_dir=tmp)
        out = {"release_id": r.release_id, "staged": r.staged, "activated": r.activated, "noop": r.noop,
               "refused": [str(x)[:300] for x in r.refused_reasons], "contract_errors": list(r.contract_errors)}
    except ImporterError as exc:
        out = {"release_id": rel["release_id"], "staged": False, "activated": False, "noop": False,
               "importer_error": str(exc)[:300], "refused": [], "contract_errors": []}
    out["ms"] = int((time.perf_counter() - t0) * 1000)
    ok = out["staged"] if stage_only else out["activated"]
    return {"ok": bool(ok), "applied_from_delta": True, "delta_base": d["base"], "delta_policy": pol, **out}


def cmd_run(a) -> int:
    work = Path(a.work).resolve()
    if REPO in work.parents or work == REPO:
        raise SystemExit("--work must be outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    for k in ("MIMAMSA_TEST_DB", "MIMAMSA_PG_BIN", "MIMAMSA_TEST_SITE"):
        if not os.environ.get(k):
            raise SystemExit(f"{k} is required")
    releases = load_media(Path(a.media), work) if a.media else build_releases(work)
    acceptance = None
    if a.acceptance:
        # C16 S3 integrated acceptance (step 11, B01): the importer refusal matrix over the newest release (G4), with
        # the older G2 for the stale case; asserted again row by row inside the C# journey
        import c16_s3_acceptance as acc
        refusals = acc.refusals(Path(releases["G4"]["bundle"]), Path(releases["G4"]["trust"]), work / "keys" / "release-dev.key",
                                work / "refusals", Path(releases["G2"]["bundle"]), "FIXTURE")
        acceptance = str(work / "importer-refusals.json")
        Path(acceptance).write_text(json.dumps(refusals, indent=1, sort_keys=True), encoding="utf-8")
        # C16 S4-01: the DELTA refusal matrix (asserted row by row in the C# journey)
        import c16_s4_delta as s4d
        dref = s4d.refusals(releases, work / "keys" / "release-dev.key", work / "delta-refusals", "FIXTURE")
        (work / "delta-refusals.json").write_text(json.dumps(dref, indent=1, sort_keys=True), encoding="utf-8")
    import c16_cases as cc
    from mimamsa_contract.c16 import adapters
    context = {
        "work": str(work), "results": str(work / "journey-results.json"), "python": sys.executable, "driver": str(Path(__file__).resolve()),
        "cp1_driver": str(Path(cp1.__file__).resolve()), "register": str(cp1.REGISTER_PATH),
        "contracts": str(REPO / "app" / "contract" / "fixtures" / "c16" / "v2_1" / "component_contracts"),
        "releases": releases, "admitted_doc": cc.DOC_A, "held_doc": cc.DOC_B, "c16_only_doc": adapters.local_doc_id(cc.h(cc.Corpus().e)),
        "admitted_query": "appellant relied on section 69",
        "acceptance": bool(a.acceptance), "importer_refusals": acceptance,
        "delta_refusals": str(work / "delta-refusals.json") if a.acceptance else None,
    }
    ctx_path = work / "context.json"
    ctx_path.write_text(json.dumps(context, indent=1, sort_keys=True), encoding="utf-8")
    env = dict(os.environ, MIMAMSA_S3C_CONTEXT=str(ctx_path))
    if a.tests and a.tests.endswith(".dll"):   # C16 S4 offline kit: the prebuilt test assembly (no project, no build)
        cmd = ["dotnet", "test", str(Path(a.tests).resolve()), "--filter", "FullyQualifiedName~S3cRestoreJourneyTests", "--logger", "console;verbosity=normal"]
    else:
        cmd = ["dotnet", "test", a.tests or str(REPO / "app" / "b1" / "tests" / "Mimamsa.Tests"), "-c", a.configuration, "--no-build", "-nologo",
               "--filter", "FullyQualifiedName~S3cRestoreJourneyTests", "--logger", "console;verbosity=normal"]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=3600)
    (work / "journey.log").write_text(p.stdout + p.stderr, encoding="utf-8")
    if p.returncode != 0:
        raise SystemExit("S3-C restore journey failed; see " + str(work / "journey.log") + "\n" + p.stdout[-6000:])
    res = json.loads(Path(context["results"]).read_text(encoding="utf-8"))
    ev = {"integrated_acceptance": bool(a.acceptance), "acceptance_level": "FIXTURE (SG-5): S3-C real restore test on isolated development sites with development keys and "
                              "test data; not the owner's offline Windows host (FG-REAL-RESTORE-TEST stays open: OG-8)",
          "releases": {k: {x: v[x] for x in ("release_id", "release_sequence", "expected_activation")} for k, v in releases.items()},
          "release_build_miml": None if a.media else __import__("fixture_miml").LABEL,
          "journey": res}
    text = json.dumps(ev, indent=1, sort_keys=True)
    (work / "restore-evidence.json").write_text(text, encoding="utf-8")
    if a.evidence:
        Path(a.evidence).parent.mkdir(parents=True, exist_ok=True)
        Path(a.evidence).write_text(text.replace(str(work), "<work>").replace(str(work).replace("\\", "\\\\"), "<work>") + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "checks": len(res.get("checks", {}))}, sort_keys=True))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--work", required=True)
    r.add_argument("--evidence")
    r.add_argument("--configuration", default="Debug")
    r.add_argument("--acceptance", action="store_true", help="C16 S3 integrated acceptance phases (refusal matrix, every surface, live swap, vectors)")
    r.add_argument("--media", help="C16 S4: release media from export-media (no release build)")
    r.add_argument("--tests", help="C16 S4: Mimamsa.Tests.dll (prebuilt) or test project path")
    m = sub.add_parser("export-media")
    m.add_argument("--work", required=True)
    m.add_argument("--out", required=True)
    s = sub.add_parser("setup-site")
    s.add_argument("--site", required=True)
    i = sub.add_parser("import")
    i.add_argument("--site", required=True)
    i.add_argument("--release", required=True)
    i.add_argument("--context", required=True)
    i.add_argument("--stage-only", action="store_true")
    i.add_argument("--prefer-delta", action="store_true", help="C16 S4-01: import the release from its DELTA (compared with a FULL import)")
    idl = sub.add_parser("import-delta", help="C16 MKR-1: apply a release from its DELTA, without the FULL comparison copy")
    idl.add_argument("--site", required=True)
    idl.add_argument("--release", required=True)
    idl.add_argument("--context", required=True)
    idl.add_argument("--stage-only", action="store_true")
    idl.add_argument("--policy", choices=["active", "retained"], help="base policy (default: the context's delta.policy)")
    e = sub.add_parser("exclude")
    e.add_argument("--site", required=True)
    e.add_argument("--sequence", type=int, required=True)
    e.add_argument("--doc", action="append", default=[])
    e.add_argument("--sha", action="append", default=[])
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return cmd_run(a)
    if a.cmd == "export-media":
        work, out = Path(a.work).resolve(), Path(a.out).resolve()
        for d in (work, out):
            if REPO in d.parents or d == REPO:
                raise SystemExit("--work and --out must be outside the repository")
        work.mkdir(parents=True, exist_ok=True)
        print(json.dumps({"ok": True, "releases": sorted(export_media(work, out))}))
        return 0
    if a.cmd == "setup-site":
        setup_site(Path(a.site))
        print(json.dumps({"ok": True}))
        return 0
    if a.cmd == "import":
        ctx = json.loads(Path(a.context).read_text(encoding="utf-8"))
        res = import_one(Path(a.site), ctx["releases"][a.release], a.stage_only, releases=ctx["releases"], name=a.release,
                         prefer_delta=a.prefer_delta, work=Path(ctx["work"]))
        print(json.dumps(res, sort_keys=True))
        return 0 if res["ok"] else 2
    if a.cmd == "import-delta":
        ctx = json.loads(Path(a.context).read_text(encoding="utf-8"))
        res = import_delta(Path(a.site), ctx["releases"], a.release, a.stage_only, Path(ctx["work"]), a.policy)
        print(json.dumps(res, sort_keys=True))
        return 0 if res["ok"] else 2
    ack = cp1.append_exclusion(Path(a.site), a.sequence, a.doc, a.sha)
    print(json.dumps({"ok": True, "sequence": ack.get("sequence")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
