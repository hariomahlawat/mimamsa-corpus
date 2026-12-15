"""V3 Stream A D-3: derive an offline listing of HF revision 78d21136 (the WP-2 head) for the D-3 dry-run plan.

The WP-2 write record verified that 78d21136 holds every path of 2a9eeef4 with the same blob id plus exactly the 4,850
paths of WP2/HF_UPLOAD_PHYSICAL_wp2_2026-12-07.tsv. This tool joins the live 2a9eeef4 listing written by
`hf_branch_write.py tree --batch wp2_2026-12-07` with that git-held physical list, and checks the result against the
build cache's partial listing of 78d21136 (every cached path must be present, with the same size). The output is a
PROVIDED parent tree (plan records `parent_tree.kind: provided`); the upload still requires a live listing.

    python -I derive_parent_tree.py --base-tree <2a9eeef4 tree json> --cached-tree <78d21136 cached tree json> --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHYSICAL = HERE.parent / "WP2/HF_UPLOAD_PHYSICAL_wp2_2026-12-07.tsv"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("base-tree", "cached-tree", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    base = json.loads(Path(a.base_tree).read_text(encoding="utf-8"))
    # the cache also holds listing markers ('prefix:<folder>/'), which are not paths
    cached = {p: e for p, e in json.loads(Path(a.cached_tree).read_text(encoding="utf-8")).items() if not p.startswith("prefix:")}
    tree = dict(base)
    added = 0
    for line in PHYSICAL.read_text(encoding="utf-8").splitlines():
        h, b, p = line.split("\t")
        if p in tree:
            raise SystemExit(f"{p}: already in the base listing")
        tree[p] = {"blob_id": None, "lfs_sha256": h, "size": int(b)}
        added += 1
    missing = [p for p in cached if p not in tree]
    size_diff = [p for p, e in cached.items() if p in tree and tree[p]["size"] != e["size"]]
    if missing or size_diff:
        raise SystemExit(f"cached 78d21136 listing disagrees: {len(missing)} missing, {len(size_diff)} size differences")
    data = (json.dumps(dict(sorted(tree.items())), indent=1, sort_keys=True) + "\n").encode("utf-8")
    Path(a.out).write_bytes(data)
    print(json.dumps({"base_paths": len(base), "added": added, "paths": len(tree), "cached_paths_checked": len(cached),
                      "sha256": hashlib.sha256(data).hexdigest()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
