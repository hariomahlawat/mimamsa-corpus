"""V3 Stream A, P2-6: write the route B generation and the v1 records of both routes to the HF branch `stream-a-mkr2`
as new paths only, re-download them at the pinned commit and verify every byte (governance section 2).

Three commands, each re-runnable on its own:

  plan    Build the upload manifest from the staged outputs. Every path must be absent from the parent revision's
          tree (new paths only), every doc_id and original absent from the canonical manifests, nothing may match the
          restricted register or carry an access marking, and every staged byte must equal what the committed
          registers and the generation declare. Writes HF_UPLOAD_MANIFEST.tsv (sha256, bytes, path) and
          HF_UPLOAD_PLAN.json. `--check` rebuilds and compares byte for byte.
  upload  Cut `stream-a-mkr2` from the parent revision if it does not exist, then add the manifest's files in
          batches, each commit pinned to the previous head (parent_commit). Re-checks that no path exists on the
          branch first and that `main` is unchanged afterwards. Appends each commit to HF_WRITE_RECORD.json.
  verify  Downloads every manifest path at the final commit into a fresh directory and compares sha256 and size
          with the manifest held in git. Also lists the whole tree at that commit and checks that every path of the
          parent revision is present with the same blob id (nothing replaced or deleted). Records the result.

Network: process-scoped only. DNS resolution in this process is restricted to IPv4 (IPv6 HTTPS resets on this host)
and the xet transfer backend is disabled in this process so all traffic uses the patched Python stack. The
locally saved HF credential is used by huggingface_hub; it is never read, printed or logged here.

Originals are copied to the canonical data/raw paths from the local content-addressed cache of files downloaded
from this same dataset (every one is preserved on `main`); no local-only material is in scope.

    python -I hf_branch_write.py plan   --repo <REPO> --stage-b <route B stage> --v1-b <route B v1 dir>
        --v1-a <route A dir> --cas <dir> [--cas <dir> ...] --parent-tree <pinned tree json>
        --canonical-manifest <manifest.csv> --canonical-raw-manifest <raw_manifest.csv> --work <dir> [--check]
    python -I hf_branch_write.py upload --work <dir>
    python -I hf_branch_write.py verify --work <dir> --download-root <fresh dir> --parent-tree <json> [--resume]
    python -I hf_branch_write.py tree   --out <json>            (live tree of the batch parent, for plan)
Every command takes --batch <id> (default the first batch). Batch 2 (v3a_2026-12-07) is parented on the verified
batch-1 revision and may also replace, as versioned corrections, v1 metadata records batch 1 added (HF_UPDATE_PATHS_*).

Batch wp2_2026-12-07 (WP-2 successor generation) is GENERATION-ONLY: no v1 records, no manifest additions, no
replacements. Its plan (`plan --batch wp2_2026-12-07 --repo <REPO> --stage-b <successor stage> --parent-tree <json>
--parent-tree-kind live|provided --work <dir>`) reads WP2/SUCCESSOR_REPORT.json and the git-held
WP2/SUCCESSOR_SHA256SUMS, requires every staged byte to equal that manifest and every target path (and the whole
generation and transport folders) to be absent from the parent tree at 2a9eeef4. Its receipts never travel loose: the
physical upload is the non-receipt files plus the receipts transport archive (hf_receipts_transport.py build), listed in
WP2/HF_UPLOAD_PHYSICAL_wp2_2026-12-07.tsv. `upload` refuses unless the plan's parent tree came from the read-only
`tree` command (`--parent-tree-kind live`) and the transport files are built; `verify` for this batch is
`hf_receipts_transport.py verify`. Its git-held files live in WP2/.

Batch copylinks_2026-12-08 (copy links) is ADDITIONS-ONLY: it adds exactly the git-held files its BATCHES entry lists
(RECOVERY/v3a_2026-12-08_copy_links.jsonl and the batch note RECOVERY/v3a_2026-12-08_README.md) as new paths under
data/manifest_additions/, parented on the verified wp2_2026-12-07 revision. Its plan (`plan --batch copylinks_2026-12-08
--repo <REPO> --parent-tree <json> --parent-tree-kind live --work <dir>`) requires every target path to be absent from
the live parent tree, every copy-link record to validate against schema/copy_link.schema.json, and no copy, doc_id or
record string to match the restricted register. No existing file (README.md included) is changed: the shared README is
not edited in place by this tool, so the new kind is described by the batch note. `upload` and `verify` are the
standard commands. Its git-held files live in RECOVERY/.

Batch part1_2026-12-25 (one-record successor, R11-PART-I) is GENERATION-ONLY. Since its parent batch the branch had several
verified writes by other tools and `main` moved. `carried --batch part1_2026-12-25` (read-only) compares the live trees and
writes CARRIED_TREE.json: every path of the parent batch's final revision must still be on the branch with the same bytes. The
batch is refused without that record, on another head than the recorded one, or when `main` moves after it was written.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import socket
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ID = "hariomahlawat/mimamsa-corpus"
BRANCH = "stream-a-mkr2"
MAIN_REV = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"     # `main`, which no batch may move
BATCH_FILES = 2500
# Batches on the branch. A later batch's parent is the previous batch's verified final revision. Batch 1 is new paths
# only. A later batch may also replace a derived v1 metadata record (data/meta/*.json) that an earlier batch's
# manifest (held in git) added: a versioned metadata correction; the earlier bytes stay at that batch's pinned
# revision. Originals (data/raw), texts and every path not added by an earlier batch are never replaced.
BATCHES = {
    "v3a_2026-12-06": {"parent": MAIN_REV, "suffix": "", "create_branch": True, "update_from": []},
    "v3a_2026-12-07": {"parent": "7575e44c72246ec82e89e19a29999d2ab53d650c", "suffix": "_v3a_2026-12-07",
                       "create_branch": False, "update_from": ["v3a_2026-12-06"]},
    # WP-2 successor generation (CG-20261207-streama-c14-95dfc4c6): generation only, receipts via transport archive
    "wp2_2026-12-07": {"parent": "2a9eeef413b85f845af8b34748a2db59d4754906", "suffix": "_wp2_2026-12-07",
                       "create_branch": False, "update_from": [], "parent_batch": "v3a_2026-12-07",
                       "generation_only": True, "receipts_via_transport": True, "dir": "WP2",
                       "report": "WP2/SUCCESSOR_REPORT.json", "sums": "WP2/SUCCESSOR_SHA256SUMS"},
    # Copy links (owner directive 2026-12-08): two new additions files only; nothing replaced
    "copylinks_2026-12-08": {"parent": "78d211362c7b41e16929c8e9497c3d5a82b6eaf6", "suffix": "_copylinks_2026-12-08",
                             "create_branch": False, "update_from": [], "parent_batch": "wp2_2026-12-07",
                             "additions_only": True, "dir": "RECOVERY", "stem": "v3a_2026-12-08",
                             "files": {"data/manifest_additions/v3a_2026-12-08_copy_links.jsonl":
                                           "RECOVERY/v3a_2026-12-08_copy_links.jsonl",
                                       "data/manifest_additions/v3a_2026-12-08_README.md":
                                           "RECOVERY/v3a_2026-12-08_README.md"}},
    # D-3 successor generation (route B 1.2.0, G06 binds the served derivative): generation only, receipts via transport,
    # parented on the verified WP-2 head. WITHDRAWN, never written: its admission revisions carry the label
    # c16-admission 1.2, which owner decision Q2 (2026-12-09) replaced; kept for the record, `upload` refuses it.
    "d3_2026-12-08": {"parent": "78d211362c7b41e16929c8e9497c3d5a82b6eaf6", "suffix": "_d3_2026-12-08",
                      "create_branch": False, "update_from": [], "parent_batch": "wp2_2026-12-07",
                      "generation_only": True, "receipts_via_transport": True, "dir": "D3",
                      "report": "D3/D3_SUCCESSOR_REPORT.json", "sums": "D3/D3_SUCCESSOR_SHA256SUMS",
                      "withdrawn": "superseded before any write by d3r2_2026-12-09 (owner decisions Q1-Q4, 2026-12-09)"},
    # D-3 successor generation R2 (route B 1.2.1: producer rule set streama-route-b-admission 1.2, owner decisions Q1-Q4
    # of 2026-12-09): generation only, receipts via transport, parented on the verified WP-2 head. PREPARED: the
    # coordinator performs the write; git-held files live in D3/R2. Parent re-pinned 2026-12-09 from the WP-2 head
    # 78d21136 to fc51640c, the verified copy-links commit on top of it (parent 78d21136, +2 paths, 0 removed;
    # INTEGRATION_ITEMS_4_7_eb33cf5b.md), after `upload` refused on the moved head. Nothing had been written.
    "d3r2_2026-12-09": {"parent": "fc51640c9abbd1b6adc44c43015f2030ffcf4b91", "suffix": "_d3r2_2026-12-09",
                        "intervening_record": "D3/R2/INTERVENING_HF_WRITE_RECORD_copylinks_2026-12-08.json",
                        "create_branch": False, "update_from": [], "parent_batch": "wp2_2026-12-07",
                        "generation_only": True, "receipts_via_transport": True, "dir": "D3/R2",
                        "report": "D3/R2/D3_SUCCESSOR_REPORT.json", "sums": "D3/R2/D3_SUCCESSOR_SHA256SUMS",
                        "commit_description": (
                            "D-3 successor producer generation (route B 1.2.1): G06 rule 2.0 binds the served derivative; "
                            "113 admission revisions under the producer rule set streama-route-b-admission 1.2 (owner "
                            "decisions D-3 2026-12-08 and Q1-Q4 2026-12-09). Predecessor 95dfc4c6 and original e4732b81 "
                            "retained unchanged. Page OCR stays SEARCH_ONLY, quoting_permitted false, text_reliability "
                            "not_assessed; technical review only, legal review later; publication is not legal "
                            "validation.")},
    "part1_2026-12-25": {"parent": "b45b614fee521b63ffbdd84ac659109e835bd710", "suffix": "_part1_2026-12-25",
                         "carried_record": "R11_PART_I/CARRIED_TREE.json",
                         "create_branch": False, "update_from": [], "parent_batch": "d3r2_2026-12-09",
                         "generation_only": True, "receipts_via_transport": True, "dir": "R11_PART_I",
                         "report": "R11_PART_I/SUCCESSOR_REPORT.json", "sums": "R11_PART_I/SUCCESSOR_SHA256SUMS",
                         "commit_description": (
                             "Successor producer generation in which one identity record changes: the copy of the Pension "
                             "Regulations for the Army, Part I becomes complete and quotable, on an AI reader's comparison "
                             "of the book accepted by a second AI reviewer; no person has checked the copy. Predecessor "
                             "ae63b116 retained unchanged. For evaluation libraries only; publication is not legal "
                             "validation.")},
}
FIRST_MAIN = MAIN_REV
ATTRIBUTES = "." + "gitattributes"
PARENT = BATCH_ID = MANIFEST = PLAN = RECORD = UPDATES = PHYSICAL = None    # set by select_batch()
AUDIT = HERE.parent                                                         # legal_knowledge/audit_work/V3-STREAM-A


def batch_dir(batch_id: str) -> Path:
    """Folder of a batch's git-held files (P2 unless the batch names another folder under V3-STREAM-A)."""
    d = BATCHES[batch_id].get("dir")
    return AUDIT / d if d else HERE


