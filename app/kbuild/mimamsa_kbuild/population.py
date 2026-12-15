"""S4-03 step 1: dry-run population counts for the first full candidate release (owner decision OD-S4-02, 2026-12-05).

    python -m mimamsa_kbuild real-corpus --dry-run --hf-cache <dir> [--revision <40-hex>] --out-json <f> --out-md <f>

What it does, read-only:
- resolves the canonical dataset's current head to ONE commit id (or uses --revision), records it, and from then on
  reads only at that commit through `hf_fetch.PinnedRepo` (verified, content-addressed, restricted never downloaded);
- lists the pinned tree (sizes come from the listing) and downloads **metadata files only**: the two manifests, the
  manifest additions, `data/meta/*.json`, the OCR-overlay metadata and the pinned v7 `records.jsonl`. Any other path
  is refused before a request (`DRY_RUN_NOT_METADATA`): no original, no text, no write to HF;
- classifies every canonical document under the existing v1-path rules (`real_corpus.convert_canonical` and SG-1/I-5)
  plus the Stage 4 population rule (S4-03: an item that would need OCR is carried, not served; OD-S4-03: no
  reprocessing), and reports aggregates.

It does not fix or pin the revision: the owner does that after reviewing the counts. Checks that need the original
or the text bytes (PDF opens; text in `[[page N]]` format with pages inside the PDF) run in S2 of the real build;
the report says so and gives the real-sample evidence for them.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path

from . import REPO
from .errors import BuildRefused
from .hf_fetch import HEX40, PinnedRepo, require_pinned

CANONICAL_REPO = "hariomahlawat/mimamsa-corpus"
DEFAULT_PLAN = REPO / "app" / "kbuild" / "specs" / "real-sample-290.fetch.json"     # v7 package pins (receipt sha256)
SAMPLE_290 = REPO / "app" / "b1" / "sample" / "SAMPLE_MANIFEST.json"
SAMPLE_350_EXTRA = REPO / "app" / "kbuild" / "specs" / "real-sample-350.extra-doc-ids.txt"
S3A_DIR = REPO / "app" / "b1" / "evidence" / "c16_s3a"
# never named in outputs: restricted items, and items with a printed access marking (eligibility not decided)
UNNAMED = ("EXCLUDED_RESTRICTED", "HELD_PRINTED_ACCESS_MARKING")
LABEL = "DRY RUN, for owner review before revision pinning. Not a build, not acceptance, not a pinned revision."
# metadata only: anything else is refused before a request
METADATA_ONLY = re.compile(r"^(data/manifest\.csv|data/raw_manifest\.csv|data/manifest_additions/[^/]+\.(csv|jsonl)"
                           r"|data/meta/[^/]+\.json|data/meta_ocr/.+\.json|data/meta_overlays/[^/]+\.jsonl"
                           r"|legal_knowledge/candidates/cycle15/v7/records\.jsonl)$")
YEAR_BANDS = ((0, 1949, "before 1950"), (1950, 1989, "1950-1989"), (1990, 1999, "1990-1999"), (2000, 2009, "2000-2009"),
              (2010, 2019, "2010-2019"), (2020, 2029, "2020-2029"))
REASONS = {   # order = precedence; the first that applies decides
    "EXCLUDED_RESTRICTED": "restricted-material register (counted only; never downloaded or named)",
    "UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER": "listed only in data/manifest_additions/; the pinned adapter (real_corpus) reads data/manifest.csv only",
    "NOT_ELIGIBLE_META_MANIFEST_DISAGREE": "metadata missing, or its sha256/raw path disagrees with the manifests (convert_canonical)",
    "HELD_PRINTED_ACCESS_MARKING": "printed access marking: STAGED, eligibility not decided (build_sample.document_record)",
    "NOT_ELIGIBLE_MIME": "not application/pdf (convert_canonical MIME_NOT_IN_SCOPE)",
    "HELD_V7_CANDIDATE_SG1": "the copy's sha256 is a Cycle 15 v7 candidate original: STAGED, never relabelled (SG-1, I-5)",
    "UNRESOLVED_ORIGINAL_ABSENT": "the raw original is absent from the pinned tree or its size differs from raw_manifest",
    "NO_USABLE_TEXT": "no text derivative in the pinned tree",
    "NEEDS_OCR_NOT_SERVED": "metadata says the text needs OCR (needs_ocr, no text method or no page with text): carried, not served (S4-03, OD-S4-03)",
    "UNRESOLVED_PAGE_COUNT": "no physical page count in the metadata",
}


def _refuse(code, msg):
    raise BuildRefused(code, msg, "DRY_RUN")


def _csv(b: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))


def resolve_head(repo: str = CANONICAL_REPO, branch: str = "main", refs=None) -> str:
    """The commit id the branch points at now (read-only refs listing). `refs` (tests) returns {branch: sha}."""
    if refs is None:
        from .hf_fetch import _install_hub_client
        _install_hub_client(60)
        from huggingface_hub import HfApi
        r = HfApi().list_repo_refs(repo, repo_type="dataset")
        refs = {b.name: b.target_commit for b in r.branches}
    sha = refs.get(branch)
    if not isinstance(sha, str) or not HEX40.fullmatch(sha):
        _refuse("DRY_RUN_HEAD", f"could not resolve {branch} to a commit id")
    return sha


def fetch_metadata(repo: PinnedRepo, paths: list[str], register) -> dict[str, dict]:
    bad = [p for p in paths if not METADATA_ONLY.fullmatch(p)]
    if bad:
        _refuse("DRY_RUN_NOT_METADATA", f"{len(bad)} requested path(s) are not metadata; a dry run downloads metadata only")
    out = {}
    for i in range(0, len(paths), 500):
        out.update(repo.fetch(paths[i:i + 500], register=register))
    return out


def _year_band(date) -> str:
    m = re.match(r"^(\d{4})", str(date or ""))
    if not m:
        return "unknown"
    y = int(m.group(1))
    return next((name for lo, hi, name in YEAR_BANDS if lo <= y <= hi), "unknown")


def _doc_type(meta) -> str:
    t = meta.get("doc_type")
    return {"schedule": "act", "reference": "other", "executive_order": "order"}.get(t, t) or "unknown"   # build_sample mapping


def _dist(rows: list[dict], key) -> dict:
    return dict(sorted(Counter(key(r) for r in rows).items()))


def _totals(rows: list[dict]) -> dict:
    return {"documents": len(rows), "pages": sum(r["pages"] or 0 for r in rows), "original_bytes": sum(r["original_bytes"] for r in rows),
            "text_bytes": sum(r["text_bytes"] for r in rows), "meta_bytes": sum(r["meta_bytes"] for r in rows)}


def classify(canon: PinnedRepo, *, register, v7_shas: set[str], read_additions: bool = False) -> tuple[list[dict], dict]:
    """One row per canonical document (base manifest + additions), with its decision and aggregates-only facts.
    read_additions: the adapter reads pinned manifest additions (real_corpus.canonical_rows, fetch plan
    canonical.manifest_additions), so additions-only documents are classified by the same rules; off by default so a
    population computed before the extension reproduces unchanged."""
    base = _csv(canon.read("data/manifest.csv"))
    raw_rows = {r["sha256"]: r for r in _csv(canon.read("data/raw_manifest.csv"))}
    adds, add_raw = [], {}
    for p in canon.list_prefix("data/manifest_additions"):
        if p.endswith("_raw_manifest.csv"):
            add_raw.update({r["sha256"]: r for r in _csv(canon.read(p))})
        elif p.endswith("_manifest.csv"):
            adds += _csv(canon.read(p))
    tree = canon._tree
    base_ids = {r["doc_id"] for r in base}
    ocr_overlay_ids = set()
    for p in canon.list_prefix("data/manifest_additions"):
        if p.endswith("_ocr_overlays.csv"):
            ocr_overlay_ids |= {r["doc_id"] for r in _csv(canon.read(p))}
    # one row per doc_id: additions files may restate rows (a later batch's file is a superset of an earlier one);
    # a restatement that disagrees is refused, exactly as the adapter (real_corpus.canonical_rows) refuses it
    uniq: dict[str, dict] = {}
    for a in adds:
        if a["doc_id"] in base_ids:
            continue
        if a["doc_id"] in uniq and uniq[a["doc_id"]] != a:
            _refuse("DRY_RUN_ADDITION_CONFLICT", "two manifest additions disagree on one doc_id")
        uniq.setdefault(a["doc_id"], a)
    rows = []
    for r in base + list(uniq.values()):
        did, sha = r["doc_id"], r["sha256"]
        mp = f"data/meta/{did}.json"
        meta = None
        if mp in canon._index:
            meta = json.loads(canon.read(mp))
        raw = (meta or {}).get("raw_path") or (raw_rows.get(sha) or add_raw.get(sha) or {}).get("raw_path")
        row = {"doc_id": did, "sha256": sha, "in_base_manifest": did in base_ids, "decision": None,
               "source": (meta or {}).get("source") or "unknown", "doc_type": _doc_type(meta or {}),
               "year_band": _year_band((meta or {}).get("issue_date")), "court": (meta or {}).get("court") or "not a court document",
               "pages": (meta or {}).get("page_count"), "original_bytes": (tree.get(raw) or {}).get("size", 0) if raw else 0,
               "text_bytes": (tree.get((meta or {}).get("text_path") or f"data/text/{did}.txt") or {}).get("size", 0),
               "meta_bytes": (tree.get(mp) or {}).get("size", 0), "text_quality": (meta or {}).get("text_quality"),
               "pages_without_text": len((meta or {}).get("pages_without_text") or []), "ocr_overlay_in_additions": did in ocr_overlay_ids}
        tpath = (meta or {}).get("text_path") or f"data/text/{did}.txt"
        pc = (meta or {}).get("page_count")
        if register.is_restricted(sha256=sha, doc_id=did, path=raw):
            row["decision"] = "EXCLUDED_RESTRICTED"
        elif did not in base_ids and not read_additions:
            row["decision"] = "UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER"
        elif meta is None or meta.get("sha256") != sha or not raw:
            row["decision"] = "NOT_ELIGIBLE_META_MANIFEST_DISAGREE"
        elif meta.get("access_marking"):
            row["decision"] = "HELD_PRINTED_ACCESS_MARKING"
        elif meta.get("mime_type") != "application/pdf":
            row["decision"] = "NOT_ELIGIBLE_MIME"
        elif sha in v7_shas:
            row["decision"] = "HELD_V7_CANDIDATE_SG1"
        elif raw not in tree or (raw_rows.get(sha) and int(raw_rows[sha]["bytes"]) != tree[raw]["size"]):
            row["decision"] = "UNRESOLVED_ORIGINAL_ABSENT"
        elif tpath not in tree:
            row["decision"] = "NO_USABLE_TEXT"
        elif meta.get("needs_ocr") is True or not meta.get("text_method") or (pc and row["pages_without_text"] >= pc):
            row["decision"] = "NEEDS_OCR_NOT_SERVED"
        elif not isinstance(pc, int) or pc < 1:
            row["decision"] = "UNRESOLVED_PAGE_COUNT"
        else:
            row["decision"] = "ELIGIBLE"
        if row["decision"] == "EXCLUDED_RESTRICTED":   # nothing about a restricted item is kept beyond the count
            row = {"decision": "EXCLUDED_RESTRICTED", "pages": 0, "original_bytes": 0, "text_bytes": 0, "meta_bytes": 0}
        rows.append(row)
    facts = {"base_manifest_rows": len(base), "addition_rows": len(adds), "addition_rows_not_in_base": len([a for a in adds if a["doc_id"] not in base_ids]),
             **({"addition_documents_not_in_base": len(uniq)} if len(uniq) != len([a for a in adds if a["doc_id"] not in base_ids]) else {}),
             "meta_files_listed": len(canon.list_prefix("data/meta")), "text_files_listed": len(canon.list_prefix("data/text")),
             "raw_files_listed": len(canon.list_prefix("data/raw"))}
    return rows, facts


def v7_shas_at(cache_root: Path, plan_path: Path, *, register, transfer, lister=None, opener=None, stats=None) -> tuple[set[str], dict]:
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    out, info = set(), []
    for v in plan.get("v7") or []:
        r = PinnedRepo(v["repo"], v["revision"], cache_root, transfer=transfer, lister=lister, opener=opener, stats=stats)
        p = f"{v['namespace']}/records.jsonl"
        fetch_metadata_with_pin(r, p, v["expected_sha256"]["records.jsonl"], register)
        recs = [json.loads(x) for x in r.read(p).decode("utf-8").splitlines() if x.strip()]
        shas = {x["original_sha256"] for x in recs if isinstance(x.get("original_sha256"), str)}
        out |= shas
        info.append({"name": v["name"], "repo": v["repo"], "revision": v["revision"], "records": len(recs), "candidate_originals": len(shas),
                     "application_eligible_true": sum(x.get("application_eligible") is not False for x in recs)})
    return out, {"packages": info}


def fetch_metadata_with_pin(repo: PinnedRepo, path: str, sha: str, register) -> None:
    if not METADATA_ONLY.fullmatch(path):
        _refuse("DRY_RUN_NOT_METADATA", "a dry run downloads metadata only")
    repo.fetch([path], expected_sha256={path: sha}, register=register)


def _samples() -> dict:
    s290 = json.loads(SAMPLE_290.read_text(encoding="utf-8"))
    ids290 = {d["doc_id"]: d["sha256"] for d in s290["documents"]}
    extra = {x.strip() for x in SAMPLE_350_EXTRA.read_text(encoding="utf-8").splitlines() if x.strip()}
    return {"290": {"revision": s290.get("hf_revision"), "docs": ids290}, "350_extra": extra}


def estimates(eligible: dict, s3a_dir: Path = S3A_DIR) -> dict:
    """Linear extrapolation of the S3-A measured rates (REAL_SAMPLE_RUNS.json, SCALE_SYNTHETIC_10000.json). An estimate,
    not a measurement; S3-A §3 notes host load differed between runs."""
    real = json.loads((s3a_dir / "REAL_SAMPLE_RUNS.json").read_text(encoding="utf-8"))
    syn = json.loads((s3a_dir / "SCALE_SYNTHETIC_10000.json").read_text(encoding="utf-8"))
    n290 = real["conversion"]["canonical"]["converted"]
    fetch_rate = real["fetch"]["downloaded_bytes"] / real["fetch"]["seconds"]                     # bytes/s, 2 workers, cap 2 of 12 CPUs
    first_s_per_doc = (real["build_seconds"] - real["fetch"]["seconds"]) / n290                   # first build, cold, busy host
    repro = real["reproducibility"]["second_clean_build"]
    repro_s_per_doc = (repro["build_seconds"] - repro["stage_seconds"]["S1"]) / n290              # warm cache
    tree_ratio_290 = real["resources_observed"]["build_root_bytes"] / real["conversion"]["canonical"]["original_bytes"]
    tree_ratio_350 = real["delta_real_350"]["build_root_bytes"] / real["delta_real_350"]["original_bytes"]
    tree_ratio_syn = syn["build"]["build_tree_bytes"] / syn["mirror"]["originals_bytes"]
    n = eligible["documents"]
    fetch_bytes = eligible["original_bytes"] + eligible["text_bytes"] + eligible["meta_bytes"]
    fetch_s = fetch_bytes / fetch_rate
    lo, hi = repro_s_per_doc * n, first_s_per_doc * n
    ratios = sorted((tree_ratio_290, tree_ratio_350, tree_ratio_syn))
    tree_lo, tree_hi = eligible["original_bytes"] * ratios[0], eligible["original_bytes"] * ratios[-1]
    return {
        "basis": {"real_290_fetch_bytes_per_second": round(fetch_rate), "real_290_first_build_seconds_per_document_excluding_fetch": round(first_s_per_doc, 3),
                  "real_290_repro_build_seconds_per_document_excluding_fetch": round(repro_s_per_doc, 3),
                  "build_tree_to_originals_ratio": {"real_290": round(tree_ratio_290, 2), "real_350_delta": round(tree_ratio_350, 2),
                                                    "synthetic_10000": round(tree_ratio_syn, 2)},
                  "synthetic_10000_seconds_per_document_excluding_fetch": round((syn["build"]["seconds"] - syn["build"]["stage_seconds"]["S1"]) / syn["mirror"]["documents"], 3),
                  "measured_under": "2 of 12 logical CPUs (16.66% hard cap), 4 GiB memory stop, below-normal priority, shared host (S3-A header)",
                  "sources": ["app/b1/evidence/c16_s3a/REAL_SAMPLE_RUNS.json", "app/b1/evidence/c16_s3a/SCALE_SYNTHETIC_10000.json"]},
        "fetch_bytes": fetch_bytes,
        "cap_2_of_12": {"fetch_seconds": round(fetch_s), "build_seconds_excluding_fetch": [round(lo), round(hi)],
                        "total_seconds": [round(fetch_s + lo), round(fetch_s + hi)]},
        "half_cpu_window_6_of_12": {
            "fetch_seconds": round(fetch_s), "build_seconds_excluding_fetch": [round(lo / 3), round(hi)],
            "total_seconds": [round(fetch_s + lo / 3), round(fetch_s + hi)],
            "note": ("fetch is bounded by transfer (2 workers, 8 MiB/s cap, HF latency), not by CPU, so it does not shrink. The build part "
                     "shrinks by at most 3x (6 vs 2 CPUs) and only where it is CPU-bound and parallel: the measured 290 build used 239.8 "
                     "CPU-seconds of Python in 1,644.6 s wall, so much of its time was waiting (fetch, .NET helpers, throttling). The upper "
                     "bound is therefore the cap figure.")},
        "disk_bytes": {"hf_cache": fetch_bytes, "one_build_tree": [round(tree_lo), round(tree_hi)],
                       "cache_plus_two_build_trees_for_reproducibility": [round(fetch_bytes + 2 * tree_lo), round(fetch_bytes + 2 * tree_hi)],
                       "plus_floors": "the fetch plan keeps 10 GiB free on the cache volume; the build budget keeps a 5 GiB floor"},
        "label": "ESTIMATE by linear extrapolation of S3-A measurements; not a measurement and not a FULL-CORPUS figure",
    }


def codex_material(canon: PinnedRepo, v7info: dict) -> dict:
    tree = canon._tree
    pres = {}
    for p in canon.list_prefix("legal_knowledge/preservation"):
        parts = p.split("/")
        key = parts[2] if len(parts) > 3 else "(files)"
        e = pres.setdefault(key, {"files": 0, "bytes": 0, "pdf": 0})
        e["files"] += 1
        e["bytes"] += tree[p]["size"]
        e["pdf"] += p.lower().endswith(".pdf")
    c14 = {k: v for k, v in pres.items() if k.startswith("c14_")}
    other = {k: v for k, v in pres.items() if not k.startswith("c14_")}
    return {
        "deferred_to_handover": True,
        "in_first_release_population": 0,
        "cycle15_v7_candidate_package": dict(v7info, status="V7_REFERENCE: held, served 0; any canonical copy with a v7 hash is HELD_V7_CANDIDATE_SG1"),
        "hf_main_codex_cycle14_preservation_packages": {"packages": dict(sorted(c14.items())),
                                                        "files": sum(v["files"] for v in c14.values()), "bytes": sum(v["bytes"] for v in c14.values()),
                                                        "pdf_files": sum(v["pdf"] for v in c14.values()),
                                                        "note": "legal_knowledge/preservation/c14_* (Codex Cycle 14 collections; the v7 candidates are built from them). Not in data/manifest.csv; not in the population"},
        "c16_local_corpus_r6": {"identities": 1822, "on_hf": False, "eligible_admissions": 0,
                                "note": "the owner's local collection (R6 transfer package, local only); held-only accounting 1,822 / 0 served / 1,785 held / 37 rejected; enters after the handover through a re-projected strict exchange (OD-C16-B01-CLS-01)"},
        "other_preservation_packages_not_in_population": {"packages": dict(sorted(other.items())), "files": sum(v["files"] for v in other.values()),
                                                          "bytes": sum(v["bytes"] for v in other.values()),
                                                          "note": "earlier cycles' preserved acquisitions outside data/manifest.csv; not attributed to Codex here; not in the population"},
    }


def compare_samples(rows: list[dict], revision: str) -> dict:
    s = _samples()
    by = {r["doc_id"]: r for r in rows if "doc_id" in r}
    ids290 = s["290"]["docs"]
    ids350 = set(ids290) | s["350_extra"]

    def stat(ids, shas=None):
        present = [i for i in ids if i in by]
        out = {"documents": len(ids), "present_at_revision": len(present),
               "eligible_at_revision": sum(by[i]["decision"] == "ELIGIBLE" for i in present),
               "decisions": dict(sorted(Counter(by[i]["decision"] for i in present).items()))}
        if shas:
            out["same_sha256_as_sample"] = sum(by[i]["sha256"] == shas[i] for i in present)
        return out
    return {"sample_290": dict(stat(ids290, ids290), pinned_revision=s["290"]["revision"]),
            "sample_350": dict(stat(ids350), pinned_revision=s["290"]["revision"]),
            "dry_run_revision": revision}


def dry_run(*, cache_root: Path, revision: str | None = None, repo: str = CANONICAL_REPO, register=None, transfer=None,
            lister=None, opener=None, refs=None, plan_path: Path = DEFAULT_PLAN, now: str | None = None,
            read_additions: bool = False) -> dict:
    from mimamsa_contract.restricted import load_register
    from .hf_fetch import FetchStats, Transfer
    register = register or load_register()
    transfer = transfer or Transfer(max_workers=2)
    resolved_from = None
    if revision is None:
        revision = resolve_head(repo, refs=refs)
        resolved_from = "refs/heads/main"
    require_pinned(revision)
    stats = FetchStats()
    canon = PinnedRepo(repo, revision, cache_root, transfer=transfer, lister=lister, opener=opener, stats=stats)
    for pre in ("data/raw", "data/text", "legal_knowledge/preservation"):   # sizes come from the pinned listing only
        canon.list_prefix(pre)
    metas = sorted(canon.list_prefix("data/meta"))
    adds = sorted(p for p in canon.list_prefix("data/manifest_additions") if p.endswith((".csv", ".jsonl")))
    overlay = sorted(p for p in canon.list_prefix("data/meta_ocr") if p.endswith(".json"))
    fetch_metadata(canon, ["data/manifest.csv", "data/raw_manifest.csv"] + adds + metas + overlay, register)
    v7, v7info = v7_shas_at(cache_root, plan_path, register=register, transfer=transfer, lister=lister, opener=opener, stats=stats)
    rows, facts = classify(canon, register=register, v7_shas=v7, read_additions=read_additions)
    if read_additions:   # recorded only when set, so a default run's output is unchanged
        facts["additions_read_by_adapter"] = True
    elig = [r for r in rows if r["decision"] == "ELIGIBLE"]
    named = [r for r in rows if "doc_id" in r]
    total = _totals(named) | {"documents": len(rows)}
    e_tot = _totals(elig)
    out = {
        "record_kind": "kbuild_population_dry_run", "label": LABEL, "computed_at": now,
        "revision": {"repo": repo, "commit": revision, "resolved_from": resolved_from,
                     "status": "NOT PINNED: recorded so the owner can fix it; no spec or fetch plan pins it"},
        "network": {"downloads": "metadata only (manifests, additions, data/meta, OCR-overlay meta, v7 records.jsonl)",
                    "requests": stats.requests, "downloaded_files": stats.downloaded_files, "downloaded_bytes": stats.downloaded_bytes,
                    "reused_files": stats.reused_files, "restricted_skipped": stats.restricted_skipped, "hf_writes": 0},
        "rules": {"precedence": list(REASONS) + ["ELIGIBLE"], "reasons": REASONS,
                  "basis": "real_corpus.convert_canonical and build_sample.document_record (v1 path), SG-1/I-5 v7 relabel rule, S4-03 population rule, OD-S4-03",
                  "deferred_to_S2": ["PDF opens (PDF_UNOPENABLE)", "text in [[page N]] format with pages inside the PDF (TEXT_NOT_PAGE_FORMAT_OR_PAGES_OUTSIDE_PDF)",
                                     "original sha256 re-verified on download"],
                  "deferred_evidence": "the 290 and 350 real samples converted with 0 drops on these checks (S3-A §1-§2)"},
        "canonical": dict(total, **facts),
        "eligible": dict(e_tot, by_source=_dist(elig, lambda r: r["source"]), by_doc_type=_dist(elig, lambda r: r["doc_type"]),
                         by_year_band=_dist(elig, lambda r: r["year_band"]), by_court=_dist(elig, lambda r: r["court"]),
                         flags={"text_quality_suspect": sum(r["text_quality"] == "suspect" for r in elig),
                                "some_pages_without_text": sum(r["pages_without_text"] > 0 for r in elig)},
                         doc_ids_sha256=hashlib.sha256("".join(r["doc_id"] + "\n" for r in sorted(elig, key=lambda x: x["doc_id"])).encode()).hexdigest()),
        "not_served": {k: dict(_totals([r for r in rows if r["decision"] == k]),
                                with_c13_ocr_overlay=sum(bool(r.get("ocr_overlay_in_additions")) for r in rows if r["decision"] == k),
                                doc_ids=(sorted(r["doc_id"] for r in rows if r["decision"] == k) if k not in UNNAMED else None))
                       for k in REASONS if any(r["decision"] == k for r in rows)},
        "estimates": dict(estimates(e_tot), cache_volume_free_bytes_at_dry_run=_free(cache_root)),
        "comparison": compare_samples(rows, revision) | {"v7_candidates": {"candidate_originals": len(v7),
                                                                           "canonical_copies_with_a_v7_hash": sum(r["decision"] == "HELD_V7_CANDIDATE_SG1" for r in rows)}},
        "codex_material": codex_material(canon, v7info),
        "eligible_doc_ids": sorted(r["doc_id"] for r in elig),
    }
    return out


# ===================================================================================== report

def _free(p: Path):
    import shutil
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return None


def _mb(n) -> str:
    return f"{n / 1e6:,.1f} MB"


def _hms(s) -> str:
    s = int(s)
    return f"{s // 3600} h {s % 3600 // 60:02d} min"


def render_markdown(r: dict) -> str:
    e, c, est, cmp_ = r["eligible"], r["canonical"], r["estimates"], r["comparison"]
    L = [f"# Dry-run population for the first full candidate release (S4-03 step 1)", "",
         f"**{r['label']}**", "",
         "| | |", "| --- | --- |",
         f"| Dataset | `{r['revision']['repo']}` (private, read-only) |",
         f"| Revision counted | `{r['revision']['commit']}` (resolved from `{r['revision']['resolved_from']}`) |",
         f"| Revision status | {r['revision']['status']} |",
         f"| Computed | {r['computed_at']} |",
         f"| Network | {r['network']['downloads']}; {r['network']['downloaded_files']:,} files downloaded ({_mb(r['network']['downloaded_bytes'])}), {r['network']['reused_files']:,} reused from the verified cache, {r['network']['restricted_skipped']} restricted path(s) skipped before download, HF writes {r['network']['hf_writes']}. Reused files were fetched earlier through the same `PinnedRepo` path at the same commit (metadata only); a cold run downloads them |",
         f"| Tool | `python -m mimamsa_kbuild real-corpus --dry-run` (`app/kbuild/mimamsa_kbuild/population.py`) |", "",
         "Aggregates only. No document text and no restricted identity appear here; the JSON beside this file lists eligible and not-served doc_ids (public documents) so a fetch plan can be generated once the owner fixes the revision.", "",
         "## 1. Totals", "",
         "| Population | Documents | Pages | Originals | Text | Metadata |", "| --- | --- | --- | --- | --- | --- |"]
    L.append(f"| All canonical documents (base manifest + additions) | {c['documents']:,} | {c['pages']:,} | {_mb(c['original_bytes'])} | {_mb(c['text_bytes'])} | {_mb(c['meta_bytes'])} |")
    L.append(f"| **Independently eligible** | **{e['documents']:,}** | **{e['pages']:,}** | **{_mb(e['original_bytes'])}** | **{_mb(e['text_bytes'])}** | {_mb(e['meta_bytes'])} |")
    for k, v in r["not_served"].items():
        L.append(f"| Not served: `{k}` | {v['documents']:,} | {v['pages']:,} | {_mb(v['original_bytes'])} | {_mb(v['text_bytes'])} | {_mb(v['meta_bytes'])} |")
    L += ["", f"Base manifest rows {c['base_manifest_rows']:,}; additions {c['addition_rows']:,} ({c['addition_rows_not_in_base']:,} not in the base manifest); "
          f"listed in the pinned tree: {c['meta_files_listed']:,} metadata, {c['text_files_listed']:,} text and {c['raw_files_listed']:,} raw files. "
          "Restricted items contribute only to the document count.", "",
          "## 2. Excluded or held, by reason", "", "| Reason (precedence order) | Documents | Rule |", "| --- | --- | --- |"]
    for k, why in r["rules"]["reasons"].items():
        ns = r["not_served"].get(k, {})
        n = ns.get("documents", 0)
        extra = f" ({ns['with_c13_ocr_overlay']:,} of them have a C13 OCR overlay in the additions)" if ns.get("with_c13_ocr_overlay") else ""
        L.append(f"| `{k}` | {n:,}{extra} | {why} |")
    L += ["", "Checks that need the original or text bytes run in S2 of the real build and are not predicted here: " + "; ".join(r["rules"]["deferred_to_S2"]) + ". " + r["rules"]["deferred_evidence"] + ".", "",
          "## 3. Eligible population", ""]
    for title, key in (("By source", "by_source"), ("By document type", "by_doc_type"), ("By year band (issue date)", "by_year_band"), ("By court", "by_court")):
        L += [f"**{title}**", "", "| | Documents |", "| --- | --- |"] + [f"| {k} | {v:,} |" for k, v in e[key].items()] + [""]
    L += [f"Flags inside the eligible set (served, but noted): text quality `suspect` {e['flags']['text_quality_suspect']:,}; at least one page without text {e['flags']['some_pages_without_text']:,}.", "",
          f"Eligible doc_id list digest (sha256 of the sorted ids, one per line): `{e['doc_ids_sha256']}`.", "",
          "## 4. Estimated build time and disk", "", f"**{est['label']}.**", "",
          "| | Under the 2-of-12-CPU cap | Under a half-CPU window (6 of 12) |", "| --- | --- | --- |",
          f"| Fetch ({_mb(est['fetch_bytes'])}) | {_hms(est['cap_2_of_12']['fetch_seconds'])} | {_hms(est['half_cpu_window_6_of_12']['fetch_seconds'])} |",
          f"| Build S2-S9 | {_hms(est['cap_2_of_12']['build_seconds_excluding_fetch'][0])} to {_hms(est['cap_2_of_12']['build_seconds_excluding_fetch'][1])} | {_hms(est['half_cpu_window_6_of_12']['build_seconds_excluding_fetch'][0])} to {_hms(est['half_cpu_window_6_of_12']['build_seconds_excluding_fetch'][1])} |",
          f"| Total | {_hms(est['cap_2_of_12']['total_seconds'][0])} to {_hms(est['cap_2_of_12']['total_seconds'][1])} | {_hms(est['half_cpu_window_6_of_12']['total_seconds'][0])} to {_hms(est['half_cpu_window_6_of_12']['total_seconds'][1])} |", "",
          est["half_cpu_window_6_of_12"]["note"], "",
          "| Disk | Estimate |", "| --- | --- |",
          f"| HF fetch cache | {_mb(est['disk_bytes']['hf_cache'])} |",
          f"| One build tree | {_mb(est['disk_bytes']['one_build_tree'][0])} to {_mb(est['disk_bytes']['one_build_tree'][1])} |",
          f"| Cache plus two build trees (reproducibility rebuild) | {_mb(est['disk_bytes']['cache_plus_two_build_trees_for_reproducibility'][0])} to {_mb(est['disk_bytes']['cache_plus_two_build_trees_for_reproducibility'][1])} |",
          f"| Floors | {est['disk_bytes']['plus_floors']} |",
          f"| Free on the cache volume at the dry run | {_mb(est['cache_volume_free_bytes_at_dry_run'] or 0)} (shared host; other streams use the same volume) |", "",
          "Basis (S3-A measured): " + ", ".join(f"{k} {v}" for k, v in est["basis"].items() if k not in ("sources", "build_tree_to_originals_ratio", "measured_under"))
          + f"; build tree / originals ratios {est['basis']['build_tree_to_originals_ratio']}; measured under {est['basis']['measured_under']}. "
          "The low build figure uses the warm-cache reproducibility rate, the high one the first cold build on a busy host; neither includes S9 site work growing faster than linearly, which S3-A did not measure.", "",
          "## 5. Comparison with the samples and the v7 candidates", "",
          "| Set | Documents | Present at this revision | Eligible at this revision | Same sha256 as the sample |", "| --- | --- | --- | --- | --- |",
          f"| Real sample 290 (`{cmp_['sample_290']['pinned_revision'][:8]}…`) | {cmp_['sample_290']['documents']:,} | {cmp_['sample_290']['present_at_revision']:,} | {cmp_['sample_290']['eligible_at_revision']:,} | {cmp_['sample_290'].get('same_sha256_as_sample', 0):,} |",
          f"| Real sample 350 (290 + 60) | {cmp_['sample_350']['documents']:,} | {cmp_['sample_350']['present_at_revision']:,} | {cmp_['sample_350']['eligible_at_revision']:,} | n/a |",
          f"| **This population** | {c['documents']:,} | {c['documents']:,} | **{e['documents']:,}** | |", "",
          f"Decisions for the 290 at this revision: {cmp_['sample_290']['decisions']}. For the 350: {cmp_['sample_350']['decisions']}.", "",
          f"v7: {cmp_['v7_candidates']['candidate_originals']:,} candidate originals (Cycle 15, `V7_REFERENCE`); {cmp_['v7_candidates']['canonical_copies_with_a_v7_hash']:,} canonical copies share a v7 hash and are held under SG-1. The eligible population is {e['documents'] / max(1, cmp_['sample_290']['documents']):.1f}× the 290 sample by documents and {e['pages'] / 11352:.1f}× by pages (290: 11,352 pages).", "",
          "## 6. Codex material (deferred to the handover)", ""]
    cm = r["codex_material"]
    L += [f"None of it is in the first-release population ({cm['in_first_release_population']} documents). The handover is a separate later activity.", "",
          "| Material | Size | Status |", "| --- | --- | --- |"]
    for p in cm["cycle15_v7_candidate_package"]["packages"]:
        L.append(f"| Cycle 15 v7 candidate package `{p['name']}` (`{p['revision'][:8]}…`, branch `cycle15-candidates`) | {p['records']:,} records, {p['candidate_originals']:,} candidate originals, application_eligible true: {p['application_eligible_true']} | {cm['cycle15_v7_candidate_package']['status']} |")
    c14 = cm["hf_main_codex_cycle14_preservation_packages"]
    L.append(f"| HF `legal_knowledge/preservation/c14_*` ({len(c14['packages'])} packages) | {c14['files']:,} files ({c14['pdf_files']:,} PDF), {_mb(c14['bytes'])} | {c14['note']} |")
    l6 = cm["c16_local_corpus_r6"]
    L.append(f"| C16 local corpus (R6) | {l6['identities']:,} identities, not on HF | {l6['note']} |")
    o = cm["other_preservation_packages_not_in_population"]
    L += ["", f"Also outside the population (not attributed to Codex): other preserved packages under `legal_knowledge/preservation/` ({len(o['packages'])} packages, {o['files']:,} files, {_mb(o['bytes'])}).", "",
          "## 7. What the owner is asked to do", "",
          f"1. Review these counts. 2. Fix (or replace) the revision `{r['revision']['commit']}` for the first full candidate release; this tool does not pin it. "
          "3. Then the full fetch plan and spec are generated from `eligible_doc_ids` at that revision, the spec-level dry run is run, and the build is scheduled in the agreed window (OD-S4-01).", "",
          "Open points for the owner: the additions-only documents (`UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER`) need either a small adapter extension to read `data/manifest_additions/` and the C13 OCR overlays (existing OCR text, no new OCR) or stay out of the first release; items `NEEDS_OCR_NOT_SERVED` stay out under OD-S4-03.", ""]
    return "\n".join(L)
