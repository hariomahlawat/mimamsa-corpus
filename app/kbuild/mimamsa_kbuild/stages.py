"""Stages S0-S9 (B02 spec section 2).

Stage 2 built the skeleton on the CP-1 fixtures (offline mirror). Stage 3 (stream S3-A) adds:
- S1 real fetch of the canonical HF dataset at pinned revisions (`hf_fetch`, `real_corpus`), selected by a fetch plan
  the spec pins as the config_sha256 of the tool `mimamsa_kbuild.fetch_plan`;
- S2 conversion of the canonical layout into v1 records (build_sample logic) and of the Cycle 15 v7 package into
  2.1 candidate sets (V7_REFERENCE), plus zero, one or several producer generations (`generations`);
- S3 `[[page N]]` re-derivation from existing text under a pinned config (`page_format`; no OCR);
- DELTA release assembly with kind-specific rules against a verified FULL base (`delta`).

Every stage reads only the spec and earlier stages' outputs (S1 is the only stage that reads sources) and writes only
into its own work directory. Nothing reads the wall clock, the host name or an absolute path into an output.
"""
from __future__ import annotations

import gc
import json
import re
import threading
import time
from pathlib import Path

from mimamsa_contract.bundle import parse_sums, strict_loads, validate_bundle
from mimamsa_contract.c16 import build_spec as bs
from mimamsa_contract.c16 import accounting, canonical, components, digests, knowledge_rows, receipts
from mimamsa_contract.c16 import rules as c16rules
from mimamsa_contract.restricted import register_from_bytes
from mimamsa_contract.trust import parse_trust_list

from . import REPO, VERSION
from . import build_inputs
from . import delta as deltamod
from . import generations as genmod
from . import completeness_register, held_copies, metadata_overlays, text_corrections
from . import miml_integration as miml
from . import page_format
from . import product_inputs
from . import real_corpus
from .devkeys import dev_key_id, dev_trust_list, load_dev_key
from .engine import STAGE_FILE, BuildContext, read_manifest
from .errors import BuildRefused
from .fixture_mirror import revision_root
from .fsutil import copy_file, files_under, json_pretty, link_or_copy, rmtree, sha256_bytes, sha256_file, write_bytes
from .release import (C16_DERIVATIVE_DIRS, SIG, SUMS, c16_derivative_needs, concat_digest, effective_admissions, eligible_c16_keys, g06_binding, g06_bound_derivative, quote_permission_audit, file_entries, hashset_digest, integrity_rows, legacy_issues, parse_jsonl,
                      rows_component_digest, source_accounting, sums_bytes, v1_jsonl, v1_servable_reason, write_release_tree)
from .resources import child_creationflags, child_env, memory_limit_refusal, memory_snapshot, run_child, stage_workers
from . import verify   # C16 S3-B: central B04 checks (S9)

KB = REPO / "app" / "kbuild"
V2_1 = REPO / "app" / "contract" / "fixtures" / "c16" / "v2_1"
LOCAL_INPUTS = [   # committed inputs (git) the stages read; their content is part of the S1 inventory
    ("restricted_register", "config/restricted_material.json"),
    ("gate_status", "app/kbuild/config/GATE_STATUS.json"),
    ("release_defaults", "app/kbuild/config/RELEASE_DEFAULTS.json"),
    ("release_manifest_template", "app/contract/examples/release_manifest.example.json"),
    # B03 ships the application allowlist; until then the contract 2.1 fixture allowlist stands in (flagged).
    ("knowledge_rows_allowlist", "app/contract/fixtures/c16/v2_1/knowledge_rows/allowlist.json"),
    # B04 owns the component verification contracts; the 2.1 interface fixtures stand in (flagged).
    *[(f"component_contract:{k}", f"app/contract/fixtures/c16/v2_1/component_contracts/{k}.json")
      for k in ("GRAPH", "KNOWLEDGE_ROWS", "LEXICAL_INDEX", "TEXT_STORE", "VECTOR_PACK")],
]
PAGE_CONFIG = ("page_rederive_config", "app/kbuild/config/page_rederive.json")   # S3 pinned re-derivation config
# Code and data the stages execute or read, and the retrieval code/data the release is built for: hashed into the S1
# inventory by the generic rule in build_inputs (every file under the declared roots minus reviewed exclusions), so a
# change to any of them re-runs from S1. V3A BUILD_INPUT_INVENTORY replaced the hand list of *.cs / *.py patterns,
# which missed the embedded search glossary, csproj files, kbuild schemas and the S2 conversion code.
CODE_INPUT_GROUPS = build_inputs.GROUPS
INPUT_REPO = REPO   # the repository the inventory hashes (tests point it at a mutated temporary copy)
ACCOUNTING_FILE = accounting.FILE    # registers/source_accounting.json (contract 2.1, DECLARED_BY_BUILD)
CANDIDATE_SET_DIR = accounting.CANDIDATE_SET_PREFIX.rstrip("/")   # registers/candidate_sets (ADMISSION_REGISTER)
V7_PREFIX = "v7/candidate_sets/"     # v7 candidate sets in the pinned revision (input); shipped under accounting.CANDIDATE_SET_PREFIX
DEFERRED_RECEIPT_CODES = {"C16_RECEIPT_UNVERIFIABLE", "C16_RECEIPT_SITE_MISMATCH"}   # site-recomputable facts: B01 at import


def _refuse(code, msg, stage, details=None):
    raise BuildRefused(code, msg, stage, details)


# ===================================================================================== S0 spec

def spec_support_issues(spec: dict) -> list[dict]:
    """What the build refuses (fail closed). Stage 3 builds DELTA releases (against a verified FULL base, S0/S1) and
    takes any number of producer generations; PRODUCTION signing stays Stage 4 (B05/B10, owner gate OG-2)."""
    out = product_inputs.support_issues(spec)
    if spec["release"]["signing_mode"] != "DEVELOPMENT":
        out.append({"code": "BUILD_UNSUPPORTED", "message": "PRODUCTION signing (owner offline signature) is Stage 4 (B05/B10)"})
    hf = {(h["repo"], h["revision"]) for h in spec["inputs"]["hf"]}
    for g in spec["inputs"]["producer_generations"]:
        if (g["hf_repo"], g["hf_revision"]) not in hf:
            out.append({"code": "BUILD_INPUT_UNPINNED", "message": "a producer generation's HF revision is not among the pinned HF inputs"})
    ids = [g["corpus_generation_id"] for g in spec["inputs"]["producer_generations"]]
    if len(ids) != len(set(ids)):
        out.append({"code": "BUILD_GENERATIONS_INCOMPATIBLE", "message": "a producer generation is pinned twice"})
    return out


def context_issues(ctx: BuildContext) -> list[dict]:
    """Inputs named on the command line that the spec pins: the fetch plan and, for DELTA, the base release."""
    out = []
    try:
        real_corpus.load_plan(ctx.fetch_plan, ctx.spec)
    except BuildRefused as exc:
        out.append({"code": exc.code, "message": exc.message})
    if ctx.spec["release"]["base_mode"] == "DELTA":
        out += deltamod.base_issues(ctx.base_bundle, ctx.spec)
    try:
        held_copies.load_pinned(ctx.spec, INPUT_REPO)
    except BuildRefused as exc:
        out.append({"code": exc.code, "message": exc.message})
    try:
        completeness_register.load_pinned(ctx.spec, INPUT_REPO)
    except BuildRefused as exc:
        out.append({"code": exc.code, "message": exc.message})
    try:
        metadata_overlays.load_pinned(ctx.spec, INPUT_REPO)
    except BuildRefused as exc:
        out.append({"code": exc.code, "message": exc.message})
    try:
        text_corrections.load_pinned(ctx.spec, INPUT_REPO)
    except BuildRefused as exc:
        out.append({"code": exc.code, "message": exc.message})
    try:
        product_inputs.load_pinned(ctx.spec, ctx.product)
    except BuildRefused as exc:
        out.append({"code": exc.code, "message": exc.message})
    return out


def s0_spec(ctx: BuildContext, work: Path) -> None:
    issues = [{"code": i.code, "message": i.message, "where": i.where} for i in bs.spec_issues(ctx.spec)]
    issues += spec_support_issues(ctx.spec) + context_issues(ctx)
    if issues:
        _refuse(issues[0]["code"], issues[0]["message"], "S0", issues)
    # R2 gate integration: bind the canonical corpus revision, the eligibility register revisions and the authenticated
    # comparison index before anything is fetched (spec pin checked here); the reconcile runs at the start of S2
    plan, _ = real_corpus.load_plan(ctx.fetch_plan, ctx.spec)
    binding = miml.s0_bind(ctx.spec, plan, ctx.hf_cache)
    write_bytes(work / miml.BINDING_FILE, json_pretty(binding))
    write_bytes(work / "spec.json", canonical.canonical_bytes(ctx.spec))
    write_bytes(work / "SPEC_REPORT.json", json_pretty({
        "spec_sha256": bs.spec_sha256(ctx.spec), "build_id": ctx.spec["build_id"], "release_id": ctx.spec["release"]["release_id"],
        "spec_issues": [], "stages": [s["stage_id"] + ":" + s["name"] for s in ctx.spec["stages"]],
        "network_stage": bs.NETWORK_STAGE, "pinned_build_time": ctx.spec["pinned_build_time"],
        "fetch_plan_sha256": real_corpus.plan_pin(ctx.spec), "page_rederive_config_sha256": real_corpus.plan_pin(ctx.spec, page_format.TOOL),
        "producer_generations": len(ctx.spec["inputs"]["producer_generations"]), "base_mode": ctx.spec["release"]["base_mode"],
        "miml_binding": {"file": miml.BINDING_FILE, "binding_sha256": binding["binding_sha256"],
                         "corpus_revision": binding["corpus_revision"], "spec_pin": binding["spec_pin"]["status"]},
        **({"held_copies_sha256": held_copies.pin(ctx.spec)} if held_copies.pin(ctx.spec) else {}),
        **({"completeness_register_sha256": completeness_register.pin(ctx.spec)} if completeness_register.pin(ctx.spec) else {}),
        **({"metadata_overlays_sha256": metadata_overlays.pin(ctx.spec)} if metadata_overlays.pin(ctx.spec) else {}),
        **({"text_corrections_sha256": text_corrections.pin(ctx.spec)} if text_corrections.pin(ctx.spec) else {}),
        **({"product_inputs_sha256": product_inputs.pin(ctx.spec)} if product_inputs.pin(ctx.spec) else {})}))


def s0_fresh(ctx: BuildContext) -> bool:
    return miml.binding_fresh(ctx.stage_dir("S0"))


# ===================================================================================== S1 fetch

def _mirror_sources(ctx: BuildContext) -> tuple[list, dict, dict]:
    blobs: dict[str, Path] = {}
    hf_out = []
    listing: dict[tuple[str, str], dict[str, dict]] = {}
    for h in sorted(ctx.spec["inputs"]["hf"], key=lambda x: (x["repo"], x["revision"])):
        root = revision_root(ctx.mirror, h["repo"], h["revision"])
        if not root.is_dir():
            _refuse("BUILD_INPUT_MISSING", f"pinned revision of {h['repo']} not available in the source mirror", "S1")
        files = []
        for p in files_under(root):
            sha = sha256_file(p)
            files.append({"path": p.relative_to(root).as_posix(), "sha256": sha, "bytes": p.stat().st_size})
            blobs.setdefault(sha, p)
        listing[(h["repo"], h["revision"])] = {f["path"]: f for f in files}
        hf_out.append({"repo": h["repo"], "revision": h["revision"], "purpose": h["purpose"], "files": files})
    return hf_out, listing, blobs


def _transported_receipts(repo, t: dict, base: str, register, stats) -> dict[str, dict]:
    """Receipts of one producer generation from its pinned transport archive (receipts_transport, fail closed).
    Returns {canonical HF receipt path: {sha256, bytes}} with every receipt placed in the content-addressed cache, plus
    the archive and receipt list themselves (recorded in the inventory as fetched files)."""
    from . import receipts_transport as rt
    pins = {t["archive_path"]: t["archive_sha256"], t["receipt_list_path"]: t["receipt_list_sha256"]}
    got = repo.fetch(sorted(pins), expected_sha256=pins, register=register)
    if set(got) != set(pins):
        rt._refuse("receipts archive or receipt list not fetched (absent or restricted)")
    expected = rt.parse_receipt_list(repo.read(t["receipt_list_path"]), base)
    if len(expected) != t["receipt_count"]:
        rt._refuse("receipt list count differs from the pinned receipt_count")
    receipts = rt.read_archive(repo.read(t["archive_path"]), expected, t["archive_sha256"])
    loose_paths = repo.list_prefix(f"{base}registers/receipts")
    tree = repo.tree(loose_paths)
    if set(tree) != set(loose_paths):
        rt._refuse("a loose receipt listed at the pinned revision has no tree entry")
    rt.check_loose(tree, receipts, base)
    out = dict(got)
    # preflight: the active register decides every member from its authenticated receipt-list identity (path and
    # sha256) before any member is materialised; members then enter the CAS only through the ordinary publication
    # contract (hf_fetch.PinnedRepo.publish_member: verify, screen, ownership, never rewrite a corrupt object)
    denied = {name for name in receipts
              if register is not None and register.is_restricted(sha256=expected[name][0], path=base + name)}
    for name, data in sorted(receipts.items()):
        sha = expected[name][0]
        if name in denied or not repo.publish_member(base + name, data, sha, register):
            if name in denied:
                repo._deny(sha, register)
            denied.add(name)
            continue
        out[base + name] = {"sha256": sha, "bytes": len(data)}
    # residual corrective 3 (2026-12-14): member-level denial propagates to its containers. An archive envelope that
    # contains a denied member, and the receipt list that names it, are NOT eligible build inputs: they are withheld
    # from the S1 inventory and are therefore never staged, hashed into the release inputs or read by a later stage.
    # (Their bytes stay in the private fetch cache only, where every run re-screens them here before staging.)
    withheld = []
    if denied:
        for p in (t["archive_path"], t["receipt_list_path"]):
            if out.pop(p, None) is not None:
                withheld.append(p)
    stats.log.append({"path": t["archive_path"], "status": "RECEIPTS_TRANSPORT", "bytes": 0, "receipts": len(receipts),
                      "loose_copies_checked": len(loose_paths), "denied_members": len(denied),
                      "envelopes_withheld": len(withheld)})
    return out


def _generation_derivatives(repo, man: dict, base: str, files: dict, register) -> dict[str, dict]:
    """The derivative texts (<generation>/{derivatives,image_ocr,page_ocr}/**/<sha256>.txt) the eligible copies of
    this generation need for site verification (release.c16_derivative_needs), fetched with sha256 = the file name.
    A needed derivative the pinned tree lacks is not fetched: the site then fails that copy closed (counted in S2)."""
    by = {f["path"]: base + f["path"] for f in man.get("files", [])}

    def rows(name):
        p = by.get(name)
        return parse_jsonl(repo.read(p)) if p in files else []
    need = c16_derivative_needs(rows("identities.jsonl"), rows("admissions.jsonl"))
    if not need:
        return {}
    where = {}
    for d in C16_DERIVATIVE_DIRS:
        for p in repo.list_prefix(f"{base}{d}"):
            stem = p.rsplit("/", 1)[-1]
            if stem.endswith(".txt") and stem[:-4] in need:
                where.setdefault(stem[:-4], p)
    want = {p: s for s, p in where.items()}
    return repo.fetch(sorted(want), expected_sha256=want, register=register)


