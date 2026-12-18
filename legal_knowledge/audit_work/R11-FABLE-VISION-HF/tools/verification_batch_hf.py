"""Mirror a Verification Batch (VERIFICATION_BATCH=001|002|003|004; its zips + two index files) to the private HF dataset, additively, unchanged.

    stage    write c/HF_STAGED_MANIFEST.csv from the local zips (no network; the bytes are uploaded as they are)
    --check  local zips still match the committed manifest; verification record consistent (no network)
    upload   one additive HF commit, parent_commit pinned to the live head; refuses existing paths
    verify   re-download at the new commit into a fresh dir; SHA-256 + tree diff vs parent

The sealed comparison zip (B) goes in its own folder so a blind reviewer can be given A0-A3 without it.
Screened 18 Dec 2026 (001, 002 and 003): no restricted-register hits, no MIML or Regulations for the Army material
(002, 003: Regulations mentioned only inside public AFT judgments).
Batch 004 (PD-MIML-02, set G: 53 Army Rules Gazette pages of 8 notifications) screened 18 Dec 2026: no restricted-register
doc_id or sha256 hit, no Manual, MML or Regulations file; its 8 PDFs are byte-identical to the corpus's archive.org
Gazette of India copies. Gazette text only (owner PD-MIML-02: public statutory wording is not restricted because a
textbook reproduces it); no Manual comparison is included.
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fable_vision_hf import HF_REPO, csv_text, read_csv  # noqa: E402

import os  # noqa: E402

REPO = HERE.parents[3]
BATCH = os.environ.get("VERIFICATION_BATCH", "001")  # 001 -> records c/, 002 -> d/, 003 -> f/, 004 -> j/
OUT = HERE.parent / {"001": "c", "002": "d", "003": "f", "004": "j"}[BATCH]
SRC = Path(f"E:/Mimamsa-Data/verification/MIMAMSA_VERIFICATION_BATCH_{BATCH}_ZIP")
PREFIX = f"derived/verification/batch_{BATCH}/"
SEALED = f"MIMAMSA_VERIFICATION_BATCH_{BATCH}__B_COMPARISON_SEALED.zip"
_PARTS = {"001": ["A0_SOURCES_AND_TEMPLATES", "A1_ENTITLEMENT_RULES", "A2_GUIDE_TO_MEDICAL_OFFICERS", "A3_ARMY_RULES"],
          "002": ["A0_SOURCES_AND_TEMPLATES", "A_P_PAGE_IMAGES", "A_J_PAGE_IMAGES"],
          "003": ["A0_SOURCES_AND_TEMPLATES", "A_J_PAGE_IMAGES"],
          "004": ["A0_SOURCES_AND_TEMPLATES", "A_G_PAGE_IMAGES"]}[BATCH]
FILES = [f"MIMAMSA_VERIFICATION_BATCH_{BATCH}__{x}.zip" for x in _PARTS] + [SEALED, "ZIP_PARTS.json", "ZIP_SHA256SUMS.txt"]


def hf_path(name: str) -> str:
    return PREFIX + ("sealed/" if name == SEALED else "") + name


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rows_now():
    return [{"local": n, "hf_path": hf_path(n), "bytes": (SRC / n).stat().st_size, "sha256": sha(SRC / n)} for n in FILES]


def stage():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = rows_now()
    (OUT / "HF_STAGED_MANIFEST.csv").write_text(csv_text(rows, ["local", "hf_path", "bytes", "sha256"]), encoding="utf-8")
    print("staged", len(rows))


def check() -> int:
    staged = read_csv(OUT / "HF_STAGED_MANIFEST.csv")
    ok = [(r["hf_path"], r["sha256"]) for r in staged] == [(r["hf_path"], r["sha256"]) for r in rows_now()]
    print(("OK  " if ok else "DIFF"), f"local Batch {BATCH} zips match the staged manifest")
    bad = not ok
    if (OUT / "HF_VERIFICATION.csv").exists():
        ver = {r["hf_path"]: r for r in read_csv(OUT / "HF_VERIFICATION.csv")}
        v = all(ver.get(r["hf_path"], {}).get("downloaded_sha256") == r["sha256"] for r in staged) and \
            ver["<tree-diff vs parent>"]["result"] == "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED"
        print(("OK  " if v else "FAIL"), "HF_VERIFICATION.csv vs staged manifest")
        bad |= not v
    return int(bad)


def upload():
    from huggingface_hub import CommitOperationAdd, HfApi
    sys.path.insert(0, str(REPO / "scripts"))
    from hf_protect import assert_additive
    if (OUT / "HF_COMMITS.csv").exists():
        sys.exit("commit already recorded")
    if check():
        sys.exit("local files differ from the staged manifest")
    rows = read_csv(OUT / "HF_STAGED_MANIFEST.csv")
    local = [(SRC / r["local"], r["hf_path"]) for r in rows]
    a = HfApi()
    head = a.dataset_info(HF_REPO).sha
    existing = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=head))
    clash = [r["hf_path"] for r in rows if r["hf_path"] in existing]
    if clash:
        sys.exit(f"refusing: {len(clash)} target paths exist at {head}: {clash[:5]}")
    assert_additive(a, HF_REPO, local, revision=head)
    ops = [CommitOperationAdd(path_in_repo=rp, path_or_fileobj=str(lp)) for lp, rp in local]
    msg = f"R1.1: mirror Verification Batch {BATCH} (A zips; sealed B in its own folder)"
    desc = (f"Additive only: new path {PREFIX}; nothing overwritten or deleted. Zips unchanged from the local "
            "batch. Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/" + OUT.name + "/.")
    info = a.create_commit(HF_REPO, operations=ops, commit_message=msg, commit_description=desc,
                           repo_type="dataset", parent_commit=head)
    rec = [{"label": f"R11-VERIFICATION-BATCH-{BATCH}", "hf_commit": info.oid, "parent_commit": head,
            "files_added": len(ops), "bytes_added": sum(int(r["bytes"]) for r in rows), "message": msg}]
    (OUT / "HF_COMMITS.csv").write_text(csv_text(rec, list(rec[0].keys())), encoding="utf-8")
    print(info.oid, "parent", head)


def verify():
    from huggingface_hub import HfApi, hf_hub_download
    c = read_csv(OUT / "HF_COMMITS.csv")[0]
    rows = read_csv(OUT / "HF_STAGED_MANIFEST.csv")
    a = HfApi()
    tmp = Path(tempfile.mkdtemp(prefix=f"verify_b{BATCH}_", dir="C:/Mimamsa-Scratch"))
    res = []
    for r in rows:
        f = Path(hf_hub_download(HF_REPO, r["hf_path"], repo_type="dataset", revision=c["hf_commit"], local_dir=str(tmp)))
        got = sha(f)
        res.append({"hf_commit": c["hf_commit"], "hf_path": r["hf_path"], "expected_sha256": r["sha256"],
                    "downloaded_sha256": got, "bytes": f.stat().st_size,
                    "result": "MATCH" if got == r["sha256"] and f.stat().st_size == int(r["bytes"]) else "MISMATCH"})
    now = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=c["hf_commit"]))
    before = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=c["parent_commit"]))
    added, removed = now - before, before - now
    staged = {r["hf_path"] for r in rows}
    res.append({"hf_commit": c["hf_commit"], "hf_path": "<tree-diff vs parent>", "expected_sha256": "",
                "downloaded_sha256": "", "bytes": len(added),
                "result": "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED" if added == staged and not removed
                else f"UNEXPECTED added={len(added)} removed={len(removed)}"})
    (OUT / "HF_VERIFICATION.csv").write_text(csv_text(res, list(res[0].keys())), encoding="utf-8")
    bad = [r for r in res if r["result"] not in ("MATCH", "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED")]
    print("verified", len(res), "problems", len(bad), "tmp", tmp)
    return 1 if bad else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if cmd == "--check":
        sys.exit(check())
    sys.exit({"stage": stage, "upload": upload, "verify": verify}[cmd]())
