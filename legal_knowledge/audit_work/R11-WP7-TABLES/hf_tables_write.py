"""Store WP7's two data tables, and the provision files they are built from, in the private HF dataset as new paths only.

    python -I hf_tables_write.py plan   --source <dir with the units and tables> --work <private dir>
    python -I hf_tables_write.py upload --work <private dir>
    python -I hf_tables_write.py verify --work <private dir> --download-root <fresh dir>

plan    checks every file against the hashes pinned in config/research (wp7.json, wp7_tables.json) and writes HF_PLAN.json
        (parent commits, and sha256, bytes and path of each file), committed to git before any upload.
upload  one commit pinned to the planned parent. Refuses if the dataset is not private, a branch has moved, a path exists or
        a staged byte differs.
verify  downloads every path at the new commit into a fresh folder, compares it with the plan, and checks that nothing on
        the parent changed and `main` did not move. Writes HF_WRITE_RECORD.json.

The files quote the Regulations for the Army, so none is written into this repository. The saved credential is used by
huggingface_hub and is never read or printed here. Network: IPv4 only and xet off, in this process.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, socket, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REPO_ID, BRANCH, BASE = "hariomahlawat/mimamsa-corpus", "stream-a-mkr2", "data/research/wp7_2026-12-24"
PLAN, RECORD = HERE / "HF_PLAN.json", HERE / "HF_WRITE_RECORD.json"
README = f"""# WP7 data tables (branch {BRANCH})

Research data for the development candidate WP7. **Not legally reviewed, not released.**

- `facts_table_TSRpXC2P2.json`, `remedy_table_links.json`: the two tables the candidate reads.
- `units/`: the provision files they are built from, one line per provision, exported from a development library.

Rebuild and check: GitHub, `tools/research/build_wp7_tables.py check --units units`. Plan and verification record: GitHub,
`legal_knowledge/audit_work/R11-WP7-TABLES/`.
"""


def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()
def dump(o) -> bytes: return (json.dumps(o, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
def now() -> str: return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def network():
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    orig = socket.getaddrinfo
    socket.getaddrinfo = lambda h, p, family=0, type=0, proto=0, flags=0: orig(h, p, socket.AF_INET, type, proto, flags)
    from huggingface_hub import HfApi
    api = HfApi()
    if not api.repo_info(REPO_ID, repo_type="dataset").private: sys.exit("the dataset is not private: stop")
    return api


def heads(api) -> dict[str, str]:
    return {b.name: b.target_commit for b in api.list_repo_refs(REPO_ID, repo_type="dataset").branches}


def tree(api, rev: str) -> dict[str, str]:
    return {x.path: x.blob_id for x in api.list_repo_tree(REPO_ID, recursive=True, revision=rev, repo_type="dataset") if hasattr(x, "blob_id")}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "upload", "verify"]); ap.add_argument("--source", type=Path)
    ap.add_argument("--work", type=Path, required=True); ap.add_argument("--download-root", type=Path); a = ap.parse_args()
    if a.cmd == "plan":
        pins = {t["file"]: (t["file"], t["sha256"]) for t in json.loads((ROOT / "config/research/wp7.json").read_text("utf-8"))["tables"].values()}
        inputs = json.loads((ROOT / "config/research/wp7_tables.json").read_text("utf-8"))["instruments"]
        pins |= {f"units_{d}.jsonl": (f"units/units_{d}.jsonl", i["units_sha256"]) for d, i in inputs.items()}
        out = {f"{BASE}/README.md": README.encode("utf-8")}
        for name, (dest, want) in pins.items():
            b = (a.source / name).read_bytes()
            if sha(b) != want: sys.exit(f"not the pinned file: {name}")
            out[f"{BASE}/{dest}"] = b
        for p, b in out.items(): (a.work / p).parent.mkdir(parents=True, exist_ok=True); (a.work / p).write_bytes(b)
        h = heads(network())
        PLAN.write_bytes(dump(dict(repo=REPO_ID, branch=BRANCH, parent=h[BRANCH], main=h["main"], at=now(),
                                   files=[dict(path=p, bytes=len(b), sha256=sha(b)) for p, b in sorted(out.items())])))
        print(len(out), "files", sum(map(len, out.values())), "bytes; parent", h[BRANCH]); return
    plan = json.loads(PLAN.read_text("utf-8")); files = {f["path"]: f for f in plan["files"]}; api = network()
    if a.cmd == "upload":
        from huggingface_hub import CommitOperationAdd
        for p, f in files.items():
            if sha((a.work / p).read_bytes()) != f["sha256"]: sys.exit(f"staged bytes differ from the plan: {p}")
        h = heads(api)
        if (h[BRANCH], h["main"]) != (plan["parent"], plan["main"]): sys.exit("a branch has moved since the plan: stop")
        if clash := set(files) & set(tree(api, plan["parent"])): sys.exit(f"path(s) already exist: {sorted(clash)[:3]}")
        c = api.create_commit(REPO_ID, [CommitOperationAdd(p, str(a.work / p)) for p in files], repo_type="dataset", revision=BRANCH,
                              parent_commit=plan["parent"], commit_message=f"WP7 research tables and their inputs ({len(files)} new files)")
        RECORD.write_bytes(dump(dict(repo=REPO_ID, branch=BRANCH, parent=plan["parent"], commit=c.oid, files=len(files),
                                     plan_sha256=sha(PLAN.read_bytes()), at=now())))
        print("HF commit", c.oid); return
    rec = json.loads(RECORD.read_text("utf-8")); rev = rec["commit"]
    if a.download_root.exists() and any(a.download_root.iterdir()): sys.exit("the download folder must be fresh")
    from huggingface_hub import snapshot_download
    got = Path(snapshot_download(REPO_ID, repo_type="dataset", revision=rev, local_dir=a.download_root, allow_patterns=list(files), max_workers=4))
    bad = [p for p, f in files.items() if not (got / p).is_file() or sha((got / p).read_bytes()) != f["sha256"]]
    before, after = tree(api, plan["parent"]), tree(api, rev)
    changed = [p for p, b in before.items() if after.get(p) != b]
    ok = not bad and not changed and set(after) - set(before) == set(files) and heads(api)["main"] == plan["main"]
    rec["verification"] = dict(at=now(), method="fresh download at the pinned commit compared with the plan held in git", files=len(files),
                               mismatched_or_missing=bad, parent_paths=len(before), parent_paths_changed=changed,
                               added_equals_plan=set(after) - set(before) == set(files), main_unchanged=heads(api)["main"] == plan["main"], all_ok=ok)
    RECORD.write_bytes(dump(rec)); print(json.dumps(rec["verification"], indent=1)); sys.exit(not ok)


if __name__ == "__main__":
    main()