def _real_sources(ctx: BuildContext, plan: dict, *, offline: bool) -> tuple[list, dict, dict, dict]:
    """Fetch (or, offline, re-read from the verified cache) everything the pinned plan and the producer-generation
    pins name. Returns (hf_out, listing, blobs, layout)."""
    from .hf_fetch import FetchStats, PinnedRepo
    if ctx.hf_cache is None:
        _refuse("BUILD_INPUT_MISSING", "a real-corpus build needs --hf-cache (content-addressed fetch cache)", "S1")
    register = register_from_bytes((REPO / LOCAL_INPUTS[0][1]).read_bytes(), "config/restricted_material.json")
    transfer = real_corpus.transfer_from_plan(plan, ctx.spec, stage_workers(ctx.spec, "S1", ctx.budget))
    stats = ctx.record.setdefault("_fetch_stats", FetchStats())

    def refuse_network(_paths):
        _refuse("BUILD_INPUT_MISSING", "an input is not in the verified fetch cache (offline re-check)", "S1")

    def no_open(_path):
        refuse_network(None)
        yield b""
    # tree authority for reuse (hf_fetch contract): "live" re-lists at the pinned revision; "retained" only for the
    # offline re-check, whose inventory is accepted solely by comparison with the recorded, digest-chained S1 inventory
    kw = {"lister": refuse_network, "opener": no_open, "authority": "retained"} if offline else \
        ({"lister": ctx.hf_transport[0], "opener": ctx.hf_transport[1]} if ctx.hf_transport else {})
    got = real_corpus.fetch_sources(plan, cache_root=ctx.hf_cache, register=register, transfer=transfer, stats=stats, **kw)
    # producer generations at pinned revisions: GENERATION.json, every declared file, and the receipt artefacts the
    # pinned tree lists under <generation dir>/registers/receipts/ (fetched by the paths GENERATION.json implies), or,
    # when the fetch plan pins a receipts transport for the generation, the receipts read from its archive
    transports = {t["corpus_generation_id"]: t for t in plan.get("producer_generation_transport") or []}
    for g in ctx.spec["inputs"]["producer_generations"]:
        repo = PinnedRepo(g["hf_repo"], g["hf_revision"], ctx.hf_cache, transfer=transfer, stats=stats, **kw)
        files = got["hf"].setdefault((g["hf_repo"], g["hf_revision"]), {})
        files.update(repo.fetch([g["path"]], register=register))
        if g["path"] not in files:
            _refuse("BUILD_INPUT_MISSING", "pinned GENERATION.json absent from its revision", "S1")
        man = json.loads(repo.read(g["path"]))
        base = g["path"].rsplit("/", 1)[0] + "/" if "/" in g["path"] else ""
        files.update(repo.fetch([base + f["path"] for f in man.get("files", [])], register=register,
                                expected_sha256={base + f["path"]: f["sha256"] for f in man.get("files", [])}))
        t = transports.get(g["corpus_generation_id"])
        if t is None:
            files.update(repo.fetch(repo.list_prefix(f"{base}registers/receipts"), register=register))
        else:
            files.update(_transported_receipts(repo, t, base, register, stats))
        files.update(_generation_derivatives(repo, man, base, files, register))
    blobs: dict[str, Path] = {}
    hf_out, listing = [], {}
    purposes = {(h["repo"], h["revision"]): h["purpose"] for h in ctx.spec["inputs"]["hf"]}
    for (r, rev), files in sorted(got["hf"].items()):
        repo = got["repos"].get((r, rev)) or PinnedRepo(r, rev, ctx.hf_cache, transfer=transfer, **kw)
        lst = [{"path": p, "sha256": e["sha256"], "bytes": e["bytes"]} for p, e in sorted(files.items())]
        for e in lst:
            blobs.setdefault(e["sha256"], repo.cas_path(e["sha256"]))
        listing[(r, rev)] = {e["path"]: e for e in lst}
        hf_out.append({"repo": r, "revision": rev, "purpose": purposes.get((r, rev), "fetched by the pinned plan"), "files": lst})
    c = plan["canonical"]
    layout = {"canonical": {"repo": c["repo"], "revision": c["revision"], "layout": c["layout"], "selected": len(c["doc_ids"]),
                            "dropped_before_download": got["dropped"]},
              "v7": [{"name": v["name"], "repo": v["repo"], "revision": v["revision"], "namespace": v["namespace"],
                      "receipt": v["receipt"]} for v in plan.get("v7") or []],
              "restricted_skipped_before_download": got["restricted_skipped"]}
    if c.get("reconcile_inputs"):
        # R2 G4: recorded here only (not in `hf` files, `listing` or `blobs`), so never selected, converted or bundled
        layout["reconcile_inputs"] = {
            "repo": c["repo"], "revision": c["revision"], "prefixes": list(c["reconcile_inputs"]["prefixes"]),
            "purpose": c["reconcile_inputs"]["purpose"], "restricted_skipped_before_download": got["reconcile_restricted_skipped"],
            "listing_sha256": got["reconcile_listing_sha256"],
            "dependency_sha256": got["reconcile_dependencies"]["sha256"],
            "dependency_count": got["reconcile_dependencies"]["count"],
            "files": [{"path": p, "sha256": e["sha256"], "bytes": e["bytes"]} for p, e in sorted(got["reconcile_inputs"].items())]}
    return hf_out, listing, blobs, layout


def collect_inventory(ctx: BuildContext, *, dry_run: bool = False, offline: bool = False) -> tuple[dict, dict[str, Path]]:
    """Enumerate and re-hash every pinned input. Returns (inventory, {sha256: source path}).
    Offline mirror (fixtures) or, when the spec pins a fetch plan, the real pinned HF fetch (S1 is the only stage
    with network; `offline=True` re-reads the verified cache only, for the resume check)."""
    spec = ctx.spec
    plan, plan_bytes = real_corpus.load_plan(ctx.fetch_plan, spec)
    layout = None
    if plan is not None:
        if dry_run:
            _refuse("BUILD_DRY_RUN_PLAN", "dry run of a real-corpus build: counts come from the plan (no fetch)", "S1")
        hf_out, listing, blobs, layout = _real_sources(ctx, plan, offline=offline)
    elif ctx.mirror is None:
        _refuse("BUILD_INPUT_MISSING", "pass --source-mirror (fixtures) or pin a fetch plan in the spec (real corpus)", "S1")
    else:
        hf_out, listing, blobs = _mirror_sources(ctx)
    gens = []
    for g in spec["inputs"]["producer_generations"]:
        lst = listing.get((g["hf_repo"], g["hf_revision"]), {})
        gm = lst.get(g["path"])
        if gm is None:
            _refuse("BUILD_INPUT_MISSING", "pinned GENERATION.json absent from its revision", "S1")
        if gm["sha256"] != g["generation_manifest_sha256"]:
            _refuse("BUILD_PIN_MISMATCH", "GENERATION.json does not hash to its pin (generation_manifest_sha256)", "S1")
        base = g["path"].rsplit("/", 1)[0] + "/" if "/" in g["path"] else ""
        try:
            man = strict_loads(blobs[gm["sha256"]].read_text(encoding="utf-8"))
        except ValueError as exc:
            _refuse("C16_MANIFEST", f"GENERATION.json unreadable: {type(exc).__name__}", "S1")
        declared = []
        for f in man.get("files", []):
            have = lst.get(base + f["path"])
            if have is None:
                _refuse("BUILD_INPUT_MISSING", f"declared exchange file {f['path']} absent", "S1")
            if have["sha256"] != f["sha256"]:
                _refuse("BUILD_INPUT_HASH", f"exchange file {f['path']} does not hash to GENERATION.json", "S1")
            declared.append({"name": f["path"], "path": base + f["path"], "sha256": f["sha256"]})
        rec = sorted(({"name": p[len(base):], "path": p, "sha256": x["sha256"]} for p, x in lst.items()
                      if p.startswith(base + "registers/receipts/")), key=lambda x: x["path"])
        der = sorted(({"name": p[len(base):], "path": p, "sha256": x["sha256"]} for p, x in lst.items()
                      if any(p.startswith(f"{base}{d}/") for d in C16_DERIVATIVE_DIRS)), key=lambda x: x["path"])
        for d in der:   # derivative texts are content-addressed: <sha256>.txt
            if d["path"].rsplit("/", 1)[-1] != d["sha256"] + ".txt":
                _refuse("BUILD_INPUT_HASH", f"generation derivative {d['name']} does not hash to its name", "S1")
        gens.append({"corpus_generation_id": g["corpus_generation_id"], "hf_repo": g["hf_repo"], "hf_revision": g["hf_revision"],
                     "path": g["path"], "generation_manifest_sha256": gm["sha256"], "declared_files": declared, "receipts": rec,
                     **({"derivatives": der} if der else {})})
    local = []
    page_pin = real_corpus.plan_pin(spec, page_format.TOOL)
    held_pin = held_copies.pin(spec)
    comp_pin = completeness_register.pin(spec)
    ovl_pin = metadata_overlays.pin(spec)
    tc_pin = text_corrections.pin(spec)
    wanted = list(LOCAL_INPUTS) + ([PAGE_CONFIG] if page_pin else []) + ([held_copies.CONFIG] if held_pin else []) \
        + ([completeness_register.CONFIG] if comp_pin else []) + ([metadata_overlays.CONFIG] if ovl_pin else []) \
        + ([text_corrections.CONFIG] if tc_pin else []) \
        + ([product_inputs.MEANING_CONTRACT] if product_inputs.pin(spec) else []) \
        + (real_corpus.CONVERSION_LOCAL_INPUTS if plan else [])
    for name, rel in wanted:
        p = INPUT_REPO / rel
        if not p.is_file():
            _refuse("BUILD_INPUT_MISSING", f"committed input {rel} missing", "S1")
        sha = sha256_file(p)
        blobs.setdefault(sha, p)
        local.append({"name": name, "path": rel, "sha256": sha, "bytes": p.stat().st_size})
    reg = next(x for x in local if x["name"] == "restricted_register")
    if reg["sha256"] != spec["inputs"]["restricted_register_sha256"]:
        _refuse("BUILD_REGISTER_PIN", "restricted-material register does not hash to the spec pin", "S1")
    if page_pin and next(x for x in local if x["name"] == PAGE_CONFIG[0])["sha256"] != page_pin:
        _refuse("BUILD_PIN_MISMATCH", "page re-derivation config does not hash to the spec pin (tool mimamsa_kbuild.page_rederive)", "S1")
    if held_pin and next(x for x in local if x["name"] == held_copies.CONFIG[0])["sha256"] != held_pin:
        _refuse("BUILD_PIN_MISMATCH", f"held-copies register does not hash to the spec pin (tool {held_copies.TOOL})", "S1")
    if comp_pin and next(x for x in local if x["name"] == completeness_register.CONFIG[0])["sha256"] != comp_pin:
        _refuse("BUILD_PIN_MISMATCH", f"completeness register does not hash to the spec pin (tool {completeness_register.TOOL})", "S1")
    if ovl_pin and next(x for x in local if x["name"] == metadata_overlays.CONFIG[0])["sha256"] != ovl_pin:
        _refuse("BUILD_PIN_MISMATCH", f"metadata-overlay register does not hash to the spec pin (tool {metadata_overlays.TOOL})", "S1")
    if tc_pin and next(x for x in local if x["name"] == text_corrections.CONFIG[0])["sha256"] != tc_pin:
        _refuse("BUILD_PIN_MISMATCH", f"text-correction register does not hash to the spec pin (tool {text_corrections.TOOL})", "S1")
    if (product := product_inputs.load_pinned(spec, ctx.product, "S1")) is not None:
        sources = {product_inputs.PREFIX + "plan": product_inputs.PLAN,
                   **{product_inputs.PREFIX + rel: name for rel, (name, _) in product["files"].items()}}
        for row in product_inputs.inventory(product):
            blobs.setdefault(row["sha256"], Path(ctx.product) / sources[row["name"]])
            local.append(row)
    code = build_inputs.code_inventory(INPUT_REPO)
    if dry_run and (ctx.dev_key_path is None or not Path(ctx.dev_key_path).is_file()):
        dev = None   # a dry run never creates a key
    else:
        _sk, pub = load_dev_key(ctx.dev_key_path)
        dev = {"key_id": dev_key_id(pub), "public_key_hex": pub.hex(), "holder": "DEVELOPMENT"}
    inv = {"record_kind": "kbuild_fetch_inventory", "mode": "OFFLINE_MIRROR", "network_used": False, "hf": hf_out,
           "producer_generations": gens, "local_inputs": local, "code_input_rule": build_inputs.rule_record(), "code_inputs": code,
           "git": spec["inputs"]["git"], "dev_signing": dev}
    if plan is not None:
        inv.update(mode="HF_PINNED", network_used=True, layout=layout,
                   fetch_plan={"sha256": sha256_bytes(plan_bytes), "bytes": len(plan_bytes), "name": plan["name"]})
        blobs.setdefault(sha256_bytes(plan_bytes), Path(ctx.fetch_plan))
    if spec["release"]["base_mode"] == "DELTA":
        base, base_blobs = deltamod.base_inventory(ctx.base_bundle, spec)
        inv["base_release"] = base
        for sha, p in base_blobs.items():
            blobs.setdefault(sha, p)
    return inv, blobs


def s1_fetch(ctx: BuildContext, work: Path) -> None:
    inv, blobs = collect_inventory(ctx)
    for sha, src in sorted(blobs.items()):
        dst = work / "cache" / sha
        link_or_copy(src, dst)   # the fetch cache and the base bundle are write-once: a hard link where possible
        if sha256_file(dst) != sha:   # every file re-hashed against its pin after the copy
            _refuse("BUILD_INPUT_HASH", "cached copy does not hash to its source", "S1")
    write_bytes(work / "INVENTORY.json", json_pretty(inv))
    stats = ctx.record.pop("_fetch_stats", None)
    if stats is not None:   # not deterministic (timings, reuse): the build record only, never a stage output
        ctx.record["fetch"] = stats.as_dict()
        ctx.record["fetch_log_tail"] = stats.log[-20:]


def s1_fresh(ctx: BuildContext) -> bool:
    """Resume check: the inputs still produce the recorded inventory. A real-corpus build re-reads only its verified
    fetch cache (no network)."""
    try:
        inv, _ = collect_inventory(ctx, offline=True)
    except BuildRefused:
        return False
    ctx.record.pop("_fetch_stats", None)
    return json_pretty(inv) == (ctx.stage_dir("S1") / "INVENTORY.json").read_bytes()


# ------------------------------------------------------------------ inputs from the S1 cache

CONVERTED = "CONVERTED.json"          # S2 (real corpus): the v1 / v7 layout produced from the canonical layout

REDERIVED = "data/derived_text.jsonl"  # S3: derived-text records after any [[page N]] re-derivation


REGISTER_RECHECK_SECONDS = 0.5   # the active register is re-hashed at least this often, and on any file change


def active_register_path() -> Path:
    """The active restricted-material register file (a seam for tests; never the staged copy)."""
    return INPUT_REPO / LOCAL_INPUTS[0][1]


class RegisterBinding:
    """The active restricted-material register, bound to the register S1 staged under (integrity boundary closure,
    2026-12-14). refuses BUILD_REGISTER_STALE once the active register is not the staged one; an instance constructed
    before a transition therefore refuses after it and never keeps serving under the register it loaded.

    Two strengths, stated exactly (this is freshness checking, not an atomic transaction):
    - check(force=True) re-reads and re-hashes the register file every time. It is used at the BOUNDARIES: when every
      stage S2-S9 starts and again when it ends (before the engine publishes its output), and immediately before every
      signature (S5 copies, the S8 release signature, the S9 scratch signature). Each such check observes the staged
      register at the instant it runs.
    - check() at a staged read re-hashes whenever the file identity (path, mtime_ns, size, inode) changes and at least
      every REGISTER_RECHECK_SECONDS; a change that preserves the identity can go unseen by READS for up to that
      interval, never by a boundary check.
    Not guaranteed: nothing holds the register file still between checks. A transition that is reverted between two
    checks (A -> B -> A) is not observed; the residual window between the last boundary check and the signature call
    is a few statements with no I/O on staged inputs. The register file is a committed repository input whose change is
    an owner action; these checks detect such a change at every boundary, they do not lock it."""

    def __init__(self, staged_sha256: str, stage: str | None = None):
        self.staged, self.stage = staged_sha256, stage
        self._lock = threading.Lock()
        self._stamp, self._at, self._register = None, 0.0, None
        self.check()

    def check(self, force: bool = False):
        p = active_register_path()
        try:
            st = p.stat()
        except OSError:
            _refuse("BUILD_REGISTER_STALE", "the active restricted-material register cannot be read; staged inputs are "
                    "not readable", self.stage)
        stamp = (str(p), st.st_mtime_ns, st.st_size, st.st_ino)
        now = time.monotonic()
        with self._lock:
            if not force and stamp == self._stamp and now - self._at < REGISTER_RECHECK_SECONDS:
                return self._register
            try:
                active = p.read_bytes()
            except OSError:
                active = None
            if active is None or sha256_bytes(active) != self.staged:
                self._stamp = None
                _refuse("BUILD_REGISTER_STALE", "the active restricted-material register is not the register this "
                        "build's S1 staged its inputs under; staged inputs are not readable and nothing is published "
                        "or signed (re-run from S1)", self.stage)
            if self._register is None:
                self._register = register_from_bytes(active, "config/restricted_material.json")
            self._stamp, self._at = stamp, now
            return self._register


