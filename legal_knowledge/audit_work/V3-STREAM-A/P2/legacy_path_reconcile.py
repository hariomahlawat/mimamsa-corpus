"""V3 Stream A (H-G1 named exception): reconcile the legacy canonical paths that had no trusted SHA-256.

The handover's "1,631 legacy paths without trusted SHA-256 evidence" are the canonical originals under `data/raw/` at
the owner-pinned revision f8a46dfa that are stored as plain git blobs (no LFS sha256 in the tree), so their only
identity was the sha256 written in their file name. This tool byte-proves each one:
  * bytes from the local content-addressed caches when present, otherwise a revision-pinned download into a fresh
    content-addressed cache (process-scoped IPv4; the saved HF credential is used by huggingface_hub, never read here);
  * sha256(bytes) must equal the sha256 in the path, AND git-blob sha1("blob <n>\\0" + bytes) must equal the pinned
    tree's blob id for that path, AND the size must equal the tree's size;
  * the result is cross-checked with the canonical raw manifest (data/raw_manifest.csv at f8a46dfa) and the P1 binary
    register (membership of each sha256).
Output: LEGACY_PATH_RECONCILIATION.jsonl (one row per path: path, sha256, bytes, blob id, byte source, verdict,
raw-manifest and binary-register membership; no local paths) and a summary. `--check` recomputes from the cache only.

    python -I legacy_path_reconcile.py --tree <pinned tree json> --raw-manifest <raw_manifest.csv>
        --binary-register P1/BINARY_REGISTER.jsonl --cas <dir> [--cas <dir> ...] --download-cas <dir>
        --out LEGACY_PATH_RECONCILIATION.jsonl --summary LEGACY_PATH_RECONCILIATION.json [--check]
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import os
import re
import socket
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ID = "hariomahlawat/mimamsa-corpus"
REV = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"


def ipv4_only() -> None:
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    try:
        import urllib3.util.connection as connection
        connection.allowed_gai_family = lambda: socket.AF_INET
    except ImportError:
        pass
    orig = socket.getaddrinfo
    socket.getaddrinfo = lambda host, port, family=0, type=0, proto=0, flags=0: orig(host, port, socket.AF_INET, type, proto, flags)


def digests(b: bytes) -> tuple[str, str]:
    return hashlib.sha256(b).hexdigest(), hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    for k in ("tree", "raw-manifest", "binary-register", "download-cas", "out", "summary"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--cas", action="append", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    tree = json.loads(Path(a.tree).read_text(encoding="utf-8"))
    legacy = sorted(p for p, e in tree.items() if p.startswith("data/raw/") and not e.get("lfs_sha256"))
    raw = {r["raw_path"]: r for r in csv.DictReader(open(a.raw_manifest, encoding="utf-8", newline=""))}
    binreg = {}
    for line in open(a.binary_register, encoding="utf-8"):
        d = json.loads(line)
        binreg[d["sha256"]] = d
    caches = [Path(c) for c in a.cas] + [Path(a.download_cas)]

    def local(h: str | None) -> bytes | None:
        if not h:
            return None
        for c in caches:
            p = c / h[:2] / h
            if p.is_file():
                return p.read_bytes()
        return None

    need = []
    for p in legacy:
        m = re.search(r"([0-9a-f]{64})", p)
        if local(m.group(1) if m else None) is None:
            need.append(p)
    fetched = {}
    if need and not a.check:
        ipv4_only()
        from huggingface_hub import hf_hub_download

        def one(p):
            for _ in range(5):
                try:
                    with tempfile.TemporaryDirectory() as td:
                        f = Path(hf_hub_download(REPO_ID, p, repo_type="dataset", revision=REV, local_dir=td))
                        b = f.read_bytes()
                    h, _ = digests(b)
                    dst = Path(a.download_cas) / h[:2] / h
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    if not dst.exists():
                        dst.write_bytes(b)
                    return p, h
                except Exception as exc:   # noqa: BLE001
                    err = type(exc).__name__
            return p, f"DOWNLOAD_FAILED:{err}"
        with ThreadPoolExecutor(max_workers=6) as ex:
            fetched = dict(ex.map(one, need))
    rows = []
    for p in legacy:
        e = tree[p]
        m = re.search(r"([0-9a-f]{64})", p)
        name_sha = m.group(1) if m else None
        b = local(name_sha)
        in_dl = bool(name_sha) and (Path(a.download_cas) / name_sha[:2] / name_sha).is_file() and not any(
            (c / name_sha[:2] / name_sha).is_file() for c in caches[:-1])
        src = "PINNED_DOWNLOAD" if (in_dl or p in need) else "LOCAL_CAS"
        if b is None and p in fetched and not str(fetched[p]).startswith("DOWNLOAD_FAILED"):
            b = local(fetched[p])
        if b is None:
            rows.append({"path": p, "sha256": None, "bytes": None, "blob_id": e["blob_id"], "byte_source": None,
                         "verdict": "NOT_VERIFIED_" + str(fetched.get(p, "NO_BYTES")), "in_raw_manifest": p in raw,
                         "binary_register": None})
            continue
        h, blob = digests(b)
        ok_name, ok_blob, ok_size = h == name_sha, blob == e["blob_id"], len(b) == e["size"]
        verdict = "BYTE_VERIFIED" if ok_name and ok_blob and ok_size else (
            "BLOB_VERIFIED_NAME_MISMATCH" if ok_blob and ok_size else "MISMATCH")
        rr = raw.get(p)
        br = binreg.get(h)
        rows.append({"path": p, "sha256": h, "bytes": len(b), "blob_id": e["blob_id"], "byte_source": src,
                     "verdict": verdict, "in_raw_manifest": rr is not None,
                     "raw_manifest_sha256_agrees": (rr["sha256"] == h) if rr else None,
                     "binary_register": ({"p1_outcome": br["p1_outcome"], "memberships": br["memberships"]} if br else None)})
    body = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode("utf-8")
    summary = {"record_kind": "v3_streamA_legacy_path_reconciliation", "repo": REPO_ID, "revision": REV,
               "population_rule": "data/raw/* paths at the pinned revision stored as git blobs (no LFS sha256)",
               "paths": len(rows), "by_area": dict(collections.Counter("/".join(r["path"].split("/")[:3]) for r in rows)),
               "verdicts": dict(collections.Counter(r["verdict"] for r in rows)),
               "byte_sources": dict(collections.Counter(r["byte_source"] for r in rows)),
               "in_raw_manifest": sum(1 for r in rows if r["in_raw_manifest"]),
               "raw_manifest_disagrees": sum(1 for r in rows if r.get("raw_manifest_sha256_agrees") is False),
               "in_binary_register": sum(1 for r in rows if r["binary_register"]),
               "binary_register_outcomes": dict(collections.Counter((r["binary_register"] or {}).get("p1_outcome") for r in rows)),
               "register_sha256": hashlib.sha256(body).hexdigest()}
    sb = (json.dumps(summary, indent=1) + "\n").encode("utf-8")
    if a.check:
        ok = Path(a.out).read_bytes() == body and Path(a.summary).read_bytes() == sb
        print(json.dumps({"check": "OK" if ok else "DIFFERS"}))
        return 0 if ok else 1
    Path(a.out).write_bytes(body)
    Path(a.summary).write_bytes(sb)
    print(json.dumps(summary, indent=1))
    return 0 if summary["verdicts"].get("BYTE_VERIFIED") == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
