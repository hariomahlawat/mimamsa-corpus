"""Version 3.0 Stream A, preparatory step: independent verification of Codex's Cycle 16 corpus-engineering handover.

READ-ONLY. Every source is read in place; nothing is moved, modified, copied out, uploaded or built. Outputs:
  --out-local   (outside the repository): per-identity detail (may contain local paths; stays local)
  --out-summary (repository): sanitised counts and named exceptions only (no local paths, no titles)

Checks (each against a PRIMARY source, never the manifest's own summary):
  V0  package integrity: C16_CORPUS_HANDOVER_SHA256SUMS (CRLF tolerated)
  V1  manifest internal consistency: 8,422 records, unique SHA-256, memberships/statuses coherent
  V2  MKR-1 membership vs app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json (selected / served / excluded)
  V3  C14 preservation originals vs the pinned HF tree cache (content-addressed path == LFS sha256)
  V4  C15 v7 candidates vs the cached records.jsonl (its own sha256 re-verified)
  V5  C13 acquisitions vs the pinned HF tree cache (c13_a7_acquired)
  V6  preservation sets in the pinned tree NOT named by the handover: overlap with the union and with MKR-1
  V7  LOCAL originals: re-hash every recorded path in place (sha256 + bytes); compare with LOCAL_INVENTORY.jsonl
  V8  the 4,415 additional originals vs MKR-1: exact-binary overlap (expected none) and NON-BINDING candidate links
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

C15_SHA = "f4f1e4c3e91a50e0a87185c499382c6871281093bb96378d4805fab816ea87e2"
# Local locations are read from a paths file kept OUTSIDE the repository (--paths), so no local path is committed.
HANDOVER_DIR = RECOVERY_ROOT = TREE = C15_CAS = CAS_ROOT = LOCAL_INV = None  # set from --paths
EXPECTED_MANIFEST_SHA = "a9567b957e0508b738d749eb1f7a7f9d97cd7acd27e34aa1520a595899fcd36f"
SKIP_SUFFIXES = (".meta.json", ".txt", "SHA256SUMS", ".md", ".json", ".jsonl")


def sha_file(p: Path, chunk: int = 1 << 20) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with open(p, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def pop_of(r: dict) -> str:
    ms = r["memberships"]
    if "LOCAL_ORIGINAL_COLLECTION" in ms:
        return "LOCAL"
    if "C14_PRESERVATION" in ms:
        return "C14"
    if "C13_PUBLIC_SOURCE_ACQUISITION" in ms:
        return "C13"
    return "MKR1" if "MKR1_SELECTED" in ms else "OTHER"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="the v3 prep worktree (for OUTCOME_REGISTER.json)")
    ap.add_argument("--paths", required=True, help="local JSON: HANDOVER_DIR, RECOVERY_ROOT, TREE, C15_CAS, CAS_ROOT, LOCAL_INV")
    ap.add_argument("--out-local", required=True)
    ap.add_argument("--out-summary", required=True)
    ap.add_argument("--skip-rehash", action="store_true")
    a = ap.parse_args()
    global HANDOVER_DIR, RECOVERY_ROOT, TREE, C15_CAS, CAS_ROOT, LOCAL_INV
    _p = json.loads(Path(a.paths).read_text(encoding="utf-8"))
    HANDOVER_DIR, RECOVERY_ROOT, TREE, C15_CAS, CAS_ROOT, LOCAL_INV = (Path(_p[k]) for k in ("HANDOVER_DIR", "RECOVERY_ROOT", "TREE", "C15_CAS", "CAS_ROOT", "LOCAL_INV"))
    out_local = Path(a.out_local)
    out_local.mkdir(parents=True, exist_ok=True)
    checks: dict[str, dict] = {}
    exceptions: list[dict] = []

    # V0 package integrity
    v0 = []
    for line in (HANDOVER_DIR / "C16_CORPUS_HANDOVER_SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line.strip():
            want, rel = line.strip().split("  ", 1)
            got, _ = sha_file(RECOVERY_ROOT / rel)
            v0.append({"artefact": rel.rsplit("/", 1)[-1], "ok": got == want})
    checks["V0_package_integrity"] = {"ok": all(x["ok"] for x in v0), "artefacts": v0,
                                      "note": "SHA256SUMS has CRLF line endings; verified with CR stripped"}

    # V1 manifest
    mpath = HANDOVER_DIR / "C16_CORPUS_ENGINEERING_HANDOVER.json"
    msha, _ = sha_file(mpath)
    m = json.loads(mpath.read_bytes())
    recs = m["document_records"]
    by_sha = {r["original_sha256"]: r for r in recs}
    mem: dict[str, set] = collections.defaultdict(set)
    for r in recs:
        for x in r["memberships"]:
            mem[x].add(r["original_sha256"])
    status = collections.Counter(s for r in recs for s in r["handover_statuses"])
    incoherent = [r["original_sha256"] for r in recs
                  if ("ADDITIONAL_UNIQUE_ORIGINAL" in r["handover_statuses"]) == ("MKR1_SELECTED" in r["memberships"])
                  or ("ALREADY_INCORPORATED_IN_MKR1" in r["handover_statuses"]) != ("MKR1_SELECTED" in r["memberships"])]
    no_membership = [r["original_sha256"] for r in recs if not r["memberships"]]
    bad_sha = [s for s in by_sha if len(s) != 64 or any(c not in "0123456789abcdef" for c in s)]
    checks["V1_manifest_consistency"] = {
        "ok": msha == EXPECTED_MANIFEST_SHA and len(recs) == 8422 and len(by_sha) == 8422 and not incoherent and not no_membership and not bad_sha,
        "manifest_sha256_matches_certificate": msha == EXPECTED_MANIFEST_SHA,
        "records": len(recs), "distinct_sha256": len(by_sha),
        "memberships": {k: len(v) for k, v in sorted(mem.items())},
        "statuses": dict(sorted(status.items())),
        "status_membership_incoherent": len(incoherent), "records_without_membership": len(no_membership), "malformed_sha256": len(bad_sha),
    }

    # V2 MKR-1 (the outcome register carries original_sha256 = null for the 12 source-defect exclusions;
    # their raw digests are in UNOPENABLE_ORIGINALS.json, the build's own evidence)
    o = json.loads((Path(a.repo) / "app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json").read_bytes())
    u = json.loads((Path(a.repo) / "app/b1/evidence/c16_mkr1/UNOPENABLE_ORIGINALS.json").read_bytes())
    served = {d["original_sha256"] for d in o["documents"] if str(d["outcome"]).startswith("SERVED")}
    ex_ids = {d["doc_id"] for d in o["documents"] if str(d["outcome"]).startswith("EXCLUDED")}
    excluded = {x["raw_sha256"] for x in u["items"]}
    ex_ids_match = ex_ids == {x["doc_id"] for x in u["items"]}
    null_sha_only_excluded = all((d["original_sha256"] is None) == str(d["outcome"]).startswith("EXCLUDED") for d in o["documents"])
    sel = served | excluded
    checks["V2_mkr1_membership"] = {
        "ok": sel == mem["MKR1_SELECTED"] and served == mem["MKR1_SERVED_ORIGINAL"] and excluded == mem.get("MKR1_EXCLUDED_SOURCE_DEFECT", set())
              and ex_ids_match and null_sha_only_excluded,
        "outcome_register_documents": len(o["documents"]), "outcomes": dict(collections.Counter(d["outcome"] for d in o["documents"])),
        "selected_distinct_sha256": len(sel), "served_distinct_sha256": len(served), "excluded_distinct_sha256": len(excluded),
        "selected_equal": sel == mem["MKR1_SELECTED"], "served_equal": served == mem["MKR1_SERVED_ORIGINAL"],
        "excluded_equal": excluded == mem.get("MKR1_EXCLUDED_SOURCE_DEFECT", set()),
        "excluded_doc_ids_match_unopenable_register": ex_ids_match, "null_digest_only_on_exclusions": null_sha_only_excluded,
        "served_records_sharing_a_binary": sum(1 for d in o["documents"] if str(d["outcome"]).startswith("SERVED")) - len(served),
    }

    # V3 / V5 / V6 pinned tree. Preservation binaries are content-addressed: the parent directory is the SHA-256.
    # Large files are LFS (lfs_sha256 must equal the directory); small files are plain git blobs (no lfs digest):
    # those are byte-verified against the local content-addressed cache where a copy is present, else reported.
    tree = json.loads(TREE.read_bytes())
    sets: dict[str, set] = collections.defaultdict(set)
    c14, path_bad = set(), []
    blob_stats = collections.Counter()
    for p, v in tree.items():
        if not p.startswith("legal_knowledge/preservation/"):
            continue
        parts = p.split("/")
        coll, name, ident = parts[2], parts[-1], parts[-2]
        if name.endswith(SKIP_SUFFIXES) or len(ident) != 64 or any(c not in "0123456789abcdef" for c in ident):
            continue
        if coll.startswith("c14_") and not name.startswith("original."):
            continue
        sets[coll].add(ident)
        if coll.startswith("c14_"):
            c14.add(ident)
        if v.get("lfs_sha256") is not None:
            blob_stats["lfs_digest_equals_path"] += v["lfs_sha256"] == ident
            if v["lfs_sha256"] != ident:
                path_bad.append(p)
        else:
            cp = CAS_ROOT / ident[:2] / ident
            if cp.is_file():
                got, n = sha_file(cp)
                ok = got == ident and n == v.get("size")
                blob_stats["git_blob_cache_verified" if ok else "git_blob_cache_MISMATCH"] += 1
                if not ok:
                    path_bad.append(p)
            else:
                blob_stats["git_blob_not_in_local_cache"] += 1
    checks["V3_c14_vs_pinned_tree"] = {"ok": c14 == mem["C14_PRESERVATION"], "tree_c14_originals": len(c14),
                                       "equal": c14 == mem["C14_PRESERVATION"],
                                       "by_collection": {k: len(v) for k, v in sorted(sets.items()) if k.startswith("c14_")}}
    c13 = sets.get("c13_a7_acquired", set())
    checks["V5_c13_vs_pinned_tree"] = {"ok": c13 == mem["C13_PUBLIC_SOURCE_ACQUISITION"], "tree_c13_binaries": len(c13),
                                       "equal": c13 == mem["C13_PUBLIC_SOURCE_ACQUISITION"],
                                       "only_in_tree": len(c13 - mem["C13_PUBLIC_SOURCE_ACQUISITION"]),
                                       "only_in_manifest": len(mem["C13_PUBLIC_SOURCE_ACQUISITION"] - c13)}
    checks["V3a_tree_path_identity"] = {"ok": not path_bad, "path_or_cache_mismatch": len(path_bad), "binaries": dict(blob_stats),
                                        "note": "git-blob entries not in the local cache are identified by their content-addressed path only (no download made)"}
    union = set(by_sha)
    unnamed = {}
    for coll, s in sorted(sets.items()):
        if coll.startswith("c14_") or coll == "c13_a7_acquired":
            continue
        unnamed[coll] = {"binaries": len(s), "in_handover_union": len(s & union), "in_mkr1_selected": len(s & sel), "outside_union": len(s - union)}
        if s - union:
            exceptions.append({"id": f"UNNAMED_PRESERVATION_SET:{coll}", "count": len(s - union),
                               "note": "binaries in the pinned canonical tree's preservation area that are not in the 8,422 union"})
    checks["V6_unnamed_preservation_sets"] = {"ok": not any(v["outside_union"] for v in unnamed.values()), "sets": unnamed}

    # V4 C15
    c15b = C15_CAS.read_bytes()
    c15 = {json.loads(line)["original_sha256"] for line in c15b.splitlines() if line.strip()}
    checks["V4_c15_vs_cached_register"] = {"ok": hashlib.sha256(c15b).hexdigest() == C15_SHA and c15 == mem["C15_V7_CANDIDATE"],
                                           "register_sha256_ok": hashlib.sha256(c15b).hexdigest() == C15_SHA,
                                           "records_distinct_sha256": len(c15), "equal": c15 == mem["C15_V7_CANDIDATE"],
                                           "c15_subset_of_c14": c15 <= c14, "c14_only": len(c14 - c15)}

    # V7 LOCAL
    inv = {}
    for line in LOCAL_INV.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            inv[r["sha256"]] = r
    local = mem["LOCAL_ORIGINAL_COLLECTION"]
    rows, verdict = [], {}
    total_bytes = 0
    if not a.skip_rehash:
        for s in sorted(local):
            states = []
            for loc in by_sha[s]["locations"]:
                if not loc.get("path"):
                    continue
                p = Path(loc["path"])
                if not p.is_file():
                    states.append("MISSING"); rows.append({"sha256": s, "path": str(p), "state": "MISSING"}); continue
                got, n = sha_file(p)
                st = "OK" if got == s else "HASH_MISMATCH"
                if st == "OK" and by_sha[s].get("bytes") not in (None, n):
                    st = "SIZE_MISMATCH"
                states.append(st)
                rows.append({"sha256": s, "path": str(p), "state": st, "bytes": n})
                if st == "OK":
                    total_bytes += n
                    break
            verdict[s] = "OK" if "OK" in states else (states[0] if states else "NO_PATH")
    with open(out_local / "LOCAL_REHASH.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    vc = collections.Counter(verdict.values())
    checks["V7_local_rehash"] = {
        "ok": set(inv) == local and (a.skip_rehash or (vc.get("OK", 0) == len(local) and total_bytes == m["population_summary"]["local_bytes"])),
        "rehashed": not a.skip_rehash, "local_identities": len(local), "inventory_identities": len(inv), "inventory_equal": set(inv) == local,
        "verdicts": dict(vc), "bytes_verified": total_bytes, "bytes_expected": m["population_summary"]["local_bytes"],
    }

    # V8 additional originals vs MKR-1
    additional = {s for s, r in by_sha.items() if "ADDITIONAL_UNIQUE_ORIGINAL" in r["handover_statuses"]}
    by_pop = collections.Counter(pop_of(by_sha[s]) for s in additional)
    mkr1_ids = {d["doc_id"] for d in o["documents"]}
    shared_ids = sorted({i for s in additional for i in by_sha[s]["document_ids"]} & mkr1_ids)
    flags = collections.Counter()
    cand = []
    for s in additional & local:
        r = inv.get(s, {})
        ce, ct, hr = (r.get("canonical_exact") is True), (r.get("canonical_text_match") is True), (r.get("historical_recovery_hash_match") is True)
        flags[f"canonical_exact={ce},canonical_text_match={ct},historical_recovery_hash_match={hr}"] += 1
        if ce or ct or hr:
            cand.append({"sha256": s, "canonical_exact": ce, "canonical_text_match": ct, "historical_recovery_hash_match": hr,
                         "candidate_document_type": r.get("candidate_document_type"), "disposition": r.get("disposition")})
    with open(out_local / "MKR1_CANDIDATE_LINKS.jsonl", "w", encoding="utf-8") as f:
        for x in cand:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    disp = collections.Counter()
    fmt = collections.Counter()
    for s in additional:
        r = by_sha[s]
        pr = r.get("processing", {})
        d1 = pr.get("local_v5", {}).get("disposition") or pr.get("c14_preservation", {}).get("status") or "-"
        d2 = pr.get("document_access_r2", {}).get("derivative_access_disposition") or "-"
        disp[f"{pop_of(r)} | {d1} | {d2}"] += 1
        fmt[f"{pop_of(r)} | {r.get('mime_or_format')}"] += 1
    stat_add = collections.Counter(st for s in additional for st in by_sha[s]["handover_statuses"])
    checks["V8_additional_vs_mkr1"] = {
        "ok": len(additional) == 4415 and not (additional & sel),
        "additional": len(additional), "by_population": dict(by_pop),
        "exact_binary_overlap_with_mkr1_selected": len(additional & sel),
        "doc_ids_shared_with_mkr1": len(shared_ids),
        "local_candidate_flags": dict(sorted(flags.items())), "local_items_with_any_candidate_link": len(cand),
        "statuses_of_additional": dict(sorted(stat_add.items())),
        "dispositions(population | disposition | derivative_access)": dict(sorted(disp.items())),
        "formats(population | format)": dict(sorted(fmt.items())),
    }
    if shared_ids:
        exceptions.append({"id": "DOC_ID_SHARED_WITH_MKR1", "count": len(shared_ids),
                           "note": "additional originals carrying a doc id MKR-1 also uses (different binary): candidate links only"})

    summary = {"schema": "mimamsa.v3.streamA.handover-verification/1", "mode": "READ_ONLY",
               "handover_manifest_sha256": msha, "checks": checks, "named_exceptions": exceptions,
               "all_ok": all(c["ok"] for c in checks.values())}
    integrity = all(c["ok"] for k, c in checks.items() if not k.startswith("V6_"))
    summary["verdict"] = ("VERIFIED" if summary["all_ok"] else
                          "VERIFIED_WITH_NAMED_EXCEPTIONS" if integrity and exceptions else "NOT_VERIFIED")
    text = json.dumps(summary, indent=1, sort_keys=True)
    import os, re
    home = Path(os.path.expanduser("~")).name
    assert not re.search(r"\b[A-Za-z]:\\\\", text), "summary would leak a local path"
    assert not home or home not in text, "summary would leak the local user name"
    Path(a.out_summary).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out_summary).write_text(text + "\n", encoding="utf-8")
    print(json.dumps({k: v["ok"] for k, v in checks.items()}, indent=1), "\nall_ok", summary["all_ok"], "\nexceptions", len(exceptions))
    return 0


if __name__ == "__main__":
    sys.exit(main())