def staged_register_sha256(ctx: BuildContext) -> str:
    loc = {x["name"]: x for x in ctx.stage_json("S1", "INVENTORY.json")["local_inputs"]}
    return loc["restricted_register"]["sha256"]


def require_staged_register(ctx: BuildContext, stage: str):
    """The boundary check: the active register, re-read and re-hashed now, is still the one S1 staged under (refuses
    BUILD_REGISTER_STALE)."""
    return RegisterBinding(staged_register_sha256(ctx), stage).check(force=True)


def _register_bound(sid: str, name: str):
    """Stages after S1 run inside the register transaction: the binding is checked when the stage starts and again
    when it ends, before the engine publishes its output (so a transition during the stage publishes nothing). The
    stage function is looked up by name at call time."""
    def run(ctx, work):
        require_staged_register(ctx, sid)
        globals()[name](ctx, work)
        require_staged_register(ctx, sid)
    run.__name__ = f"{name}__register_bound"
    run.__wrapped_stage__ = name
    return run


class Inputs:
    """Everything a stage after S1 reads: the S1 cache, plus the S2 conversion (real corpus) and
    generations) and the S3 re-derived records, once those stages have run. `s2_dir` lets S2 read its own work."""

    def __init__(self, ctx: BuildContext, *, s2_dir: Path | None = None, with_s3: bool = True):
        self.ctx = ctx
        self.inv = ctx.stage_json("S1", "INVENTORY.json")
        cache = ctx.stage_dir("S1") / "cache"
        s2 = Path(s2_dir) if s2_dir else ctx.stage_dir("S2")
        self.s2 = s2
        self.s3 = ctx.stage_dir("S3") if with_s3 else None

        loc = {x["name"]: x for x in self.inv["local_inputs"]}
        self._loc = loc
        # residual corrective 4 (2026-12-14): active-register binding at the staged-read boundary. Staged S1 data (hard
        # links into the fetch cache included) is readable only under the restricted-material register that is ACTIVE
        # now, and only when that is the register S1 staged under: after a register transition every staged read
        # refuses (re-run from S1; the planner's normal S1-S9 invalidation is unchanged), and every staged object is
        # screened against the active register by its SHA-256 at each read, whatever alias it is reached by.
        # Integrity boundary closure (2026-12-14): the binding is RE-VERIFIED at every read, not only at construction,
        # so a reader constructed before a register transition refuses after it.
        self._binding = RegisterBinding(loc["restricted_register"]["sha256"])
        binding = self._binding

        def screen(sha):
            if binding.check().is_restricted(sha256=sha):
                _refuse("BUILD_RESTRICTED_STAGED", "a staged input is restricted by the active register; it is not "
                        "readable", None)
            return sha

        def blob(sha):
            p = cache / screen(sha)
            return p.read_bytes() if p.is_file() else (s2 / "blobs" / sha).read_bytes()
        self.blob = blob
        self.blob_path = lambda sha: cache / sha if (cache / screen(sha)).is_file() else s2 / "blobs" / sha
        self.local = lambda name: self.blob(loc[name]["sha256"])
        self.local_path = lambda name: cache / screen(loc[name]["sha256"])
        self.allowlist = json.loads(self.local("knowledge_rows_allowlist"))
        self.gate_status = json.loads(self.local("gate_status"))
        self.defaults = json.loads(self.local("release_defaults"))
        self.template = json.loads(self.local("release_manifest_template"))
        self.contracts = {k.split(":", 1)[1]: json.loads(self.local(k)) for k in loc if k.startswith("component_contract:")}
        self.real = self.inv.get("mode") == "HF_PINNED"
        if self.real:
            c = self.inv["layout"]["canonical"]
            self.v1_source = {"hf_repo": c["repo"], "hf_revision": c["revision"]}
            conv = json.loads((s2 / CONVERTED).read_text(encoding="utf-8")) if (s2 / CONVERTED).is_file() else {"v1_files": {}, "v7_files": {}}
            self.v1_files = dict(conv["v1_files"])
            self.v7_files = dict(conv["v7_files"])
        else:
            v1 = [h for h in self.inv["hf"] if any(f["path"] == "v1/data/documents.jsonl" for f in h["files"])]
            if len(v1) != 1:
                _refuse("BUILD_INPUT_MISSING", "exactly one pinned HF input must carry the v1 canonical corpus (v1/)", None)
            self.v1_source = {"hf_repo": v1[0]["repo"], "hf_revision": v1[0]["revision"]}
            self.v1_files = {f["path"][3:]: f["sha256"] for f in v1[0]["files"] if f["path"].startswith("v1/")}
            # v7 candidate sets (reference only, never served) at the same pinned revision: v7/candidate_sets/<name>.txt
            self.v7_files = {f["path"][len(V7_PREFIX):-4]: f["sha256"] for f in v1[0]["files"]
                             if f["path"].startswith(V7_PREFIX) and f["path"].endswith(".txt")}
        # producer generations: none (v1-only), or a succession whose LAST member ships (generations.py)
        self.members = []
        for g, pin in zip(self.inv["producer_generations"], self.ctx.spec["inputs"]["producer_generations"]):
            ex = {"GENERATION.json": self.blob(g["generation_manifest_sha256"])}
            ex.update({f["name"]: self.blob(f["sha256"]) for f in g["declared_files"]})
            self.members.append({"pin": pin, "inv": g, "exchange": ex,
                                 "receipts": {f["name"]: self.blob(f["sha256"]) for f in g["receipts"]}})
        if self.members:   # the LAST pinned generation is the current one and ships; earlier ones govern (generations.py)
            m = self.members[-1]
            self.generation, self.exchange, self.receipts = m["inv"], m["exchange"], m["receipts"]
        else:
            self.generation, self.exchange, self.receipts = None, {}, {}
        # derivative texts of the shipping generation, by sha256 (paths only; S4 links them, never loads them)
        self.derivatives = {d["sha256"]: self.blob_path(d["sha256"]) for d in (self.generation or {}).get("derivatives", [])}
        self.gen_manifest = json.loads(self.exchange["GENERATION.json"]) if self.exchange else None

    @property
    def register(self):
        """The active register, re-verified against the staged one on every use."""
        return self._binding.check()

    def v1_records(self) -> dict[str, list[dict]]:
        out = {}
        for name in ("documents", "derived_text", "candidates", "reviewed_records", "appointments", "approvals", "publication_records"):
            sha = self.v1_files.get(f"data/{name}.jsonl")
            out[name] = parse_jsonl(self.blob(sha)) if sha else []
        if self.s3 is not None and (self.s3 / REDERIVED).is_file():   # S3's records supersede (re-derived derivatives)
            out["derived_text"] = parse_jsonl((self.s3 / REDERIVED).read_bytes())
        return out

    def plan(self) -> dict | None:
        fp = self.inv.get("fetch_plan")
        return json.loads(self.blob(fp["sha256"])) if fp else None

    def reader(self, repo: str, rev: str):
        lst = next(({f["path"]: f["sha256"] for f in h["files"]} for h in self.inv["hf"] if (h["repo"], h["revision"]) == (repo, rev)), {})

        def read(p):
            if p not in lst:
                return None
            if self.register.is_restricted(path=p):   # re-verified binding (property)
                _refuse("BUILD_RESTRICTED_STAGED", "a staged input path is restricted by the active register; it is not "
                        "readable", None)
            return self.blob(lst[p])
        return read

    def generations_for_accounting(self, unresolved: set[str]) -> list[dict]:
        if self.generation is None:
            return []
        pop = self.population()
        g = self.generation
        return [{**{k: g[k] for k in ("corpus_generation_id", "generation_manifest_sha256", "hf_repo", "hf_revision")},
                 "identities": pop.get("identities", []), "admissions": pop.get("admissions", []), "receipts_unresolved": unresolved}]

    def v1_group(self, prefix: str) -> dict[str, bytes]:
        return {p: self.blob(s) for p, s in sorted(self.v1_files.items()) if p.startswith(prefix)}

    def v7_sets(self) -> dict[str, list[str]]:
        """name -> candidate hashes; each input file must already be the canonical 2.1 bytes (CS3), else refused."""
        out = {}
        for name, sha in sorted(self.v7_files.items()):
            b = self.blob(sha)
            hs = b.decode("ascii").split("\n") if b else []
            if accounting.candidate_set_bytes(hs) != b or not all(len(h) == 64 for h in hs):
                _refuse("BUILD_INPUT_V7", f"v7 candidate set {name} is not canonical (sorted unique lower-case sha256, LF, no final LF)", None)
            out[name] = hs
        return out

    def originals(self) -> dict[str, Path]:
        """{sha256: path in the S1 cache} (content-addressed and verified at S1; never read into memory here)."""
        return {sha: self.blob_path(sha) for p, sha in sorted(self.v1_files.items()) if p.startswith("originals/")}

    def v1_paths(self, prefix: str) -> dict[str, Path]:
        return {p: self.blob_path(s) for p, s in sorted(self.v1_files.items()) if p.startswith(prefix)}

    def population(self) -> dict[str, list[dict]]:
        pop = {}
        for name, data in self.exchange.items():
            if name.endswith(".jsonl"):
                stem = name.split(".", 1)[0]
                pop.setdefault(stem, []).extend(parse_jsonl(data))
        return pop

    def hf_pins(self) -> set[tuple[str, str]]:
        return {(h["repo"], h["revision"]) for h in self.ctx.spec["inputs"]["hf"]}

    def dev_pub(self) -> bytes:
        return bytes.fromhex(self.inv["dev_signing"]["public_key_hex"])


# ===================================================================================== S2 validate

def _issue_list(issues) -> list[dict]:
    return [{"code": i.code, "message": i.message, "where": i.where, "severity": i.severity} for i in issues]


def receipt_resolution(pop: dict, gen_manifest: dict, receipt_files: dict[str, bytes], register) -> dict:
    """2.1 receipt resolution at build time (reference resolver, no site facts). Item-level: returns the admissions
    whose receipts do not resolve, with codes; facts only the site can recompute are counted as deferred."""
    issues, ver = receipts.resolve_receipts(
        admissions=pop.get("admissions", []), identities=pop.get("identities", []), anchors=pop.get("anchors", []),
        relationships=pop.get("relationships", []),
        artefacts={f"registers/receipts/{k.split('/')[-1]}": v for k, v in receipt_files.items()},
        exchange_contract=gen_manifest["contract"], manifest_register_sha256=gen_manifest["pinned_inputs"]["restricted_register_sha256"],
        site_register_sha256=register.config_sha256, site_facts={})
    unresolved: dict[str, set] = {}
    artefact_codes: dict[str, int] = {}
    deferred: dict[str, int] = {}
    adm_ids = {a["admission_id"] for a in pop.get("admissions", [])}
    for i in issues:
        if i.code in DEFERRED_RECEIPT_CODES:
            deferred[i.code] = deferred.get(i.code, 0) + 1
            continue
        aid = (i.where or "").split(":", 1)[0]
        if aid in adm_ids:
            unresolved.setdefault(aid, set()).add(i.code)
        else:
            artefact_codes[i.code] = artefact_codes.get(i.code, 0) + 1
    return {"resolved_admissions": sorted(ver), "unresolved_admissions": {k: sorted(v) for k, v in sorted(unresolved.items())},
            "artefact_issues": dict(sorted(artefact_codes.items())), "deferred_to_site_importer": dict(sorted(deferred.items()))}


def _strict(exchange: dict, register, label: str) -> list:
    ex = c16rules.exchange_issues(exchange, mode="strict", register=register)
    ex_err = [i for i in ex if i.severity == "error"]
    if ex_err:
        _refuse(ex_err[0].code, f"strict exchange validation failed ({label}): " + ex_err[0].message, "S2", _issue_list(ex_err))
    return ex


def _put_blob(work: Path, inp: "Inputs", data: bytes) -> str:
    sha = sha256_bytes(data)
    if not (inp.ctx.stage_dir("S1") / "cache" / sha).is_file():   # bytes already in the S1 cache are not duplicated
        write_bytes(work / "blobs" / sha, data)
    return sha


def convert_real(ctx: BuildContext, inp: "Inputs", work: Path) -> dict:
    """Real corpus: canonical HF layout -> v1 layout, v7 package -> 2.1 candidate sets (both from the S1 cache only).
    Writes work/blobs/<sha256> (new bytes only) and work/CONVERTED.json; returns the conversion report."""
    plan = json.loads(inp.blob(inp.inv["fetch_plan"]["sha256"]))
    listing = {(h["repo"], h["revision"]): {f["path"]: f["sha256"] for f in h["files"]} for h in inp.inv["hf"]}

    def reader(repo, rev):
        lst = listing.get((repo, rev), {})
        return lambda p: inp.blob(lst[p]) if p in lst else None
    v7_files, v7_reports, v7_shas = {}, [], set()
    for pkg in plan.get("v7") or []:
        files, rep = real_corpus.convert_v7(reader(pkg["repo"], pkg["revision"]), pkg, register=inp.register)
        for p, data in files.items():
            v7_files[p[len(V7_PREFIX):-4]] = _put_blob(work, inp, data)
            v7_shas |= set(data.decode("ascii").split("\n")) if data else set()
        v7_reports.append(rep)
    c = plan["canonical"]
    _, g_adms = genmod.governance(inp.members)   # every pinned generation, exactly as the SG-1 check in S2 sees them
    held = None
    held_pin = held_copies.pin(ctx.spec)
    if held_pin:
        if held_copies.CONFIG[0] not in inp._loc or inp._loc[held_copies.CONFIG[0]]["sha256"] != held_pin:
            _refuse("BUILD_PIN_MISMATCH", f"held-copies register in the S1 inventory is not the spec pin (tool {held_copies.TOOL})", "S2")
        data = inp.local(held_copies.CONFIG[0])
        if sha256_bytes(data) != held_pin:
            _refuse("BUILD_INPUT_HASH", "cached held-copies register does not hash to its pin", "S2")
        held = held_copies.parse(data, "S2")
    established = None
    comp_pin = completeness_register.pin(ctx.spec)
    if comp_pin:
        name = completeness_register.CONFIG[0]
        if name not in inp._loc or inp._loc[name]["sha256"] != comp_pin:
            _refuse("BUILD_PIN_MISMATCH", f"completeness register in the S1 inventory is not the spec pin (tool {completeness_register.TOOL})", "S2")
        data = inp.local(name)
        if sha256_bytes(data) != comp_pin:
            _refuse("BUILD_INPUT_HASH", "cached completeness register does not hash to its pin", "S2")
        established = completeness_register.parse(data, "S2")
    overlays = None
    ovl_pin = metadata_overlays.pin(ctx.spec)
    if ovl_pin:
        name = metadata_overlays.CONFIG[0]
        if name not in inp._loc or inp._loc[name]["sha256"] != ovl_pin:
            _refuse("BUILD_PIN_MISMATCH", f"metadata-overlay register in the S1 inventory is not the spec pin (tool {metadata_overlays.TOOL})", "S2")
        data = inp.local(name)
        if sha256_bytes(data) != ovl_pin:
            _refuse("BUILD_INPUT_HASH", "cached metadata-overlay register does not hash to its pin", "S2")
        overlays = metadata_overlays.parse(data, "S2")
    corrections = None
    tc_pin = text_corrections.pin(ctx.spec)
    if tc_pin:
        name = text_corrections.CONFIG[0]
        if name not in inp._loc or inp._loc[name]["sha256"] != tc_pin:
            _refuse("BUILD_PIN_MISMATCH", f"text-correction register in the S1 inventory is not the spec pin (tool {text_corrections.TOOL})", "S2")
        data = inp.local(name)
        if sha256_bytes(data) != tc_pin:
            _refuse("BUILD_INPUT_HASH", "cached text-correction register does not hash to its pin", "S2")
        corrections = text_corrections.parse(data, "S2", text_corrections.experimental(ctx.spec))
    files, rep = real_corpus.convert_canonical(plan, reader(c["repo"], c["revision"]), lambda n: str(inp.local_path(n)),
                                               register=inp.register, v7_shas=v7_shas,
                                               eligible_c16=eligible_c16_keys(g_adms), held=held, established=established,
                                               overlays=overlays, corrections=corrections,
                                               c16_g06={(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]): g06_bound_derivative(a)
                                                        for a in effective_admissions(g_adms) if a.get("application_eligible") is True})
    text_corrections.require_applied(rep, "S2")
    v1_files = {p[3:]: (data if isinstance(data, str) else _put_blob(work, inp, data)) for p, data in sorted(files.items())}
    report = {"canonical": rep, "v7": v7_reports,
              "restricted_skipped_before_download": inp.inv["layout"]["restricted_skipped_before_download"],
              "dropped_before_download": inp.inv["layout"]["canonical"]["dropped_before_download"]}
    write_bytes(work / CONVERTED, json_pretty({"record_kind": "kbuild_layout_conversion", "v1_files": v1_files, "v7_files": v7_files,
                                               "report": report}))
    return report


