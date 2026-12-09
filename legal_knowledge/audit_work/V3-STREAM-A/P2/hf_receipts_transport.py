"""V3 Stream A: archive-based transport of an oversized receipt population (owner decision 2026-12-07, option 1).

Hugging Face allows at most 10,000 files per folder. Contract 2.1 requires every receipt artefact at the flat path
`registers/receipts/<sha256>.json` of the producer generation. When a generation holds more receipts than one HF
folder allows, the receipts travel as ONE deterministic archive. This is a transport and storage adaptation only:
the contract, the canonical receipt paths, the generation identity, receipt bytes, hashes, inventories and admission
semantics are unchanged. A reader materialises the exact contract layout in a clean staging directory, fail closed,
and the unchanged strict validator then runs on that reconstruction.

Archive format (stable, documented, rebuildable from the staged receipts):
  POSIX ustar, uncompressed; one regular-file member per receipt, sorted by member name; member name = the canonical
  generation-relative path `registers/receipts/<sha256>.json`; mode 0644; uid 0, gid 0; uname and gname empty;
  mtime 0; no directory, link, device or extended (PAX/GNU) members; tarfile's default record padding.

Git-held transport manifest (authority for the archive): HF_TRANSPORT_<batch>.json (archive HF path, sha256, size,
format, receipt count, sha256 of the receipt list) and HF_TRANSPORT_RECEIPTS_<batch>.tsv (sha256, bytes, canonical
HF path for every receipt). Copies of both travel next to the archive.

Commands (each re-runnable):
  build    --batch B --stage <route B stage> --work <dir>     build the archive twice, compare, write the manifests
  upload   --batch B --work <dir>       one commit on the branch, parent = the recorded head: the archive, its
                                         manifests, and every non-receipt manifest file not yet sent. Loose receipts
                                         already on the branch stay: a redundant partial transport copy.
  verify   --batch B --work <dir> --download-root <fresh dir> --recon <fresh dir> [--resume]
                                         re-download at the final revision, verify every physical file, the tree
                                         delta against the parent, then materialise and verify every logical file.
The materialiser (`materialise`) and the archive reader (`read_archive`) are importable and tested
(test_hf_receipts_transport.py).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hf_branch_write as hbw  # noqa: E402

_KBUILD = HERE.parents[3] / "app" / "kbuild"
if str(_KBUILD) not in sys.path:
    sys.path.insert(0, str(_KBUILD))
from mimamsa_kbuild.receipts_transport import tar_envelope_reason  # noqa: E402  (V3A-15 envelope verifier)

RECEIPT_NAME = re.compile(r"registers/receipts/([0-9a-f]{64})\.json")
TRANSPORT_ROOT = "legal_knowledge/producer_generations_transport/"
FORMAT = ("POSIX ustar, uncompressed; one regular-file member per receipt sorted by name; member name = canonical "
          "generation-relative path registers/receipts/<sha256>.json; mode 0644; uid 0; gid 0; uname/gname empty; "
          "mtime 0; no directory, link, device or PAX/GNU members; default record padding")
LOOSE_STATUS = "REDUNDANT_PARTIAL_TRANSPORT_COPY"


class TransportError(Exception):
    """Any reason to refuse the archive or the reconstruction (fail closed)."""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ===================================================================================== archive

def build_archive(receipts: dict[str, bytes]) -> bytes:
    """receipts: canonical generation-relative path -> bytes. Deterministic for the same input."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name in sorted(receipts):
            m = RECEIPT_NAME.fullmatch(name)
            data = receipts[name]
            if not m or sha(data) != m.group(1):
                raise TransportError(f"{name}: not a canonical receipt path for its bytes")
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime = len(data), 0o644, 0, 0, "", "", 0
            ti.type = tarfile.REGTYPE
            tf.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def read_archive(archive: bytes, expected: dict[str, str], archive_sha256: str | None = None) -> dict[str, bytes]:
    """Fail-closed reader. expected: canonical path -> sha256 (the git-held receipt list). Returns path -> bytes.
    Refuses: archive hash mismatch, non-regular or non-normalised members, unsafe or non-canonical names, duplicates,
    content not hashing to its name or to the list, missing or extra receipts, members out of order."""
    if archive_sha256 is not None and sha(archive) != archive_sha256:
        raise TransportError("archive sha256 differs from the transport manifest")
    out: dict[str, bytes] = {}
    prev = None
    try:
        tf = tarfile.open(fileobj=io.BytesIO(archive), mode="r:")
    except tarfile.TarError as exc:
        raise TransportError(f"not a readable uncompressed tar: {exc}") from None
    with tf:
        for ti in tf:
            name = ti.name
            if not ti.isreg() or ti.type != tarfile.REGTYPE:
                raise TransportError(f"{name!r}: not a regular-file member")
            if ti.pax_headers:
                raise TransportError(f"{name!r}: extended header present")
            m = RECEIPT_NAME.fullmatch(name)
            if not m:
                raise TransportError(f"{name!r}: unsafe or non-canonical member name")
            if (ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime) != (0o644, 0, 0, "", "", 0):
                raise TransportError(f"{name}: member metadata is not normalised")
            if name in out:
                raise TransportError(f"{name}: duplicate member")
            if prev is not None and name <= prev:
                raise TransportError(f"{name}: members are not in sorted order")
            prev = name
            fh = tf.extractfile(ti)
            data = fh.read() if fh is not None else b""
            if len(data) != ti.size:
                raise TransportError(f"{name}: truncated member")
            if sha(data) != m.group(1):
                raise TransportError(f"{name}: content does not hash to its name (corrupted)")
            if name not in expected:
                raise TransportError(f"{name}: extra receipt not in the transport manifest")
            if expected[name] != m.group(1):
                raise TransportError(f"{name}: transport manifest hash conflicts with the name")
            out[name] = data
    missing = sorted(set(expected) - set(out))
    if missing:
        raise TransportError(f"{len(missing)} receipts missing from the archive (first: {missing[0]})")
    # V3A-15: the member checks above cannot see the envelope (tarfile accepts a missing terminator, trailing bytes,
    # GNU headers); the canonical ustar verifier shared with kbuild runs last, so the member-level reasons stay specific
    reason, detail, _members = tar_envelope_reason(archive)
    if reason is not None:
        raise TransportError(f"{reason}: {detail}")
    return out


