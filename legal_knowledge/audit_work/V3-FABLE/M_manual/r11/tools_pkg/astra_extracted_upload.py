"""The version 2 packages of Batch 005, unpacked for a reader that cannot open ZIPs: stage | upload | verify. (Owner, 24 Dec 2026.)

Reads only the ZIPs named in HF_STAGED_MANIFEST.csv, after checking their SHA-256, and keeps every member's name and bytes.
Additive only, pinned to the live head, verified by re-download. The control key is not in any ZIP and is refused by name.
Environment: PKG_STAGE (the version 2 work folder).
"""
import csv, hashlib, io, os, socket, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ["HF_HUB_DISABLE_XET"] = "1"   # plain HTTPS, so that the line below applies to every request
_all = socket.getaddrinfo                 # the IPv6 route from this computer drops connections (24 Dec 2026); IPv4 is steady
socket.getaddrinfo = lambda *a, **k: [x for x in _all(*a, **k) if x[0] == socket.AF_INET] or _all(*a, **k)

MESSAGE = "R1.1: Batch 005 version 2 unpacked for Astra"
HERE, STAGE, REPO = Path(__file__).resolve().parent, Path(os.environ["PKG_STAGE"]), "hariomahlawat/mimamsa-corpus"
PREFIX, OUT, X = "verification/astra/batch_005_v2_extracted/", HERE / "extracted", STAGE / "extracted"
sha = lambda b: hashlib.sha256(b).hexdigest()
read = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))

def write(p, rows):
    s = io.StringIO(); w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows); p.write_bytes(s.getvalue().encode())

def again(f, tries=12):
    for i in range(tries):
        try: return f()
        except Exception as e:
            if i == tries - 1: raise
            print("retry", i + 1, type(e).__name__, flush=True); time.sleep(min(20, 2 + 2 * i))

def stage():
    want = {Path(r["hf_path"]).name: r["sha256"] for r in read(HERE / "HF_STAGED_MANIFEST.csv")}; files = {}
    for n in sorted(want):
        if not n.startswith("P") or not n.endswith(".zip"): continue
        b = (STAGE / "hf" / n).read_bytes(); assert sha(b) == want[n], n; z = zipfile.ZipFile(io.BytesIO(b))
        for m in z.namelist(): files[f"{n[:-4]}/{m}"] = z.read(m)
        files[f"{n[:-4]}/SHA256SUMS"] = "".join(f"{sha(z.read(m))}  {m}\n" for m in sorted(z.namelist())).encode()
    files["README.md"] = (STAGE / "hf" / "README.md").read_bytes()
    files["PATHS.md"] = ("# Batch 005 version 2, unpacked\n\nThe same files as the ZIPs in `verification/astra/batch_005_v2_pension_121_pages/`, with the same names and bytes. Start with `README.md`.\n"
        "Read everything in a package's A folder and write out its pages before opening its B folder.\n\n| Package | 1. Read first | 2. Open afterwards |\n| --- | --- | --- |\n"
        + "".join(f"| P{k:02d} | `{PREFIX}P{k:02d}_A_IMAGES/images/` | `{PREFIX}P{k:02d}_B_TRANSCRIPTIONS/transcriptions/` |\n" for k in range(1, 11))
        + "\nPage identifiers: `PAGES.csv` in each A folder. Checksums: `SHA256SUMS` in every folder.\n").encode()
    assert not [f for f in files if "KEY" in f.upper()]; rows = []
    for f, b in sorted(files.items()): p = X / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); rows.append({"hf_path": PREFIX + f, "bytes": len(b), "sha256": sha(b)})
    OUT.mkdir(exist_ok=True); write(OUT / "HF_STAGED_MANIFEST.csv", rows); print(len(rows), "files", sum(r["bytes"] for r in rows) // 2**20, "MB; images", sum(r["hf_path"].endswith(".png") for r in rows), "texts", sum(r["hf_path"].endswith(".txt") for r in rows))

def upload():
    from huggingface_hub import CommitOperationAdd, HfApi
    a, rows = HfApi(), read(OUT / "HF_STAGED_MANIFEST.csv"); assert again(lambda: a.dataset_info(REPO)).private
    def go():
        head = a.dataset_info(REPO).sha; have = set(a.list_repo_files(REPO, repo_type="dataset", revision=head)); done = [r for r in rows if r["hf_path"] in have]
        if done: assert len(done) == len(rows), "part of the folder exists"; return head, None   # an earlier try went through after all
        ops = [CommitOperationAdd(r["hf_path"], str(X / r["hf_path"][len(PREFIX):])) for r in rows]
        return a.create_commit(REPO, operations=ops, repo_type="dataset", parent_commit=head, commit_message=MESSAGE, commit_description="Additive only.").oid, head
    oid, parent = again(go)
    if parent is None: parent = [c.commit_id for c in again(lambda: a.list_repo_commits(REPO, repo_type="dataset"))][1]
    write(OUT / "HF_COMMITS.csv", [{"hf_commit": oid, "parent_commit": parent, "files_added": len(rows), "bytes_added": sum(int(r["bytes"]) for r in rows)}]); print(oid)

def verify():
    from huggingface_hub import HfApi, hf_hub_download
    a, rows, c = HfApi(), read(OUT / "HF_STAGED_MANIFEST.csv"), read(OUT / "HF_COMMITS.csv")[0]; T = STAGE / "extracted_check"; T.mkdir(exist_ok=True)
    def one(r):
        b = Path(again(lambda: hf_hub_download(REPO, r["hf_path"], repo_type="dataset", revision=c["hf_commit"], local_dir=T))).read_bytes()
        return {"hf_path": r["hf_path"], "expected_sha256": r["sha256"], "downloaded_sha256": sha(b), "result": "MATCH" if sha(b) == r["sha256"] else "MISMATCH"}
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, rows))
    L = lambda s: set(again(lambda: a.list_repo_files(REPO, repo_type="dataset", revision=s))); now, was = L(c["hf_commit"]), L(c["parent_commit"])
    res.append({"hf_path": "<tree difference from parent>", "expected_sha256": "", "downloaded_sha256": "", "result": "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED" if now - was == {r["hf_path"] for r in rows} and not was - now else "UNEXPECTED"})
    write(OUT / "HF_VERIFICATION.csv", res); print({k: sum(x["result"] == k for x in res) for k in {x["result"] for x in res}})

{"stage": stage, "upload": upload, "verify": verify}[sys.argv[1]]()
