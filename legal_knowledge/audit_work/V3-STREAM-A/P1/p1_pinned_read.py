"""V3 Stream A, P1 step 2: pinned read of the HF-held additions (C14, C13, C5, C12) at the canonical pin.

A routine integrity read of our own private dataset (CORPUS_REPOSITORY_GOVERNANCE §2: revision-pinned downloads and
hash checks). Read-only: it uses `mimamsa_kbuild.hf_fetch.PinnedRepo`, which has no upload, commit or delete call.
Every file is verified against the pinned tree's object id (LFS sha256 or git blob sha1) and size; each original is
also verified against the sha256 in its content-addressed path, which byte-proves the git-blob originals that were
identified by path only (SA-F4). Restricted material is skipped before any request (config/restricted_material.json).

Inputs: the P1 BINARY_REGISTER (which binaries) and the pinned tree cache (which paths). Writes the verified bytes to
a new cache (--cache, on the C: scratch allocation) and a sanitised summary (no local paths) to --out.

    python -I p1_pinned_read.py --repo <repo root> --tree <pinned tree json> --cache <new cache dir> --out <summary.json>
        [--ledger <per-path ledger jsonl>]
--ledger (V3A-11) also writes one row per verified original (path, pinned blob id, sha256 of the bytes, size): the
per-path byte proof that p1_hash_basis.py accepts. The aggregate summary alone is not a per-binary hash basis.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import shutil
import sys
from pathlib import Path

HEX64 = re.compile(r"/([0-9a-f]{64})/")
REPO_ID = "hariomahlawat/mimamsa-corpus"
REVISION = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
WANT = {"MKR2_ADMISSION_CANDIDATE", "HELD_ACCESS_MARKING_REVIEW", "HELD_PENDING_HOLD_REASON_REVIEW",
        "PENDING_IDENTITY_RELEVANCE_RENDITION_LINK", "RELEVANCE_REVIEW_REQUIRED"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ledger")
    a = ap.parse_args()
    repo = Path(a.repo)
    sys.path.insert(0, str(repo / "app/kbuild"))
    sys.path.insert(0, str(repo / "app/contract"))
    from mimamsa_kbuild.hf_fetch import PinnedRepo, Transfer
    from mimamsa_contract.restricted import register_from_bytes

    p1 = repo / "legal_knowledge/audit_work/V3-STREAM-A/P1"
    want = {}
    for line in open(p1 / "BINARY_REGISTER.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["p1_outcome"] in WANT:
            want[r["sha256"]] = r["p1_outcome"]
    tree = json.loads(Path(a.tree).read_text(encoding="utf-8"))
    paths, expected, role = [], {}, {}
    for p, e in tree.items():
        if not p.startswith("legal_knowledge/preservation/"):
            continue
        m = HEX64.search(p)
        if not m or m.group(1) not in want:
            continue
        paths.append(p)
        name = p.rsplit("/", 1)[1]
        if name.endswith(".meta.json"):
            role[p] = "sidecar"
        elif name == "text.txt":
            role[p] = "text"
        else:
            role[p] = "original"
            expected[p] = m.group(1)          # content-addressed: the bytes must hash to the folder name
    covered = {HEX64.search(p).group(1) for p in paths if role[p] == "original"}
    missing = sorted(set(want) - covered)
    plan = {"binaries_wanted": len(want), "binaries_with_original_path": len(covered), "missing_original_path": len(missing),
            "files": len(paths), "by_role": dict(collections.Counter(role.values())),
            "bytes_planned": sum(tree[p]["size"] for p in paths),
            "git_blob_originals": sum(1 for p in paths if role[p] == "original" and not tree[p].get("lfs_sha256"))}
    if a.dry_run:
        print(json.dumps(plan, indent=1))
        return 0
    cache = Path(a.cache)
    tdir = cache / "trees" / REPO_ID.replace("/", "--")
    tdir.mkdir(parents=True, exist_ok=True)
    seeded = tdir / f"{REVISION}.json"
    if not seeded.exists():   # the same pinned listing, already verified; saves listing calls
        shutil.copyfile(a.tree, seeded)
    register = register_from_bytes((repo / "config/restricted_material.json").read_bytes(), "config/restricted_material.json")
    pr = PinnedRepo(REPO_ID, REVISION, cache, transfer=Transfer(max_workers=2, max_bytes_per_second=8 << 20,
                                                                  min_free_disk_bytes=5 << 30, timeout_seconds=120, retries=4))
    got = pr.fetch(sorted(paths), expected_sha256=expected, register=register)
    verified_originals = sum(1 for p in got if role[p] == "original" and got[p]["sha256"] == expected[p])
    blob_originals_proven = sum(1 for p in got if role[p] == "original" and not tree[p].get("lfs_sha256")
                                and got[p]["sha256"] == expected[p])
    out = {"schema": "mimamsa.v3.streamA.p1-pinned-read/1", "repo": REPO_ID, "revision": REVISION, "plan": plan,
           "missing_original_path_sha256": missing,
           "result": {"files_verified": len(got), "restricted_skipped": pr.stats.restricted_skipped,
                      "downloaded_files": pr.stats.downloaded_files, "downloaded_bytes": pr.stats.downloaded_bytes,
                      "reused_files": pr.stats.reused_files, "retries": pr.stats.retries,
                      "originals_sha256_equal_content_address": verified_originals,
                      "git_blob_originals_byte_proven": blob_originals_proven,
                      "texts_verified": sum(1 for p in got if role[p] == "text"),
                      "sidecars_verified": sum(1 for p in got if role[p] == "sidecar")},
           "verification": "each file: size + pinned tree object id (git blob sha1 or LFS sha256); originals also sha256 == content address"}
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    if a.ledger:
        rows = [{"path": p, "blob_id": tree[p].get("blob_id"), "sha256": got[p]["sha256"], "bytes": tree[p]["size"],
                 "byte_source": "PINNED_DOWNLOAD", "revision": REVISION,
                 "verdict": "BYTE_VERIFIED" if got[p]["sha256"] == expected[p] else "MISMATCH"}
                for p in sorted(got) if role[p] == "original"]
        Path(a.ledger).write_bytes("".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"
                                           for r in rows).encode("utf-8"))
    print(json.dumps(out["result"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