def s1_reconcile_listing(ctx: BuildContext) -> str | None:
    """The reconcile prefix listing S1 authenticated live (None when the plan named no reconcile inputs)."""
    inv = ctx.stage_json("S1", "INVENTORY.json")
    return ((inv.get("layout") or {}).get("reconcile_inputs") or {}).get("listing_sha256")


def s1_reconcile_dependencies(ctx: BuildContext) -> str | None:
    """The digest of the live-authenticated identities of the reconcile dependency set S1 recorded (None when the
    plan named no reconcile inputs)."""
    inv = ctx.stage_json("S1", "INVENTORY.json")
    return ((inv.get("layout") or {}).get("reconcile_inputs") or {}).get("dependency_sha256")


def s2_validate(ctx: BuildContext, work: Path) -> None:
    # R2 gate integration: first step of the first offline stage, once S1 has filled the corpus cache: the public
    # comparison inventory must reconcile to the bound corpus revision (refuses BUILD_PUBLIC_INVENTORY_NOT_RECONCILED)
    rec = miml.s2_reconcile(ctx.spec, ctx.stage_json("S0", miml.BINDING_FILE), ctx.hf_cache or ctx.mirror, work, "S2",
                            hf_cache=ctx.hf_cache, s1_listing_sha256=s1_reconcile_listing(ctx),
                            s1_dependency_sha256=s1_reconcile_dependencies(ctx))
    write_bytes(work / miml.RECONCILE_RECORD, json_pretty(dict(rec, cache="HF_CACHE" if ctx.hf_cache else "FIXTURE_MIRROR")))
    inp0 = Inputs(ctx, s2_dir=work, with_s3=False)
    conversion = convert_real(ctx, inp0, work) if inp0.real else None
    # every producer generation validates strictly on its own (a partial exchange is refused here)
    members, ex = [], []
    for i, m in enumerate(inp0.members):
        ex = _strict(m["exchange"], inp0.register, m["pin"]["corpus_generation_id"])   # the last one is the shipped one
        mpop = genmod.population(m["exchange"])
        mrr = receipt_resolution(mpop, json.loads(m["exchange"]["GENERATION.json"]), m["receipts"], inp0.register)
        members.append({"corpus_generation_id": m["pin"]["corpus_generation_id"], "role": "CURRENT_SHIPPED" if i == len(inp0.members) - 1
                        else "RETAINED_GOVERNANCE", "warnings": len(ex), "records": {k: len(v) for k, v in sorted(mpop.items())},
                        "unresolved_admissions": len(mrr["unresolved_admissions"])})
    genmod.require_succession(inp0.members)
    inp = Inputs(ctx, s2_dir=work, with_s3=False)
    ex_err = []
    pop = inp.population()
    rr = receipt_resolution(pop, inp.gen_manifest, inp.receipts, inp.register) if inp.gen_manifest else \
        {"resolved_admissions": [], "unresolved_admissions": {}, "artefact_issues": {}, "deferred_to_site_importer": {}}
    # v1 path: the existing v1 validator over a scratch unsigned tree (development mode, unsigned allowed)
    recs = inp.v1_records()
    scratch = ctx.build_root / ".tmp-S2-v1"
    rmtree(scratch)
    try:
        write_release_tree(scratch, release_manifest_template=inp.template, spec=ctx.spec, defaults=inp.defaults, register=inp.register,
                           key_id=inp.inv["dev_signing"]["key_id"], v1_source=inp.v1_source, records=recs, originals=inp.originals(),
                           texts={"text/" + p[5:]: b for p, b in inp.v1_paths("text/").items()}, research=inp.v1_group("research/"), c16_files={})
        write_bytes(scratch / SUMS, sums_bytes(scratch))
        rep = validate_bundle(scratch, mode="development", allow_unsigned_dev=True, register=inp.register)
    finally:
        rmtree(scratch)
    v1_err = [i for i in rep.issues if i.severity == "error"]
    if v1_err:
        _refuse(v1_err[0].code, "v1 validation failed: " + v1_err[0].message, "S2", _issue_list(v1_err))
    v7_shas = set().union(*inp.v7_sets().values()) if inp.v7_files else set()
    g_idents, g_adms = genmod.governance(inp.members)   # SG-1 across every pinned generation (retained ones included)
    legacy = legacy_issues(recs["documents"], g_idents, g_adms, inp.hf_pins(), v7_shas)
    # SG-1: refused when a SERVABLE v1 record is not independently established (a relabel). A copy the conversion
    # emitted not servable (a v7 candidate original: publication STAGED) is accounted quarantined, as the site does.
    servable = {d["doc_id"] for d in recs["documents"] if v1_servable_reason(d) is None}
    relabel = [x for x in legacy if x["doc_id"] in servable]
    if relabel:
        _refuse(relabel[0]["code"], relabel[0]["reason"], "S2", relabel)
    write_bytes(work / "VALIDATION.json", json_pretty({
        "exchange": {"corpus_generation_id": inp.generation["corpus_generation_id"] if inp.generation else None,
                     "contract": inp.gen_manifest["contract"] if inp.gen_manifest else None,
                     "producer_generations": members,
                     "mode": "strict", "errors": 0, "warnings": len(ex) - len(ex_err), "records": {k: len(v) for k, v in sorted(pop.items())}},
        "conversion": conversion,
        "receipts": {"artefacts": len(inp.receipts), **rr,
                     "note": "receipt resolution is item-level (B01 section 4): an eligible admission whose receipts do not resolve "
                             "is accounted not servable and the site quarantines it; SITE_RECOMPUTABLE facts need the copy's bytes "
                             "and are re-checked by the site importer (B01)"},
        "v1": {"checked_files": rep.checked_files, "checked_records": rep.checked_records,
               "warnings": sorted({i.code for i in rep.issues if i.severity != "error"})},
        "legacy_sg1": {"v1_documents": len(recs["documents"]), "servable_relabels": 0,
                       "not_servable_not_established": sorted({x["doc_id"] for x in legacy}),
                       "v7_candidate_hashes": len(v7_shas),
                       "v7_inventory": ("v7 candidate sets: " + ", ".join(sorted(inp.v7_files))) if inp.v7_files else
                       "no v7 candidate set in this build's inputs; v7 relabel check not exercised"},
        "register": {"config_sha256": inp.register.config_sha256, "restriction_ids": sorted(inp.register.restriction_ids)}}))


# ===================================================================================== S3 text

def _marker_pages(text: str) -> list[int] | None:
    import re
    pages = [int(m) for m in re.findall(r"^\[\[page (\d+)\]\]$", text, flags=re.M)]
    return pages or None


def rederived_record(t: dict, data: bytes, pages_txt: dict[int, str]) -> dict:
    """The v1 derived-text record for a re-derived derivative: same derivative identity (doc, copy, pipeline), new text
    hash, page hashes and passages (build_sample.passages_for, unchanged); the re-derivation is named in the tools."""
    bs_mod = real_corpus._build_sample()
    old = {p["page"]: p for p in t["pages"]}
    pages, passages = [], []
    for n in sorted(pages_txt):
        body = pages_txt[n]
        o = old.get(n, {})
        pages.append({"page": n, "method": o.get("method") or ("pdf_text" if body.strip() else "none"), "char_count": len(body),
                      "ocr_engine": o.get("ocr_engine"), "ocr_mean_confidence": o.get("ocr_mean_confidence"),
                      "low_confidence": bool(o.get("low_confidence", False)), "has_word_boxes": bool(o.get("has_word_boxes", False)),
                      "text_sha256": sha256_bytes(body.encode("utf-8"))})
        passages += bs_mod.passages_for(n, body)
    tools = dict((t.get("pipeline") or {}).get("tools") or {}, page_rederive="mimamsa-kbuild-page-rederive/1 (no OCR)")
    return dict(t, text_sha256=sha256_bytes(data), pages=pages, passages=passages, pipeline=dict(t["pipeline"], tools=tools))


def _v7_rederive(inp: "Inputs", work: Path, cfg: dict) -> list[dict]:
    """Cycle 15 v7 page text (pages.jsonl.gz) -> [[page N]] derivatives under S3/v7/<name>/text/<original sha>.txt.
    Reference only: never shipped, never served. Each page's text is checked against the record's page_text_sha256 and
    every from_v7_record span against the re-derived page (the anchors would bind to these derivatives)."""
    from mimamsa_contract.c16 import adapters
    out = []
    plan = inp.plan()
    for pkg in (plan or {}).get("v7") or []:
        read = inp.reader(pkg["repo"], pkg["revision"])
        recs = real_corpus.v7_records(read, pkg)
        pages = real_corpus.v7_pages(read, pkg)
        rep = {"name": pkg["name"], "documents": 0, "pages": 0, "page_hash_equal": 0, "page_hash_differs": 0,
               "pages_absent_from_package": 0, "spans": 0, "spans_bound": 0, "spans_unbound": 0, "derivative_bytes": 0, "skipped_restricted": 0}
        index = []
        for r in sorted(recs, key=lambda r: r["original_sha256"]):
            if inp.register.is_restricted(sha256=r["original_sha256"], doc_id=r["doc_id"]):
                rep["skipped_restricted"] += 1
                continue
            p = pages.get(r["doc_id"], {})
            if not p:
                continue
            data, pmap, _kind = page_format.rederive(page_list=p, config=cfg)
            rel = f"v7/{pkg['name']}/text/{r['original_sha256']}.txt"
            write_bytes(work / rel, data)
            want = r.get("page_text_sha256") or []
            for n in range(1, (r.get("page_count") or len(want)) + 1):
                if n not in pmap:
                    rep["pages_absent_from_package"] += 1
                elif n - 1 < len(want) and want[n - 1] == sha256_bytes(pmap[n].encode("utf-8")):
                    rep["page_hash_equal"] += 1
                else:
                    rep["page_hash_differs"] += 1
            anchors, _rels = adapters.from_v7_record(r, corpus_generation_id=f"CG-V7-REFERENCE-{pkg['name']}")
            for a in anchors:
                rep["spans"] += 1
                pg, s = a["locator"]["physical_page"], a["text_span"]
                body = pmap.get(pg)
                ok = body is not None and sha256_bytes(body[s["char_start"]:s["char_end"]].encode("utf-8")) == s["text_sha256"]
                rep["spans_bound" if ok else "spans_unbound"] += 1
            rep["documents"] += 1
            rep["pages"] += len(pmap)
            rep["derivative_bytes"] += len(data)
            index.append({"doc_id": r["doc_id"], "original_sha256": r["original_sha256"], "v7_derivative_sha256": r["derivative_sha256"],
                          "rederived_text_sha256": sha256_bytes(data), "pages": len(pmap), "path": rel})
        write_bytes(work / f"v7/{pkg['name']}/INDEX.jsonl", v1_jsonl(index))
        out.append(rep)
    return out


def s3_text(ctx: BuildContext, work: Path) -> None:
    inp = Inputs(ctx, with_s3=False)
    recs = inp.v1_records()
    pin = real_corpus.plan_pin(ctx.spec, page_format.TOOL)
    cfg = page_format.load_config(inp.local(PAGE_CONFIG[0])) if pin else None
    checked, rederived, unresolved, out_recs = 0, [], [], []
    for t in sorted(recs["derived_text"], key=lambda r: r["text_path"]):
        sha = inp.v1_files.get("text/" + t["text_path"][5:]) if t["text_path"].startswith("text/") else None
        if sha is None:
            _refuse("BUILD_INPUT_MISSING", "a v1 derivative's text file is not in the pinned revision", "S3")
        data = inp.blob(sha)
        if sha256_bytes(data) != t["text_sha256"]:
            _refuse("BUILD_INPUT_HASH", "a v1 derivative does not hash to its record", "S3")
        pages = _marker_pages(data.decode("utf-8"))
        declared = sorted(p["page"] for p in t["pages"])
        if pages is not None and sorted(pages) == declared:
            write_bytes(work / t["text_path"], data)
            out_recs.append(t)
            checked += 1
            continue
        if cfg is None:
            unresolved.append({"doc_id": t["doc_id"], "reason": "no pinned page re-derivation config (tool mimamsa_kbuild.page_rederive)"})
            continue
        try:
            new, pmap, kind = page_format.rederive(data.decode("utf-8"), config=cfg)
        except (ValueError, UnicodeDecodeError) as exc:
            unresolved.append({"doc_id": t["doc_id"], "reason": str(exc)})
            continue
        if sorted(pmap) != declared:
            unresolved.append({"doc_id": t["doc_id"], "reason": "re-derived pages differ from the record's declared pages"})
            continue
        write_bytes(work / t["text_path"], new)
        out_recs.append(rederived_record(t, new, pmap))
        rederived.append({"doc_id": t["doc_id"], "from_text_sha256": t["text_sha256"], "to_text_sha256": sha256_bytes(new), "source": kind})
    if unresolved:
        _refuse("BUILD_S3_REDERIVE", "v1 derivatives not in [[page N]] format could not be re-derived under the pinned config", "S3", unresolved)
    write_bytes(work / REDERIVED, v1_jsonl(sorted(out_recs, key=lambda r: r["doc_id"])))
    v7 = _v7_rederive(inp, work, cfg) if (cfg is not None and inp.real) else []
    pop = inp.population()
    held = sum(1 for a in pop.get("admissions", []) if a["decision"].startswith("HELD_"))
    write_bytes(work / "TEXT_REPORT.json", json_pretty({
        "v1_derivatives_verified": checked, "v1_rederived": len(rederived), "v1_rederived_items": rederived,
        "ocr_config": cfg, "ocr_config_sha256": pin, "ocr_run": False,
        "v7_rederived_reference_only": v7,
        "c16_items_promoted": 0, "c16_held_admissions_seen": held,
        "rule": "the central build never promotes a held C16 item; OCR of the local collection stays with the producer (R3, R4)"}))


# ===================================================================================== S4 bundle

