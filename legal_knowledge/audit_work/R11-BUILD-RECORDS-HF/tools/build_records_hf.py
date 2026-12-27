"""Preserve the records of superseded library builds on the private HF dataset, so the builds themselves need not be kept.

    stage    collect the records, write one deterministic archive, INNER_MANIFEST.csv and HF_STAGED_MANIFEST.csv (no network)
    --check  compare the staged archive with the committed manifests, and those with the verification record (no network)
    upload   one additive HF commit, parent_commit pinned to the live head; refuses existing paths
    verify   download every staged path again at that commit; SHA-256 and tree difference against the parent
    release  remove a local copy only where the verified archive holds the same bytes

Only records by name (NAMES): specifications, stage results, inventories, checksums and comparisons. Never: MIML records
(they concern the private Manual) or records of builds refused for it, text listings, search data, meaning vectors, program files, keys, memory dumps.
"""
import csv
import hashlib
import io
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
REPO = HERE.parents[3]
HF_REPO = "hariomahlawat/mimamsa-corpus"
PREFIX = "derived/build-records/2026-12-27/"
STAGE = Path(os.environ.get("BUILD_RECORDS_STAGE", "C:/Mimamsa-Scratch/build-records-hf-stage"))
EVIDENCE = Path(os.environ.get("BUILD_EVIDENCE", "E:/Mimamsa-Build-Evidence"))
BUILDS = Path(os.environ.get("BUILD_ROOT", "C:/Mimamsa-Build"))
ROOTS = [("evidence", EVIDENCE, True), ("builds/v3mkr2-runs", BUILDS / "v3mkr2/evidence", False),
         ("builds/exp18h", BUILDS / "v3r3_mkr3d_exp18h/build", False),
         ("builds/exp18h-p2", BUILDS / "v3r3_mkr3d_exp18h_p2/build", False)]   # name, folder, release may remove copies
NAMES = re.compile(r"^(BUILD_RECORD|STAGE|SPEC_REPORT|spec|VERIFY|REF_IMPORT|ACCELERATORS|INVENTORY|CONVERTED|TEXT_REPORT|SIGNING"
                   r"|REBUILD_COMPARISON|COMPARISON|G06_BINDING|RUN_[\w-]+|site_import\w*)\.json$|^SHA256SUMS$|^_PRESERVED\.csv$|^_DUMPS\.csv$")
SKIP = {"accelerators", "bundle", "release", "site", "tree", "tools", "text", "data", "dev-trust", "secrets", "keys",
        "test-run-outputs", "v3a-test-outputs", "v3a-test-outputs-2", "refused-build-records-2026-12-23"}
