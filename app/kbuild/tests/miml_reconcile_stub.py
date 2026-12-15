#!/usr/bin/env python3
"""TEST STUB of C4's public-inventory reconcile tool (tools/legal_audit/miml_public_reconcile.py, c9ec86d0), for kbuild
builds over the CP-1 fixture: the fixture mirror is not a content-addressed corpus cache, so the real tool would return
UNVERIFIED there. kbuild reaches the stub only through the DEVELOPMENT-only MIMAMSA_MIML_RECONCILE_TOOL override that
conftest sets. The planted negatives (a)-(d) run the REAL tool (test_r2_gate_integration.py, C4's synthetic fixture).

    python -I miml_reconcile_stub.py --corpus-revision <40hex> --repo <repo> --repo-id <id> --cache <dir> --out <json>

Report in the real tool's shape (counts, top-level doc-id lists, obsolete {withdrawn, now_ineligible,
superseded_version}, ineligible / unresolved {reason: [doc_id]}). Toy model (fixture JSON named by
MIMAMSA_TEST_RECONCILE_FIXTURE; none = an empty, reconciled inventory):
    {"inventory": [doc_id, ...], "corpus": {<40hex>: [doc_id, ...]},
     "override": {...} keys merged into the report last (malformed-report tests), "exit": forced exit code}
Index pins and public inventory hashes: the AUTHENTICATED values of the synthetic store (miml_index_pin.verify); the
synthetic store's two artefacts record different inventory hashes, so the stub reports them per artefact (the real
tool reports one string and FAILs when they differ).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    for a_ in ("--corpus-revision", "--repo", "--repo-id", "--cache", "--out"):
        ap.add_argument(a_, required=True)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(a.repo) / "tools" / "legal_audit"))
    import miml_index_pin as P
    ms = importlib.util.spec_from_file_location("elig", os.environ["MIMAMSA_MIML_ELIGIBILITY_MODULE"])
    E = importlib.util.module_from_spec(ms)
    ms.loader.exec_module(E)
    fx_path = os.environ.get("MIMAMSA_TEST_RECONCILE_FIXTURE")
    fx = json.loads(Path(fx_path).read_text(encoding="utf-8")) if fx_path else {}
    rep = {"record_kind": "miml_public_reconcile", "corpus_revision": a.corpus_revision, "repo_id": a.repo_id,
           "tool_sha256": {"stub": "0" * 64}, "provenance_register_revisions": E.load_basis(Path(a.repo))["revisions"],
           "inventory_source": "PINNED_INDEX_MANIFESTS"}
    # revision identities (shape of the real tool's corpus_tree_sha256 / corpus_inputs_sha256 / corpus_inputs_count):
    # the cached listing's sha256 when one exists, else a deterministic synthetic value for the fixture mirror
    import hashlib
    tp = Path(a.cache) / "trees" / a.repo_id.replace("/", "--") / f"{a.corpus_revision}.json"
    tree = tp.read_bytes() if tp.is_file() else b"fixture-mirror:" + a.corpus_revision.encode()
    rep.update(corpus_tree_sha256=hashlib.sha256(tree).hexdigest(),
               corpus_inputs_sha256=hashlib.sha256(b"inputs:" + tree).hexdigest(), corpus_inputs_count=0)
    # the reconcile listing, computed exactly as the real tool does from the cached prefix records (None when any of
    # the three is absent: an unbound listing, which the real-source consumer refuses)
    listing = {}
    if tp.is_file():
        t = json.loads(tree)
        for pfx in ("data/manifest_additions/", "data/meta/", "data/text/"):
            r = t.get("prefix:" + pfx)
            if isinstance(r, dict) and isinstance(r.get("files"), list):
                listing[pfx] = sorted(r["files"])
    rep["corpus_listing_sha256"] = (hashlib.sha256(json.dumps(sorted([k, v] for k, v in listing.items()), ensure_ascii=True,
                                                              separators=(",", ":")).encode("ascii")).hexdigest()
                                    if len(listing) == 3 else None)
    # the dependency identities, computed exactly as the real tool does (dependency_sha256)
    rep["corpus_dependency_sha256"] = rep["corpus_dependency_count"] = None
    if len(listing) == 3:
        import re
        rp = re.compile(r"data/(?:text/[^/]+\.txt|meta/[^/]+\.json|manifest\.csv|manifest_additions/[^/]+_manifest\.csv)")
        deps = sorted({p for fs in listing.values() for p in fs if rp.fullmatch(p)} | {"data/manifest.csv"})
        rows = [[p, None] if p not in t else [p, t[p].get("blob_id"), t[p].get("lfs_sha256"), t[p].get("size")] for p in deps]
        rep["corpus_dependency_sha256"] = hashlib.sha256(json.dumps(rows, ensure_ascii=True, separators=(",", ":")).encode("ascii")).hexdigest()
        rep["corpus_dependency_count"] = len(deps)
    corpora = fx.get("corpus")
    if not Path(a.cache).is_dir() or (corpora is not None and a.corpus_revision not in corpora):
        rep.update(result="UNVERIFIED", code="CORPUS_TREE_MISSING", message="no cached tree listing for the corpus revision")
        return _write(Path(a.out), rep, fx)
    try:
        recs = {art: P.verify(os.environ.get("MIMAMSA_MIML_STORE"), art)["record"] for art in ("disclosure_index", "fingerprints")}
    except P.IndexUnverified as exc:
        rep.update(result="UNVERIFIED", code=exc.code, message=exc.message)
        return _write(Path(a.out), rep, fx)
    rep["index_pins"] = {"disclosure_index": recs["disclosure_index"]["manifest_sha256"],
                         "fingerprints": recs["fingerprints"]["manifest_sha256"],
                         "pin_file_sha256": recs["disclosure_index"]["pin_file_sha256"]}
    rep["public_inventory_sha256"] = {art: recs[art]["public_inventory_sha256"] for art in recs}
    inv, docs = set(fx.get("inventory", [])), set((corpora or {}).get(a.corpus_revision, []))
    missing, withdrawn = sorted(docs - inv), sorted(inv - docs)
    obsolete = {"withdrawn": withdrawn, "now_ineligible": [], "superseded_version": []}
    rep.update(result="PASS" if not (missing or withdrawn) else "FAIL", fail_codes=[],
               counts={"corpus_texts": len(docs), "eligible": len(docs), "inventory_rows": len(inv),
                       "inventory_corpus_text_docs": len(inv), "not_in_scope": 0, "missing": len(missing), "stale": 0,
                       "obsolete": {k: len(v) for k, v in obsolete.items()}, "restricted": 0, "restricted_in_inventory": 0,
                       "ineligible": {}, "unresolved": {}},
               missing=missing, stale=[], obsolete=obsolete, restricted=[], restricted_in_inventory=[], ineligible={}, unresolved={})
    return _write(Path(a.out), rep, fx)


def _write(out: Path, rep: dict, fx: dict) -> int:
    rep.update(fx.get("override") or {})
    out.write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"PASS": 0, "FAIL": 1}.get(rep.get("result"), 2) if "exit" not in fx else int(fx["exit"])


if __name__ == "__main__":
    raise SystemExit(main())
