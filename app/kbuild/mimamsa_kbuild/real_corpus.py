"""Real-corpus adapter (B02 Stage 3): the canonical HF dataset layout and the Cycle 15 v7 candidate package.

S1 (`fetch_sources`, network): fetches exactly what the pinned fetch plan names, at pinned revisions, through
`hf_fetch.PinnedRepo` (verified, content-addressed, restricted material never downloaded):
    canonical  data/manifest.csv, data/raw_manifest.csv (sha256 pinned in the plan), data/meta/<doc_id>.json, the raw
               original named by the meta (sha256 = the manifest's), data/text/<doc_id>.txt, research inputs
    v7         <namespace>/<file> at the receipt revision, each sha256 equal to the receipt held in git
S2 (`convert_canonical`, `convert_v7`, offline): converts the cached files into the v1 layout the later stages read
    v1/data/documents.jsonl, derived_text.jsonl, candidates.jsonl, v1/text/<doc_id>.txt, v1/originals/<sha>.pdf,
    v1/research/*.jsonl                     (app/b1/build/build_sample.py record logic, reused unchanged)
    v7/candidate_sets/<name>.txt            (contract 2.1 CS3 bytes: the candidate original sha256 values)
and reports the v7 anchors and relationships produced by `adapters.from_v7_record` (reference only: v7 candidates
stay candidates, are never admitted, never shipped as servable records and never served).

The fetch plan (`specs/<name>.fetch.json`, format mimamsa-kbuild-fetch-plan/1) is pinned by the spec as the
`config_sha256` of the tool `mimamsa_kbuild.fetch_plan` (the spec schema is closed; this keeps the spec the one input
without a schema change). Its content and sha256 are recorded in the S1 inventory.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import REPO, completeness_register, held_copies, page_format, pdf_completeness, text_corrections, text_layer
from .errors import BuildRefused
from .fsutil import sha256_bytes

PLAN_TOOL = "mimamsa_kbuild.fetch_plan"
# PD-SEG-01: named in the tools of a derived record whose corrected pages use the shorter passage split
CORRECTED_PAGE_PASSAGES_TOOL = "corrected-page-passages/1 (split 1000)"
PLAN_FORMAT = "mimamsa-kbuild-fetch-plan/1"
V7_SET_PREFIX = "v7/candidate_sets/"
ADDITION_PATH = re.compile(r"data/manifest_additions/[A-Za-z0-9._-]+_(?:raw_)?manifest\.csv")
SHA_HEX = re.compile(r"[0-9a-f]{64}")
# R2 G4: the inputs C4's public-inventory reconcile (S2) reads at the canonical revision, fetched read-only and verified
# in S1 like every input, recorded in INVENTORY.json, and never part of the release selection or bundle. Whole prefixes,
# so a newly admitted eligible document can never be missed. Restricted material is skipped before download as always.
RECONCILE_PREFIXES = ("data/manifest_additions/", "data/meta/", "data/text/")
RECONCILE_PATH = re.compile(r"data/(?:text/[^/]+\.txt|meta/[^/]+\.json|manifest\.csv|manifest_additions/[^/]+_manifest\.csv)")
RECONCILE_PURPOSE = ("inputs of the S2 public-inventory reconcile (tools/legal_audit/miml_public_reconcile.py): every "
                     "top-level data/text/<doc>.txt, data/meta/<doc>.json and admission manifest at the canonical revision; "
                     "never part of the release selection or bundle")
# committed inputs the canonical conversion reads (build_sample's candidate and research sources), hashed into S1
CONVERSION_LOCAL_INPUTS = [
    ("a2_outcomes_v4", "legal_knowledge/audit_work/C13-A2-OUTCOME/outputs/OUTCOMES_V4.csv"),
    ("a5_graph_edges", "legal_knowledge/audit_work/C13-A5-GRAPH/contract_v1/candidates_graph_edges.jsonl.gz"),
    ("a4_provision_versions", "legal_knowledge/audit_work/C13-A4-STATUTORY/records/PROVISION_VERSIONS_C13.jsonl"),
]


def _refuse(code, msg, stage="S1", details=None):
    raise BuildRefused(code, msg, stage, details)


# ===================================================================================== plan

def plan_pin(spec: dict, tool: str = PLAN_TOOL) -> str | None:
    for t in spec["inputs"]["tools"]:
        if t["name"] == tool:
            return t.get("config_sha256")
    return None


def load_plan(path: Path | None, spec: dict) -> tuple[dict | None, bytes | None]:
    """(plan, bytes) when the spec pins a fetch plan, else (None, None). Refuses an unpinned or mismatching plan."""
    pin = plan_pin(spec)
    if pin is None:
        if path is not None:
            _refuse("BUILD_INPUT_UNPINNED", "a fetch plan was given but the spec pins none (tool mimamsa_kbuild.fetch_plan)", "S0")
        return None, None
    if path is None or not Path(path).is_file():
        _refuse("BUILD_INPUT_MISSING", "the spec pins a fetch plan; pass --fetch-plan with that file", "S0")
    data = Path(path).read_bytes()
    if sha256_bytes(data) != pin:
        _refuse("BUILD_PIN_MISMATCH", "fetch plan does not hash to the spec pin (tool mimamsa_kbuild.fetch_plan config_sha256)", "S0")
    plan = json.loads(data)
    issues = plan_issues(plan, spec)
    if issues:
        _refuse("BUILD_FETCH_PLAN", issues[0], "S0", [{"message": m} for m in issues])
    return plan, data


def plan_issues(plan: dict, spec: dict) -> list[str]:
    out = []
    if plan.get("record_kind") != "kbuild_fetch_plan" or plan.get("format") != PLAN_FORMAT:
        return ["not a mimamsa-kbuild-fetch-plan/1 document"]
    pins = {(h["repo"], h["revision"]) for h in spec["inputs"]["hf"]}
    c = plan.get("canonical") or {}
    if (c.get("repo"), c.get("revision")) not in pins:
        out.append("the canonical repo@revision is not among the spec's pinned HF inputs")
    if c.get("layout") != "HF_CANONICAL_V1":
        out.append("canonical layout must be HF_CANONICAL_V1")
    ids = c.get("doc_ids") or []
    if ids != sorted(set(ids)) or not ids:
        out.append("doc_ids must be a non-empty sorted unique list")
    if any(v is None for v in (c.get("manifests") or {}).values()) or set(c.get("manifests") or {}) != {"data/manifest.csv", "data/raw_manifest.csv"}:
        out.append("both canonical manifests need a pinned sha256")
    adds = c.get("manifest_additions") or {}
    if not isinstance(adds, dict) or any(not (isinstance(p, str) and ADDITION_PATH.fullmatch(p) and isinstance(s, str)
                                              and SHA_HEX.fullmatch(s)) for p, s in adds.items()):
        out.append("manifest_additions maps data/manifest_additions/<name>_manifest.csv or _raw_manifest.csv to a pinned sha256")
    elif adds and sum(1 for p in adds if not p.endswith("_raw_manifest.csv")) == 0:
        out.append("manifest_additions pins raw manifests without a document manifest")
    names = set()
    for v in plan.get("v7") or []:
        if (v.get("repo"), v.get("revision")) not in pins:
            out.append(f"v7 package {v.get('name')} is not at a pinned HF input")
        if set(v.get("expected_sha256") or {}) != set(v.get("files") or []):
            out.append(f"v7 package {v.get('name')}: every file needs its receipt sha256")
        if "records.jsonl" not in (v.get("files") or []):
            out.append(f"v7 package {v.get('name')}: records.jsonl is required")
        if v.get("name") in names:
            out.append("v7 package names must be unique")
        names.add(v.get("name"))
    ri = c.get("reconcile_inputs")
    if ri is not None and (not isinstance(ri, dict) or tuple(ri.get("prefixes") or ()) != RECONCILE_PREFIXES
                           or not isinstance(ri.get("purpose"), str) or set(ri) != {"prefixes", "purpose"}):
        out.append(f"canonical.reconcile_inputs must name exactly the prefixes {list(RECONCILE_PREFIXES)} and a purpose")
    from .receipts_transport import transport_issues
    out += transport_issues(plan.get("producer_generation_transport"), spec)
    return out


def transfer_from_plan(plan: dict, spec: dict, budget_workers: int):
    from .hf_fetch import Transfer
    t = plan.get("transfer") or {}
    return Transfer(max_workers=max(1, min(int(t.get("max_workers", 1)), budget_workers)),
                    max_bytes_per_second=int(t.get("max_bytes_per_second", 8 << 20)),
                    min_free_disk_bytes=int(t.get("min_free_disk_bytes", 10 << 30)),
                    timeout_seconds=int(t.get("timeout_seconds", 120)), retries=int(t.get("retries", 4)))


# ===================================================================================== S1 fetch

def _csv_rows(data: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"))))


def canonical_rows(c: dict, read) -> tuple[dict[str, dict], dict[str, dict]]:
    """({doc_id: manifest row}, {sha256: raw manifest row}) from the base manifests plus the plan's pinned
    manifest_additions (in path order). A doc_id or raw sha256 listed twice must carry the same row; an addition may not
    restate a base doc_id. Anything else refuses (BUILD_INPUT_CONFLICT): rows are never silently overridden."""
    rows = {r["doc_id"]: r for r in _csv_rows(read("data/manifest.csv"))}
    raw_rows = {r["sha256"]: r for r in _csv_rows(read("data/raw_manifest.csv"))}
    base_ids = set(rows)
    for p in sorted(c.get("manifest_additions") or {}):
        data = read(p)
        if data is None:
            _refuse("BUILD_INPUT_MISSING", f"pinned manifest addition {p} was not fetched")
        raw = p.endswith("_raw_manifest.csv")
        for r in _csv_rows(data):
            if raw:
                k, into = r["sha256"], raw_rows
            else:
                k, into = r["doc_id"], rows
                if k in base_ids:
                    _refuse("BUILD_INPUT_CONFLICT", "a manifest addition restates a base manifest doc_id", details=[{"path": p}])
            if k in into and into[k] != r:
                _refuse("BUILD_INPUT_CONFLICT", "two pinned manifests disagree on one row", details=[{"path": p}])
            into[k] = r
    return rows, raw_rows


def plan_counts(plan: dict) -> list[dict]:
    """Dry run: what the plan would fetch, per source, without any network or write."""
    c = plan["canonical"]
    out = [{"repo": c["repo"], "revision": c["revision"], "layout": c["layout"], "documents": len(c["doc_ids"]),
            "files_max": 2 + 3 * len(c["doc_ids"]) + len(c.get("research", [])),
            "note": "per document: meta, raw original, [[page N]] text; restricted items are skipped before download"}]
    if c.get("reconcile_inputs"):
        out.append({"repo": c["repo"], "revision": c["revision"], "layout": "RECONCILE_INPUTS",
                    "prefixes": list(c["reconcile_inputs"]["prefixes"]),
                    "note": "S2 reconcile inputs (every data/text, data/meta and admission manifest at the revision, listed at "
                            "fetch); verified like every input; never selected or bundled; restricted items skipped"})
    for v in plan.get("v7") or []:
        out.append({"repo": v["repo"], "revision": v["revision"], "layout": "V7_CANDIDATE_PACKAGE", "name": v["name"],
                    "files_max": len(v["files"]), "note": "reference only (V7_REFERENCE); never served"})
    return out


def fetch_sources(plan: dict, *, cache_root: Path, register, transfer, stats=None, lister=None, opener=None,
                  authority: str = "live") -> dict:
    """Fetch everything the plan names. Returns {"hf": {(repo, rev): {path: {sha256, bytes}}}, "repos": {...},
    "restricted_skipped": n, "dropped": [...], "stats": FetchStats}."""
    from .hf_fetch import FetchStats, PinnedRepo
    stats = stats or FetchStats()
    restricted_at_start = stats.restricted_skipped
    repos: dict[tuple[str, str], PinnedRepo] = {}

    def repo(r, rev):
        key = (r, rev)
        if key not in repos:
            repos[key] = PinnedRepo(r, rev, cache_root, transfer=transfer, stats=stats, lister=lister, opener=opener,
                                    authority=authority)
        return repos[key]

    got: dict[tuple[str, str], dict[str, dict]] = {}
    c = plan["canonical"]
    cr = repo(c["repo"], c["revision"])
    files = got.setdefault((c["repo"], c["revision"]), {})
    pinned = {**c["manifests"], **(c.get("manifest_additions") or {})}
    files.update(cr.fetch(sorted(pinned), expected_sha256=pinned, register=register))
    rows, raw_rows = canonical_rows(c, lambda p: cr.read(p) if p in files else None)
    dropped = []
    wanted = []
    for did in c["doc_ids"]:
        r = rows.get(did)
        if r is None:
            dropped.append({"doc_id": did, "reason": "NOT_IN_CANONICAL_MANIFEST"})
            continue
        if register.is_restricted(sha256=r["sha256"], doc_id=did):
            stats.restricted_skipped += 1     # counted only: the register is the single source of truth
            continue
        wanted.append(did)
    metas = cr.fetch([f"data/meta/{d}.json" for d in wanted], register=register, doc_ids={f"data/meta/{d}.json": d for d in wanted})
    files.update(metas)
    raw_paths, text_paths, expect, ids = [], [], {}, {}
    for did in wanted:
        mp = f"data/meta/{did}.json"
        if mp not in metas:
            continue
        meta = json.loads(cr.read(mp))
        sha = rows[did]["sha256"]
        raw = meta.get("raw_path") or (raw_rows.get(sha) or {}).get("raw_path")
        if meta.get("sha256") != sha or not raw:
            dropped.append({"doc_id": did, "reason": "META_MANIFEST_DISAGREE_OR_NO_RAW_PATH"})
            continue
        raw_paths.append(raw)
        expect[raw] = sha
        ids[raw] = did
        tp = meta.get("text_path") or f"data/text/{did}.txt"
        text_paths.append(tp)
        ids[tp] = did
    files.update(cr.fetch(raw_paths, expected_sha256=expect, register=register, doc_ids=ids))
    files.update(cr.fetch(text_paths, register=register, doc_ids=ids))
    files.update(cr.fetch([x["path"] for x in c.get("research", [])], register=register))
    recon, recon_restricted, recon_listing, recon_deps = fetch_reconcile_inputs(cr, c, register, stats)
    for v in plan.get("v7") or []:
        vr = repo(v["repo"], v["revision"])
        paths = {f"{v['namespace']}/{f}": v["expected_sha256"][f] for f in v["files"]}
        got.setdefault((v["repo"], v["revision"]), {}).update(vr.fetch(sorted(paths), expected_sha256=paths, register=register))
    return {"hf": got, "repos": repos, "restricted_skipped": stats.restricted_skipped - restricted_at_start - recon_restricted,
            "dropped": dropped, "stats": stats, "reconcile_inputs": recon, "reconcile_restricted_skipped": recon_restricted,
            "reconcile_listing_sha256": recon_listing, "reconcile_dependencies": recon_deps}


def reconcile_listing_sha256(listing: dict) -> str:
    """Canonical digest of the reconcile prefix listings {prefix: [paths]} as listed LIVE at the pinned revision (the
    reconcile tool computes the same value from the prefix records: miml_public_reconcile.listing_sha256). Binds the
    reconciliation's dependency set, including legitimate absence, to S1's authenticated listing (integrity boundary
    closure 2)."""
    data = json.dumps(sorted([pfx, sorted(files)] for pfx, files in listing.items()), ensure_ascii=True,
                      separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def reconcile_dependency_paths(listing: dict) -> list[str]:
    """The reconciliation's complete dependency set: every RECONCILE_PATH the reconcile prefixes list, plus the base
    admission manifest (whose absence is itself a dependency). The reconcile tool derives the same set from the bound
    prefix records (miml_public_reconcile.dependency_paths)."""
    return sorted({p for files in listing.values() for p in files if RECONCILE_PATH.fullmatch(p)} | {"data/manifest.csv"})


def reconcile_dependency_sha256(entries: dict, paths: list[str]) -> str:
    """Canonical digest of the authenticated identities of the dependency set: [path, blob_id, lfs_sha256, size] per
    listed path and [path, null] for a legitimately absent one (the tool's dependency_sha256 is the same function).
    Binds what each dependency IS, not only which paths exist (review of 71f3480c: a consistent substitution of an
    already-listed identity kept the listing digest)."""
    rows = [[p, None] if p not in entries else
            [p, entries[p].get("blob_id"), entries[p].get("lfs_sha256"), entries[p].get("size")] for p in sorted(paths)]
    return hashlib.sha256(json.dumps(rows, ensure_ascii=True, separators=(",", ":")).encode("ascii")).hexdigest()


def fetch_reconcile_inputs(cr, c: dict, register, stats) -> tuple[dict[str, dict], int, str | None, dict | None]:
    """R2 G4: every reconcile input at the canonical revision (RECONCILE_PREFIXES listed at the pinned revision, kept
    to RECONCILE_PATH), fetched read-only and verified against the pinned tree like every S1 input; restricted items
    skipped before download (by doc_id and path; counted separately). Returned apart from the selection's files, so they
    never reach the conversion, the release selection or the bundle. Empty when the plan names none."""
    ri = c.get("reconcile_inputs")
    if not ri:
        return {}, 0, None, None
    listing = {pre: sorted(cr.list_prefix(pre)) for pre in ri["prefixes"]}
    paths = reconcile_dependency_paths(listing)   # incl. the base admission manifest (also a pinned plan manifest)
    # the live-authenticated identities of every dependency, restricted ones included (identity metadata only; their
    # bytes are never requested), recorded before any byte is fetched
    entries = cr.tree(paths)
    deps = {"sha256": reconcile_dependency_sha256(entries, paths), "count": len(paths)}
    ids = {p: p.rsplit("/", 1)[-1].rsplit(".", 1)[0] for p in paths if p.startswith(("data/text/", "data/meta/"))}
    before = stats.restricted_skipped
    got = cr.fetch(paths, register=register, doc_ids=ids)
    return got, stats.restricted_skipped - before, reconcile_listing_sha256(listing), deps


# ===================================================================================== S2 conversion

def _build_sample():
    p = str(REPO / "app" / "b1" / "build")
    if p not in sys.path:
        sys.path.insert(0, p)
    import build_sample   # noqa: E402  (record logic reused unchanged)
    return build_sample


def convert_canonical(plan: dict, read, local_path, *, register, v7_shas: set[str],
                      eligible_c16: frozenset | set = frozenset(), held=None,
                      established=None, overlays=None, corrections=None, c16_g06=None) -> tuple[dict[str, bytes | str], dict]:
    # eligible_c16: (doc_id, sha256) with an eligible effective admission in a pinned producer generation. Only those
    # v7-candidate copies keep their v1 publication (B01 §5.3, mimamsa_contract.c16.legacy); every other stays STAGED.
    """Canonical HF layout -> v1 layout files {v1 path: bytes, or the sha256 of bytes already in the S1 cache}, plus a report. `read(path)` returns the cached bytes
    of a canonical path (None when it was not fetched); `local_path(name)` the S1-cached path of a committed input.

    Drops (reported, never silently): restricted (by register, again), a printed access marking, non-PDF media, an
    unopenable PDF, a derivative not in [[page N]] format or with pages outside the physical pages. An opened PDF
    truncated at source (F-2, `pdf_completeness`) is converted with completeness and source_integrity
    TRUNCATED_AT_SOURCE, its derivative quoting_permitted false (V3A-03), and listed in the report
    (`completeness_flagged`, reason PDF_TRUNCATED_AT_SOURCE); one whose tail cannot be classified (UNDETERMINED,
    V3A-07) is listed in `pdf_completeness_undetermined_not_flagged` and its record is not changed. A copy whose
    sha256 is a v7 candidate is emitted NOT servable (publication STAGED, SG-1: never relabelled as a servable v1
    record); its accounting then shows it quarantined, exactly as the site's I-5 check will.

    `held` (a `held_copies.HeldRegister`, pinned by the spec; None when the spec pins none): a copy whose verified
    bytes hash to a listed (doc_id, sha256) is not converted or bundled and is listed under `held` with its reason
    (owner decision 2026-12-10). Only that exact pair is held: another sha256 of the doc_id converts normally.

    `established` (a `completeness_register.CompletenessRegister`, pinned by the spec; None when the spec pins none,
    which leaves every record and the report exactly as without it): a converted copy is set completeness COMPLETE
    only when its (doc_id, sha256) is listed, the listed bytes and page count equal this build's own, and this build's
    own F-2 class is COMPLETE_TAIL (method CQ-1); it is listed under `completeness_established`. A listed doc_id that
    fails any of these keeps its record unchanged and is listed under `completeness_register_not_applied`.

    `overlays` (a `metadata_overlays.OverlayRegister`, pinned by the spec; None when the spec pins none, which leaves
    every record and the report exactly as without it): a row is applied to the metadata record before the document
    record is made, only for its exact source copy and only while the field still holds the row's original value; each
    row is listed under `metadata_overlays_applied` or `metadata_overlays_not_applied` with the reason.

    `corrections` (a `text_corrections.CorrectionRegister`, pinned by the spec; None when the spec pins none, which leaves
    every record and the report exactly as without it): approved TC-1 page corrections replace the extracted page text of
    the exact copy (verified sha256, and page text hashing to the pinned original) BEFORE the derived record is built;
    each is listed under `text_corrections_applied` or `text_corrections_not_applied` with the reason."""
    bs = _build_sample()
    from mimamsa_importer.importer import _split_pages
    c = plan["canonical"]
    rev = c["revision"]
    rows, raw_rows = canonical_rows(c, read)
    out: dict[str, bytes] = {}
    docs, derived, sample, dropped, staged_v7, flagged, trailing, undetermined = [], [], [], [], [], [], [], []
    held_out, held_keys = [], set()
    est_out, est_keys, est_refused, est_text_layer = [], set(), [], []
    derived_by_doc = {}
    tc_all_applied, tc_all_refused, tc_c16_rebound = [], [], []
    ovl_applied, ovl_refused = [], []
    for did in c["doc_ids"]:
        r = rows.get(did)
        mb = read(f"data/meta/{did}.json") if r else None
        if r is None or mb is None:
            continue   # not in the manifest or restricted: accounted in S1 (counts only)
        meta = json.loads(mb)
        raw = meta.get("raw_path") or (raw_rows.get(r["sha256"]) or {}).get("raw_path")
        why = None
        if meta.get("sha256") != r["sha256"] or not raw:
            why = "META_MANIFEST_DISAGREE_OR_NO_RAW_PATH"
        elif register.is_restricted(sha256=r["sha256"], doc_id=did, path=raw):
            why = None   # never named: counted in the restricted total only
            continue
        elif meta.get("access_marking"):
            why = "PRINTED_ACCESS_MARKING"
        elif meta.get("mime_type") != "application/pdf":
            why = "MIME_NOT_IN_SCOPE"
        data = read(raw) if not why else None
        if not why and (data is None or sha256_bytes(data) != r["sha256"]):
            why = "ORIGINAL_NOT_FETCHED_OR_HASH"
        if not why and held is not None:
            e = held.match(did, r["sha256"])   # exact (doc_id, sha256) of the verified bytes; nothing else is held
            if e is not None:
                held_out.append(held_copies.record(e))
                held_keys.add((did, r["sha256"]))
                data = None
                continue
        text = None
        if not why:
            tpath = meta.get("text_path") or f"data/text/{did}.txt"
            text = read(tpath)
            phys = bs.pdf_pages(data)
            try:
                pages_txt = _split_pages(text.decode("utf-8")) if text is not None else None
            except UnicodeDecodeError:
                pages_txt = None
            if phys is None:
                why = "PDF_UNOPENABLE"
            elif not pages_txt or max(pages_txt) > phys or min(pages_txt) < 1:
                why = "TEXT_NOT_PAGE_FORMAT_OR_PAGES_OUTSIDE_PDF"
        if why:
            dropped.append({"doc_id": did, "reason": why})
            continue
        h = r["sha256"]
        ovl_a = []
        if overlays is not None:
            # only now, after the verified bytes and the held-copies check: a row for a copy that is dropped or held
            # stays not_reached instead of being reported as applied (Codex review, PR 146)
            meta, ovl_a, n = overlays.apply(meta, did, h)
            ovl_applied += ovl_a
            ovl_refused += n
        tc_applied, tc_c16_exp = [], None
        if corrections is not None:
            # TC-1: approved corrections of this exact copy's page text, before anything is derived from it
            new_pages, a, n = corrections.apply(did, h, pages_txt, phys)
            g06 = (c16_g06 or {}).get((did, h))
            if (a and corrections.experiment and (did, h) in eligible_c16 and g06 is not None
                    and hashlib.sha256(text).hexdigest() == g06 and all(x["state"] == text_corrections.EXPERIMENT for x in a)):
                # PD-EXP-01: an isolated -exp- development build applies EXPERIMENT corrections to a C16-governed copy
                # that serves exactly its G06-verified derivative; the record is marked EXPERIMENT_UNVERIFIED (below)
                tc_c16_exp = g06
            elif a and ((did, h) in eligible_c16 or h in v7_shas):
                # a C16-governed copy is served only with its G06-verified derivative: a corrected text needs a new
                # admission, so it is not corrected here (reported, never silently)
                n = n + [{**x, "reason": "C16_GOVERNED_NEEDS_NEW_ADMISSION"} for x in a]; a = []
            if a:
                new_text = page_format.render(new_pages).encode("utf-8")
                if _split_pages(new_text.decode("utf-8")) != new_pages:   # fail closed: the render must round-trip
                    n = n + [{**x, "reason": "RENDER_ROUNDTRIP"} for x in a]; a = []
                else:
                    pages_txt, text = new_pages, new_text
            tc_applied = a
            tc_all_applied.extend(a); tc_all_refused.extend(n)
        doc = bs.document_record(meta, data, phys, raw, rev)
        if any(x["field"] == "doc_type" for x in ovl_a):
            # the shared document_record allowlist omits doc_type; keep the classification's origin on the record that
            # carries an overlaid doc_type (records without one are unchanged byte for byte)
            doc["field_origin"]["doc_type"] = meta["field_provenance"]["doc_type"]
        tail = pdf_completeness.classify(data)
        if tail["class"] == pdf_completeness.TRUNCATED:
            pdf_completeness.mark_truncated(doc, tail)
            flagged.append({"doc_id": did, "sha256": h, "pages_opened": phys, **pdf_completeness.flag_record(tail)})
        elif tail["class"] == pdf_completeness.TRAILING_DATA:   # reported only: the record is not changed
            trailing.append({"doc_id": did, "sha256": h, "bytes": tail["bytes"], "last_eof_offset": tail["last_eof_offset"],
                             "bytes_after_last_eof": tail["bytes_after_last_eof"]})
        elif tail["class"] == pdf_completeness.UNDETERMINED:    # V3A-07: reported only; never treated as complete
            undetermined.append({"doc_id": did, "sha256": h, "bytes": tail["bytes"], "follows": tail["follows"],
                                 "last_eof_offset": tail["last_eof_offset"], "revision_ends": tail["revision_ends"]})
        if established is not None:
            # CQ-1: COMPLETE only for an exact listed copy that this build's own F-2 pass classifies COMPLETE_TAIL
            e, why_not = established.decide(did, h, len(data), phys, tail["class"])
            if e is not None and why_not is None:
                # R11: COMPLETE (and so quotation) only when every page's text is native, judged from the original's
                # own render modes, not from the text_method label; an OCR layer or unclear provenance stays discovery only
                tl = text_layer.inspect(data)
                if tl["class"] != text_layer.NATIVE_TEXT:
                    why_not = f"TEXT_LAYER_{tl['class']}"
                    est_text_layer.append({"doc_id": did, "sha256": h, **tl})
            if e is not None and why_not is None:
                doc["source_copy"]["completeness"] = "COMPLETE"
                est_out.append(completeness_register.record(e))
                est_keys.add((did, h))
            elif e is not None:
                est_refused.append({"doc_id": did, "sha256": h, "reason": why_not})
        if h in v7_shas and (did, h) not in eligible_c16:
            doc["status_axes"]["publication"] = {"value": "STAGED", "basis": "SG-1 (I-5): the copy is a Cycle 15 v7 candidate "
                                                 "original; it is not independently established and is never served on the v1 path"}
            staged_v7.append(did)
        text_path = f"text/{did}.txt"
        corrected = frozenset(x["page"] for x in tc_applied)   # PD-SEG-01: shorter passages on corrected pages only
        d = bs.derived_record(meta, h, text, pages_txt, phys, text_path, corrected_pages=corrected)
        scale = 1
        while len(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()) > 950_000 and scale < 8:
            scale *= 2
            d = bs.derived_record(meta, h, text, pages_txt, phys, text_path, scale, corrected_pages=corrected)
        if tail["class"] == pdf_completeness.TRUNCATED:
            # V3A-03: text of a copy truncated at source is never offered as a quotation (discovery only)
            d["quoting_permitted"] = False
        if tc_applied:
            text_corrections.mark_pages(d, tc_applied, corrections.sha256)
            d["pipeline"]["tools"]["corrected_page_passages"] = CORRECTED_PAGE_PASSAGES_TOOL
        if tc_applied and tc_c16_exp is not None:
            text_corrections.mark_c16_experiment(d, tc_c16_exp)
            tc_c16_rebound.append({"doc_id": did, "sha256": h, "g06_derivative_sha256": tc_c16_exp,
                                   "served_text_sha256": d["text_sha256"], "pages": sorted({x["page"] for x in tc_applied})})
        docs.append(doc)
        derived.append(d)
        # already in the S1 cache: referenced by sha256 (not held in memory for the whole selection)
        # TC-1: corrected text is not in the S1 cache, so its bytes are written; otherwise referenced by sha256
        out[f"v1/{text_path}"] = text if tc_applied else d["text_sha256"]
        out[f"v1/originals/{h}.pdf"] = h
        s = {"doc_id": did, "sha256": h, "bytes": len(data), "pages": phys, "doc_type": doc["doc_type"]}
        data = None
        sample.append(s)
        derived_by_doc[did] = dict(d, _pages=pages_txt, _blob=bs.git_blob_sha(text))
    # candidates and research (build_sample logic; committed inputs read from the S1 cache, not the working tree)
    bs.A2_CSV, bs.A5_GZ, bs.A4_JSONL = local_path("a2_outcomes_v4"), local_path("a5_graph_edges"), local_path("a4_provision_versions")
    cands = bs.a2_candidates(sample, derived_by_doc, None) + bs.a5_candidates(sample)
    cands = [x for x in cands if not register.deep_match(x)]
    a4 = [json.loads(x) for x in Path(bs.A4_JSONL).read_text(encoding="utf-8").splitlines() if x.strip()]
    a4 = [x for x in a4 if not register.deep_match(x)]
    out["v1/research/a4_provision_versions.jsonl"] = "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in a4).encode()
    for res in c.get("research", []):
        if res["as"] == "abbreviations":
            out["v1/research/abbreviations_v1.0.jsonl"] = _abbreviations(bs, read(res["path"]), register)
    j = lambda recs: "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in recs).encode()  # noqa: E731
    out["v1/data/documents.jsonl"] = j(sorted(docs, key=lambda x: x["doc_id"]))
    out["v1/data/derived_text.jsonl"] = j(sorted(derived, key=lambda x: x["doc_id"]))
    out["v1/data/candidates.jsonl"] = j(cands)
    rep = {"selected": len(c["doc_ids"]), "converted": len(docs), "dropped": sorted(dropped, key=lambda x: x["doc_id"]),
           "dropped_by_reason": dict(sorted(Counter(x["reason"] for x in dropped).items())),
           "v7_overlap_staged_not_servable": sorted(staged_v7),
           "completeness_rule": pdf_completeness.RULE,
           "completeness_flagged": sorted(flagged, key=lambda x: x["doc_id"]),
           "completeness_flagged_by_reason": dict(sorted(Counter(x["reason"] for x in flagged).items())),
           "pdf_trailing_data_not_flagged": sorted(trailing, key=lambda x: x["doc_id"]),
           "pdf_completeness_undetermined_not_flagged": sorted(undetermined, key=lambda x: x["doc_id"]),
           **({"held": sorted(held_out, key=lambda x: x["doc_id"]),
               "held_by_reason": dict(sorted(Counter(x["reason"] for x in held_out).items())),
               "held_register": held.summary(held_keys)} if held is not None else {}),
           **({"completeness_established": sorted(est_out, key=lambda x: x["doc_id"]),
               "completeness_register_not_applied": sorted(est_refused, key=lambda x: x["doc_id"]),
               "completeness_register_text_layer": sorted(est_text_layer, key=lambda x: x["doc_id"]),
               "completeness_register": established.summary(est_keys, est_refused)} if established is not None else {}),
           **({"metadata_overlays_applied": sorted(ovl_applied, key=lambda x: (x["doc_id"], x["field"])),
               "metadata_overlays_not_applied": sorted(ovl_refused, key=lambda x: (x["doc_id"], x["field"])),
               "metadata_overlays": overlays.summary(ovl_applied, ovl_refused)} if overlays is not None else {}),
           **({"text_corrections_applied": sorted(tc_all_applied, key=lambda x: (x["doc_id"], x["page"])),
               "text_corrections_not_applied": sorted(tc_all_refused, key=lambda x: (x["doc_id"], x["page"])),
               "text_corrections": corrections.summary(tc_all_applied, tc_all_refused),
               **({"c16_experiment_rebound": sorted(tc_c16_rebound, key=lambda x: (x["doc_id"], x["sha256"]))}
                  if tc_c16_rebound else {})} if corrections is not None else {}),
           "candidates": {"total": len(cands), "a2_outcomes": sum(x["candidate_type"] == "outcome" for x in cands),
                          "a5_graph_edges": sum(x["candidate_type"] == "graph_edge" for x in cands)},
           "research": {"a4_provision_versions": len(a4)},
           "by_type": dict(sorted(Counter(s["doc_type"] for s in sample).items())),
           "pages": sum(s["pages"] for s in sample), "original_bytes": sum(s["bytes"] for s in sample),
           "logic": "app/b1/build/build_sample.py document_record / derived_record / a2_candidates / a5_candidates (unchanged); "
                    "F-2 truncation: app/kbuild/mimamsa_kbuild/pdf_completeness.py"}
    return out, rep


def _abbreviations(bs, raw: bytes | None, register) -> bytes:
    if raw is None:
        return b""
    lex = json.loads(raw)["abbreviations"]
    abbr = []
    for code, v in sorted(lex.items()):
        if code.isupper() and code.isalpha() and 2 <= len(code) <= 6 and v.get("preferred"):
            abbr.append({"code": code, "preferred": v["preferred"][:2], "origin": "Army abbreviations lexicon v1.0 (HF reference "
                         "data; structurally checked, not certified; " + str(v.get("preferred_basis")) + ")"})
    have = {x["code"] for x in abbr}
    abbr += [{"code": k, "preferred": v, "origin": "P2 legal-procedure supplement (not lexicon data)"}
             for k, v in sorted(bs.SUPPLEMENT.items()) if k not in have]
    abbr = [x for x in abbr if not register.deep_match(x)]
    return "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in abbr).encode()


def v7_records(read, pkg: dict) -> list[dict]:
    data = read(f"{pkg['namespace']}/records.jsonl")
    return [json.loads(x) for x in data.decode("utf-8").split("\n") if x.strip()]


def v7_pages(read, pkg: dict) -> dict[str, dict[int, str]]:
    """pages.jsonl.gz rows [doc_id, physical page, text] -> {doc_id: {page: text}} (empty when not in the plan)."""
    p = f"{pkg['namespace']}/pages.jsonl.gz"
    if "pages.jsonl.gz" not in pkg["files"]:
        return {}
    out: dict[str, dict[int, str]] = {}
    with gzip.open(io.BytesIO(read(p)), "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                did, page, text = json.loads(line)
                out.setdefault(did, {})[int(page)] = text
    return out


def convert_v7(read, pkg: dict, *, register) -> tuple[dict[str, bytes], dict]:
    """v7 package -> {v7/candidate_sets/<name>.txt: canonical 2.1 bytes} plus a reference report. Every v7 candidate
    original is in the set, application_eligible must be false on every record (refused otherwise), and the
    from_v7_record anchors and relationships are produced and counted, never shipped (they would only enter a
    future producer exchange through admission)."""
    from mimamsa_contract.c16 import accounting, adapters
    recs = v7_records(read, pkg)
    if any(r.get("application_eligible") is not False for r in recs):
        _refuse("BUILD_INPUT_V7", "a v7 record claims application eligibility; v7 candidates stay candidates", "S2")
    if not all(isinstance(r.get("original_sha256"), str) and len(r["original_sha256"]) == 64
               and all(ch in "0123456789abcdef" for ch in r["original_sha256"]) for r in recs):
        _refuse("BUILD_INPUT_V7", "a v7 original_sha256 is not lower-case 64-hex", "S2")
    # a restricted copy is never named in a release (its hash would be restricted content); it is never served anyway
    restricted = {r["original_sha256"] for r in recs if register.is_restricted(sha256=r["original_sha256"], doc_id=r["doc_id"])}
    shas = sorted({r["original_sha256"] for r in recs} - restricted)
    restricted = len(restricted)
    anchors = rels = 0
    a_ids = set()
    for r in recs:
        a, rl = adapters.from_v7_record(r, corpus_generation_id=f"CG-V7-REFERENCE-{pkg['name']}")
        anchors += len(a)
        rels += len(rl)
        a_ids |= {x["anchor_id"] for x in a}
    data = accounting.candidate_set_bytes(shas)
    rep = {"name": pkg["name"], "source": f"v7:{pkg['name']}", "records": len(recs), "candidate_originals": len(shas),
           "candidate_set_sha256": sha256_bytes(data), "restricted_omitted_from_set": restricted,
           "from_v7_record": {"anchors": anchors, "unique_anchor_ids": len(a_ids), "relationships": rels,
                              "use": "reference only: not shipped, not admitted, not served"},
           "application_eligible_true": 0}
    return {f"{V7_SET_PREFIX}{pkg['name']}.txt": data}, rep