def _accounting(ctx: BuildContext, inp: "Inputs", docs: list[dict], pop: dict, shipped: set[str], unresolved: set[str], sid: str,
                derived_text: list[dict] | None = None) -> bytes:
    """registers/source_accounting.json bytes (accounting.register_bytes); refuses if it does not reconcile (R1-R7).
    V3A-02: an eligible copy whose served v1 text is not its G06-verified derivative (`g06_binding` over
    `derived_text`) is declared quarantined, SERVED_TEXT_NOT_G06_BOUND."""
    g = inp.generation
    exp = text_corrections.experimental(ctx.spec)   # PD-EXP-01
    unbound = {(r[0], r[1]) for r in g06_binding(derived_text or [], pop.get("admissions", []), exp)["unbound"]} if g is not None else set()
    try:
        reg = source_accounting(
            release_id=ctx.spec["release"]["release_id"], v1_docs=docs, shipped_original_shas=shipped, g06_unbound=unbound,
            generations=[{**{k: g[k] for k in ("corpus_generation_id", "generation_manifest_sha256", "hf_repo", "hf_revision")},
                          "identities": pop.get("identities", []), "admissions": pop.get("admissions", []), "receipts_unresolved": unresolved}]
            if g is not None else [],
            v7_sets=inp.v7_sets())
    except ValueError as exc:
        _refuse("BUILD_ACCOUNTING", str(exc), sid)
    return accounting.register_bytes(reg)


def _c16_derivative_texts(inp: "Inputs", pop: dict, derived_text: list[dict]) -> dict[str, Path]:
    """text/<sha256>.txt for each derivative an eligible C16 copy needs (release.c16_derivative_needs) that the v1
    texts do not already ship and the pinned generation carries; the site verifies them by hash (kind "text")."""
    need = c16_derivative_needs(pop.get("identities", []), pop.get("admissions", []))
    shipped = {d.get("text_sha256") for d in derived_text}
    return {f"text/{s}.txt": inp.derivatives[s] for s in sorted(need - shipped) if s in inp.derivatives}


def s4_g06_binding(derived_text: list[dict], admissions: list[dict], has_generation: bool, experiment: bool) -> dict:
    """G06_BINDING's binding: `g06_binding` when a producer generation is pinned; otherwise nothing is C16-governed (an
    experiment build still lists an empty experiment_rebound; Codex PR 161)."""
    if has_generation:
        return g06_binding(derived_text, admissions, experiment)
    return {"bound": [], "unbound": [], **({"experiment_rebound": []} if experiment else {})}


def s4_bundle(ctx: BuildContext, work: Path) -> None:
    inp = Inputs(ctx)
    recs = inp.v1_records()
    pop = inp.population()
    originals = inp.originals()
    texts = {p.relative_to(ctx.stage_dir("S3")).as_posix(): p for p in files_under(ctx.stage_dir("S3") / "text")}
    texts.update(_c16_derivative_texts(inp, pop, recs["derived_text"]))
    c16 = {f"corpus-v2/{name}": data for name, data in inp.exchange.items()}
    c16.update({f"registers/receipts/{k.split('/')[-1]}": v for k, v in inp.receipts.items()})
    src = f"hf:{inp.v1_source['hf_repo']}@{inp.v1_source['hf_revision']}"
    c16["registers/integrity.jsonl"] = integrity_rows(recs["documents"], originals, src)
    unresolved = set(ctx.stage_json("S2", "VALIDATION.json")["receipts"]["unresolved_admissions"])
    c16[ACCOUNTING_FILE] = _accounting(ctx, inp, recs["documents"], pop, set(originals), unresolved, "S4", recs["derived_text"])
    # V3A-02: which derivative each eligible copy serves, against the derivative its G06 receipt verified (audit record,
    # not shipped); unbound copies are declared quarantined above and S5 re-checks the reference site
    exp = text_corrections.experimental(ctx.spec)   # PD-EXP-01: -exp- development builds only
    binding = s4_g06_binding(recs["derived_text"], pop.get("admissions", []), inp.generation is not None, exp)
    write_bytes(work / "G06_BINDING.json", json_pretty({
        "rule": "an eligible copy is served only if its served v1 derived text is exactly its effective G06 receipt's derivative_sha256",
        "bound": len(binding["bound"]), "unbound": len(binding["unbound"]),
        "unbound_copies": [{"doc_id": d, "sha256": s, "served_text_sha256": t, "g06_derivative_sha256": g}
                           for d, s, t, g in binding["unbound"]],
        **({"experiment_rebound": [{"doc_id": d, "sha256": s, "served_text_sha256": t, "g06_derivative_sha256": g,
                                    "marking": text_corrections.C16_EXPERIMENT_VALUE} for d, s, t, g in binding["experiment_rebound"]]}
           if exp else {}),
        # R2-B1 (owner decisions B1/B8): the application's quotation gate measured over the bound copies (audit only)
        "quote_permission": quote_permission_audit(recs["derived_text"], pop.get("identities", []), pop.get("admissions", []),
                                                   recs["documents"], exp) if inp.generation is not None else None}))
    for name, hashes in inp.v7_sets().items():   # 2.1 CS1-CS5: one file per declared V7_REFERENCE source
        c16[accounting.candidate_set_path(f"v7:{name}")] = accounting.candidate_set_bytes(hashes)
    c16.update(product_inputs.tree_files(inp))   # contract 2.2: listed in RELEASE.json and read by the disclosure pre-check
    if product_inputs.REGISTER_PATH in c16:
        product_inputs.require_true_labels(json.loads(c16[product_inputs.REGISTER_PATH]), recs["derived_text"])
    product_inputs.require_library_fit(recs["derived_text"], fixture=_fixture_build(ctx))   # with or without a register: every library
    write_release_tree(work / "tree", release_manifest_template=inp.template, spec=ctx.spec, defaults=inp.defaults, register=inp.register,
                       key_id=inp.inv["dev_signing"]["key_id"], v1_source=inp.v1_source, records=recs, originals=originals,
                       texts=texts, research=inp.v1_group("research/"), c16_files=c16)
    # R2 gate integration: the early MIML pre-check. S4/tree holds every release unit except the S6 accelerators and the
    # S7 manifests, so the same gate runs here, before S5/S6 and the signing path; nothing is written to the tree after it.
    write_bytes(work / miml.PRECHECK_FILE, json_pretty(
        miml.precheck(ctx.spec, ctx.stage_json("S0", miml.BINDING_FILE), work / "tree",
                      lambda spec, tree, sid: miml_disclosure_gate(spec, tree, sid, evidence_dir=ctx.build_root / REFUSALS_DIR,
                                                                   fixture=_fixture_build(ctx)),
                      "S4")))


# ===================================================================================== S5 reference import

def _sign_copy(tree: Path, dst: Path, key_path, ctx: BuildContext | None = None, stage: str = "S5") -> bytes:
    rmtree(dst)
    for p in files_under(tree):
        copy_file(p, dst / p.relative_to(tree))
    sums = sums_bytes(dst)
    write_bytes(dst / SUMS, sums)
    sk, pub = load_dev_key(key_path)
    if ctx is not None:
        require_staged_register(ctx, stage)   # the final check before this signature
    write_bytes(dst / SIG, sk.sign(sums))
    return pub


def site_g06_binding(gdir: Path, experiment: bool = False) -> dict:
    """V3A-02, S5: the reference site's ACTUAL selection, read back from the materialised generation (not from the
    importer's report): for every served C16 copy, each servable derived text the generation serves for it must hash
    to the derivative the copy's effective G06 receipt verified, as named in the materialised, digest-checked
    corpus-v2/admissions.jsonl. Returns {"checked": n, "issues": [...]}; any issue refuses S5.
    PD-EXP-01: with `experiment` and a development-mode import only, an EXPERIMENT_UNVERIFIED corrected record that names
    exactly the copy's G06 derivative is accepted when its own file hashes to its text_sha256 (counted "experiment_rebound")."""
    gen = json.loads((gdir / "generation.json").read_text(encoding="utf-8"))
    c16 = gen.get("c16")
    if not c16:
        return {"checked": 0, "issues": []}
    issues: list[dict] = []
    served = {(d, s) for d, s in c16.get("served_copies", [])}
    files = c16.get("files") or {}
    adm_files = sorted(r for r in files if re.fullmatch(r"corpus-v2/admissions(\.[0-9]{4})?\.jsonl", r))
    adms: list[dict] = []
    for rel in adm_files:
        f = gdir / rel
        if not f.is_file() or sha256_file(f) != files[rel]:
            adm_files = []
            break
        adms += parse_jsonl(f.read_bytes())
    if served and not adm_files:
        return {"checked": 0, "issues": [{"code": "BUILD_G06_BINDING", "doc_id": None,
                                          "reason": "materialised admissions absent or not the generation's digest"}]}
    eff = {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]): a for a in effective_admissions(adms)}
    ok_der = set(gen["servable"].get("derived_text", [])) | set((gen.get("locally_excluded") or {}).get("derived_text", []))
    exp = experiment and gen.get("import_mode") == "development"
    checked = rebound = 0
    for t in parse_jsonl((gdir / "records" / "derived_text.jsonl").read_bytes()) if (gdir / "records" / "derived_text.jsonl").is_file() else []:
        did = f"{t['doc_id']}@{t['pipeline']['name']}/{t['pipeline']['version']}"
        key = (t["doc_id"], t["source_copy_sha256"])
        if did not in ok_der or key not in served:
            continue
        checked += 1
        a = eff.get(key)
        der = g06_bound_derivative(a) if a else None
        f = gdir / "derived" / f"{t['text_sha256']}.txt"
        actual = sha256_file(f) if f.is_file() else None
        m = text_corrections.c16_experiment_g06(t) if exp else None
        if m is not None and der is not None and m == der and actual == t["text_sha256"]:
            rebound += 1
            continue
        if der is None or t["text_sha256"] != der or actual != der:
            issues.append({"code": "BUILD_G06_BINDING", "doc_id": t["doc_id"],
                           "reason": "a served C16 copy's selected derived text is not its G06-verified derivative"})
    return {"checked": checked, "issues": issues, **({"experiment_rebound": rebound} if exp else {})}


def s5_ref_import(ctx: BuildContext, work: Path) -> None:
    from mimamsa_importer import configure_site, import_release
    inp = Inputs(ctx)
    scratch = ctx.build_root / ".tmp-S5-bundle"
    try:
        pub = _sign_copy(ctx.stage_dir("S4") / "tree", scratch, ctx.dev_key_path, ctx, "S5")
        if pub != inp.dev_pub():
            _refuse("BUILD_DEV_KEY_CHANGED", "development key differs from the S1 inventory", "S5")
        site = work / "site"
        configure_site(site, exclusion_channel="none")
        res = import_release(scratch, site, trusted_public_key=pub, mode="development", register=inp.register)
    finally:
        rmtree(scratch)
    if not res.activated:
        _refuse("BUILD_REF_IMPORT_REFUSED", "the reference site refused the bundle: " + "; ".join(res.refused_reasons), "S5")
    c16 = res.c16 or {}
    binding = site_g06_binding(site / "generations" / res.release_id, text_corrections.experimental(ctx.spec))
    if binding["issues"]:
        _refuse("BUILD_G06_BINDING", "the reference site serves a C16 copy text that its G06 receipt did not verify", "S5", binding["issues"])
    # the copies S4 declared unbound must be the ones the site quarantined for it (never served)
    s4_unbound = {(u["doc_id"], u["sha256"]) for u in ctx.stage_json("S4", "G06_BINDING.json")["unbound_copies"]} \
        if (ctx.stage_dir("S4") / "G06_BINDING.json").is_file() else set()
    if s4_unbound & {(c["doc_id"], c["sha256"]) for c in c16.get("copies", []) if c["served"]}:
        _refuse("BUILD_G06_BINDING", "the reference site serves a copy S4 found not G06-bound", "S5")
    write_bytes(work / "REF_IMPORT.json", json_pretty({
        "importer": "app/importer (v1 path plus the B01 C16 stage, development mode, dev key)", "activated": True,
        "release_id": res.release_id, "verified": {k: len(v) for k, v in sorted(res.verified.items())}, "unresolved": len(res.unresolved),
        "unresolved_kinds": sorted({u["kind"] for u in res.unresolved}),
        "c16_import": {"active": c16.get("active"), "contract": c16.get("contract"), "codes": c16.get("codes"),
                       "served_copies": sorted(c["doc_id"] for c in c16.get("copies", []) if c["served"]),
                       "accounting_digests": c16.get("accounting_digests")},
        "g06_binding": {"served_c16_texts_checked": binding["checked"], "unbound_served": 0, "s4_declared_unbound_not_served": len(s4_unbound)}}))


# ===================================================================================== S6 accelerate

def _run_accel(ctx: BuildContext, site: Path, tmp: Path, sid: str) -> dict:
    tool = ctx.accel_tool
    if tool is None or not Path(tool).is_file():
        _refuse("BUILD_TOOL_MISSING", "KBuildAccel.dll not built (python -m mimamsa_kbuild build-accel)", sid)
    workers = stage_workers(ctx.spec, "S6", ctx.budget)
    summary = tmp / "summary.json"
    cmd = ["dotnet", str(tool), "--site", str(site), "--text-dir", str(tmp / "text"), "--index-dir", str(tmp / "index"),
           "--graph-out", str(tmp / "graph"), "--build-time", ctx.spec["pinned_build_time"], "--out", str(summary)]
    env = child_env(ctx.budget, workers)
    p, child_peak = run_child(cmd, env=env, creationflags=child_creationflags(ctx.budget), timeout=3600)
    if p.returncode != 0:
        # V3A-13: a stop at a configured memory limit is refused with that limit, the measured peaks and the evidence
        mem = memory_limit_refusal(ctx.budget, sid, "KBuildAccel", p.returncode, p.stderr, env, child_peak,
                                   memory_snapshot().get("job_peak_committed_bytes"))
        if mem is not None:
            raise mem
        _refuse("BUILD_ACCEL_FAILED", f"KBuildAccel exited {p.returncode}: {(p.stderr or '')[-400:]}", sid)
    return json.loads(summary.read_text(encoding="utf-8"))


def _canonical_rows(raw: Path, table: str, allowlist: dict, sid: str) -> bytes:
    spec = next(t for t in allowlist["tables"] if t["table"] == table)
    rows = [json.loads(x) for x in raw.read_text(encoding="utf-8").split("\n") if x.strip()]
    data = knowledge_rows.row_file_bytes(rows, spec["primary_key"])
    issues = knowledge_rows.row_file_issues(table, data, allowlist)
    if issues:
        _refuse(issues[0].code, f"{table}: {issues[0].message}", sid, _issue_list(issues))
    return data