def carried_problems(rec: dict, start: str, parent: str) -> list[str]:
    """Why the record does not show that everything at `start` is still on the branch at `parent`, byte for byte."""
    bad = []
    if rec.get("record_kind") != "hf_carried_tree" or rec.get("branch") != BRANCH:
        bad.append("not a carried-tree record of this branch")
    if (rec.get("from"), rec.get("to")) != (start, parent):
        bad.append("it compares other revisions")
    if rec.get("changed_or_missing") != [] or not rec.get("paths_from"):
        bad.append("paths of the start revision are changed or missing, or none were compared")
    if rec.get("attributes_append_only") is not True:
        bad.append("the storage rules were changed other than by adding lines")
    if not isinstance(rec.get("main"), str) or len(rec["main"]) != 40:
        bad.append("it names no head of main")
    return bad


def select_batch(batch_id: str, need_carried: bool = True) -> dict:
    global PARENT, BATCH_ID, MANIFEST, PLAN, RECORD, UPDATES, PHYSICAL, MAIN_REV
    MAIN_REV = FIRST_MAIN
    cfg = BATCHES[batch_id]
    BATCH_ID, PARENT, s = batch_id, cfg["parent"], cfg["suffix"]
    d = batch_dir(batch_id)
    MANIFEST, PLAN, RECORD = d / f"HF_UPLOAD_MANIFEST{s}.tsv", d / f"HF_UPLOAD_PLAN{s}.json", d / f"HF_WRITE_RECORD{s}.json"
    UPDATES = d / f"HF_UPDATE_PATHS{s}.tsv"
    PHYSICAL = d / f"HF_UPLOAD_PHYSICAL{s}.tsv"
    for prev in cfg["update_from"] + ([cfg["parent_batch"]] if cfg.get("parent_batch") else []):
        # a later batch sits on the previous batch's verified final revision, or on ONE intervening write whose own
        # verified record (byte copy held in git) starts at that revision, added paths only, main unchanged
        pr = json.loads((batch_dir(prev) / f"HF_WRITE_RECORD{BATCHES[prev]['suffix']}.json").read_text(encoding="utf-8"))
        if not (pr.get("verification") or {}).get("all_ok"):
            raise SystemExit(f"batch {batch_id}: batch {prev} is not verified")
        if pr.get("final_revision") == PARENT:
            continue
        if cfg.get("carried_record"):
            if need_carried:
                f = AUDIT / cfg["carried_record"]
                cr = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
                bad = carried_problems(cr, pr["final_revision"], PARENT)
                if bad:
                    raise SystemExit(f"batch {batch_id}: {cfg['carried_record']}: {'; '.join(bad)}")
                MAIN_REV = cr["main"]                      # the head `main` had when the trees were compared
            continue
        iv = cfg.get("intervening_record")
        if not iv:
            raise SystemExit(f"batch {batch_id}: parent is not the verified final revision of batch {prev}")
        ir = json.loads((AUDIT / iv).read_text(encoding="utf-8"))
        v = ir.get("verification") or {}
        if not (ir.get("branch") == BRANCH and ir.get("parent_revision") == pr.get("final_revision")
                and ir.get("final_revision") == PARENT and v.get("revision") == PARENT and v.get("all_ok") is True
                and v.get("parent_paths_changed_or_missing") == 0 and v.get("metadata_records_replaced") == 0
                and v.get("added_equals_manifest") is True and v.get("main_unchanged") is True):
            raise SystemExit(f"batch {batch_id}: intervening record {iv} does not verify a paths-added-only write "
                             f"from the final revision of batch {prev} to the parent")
    return cfg


