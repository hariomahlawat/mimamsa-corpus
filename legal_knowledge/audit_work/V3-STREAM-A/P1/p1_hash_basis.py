"""V3A-11: the exact-bytes hash basis of every binary in the P1 inventory (H-G1). Offline; reads only.

The P1 registers identify binaries by SHA-256. Some of those digests were first known only from a 64-hex segment in
a pinned-tree path (a name, not a hash of the bytes). This tool states, per binary, what actually establishes that the
digest is the SHA-256 of the exact bytes, and refuses what cannot be established:

  EXACT_LFS_SHA256_AT_PIN      an original path at the pinned revision whose LFS oid (sha256 of the exact bytes,
                               recorded by the hub at that commit) equals the digest. Retrieval reference: rev + path.
  PIN_BLOB_LEDGER_VERIFIED     a git-blob original whose bytes were hashed in a committed ledger row (path, tree blob
                               id, sha256, BYTE_VERIFIED): sha256(bytes) = digest AND git blob sha1 = the pinned tree's
                               blob id. Ledgers: P2/LEGACY_PATH_RECONCILIATION.jsonl, P1/P1_PATH_BYTE_LEDGER.jsonl
                               (rows verified from local caches by --write-ledger) and any --ledger given.
  PIN_BLOB_BYTES_VERIFIED_HERE a git-blob original whose bytes were found in a local content-addressed cache and
                               verified the same way now (sha256, git blob sha1, size). No network.
  LOCAL_PRODUCER_EXACT_BYTES   local custody only: the digest the generation-v5 producer computed on the file bytes,
                               pinned by that inventory's file sha256 (P1 summary input); with --local-root the bytes
                               are re-hashed here instead (LOCAL_REHASHED_EXACT_BYTES).
  UNVERIFIED_PATH_CLAIM        only a path segment names the digest at the pin; no per-path byte proof is held.
                               P1_PINNED_READ.json attests these in aggregate only, so they are NOT counted verified.
  NO_PINNED_ORIGINAL           no original path at the pin carries the digest (and not local custody).
Refusals (exit 2): a ledger row or cache bytes that contradict the digest or the tree; duplicate register rows;
a binary in two custody classes. --require-complete also fails (exit 1) when any binary is not verified.

It also reports the population that the source-path constraint leaves out: tree originals outside the two pinned
namespaces, and byte-verified legacy originals that are not P1 binaries (by area; no names).

    python -I p1_hash_basis.py --repo <repo> --tree <pinned tree json> [--cas <dir> ...] [--ledger <jsonl> ...]
        [--local-gen <generation-v5 dir>] [--local-root <dir>] --out <P1 dir> [--check] [--require-complete]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_p1_inventory import (CANONICAL, PIN_NAMESPACES, HEX64, Refused, path_role, read_pinned,  # noqa: E402
                                unique_by, dumps, sha_file)

SCHEMA = "mimamsa.v3.streamA.p1-hash-basis/1"
P1 = "legal_knowledge/audit_work/V3-STREAM-A/P1"
LEGACY = "legal_knowledge/audit_work/V3-STREAM-A/P2/LEGACY_PATH_RECONCILIATION.jsonl"
OWN_LEDGER = "P1_PATH_BYTE_LEDGER.jsonl"   # rows verified here from local caches, committed so --check needs no cache
VERIFIED = {"EXACT_LFS_SHA256_AT_PIN", "PIN_BLOB_LEDGER_VERIFIED", "PIN_BLOB_BYTES_VERIFIED_HERE",
            "LOCAL_PRODUCER_EXACT_BYTES", "LOCAL_REHASHED_EXACT_BYTES"}
RANK = ["EXACT_LFS_SHA256_AT_PIN", "PIN_BLOB_LEDGER_VERIFIED", "PIN_BLOB_BYTES_VERIFIED_HERE"]


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def rows_of(b: bytes, label: str) -> list[dict]:
    return [json.loads(x) for x in b.decode("utf-8").splitlines() if x.strip()]


def load_ledgers(paths: list[Path], tree: dict) -> dict[str, dict]:
    """path -> verified row. A row that contradicts the pinned tree or its own path digest is refused."""
    out = {}
    for lp in paths:
        for i, r in enumerate(rows_of(read_pinned(lp, lp.name), lp.name)):
            p = r["path"]
            if r.get("verdict") != "BYTE_VERIFIED":
                raise Refused("REFUSED_LEDGER_ROW_NOT_BYTE_VERIFIED", ledger=lp.name, row=i, verdict=r.get("verdict"))
            e = tree.get(p)
            if e is None:
                raise Refused("REFUSED_LEDGER_PATH_NOT_AT_PIN", ledger=lp.name, row=i)
            if r.get("blob_id") != e.get("blob_id") or (r.get("bytes") is not None and r["bytes"] != e.get("size")):
                raise Refused("REFUSED_LEDGER_CONTRADICTS_TREE", ledger=lp.name, row=i, path=p)
            segs = set(HEX64.findall(p))
            if path_role(p) == "original" and segs and r["sha256"] not in segs:
                raise Refused("REFUSED_LEDGER_CONTRADICTS_PATH_DIGEST", ledger=lp.name, row=i, path=p)
            if p in out and out[p]["sha256"] != r["sha256"]:
                raise Refused("REFUSED_LEDGER_DUPLICATE_PATH_DISAGREES", ledger=lp.name, row=i, path=p)
            out[p] = r
    return out


def originals_at_pin(tree: dict) -> dict[str, list[str]]:
    """sha256 -> original paths: LFS oid of any path, or the digest segment of an original-role pinned path."""
    out = collections.defaultdict(list)
    for p, e in tree.items():
        if e.get("lfs_sha256"):
            out[e["lfs_sha256"]].append(p)
        if p.startswith(PIN_NAMESPACES) and path_role(p) == "original":
            for s in set(HEX64.findall(p)) - {e.get("lfs_sha256")}:
                out[s].append(p)
    return out


def cas_bytes(roots: list[Path], digest: str):
    for r in roots:
        f = r / digest[:2] / digest
        if f.is_file():
            return f.read_bytes()
    return None


def basis_for_path(p: str, digest: str, tree: dict, ledger: dict, roots: list[Path], verified_here: list) -> tuple[str, str | None]:
    e = tree[p]
    if e.get("lfs_sha256") == digest:
        return "EXACT_LFS_SHA256_AT_PIN", None
    if e.get("lfs_sha256"):
        raise Refused("REFUSED_PATH_DIGEST_CONTRADICTS_LFS", path=p)
    if p in ledger:
        if ledger[p]["sha256"] != digest:
            raise Refused("REFUSED_LEDGER_SHA_DISAGREES", path=p)
        return "PIN_BLOB_LEDGER_VERIFIED", None
    b = cas_bytes(roots, digest)
    if b is not None:
        if hashlib.sha256(b).hexdigest() != digest or git_blob_sha1(b) != e.get("blob_id") or len(b) != e.get("size"):
            raise Refused("REFUSED_CACHE_BYTES_CONTRADICT_PIN", path=p)
        verified_here.append({"path": p, "blob_id": e.get("blob_id"), "sha256": digest, "bytes": len(b),
                              "byte_source": "LOCAL_CAS", "verdict": "BYTE_VERIFIED", "revision": CANONICAL})
        return "PIN_BLOB_BYTES_VERIFIED_HERE", None
    return "UNVERIFIED_PATH_CLAIM", None


def build(repo: Path, tree: dict, roots: list[Path], ledgers: list[Path], local_gen: Path | None,
          local_root: Path | None) -> dict:
    binreg = rows_of(read_pinned(repo / P1 / "BINARY_REGISTER.jsonl", "BINARY_REGISTER.jsonl"), "BINARY_REGISTER")
    bins = unique_by(binreg, lambda r: r["sha256"], "BINARY_REGISTER sha256")
    obs = rows_of(read_pinned(repo / P1 / "OBSERVATION_REGISTER.jsonl", "OBSERVATION_REGISTER.jsonl"), "OBSERVATION_REGISTER")
    unique_by(obs, lambda o: (o["sha256"], o["observation_source"], dumps(o["locator"])), "OBSERVATION_REGISTER")
    default = [repo / LEGACY] + ([repo / P1 / OWN_LEDGER] if (repo / P1 / OWN_LEDGER).is_file() else [])
    ledgers = default + [x for x in ledgers if x.resolve() not in {d.resolve() for d in default}]
    ledger = load_ledgers(ledgers, tree)
    verified_here: list = []
    orig = originals_at_pin(tree)
    local = {}
    if local_gen is not None:
        local = {r["sha256"]: r for r in unique_by(
            [json.loads(x) for x in open(local_gen / "LEGAL_IDENTITY_ASSESSMENT.jsonl", encoding="utf-8") if x.strip()],
            lambda r: r["sha256"], "LEGAL_IDENTITY_ASSESSMENT sha256").values()}
    out_rows, exceptions = [], []
    for s in sorted(bins):
        b = bins[s]
        custody = b["custody"]
        row = {"sha256": s, "custody": custody, "bytes": b["bytes"], "p1_outcome": b["p1_outcome"]}
        if custody == "LOCAL_OFFLINE_ONLY":
            lr = local.get(s)
            if lr is None:
                row.update(basis="LOCAL_NOT_CHECKED" if local_gen is None else "LOCAL_RECORD_MISSING", original_paths_at_pin=0)
            elif lr.get("size_bytes") != b["bytes"]:
                raise Refused("REFUSED_LOCAL_SIZE_DISAGREES", sha256=s)
            elif local_root is not None:
                f = local_root / lr["relative_path"]
                if not f.is_file():
                    row.update(basis="LOCAL_FILE_MISSING", original_paths_at_pin=0)
                elif sha_file(f) != s:
                    raise Refused("REFUSED_LOCAL_BYTES_DISAGREE", sha256=s)
                else:
                    row.update(basis="LOCAL_REHASHED_EXACT_BYTES", original_paths_at_pin=0)
            else:
                row.update(basis="LOCAL_PRODUCER_EXACT_BYTES", original_paths_at_pin=0)
        else:
            ps = sorted(orig.get(s, []))
            found = [basis_for_path(p, s, tree, ledger, roots, verified_here)[0] for p in ps]
            sizes = {tree[p]["size"] for p in ps}
            if len(sizes) > 1:
                raise Refused("REFUSED_ORIGINAL_SIZE_DISAGREES", sha256=s)
            if sizes and b["bytes"] not in sizes:
                raise Refused("REFUSED_REGISTER_SIZE_NOT_PINNED_SIZE", sha256=s)
            best = next((k for k in RANK if k in found), "UNVERIFIED_PATH_CLAIM" if found else "NO_PINNED_ORIGINAL")
            row.update(basis=best, original_paths_at_pin=len(ps))
        row["verified_exact_bytes"] = row["basis"] in VERIFIED
        if not row["verified_exact_bytes"]:
            exceptions.append({"code": row["basis"], "sha256": s, "p1_outcome": b["p1_outcome"]})
        out_rows.append(row)
    # observations point at pinned paths that exist and carry the observed digest
    obs_bad = 0
    for o in obs:
        for p in (o.get("locator") or {}).get("hf_paths") or []:
            if p not in tree or o["sha256"] not in set(HEX64.findall(p)) | {tree[p].get("lfs_sha256")}:
                obs_bad += 1
    if obs_bad:
        raise Refused("REFUSED_OBSERVATION_LOCATOR_NOT_AT_PIN", count=obs_bad)
    # the population the source-path constraint leaves out (aggregates only)
    regset = set(bins)
    outside_ns = collections.Counter()
    for p, e in tree.items():
        if e.get("lfs_sha256") and not p.startswith(PIN_NAMESPACES) and e["lfs_sha256"] not in regset \
                and not p.startswith(("data/text/", "data/meta", "data/sections/", "data/text_ocr/")):
            outside_ns["/".join(p.split("/")[:2])] += 1
    legacy_outside = collections.Counter("/".join(r["path"].split("/")[:3]) for r in ledger.values() if r["sha256"] not in regset)
    summary = {
        "schema": SCHEMA, "canonical_tree_revision": CANONICAL,
        "inputs": {"binary_register_sha256": hashlib.sha256(read_pinned(repo / P1 / "BINARY_REGISTER.jsonl", "b")).hexdigest(),
                   "observation_register_sha256": hashlib.sha256(read_pinned(repo / P1 / "OBSERVATION_REGISTER.jsonl", "o")).hexdigest(),
                   "ledgers_sha256": sorted(sha_file(x) for x in ledgers),
                   "local_inventory_checked": local_gen is not None, "local_rehash": local_root is not None},
        "binaries": len(out_rows),
        "by_basis": dict(sorted(collections.Counter(r["basis"] for r in out_rows).items())),
        "by_basis_and_outcome": {f"{k[0]} | {k[1]}": v for k, v in sorted(collections.Counter(
            (r["basis"], r["p1_outcome"]) for r in out_rows).items())},
        "verified_exact_bytes": sum(r["verified_exact_bytes"] for r in out_rows),
        "not_verified": len(exceptions),
        "observations_checked": len(obs),
        "omitted_by_source_path_constraint": {
            "lfs_objects_outside_pinned_namespaces_not_in_p1_by_area": dict(sorted(outside_ns.items())),
            "byte_verified_legacy_originals_not_in_p1_by_area": dict(sorted(legacy_outside.items())),
            "note": "Recorded for scope disposition; no admission, relevance or identity decision is made here."},
        "not_decided_here": "admission, legal identity, work identity; the P1 registers are unchanged by this tool",
    }
    return {"rows": out_rows, "summary": summary, "verified_here": sorted(verified_here, key=lambda r: r["path"])}


def render(res: dict) -> dict[str, bytes]:
    body = "".join(dumps(r) + "\n" for r in res["rows"]).encode("utf-8")
    s = dict(res["summary"])
    s["outputs"] = {"P1_HASH_BASIS.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "rows": body.count(b"\n")}}
    return {"P1_HASH_BASIS.jsonl": body,
            "P1_HASH_BASIS_SUMMARY.json": (json.dumps(s, indent=1, sort_keys=True) + "\n").encode("utf-8")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--cas", action="append", default=[])
    ap.add_argument("--ledger", action="append", default=[])
    ap.add_argument("--local-gen")
    ap.add_argument("--local-root")
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--require-complete", action="store_true")
    ap.add_argument("--write-ledger", help="append the rows verified here from local caches to this ledger file")
    a = ap.parse_args(argv)
    try:
        res = build(Path(a.repo), json.loads(Path(a.tree).read_text(encoding="utf-8")), [Path(x) for x in a.cas],
                    [Path(x) for x in a.ledger], Path(a.local_gen) if a.local_gen else None,
                    Path(a.local_root) if a.local_root else None)
    except Refused as e:
        print("REFUSED", e)
        return 2
    if a.write_ledger and res["verified_here"]:
        lp = Path(a.write_ledger)
        old = lp.read_bytes() if lp.is_file() else b""
        new = "".join(dumps(r) + "\n" for r in res["verified_here"]).encode("utf-8")
        lp.write_bytes(old + new)
        print("LEDGER", len(res["verified_here"]), "rows appended; rerun to record them as PIN_BLOB_LEDGER_VERIFIED")
        return 0
    files = render(res)
    out = Path(a.out)
    if a.check:
        bad = [n for n, b in files.items() if not (out / n).is_file() or (out / n).read_bytes() != b]
        print("CHECK", "FAIL " + ",".join(bad) if bad else "OK")
        if bad:
            return 1
    else:
        out.mkdir(parents=True, exist_ok=True)
        for n, b in files.items():
            (out / n).write_bytes(b)
    print(json.dumps({k: res["summary"][k] for k in ("binaries", "by_basis", "verified_exact_bytes", "not_verified")}, indent=1))
    if a.require_complete and res["summary"]["not_verified"]:
        print("INCOMPLETE", res["summary"]["not_verified"], "binaries lack an exact-bytes basis")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