SECRET = re.compile(rb"PRIVATE KEY|\bhf_[A-Za-z0-9]{30,}|\bgh[pousr]_[A-Za-z0-9]{30,}|(?i:password|passwd|pwd)\"?\s*[=:]\s*\"?[^\s\"]{4,}")
FIXED_TIME = (2026, 12, 27, 0, 0, 0)
README = f"""# {PREFIX}

Records of the project's library builds (7 to 26 December 2026): specification, stage results, source inventory, conversion
results, checksums and comparisons. The builds were superseded and removed from the development computer on 27 December 2026;
each can be made again from its specification, the pinned sources and the commit named in its record.

- build_records.zip: INNER_MANIFEST.csv (in GitHub) lists every record with its SHA-256; equal files are stored once.
- Status: engineering records. Not source authentication, not legal validation, not an AUTH-LEDGER transaction.
- Not included: records about the private Manual, text listings, search data, meaning vectors, keys, memory dumps.
- Tool and records: GitHub legal_knowledge/audit_work/R11-BUILD-RECORDS-HF/.
"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_csv(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(p, rows):
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    Path(p).write_text(s.getvalue(), encoding="utf-8", newline="\n")


def long(p):
    return "\\\\?\\" + os.path.abspath(p) if os.name == "nt" else str(p)


def collect():
    for name, root, _ in ROOTS:
        base = long(root)
        for d, ds, fs in os.walk(base):
            ds[:] = sorted(x for x in ds if x not in SKIP and "refused" not in x)   # refusals point at Manual matches
            for f in sorted(fs):
                if NAMES.match(f):
                    p = os.path.join(d, f)
                    yield f"{name}/{p[len(base):].strip(os.sep).replace(os.sep, '/')}", p


def stage():
    rows, stored, refused = [], {}, []
    target = STAGE / PREFIX
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target / "build_records.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel, p in collect():
            b = Path(p).read_bytes()
            if SECRET.search(b):
                refused.append(rel)
                continue
            h = sha(b)
            if h not in stored:
                stored[h] = rel
                info = zipfile.ZipInfo(rel, FIXED_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, b)
            rows.append({"path": rel, "bytes": len(b), "sha256": h, "stored_as": stored[h]})
    (target / "README.md").write_text(README, encoding="utf-8", newline="\n")
    write_csv(OUT / "INNER_MANIFEST.csv", rows)
    write_csv(OUT / "HF_STAGED_MANIFEST.csv", [{"hf_path": PREFIX + n, "bytes": (target / n).stat().st_size,
                                                "sha256": sha((target / n).read_bytes())} for n in ("README.md", "build_records.zip")])
    print(len(rows), "records,", len(stored), "different;", len(refused), "refused by the secret scan", refused[:5])


def inner_problems(zip_path):
    rows = read_csv(OUT / "INNER_MANIFEST.csv")
    with zipfile.ZipFile(zip_path) as z:
        held = {n: sha(z.read(n)) for n in z.namelist()}
    bad = [r["path"] for r in rows if held.get(r["stored_as"]) != r["sha256"]]
    return bad + sorted(set(held) - {r["stored_as"] for r in rows})


def check():
    staged = {r["hf_path"]: r for r in read_csv(OUT / "HF_STAGED_MANIFEST.csv")}
    bad = []
    if (STAGE / PREFIX).exists():
        bad += [p for p, r in staged.items() if sha((STAGE / p).read_bytes()) != r["sha256"]]
        bad += inner_problems(STAGE / PREFIX / "build_records.zip")
    if (OUT / "HF_VERIFICATION.csv").exists():
        ver = {r["hf_path"]: r for r in read_csv(OUT / "HF_VERIFICATION.csv")}
        bad += [p for p, r in staged.items() if ver.get(p, {}).get("downloaded_sha256") != r["sha256"]]
        for row, good in (("<tree difference>", "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED"),
                          ("<records inside the downloaded archive>", "MATCH")):
            if ver.get(row, {}).get("result") != good:
                bad.append(row)
    print("problems:", bad if bad else "none")
    return int(bool(bad))


def upload():
    from huggingface_hub import CommitOperationAdd, HfApi
    sys.path.insert(0, str(REPO / "scripts"))
    from hf_protect import assert_additive
    if (OUT / "HF_COMMITS.csv").exists():
        sys.exit("commit already recorded")
    if check():
        sys.exit("staged files differ from the manifests")
    rows = read_csv(OUT / "HF_STAGED_MANIFEST.csv")
    local = [(STAGE / r["hf_path"], r["hf_path"]) for r in rows]
    a = HfApi()
    info = a.dataset_info(HF_REPO)
    if not info.private:
        sys.exit("refusing: the dataset is not private")
    existing = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=info.sha))
    if any(rp in existing for _, rp in local):
        sys.exit("refusing: a target path exists")
    assert_additive(a, HF_REPO, local, revision=info.sha)
    msg = "R1.1: preserve the records of superseded library builds"
    done = a.create_commit(HF_REPO, repo_type="dataset", parent_commit=info.sha, commit_message=msg,
                           commit_description=f"Additive only: new path {PREFIX}; nothing overwritten or deleted. "
                           "Records: GitHub legal_knowledge/audit_work/R11-BUILD-RECORDS-HF/.",
                           operations=[CommitOperationAdd(path_in_repo=rp, path_or_fileobj=str(lp)) for lp, rp in local])
    write_csv(OUT / "HF_COMMITS.csv", [{"hf_commit": done.oid, "parent_commit": info.sha, "files_added": len(rows),
                                        "bytes_added": sum(int(r["bytes"]) for r in rows), "message": msg}])
    print(done.oid, "parent", info.sha)


def verify():
    from huggingface_hub import HfApi, hf_hub_download
    c = read_csv(OUT / "HF_COMMITS.csv")[0]
    rows, res, a = read_csv(OUT / "HF_STAGED_MANIFEST.csv"), [], HfApi()
    inner = None
    with tempfile.TemporaryDirectory(prefix="verify_brh_", dir=str(STAGE.parent)) as tmp:
        for r in rows:
            f = Path(hf_hub_download(HF_REPO, r["hf_path"], repo_type="dataset", revision=c["hf_commit"], local_dir=tmp))
            got = sha(f.read_bytes())
            if f.name.endswith(".zip"):
                inner = inner_problems(f)
            res.append({"hf_commit": c["hf_commit"], "hf_path": r["hf_path"], "expected_sha256": r["sha256"],
                        "downloaded_sha256": got, "result": "MATCH" if got == r["sha256"] else "MISMATCH"})
    now, before = (set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=c[k])) for k in ("hf_commit", "parent_commit"))
    ok = now - before == {r["hf_path"] for r in rows} and not before - now
    res.append({"hf_commit": c["hf_commit"], "hf_path": "<tree difference>", "expected_sha256": "", "downloaded_sha256": "",
                "result": "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED" if ok else "UNEXPECTED"})
    res.append({"hf_commit": c["hf_commit"], "hf_path": "<records inside the downloaded archive>", "expected_sha256": "",
                "downloaded_sha256": "", "result": "MATCH" if inner == [] else "MISMATCH"})
    write_csv(OUT / "HF_VERIFICATION.csv", res)
    print([r["result"] for r in res])
    return int(any(r["result"] in ("MISMATCH", "UNEXPECTED") for r in res))


def release():
    if check() or not (OUT / "HF_VERIFICATION.csv").exists() or any(r["result"] in ("MISMATCH", "UNEXPECTED") for r in read_csv(OUT / "HF_VERIFICATION.csv")):
        sys.exit("not verified")
    n = size = 0
    for r in read_csv(OUT / "INNER_MANIFEST.csv"):
        name, root, may = next(x for x in ROOTS if r["path"].startswith(x[0] + "/"))
        p = long(root / r["path"][len(name) + 1:])
        if may and os.path.exists(p) and sha(Path(p).read_bytes()) == r["sha256"]:
            os.remove(p)
            n, size = n + 1, size + int(r["bytes"])
    print("removed", n, "local copies,", size >> 20, "MB")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--check"
    sys.exit({"--check": check, "stage": stage, "upload": upload, "verify": verify, "release": release}[cmd]())