def earlier_manifest(batch_id: str) -> dict[str, str]:
    s = BATCHES[batch_id]["suffix"]
    out = {}
    for line in (batch_dir(batch_id) / f"HF_UPLOAD_MANIFEST{s}.tsv").read_text(encoding="utf-8").splitlines():
        h, _b, p = line.split("\t")
        out[p] = h
    return out


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ipv4_only() -> None:
    """Process-scoped IPv4 resolution (urllib3 and every socket-based client, httpx included); xet off here."""
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    try:
        import urllib3.util.connection as connection
        connection.allowed_gai_family = lambda: socket.AF_INET
    except ImportError:
        pass
    orig = socket.getaddrinfo

    def v4(host, port, family=0, type=0, proto=0, flags=0):
        return orig(host, port, socket.AF_INET, type, proto, flags)
    socket.getaddrinfo = v4


# ===================================================================================== plan

def _csv(rows: list[dict], cols: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") if r.get(c) is not None else "" for c in cols})
    return buf.getvalue().encode("utf-8")


def plan(a) -> tuple[list[dict], dict, list[dict]]:
    cfg = BATCHES[BATCH_ID]
    repo = Path(a.repo)
    sys.path[:0] = [str(repo / "app" / "contract")]
    from mimamsa_contract.restricted import register_from_bytes
    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register = register_from_bytes(reg_bytes)
    parent_tree = json.loads(Path(a.parent_tree).read_text(encoding="utf-8"))
    canon_ids = {r["doc_id"] for r in csv.DictReader(open(a.canonical_manifest, encoding="utf-8", newline=""))}
    canon_raw = {r["sha256"] for r in csv.DictReader(open(a.canonical_raw_manifest, encoding="utf-8", newline=""))}
    cas_dirs = [Path(c) for c in a.cas]
    problems: list[str] = []
    entries: list[dict] = []          # path, sha256, bytes, source

    def cas_file(h: str) -> Path | None:
        for c in cas_dirs:
            p = c / h[:2] / h
            if p.is_file():
                return p
        return None

    def add(path: str, src: Path, want: str | None = None):
        b = src.stat().st_size
        h = sha_file(src)
        if want and h != want:
            problems.append(f"{path}: staged bytes differ from the committed record")
        entries.append({"path": path, "sha256": h, "bytes": b, "source": str(src)})

    # ---- route B producer generation (exchange, receipts, derivatives) as one generation directory
    stage = Path(a.stage_b)
    report = json.loads((HERE / "ROUTE_B_REPORT.json").read_text(encoding="utf-8"))
    gen_id = report["corpus_generation_id"]
    gman = json.loads((stage / "exchange/GENERATION.json").read_text(encoding="utf-8"))
    if gman["corpus_generation_id"] != gen_id:
        problems.append("staged GENERATION.json is not the committed report's generation")
    sums = {}
    for line in (stage / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        h, p = line.split("  ", 1)
        sums[p] = h
    gdir = f"legal_knowledge/producer_generations/{gen_id}/"
    declared = {f["path"]: f["sha256"] for f in gman["files"]}
    for p, h in sorted(sums.items()):
        rel = p[len("exchange/"):] if p.startswith("exchange/") else p
        if p.startswith("exchange/") and rel != "GENERATION.json" and declared.get(rel) != h:
            problems.append(f"{p}: not as GENERATION.json declares")
        add(gdir + rel, stage / p, h)
    if set(declared) - {p[len("exchange/"):] for p in sums if p.startswith("exchange/")}:
        problems.append("GENERATION.json declares a file the stage does not hold")
    staged_files = {str(p.relative_to(stage)).replace("\\", "/") for p in stage.rglob("*") if p.is_file()} - {"SHA256SUMS"}
    if staged_files != set(sums):
        problems.append("stage SHA256SUMS does not list exactly the staged files")

    # ---- v1 records: route B (eligible copies) and route A (READY_FOR_STAGING)
    v1 = []
    sb = json.loads((HERE / "ROUTE_B_V1_SUMMARY.json").read_text(encoding="utf-8"))
    if sb["corpus_generation_id"] != gen_id:
        problems.append("route B v1 summary belongs to another generation")
    for r in sb["rows"]:
        v1.append((Path(a.v1_b), r["doc_id"], r["sha256"], r["meta_sha256"], r["text_sha256"], r["raw_path"], "B"))
    for line in open(HERE / "ROUTE_A_REGISTER.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["route_a_outcome"] == "READY_FOR_STAGING":
            v1.append((Path(a.v1_a), r["doc_id"], r["sha256"], r["meta_sha256"], r["text_sha256"], r["raw_path"], "A"))
    man_rows, raw_rows, seen_ids, seen_raw = [], [], set(), set()
    for base, did, h, msha, tsha, raw, route in sorted(v1, key=lambda x: x[1]):
        mp, tp = base / f"data/meta/{did}.json", base / f"data/text/{did}.txt"
        meta = json.loads(mp.read_bytes())
        if meta["doc_id"] != did or meta["sha256"] != h or meta["raw_path"] != raw:
            problems.append(f"{did}: meta disagrees with its register row")
        if meta.get("access_marking"):
            problems.append(f"{did}: printed access marking")
        if meta.get("text_path") != f"data/text/{did}.txt":
            problems.append(f"{did}: text_path is not the canonical path")
        if register.match(sha256=h, doc_id=did, path=raw) or register.match_text(meta.get("source_url") or ""):
            problems.append(f"{did}: matches the restricted register")
        if did in canon_ids or did in seen_ids:
            problems.append(f"{did}: doc_id already in the canonical manifest or twice in this batch")
        if h in canon_raw or h in seen_raw:
            problems.append(f"{did}: original already in the canonical raw manifest or twice in this batch")
        seen_ids.add(did)
        seen_raw.add(h)
        src = cas_file(h)
        if src is None:
            problems.append(f"{did}: original not in the local cache")
            continue
        add(f"data/meta/{did}.json", mp, msha)
        add(f"data/text/{did}.txt", tp, tsha)
        add(raw, src, h)
        man_rows.append({"doc_id": did, "type": meta["doc_type"], "status": meta["status"],
                         "source_url": meta["source_url"], "sha256": h, "retrieved_at": meta["retrieved_at"]})
        raw_rows.append({"sha256": h, "raw_path": raw, "bytes": src.stat().st_size, "content_type": meta["mime_type"],
                         "retrieved_at": meta["retrieved_at"], "source_url": meta["source_url"], "doc_id": did,
                         "parent_doc_id": meta.get("parent_doc_id"), "category": meta["doc_type"],
                         "title": meta["title"], "original_filename": meta.get("original_filename")})

    # ---- manifest additions (rows to merge into data/manifest.csv and data/raw_manifest.csv at build time)
    gen = {
        f"data/manifest_additions/{BATCH_ID}_manifest.csv":
            _csv(man_rows, ["doc_id", "type", "status", "source_url", "sha256", "retrieved_at"]),
        f"data/manifest_additions/{BATCH_ID}_raw_manifest.csv":
            _csv(raw_rows, ["sha256", "raw_path", "bytes", "content_type", "retrieved_at", "source_url", "doc_id",
                            "parent_doc_id", "category", "title", "original_filename"]),
    }
    readme = (
        f"# {BATCH_ID}: V3 Stream A MKR-2 additions (branch {BRANCH})\n\n"
        f"New paths only, added on branch `{BRANCH}` cut from `{PARENT}`; `main` is unchanged.\n\n"
        f"- `{gdir}`: C16 producer generation `{gen_id}` (contract 2.1 exchange, typed receipts under "
        "`registers/receipts/`, page-format derivatives under `derivatives/`). Held and rejected copies are accounted "
        "there and are not eligible.\n"
        f"- `data/meta`, `data/text`, `data/raw`: {len(man_rows)} v1 records ({sum(1 for x in v1 if x[6] == 'B')} route B "
        f"copies with an eligible admission in that generation, {sum(1 for x in v1 if x[6] == 'A')} route A records). "
        "Originals are byte copies of files already preserved under `legal_knowledge/preservation/`.\n"
        f"- `{BATCH_ID}_manifest.csv`, `{BATCH_ID}_raw_manifest.csv`: rows for these records, to be merged into the "
        "canonical manifests by the MKR-2 build; not yet merged.\n\n"
        "Status: T0_RESEARCH_ONLY. No legal status, authority or relationship is asserted; nothing here is released or "
        "promoted. Known limitation: in this generation the identity records of 66 held (not eligible) copies label "
        "their derivative NATIVE_TEXT_LAYER although those pages have no PDF text layer (the C14 text came from an "
        "earlier OCR); corrected in a later generation.\n\n"
        "Produced and verified by `legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py` (GitHub); the upload "
        "manifest and the verification record are held there.\n").encode("utf-8")
    if cfg["update_from"]:
        readme = (
            f"# {BATCH_ID}: V3 Stream A MKR-2 additions, batch 2 (branch {BRANCH})\n\n"
            f"Added on branch `{BRANCH}` at parent `{PARENT}` (the verified batch-1 revision); `main` is unchanged.\n\n"
            f"- `{gdir}`: C16 producer generation `{gen_id}` (contract 2.1 exchange, typed receipts, page-format "
            "derivatives, and page-OCR derivatives under `page_ocr/` where the native text layer is unreadable). It "
            "supersedes the batch-1 generation, which stays in place. Held and rejected copies are accounted there and "
            "are not eligible.\n"
            f"- `data/meta`, `data/text`, `data/raw`: {len(man_rows)} v1 records ({sum(1 for x in v1 if x[6] == 'B')} route B "
            f"copies with an eligible admission in that generation, {sum(1 for x in v1 if x[6] == 'A')} route A records). "
            "Records new in this batch are added. v1 metadata records that batch 1 added and that changed in this "
            "generation are replaced in place as versioned metadata corrections; their batch-1 bytes stay at the batch-1 "
            "revision, and each replaced path is listed with its old and new sha256 in GitHub "
            f"(`HF_UPDATE_PATHS_{BATCH_ID}.tsv`). No original or text file is replaced.\n"
            f"- `{BATCH_ID}_manifest.csv`, `{BATCH_ID}_raw_manifest.csv`: rows for all {len(man_rows)} records; they supersede "
            "the batch-1 additions files for the MKR-2 build; not yet merged into the canonical manifests.\n\n"
            "Status: T0_RESEARCH_ONLY. No legal status, authority or relationship is asserted; relevance decisions are "
            "research-scope decisions, not legal findings; nothing here is released or promoted.\n\n"
            "Produced and verified by `legal_knowledge/audit_work/V3-STREAM-A/P2/hf_branch_write.py` (GitHub); the upload "
            "manifest, the update list and the verification record are held there.\n").encode("utf-8")
    gen[f"data/manifest_additions/{BATCH_ID}_README.md"] = readme
    work = Path(a.work)
    gen_dir = work / "generated"
    for p, b in gen.items():
        f = gen_dir / p
        if not a.check:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)
        entries.append({"path": p, "sha256": sha(b), "bytes": len(b), "source": str(f)})

    paths = [e["path"] for e in entries]
    if len(paths) != len(set(paths)):
        problems.append("a path appears twice in the batch")
    earlier: dict[str, str] = {}
    for b_ in cfg["update_from"]:
        earlier.update(earlier_manifest(b_))
    kept, updates, unchanged = [], [], 0
    for e in entries:
        p = e["path"]
        if p not in parent_tree:
            kept.append(e)
        elif earlier.get(p) == e["sha256"]:
            unchanged += 1                          # already on the branch with these bytes: not re-sent
        elif p in earlier and p.startswith("data/meta/") and p.endswith(".json"):
            updates.append({"old_sha256": earlier[p], "sha256": e["sha256"], "path": p})
            kept.append(e)
        else:
            problems.append(f"{p}: already exists at the parent revision and may not be replaced")
    entries = kept
    entries.sort(key=lambda e: e["path"])
    updates.sort(key=lambda u: u["path"])
    by = {}
    for e in entries:
        k = ("generation" if e["path"].startswith(gdir) else e["path"].split("/")[1])
        by.setdefault(k, [0, 0])
        by[k][0] += 1
        by[k][1] += e["bytes"]
    summary = {"record_kind": "v3_streamA_hf_upload_plan", "repo": REPO_ID, "repo_type": "dataset", "branch": BRANCH,
               "parent_revision": PARENT, "batch_id": BATCH_ID, "corpus_generation_id": gen_id,
               "generation_dir": gdir, "generation_manifest_sha256": sums["exchange/GENERATION.json"],
               "restricted_register_sha256": sha(reg_bytes), "files": len(entries),
               "bytes": sum(e["bytes"] for e in entries), "by_area": {k: {"files": v[0], "bytes": v[1]} for k, v in sorted(by.items())},
               "v1_records": {"route_b": sum(1 for x in v1 if x[6] == "B"), "route_a": sum(1 for x in v1 if x[6] == "A")},
               "metadata_record_updates": len(updates), "unchanged_paths_not_resent": unchanged,
               "updates_sha256": sha(updates_bytes(updates)), "problems": problems}
    return entries, summary, updates


RECEIPT_REL = "registers/receipts/"
PARENT_TREE_KINDS = ("live", "provided")      # live: written by `tree` (read-only listing of the batch parent)


def stage_to_hf(stage_path: str) -> str:
    """Route B stage path -> generation-relative HF path (exchange files sit at the generation folder root)."""
    return stage_path[len("exchange/"):] if stage_path.startswith("exchange/") else stage_path


def area(rel: str) -> str:
    if rel.startswith(RECEIPT_REL):
        return "receipts"
    top = rel.split("/", 1)[0]
    return top if "/" in rel else "exchange"


def parse_sums(data: bytes) -> dict[str, str]:
    """SHA256SUMS (`<sha256>  <stage path>`, LF or CRLF) -> {stage path: sha256}; refuses duplicates and bad lines."""
    out: dict[str, str] = {}
    for line in data.decode("utf-8").splitlines():
        h, sep, p = line.partition("  ")
        if not sep or len(h) != 64 or any(c not in "0123456789abcdef" for c in h) or not p or p in out:
            raise SystemExit(f"bad or duplicate SHA256SUMS line: {line[:80]!r}")
        out[p] = h
    return out


def absence_problems(targets: list[str], parent_tree: dict, prefixes: list[str]) -> list[str]:
    """New paths only: no target path, and no path under any of the given folders, may exist in the parent tree."""
    probs = [f"{p}: already exists at the parent revision" for p in targets if p in parent_tree]
    for pre in prefixes:
        hit = next((p for p in parent_tree if p.startswith(pre)), None)
        if hit:
            probs.append(f"{pre}: folder already present at the parent revision (first: {hit})")
    return probs


def plan_generation(a) -> tuple[list[dict], dict, list[dict]]:
    """Generation-only batch (WP-2 successor): the staged generation exactly as the git-held SHA256SUMS lists it."""
    cfg = BATCHES[BATCH_ID]
    repo = Path(a.repo)
    sys.path[:0] = [str(repo / "app" / "contract")]
    from mimamsa_contract.restricted import register_from_bytes
    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register = register_from_bytes(reg_bytes)
    if a.parent_tree_kind not in PARENT_TREE_KINDS:
        raise SystemExit(f"--parent-tree-kind must be one of {PARENT_TREE_KINDS}")
    tree_bytes = Path(a.parent_tree).read_bytes()
    parent_tree = json.loads(tree_bytes)
    problems: list[str] = []
    report = json.loads((AUDIT / cfg["report"]).read_text(encoding="utf-8"))
    sums_git_bytes = (AUDIT / cfg["sums"]).read_bytes()
    sums = parse_sums(sums_git_bytes)
    gen_id = report["corpus_generation_id"]
    stage = Path(a.stage_b)
    gman_bytes = (stage / "exchange/GENERATION.json").read_bytes()
    gman = json.loads(gman_bytes)
    if gman["corpus_generation_id"] != gen_id:
        problems.append("staged GENERATION.json is not the committed report's generation")
    if sha(gman_bytes) != report["generation_manifest_sha256"] or sums.get("exchange/GENERATION.json") != sha(gman_bytes):
        problems.append("staged GENERATION.json does not hash to the committed report and SHA256SUMS")
    if (stage / "SHA256SUMS").is_file() and parse_sums((stage / "SHA256SUMS").read_bytes()) != sums:
        problems.append("the stage's own SHA256SUMS differs from the git-held SUCCESSOR_SHA256SUMS")
    declared = {f["path"]: f["sha256"] for f in gman["files"]}
    for rel, h in declared.items():
        if sums.get("exchange/" + rel) != h:
            problems.append(f"exchange/{rel}: not as GENERATION.json declares")
    staged_files = {p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()} - {"SHA256SUMS"}
    if staged_files != set(sums):
        problems.append("the stage does not hold exactly the files SUCCESSOR_SHA256SUMS lists")
    # restricted register: no identity of the generation may match it (copies, doc ids, any string in the record)
    for line in (stage / "exchange/identities.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            ident = json.loads(line)
            if register.match(sha256=ident["source_copy"]["sha256"], doc_id=ident["doc_id"]) or register.deep_match(ident):
                problems.append(f"{ident['doc_id']}: matches the restricted register")
    gdir = f"legal_knowledge/producer_generations/{gen_id}/"
    tdir = f"legal_knowledge/producer_generations_transport/{gen_id}/"
    entries: list[dict] = []
    for p, h in sorted(sums.items()):
        src = stage / p
        if not src.is_file():
            continue
        got = sha_file(src)
        if got != h:
            problems.append(f"{p}: staged bytes differ from SUCCESSOR_SHA256SUMS")
        entries.append({"path": gdir + stage_to_hf(p), "sha256": got, "bytes": src.stat().st_size, "source": str(src)})
    entries.sort(key=lambda e: e["path"])
    paths = [e["path"] for e in entries]
    if len(paths) != len(set(paths)):
        problems.append("a path appears twice in the batch")
    problems += absence_problems(paths, parent_tree, [gdir, tdir])
    by: dict[str, list[int]] = {}
    for e in entries:
        k = area(e["path"][len(gdir):])
        by.setdefault(k, [0, 0])
        by[k][0] += 1
        by[k][1] += e["bytes"]
    receipts = by.get("receipts", [0, 0])
    summary = {"record_kind": "v3_streamA_hf_upload_plan", "repo": REPO_ID, "repo_type": "dataset", "branch": BRANCH,
               "parent_revision": PARENT, "batch_id": BATCH_ID, "dry_run": True, "corpus_generation_id": gen_id,
               "generation_dir": gdir, "transport_dir": tdir, "generation_manifest_sha256": sha(gman_bytes),
               "successor_sha256sums_sha256": sha(sums_git_bytes),
               "restricted_register_sha256": sha(reg_bytes), "files": len(entries),
               "bytes": sum(e["bytes"] for e in entries),
               "by_area": {k: {"files": v[0], "bytes": v[1]} for k, v in sorted(by.items())},
               "receipts_via_transport": True,
               "physical_files_excluding_transport": len(entries) - receipts[0],
               "physical_bytes_excluding_transport": sum(e["bytes"] for e in entries) - receipts[1],
               "parent_tree": {"kind": a.parent_tree_kind, "paths": len(parent_tree), "sha256": sha(tree_bytes),
                               "precondition": "upload requires a plan whose parent tree is a live listing written by "
                                               f"`hf_branch_write.py tree --batch {BATCH_ID}` (read-only)"},
               "v1_records": None, "metadata_record_updates": 0, "unchanged_paths_not_resent": 0,
               "updates_sha256": sha(b""), "problems": problems}
    return entries, summary, []


def plan_additions(a) -> tuple[list[dict], dict, list[dict]]:
    """Additions-only batch: the git-held files the batch lists, as new data/manifest_additions/ paths."""
    cfg = BATCHES[BATCH_ID]
    repo = Path(a.repo)
    sys.path[:0] = [str(repo / "app" / "contract"), str(repo)]
    from mimamsa_contract.restricted import register_from_bytes
    from pipeline.schemas import errors as schema_errors
    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register = register_from_bytes(reg_bytes)
    if a.parent_tree_kind != "live":
        raise SystemExit("additions-only batches need --parent-tree-kind live (a `tree` listing of the batch parent)")
    tree_bytes = Path(a.parent_tree).read_bytes()
    parent_tree = json.loads(tree_bytes)
    problems: list[str] = []
    entries: list[dict] = []
    stem = cfg["stem"]
    records = 0
    for hf_path, rel in sorted(cfg["files"].items()):
        src = AUDIT / rel
        name = hf_path.rsplit("/", 1)[-1]
        if not hf_path.startswith("data/manifest_additions/") or not name.startswith(stem + "_") or name == "README.md":
            problems.append(f"{hf_path}: not a new <stem>_<kind> additions path")
        data = src.read_bytes()
        if b"\r\n" in data:
            problems.append(f"{rel}: CRLF line endings (git-held bytes must be LF)")
        if hf_path.endswith("_copy_links.jsonl"):
            for i, line in enumerate(data.decode("utf-8").splitlines(), 1):
                rec = json.loads(line)
                records += 1
                errs = schema_errors("copy_link", rec)
                if errs:
                    problems.append(f"{rel}:{i}: schema: {errs[:2]}")
                t, c = rec.get("truncated_copy") or {}, rec.get("complete_copy") or {}
                hits = [register.match(sha256=t.get("sha256"), doc_id=t.get("doc_id"), path=t.get("raw_path")),
                        register.match(sha256=c.get("sha256"), path=c.get("raw_path"))]
                hits += [register.match(doc_id=d) for d in c.get("doc_ids") or []]
                if any(hits) or register.deep_match(rec):
                    problems.append(f"{rel}:{i}: matches the restricted register")
        elif register.match_text(data.decode("utf-8")):
            problems.append(f"{rel}: matches the restricted register")
        entries.append({"path": hf_path, "sha256": sha(data), "bytes": len(data), "source": str(src)})
    if not records:
        problems.append("no copy-link records")
    paths = [e["path"] for e in entries]
    problems += absence_problems(paths, parent_tree, [])
    summary = {"record_kind": "v3_streamA_hf_upload_plan", "repo": REPO_ID, "repo_type": "dataset", "branch": BRANCH,
               "parent_revision": PARENT, "batch_id": BATCH_ID, "dry_run": True, "additions_only": True,
               "stem": stem, "copy_link_records": records,
               "restricted_register_sha256": sha(reg_bytes), "files": len(entries),
               "bytes": sum(e["bytes"] for e in entries),
               "paths": {e["path"]: {"sha256": e["sha256"], "bytes": e["bytes"],
                                     "git_path": "legal_knowledge/audit_work/V3-STREAM-A/" + cfg["files"][e["path"]]}
                         for e in entries},
               "existing_files_changed": 0,
               "parent_tree": {"kind": a.parent_tree_kind, "paths": len(parent_tree), "sha256": sha(tree_bytes)},
               "v1_records": None, "metadata_record_updates": 0, "unchanged_paths_not_resent": 0,
               "updates_sha256": sha(b""), "problems": problems}
    return entries, summary, []


def physical_entries(entries: list[dict], gdir: str, transport: list[dict]) -> list[dict]:
    """The files that physically travel for a receipts-via-transport batch: every logical generation file except the
    receipts (sorted), then the transport files (archive, receipt list, transport manifest)."""
    gen = [e for e in entries if not (e["path"].startswith(gdir) and e["path"][len(gdir):].startswith(RECEIPT_REL))]
    return sorted(gen, key=lambda e: e["path"]) + sorted(transport, key=lambda e: e["path"])


def manifest_bytes(entries: list[dict]) -> bytes:
    return "".join(f"{e['sha256']}\t{e['bytes']}\t{e['path']}\n" for e in entries).encode("utf-8")


def updates_bytes(updates: list[dict]) -> bytes:
    return "".join(f"{u['old_sha256']}\t{u['sha256']}\t{u['path']}\n" for u in updates).encode("utf-8")


def load_updates() -> dict[str, dict]:
    if not UPDATES.is_file():
        return {}
    out = {}
    for line in UPDATES.read_text(encoding="utf-8").splitlines():
        o, h, p = line.split("\t")
        out[p] = {"old_sha256": o, "sha256": h}
    return out


def cmd_plan(a) -> int:
    if BATCHES[BATCH_ID].get("additions_only"):
        entries, summary, updates = plan_additions(a)
    elif BATCHES[BATCH_ID].get("generation_only"):
        if not a.stage_b:
            raise SystemExit(f"plan --batch {BATCH_ID} needs --stage-b")
        entries, summary, updates = plan_generation(a)
    else:
        missing = [k for k in ("stage_b", "v1_b", "v1_a", "canonical_manifest", "canonical_raw_manifest", "cas")
                   if not getattr(a, k)]
        if missing:
            raise SystemExit(f"plan --batch {BATCH_ID} needs --{', --'.join(m.replace('_', '-') for m in missing)}")
        entries, summary, updates = plan(a)
    mb = manifest_bytes(entries)
    ub = updates_bytes(updates)
    summary["manifest_sha256"] = sha(mb)
    pb = (json.dumps(summary, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    if a.check:
        ok = MANIFEST.read_bytes() == mb and PLAN.read_bytes() == pb and (
            not updates and not UPDATES.is_file() or UPDATES.is_file() and UPDATES.read_bytes() == ub)
        print(json.dumps({"check": "OK" if ok else "DIFFERS", "problems": summary["problems"][:10]}))
        return 0 if ok and not summary["problems"] else 1
    MANIFEST.write_bytes(mb)
    PLAN.write_bytes(pb)
    if updates:
        UPDATES.write_bytes(ub)
    sources = {e["path"]: e["source"] for e in entries}      # local paths stay in the work dir, never in git
    Path(a.work).mkdir(parents=True, exist_ok=True)
    (Path(a.work) / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "problems"} | {"problems": summary["problems"][:20]}, indent=1))
    return 1 if summary["problems"] else 0


# ===================================================================================== upload

def load_manifest(path: Path | None = None) -> list[dict]:
    out = []
    for line in (path or MANIFEST).read_text(encoding="utf-8").splitlines():
        h, b, p = line.split("\t")
        out.append({"sha256": h, "bytes": int(b), "path": p})
    return out


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def cmd_upload(a) -> int:
    plan_ = json.loads(PLAN.read_text(encoding="utf-8"))
    if plan_["problems"]:
        raise SystemExit("the plan has problems; refusing")
    entries = load_manifest()
    if sha(MANIFEST.read_bytes()) != plan_["manifest_sha256"]:
        raise SystemExit("manifest does not hash to the plan")
    if BATCHES[BATCH_ID].get("withdrawn"):
        raise SystemExit(f"batch {BATCH_ID} is withdrawn ({BATCHES[BATCH_ID]['withdrawn']}); refusing")
    sources = json.loads((Path(a.work) / "sources.json").read_text(encoding="utf-8"))
    transport = None
    if BATCHES[BATCH_ID].get("receipts_via_transport"):
        # receipts never travel loose: upload the physical list (non-receipt files + the transport archive and lists)
        if (plan_.get("parent_tree") or {}).get("kind") != "live":
            raise SystemExit("the plan's parent tree is not a live `tree` listing; re-plan with --parent-tree-kind live")
        # run as a script under `python -I`, this folder is not on sys.path, and hf_receipts_transport imports this
        # module by name: alias the running module so it sees this run's selected batch, not a fresh default copy
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        sys.modules.setdefault("hf_branch_write", sys.modules[__name__])
        import hf_receipts_transport as hrt
        if not BATCHES[BATCH_ID].get("generation_only"):
            raise SystemExit("transport upload through this command is for generation-only batches")
        transport, tfiles = hrt._transport_files(a)
        if not PHYSICAL.is_file() or sha(PHYSICAL.read_bytes()) != transport.get("physical_manifest_sha256"):
            raise SystemExit("physical upload list missing or not the one the transport manifest records")
        entries = load_manifest(PHYSICAL)
        sources = {**sources, **{p: str(f) for p, f in tfiles.items()}}
    if BATCHES[BATCH_ID].get("additions_only") and (plan_.get("parent_tree") or {}).get("kind") != "live":
        raise SystemExit("the plan's parent tree is not a live `tree` listing; re-plan with --parent-tree-kind live")
    for e in entries:                                      # hash before upload
        if sha_file(Path(sources[e["path"]])) != e["sha256"]:
            raise SystemExit(f"{e['path']}: source bytes changed since the plan")
    ipv4_only()                                            # every local precondition holds; only now touch the network
    from huggingface_hub import CommitOperationAdd, HfApi
    api = HfApi()
    rec = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.is_file() else {
        "record_kind": "v3_streamA_hf_write_record", "repo": REPO_ID, "repo_type": "dataset", "branch": BRANCH,
        "batch_id": BATCH_ID, "parent_revision": PARENT, "manifest_sha256": plan_["manifest_sha256"],
        "updates_sha256": plan_.get("updates_sha256"), "commits": [], "final_revision": None,
        "network": "process-scoped IPv4 resolution; xet transfer disabled in this process", "verification": None}
    if rec["manifest_sha256"] != plan_["manifest_sha256"]:
        raise SystemExit("the write record belongs to another manifest")
    if api.dataset_info(REPO_ID, revision="main").sha != MAIN_REV:
        raise SystemExit("main has moved; refusing")
    branches = {b.name: b.target_commit for b in api.list_repo_refs(REPO_ID, repo_type="dataset").branches}
    if BRANCH not in branches:
        if rec["commits"] or not BATCHES[BATCH_ID]["create_branch"]:
            raise SystemExit("record lists commits but the branch is gone")
        api.create_branch(REPO_ID, repo_type="dataset", branch=BRANCH, revision=PARENT)
        head = PARENT
        rec["branch_created"] = {"from": PARENT, "at": now()}
    else:
        head = branches[BRANCH]
        expect = rec["commits"][-1]["commit"] if rec["commits"] else PARENT
        if head != expect:
            raise SystemExit(f"branch head {head[:12]} is not the recorded head {expect[:12]}; refusing")
    start = sum(c["files"] for c in rec["commits"])   # parts are contiguous slices of the sorted manifest
    existing = set(api.list_repo_files(REPO_ID, repo_type="dataset", revision=head))
    todo = entries[start:]
    updates = load_updates()
    if sha(updates_bytes([{"path": p, **u} for p, u in sorted(updates.items())])) != plan_.get("updates_sha256", sha(b"")):
        raise SystemExit("update list does not hash to the plan")
    clash = [e["path"] for e in todo if e["path"] in existing and e["path"] not in updates]
    missing = [p for p in updates if p not in existing and p in {e["path"] for e in todo}]
    if missing:
        raise SystemExit(f"{len(missing)} listed metadata updates are not on the branch (first: {missing[0]}); refusing")
    if clash:
        raise SystemExit(f"{len(clash)} paths already exist on the branch (first: {clash[0]}); refusing")
    for i in range(0, len(todo), BATCH_FILES):
        chunk = todo[i:i + BATCH_FILES]
        n = len(rec["commits"]) + 1
        ops = [CommitOperationAdd(path_in_repo=e["path"], path_or_fileobj=sources[e["path"]]) for e in chunk]
        nu = sum(1 for e in chunk if e["path"] in updates)
        if BATCHES[BATCH_ID].get("additions_only"):
            msg = (f"V3 Stream A ({BATCH_ID}): add {len(chunk)} new manifest-additions files "
                   f"({BATCHES[BATCH_ID]['stem']}_copy_links.jsonl and its batch note)")
            desc = ("Parent " + PARENT + " on branch stream-a-mkr2. New paths only; nothing replaced or deleted. Copy "
                    f"links: {plan_['copy_link_records']} truncated-at-source originals linked (never merged) to verified "
                    "complete copies already in the corpus; no identity, hash, record or provenance changed. Upload "
                    f"manifest sha256 {plan_['manifest_sha256']} held in GitHub "
                    "(legal_knowledge/audit_work/V3-STREAM-A/RECOVERY/). T0_RESEARCH_ONLY; nothing released.")
        elif transport is not None:
            msg = (f"V3 Stream A ({BATCH_ID}) part {n}: add {len(chunk)} new files (successor generation "
                   f"{plan_['corpus_generation_id']}; receipts in the transport archive)")
            what = BATCHES[BATCH_ID].get("commit_description") or (
                "WP-2 successor producer generation (F-1C: page-rederive derivatives at their own-sha path).")
            desc = ("Parent " + PARENT + " on branch stream-a-mkr2. New paths only; nothing replaced. " + what + " "
                    "Contract 2.1 unchanged; receipts travel as one deterministic archive (sha256 "
                    + transport["archive_sha256"] + "). "
                    f"Logical manifest sha256 {plan_['manifest_sha256']} and physical list held in GitHub "
                    f"(legal_knowledge/audit_work/V3-STREAM-A/{BATCHES[BATCH_ID].get('dir') or 'P2'}/). "
                    "T0_RESEARCH_ONLY; nothing released.")
        else:
            msg = (f"V3 Stream A ({BATCH_ID}) part {n}: add {len(chunk) - nu} new files, correct {nu} v1 metadata records "
                   f"(generation {plan_['corpus_generation_id']}, v1 records and manifest additions)")
            desc = ("Parent " + PARENT + " on branch stream-a-mkr2. New paths, plus in-place versioned corrections of v1 "
                    "metadata records an earlier batch added (listed with old and new sha256 in GitHub). Why: MKR-2 admission inputs "
                    "(contract 2.1 producer generation and canonical v1 records) for revision-pinned building and "
                    f"verification. Upload manifest sha256 {plan_['manifest_sha256']} held in GitHub "
                    "(legal_knowledge/audit_work/V3-STREAM-A/P2/HF_UPLOAD_MANIFEST.tsv). T0_RESEARCH_ONLY; nothing released.")
        info = api.create_commit(REPO_ID, repo_type="dataset", operations=ops, commit_message=msg,
                                 commit_description=desc, revision=BRANCH, parent_commit=head)
        new = info.oid
        rec["commits"].append({"part": n, "commit": new, "parent": head, "files": len(chunk),
                               "bytes": sum(e["bytes"] for e in chunk),
                               "paths_first_last": [chunk[0]["path"], chunk[-1]["path"]], "at": now()})
        head = new
        RECORD.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"part": n, "commit": new, "files": len(chunk)}), flush=True)
    rec["final_revision"] = head
    if transport is not None:
        rec["transport"] = {"archive_path": transport["archive_path"], "archive_sha256": transport["archive_sha256"],
                            "receipt_count": transport["receipt_count"], "loose_receipts_on_branch": 0,
                            "physical_manifest_sha256": transport["physical_manifest_sha256"]}
    rec["main_unchanged_after_upload"] = api.dataset_info(REPO_ID, revision="main").sha == MAIN_REV
    RECORD.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"final_revision": head, "main_unchanged": rec["main_unchanged_after_upload"]}))
    return 0 if rec["main_unchanged_after_upload"] else 1