def _single_dir(root: Path, sid: str) -> Path:
    subs = [p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")]
    if len(subs) != 1:
        _refuse("BUILD_ACCEL_LAYOUT", f"expected one published generation under {root.name}", sid)
    return subs[0]


def text_store_source_inputs(site: Path) -> tuple[str, list[dict], list[dict]]:
    """(generation id, documents, derived) of the site's ACTIVE generation, as `digests.text_store_source_digest` takes
    them and as the B1 DiskTextStore (TextStoreSourceDigest.ForGeneration) selects them: documents the generation
    serves whose copy matches item_document; derivatives listed servable for such a document's copy."""
    gid = (site / "ACTIVE").read_text(encoding="utf-8").strip()
    gdir = site / "generations" / gid
    gen = json.loads((gdir / "generation.json").read_text(encoding="utf-8"))
    ok_docs, ok_der = set(gen["servable"]["documents"]), set(gen["servable"]["derived_text"])
    item = gen["item_document"]["documents"]
    docs = {}
    for d in parse_jsonl((gdir / "records" / "documents.jsonl").read_bytes()):
        sha = d["source_copy"]["sha256"]
        if d["doc_id"] in ok_docs and (item.get(d["doc_id"]) or [None, None])[1] == sha:
            docs[d["doc_id"]] = sha
    derived = []
    for t in parse_jsonl((gdir / "records" / "derived_text.jsonl").read_bytes()):
        did = f"{t['doc_id']}@{t['pipeline']['name']}/{t['pipeline']['version']}"
        if did in ok_der and docs.get(t["doc_id"]) == t["source_copy_sha256"]:
            derived.append(t)
    return gid, [{"doc_id": k, "copy_sha256": v} for k, v in docs.items()], derived


def text_store_source_digest(site: Path) -> str:
    gid, docs, derived = text_store_source_inputs(site)
    return digests.text_store_source_digest(gid, docs, derived)


def build_accelerators(ctx: BuildContext, site: Path, out: Path, sid: str, pop: dict, allowlist: dict) -> dict:
    """Rows (Python reference derivation), then text store, lexical index and graph (B1 builders through KBuildAccel).
    Every result digest is computed with mimamsa_contract.c16.digests (2.1 byte definitions)."""
    tables = []
    derived = knowledge_rows.derive_rows(pop)
    for t in sorted(allowlist["tables"], key=lambda t: t["table"]):
        if t["derivation"] != "PYTHON_REFERENCE":
            continue
        data = knowledge_rows.row_file_bytes(derived[t["table"]], t["primary_key"])
        issues = knowledge_rows.row_file_issues(t["table"], data, allowlist) + knowledge_rows.rederive_compare(t["table"], data, pop, allowlist)
        if issues:
            _refuse(issues[0].code, f"{t['table']}: {issues[0].message}", sid, _issue_list(issues))
        write_bytes(out / "accelerators" / "rows" / f"{t['table']}.jsonl", data)
        tables.append({"table": t["table"], "row_count": len(derived[t["table"]]), "rows_sha256": knowledge_rows.rows_sha256(data)})
    # V3 Stream A (memory): the derived rows are written; release them before the .NET child starts (it shares the job's
    # memory limit with this process). Nothing below reads them.
    derived = data = None
    gc.collect()
    tmp = ctx.build_root / f".tmp-{sid}-accel"
    rmtree(tmp)
    tmp.mkdir(parents=True)
    try:
        summary = _run_accel(ctx, site, tmp, sid)
        manifests = {}
        # TEXT_STORE ships prebuilt (B04 section 5): its source digest is the bundle-independent 2.1 digest, which the
        # site recomputes from its own generation records before adopting the store (DiskTextStore.AdoptShipped).
        for kind, sub, dst in (("TEXT_STORE", "text", "accelerators/text-store"), ("LEXICAL_INDEX", "index", "accelerators/search-index")):
            gdir = _single_dir(tmp / sub, sid)
            names = sorted(p.name for p in gdir.iterdir())
            if not set(names) <= {"text.sqlite", "search.sqlite", "MANIFEST.json"} or "MANIFEST.json" not in names:
                _refuse("BUILD_ACCEL_LAYOUT", f"unexpected files in the published {kind}", sid)
            for n in names:
                copy_file(gdir / n, out / dst / n)
            manifests[kind] = json.loads((gdir / "MANIFEST.json").read_text(encoding="utf-8"))
            db = out / dst / ("text.sqlite" if kind == "TEXT_STORE" else "search.sqlite")
            if sha256_file(db) != manifests[kind]["file_sha256"]:   # = digests.file_digest, streamed
                _refuse("BUILD_ACCEL_DIGEST", f"{kind} file does not hash to its MANIFEST.json", sid)
        ts_digest = text_store_source_digest(site)
        if manifests["TEXT_STORE"]["source_digest"] != ts_digest:
            _refuse("BUILD_ACCEL_DIGEST", "the text store's source digest is not digests.text_store_source_digest of the generation", sid)
        graph_tables, ids = [], {}
        for table, raw in (("graph_nodes", "nodes.raw.jsonl"), ("graph_edges", "edges.raw.jsonl")):
            data = _canonical_rows(tmp / "graph" / raw, table, allowlist, sid)
            write_bytes(out / "accelerators" / "graph" / f"{table}.jsonl", data)
            ids[table] = [json.loads(x)["id"] for x in data.split(b"\n") if x]
            graph_tables.append({"table": table, "row_count": len(ids[table]), "rows_sha256": knowledge_rows.rows_sha256(data)})
        if digests.graph_digest(summary["graph_builder_version"], ids["graph_nodes"], ids["graph_edges"]) != summary["graph_digest"]:
            _refuse("BUILD_ACCEL_DIGEST", "GraphStore.Digest differs from digests.graph_digest over the shipped graph rows", sid)
    finally:
        rmtree(tmp)
    return {"rows": {"tables": tables}, "graph": {"tables": graph_tables, "digest": summary["graph_digest"],
                                                  "builder_version": summary["graph_builder_version"],
                                                  "nodes": summary["graph_nodes"], "edges": summary["graph_edges"]},
            "text_store": {**{k: manifests["TEXT_STORE"][k] for k in ("format", "generation", "source_digest", "documents", "pages", "passages", "file_sha256", "built_utc")},
                           "shipped": True, "accounting": "SHIPPED"},
            "lexical_index": {k: manifests["LEXICAL_INDEX"][k] for k in ("format", "generation", "source_digest", "documents", "passages", "terms", "file_sha256", "built_utc")},
            "vectors": {"status": "OMITTED_DEGRADED", "reason": "CP-1 is lexical-only: no vectors are built and nothing embeds (SG-4)"},
            "generation_id": summary["generation_id"], "documents": summary["documents"], "passages": summary["passages"]}


def s6_accelerate(ctx: BuildContext, work: Path) -> None:
    inp = Inputs(ctx)
    acc = build_accelerators(ctx, ctx.stage_dir("S5") / "site", work, "S6", inp.population(), inp.allowlist)
    write_bytes(work / "ACCELERATORS.json", json_pretty(acc))


# ===================================================================================== S7 assemble (B05-minimal)

_TOOL = lambda name: {"name": name, "version": VERSION, "commit": None, "config_sha256": None}  # noqa: E731


def _jsonl_count(root: Path, paths: list[str]) -> int:
    return sum(sum(1 for x in (root / p).read_bytes().split(b"\n") if x.strip()) for p in paths if p.endswith(".jsonl"))


def knowledge_release_manifest(ctx: BuildContext, inp: Inputs, rel: Path, acc: dict) -> dict:
    spec = ctx.spec
    E = lambda prefix: file_entries(rel, prefix)  # noqa: E731
    paths = lambda es: [e["path"] for e in es]    # noqa: E731
    originals, text, research = E("originals"), E("text"), E("research")
    records = [e for e in E("data") + E("corpus-v2") if not e["path"].startswith("corpus-v2/admissions")]
    admission = E("corpus-v2/admissions.jsonl") + E(ACCOUNTING_FILE) + E(CANDIDATE_SET_DIR) + E("registers/receipts")
    integrity = E("registers/integrity.jsonl")
    rows, graph = E("accelerators/rows"), E("accelerators/graph")
    index, tstore = E("accelerators/search-index"), E("accelerators/text-store")
    auth = lambda cid, kind, fmt, files, digest, count, verify: {  # noqa: E731
        "component_id": cid, "kind": kind, "format": fmt, "authority": "AUTHORITATIVE", "transport": "FULL", "files": files,
        "result_digest": digest, "result_count": count, "source_digest": None, "builder": None, "model_sha256": None,
        "disk_budget_bytes": None, "fallback": None, "verify": verify}
    base_verify = ["SHA256_EACH_FILE", "RESULT_DIGEST", "RESTRICTED_REGISTER"]
    records_digest = concat_digest(rel, paths(records))
    acc_comp = lambda cid, kind, fmt, files, digest, count, source, builder, verify, **kw: {  # noqa: E731
        "component_id": cid, "kind": kind, "format": fmt, "authority": "ACCELERATOR", "transport": "FULL", "files": files,
        "result_digest": digest, "result_count": count, "source_digest": source, "builder": _TOOL(builder), "model_sha256": None,
        "disk_budget_bytes": sum(f["bytes"] for f in files), "fallback": "REBUILD_LOCALLY_CHEAP", "verify": verify, **kw}
    rows_tables = [{**t, "file": f"accelerators/rows/{t['table']}.jsonl"} for t in acc["rows"]["tables"]]
    graph_tables = [{**t, "file": f"accelerators/graph/{t['table']}.jsonl"} for t in acc["graph"]["tables"]]
    gen_shas = sorted(g["generation_manifest_sha256"] for g in spec["inputs"]["producer_generations"])
    comps = [
        auth("originals", "ORIGINALS", "vault-sha256", originals, hashset_digest(e["sha256"] for e in originals), len(originals), base_verify),
        auth("text", "TEXT_DERIVATIVES", "page-marker-v1", text, hashset_digest(e["sha256"] for e in text), len(text), base_verify),
        auth("records", "RECORDS", "canonical-jsonl", records, records_digest, _jsonl_count(rel, paths(records)), base_verify + ["CONTRACT_VALIDATION"]),
        auth("research", "RESEARCH_AIDS", "jsonl", research, concat_digest(rel, paths(research)), _jsonl_count(rel, paths(research)), base_verify),
        auth("integrity", "INTEGRITY_REGISTER", "canonical-jsonl", integrity, concat_digest(rel, paths(integrity)), _jsonl_count(rel, paths(integrity)), base_verify),
        auth("admission", "ADMISSION_REGISTER", "canonical-jsonl", admission, concat_digest(rel, paths(admission)),
             _jsonl_count(rel, paths(admission)), base_verify + ["CONTRACT_VALIDATION"]),
        acc_comp("knowledge-rows", "KNOWLEDGE_ROWS", "mimamsa-knowledge-rows/1", rows, rows_component_digest(rows_tables),
                 sum(t["row_count"] for t in rows_tables),
                 sha256_bytes(canonical.canonical_bytes([gen_shas, inp.allowlist["knowledge_schema_version"]])), "knowledge-rows-reference",
                 ["SHA256_EACH_FILE", "ROW_COUNTS", "ROWS_ALLOWLIST_AND_TYPES", "ROWS_REDERIVE_COMPARE", "SOURCE_DIGEST_EQUALS_SITE"], tables=rows_tables),
        acc_comp("graph", "GRAPH", "c15-graph-rows-v1", graph, acc["graph"]["digest"], acc["graph"]["nodes"] + acc["graph"]["edges"],
                 sha256_bytes(f"{acc['graph']['builder_version']}|{records_digest}".encode()), "graph-builder",
                 ["SHA256_EACH_FILE", "GRAPH_DIGEST", "GRAPH_STRUCTURAL_RECHECK", "SAMPLED_REBUILD_PARITY", "SOURCE_DIGEST_EQUALS_SITE"], tables=graph_tables),
        acc_comp("lexical-index", "LEXICAL_INDEX", acc["lexical_index"]["format"], index, acc["lexical_index"]["file_sha256"],
                 acc["lexical_index"]["passages"], acc["lexical_index"]["source_digest"], "lexical-index-builder",
                 ["SHA256_EACH_FILE", "SQLITE_QUICK_CHECK", "SAMPLED_POSTINGS_REDERIVE", "SAMPLED_QUERY_PARITY", "SOURCE_DIGEST_EQUALS_SITE"]),
    ]
    if acc["text_store"]["shipped"]:   # source_digest: the bundle-independent 2.1 digest (B04 section 5)
        comps.append(acc_comp("text-store", "TEXT_STORE", acc["text_store"]["format"], tstore, acc["text_store"]["file_sha256"],
                              acc["text_store"]["documents"], acc["text_store"]["source_digest"], "text-store-builder",
                              ["SHA256_EACH_FILE", "SQLITE_QUICK_CHECK", "TEXT_STORE_BIND_EXACT", "PAGE_HASH_ON_READ", "SOURCE_DIGEST_EQUALS_SITE"],
                              binding="BIND_EXACT_TO_GENERATION_RECORDS"))
    comps += product_inputs.components(inp, rel, file_entries, concat_digest, _TOOL)
    shipped = {c["kind"] for c in comps}
    accounting = [{"kind": k, "status": "SHIPPED", "reason": "shipped in this release"} for k in c16rules.KNOWLEDGE_KINDS if k in shipped]
    if "TEXT_STORE" not in shipped:
        accounting.append({"kind": "TEXT_STORE", "status": "SITE_BUILDS_CHEAP", "reason": "text store not shipped in this build"})
    accounting.append({"kind": "VECTOR_PACK", "status": "OMITTED_DEGRADED",
                       "reason": "no vectors built (CP-1 lexical-only); the site never embeds passages (SG-4)"})
    accounting += product_inputs.accounting(spec, shipped)
    gates = sorted(g["gate"] for g in inp.gate_status["gates"] if g["status"] == "OPEN" and "KNOWLEDGE" in g["applies_to"])
    return {
        "contract": spec["inputs"]["contracts"]["corpus"], "record_kind": "knowledge_release_manifest", "manifest_format": "MKR-1",
        "release_class": "KNOWLEDGE", "release_id": spec["release"]["release_id"], "release_sequence": spec["release"]["release_sequence"],
        "base": {"mode": "FULL", "base_release_id": None, "base_manifest_sha256": None},
        "corpus_generations": [{"corpus_generation_id": g["corpus_generation_id"], "manifest_sha256": g["generation_manifest_sha256"]}
                               for g in spec["inputs"]["producer_generations"]],
        "compatibility": {"knowledge_format": inp.defaults["knowledge_format"], "min_app_version": inp.defaults["min_app_version"],
                          "max_app_version": inp.defaults["max_app_version"],
                          "contracts": {"v1": spec["inputs"]["contracts"]["v1"], "corpus": spec["inputs"]["contracts"]["corpus"]},
                          "knowledge_schema_version": inp.allowlist["knowledge_schema_version"],
                          "graph_builder_version": acc["graph"]["builder_version"], "index_format": acc["lexical_index"]["format"],
                          "text_store_format": acc["text_store"]["format"], "vector_store_format": "MIMVEC01",
                          "required_models": [m for m in spec["inputs"]["models"] if m["role"] in ("EMBEDDER", "RERANKER")]},
        "components": comps,
        "capability": {"declared_service_level": "DEGRADED_LEXICAL_ONLY", "accounting": accounting, "semantic_search_promised": False,
                       "pending_future_gates": gates},
        "heavy_compute_on_site": {"ocr": "NONE", "embedding": "NONE", "graph_rebuild": "ONLY_IF_ACCELERATOR_REJECTED"},
        "notes": inp.defaults["notes"], "signing_purpose": "release"}


def assert_release_manifest(m: dict, sums: dict[str, str] | None, sid: str, ledger: int = 0) -> None:
    issues = c16rules.record_issues(m, auth_ledger_version=ledger)
    issues += knowledge_rows.manifest_table_owner_issues(m)   # I-2: graph tables only under GRAPH
    if sums is not None:
        issues += c16rules.component_inventory_issues(m, sums)
    if issues:
        _refuse(issues[0].code, "KNOWLEDGE_RELEASE.json fails the contract rules: " + issues[0].message, sid, _issue_list(issues))
    if m["capability"]["declared_service_level"] == "FULL":
        _refuse("KR_FULL_CAPABILITY_CLAIM", "the Stage 2 build never claims FULL service", sid)


def s7_assemble(ctx: BuildContext, work: Path) -> None:
    inp = Inputs(ctx)
    if ctx.spec["release"]["base_mode"] == "DELTA":
        _assemble_full(ctx, inp, work / "full")
        _assemble_delta(ctx, inp, work / "full", work / "release")
    else:
        _assemble_full(ctx, inp, work / "release")
    write_bytes(work / miml.COVERAGE_FILE, json_pretty(precheck_coverage(ctx, work / "release")))


def precheck_coverage(ctx: BuildContext, release: Path) -> dict:
    """R2 gate integration: prove that every unit the S8 gate will scan was pre-checked at S4 byte for byte, or is a
    declared S8-only unit (refuses BUILD_MIML_PRECHECK_COVERAGE otherwise)."""
    prefix = ctx.rel("S4", "tree/")
    s4 = read_manifest(ctx.stage_dir("S4") / STAGE_FILE) or {}
    outs = {o["path"][len(prefix):]: o["sha256"] for o in s4.get("outputs", []) if o["path"].startswith(prefix)}
    return miml.coverage(release, outs, ctx.stage_json("S4", miml.PRECHECK_FILE), "S7")


def _assemble_delta(ctx: BuildContext, inp: "Inputs", full_dir: Path, rel: Path) -> None:
    base_inv = inp.inv["base_release"]
    tmp = ctx.build_root / ".tmp-S7-base"
    try:
        base_dir = deltamod.materialise_base(base_inv, inp.blob_path, tmp)
        trust = parse_trust_list(dev_trust_list(inp.dev_pub()))
        rep = validate_bundle(base_dir, trust_list=trust, mode="development", register=inp.register, current_release_sequence=0)
        if rep.errors:
            _refuse("BUILD_DELTA_BASE_INVALID", "the base release fails signed v1 validation: " + rep.errors[0].message, "S7", _issue_list(rep.errors))
        base_m = json.loads((base_dir / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        bsums, _ = parse_sums((base_dir / SUMS).read_text(encoding="utf-8"))
        bi = c16rules.record_issues(base_m, auth_ledger_version=0) + c16rules.component_inventory_issues(base_m, bsums)
        if bi:
            _refuse("BUILD_DELTA_BASE_INVALID", "the base KNOWLEDGE_RELEASE.json fails the contract rules: " + bi[0].message, "S7")
        base_docs = parse_jsonl((base_dir / "data" / "documents.jsonl").read_bytes())
    finally:
        rmtree(tmp)
    full_m = json.loads((full_dir / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
    dm = deltamod.make_delta(full_m, base_m, base_inv)
    assert_release_manifest(dm, None, "S7")
    ch = deltamod.changes(parse_jsonl((full_dir / "data" / "documents.jsonl").read_bytes()), base_docs)
    deltamod.write_delta_tree(full_dir, dm, json.loads((full_dir / "RELEASE.json").read_text(encoding="utf-8")), ch,
                              base_inv["release_id"], rel)
    sums = sums_bytes(rel)
    write_bytes(rel / SUMS, sums)
    entries, bad = parse_sums(sums.decode("utf-8"))
    if bad:
        _refuse("SUMS_MALFORMED", "generated SHA256SUMS is malformed", "S7")
    assert_release_manifest(dm, entries, "S7")


def _assemble_full(ctx: BuildContext, inp: "Inputs", rel: Path) -> None:
    for base in (ctx.stage_dir("S4") / "tree", ctx.stage_dir("S6")):
        for p in files_under(base):
            r = p.relative_to(base).as_posix()
            if base.name == "S6" and not r.startswith("accelerators/"):
                continue
            link_or_copy(p, rel / r)
    for r, data in product_inputs.accelerator_files(inp).items():
        write_bytes(rel / r, data)
    m = knowledge_release_manifest(ctx, inp, rel, ctx.stage_json("S6", "ACCELERATORS.json"))
    assert_release_manifest(m, None, "S7")
    write_bytes(rel / "KNOWLEDGE_RELEASE.json", json.dumps(m, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    sums = sums_bytes(rel)
    write_bytes(rel / SUMS, sums)
    entries, bad = parse_sums(sums.decode("utf-8"))
    if bad:
        _refuse("SUMS_MALFORMED", "generated SHA256SUMS is malformed", "S7")
    assert_release_manifest(m, entries, "S7")


# ===================================================================================== S8 sign (development only)

MIML_GATE_REPORT = "MIML_DISCLOSURE_GATE.json"


REFUSALS_DIR = "refusals"   # R2 pre-check diagnosis: gate evidence kept on refusal (never a *.partial; never cleared)


def _path_class(path: str) -> str:
    """Top-level class of a gate finding / PDF unit path: 'originals/', 'text/', ... or a root file name."""
    head = path.split("#", 1)[0].split("!", 1)[0]
    return head.split("/", 1)[0] + "/" if "/" in head else head


def gate_refusal_counts(rep: dict) -> dict:
    """Counts only (no detail, no hashes): findings by check, by path class x check; PDF failures by class x reason."""
    import collections
    by_check, by_class = collections.Counter(), collections.defaultdict(collections.Counter)
    for f in rep.get("findings", []):
        by_check[f["check"]] += 1
        by_class[_path_class(f["path"])][f["check"]] += 1
    fails = (rep.get("pdf") or {}).get("failures", [])
    fail_class = collections.defaultdict(collections.Counter)
    for f in fails:
        fail_class[_path_class(f["unit"])][f["reason"]] += 1
    return {"findings": sum(by_check.values()), "findings_by_check": dict(sorted(by_check.items())),
            "findings_by_class": {k: dict(sorted(v.items())) for k, v in sorted(by_class.items())},
            "pdf_failures": len(fails),
            "pdf_failures_by_class": {k: dict(sorted(v.items())) for k, v in sorted(fail_class.items())},
            "internal_error": rep.get("internal_error")}


def write_gate_refusal_evidence(evidence_dir: Path, spec: dict, sid: str, code: str, message: str, rep: dict) -> Path:
    """The full gate report, written atomically BEFORE the refusal is raised, outside any stage .partial directory (the
    start-of-run cleanup never touches it). Finding `detail` (hash prefixes / fingerprint ids, which carry the 9-gram
    run hashes) is withheld; paths, lines, checks, unit ids, reasons and counts are kept."""
    import datetime
    from .fsutil import write_atomic
    report = dict(rep)
    report["findings"] = [{k: v for k, v in f.items() if k != "detail"} for f in rep.get("findings", [])]
    rec = {"record_kind": "kbuild_miml_gate_refusal", "stage": sid, "code": code, "message": message,
           "build_id": spec.get("build_id"), "release_id": (spec.get("release") or {}).get("release_id"),
           "written_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "detail_withheld": "finding detail (hash prefixes, fingerprint ids) is not written here",
           "counts": gate_refusal_counts(rep), "report": report}
    path = Path(evidence_dir) / f"{sid}-MIML_GATE_REPORT.json"
    write_atomic(path, json_pretty(rec))
    return path


def miml_disclosure_gate(spec: dict, tree: Path, sid: str = "S8", evidence_dir: Path | None = None, fixture: bool | None = None) -> dict:
    """V3A-05: the strict MIML manual-disclosure gate over the exact tree about to be signed. Both private detectors
    (9-word index at 40 words; 12-word residue, any match) must be pin-verified with non-zero coverage; a missing
    store, index, manifest or pin REFUSES the build (fail closed). The private store comes from MIMAMSA_MIML_STORE;
    the pin is the committed config/miml/index_pins.json. A MIMAMSA_MIML_PIN override is accepted only for a
    DEVELOPMENT-signed CP-1 fixture-mirror build (or the in-process test seam) and is recorded in the report
    (miml.pin_override_refusal; `fixture` is the stage's classification, None classifies from the spec)."""
    gate = _import_gate()
    miml.environment_unchanged(sid)   # the gate resolves its pin from the live environment
    miml.pin_override_refusal(spec, sid, fixture)
    # R2 gate-5 (C4): the identity of the gate code actually imported (module files + GATE_VERSION), computed by the build
    # side before and after the run and added to the report the build writes (S4 MIML_PRECHECK.json, S8 gate report)
    impl = miml.gate_implementation(gate, sid)
    try:
        rep = dict(gate.run_gate(tree))
    except gate.GateRefused as exc:
        rep = dict(exc.report, gate_implementation=impl)
        details = [{"code": exc.code, "message": exc.message}]
        if evidence_dir is not None:
            try:
                p = write_gate_refusal_evidence(evidence_dir, spec, sid, exc.code, exc.message, rep)
                details.append({"code": "MIML_GATE_REPORT", "message": f"{REFUSALS_DIR}/{p.name}"})
            except OSError as werr:   # the refusal stands either way; the missing evidence is recorded
                details.append({"code": "MIML_GATE_REPORT_NOT_WRITTEN", "message": type(werr).__name__})
        counts = gate_refusal_counts(rep)
        details.append({"code": "MIML_COUNTS_BY_CHECK", "message": json.dumps(counts["findings_by_check"], sort_keys=True)})
        details.append({"code": "MIML_COUNTS_BY_CLASS", "message": json.dumps(
            {"findings": counts["findings_by_class"], "pdf_failures": counts["pdf_failures_by_class"],
             "internal_error": counts["internal_error"]}, sort_keys=True)})
        details += [{"code": f["check"], "message": f"{f['path']}:{f['line']} {f['detail']}"} for f in rep.get("findings", [])[:20]]
        # R2-P4: PDF units the gate could not extract and scan (unit ids and reason codes only)
        details += [{"code": "PDF_" + f["reason"], "message": f["unit"]} for f in (rep.get("pdf") or {}).get("failures", [])[:20]]
        details += [{"code": "MIML_INDEX", "message": json.dumps({k: rep.get(k) for k in ("disclosure_index", "fingerprints")}, sort_keys=True)}]
        _refuse("BUILD_" + exc.code, "the release tree fails the MIML disclosure gate: " + exc.message, sid, details)
    after = miml.gate_implementation(gate, sid)   # refuses if the imported files changed on disk during the run
    if miml.gate_impl_issues(impl, after):
        _refuse(miml.GATE_IMPL_MISMATCH, "the gate implementation changed while the gate ran", sid, miml.gate_impl_issues(impl, after))
    rep["gate_implementation"] = impl
    return rep


def _fixture_build(ctx: BuildContext) -> bool:
    """A CP-1 fixture-mirror build only if S0 classified it so AND this stage still sees no HF cache and no plan pin
    (the same fail-closed rule as S2's reconcile)."""
    return ctx.stage_json("S0", miml.BINDING_FILE).get("corpus_source") == "FIXTURE_MIRROR" and miml.fixture_source(ctx.spec, None, ctx.hf_cache)


def _import_gate():
    """The release gate module (tools/legal_audit/miml_release_gate.py), imported once per process."""
    import sys
    tools = str(REPO / "tools" / "legal_audit")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import miml_release_gate as gate
    return gate


def _s4_gate_implementation(ctx: BuildContext, sid: str) -> dict:
    """R2 gate-5 (C4): the gate implementation the S4 pre-check recorded; S8 must run exactly the same one."""
    return ctx.stage_json("S4", miml.PRECHECK_FILE).get("gate_implementation")


def s8_sign(ctx: BuildContext, work: Path) -> None:
    inp = Inputs(ctx)
    sk, pub = load_dev_key(ctx.dev_key_path)
    if pub != inp.dev_pub():
        _refuse("BUILD_DEV_KEY_CHANGED", "development key differs from the S1 inventory", "S8")
    rel = ctx.stage_dir("S7") / "release"
    # R2 gate-5 (C4): the S8 gate must be the implementation the S4 pre-check ran (checked before the gate runs, cheap,
    # and again on the report after it)
    s4_impl = _s4_gate_implementation(ctx, "S8")
    issues = miml.gate_impl_issues(s4_impl, miml.gate_implementation(_import_gate(), "S8"))
    if issues:
        _refuse(miml.GATE_IMPL_MISMATCH, "the S8 gate implementation is not the one the S4 pre-check ran", "S8", issues)
    # V3A-05: nothing is signed (published) unless the strict MIML disclosure gate passes on this exact tree.
    gate_rep = miml_disclosure_gate(ctx.spec, rel, "S8", evidence_dir=ctx.build_root / REFUSALS_DIR, fixture=_fixture_build(ctx))
    issues = miml.gate_impl_issues(s4_impl, gate_rep.get("gate_implementation"))
    if issues:
        _refuse(miml.GATE_IMPL_MISMATCH, "the S8 gate implementation is not the one the S4 pre-check ran", "S8", issues)
    gate_bytes = json_pretty(gate_rep)
    write_bytes(work / MIML_GATE_REPORT, gate_bytes)
    # R2 gate-5 (C4): a fresh pinned reconciliation in this signing run, against the S0 binding, before signing
    binding = ctx.stage_json("S0", miml.BINDING_FILE)
    s2_report = ctx.stage_dir("S2") / miml.RECONCILE_FILE
    s2_sha = sha256_file(s2_report) if s2_report.is_file() else None
    recon = miml.signing_reconcile(ctx.spec, binding, ctx.stage_json("S2", miml.RECONCILE_RECORD), s2_sha,
                                   ctx.hf_cache or ctx.mirror, work, "S8", hf_cache=ctx.hf_cache,
                                   s1_listing_sha256=s1_reconcile_listing(ctx),
                                   s1_dependency_sha256=s1_reconcile_dependencies(ctx))
    write_bytes(work / miml.SIGNING_RECONCILE_RECORD, json_pretty(recon))
    precheck = ctx.stage_json("S4", miml.PRECHECK_FILE)
    bundle = work / "bundle"
    for p in files_under(rel):
        link_or_copy(p, bundle / p.relative_to(rel))
    sums = (bundle / SUMS).read_bytes()
    require_staged_register(ctx, "S8")   # final signing boundary: re-hashed now (not the read-time window)
    write_bytes(bundle / SIG, sk.sign(sums))
    write_bytes(work / "dev-trust" / "trust_list.json", json_pretty(dev_trust_list(pub)))
    write_bytes(work / "SIGNING.json", json_pretty({
        "signing_mode": "DEVELOPMENT", "purpose": "release", "key_id": dev_key_id(pub), "holder": "DEVELOPMENT",
        "signed_file": SUMS, "signed_file_sha256": sha256_bytes(sums),
        # R2 gate-5 (C4): the release binding of this signature: the S0 MIML binding, the gate implementation both the S4
        # pre-check and the S8 gate ran, the pre-checked tree, the S8 gate report and the fresh signing-run reconcile
        "miml_release_binding": {
            "binding_sha256": binding["binding_sha256"], "corpus_revision": binding["corpus_revision"],
            "gate_version": gate_rep.get("gate_version"),
            "gate_implementation_sha256": gate_rep["gate_implementation"]["implementation_sha256"],
            "s4_precheck_gate_implementation_sha256": s4_impl["implementation_sha256"],
            "precheck_tree_digest": precheck.get("tree_digest"), "s8_gate_report_sha256": sha256_bytes(gate_bytes),
            "s2_reconcile_report_sha256": recon["s2_report_sha256"],
            "signing_reconcile_report_sha256": recon["report_sha256"]},
        "note": "development key (WD-11): production sites refuse it (SIGNATURE_DEV_KEY_IN_PRODUCTION); no trust-list change"}))


# ===================================================================================== S9 verify

def s9_verify(ctx: BuildContext, work: Path) -> None:
    # R2 gate integration: the S8 gate must have run on the index pins S0 bound (the S8 call site is unchanged)
    drift = miml.drift_issues(ctx.stage_json("S0", miml.BINDING_FILE), ctx.stage_json("S8", MIML_GATE_REPORT))
    if drift:
        _refuse("BUILD_MIML_BINDING_DRIFT", "the S8 gate ran on index pins other than the S0 binding", "S9", drift)
    issues = miml.gate_impl_issues(_s4_gate_implementation(ctx, "S9"), ctx.stage_json("S8", MIML_GATE_REPORT).get("gate_implementation"))
    if issues:   # R2 gate-5 (C4): the signed release's S4 and S8 gate runs are one implementation
        _refuse(miml.GATE_IMPL_MISMATCH, "the S8 gate implementation is not the one the S4 pre-check ran", "S9", issues)
    inp = Inputs(ctx)
    bundle = ctx.stage_dir("S8") / "bundle"
    trust = parse_trust_list(json.loads((ctx.stage_dir("S8") / "dev-trust" / "trust_list.json").read_text(encoding="utf-8")))
    if ctx.spec["release"]["base_mode"] != "DELTA":
        write_bytes(work / "VERIFY.json", json_pretty(_verify_full(ctx, inp, bundle, trust)))
        return
    # DELTA: the signed delta itself, then base + delta reconstructed (site-side application) and compared with the
    # build's full state byte for byte, then the reconstructed full state verified exactly like a FULL release
    checks: dict[str, object] = {}
    rep = validate_bundle(bundle, trust_list=trust, mode="development", register=inp.register, current_release_sequence=0)
    if rep.errors:
        _refuse(rep.errors[0].code, "signed delta bundle fails v1 validation: " + rep.errors[0].message, "S9", _issue_list(rep.errors))
    checks["delta_v1_bundle_development_mode"] = {"ok": True, "signature_verified": rep.signature_verified, "files": rep.checked_files}
    dm = json.loads((bundle / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
    sums, _ = parse_sums((bundle / SUMS).read_text(encoding="utf-8"))
    assert_release_manifest(dm, sums, "S9")
    base_inv = inp.inv["base_release"]
    if dm["base"] != {"mode": "DELTA", "base_release_id": base_inv["release_id"], "base_manifest_sha256": base_inv["manifest_sha256"]}:
        _refuse("BUILD_DELTA_BASE_MISMATCH", "the delta manifest does not bind the verified base release", "S9")
    full_dir = ctx.stage_dir("S7") / "full"
    want = {p.relative_to(full_dir).as_posix(): sha256_file(p) for p in files_under(full_dir)
            if p.relative_to(full_dir).as_posix() not in deltamod.MANIFEST_FILES}
    tmp = ctx.build_root / ".tmp-S9-delta"
    rmtree(tmp)
    try:
        base_dir = deltamod.materialise_base(base_inv, inp.blob_path, tmp / "base")
        base_m = json.loads((base_dir / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        got = deltamod.apply(base_dir, base_m, bundle, dm, tmp / "applied")
        if got != want:
            diff = sorted(set(got.items()) ^ set(want.items()))[:20]
            _refuse("BUILD_DELTA_APPLY", "base + delta does not reproduce the full state", "S9", [{"path": p} for p, _ in diff])
        # C16 S4-01: the site rebuilds the FULL-state manifest from the delta and its base (`delta.full_manifest`); it
        # must be the build's own full-state KNOWLEDGE_RELEASE.json byte for byte, and must verify against the state
        full_bytes = (full_dir / "KNOWLEDGE_RELEASE.json").read_bytes()
        inv = deltamod.full_manifest(dm, base_m)
        if deltamod.manifest_bytes(inv) != full_bytes:
            _refuse("BUILD_DELTA_INVERSE", "the full-state manifest rebuilt from base + delta differs from the build's", "S9")
        fi = deltamod.full_state_issues(tmp / "applied", inv, got)
        if fi:
            _refuse(fi[0]["code"], "the reconstructed state fails the full-state manifest: " + fi[0]["message"], "S9", fi)
        for c in dm["components"]:   # every shipped component's full-state digest, recomputed from the applied state
            fc = next(x for x in json.loads((full_dir / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))["components"]
                      if x["kind"] == c["kind"])
            if (c["result_digest"], c["result_count"]) != (fc["result_digest"], fc["result_count"]):
                _refuse("KR_RESULT_DIGEST", f"{c['kind']}: the delta does not declare the full-state digest", "S9")
        checks["delta"] = {"base_release_id": base_inv["release_id"], "base_manifest_sha256": base_inv["manifest_sha256"],
                           "transport": {c["kind"]: c["transport"] for c in dm["components"]},
                           "unchanged_from_base": sorted(a["kind"] for a in dm["capability"]["accounting"] if a["status"] == "UNCHANGED_FROM_BASE"),
                           "shipped_files": sum(len(c["files"]) for c in dm["components"]),
                           "shipped_bytes": sum(f["bytes"] for c in dm["components"] for f in c["files"]),
                           "full_state_files": len(want), "base_plus_delta_equals_full_state": True}
        # the reconstructed full state with the full manifests, development-signed on a scratch copy: verified as FULL
        for n in ("RELEASE.json", "CHANGES.json", "KNOWLEDGE_RELEASE.json", SUMS):
            copy_file(full_dir / n, tmp / "applied" / n)
        sk, pub = load_dev_key(ctx.dev_key_path)
        require_staged_register(ctx, "S9")   # every signature, scratch verification copies included
        write_bytes(tmp / "applied" / SIG, sk.sign((tmp / "applied" / SUMS).read_bytes()))
        full = _verify_full(ctx, inp, tmp / "applied", trust, sid="S9")
    finally:
        rmtree(tmp)
    full["checks"] = {**checks, **{f"full_state.{k}": v for k, v in full["checks"].items()}}
    full.update(release_id=dm["release_id"], base=dm["base"], declared_service_level=dm["capability"]["declared_service_level"],
                note="S9 imports and verifies the full state reconstructed from base + delta, and checks that the site's rebuilt "
                     "full-state manifest (delta.full_manifest) equals the build's; the site-side application itself (B01, C16 S4-01) "
                     "is proven by app/kbuild/tests/test_s4_delta.py and the J1 journey")
    write_bytes(work / "VERIFY.json", json_pretty(full))


def _verify_full(ctx: BuildContext, inp: "Inputs", bundle: Path, trust, sid: str = "S9") -> dict:
    from mimamsa_importer import configure_site, import_release
    checks: dict[str, object] = {}
    rep = validate_bundle(bundle, trust_list=trust, mode="development", register=inp.register, current_release_sequence=0)
    errs = [i for i in rep.errors]
    if errs:
        _refuse(errs[0].code, "signed bundle fails v1 validation: " + errs[0].message, "S9", _issue_list(errs))
    checks["v1_bundle_development_mode"] = {"ok": True, "signature_verified": rep.signature_verified, "files": rep.checked_files, "records": rep.checked_records}
    prod = validate_bundle(bundle, trust_list=trust, mode="production", register=inp.register, current_release_sequence=0)
    prod_codes = sorted({i.code for i in prod.errors})
    if prod.ok:
        _refuse("BUILD_DEV_RELEASE_ACCEPTED_IN_PRODUCTION", "a development-signed release must be refused in production mode", "S9")
    checks["production_mode_refuses_dev_signature"] = prod_codes
    m = json.loads((bundle / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
    sums, _ = parse_sums((bundle / SUMS).read_text(encoding="utf-8"))
    assert_release_manifest(m, sums, "S9")
    checks["mkr1_schema_rules_inventory"] = "ok"
    # authoritative components: every file, every result digest (the assembler's definitions recomputed from the bundle)
    for c in m["components"]:
        for f in c["files"]:
            if sha256_file(bundle / f["path"]) != f["sha256"]:
                _refuse("KR_INVENTORY", "component file does not hash to the manifest", "S9")
    again = knowledge_release_manifest(ctx, inp, bundle, ctx.stage_json("S6", "ACCELERATORS.json"))
    if again["components"] != m["components"]:
        _refuse("KR_RESULT_DIGEST", "component digests recomputed from the signed bundle differ", "S9")
    checks["result_digests_recomputed"] = len(m["components"])
    # strict C16 validation of the shipped corpus-v2/, and the admission accounting recomputed from the bundle
    ex = {p.name: p.read_bytes() for p in (bundle / "corpus-v2").iterdir()} if (bundle / "corpus-v2").is_dir() else {}
    ex_err = [i for i in c16rules.exchange_issues(ex, mode="strict", register=inp.register) if i.severity == "error"] if ex else []
    if ex_err:
        _refuse(ex_err[0].code, "shipped corpus-v2 fails strict validation", "S9", _issue_list(ex_err))
    if bool(ex) != bool(inp.exchange):
        _refuse("BUILD_VERIFY_EXCHANGE", "the bundle's corpus-v2/ does not match the build's producer generations", "S9")
    pop = {}
    for name, data in ex.items():
        if name.endswith(".jsonl"):
            pop.setdefault(name.split(".", 1)[0], []).extend(parse_jsonl(data))
    docs = parse_jsonl((bundle / "data" / "documents.jsonl").read_bytes())
    shipped = {sha256_file(p) for p in (bundle / "originals").iterdir()}
    rdir = bundle / "registers" / "receipts"
    rr = receipt_resolution(pop, json.loads(ex["GENERATION.json"]), {p.name: p.read_bytes() for p in rdir.iterdir()} if rdir.is_dir() else {},
                            inp.register) if ex else {"unresolved_admissions": {}}
    acct = _accounting(ctx, inp, docs, pop, shipped, set(rr["unresolved_admissions"]), "S9",
                       parse_jsonl((bundle / "data" / "derived_text.jsonl").read_bytes()) if (bundle / "data" / "derived_text.jsonl").is_file() else [])
    if acct != (bundle / ACCOUNTING_FILE).read_bytes():
        _refuse("BUILD_ACCOUNTING", "source accounting recomputed from the bundle differs from the shipped register", "S9")
    checks["source_accounting_recomputed"] = "equal (contract 2.1 register, accounting_issues clean)"
    # v7 candidate sets (2.1 CS1-CS5) with the reference check, against the signed ADMISSION_REGISTER inventory
    decl = json.loads(acct)
    adm_inv = {f["path"] for c in m["components"] if c["kind"] == "ADMISSION_REGISTER" for f in c["files"]}
    cs_files = {p.relative_to(bundle).as_posix(): p.read_bytes() for p in files_under(bundle / "registers" / "candidate_sets")} \
        if (bundle / "registers" / "candidate_sets").is_dir() else {}
    cs_union, cs_issues = accounting.candidate_set_issues(decl, cs_files, adm_inv)
    want_union = set().union(*inp.v7_sets().values()) if inp.v7_files else set()
    if cs_issues or cs_union != want_union:
        _refuse("BUILD_ACCOUNTING", "v7 candidate sets fail the 2.1 reference check (CS1-CS5)", "S9", _issue_list(cs_issues))
    checks["v7_candidate_sets"] = {"sources": sorted(inp.v7_files), "hashes": len(cs_union), "check": "accounting.candidate_set_issues: clean"}
    # knowledge rows: loader pre-COPY checks, row counts and the full re-derivation (ROWS_REDERIVE_COMPARE)
    for t in next(c for c in m["components"] if c["kind"] == "KNOWLEDGE_ROWS")["tables"]:
        data = (bundle / t["file"]).read_bytes()
        issues = knowledge_rows.row_file_issues(t["table"], data, inp.allowlist) + knowledge_rows.rederive_compare(t["table"], data, pop, inp.allowlist)
        if issues or sum(1 for x in data.split(b"\n") if x) != t["row_count"]:
            _refuse("KR_ROWS_REDERIVE_MISMATCH", f"{t['table']} rows fail verification", "S9", _issue_list(issues))
    checks["knowledge_rows"] = "row_file_issues, ROW_COUNTS and ROWS_REDERIVE_COMPARE pass"
    # V3 Stream A (memory): the shipped corpus-v2 bytes, documents, receipts, accounting and candidate sets are checked
    # above and read by nothing below; release them before the scratch import and the two .NET children (KBuildVerify,
    # KBuildAccel), which share the job's memory limit with this process. `pop` is still needed by the rebuild.
    ex = docs = shipped = rr = acct = decl = cs_files = cs_union = None
    gc.collect()
    # a fresh scratch site imports the signed bundle; its own cheap rebuild of every accelerator must equal the shipped
    # bytes (full parity, stronger than the sampled checks; SOURCE_DIGEST_EQUALS_SITE included)
    scratch = ctx.build_root / ".tmp-S9-site"
    rmtree(scratch)
    try:
        configure_site(scratch / "site", exclusion_channel="none")
        res = import_release(bundle, scratch / "site", trust_list=trust, mode="development", register=inp.register)
        if not res.activated:
            _refuse("BUILD_VERIFY_IMPORT_REFUSED", "fresh scratch site refused the signed bundle: " + "; ".join(res.refused_reasons), "S9")
        site_c16 = res.c16 or {}
        site_verified = {k: len(v) for k, v in sorted(res.verified.items())}
        site_served = list(res.verified.get("documents", []))
        if not site_c16.get("accounting_digests", {}).get("site_sha256"):
            _refuse("BUILD_VERIFY_IMPORT_REFUSED", "the site importer did not recompute the source accounting", "S9")
        ts_site_digest = text_store_source_digest(scratch / "site")
        b04 = verify.central_b04(ctx, scratch / "site", bundle, "S9")   # S3-B: the site's B04 verifiers, run centrally
        acc = build_accelerators(ctx, scratch / "site", scratch / "rebuilt", "S9", pop, inp.allowlist)
        mismatched = []
        for p in files_under(scratch / "rebuilt" / "accelerators"):
            r = p.relative_to(scratch / "rebuilt").as_posix()
            if not (bundle / r).is_file() or sha256_file(p) != sha256_file(bundle / r):
                mismatched.append(r)
        if acc["graph"]["digest"] != next(c for c in m["components"] if c["kind"] == "GRAPH")["result_digest"]:
            mismatched.append("graph digest")
        shipped_ts = (bundle / "accelerators" / "text-store" / "MANIFEST.json").is_file()
        site_ts = {k: acc["text_store"][k] for k in ("documents", "pages", "passages", "file_sha256")}
    finally:
        rmtree(scratch)
    if mismatched:
        _refuse("BUILD_ACCEL_PARITY", "site-side rebuild differs from the shipped accelerators", "S9", [{"path": x} for x in mismatched])
    s6_ts = ctx.stage_json("S6", "ACCELERATORS.json")["text_store"]
    if site_ts["documents"] != s6_ts["documents"] or site_ts["passages"] != s6_ts["passages"]:
        _refuse("BUILD_TEXT_STORE_SITE_BUILD", "the site's text-store build does not cover the generation", "S9")
    ts_comp = next((c for c in m["components"] if c["kind"] == "TEXT_STORE"), None)
    if ts_comp is None or ts_comp["source_digest"] != ts_site_digest:
        _refuse("BUILD_TEXT_STORE_SOURCE_DIGEST", "the shipped text store's 2.1 source digest differs from the fresh site's", "S9")
    results = {"KNOWLEDGE_ROWS": "VERIFIED", "GRAPH": "VERIFIED", "LEXICAL_INDEX": "VERIFIED",
               "TEXT_STORE": "VERIFIED" if shipped_ts else "MISSING", "VECTOR_PACK": "MISSING"}
    # provision-meaning vectors are carried and hashed here; the keys and a sample are checked by the site (MISSING until then)
    outcome = components.activation_outcome(results, inp.contracts, mode="development",
                                            ships_meaning=any(c["kind"] == components.MEANING for c in m["components"]))
    if outcome["result"] == "ACTIVE_FULL" or outcome["service_level"] == "FULL":
        _refuse("BUILD_CLAIMS_FULL", "CP-1 must never reach ACTIVE_FULL", "S9")
    checks["accelerator_rebuild_parity"] = "byte-identical on a fresh site: lexical index, text store, graph rows and digest, knowledge rows"
    checks["text_store"] = {"shipped": shipped_ts, "source_digest_equals_site": True, "site_build_documents": site_ts["documents"],
                            "site_build_passages": site_ts["passages"],
                            "note": "bundle-independent 2.1 source digest (digests.text_store_source_digest, B04 section 5)"}
    checks["site_importer"] = {"c16_active": site_c16.get("active"), "accounting_digests": site_c16.get("accounting_digests"),
                               "verified": site_verified, "served_documents": len(site_served)}
    checks["b04_central"] = b04   # C16 S3-B: the site's B04 verifiers run centrally on the scratch site
    return ({
        "release_id": m["release_id"], "declared_service_level": m["capability"]["declared_service_level"],
        "expected_activation": outcome, "embedder_calls": 0, "checks": checks,
        "acceptance_level": ("REAL-SAMPLE (SG-5): real canonical documents fetched at pinned HF revisions; neither fixture "
                             "nor actual full-corpus acceptance; closes no FG gate") if inp.real else
                            "FIXTURE (SG-5): proves the wiring only; closes no FG gate on real data",
        "inputs_mode": inp.inv.get("mode"),
        "not_run_here": ["B03 .NET restricted-role row loader (CP-1 slice)",
                         "B04 sampled checks at a CALIBRATED size (contracts stay UNCALIBRATED; b04_central runs them at the full population)",
                         "B06 activation journal (CP-1 slice)"]})


STAGES = {"S0": s0_spec, "S1": s1_fetch, **{sid: _register_bound(sid, fn.__name__) for sid, fn in (
    ("S2", s2_validate), ("S3", s3_text), ("S4", s4_bundle), ("S5", s5_ref_import), ("S6", s6_accelerate),
    ("S7", s7_assemble), ("S8", s8_sign), ("S9", s9_verify))}}
FRESH = {"S0": s0_fresh, "S1": s1_fresh}
