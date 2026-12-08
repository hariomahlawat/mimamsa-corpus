"""Compare authenticated pinned tree listings and hash held bytes against independent tree objects."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def rows(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()]


def check_object(data, tree):
    assert len(data) == tree[1]
    assert (sha(data) if tree[2] else git(data)) == (tree[2] or tree[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("audit", "live", "batch1", "batch2", "successor"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    a, b, c = (json.loads((args.live / f"tree-{r}.json").read_bytes())
               for r in ("7575e44c", "2a9eeef4", "78d21136"))
    updates = rows(args.audit / "P2/HF_UPDATE_PATHS_v3a_2026-12-07.tsv")
    attrs = ".gitattributes"
    assert a.keys() <= b.keys() <= c.keys()
    assert {p for p in a if a[p] != b[p]} - {attrs} == {p for _, _, p in updates}
    assert {p for p in b if b[p] != c[p]} == {attrs}
    physical = rows(args.audit / "WP2/HF_UPLOAD_PHYSICAL_wp2_2026-12-07.tsv")
    assert c.keys() - b.keys() == {p for _, _, p in physical}
    old_content = 0
    for old, new, path in updates:
        data = (args.batch2 / path).read_bytes()
        assert sha(data) == new
        check_object(data, b[path])
        if (args.batch1 / path).is_file():
            data = (args.batch1 / path).read_bytes()
            assert sha(data) == old
            check_object(data, a[path])
            old_content += 1
    count = 0
    missing = 0
    for digest, size, path in physical:
        local = args.successor / path
        if not local.is_file():
            missing += 1
            continue
        data = local.read_bytes()
        assert len(data) == int(size) and sha(data) == digest
        check_object(data, c[path])
        count += 1
    assert count + missing == 4850
    print(json.dumps(dict(tree_counts=[len(a), len(b), len(c)],
                          added=[len(b.keys()-a.keys()), len(c.keys()-b.keys())],
                          metadata_paths=len(updates), old_bytes_hashed=old_content,
                          new_bytes_hashed=len(updates), successor_physical_hashes=count,
                          successor_local_missing=missing), sort_keys=True))


if __name__ == "__main__":
    main()