# ===================================================================================== verify

def cmd_verify(a) -> int:
    if BATCHES[BATCH_ID].get("receipts_via_transport"):
        raise SystemExit(f"batch {BATCH_ID}: verify with hf_receipts_transport.py verify (receipts travel in the archive)")
    ipv4_only()
    from concurrent.futures import ThreadPoolExecutor
    from huggingface_hub import HfApi, hf_hub_download
    rec = json.loads(RECORD.read_text(encoding="utf-8"))
    rev = rec["final_revision"]
    if not rev:
        raise SystemExit("no final revision recorded")
    root = Path(a.download_root)
    if root.exists() and any(root.iterdir()) and not a.resume:
        raise SystemExit("download root must be a fresh, empty directory (or --resume a verify run's own root)")
    root.mkdir(parents=True, exist_ok=True)
    entries = load_manifest()
    if sha(MANIFEST.read_bytes()) != rec["manifest_sha256"]:
        raise SystemExit("manifest does not hash to the write record")

    def one(e):
        local = root / e["path"]
        if a.resume and local.is_file():
            return e["path"], sha_file(local) == e["sha256"] and local.stat().st_size == e["bytes"]
        for attempt in range(5):
            try:
                p = Path(hf_hub_download(REPO_ID, e["path"], repo_type="dataset", revision=rev, local_dir=root))
                b = p.stat().st_size
                return e["path"], sha_file(p) == e["sha256"] and b == e["bytes"]
            except Exception as exc:   # noqa: BLE001 - retried, then reported
                err = type(exc).__name__
        return e["path"], f"DOWNLOAD_FAILED:{err}"
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(one, entries))
    bad = [(p, r) for p, r in res if r is not True]
    # nothing of the parent revision replaced or deleted: every parent path present with its blob id
    api = HfApi()
    cached = json.loads(Path(a.parent_tree).read_text(encoding="utf-8"))
    cached = {p: e["blob_id"] for p, e in cached.items() if isinstance(e, dict) and "blob_id" in e}

    def live(r):
        return {i.path: i.blob_id for i in api.list_repo_tree(REPO_ID, repo_type="dataset", revision=r, recursive=True)
                if getattr(i, "blob_id", None) is not None}
    parent_tree, now_tree = live(PARENT), live(rev)
    cache_disagrees = sorted(p for p, b in cached.items() if parent_tree.get(p) != b)
    manifest_paths = {e["path"] for e in entries}
    updates = load_updates()
    if sha(updates_bytes([{"path": p, **u} for p, u in sorted(updates.items())])) != rec.get("updates_sha256", sha(b"")):
        raise SystemExit("update list does not hash to the write record")
    changed_all = sorted(p for p, b in parent_tree.items() if now_tree.get(p) != b)
    replaced = sorted(p for p in changed_all if p in updates and p in now_tree)
    changed = [p for p in changed_all if p not in updates]
    added = set(now_tree) - set(parent_tree)
    # huggingface_hub appends LFS rules for uploaded binaries to the attributes file. That one change is accepted only
    # if it is append-only and every appended line is an LFS rule for a path in this upload's manifest.
    attr = "." + "gitattributes"
    ga = None
    if attr in changed:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            o_ = Path(hf_hub_download(REPO_ID, attr, repo_type="dataset", revision=PARENT, local_dir=td + "/o")).read_bytes()
            n_ = Path(hf_hub_download(REPO_ID, attr, repo_type="dataset", revision=rev, local_dir=td + "/n")).read_bytes()
        app = n_[len(o_):].decode("utf-8").splitlines() if n_.startswith(o_) else None
        lines = [ln for ln in (app or []) if ln.strip()]
        ok = app is not None and all(ln.endswith("filter=lfs diff=lfs merge=lfs -text") and ln.split()[0] in manifest_paths
                                     for ln in lines)
        ga = {"append_only": app is not None, "lines_appended": len(lines), "all_lfs_rules_for_manifest_paths": ok,
              "parent_sha256": sha(o_), "new_sha256": sha(n_)}
        if ok:
            changed.remove(attr)
    rec["verification"] = {
        "at": now(), "revision": rev, "method": "fresh-directory download of every manifest path at the pinned "
        "revision, sha256 and size compared with the manifest held in git; full tree listing compared with the parent"
        + (" (resumed: files already downloaded into this verify run's fresh root were re-hashed, the rest downloaded)" if a.resume else ""),
        "files": len(entries), "bytes": sum(e["bytes"] for e in entries), "mismatched_or_failed": len(bad),
        "first_failures": bad[:10], "parent_paths": len(parent_tree), "parent_paths_changed_or_missing": len(changed),
        "first_changed": changed[:5], "paths_added": len(added),
        "added_equals_manifest": added == manifest_paths - set(updates),
        "metadata_records_replaced": len(replaced), "replaced_equals_update_list": set(replaced) == set(updates),
        "parent_tree_source": "live listing at the parent revision", "cached_parent_tree_paths": len(cached),
        "cached_parent_tree_disagrees_with_live": len(cache_disagrees), "attributes_file_change": ga,
        "main_revision": api.dataset_info(REPO_ID, revision="main").sha,
        "all_ok": not bad and not changed and added == manifest_paths - set(updates) and set(replaced) == set(updates)}
    rec["verification"]["main_unchanged"] = rec["verification"]["main_revision"] == MAIN_REV
    rec["verification"]["all_ok"] = rec["verification"]["all_ok"] and rec["verification"]["main_unchanged"]
    RECORD.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in rec["verification"].items() if k not in ("first_failures", "first_changed")}, indent=1))
    return 0 if rec["verification"]["all_ok"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    for k in ("repo", "parent-tree", "work"):
        p.add_argument(f"--{k}", required=True)
    for k in ("stage-b", "v1-b", "v1-a", "canonical-manifest", "canonical-raw-manifest"):  # required by batch kind
        p.add_argument(f"--{k}")
    p.add_argument("--cas", action="append")
    p.add_argument("--parent-tree-kind", choices=PARENT_TREE_KINDS,
                   help="generation-only batches (required): live = written by `tree`; provided = any other listing")
    p.add_argument("--check", action="store_true")
    u = sub.add_parser("upload")
    u.add_argument("--work", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--work", required=True)
    v.add_argument("--download-root", required=True)
    v.add_argument("--parent-tree", required=True)
    v.add_argument("--resume", action="store_true")
    t = sub.add_parser("tree", help="write the live tree listing of the batch's parent revision (plan --parent-tree)")
    t.add_argument("--out", required=True)
    c = sub.add_parser("carried", help="compare the live trees of the parent batch's final revision and the batch parent")
    for s in (p, u, v, t, c):
        s.add_argument("--batch", default="v3a_2026-12-06", choices=sorted(BATCHES))
    a = ap.parse_args(argv)
    select_batch(a.batch, need_carried=a.cmd != "carried")
    return {"plan": cmd_plan, "upload": cmd_upload, "verify": cmd_verify, "tree": cmd_tree, "carried": cmd_carried}[a.cmd](a)


def cmd_carried(a) -> int:
    """Read-only on Hugging Face: writes the batch's git-held carried-tree record."""
    cfg = BATCHES[BATCH_ID]
    if not cfg.get("carried_record"):
        raise SystemExit(f"batch {BATCH_ID} needs no carried-tree record")
    prev = cfg["parent_batch"]
    start = json.loads((batch_dir(prev) / f"HF_WRITE_RECORD{BATCHES[prev]['suffix']}.json").read_text(encoding="utf-8"))["final_revision"]
    ipv4_only()
    import tempfile

    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi()
    heads = {b.name: b.target_commit for b in api.list_repo_refs(REPO_ID, repo_type="dataset").branches}
    if heads.get(BRANCH) != PARENT:
        raise SystemExit(f"branch head is {heads.get(BRANCH)}, not the batch's parent {PARENT}")

    def live(rev):
        return {i.path: i.blob_id for i in api.list_repo_tree(REPO_ID, repo_type="dataset", revision=rev, recursive=True)
                if getattr(i, "blob_id", None) is not None}
    old, new = live(start), live(PARENT)
    with tempfile.TemporaryDirectory() as td:
        o, n = (Path(hf_hub_download(REPO_ID, ATTRIBUTES, repo_type="dataset", revision=r, local_dir=f"{td}/{k}")).read_bytes()
                for k, r in (("o", start), ("n", PARENT)))
    rec = {"record_kind": "hf_carried_tree", "repo": REPO_ID, "branch": BRANCH, "from": start, "to": PARENT,
           "paths_from": len(old), "paths_to": len(new), "paths_added": len(set(new) - set(old)),
           "changed_or_missing": sorted(p for p, b in old.items() if new.get(p) != b and p != ATTRIBUTES),
           "attributes_append_only": n.startswith(o), "main": heads["main"], "at": now()}
    f = AUDIT / cfg["carried_record"]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(rec, indent=1))
    return 1 if carried_problems(rec, start, PARENT) else 0


def cmd_tree(a) -> int:
    ipv4_only()
    from huggingface_hub import HfApi
    tree = {i.path: {"blob_id": i.blob_id, "size": i.size}
            for i in HfApi().list_repo_tree(REPO_ID, repo_type="dataset", revision=PARENT, recursive=True)
            if getattr(i, "blob_id", None) is not None}
    Path(a.out).write_text(json.dumps(tree, sort_keys=True), encoding="utf-8")
    print(json.dumps({"revision": PARENT, "paths": len(tree)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