# ===================================================================================== materialise

def stage_path(rel: str, exchange_names: set[str]) -> str:
    """Generation-relative HF path -> route B stage path (exchange files live under exchange/ in the stage)."""
    return "exchange/" + rel if rel in exchange_names else rel


def materialise(loose: dict[str, Path], archive: bytes, receipts_expected: dict[str, str], archive_sha256: str,
                logical: dict[str, str], out: Path) -> dict:
    """Reconstruct the exact Contract 2.1 stage layout in a clean directory.

    loose: generation-relative path -> downloaded file, for every generation file physically on HF (non-receipt
    files and the loose partial receipts). logical: generation-relative path -> sha256 for the whole generation (the
    git-held upload manifest). Every logical file must come out exactly once with its manifest hash; loose receipts
    must equal their archived bytes; nothing outside the logical set may appear."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise TransportError("reconstruction directory is not clean")
    out.mkdir(parents=True, exist_ok=True)
    root = out.resolve()
    receipts = read_archive(archive, receipts_expected, archive_sha256)
    if set(receipts) - set(logical) or {p for p in logical if RECEIPT_NAME.fullmatch(p)} != set(receipts):
        raise TransportError("archived receipt set differs from the logical manifest's receipt set")
    for p, h in receipts_expected.items():
        if logical.get(p) != h:
            raise TransportError(f"{p}: transport manifest and logical manifest disagree")
    gen = json.loads(loose["GENERATION.json"].read_bytes()) if "GENERATION.json" in loose else None
    if gen is None:
        raise TransportError("GENERATION.json is not among the downloaded files")
    exchange_names = {f["path"] for f in gen["files"]} | {"GENERATION.json"}
    loose_receipts_checked = 0
    written: dict[str, str] = {}
    for rel, src in sorted(loose.items()):
        if rel not in logical:
            raise TransportError(f"{rel}: downloaded generation file not in the logical manifest (extra)")
        data = src.read_bytes()
        if RECEIPT_NAME.fullmatch(rel):
            if data != receipts[rel]:
                raise TransportError(f"{rel}: loose copy differs from the archived receipt")
            loose_receipts_checked += 1
            continue                                   # the archive is the source for every receipt
        if sha(data) != logical[rel]:
            raise TransportError(f"{rel}: downloaded bytes differ from the logical manifest")
        written[rel] = data
    for rel, data in receipts.items():
        written[rel] = data
    missing = sorted(set(logical) - set(written))
    if missing:
        raise TransportError(f"{len(missing)} logical files cannot be reconstructed (first: {missing[0]})")
    for rel, data in sorted(written.items()):
        dest = (root / stage_path(rel, exchange_names)).resolve()
        if root not in dest.parents:
            raise TransportError(f"{rel}: unsafe reconstruction path")
        if dest.exists():
            raise TransportError(f"{rel}: written twice")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    # re-read what is on disk: exactly the logical set, each with its manifest hash
    on_disk = {}
    for f in root.rglob("*"):
        if f.is_file():
            on_disk[f.relative_to(root).as_posix()] = sha(f.read_bytes())
    want = {stage_path(rel, exchange_names): h for rel, h in logical.items()}
    if on_disk != want:
        bad = sorted(set(on_disk) ^ set(want)) or sorted(p for p in want if on_disk.get(p) != want[p])
        raise TransportError(f"reconstruction differs from the logical manifest (first: {bad[0]})")
    sums = "".join(f"{h}  {p}\n" for p, h in sorted(want.items()))
    (root / "SHA256SUMS").write_text(sums, encoding="utf-8")
    return {"logical_files": len(want), "receipts_from_archive": len(receipts),
            "loose_receipts_compared_identical": loose_receipts_checked, "sha256sums_sha256": sha(sums.encode())}


# ===================================================================================== commands

def paths_for(batch: str) -> tuple[Path, Path]:
    s, d = hbw.BATCHES[batch]["suffix"], hbw.batch_dir(batch)
    return d / f"HF_TRANSPORT{s}.json", d / f"HF_TRANSPORT_RECEIPTS{s}.tsv"


def generation_only() -> bool:
    return bool(hbw.BATCHES[hbw.BATCH_ID].get("generation_only"))


def logical_generation(plan: dict) -> dict[str, str]:
    gdir = plan["generation_dir"]
    return {e["path"][len(gdir):]: e["sha256"] for e in hbw.load_manifest() if e["path"].startswith(gdir)}


def cmd_build(a) -> int:
    plan = json.loads(hbw.PLAN.read_text(encoding="utf-8"))
    logical = logical_generation(plan)
    stage = Path(a.stage)
    receipts = {}
    for rel, h in logical.items():
        if RECEIPT_NAME.fullmatch(rel):
            data = (stage / rel).read_bytes()
            if sha(data) != h:
                raise TransportError(f"{rel}: staged receipt differs from the logical manifest")
            receipts[rel] = data
    arc = build_archive(receipts)
    if build_archive(dict(reversed(list(receipts.items())))) != arc:
        raise TransportError("archive build is not deterministic")
    expected = {rel: sha(d) for rel, d in receipts.items()}
    read_archive(arc, expected, sha(arc))                          # the reader accepts what was built
    gdir, gid = plan["generation_dir"], plan["corpus_generation_id"]
    tdir = f"{TRANSPORT_ROOT}{gid}/"
    tsv = "".join(f"{expected[r]}\t{len(receipts[r])}\t{gdir}{r}\n" for r in sorted(receipts)).encode("utf-8")
    man = {"record_kind": "v3_streamA_hf_receipts_transport", "batch_id": hbw.BATCH_ID, "corpus_generation_id": gid,
           "generation_dir": gdir, "reason": "Hugging Face allows at most 10,000 files per folder; contract 2.1 "
           "requires the flat registers/receipts/ folder; the generation has more receipts than one folder allows",
           "contract_unchanged": True, "archive_path": tdir + "registers_receipts.tar", "archive_sha256": sha(arc),
           "archive_bytes": len(arc), "format": FORMAT, "receipt_count": len(receipts),
           "receipt_list_path": tdir + "HF_TRANSPORT_RECEIPTS.tsv", "receipt_list_sha256": sha(tsv),
           "logical_manifest_sha256": plan["manifest_sha256"],
           "loose_receipts": {"status": LOOSE_STATUS, "note": "receipts sent as loose files by the batch's parts "
                              "before the folder limit was reached; byte-identical copies, not a separate receipt "
                              "population; the archive is the transport source for every receipt"}}
    jp, tp = paths_for(hbw.BATCH_ID)
    phys = dry = None
    if generation_only():
        # nothing was ever sent loose: the physical upload is the non-receipt files plus the three transport files
        man["loose_receipts"] = {"status": "NONE", "count": 0, "note": "generation-only batch planned with the "
                                 "transport from the start; no receipt travels as a loose file"}
        base = [{"path": man["archive_path"], "sha256": sha(arc), "bytes": len(arc)},
                {"path": man["receipt_list_path"], "sha256": sha(tsv), "bytes": len(tsv)}]
        entries = hbw.load_manifest()
        # the transport manifest cannot hold the hash of a list that contains the manifest itself: it records the
        # hash of the physical list without its own entry, and the list is then completed with the manifest's bytes
        pre = hbw.physical_entries(entries, gdir, base)
        man["physical_list"] = {"path_in_git": hbw.PHYSICAL.name, "files_excluding_this_manifest": len(pre),
                                "sha256_excluding_this_manifest": sha(hbw.manifest_bytes(pre)),
                                "note": "every file that travels: the non-receipt generation files, the archive, the "
                                        "receipt list and this manifest"}
        mb = (json.dumps(man, indent=1) + "\n").encode("utf-8")
        phys = hbw.physical_entries(entries, gdir, base + [{"path": tdir + "HF_TRANSPORT.json", "sha256": sha(mb),
                                                            "bytes": len(mb)}])
        pb = hbw.manifest_bytes(phys)
        dry = dry_run_summary(plan, man, entries, phys, pb)
    else:
        mb = (json.dumps(man, indent=1) + "\n").encode("utf-8")
    jp.write_bytes(mb)
    tp.write_bytes(tsv)
    if phys is not None:
        hbw.PHYSICAL.write_bytes(pb)
        dp = hbw.batch_dir(hbw.BATCH_ID) / f"HF_UPLOAD_DRYRUN{hbw.BATCHES[hbw.BATCH_ID]['suffix']}.json"
        dp.write_text(json.dumps(dry, indent=1) + "\n", encoding="utf-8", newline="\n")
    w = Path(a.work)
    (w / "transport").mkdir(parents=True, exist_ok=True)
    (w / "transport/registers_receipts.tar").write_bytes(arc)
    out = {k: man[k] for k in ("archive_sha256", "archive_bytes", "receipt_count", "receipt_list_sha256")}
    if dry is not None:
        out["dry_run"] = dry["totals"]
    print(json.dumps(out, indent=1))
    return 0


def dry_run_summary(plan: dict, man: dict, logical: list[dict], phys: list[dict], phys_bytes: bytes) -> dict:
    """The full upload plan of a generation-only batch, written for review; nothing is sent."""
    gdir = plan["generation_dir"]
    by: dict[str, list[int]] = {}
    for e in phys:
        k = "transport" if e["path"].startswith(TRANSPORT_ROOT) else hbw.area(e["path"][len(gdir):])
        by.setdefault(k, [0, 0])
        by[k][0] += 1
        by[k][1] += e["bytes"]
    n = len(phys)
    commits = -(-n // hbw.BATCH_FILES)
    return {"record_kind": "v3_streamA_hf_upload_dry_run", "batch_id": hbw.BATCH_ID, "dry_run": True,
            "network_writes": "none; the owner performs the write after review",
            "repo": hbw.REPO_ID, "branch": hbw.BRANCH, "parent_revision": hbw.PARENT,
            "corpus_generation_id": plan["corpus_generation_id"], "generation_dir": gdir,
            "transport_dir": man["archive_path"].rsplit("/", 1)[0] + "/",
            "generation_manifest_sha256": plan["generation_manifest_sha256"],
            "parent_tree": plan["parent_tree"],
            "logical": {"manifest": hbw.MANIFEST.name, "manifest_sha256": plan["manifest_sha256"],
                        "files": len(logical), "bytes": sum(e["bytes"] for e in logical), "by_area": plan["by_area"]},
            "physical": {"manifest": hbw.PHYSICAL.name, "manifest_sha256": sha(phys_bytes), "files": n,
                         "bytes": sum(e["bytes"] for e in phys),
                         "by_area": {k: {"files": v[0], "bytes": v[1]} for k, v in sorted(by.items())}},
            "transport": {k: man[k] for k in ("archive_path", "archive_sha256", "archive_bytes", "receipt_count",
                                              "receipt_list_path", "receipt_list_sha256")},
            "commits_planned": {"files_per_commit": hbw.BATCH_FILES, "commits": commits},
            "totals": {"logical_files": len(logical), "logical_bytes": sum(e["bytes"] for e in logical),
                       "physical_files": n, "physical_bytes": sum(e["bytes"] for e in phys),
                       "receipts_in_archive": man["receipt_count"], "archive_sha256": man["archive_sha256"],
                       "commits": commits}}


def _transport_files(a) -> tuple[dict, dict[str, Path]]:
    jp, tp = paths_for(hbw.BATCH_ID)
    man = json.loads(jp.read_text(encoding="utf-8"))
    arc = Path(a.work) / "transport/registers_receipts.tar"
    if hbw.sha_file(arc) != man["archive_sha256"] or hbw.sha_file(tp) != man["receipt_list_sha256"]:
        raise TransportError("local archive or receipt list differs from the git-held transport manifest")
    tdir = man["archive_path"].rsplit("/", 1)[0] + "/"
    tfiles = {man["archive_path"]: arc, man["receipt_list_path"]: tp, tdir + "HF_TRANSPORT.json": jp}
    if generation_only():
        # the git-held physical list must be the one the manifest records, and list these exact transport bytes
        phys = hbw.load_manifest(hbw.PHYSICAL)
        pre = [e for e in phys if e["path"] != tdir + "HF_TRANSPORT.json"]
        if hbw.sha(hbw.manifest_bytes(pre)) != man["physical_list"]["sha256_excluding_this_manifest"]:
            raise TransportError("physical upload list differs from the one the transport manifest records")
        listed = {e["path"]: e["sha256"] for e in phys}
        if any(listed.get(p) != hbw.sha_file(f) for p, f in tfiles.items()):
            raise TransportError("physical upload list does not list the local transport files")
        man = {**man, "physical_manifest_sha256": hbw.sha_file(hbw.PHYSICAL)}
    return man, tfiles


def cmd_upload(a) -> int:
    if generation_only():
        raise SystemExit(f"batch {hbw.BATCH_ID}: upload with hf_branch_write.py upload (physical list, new paths only)")
    hbw.ipv4_only()
    from huggingface_hub import CommitOperationAdd, HfApi
    plan = json.loads(hbw.PLAN.read_text(encoding="utf-8"))
    rec = json.loads(hbw.RECORD.read_text(encoding="utf-8"))
    if rec["manifest_sha256"] != plan["manifest_sha256"] or hbw.sha(hbw.MANIFEST.read_bytes()) != plan["manifest_sha256"]:
        raise SystemExit("record, plan and manifest disagree")
    if rec.get("final_revision"):
        raise SystemExit("the batch already has a final revision")
    man, tfiles = _transport_files(a)
    entries = hbw.load_manifest()
    start = sum(c["files"] for c in rec["commits"])
    rest = [e for e in entries[start:] if not RECEIPT_NAME.fullmatch(e["path"][len(plan["generation_dir"]):])]
    sources = json.loads((Path(a.work) / "sources.json").read_text(encoding="utf-8"))
    for e in rest:
        if hbw.sha_file(Path(sources[e["path"]])) != e["sha256"]:
            raise SystemExit(f"{e['path']}: source bytes changed since the plan")
    api = HfApi()
    if api.dataset_info(hbw.REPO_ID, revision="main").sha != hbw.MAIN_REV:
        raise SystemExit("main has moved; refusing")
    head = {b.name: b.target_commit for b in api.list_repo_refs(hbw.REPO_ID, repo_type="dataset").branches}[hbw.BRANCH]
    if head != rec["commits"][-1]["commit"]:
        raise SystemExit(f"branch head {head[:12]} is not the recorded head; refusing")
    existing = set(api.list_repo_files(hbw.REPO_ID, repo_type="dataset", revision=head))
    clash = [p for p in [e["path"] for e in rest] + list(tfiles) if p in existing]
    if clash:
        raise SystemExit(f"{len(clash)} paths already exist on the branch (first: {clash[0]}); refusing")
    ops = [CommitOperationAdd(path_in_repo=e["path"], path_or_fileobj=sources[e["path"]]) for e in rest]
    ops += [CommitOperationAdd(path_in_repo=p, path_or_fileobj=str(f)) for p, f in sorted(tfiles.items())]
    n = len(rec["commits"]) + 1
    msg = (f"V3 Stream A ({hbw.BATCH_ID}) part {n}: receipts transport archive ({man['receipt_count']} receipts) and "
           f"{len(rest)} remaining generation files")
    desc = ("Transport adaptation, contract 2.1 unchanged: Hugging Face allows at most 10,000 files per folder, so the "
            f"generation's receipts travel as one deterministic archive ({man['archive_path']}, sha256 "
            f"{man['archive_sha256']}). Receipts sent loose by earlier parts are a redundant partial transport copy. "
            "Transport manifest held in GitHub (legal_knowledge/audit_work/V3-STREAM-A/P2/HF_TRANSPORT_*). "
            "T0_RESEARCH_ONLY; nothing released.")
    info = api.create_commit(hbw.REPO_ID, repo_type="dataset", operations=ops, commit_message=msg,
                             commit_description=desc, revision=hbw.BRANCH, parent_commit=head)
    rec["commits"].append({"part": n, "commit": info.oid, "parent": head, "files": len(ops),
                           "bytes": sum(e["bytes"] for e in rest) + sum(f.stat().st_size for f in tfiles.values()),
                           "transport": True, "logical_files_sent": len(rest), "transport_files": sorted(tfiles),
                           "at": hbw.now()})
    receipts_loose = sum(1 for e in entries[:start] if RECEIPT_NAME.fullmatch(e["path"][len(plan["generation_dir"]):]))
    rec["transport"] = {"manifest": paths_for(hbw.BATCH_ID)[0].name, "archive_path": man["archive_path"],
                        "archive_sha256": man["archive_sha256"], "receipt_count": man["receipt_count"],
                        "loose_receipts_on_branch": receipts_loose, "loose_receipts_status": LOOSE_STATUS,
                        "part7_rejected_attempt": "the first attempt at part 7 (2,500 files incl. loose receipts) was "
                        "refused by Hugging Face (10,000 files per folder); nothing from it landed"}
    rec["final_revision"] = info.oid
    rec["main_unchanged_after_upload"] = api.dataset_info(hbw.REPO_ID, revision="main").sha == hbw.MAIN_REV
    hbw.RECORD.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"part": n, "commit": info.oid, "files": len(ops), "main_unchanged": rec["main_unchanged_after_upload"]}))
    return 0 if rec["main_unchanged_after_upload"] else 1


def cmd_verify(a) -> int:
    hbw.ipv4_only()
    from concurrent.futures import ThreadPoolExecutor
    from huggingface_hub import HfApi, hf_hub_download
    plan = json.loads(hbw.PLAN.read_text(encoding="utf-8"))
    rec = json.loads(hbw.RECORD.read_text(encoding="utf-8"))
    rev = rec["final_revision"]
    if not rev or not rec.get("transport"):
        raise SystemExit("no transport final revision recorded")
    man, tfiles = _transport_files(argparse.Namespace(work=a.work))
    gdir = plan["generation_dir"]
    root = Path(a.download_root)
    if root.exists() and any(root.iterdir()) and not a.resume:
        raise SystemExit("download root must be fresh and empty (or --resume this verify run's root)")
    root.mkdir(parents=True, exist_ok=True)
    entries = hbw.load_manifest()
    is_receipt = lambda p: p.startswith(gdir) and RECEIPT_NAME.fullmatch(p[len(gdir):]) is not None  # noqa: E731
    if generation_only():
        # nothing loose, no v1 records: exactly the git-held physical list (transport files included)
        physical = hbw.load_manifest(hbw.PHYSICAL)
        unchanged_v1: list[dict] = []
    else:
        start_physical = sum(c["files"] for c in rec["commits"] if not c.get("transport"))
        sent_loose = {e["path"] for e in entries[:start_physical] if is_receipt(e["path"])}
        physical = [e for e in entries if not is_receipt(e["path"]) or e["path"] in sent_loose]
        tsums = {p: hbw.sha_file(f) for p, f in tfiles.items()}
        physical += [{"path": p, "sha256": h, "bytes": tfiles[p].stat().st_size} for p, h in sorted(tsums.items())]
        # batch-1 v1 paths this batch did not re-send (unchanged); fetched too so the v1 check reads only HF bytes
        b1 = hbw.earlier_manifest("v3a_2026-12-06")
        sent = {e["path"] for e in entries}
        unchanged_v1 = [{"path": p, "sha256": h, "bytes": None} for p, h in sorted(b1.items())
                        if p.startswith(("data/meta/", "data/text/")) and p not in sent]

    def one(e):
        local = root / e["path"]
        if a.resume and local.is_file():
            ok = hbw.sha_file(local) == e["sha256"] and (e["bytes"] is None or local.stat().st_size == e["bytes"])
            return e["path"], ok
        err = None
        for _ in range(5):
            try:
                p = Path(hf_hub_download(hbw.REPO_ID, e["path"], repo_type="dataset", revision=rev, local_dir=root))
                return e["path"], hbw.sha_file(p) == e["sha256"] and (e["bytes"] is None or p.stat().st_size == e["bytes"])
            except Exception as exc:  # noqa: BLE001
                err = type(exc).__name__
        return e["path"], f"DOWNLOAD_FAILED:{err}"
    with ThreadPoolExecutor(max_workers=a.threads) as ex:
        res = list(ex.map(one, physical + unchanged_v1))
    bad = [(p, r) for p, r in res if r is not True]
    # tree delta against the parent
    api = HfApi()

    def live(r):
        return {i.path: i.blob_id for i in api.list_repo_tree(hbw.REPO_ID, repo_type="dataset", revision=r, recursive=True)
                if getattr(i, "blob_id", None) is not None}
    parent_tree, now_tree = live(hbw.PARENT), live(rev)
    updates = hbw.load_updates()
    changed_all = sorted(p for p, b in parent_tree.items() if now_tree.get(p) != b)
    replaced = sorted(p for p in changed_all if p in updates and p in now_tree)
    changed = [p for p in changed_all if p not in updates]
    attr = "." + "gitattributes"
    phys_paths = {e["path"] for e in physical}
    ga = None
    if attr in changed:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            o_ = Path(hf_hub_download(hbw.REPO_ID, attr, repo_type="dataset", revision=hbw.PARENT, local_dir=td + "/o")).read_bytes()
            n_ = Path(hf_hub_download(hbw.REPO_ID, attr, repo_type="dataset", revision=rev, local_dir=td + "/n")).read_bytes()
        app = n_[len(o_):].decode("utf-8").splitlines() if n_.startswith(o_) else None
        lines = [ln for ln in (app or []) if ln.strip()]
        ok = app is not None and all(ln.endswith("filter=lfs diff=lfs merge=lfs -text") and ln.split()[0] in phys_paths
                                     for ln in lines)
        ga = {"append_only": app is not None, "lines_appended": len(lines), "all_lfs_rules_for_physical_paths": ok}
        if ok:
            changed.remove(attr)
    added = set(now_tree) - set(parent_tree)
    expect_added = phys_paths - set(updates)
    # materialise and verify every logical generation file, all receipts included
    recon = {"error": None}
    if not bad:
        loose = {e["path"][len(gdir):]: root / e["path"] for e in physical if e["path"].startswith(gdir)}
        receipts_expected = {}
        for line in tfiles[man["receipt_list_path"]].read_text(encoding="utf-8").splitlines():
            h, _b, p = line.split("\t")
            receipts_expected[p[len(gdir):]] = h
        try:
            recon = materialise(loose, (root / man["archive_path"]).read_bytes(), receipts_expected,
                                man["archive_sha256"], logical_generation(plan), Path(a.recon))
        except TransportError as exc:
            recon = {"error": str(exc)}
    v = {"at": hbw.now(), "revision": rev, "method": "fresh-directory download at the pinned revision of every "
         "physical file (sha256 and size against the git-held manifests), the unchanged batch-1 v1 meta and text, a "
         "full tree comparison with the parent, then fail-closed materialisation of the contract 2.1 stage layout "
         "from the archive and the loose files, every logical file compared with the upload manifest",
         "physical_files": len(physical), "unchanged_v1_files_fetched": len(unchanged_v1),
         "mismatched_or_failed": len(bad), "first_failures": bad[:10], "parent_paths": len(parent_tree),
         "parent_paths_changed_or_missing": len(changed), "first_changed": changed[:5],
         "paths_added": len(added), "added_equals_physical_new_paths": added == expect_added,
         "metadata_records_replaced": len(replaced), "replaced_equals_update_list": set(replaced) == set(updates),
         "attributes_file_change": ga, "reconstruction": recon,
         "main_revision": api.dataset_info(hbw.REPO_ID, revision="main").sha}
    v["main_unchanged"] = v["main_revision"] == hbw.MAIN_REV
    v["all_ok"] = (not bad and not changed and v["added_equals_physical_new_paths"] and v["replaced_equals_update_list"]
                   and not recon.get("error") and recon.get("receipts_from_archive") == man["receipt_count"]
                   and v["main_unchanged"])
    rec["verification"] = v
    hbw.RECORD.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: x for k, x in v.items() if k not in ("first_failures", "first_changed")}, indent=1))
    return 0 if v["all_ok"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--stage", required=True)
    b.add_argument("--work", required=True)
    u = sub.add_parser("upload")
    u.add_argument("--work", required=True)
    v = sub.add_parser("verify")
    for k in ("work", "download-root", "recon"):
        v.add_argument(f"--{k}", required=True)
    v.add_argument("--resume", action="store_true")
    v.add_argument("--threads", type=int, default=8)
    for s in (b, u, v):
        s.add_argument("--batch", required=True, choices=sorted(hbw.BATCHES))
    a = ap.parse_args(argv)
    hbw.select_batch(a.batch)
    return {"build": cmd_build, "upload": cmd_upload, "verify": cmd_verify}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
