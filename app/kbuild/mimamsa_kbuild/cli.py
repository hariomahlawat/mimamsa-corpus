"""Command line.

    python -m mimamsa_kbuild build --spec <spec.json> --out-root <dir> [--source-mirror <dir>] [--dev-key <file>]
                                   [--accel-tool <KBuildAccel.dll>] [--from <stage>] [--dry-run]
    python -m mimamsa_kbuild prepare-fixture-mirror --out <dir>      CP-1 fixture sources as an offline HF mirror
    python -m mimamsa_kbuild build-accel --artifacts <dir>           build the .NET S6 helper (local NuGet cache)
    python -m mimamsa_kbuild budget --spec <spec.json>               apply the resource budget and print what the OS reports
    python -m mimamsa_kbuild measure-host                            measured CPUs/memory for the spec's resources block
    python -m mimamsa_kbuild build-vectors --site <site> --model-dir <dir> --model-sha <sha> --out <dir> [--cache <file>]
                                   [--generation <id>] [--threads N] [--tool <KBuildVerify.dll>]
                                   central vector pack (C16 S3-B; the site never embeds the corpus)
    python -m mimamsa_kbuild build-model-release --pack <dir> --model-dir <dir> --release-id <id> --release-sequence <n>
                                   --out <dir> --dev-key <file> [--model-manifest <json>] [--model-id <label>]
                                   DEVELOPMENT intelligence release signed under purpose "model" (B10; production refuses it)
    python -m mimamsa_kbuild real-corpus --dry-run --hf-cache <dir> [--revision <40-hex>] --out-json <f> [--out-md <f>]
                                   S4-03 step 1: population counts at the canonical head (metadata only, read-only;
                                   the revision is recorded, never pinned)

Outputs go under --out-root (never into the repository). Exit codes: 0 built, 2 refused, 1 usage or internal error.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from . import KBUILD_DIR, VERSION
from .errors import BuildRefused
from .fsutil import json_pretty, write_atomic


def _load_spec(path: Path) -> dict:
    from mimamsa_contract.bundle import strict_loads
    return strict_loads(Path(path).read_text(encoding="utf-8"))


def default_accel_dll(artifacts: Path) -> Path:
    return Path(artifacts) / "bin" / "KBuildAccel" / "release" / "KBuildAccel.dll"


def build_accel(artifacts: Path) -> Path:
    proj = KBUILD_DIR / "accel" / "KBuildAccel.csproj"
    p = subprocess.run(["dotnet", "build", str(proj), "-c", "Release", "--artifacts-path", str(artifacts), "-nologo", "-v", "q"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise BuildRefused("BUILD_TOOL_BUILD_FAILED", (p.stdout + p.stderr)[-800:])
    from .verify import build_verify_tool   # C16 S3-B: KBuildVerify (central B04 checks, central vector packs) beside it
    build_verify_tool(artifacts)
    return default_accel_dll(artifacts)


def make_context(spec: dict, out_root: Path, mirror, dev_key, accel, *, apply: bool = True, fetch_plan=None, hf_cache=None,
                 base_bundle=None, hf_transport=None, product=None):
    from .engine import BuildContext
    from .resources import apply_budget, effective_budget, measure_host
    budget = effective_budget(spec, measure_host(out_root))
    if apply:
        apply_budget(budget)
    res = lambda p: Path(p).resolve() if p else None  # noqa: E731
    return BuildContext(spec=spec, out_root=Path(out_root).resolve(), mirror=res(mirror), dev_key_path=res(dev_key),
                        accel_tool=res(accel), budget=budget, fetch_plan=res(fetch_plan), hf_cache=res(hf_cache),
                        base_bundle=res(base_bundle), hf_transport=hf_transport, product=res(product))


def run_build(spec: dict, out_root: Path, *, mirror=None, dev_key=None, accel=None, from_stage=None, apply_budget: bool = True,
              fetch_plan=None, hf_cache=None, base_bundle=None, hf_transport=None, lock=None, product=None) -> dict:
    """Run (or resume) a build. Raises BuildRefused. Returns the engine result plus the build record path.

    R2 gate-5 (C1, whole-transaction lock): ONE build-root lock is held from before the start-of-run cleanup until
    after the atomic BUILD_RECORD.json replacement, on every outcome (BUILT, REFUSED, CRASHED): the stage cleanup, the
    stages, any refusal evidence (refusals/), the final evidence reads (_miml_record, _observed) and the record write
    all happen under it. A contender refused BUILD_ROOT_LOCKED raises before anything is written: no BUILD_RECORD, no
    refusals/ file, no stage or partial directory. `lock`: an already-held BuildRootLock for this build root (main()
    takes it before writing the dev key or the accelerator tool); the caller then releases it."""
    from mimamsa_contract.c16 import build_spec as bs

    from . import engine, stages
    from .buildlock import BuildRootLock
    ctx = make_context(spec, out_root, mirror, dev_key, accel, apply=apply_budget, fetch_plan=fetch_plan, hf_cache=hf_cache,
                       base_bundle=base_bundle, hf_transport=hf_transport, product=product)
    issues = bs.spec_issues(spec)   # fail before anything is written (S0 re-checks and records)
    if issues:
        raise BuildRefused(issues[0].code, issues[0].message, "S0", [{"code": i.code, "message": i.message} for i in issues])
    own = lock is None
    if own:
        lock = BuildRootLock(ctx.build_root, spec.get("build_id")).acquire()   # BUILD_ROOT_LOCKED: raises, writes nothing
    elif not lock.held or lock.path.parent.resolve() != ctx.build_root.resolve():
        raise BuildRefused("BUILD_ROOT_LOCK_INVALID", "the lock handed to run_build is not a held lock on this build root")
    try:
        ctx.build_lock = lock
        t0 = time.perf_counter()
        ctx.record.update(record_kind="kbuild_build_record", tool={"name": "mimamsa_kbuild", "version": VERSION},
                          spec_sha256=bs.spec_sha256(spec), build_id=spec["build_id"], release_id=spec["release"]["release_id"],
                          inputs=spec["inputs"], budget=ctx.budget.as_dict(), from_stage=from_stage,
                          # attribution: this run's holder record (run_id) and, after a killed attempt, its predecessor
                          build_lock={**lock.record(), "holder": lock.holder, "scope": "whole_transaction"})
        from . import miml_integration
        miml_integration.capture_environment()   # one environment snapshot for the whole invocation (P2 4.1)
        try:
            res = engine.run(ctx, stages.STAGES, stages.FRESH, from_stage=from_stage)
            ctx.record.update(outcome="BUILT", seconds=round(time.perf_counter() - t0, 3))
            return {**res, "record": str(ctx.build_root / "BUILD_RECORD.json"), "context": ctx}
        except BuildRefused as exc:
            ctx.record.update(outcome="REFUSED", refusal=exc.as_dict(), seconds=round(time.perf_counter() - t0, 3))
            raise
        except Exception as exc:   # R2 pre-check diagnosis: an unexpected error is recorded (type and stage only; no message)
            ctx.record.update(outcome="CRASHED", crash={"type": type(exc).__name__, "stage": ctx.stage_in_progress},
                              seconds=round(time.perf_counter() - t0, 3))
            raise
        finally:
            miml_integration.release_environment()
            # still under the lock (C1): the final evidence reads and the atomic BUILD_RECORD.json replacement
            ctx.record["stages_ran_this_run"] = list(ctx.stages_ran)
            _write_record(ctx)
    finally:
        ctx.build_lock = None
        if own:
            lock.release()   # only after BUILD_RECORD.json has been replaced


def _write_record(ctx) -> None:
    stats = ctx.record.pop("_fetch_stats", None)
    if stats is not None:
        ctx.record["fetch"] = stats.as_dict()
    ctx.record["resources_observed"] = _observed(ctx)
    ctx.record["miml"] = _miml_record(ctx)
    ctx.build_root.mkdir(parents=True, exist_ok=True)
    write_atomic(ctx.build_root / "BUILD_RECORD.json", json_pretty(ctx.record))


def _miml_record(ctx) -> dict:
    """R2 gate integration: the S0 MIML binding (corpus revision, eligibility register revisions, authenticated index
    digests), the S2 reconcile record (report hash, counts) and the S4 pre-check / S7 coverage summaries, as published
    by those stages (BUILD_RECORD)."""
    from . import miml_integration as miml
    from .engine import STAGE_IDS
    out = {}
    refused_at = ((ctx.record.get("refusal") or ctx.record.get("crash") or {}).get("stage")
                  if ctx.record.get("outcome") != "BUILT" else None)
    from .stages import MIML_GATE_REPORT
    for key, sid, name in (("binding", "S0", miml.BINDING_FILE), ("reconcile", "S2", miml.RECONCILE_RECORD),
                           ("precheck", "S4", miml.PRECHECK_FILE), ("precheck_coverage", "S7", miml.COVERAGE_FILE),
                           # R2 gate-5 (C4): the S8 gate implementation and the fresh signing-run reconcile
                           ("s8_gate_implementation", "S8", MIML_GATE_REPORT),
                           ("signing_reconcile", "S8", miml.SIGNING_RECONCILE_RECORD)):
        # on a refusal, a stage at or after the refusing one may hold an older build's output: not recorded
        if ctx.record.get("outcome") != "BUILT" and (refused_at not in STAGE_IDS or STAGE_IDS.index(sid) >= STAGE_IDS.index(refused_at)):
            out[key] = None
            continue
        try:
            d = json.loads((ctx.stage_dir(sid) / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            out[key] = None
            continue
        if key == "precheck_coverage":
            d = {k: v for k, v in d.items() if k != "s8_only"} | {"s8_only": {p: v["files"] for p, v in d.get("s8_only", {}).items()}}
        if key == "s8_gate_implementation":
            d = d.get("gate_implementation")
        out[key] = d
    return out


def _observed(ctx) -> dict:
    """Resource use observed for this process (shared-host record, SG-6): peak working set and CPU seconds."""
    out = {}
    try:
        import psutil   # optional
        p = psutil.Process()
        mi = p.memory_info()
        out.update(peak_working_set_bytes=getattr(mi, "peak_wset", None) or mi.rss, cpu_seconds=round(sum(p.cpu_times()[:2]), 1))
    except Exception:
        try:
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            h = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                out["peak_working_set_bytes"] = int(pmc.PeakWorkingSetSize)
        except Exception:
            pass
    try:
        import time as _t
        out.setdefault("cpu_seconds", round(_t.process_time(), 1))
    except Exception:
        pass
    try:
        from .fsutil import files_under
        out["build_root_bytes"] = sum(p.stat().st_size for p in files_under(ctx.build_root)) if ctx.build_root.exists() else 0
    except Exception:
        pass
    return out


def dry_run(spec: dict, out_root: Path, *, mirror=None, dev_key=None, accel=None, fetch_plan=None, hf_cache=None, base_bundle=None,
            product=None) -> dict:
    """What would be fetched (counts per source) and which stages would run. Writes nothing and, for a real-corpus
    build, uses no network (counts come from the pinned plan)."""
    from mimamsa_contract.c16 import build_spec as bs

    from . import completeness_register, engine, held_copies, real_corpus, stages
    ctx = make_context(spec, out_root, mirror, dev_key, accel, apply=False, fetch_plan=fetch_plan, hf_cache=hf_cache,
                       base_bundle=base_bundle, product=product)
    issues = [{"code": i.code, "message": i.message} for i in bs.spec_issues(spec)] + stages.spec_support_issues(spec)
    out = {"build_id": spec["build_id"], "spec_sha256": bs.spec_sha256(spec), "spec_issues": issues, "writes": "nothing (dry run)"}
    if issues:
        return out
    plan, _ = real_corpus.load_plan(ctx.fetch_plan, spec)
    if plan is not None:
        out["sources"] = real_corpus.plan_counts(plan)
        out["producer_generations"] = [{"corpus_generation_id": g["corpus_generation_id"], "hf_revision": g["hf_revision"]}
                                       for g in spec["inputs"]["producer_generations"]]
        out["network"] = "none in a dry run; S1 fetches only the pinned revisions above"
        held = held_copies.load_pinned(spec, stages.INPUT_REPO)   # refuses a pin mismatch or a malformed register
        if held is not None:
            ids = set(plan["canonical"]["doc_ids"])
            count = lambda key: {v: sum(1 for e in held.entries if e[key] == v) for v in sorted({e[key] for e in held.entries})}  # noqa: E731
            out["held_copies"] = {"tool": held_copies.TOOL, "sha256": held.sha256, "entries": len(held.entries),
                                  "entries_in_selection": sum(1 for e in held.entries if e["doc_id"] in ids),
                                  "by_reason": count("reason"), "by_disposition": count("disposition"),
                                  "note": "held at S2 only when the fetched bytes hash to the listed sha256 (exact doc_id + sha256)"}
        est = completeness_register.load_pinned(spec, stages.INPUT_REPO)   # refuses a pin mismatch or a malformed register
        if est is not None:
            ids = set(plan["canonical"]["doc_ids"])
            out["completeness_register"] = {
                "tool": completeness_register.TOOL, "sha256": est.sha256, "method": est.register["method"],
                "method_version": est.register["method_version"], "entries": len(est.entries),
                "entries_in_selection": sum(1 for e in est.entries if e["doc_id"] in ids),
                "by_qualification_class": {v: sum(1 for e in est.entries if e["qualification_class"] == v)
                                           for v in sorted({e["qualification_class"] for e in est.entries})},
                "note": "COMPLETE at S2 only for the listed (doc_id, sha256) with the listed bytes and page count and "
                        "this build's own F-2 class COMPLETE_TAIL"}
        manifests = engine.load_manifests(ctx) if ctx.build_root.exists() else {}
        out["stages_to_run"] = engine.plan(ctx, manifests, stages.FRESH, set())
        out["budget"] = ctx.budget.as_dict()
        return out
    try:
        inv, _ = stages.collect_inventory(ctx, dry_run=True)
        out["sources"] = [{"repo": h["repo"], "revision": h["revision"], "files": len(h["files"]), "bytes": sum(f["bytes"] for f in h["files"]),
                           "by_area": _areas(h["files"])} for h in inv["hf"]]
        out["producer_generations"] = [{"corpus_generation_id": g["corpus_generation_id"], "files": len(g["declared_files"]),
                                        "receipts": len(g["receipts"])} for g in inv["producer_generations"]]
        out["local_inputs"] = len(inv["local_inputs"])
    except BuildRefused as exc:
        out["sources_refused"] = exc.as_dict()
    manifests = engine.load_manifests(ctx) if ctx.build_root.exists() else {}
    out["stages_to_run"] = engine.plan(ctx, manifests, stages.FRESH, set()) if not out.get("sources_refused") else [s for s, _ in bs.STAGES]
    out["budget"] = ctx.budget.as_dict()
    return out


def stage_import(bundle: Path, trust: Path, site: Path) -> dict:
    """B01 stage_only import of a signed development bundle into an isolated site: the generation is written and
    verified but ACTIVE is not switched (activation is the journal's job, B06). Refuses an existing site directory."""
    from mimamsa_contract.restricted import load_register
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import configure_site, import_release
    site = Path(site).resolve()
    if site.exists() and any(site.iterdir()):
        raise SystemExit("stage-import needs a new, empty, isolated site directory")
    t0 = time.perf_counter()
    configure_site(site, exclusion_channel="none")
    res = import_release(Path(bundle).resolve(), site, trust_list=parse_trust_list(json.loads(Path(trust).read_text(encoding="utf-8"))),
                         mode="development", register=load_register(), stage_only=True)
    c16 = res.c16 or {}
    gens = sorted(p.name for p in (site / "generations").iterdir()) if (site / "generations").is_dir() else []
    return {"stage_only": True, "staged": getattr(res, "staged", None), "activated": res.activated, "active_file_present": (site / "ACTIVE").exists(),
            "refused_reasons": res.refused_reasons, "release_id": res.release_id, "generations": gens,
            "verified": {k: len(v) for k, v in sorted(res.verified.items())},
            "unresolved_by_kind": {k: sum(1 for u in res.unresolved if u["kind"] == k) for k in sorted({u["kind"] for u in res.unresolved})},
            "c16_active": c16.get("active"), "c16_codes": c16.get("codes"), "accounting_digests": c16.get("accounting_digests"),
            "seconds": round(time.perf_counter() - t0, 1)}


def _real_corpus(a) -> int:
    if not a.dry_run:
        print(json.dumps({"outcome": "REFUSED", "code": "DRY_RUN_ONLY",
                          "message": "real-corpus implements --dry-run only; a real build runs `build --spec` on a pinned revision"}), file=sys.stderr)
        return 2
    from datetime import datetime, timezone

    from .population import dry_run, render_markdown
    try:
        res = dry_run(cache_root=a.hf_cache.resolve(), revision=a.revision, read_additions=a.read_additions,
                      now=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    except BuildRefused as exc:
        print(json.dumps({"outcome": "REFUSED", **exc.as_dict()}, indent=1), file=sys.stderr)
        return 2
    a.out_json.write_text(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if a.out_md:
        a.out_md.write_text(render_markdown(res), encoding="utf-8", newline="\n")
    print(json.dumps({"outcome": "DRY_RUN", "revision": res["revision"]["commit"], "canonical": res["canonical"]["documents"],
                      "eligible": res["eligible"]["documents"]}, indent=1))
    return 0


def _areas(files):
    areas: dict[str, int] = {}
    for f in files:
        parts = f["path"].split("/")
        key = "/".join(parts[:2]) if parts[0] in ("v1", "exchanges") else parts[0]
        areas[key] = areas.get(key, 0) + 1
    return dict(sorted(areas.items()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="mimamsa_kbuild")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--spec", type=Path, required=True)
    b.add_argument("--out-root", type=Path, required=True)
    b.add_argument("--source-mirror", type=Path)
    b.add_argument("--dev-key", type=Path, help="development Ed25519 seed (hex); created if absent. Default <out-root>/dev-keys/release-dev.key")
    b.add_argument("--accel-tool", type=Path, help="KBuildAccel.dll; default <out-root>/tools/dotnet build (built on first use)")
    b.add_argument("--from", dest="from_stage", choices=[f"S{i}" for i in range(10)])
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--fetch-plan", type=Path, help="real corpus: the fetch plan the spec pins (tool mimamsa_kbuild.fetch_plan)")
    b.add_argument("--hf-cache", type=Path, help="real corpus: content-addressed HF fetch cache, e.g. E:/Mimamsa-Data/c16s3a/cache")
    b.add_argument("--base-bundle", type=Path, help="DELTA: the signed FULL base release (its S8/bundle)")
    b.add_argument("--product", type=Path, help="contract 2.2: folder with PRODUCT_INPUTS.json and the files it pins (tool mimamsa_kbuild.product_inputs)")
    m = sub.add_parser("prepare-fixture-mirror")
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--exchange", choices=["positive", "v2_1", "cp1"], default="positive",
                   help="producer exchange: the 2.0 positive fixture (cp1-fixture spec) or the CP-1 slice exchange (cp1-slice spec)")
    t = sub.add_parser("build-accel")
    t.add_argument("--artifacts", type=Path, required=True)
    g = sub.add_parser("budget")
    g.add_argument("--spec", type=Path, required=True)
    sub.add_parser("measure-host")
    v = sub.add_parser("build-vectors")
    for n in ("--site", "--model-dir", "--out"):
        v.add_argument(n, type=Path, required=True)
    v.add_argument("--model-sha", required=True)
    v.add_argument("--cache", type=Path)
    v.add_argument("--generation")
    v.add_argument("--threads", type=int)
    v.add_argument("--tool", type=Path)
    r = sub.add_parser("build-model-release")
    for n in ("--pack", "--model-dir", "--out", "--dev-key"):
        r.add_argument(n, type=Path, required=True)
    r.add_argument("--model-manifest", type=Path, default=KBUILD_DIR.parent / "b1" / "hybrid" / "MODEL_MANIFEST.json")
    r.add_argument("--release-id", required=True)
    r.add_argument("--release-sequence", type=int, required=True)
    r.add_argument("--model-id", default="intfloat/multilingual-e5-small@614241f6")
    si = sub.add_parser("stage-import", help="import a signed bundle into an ISOLATED site with B01 stage_only (ACTIVE untouched)")
    si.add_argument("--bundle", type=Path, required=True)
    si.add_argument("--trust", type=Path, required=True, help="the build's development trust list (S8/dev-trust/trust_list.json)")
    si.add_argument("--site", type=Path, required=True, help="a NEW, isolated site directory (never an operational site)")
    rc = sub.add_parser("real-corpus", help="S4-03 population dry run (metadata only; records the revision, never pins it)")
    rc.add_argument("--dry-run", action="store_true", help="required: only the dry run is implemented here (a build uses `build --spec`)")
    rc.add_argument("--hf-cache", type=Path, required=True)
    rc.add_argument("--revision", help="a 40-hex commit id; default: resolve the dataset's main branch once and record it")
    rc.add_argument("--read-additions", action="store_true",
                    help="classify additions-only documents by the same rules (the adapter reads pinned manifest additions)")
    rc.add_argument("--out-json", type=Path, required=True)
    rc.add_argument("--out-md", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "real-corpus":
        return _real_corpus(a)
    if a.cmd == "stage-import":
        print(json.dumps(stage_import(a.bundle, a.trust, a.site), indent=1, sort_keys=True))
        return 0
    try:
        if a.cmd == "prepare-fixture-mirror":
            from .fixture_mirror import prepare
            print(prepare(a.out.resolve(), exchange=a.exchange))
            return 0
        if a.cmd == "build-accel":
            print(build_accel(a.artifacts.resolve()))
            return 0
        if a.cmd == "build-vectors":
            from .verify import build_vector_pack, build_verify_tool, default_verify_dll
            tool = a.tool or default_verify_dll(a.out.resolve().parent / "tools" / "dotnet")
            if not Path(tool).is_file():
                tool = build_verify_tool(a.out.resolve().parent / "tools" / "dotnet")
            print(json.dumps(build_vector_pack(Path(tool), a.site.resolve(), a.model_dir.resolve(), a.model_sha, a.out.resolve(),
                                               generation=a.generation, cache=a.cache, threads=a.threads), indent=1))
            return 0
        if a.cmd == "build-model-release":
            from .devkeys import ensure_dev_key
            from .verify import build_model_release
            ensure_dev_key(a.dev_key)
            print(json.dumps(build_model_release(release_id=a.release_id, release_sequence=a.release_sequence, model_dir=a.model_dir.resolve(),
                                                 model_manifest=a.model_manifest, pack_dir=a.pack.resolve(), out=a.out.resolve(),
                                                 dev_key=a.dev_key, model_id=a.model_id), indent=1))
            return 0
        if a.cmd == "measure-host":
            from .resources import measure_host
            h = measure_host()
            print(json.dumps({"measured_logical_cpus": h.logical_cpus, "measured_memory_bytes": h.memory_bytes,
                              "suggested_shared_host_max_workers": max(1, h.logical_cpus // 2),
                              "suggested_shared_host_max_memory_bytes": h.memory_bytes // 2}, indent=1))
            return 0
        if a.cmd == "budget":
            from .resources import apply_budget, effective_budget, measure_host
            bud = apply_budget(effective_budget(_load_spec(a.spec), measure_host()))
            print(json.dumps(bud.as_dict(), indent=1, sort_keys=True))
            return 0
        spec = _load_spec(a.spec)
        out_root = a.out_root.resolve()
        dev_key = a.dev_key or out_root / "dev-keys" / "release-dev.key"
        accel = a.accel_tool
        if a.dry_run:
            print(json.dumps(dry_run(spec, out_root, mirror=a.source_mirror, dev_key=dev_key, accel=accel, fetch_plan=a.fetch_plan,
                                    hf_cache=a.hf_cache, base_bundle=a.base_bundle, product=a.product), indent=1, sort_keys=True))
            return 0
        from mimamsa_contract.c16 import build_spec as bs

        from .buildlock import BuildRootLock
        from .devkeys import ensure_dev_key
        # R2 gate-5 (C1): a valid spec takes the build-root lock BEFORE the dev key or the accelerator tool is written,
        # so a contender refused BUILD_ROOT_LOCKED writes nothing; run_build holds it through BUILD_RECORD.json
        lock = BuildRootLock(out_root / spec["output_dir"], spec.get("build_id")).acquire() if not bs.spec_issues(spec) else None
        try:
            ensure_dev_key(dev_key)
            if accel is None:
                accel = default_accel_dll(out_root / "tools" / "dotnet")
                if not accel.is_file():
                    build_accel(out_root / "tools" / "dotnet")
            res = run_build(spec, out_root, mirror=a.source_mirror, dev_key=dev_key, accel=accel, from_stage=a.from_stage,
                            fetch_plan=a.fetch_plan, hf_cache=a.hf_cache, base_bundle=a.base_bundle, lock=lock, product=a.product)
        finally:
            if lock is not None:
                lock.release()
        print(json.dumps({"outcome": "BUILT", "ran": res["ran"], "reused": res["reused"], "record": res["record"],
                          "bundle": str(res["context"].stage_dir("S8") / "bundle")}, indent=1))
        return 0
    except BuildRefused as exc:
        print(json.dumps({"outcome": "REFUSED", **exc.as_dict()}, indent=1), file=sys.stderr)
        return 2
