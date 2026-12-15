"""Materialise corpus text and metadata from the local content-addressed cache into a working folder.

Read-only with respect to the cache and the Hugging Face dataset. Paths are passed as arguments and are
never written into any output. Every file is verified against the sha256 recorded in the cache index.

  python -I materialise_local_corpus.py --cache <cache root> --rev <hf commit> --out <working folder>
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--rev", required=True)
    ap.add_argument("--repo", default="hariomahlawat--mimamsa-corpus")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--prefix", action="append", default=None)
    a = ap.parse_args()
    prefixes = tuple(a.prefix or ["data/text/", "data/meta/", "data/sections/", "data/manifest", "data/relations"])
    idx = json.loads((a.cache / "index" / a.repo / f"{a.rev}.json").read_bytes())
    done = missing = bad = 0
    for path, rec in idx.items():
        if not path.startswith(prefixes):
            continue
        h = rec["sha256"]
        src = a.cache / "cas" / h[:2] / h
        if not src.is_file():
            missing += 1
            continue
        b = src.read_bytes()
        if hashlib.sha256(b).hexdigest() != h:
            bad += 1
            continue
        dst = a.out / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.is_file() or dst.stat().st_size != len(b):
            dst.write_bytes(b)
        done += 1
    print(json.dumps({"rev": a.rev, "materialised": done, "missing_in_cache": missing, "hash_mismatch": bad}))
    return 0 if not bad else 2

if __name__ == "__main__":
    raise SystemExit(main())
