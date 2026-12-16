"""Reconcile the pinned MIML public comparison inventory with a corpus revision (owner instruction 2026-12-10, R2
gate-integration items 2 and 5). Hashes, counts and doc_ids only: no document or Manual text is ever printed.

    python -I tools/legal_audit/miml_public_reconcile.py --corpus-revision <40hex> --repo . --cache <DIR> \
        [--extra-blobs DIR ...] [--pin FILE] --out <json>          (store: MIMAMSA_MIML_STORE)
    ... --candidate-tsv <PUBLIC_COMPARISON_SET.tsv> --public-root NAME=DIR ...   (dry run before a rebuild)

``--candidate-tsv`` reconciles a proposed public comparison set instead of the pinned one (read with the builders' own
``miml_index_pin.public_inputs``, so the same rows are kept and the same files re-hashed); the record says
``inventory_source: CANDIDATE_TSV`` and carries no index pins. Only a pinned-inventory PASS clears the release.

Inputs, all read-only and offline:
  * the corpus revision from a content-addressed build cache (``<cache>/trees/<repo>/<rev>.json`` lists every file
    with its git blob id or LFS sha256; ``<cache>/index/<repo>/<rev>.json`` maps paths to ``<cache>/cas`` blobs).
    Every blob read is checked against the tree entry. ``--extra-blobs DIR`` supplies ``DIR/<corpus path>`` files the
    cache lacks, checked the same way;
  * the pinned index manifests, through ``miml_index_pin.verify`` (both artefacts must verify and record the same
    public inventory);
  * the eligibility rule and registers of ``miml_public_eligibility`` (one rule for corpus admission and for the
    public comparison set).

Reads (G4): a document whose doc_id or corpus path is on the restricted register is decided without reading any blob;
an ineligible or unresolved document without an inventory row is decided from its metadata record without reading its
text (listed under ``decided_without_text``). Every other needed blob must be held locally and match the tree, or the
result is UNVERIFIED. No document is skipped.

Scope: corpus document texts ``data/text/<doc_id>.txt``. An inventory row is a corpus-text row when its recorded
path ends ``/text/<doc_id>.txt``; other rows (sections, OCR overlays, acquired non-corpus bodies) are counted under
``not_in_scope``.

Outcome lists (doc_ids):
  missing     eligible at the revision, no inventory row                      (corpus addition)
  stale       eligible, has rows, none with the revision's text sha256        (source correction)
  obsolete    inventory rows that must go: withdrawn (doc absent at the revision), now_ineligible (provenance class,
              host, marking changed), superseded_version (an older text sha256 of a document)
  restricted  restricted documents at the revision (correctly excluded); restricted_in_inventory if any has a row
  ineligible  {reason: doc_ids} admitted documents that are not public-eligible by rule (allowed)
  unresolved  {reason: doc_ids} eligibility undetermined by the registers

Identity of the revision (V3 successor corrective package 4.2, 2026-12-14; supersedes the rejected proposal d45d804f): ``corpus_tree_sha256`` hashes the cached
tree-listing file as it stands, and a build cache merges listings lazily, so two caches of the same revision can
hold different listing files (a cache that also fetched other prefixes lists more entries). It is kept unchanged.
``corpus_inputs_sha256`` is added beside it: the sha256 of the canonical list of every tree entry this reconciliation
depends on - each manifest matched by ``MANIFEST_RE``, each ``data/text/<doc_id>.txt`` and each
``data/meta/<doc_id>.json`` of those doc_ids (null when not listed) - as ``[path, blob_id, lfs_sha256, size]``.
It is computed from the same tree listing before any blob is read, so it cannot pass where the tree check fails.
Residual corrective (2026-12-14): a GENUINELY absent entry is ``[path, null]``; a listed entry whose identity is
malformed (not an object, or without a well-formed size and blob id / LFS sha256) is never projected as absent: the
result is UNVERIFIED (``CORPUS_TREE_MALFORMED``) and no inputs digest is produced, so a malformed identity and an absent
one can never share a digest.

Listing binding (integrity boundary closure 2, 2026-12-14): the dependency set is bound to authenticated listing
evidence, not to whatever keys a local tree file holds. Under each reconcile prefix (``LISTED_PREFIXES``) for which the
cached tree holds the build's prefix record (``prefix:<prefix>``, written by a live listing at the pinned revision),
the paths the reconciliation may see are exactly the files that record names: a tree entry under the prefix that the
record does not name is UNVERIFIED (``CORPUS_TREE_UNLISTED``), and a named file without a tree entry is UNVERIFIED
(``CORPUS_TREE_INCOMPLETE``); legitimate absence is absence from the authenticated record. ``corpus_listing_sha256``
hashes the canonical listing (``listing_sha256``); it is null when any prefix record is missing (an unbound listing),
and the build's consumer accepts a PASS only when it equals the listing its own S1 authenticated live.
The listing binds which paths exist, not what they are: ``corpus_dependency_sha256`` (``dependency_sha256``) hashes the
identities ``[path, blob_id, lfs_sha256, size]`` (``[path, null]`` when legitimately absent) of the complete dependency
set (``dependency_paths``: every reconcile path the bound records name plus ``data/manifest.csv``); the consumer requires
equality with the identities S1 listed live, so a consistent local substitution of a listed identity refuses (review of
71f3480c). Blob reads are still verified against those identities.

PASS (exit 0) only when missing, stale, obsolete, restricted_in_inventory and unresolved are all empty.
FAIL (exit 1) otherwise, or when the two indexes record different inventories or verification finds a restricted
item or excluded class in the inventory. UNVERIFIED (exit 2) when the store, pins, manifests or the revision's
files cannot be verified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_index_pin as P  # noqa: E402
import miml_public_eligibility as E  # noqa: E402
import miml_store  # noqa: E402

RECORD_KIND = "miml_public_reconcile"
DEFAULT_REPO_ID = "hariomahlawat/mimamsa-corpus"
ROW_DOC_RE = re.compile(r"(?:^|/)text/([^/]+)\.txt\Z")
LISTED_PREFIXES = ("data/manifest_additions/", "data/meta/", "data/text/")   # = the build's RECONCILE_PREFIXES
FAIL_CODES = {"MIML_RESTRICTED_IN_PUBLIC_SET", "MIML_EXCLUDED_CLASS_IN_PUBLIC_SET"}


class Unverified(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Revision:
    """Files of one corpus revision, every read checked against the revision's tree listing."""

    def __init__(self, cache: Path, revision: str, repo_id: str, extra: list[Path]):
        key = repo_id.replace("/", "--")
        tp, ip = cache / "trees" / key / f"{revision}.json", cache / "index" / key / f"{revision}.json"
        if not tp.is_file():
            raise Unverified("CORPUS_TREE_MISSING", "no cached tree listing for the corpus revision")
        self.tree_bytes = tp.read_bytes()
        self.tree = json.loads(self.tree_bytes.decode("utf-8"))
        self.index = json.loads(ip.read_text(encoding="utf-8")) if ip.is_file() else {}
        self.cas, self.extra = cache / "cas", extra
        if not isinstance(self.tree, dict):
            raise Unverified("CORPUS_TREE_MALFORMED", "the revision's tree listing is not a JSON object")
        self.listing = {}
        for pfx in LISTED_PREFIXES:
            rec = self.tree.get("prefix:" + pfx)
            if rec is None:
                continue
            files = rec.get("files") if isinstance(rec, dict) else None
            if not (isinstance(files, list) and all(isinstance(f, str) and f.startswith(pfx) for f in files)):
                raise Unverified("CORPUS_TREE_MALFORMED", f"the prefix listing record for {pfx} is malformed")
            under = {k for k in self.tree if not k.startswith("prefix:") and k.startswith(pfx)}
            if under - set(files):
                raise Unverified("CORPUS_TREE_UNLISTED", f"{len(under - set(files))} tree entr(y/ies) under {pfx} are "
                                 "not named by the authenticated prefix listing")
            if set(files) - under:
                raise Unverified("CORPUS_TREE_INCOMPLETE", f"the prefix listing for {pfx} names files without a tree entry")
            self.listing[pfx] = sorted(files)
        self.listing_bound = len(self.listing) == len(LISTED_PREFIXES)

    def paths(self, prefix: str) -> list[str]:
        return sorted(p for p in self.tree if p.startswith(prefix))

    def entry(self, path: str):
        """The tree identity of `path`: None when the revision genuinely does not list it; a well-formed entry
        otherwise. A listed path whose identity is malformed (not an object, or an object without a well-formed
        size and object id) is never treated as absent: it is UNVERIFIED (CORPUS_TREE_MALFORMED)."""
        if path not in self.tree:
            return None
        ent = self.tree[path]
        if not well_formed_entry(ent):
            raise Unverified("CORPUS_TREE_MALFORMED", f"the revision's tree lists {path} with a malformed identity")
        return ent

    def read(self, path: str) -> bytes | None:
        ent = self.entry(path)
        if ent is None:
            return None
        cands = []
        v = self.index.get(path)
        if v and re.fullmatch(r"[0-9a-f]{64}", v.get("sha256", "")):
            cands.append(self.cas / v["sha256"][:2] / v["sha256"])
        cands += [d / path for d in self.extra]
        for c in cands:
            if c.is_file():
                b = c.read_bytes()
                ok = (hashlib.sha256(b).hexdigest() == ent["lfs_sha256"]) if ent.get("lfs_sha256") else (git_blob_id(b) == ent.get("blob_id"))
                if not ok or (ent.get("size") is not None and len(b) != ent["size"]):
                    raise Unverified("CORPUS_BLOB_MISMATCH", f"a cached copy of {path} does not match the revision's tree")
                return b
        raise Unverified("CORPUS_BLOB_NOT_CACHED", f"{path} is listed at the revision but not held locally")


def corpus_inputs(rev: "Revision") -> list:
    """The tree entries the reconciliation depends on, canonical and sorted (see 'Identity of the revision')."""
    paths = {p for p in rev.paths("data/") if E.MANIFEST_RE.fullmatch(p)}
    for doc, tp in corpus_texts(rev):
        paths.update((tp, f"data/meta/{doc}.json"))
    out = []
    for p in sorted(paths):
        ent = rev.entry(p)   # absent -> [p, null]; malformed -> UNVERIFIED before any digest exists
        out.append([p, None] if ent is None else [p, ent.get("blob_id"), ent.get("lfs_sha256"), ent.get("size")])
    return out


def well_formed_entry(ent) -> bool:
    """A usable tree identity: an object with an integer size >= 0 and a git blob id (40 hex) and/or an LFS sha256
    (64 hex), every id present well-formed (the same rule as the build's fetch cache, hf_fetch._well_formed_tree_entry)."""
    if not isinstance(ent, dict):
        return False
    size, blob, lfs = ent.get("size"), ent.get("blob_id"), ent.get("lfs_sha256")
    if not (isinstance(size, int) and not isinstance(size, bool) and size >= 0):
        return False
    if blob is not None and not (isinstance(blob, str) and re.fullmatch(r"[0-9a-f]{40}", blob)):
        return False
    if lfs is not None and not (isinstance(lfs, str) and re.fullmatch(r"[0-9a-f]{64}", lfs)):
        return False
    return blob is not None or lfs is not None


RECONCILE_PATH_RE = re.compile(r"data/(?:text/[^/]+\.txt|meta/[^/]+\.json|manifest\.csv|manifest_additions/[^/]+_manifest\.csv)")


def dependency_paths(rev: "Revision") -> list[str]:
    """The reconciliation's complete dependency set under the bound listing: every reconcile path the prefix records
    name, plus the base admission manifest (the build derives the same set: kbuild real_corpus.reconcile_dependency_paths)."""
    return sorted({p for files in rev.listing.values() for p in files if RECONCILE_PATH_RE.fullmatch(p)} | {"data/manifest.csv"})


def dependency_sha256(rev: "Revision") -> tuple[str, int]:
    """Digest of the identities [path, blob_id, lfs_sha256, size] (or [path, null] when legitimately absent) of the
    complete dependency set; equality with S1's live-authenticated value binds what each dependency is (the build:
    real_corpus.reconcile_dependency_sha256). Malformed identities are UNVERIFIED before any digest (rev.entry)."""
    paths = dependency_paths(rev)
    rows = []
    for p in paths:
        ent = rev.entry(p)
        rows.append([p, None] if ent is None else [p, ent.get("blob_id"), ent.get("lfs_sha256"), ent.get("size")])
    return hashlib.sha256(json.dumps(rows, ensure_ascii=True, separators=(",", ":")).encode("ascii")).hexdigest(), len(paths)


def listing_sha256(listing: dict) -> str:
    """Canonical digest of the reconcile prefix listings {prefix: [paths]} (the build computes the same value from its
    live listing at S1: kbuild real_corpus.reconcile_listing_sha256)."""
    data = json.dumps(sorted([pfx, sorted(files)] for pfx, files in listing.items()), ensure_ascii=True,
                      separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def corpus_inputs_sha256(rev: "Revision") -> tuple[str, int]:
    ents = corpus_inputs(rev)
    data = json.dumps(ents, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest(), len(ents)


def pinned_inventory(store_root, pin, register_path) -> tuple[list, dict, list[str]]:
    """The public inventory recorded in both pinned manifests (must agree). Returns (inventory, pins, fail codes)."""
    if not store_root:
        raise Unverified("MIML_NO_STORE", f"no private store: set {miml_store.STORE_ENV}")
    pins, invs, fails = {}, {}, []
    for art in ("disclosure_index", "fingerprints"):
        try:
            rec = P.verify(store_root, art, pin=pin, restricted_register=register_path)["record"]
        except P.IndexUnverified as exc:
            if exc.code in FAIL_CODES:
                fails.append(exc.code)
                continue
            raise Unverified(exc.code, exc.message) from None
        mdata = (Path(store_root) / P.manifest_name(art)).read_bytes()
        if hashlib.sha256(mdata).hexdigest() != rec["manifest_sha256"]:
            raise Unverified("MIML_PIN_MISMATCH", f"{art} manifest changed during reconciliation")
        m = json.loads(mdata.decode("utf-8"))
        if not isinstance(m.get("public_inventory"), list):
            raise Unverified("MIML_PUBLIC_INVENTORY_UNRECORDED", f"{art} does not record its public inventory")
        pins[art] = rec["manifest_sha256"]
        pins["pin_file_sha256"] = rec["pin_file_sha256"]
        invs[art] = (m["public_inventory"], m.get("public_inventory_sha256"))
    if fails:
        return [], pins, fails
    if invs["disclosure_index"][1] != invs["fingerprints"][1]:
        return [], pins, ["INDEX_PUBLIC_INVENTORIES_DIFFER"]
    return invs["disclosure_index"][0], pins, []


def reconcile(*, revision: str, repo: Path, cache: Path, extra: list[Path], store_root, pin=None,
              repo_id: str = DEFAULT_REPO_ID, candidate_tsv: Path | None = None, roots: dict | None = None) -> dict:
    out = {"record_kind": RECORD_KIND, "corpus_revision": revision, "repo_id": repo_id,
           "tool_sha256": {f: E.lf_sha256((Path(__file__).resolve().parent / f).read_bytes())
                           for f in ("miml_public_reconcile.py", "miml_public_eligibility.py")}}
    try:
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise Unverified("BAD_REVISION", "corpus revision must be 40 lowercase hex")
        basis = E.load_basis(repo)
        out["provenance_register_revisions"] = basis["revisions"]
        rev = Revision(cache, revision, repo_id, extra)
        out["corpus_tree_sha256"] = hashlib.sha256(rev.tree_bytes).hexdigest()
        out["corpus_inputs_sha256"], out["corpus_inputs_count"] = corpus_inputs_sha256(rev)
        out["corpus_listing_sha256"] = listing_sha256(rev.listing) if rev.listing_bound else None
        out["corpus_dependency_sha256"], out["corpus_dependency_count"] = dependency_sha256(rev) if rev.listing_bound else (None, None)
        if candidate_tsv:
            try:
                inputs, _ = P.public_inputs((), Path(candidate_tsv), roots or {}, basis["restricted"])
            except P.IndexUnverified as exc:
                raise Unverified(exc.code, exc.message) from None
            inv, pins, fails = P.public_inventory_of(inputs), None, []
            out["inventory_source"] = "CANDIDATE_TSV"
        else:
            inv, pins, fails = pinned_inventory(store_root, pin, repo / E.BASIS_FILES["restricted_register"])
            out["inventory_source"] = "PINNED_INDEX_MANIFESTS"
        out["index_pins"] = pins
        out["public_inventory_sha256"] = P.inventory_sha256(inv) if not fails else None
        rows: dict[str, set[str]] = {}
        not_in_scope = 0
        for cls, rec, sha in inv:
            m = ROW_DOC_RE.search(rec)
            if m:
                rows.setdefault(m.group(1), set()).add(sha.lower())
            else:
                not_in_scope += 1
        admission = E.admission_records({p: rev.read(p) for p in rev.paths("data/") if E.MANIFEST_RE.fullmatch(p)})
        docs: dict[str, tuple] = {}
        text_not_read: dict[str, list[str]] = {}
        for doc, tp in corpus_texts(rev):
            ts, verdict, _tb, _meta = decide(rev, doc, tp, basis, admission, need_text=doc in rows)
            docs[doc] = (ts, verdict)
            if ts is None:
                text_not_read.setdefault(verdict[1], []).append(doc)
    except Unverified as exc:
        out.update(result="UNVERIFIED", code=exc.code, message=exc.message)
        return out
    eligible = {d for d, (_, (ok, _r)) in docs.items() if ok}
    missing = sorted(d for d in eligible if d not in rows)
    stale = sorted(d for d in eligible if d in rows and docs[d][0] not in rows[d])
    obsolete = {"withdrawn": sorted(d for d in rows if d not in docs),
                "now_ineligible": sorted(d for d in rows if d in docs and docs[d][1][0] is not True),
                "superseded_version": sorted(d for d in rows if d in eligible and rows[d] - {docs[d][0]})}
    restricted = sorted(d for d, (_, (_ok, r)) in docs.items() if r == "restricted_register")
    restricted_in_inv = sorted(d for d in restricted if d in rows)
    ineligible, unresolved = {}, {}
    for d, (_, (ok, r)) in sorted(docs.items()):
        if ok is False and r != "restricted_register":
            ineligible.setdefault(r, []).append(d)
        elif ok is None:
            unresolved.setdefault(r, []).append(d)
    n_obs = sum(len(v) for v in obsolete.values())
    if fails:
        result = "FAIL"
    else:
        result = "PASS" if not (missing or stale or n_obs or restricted_in_inv or unresolved) else "FAIL"
    out.update({
        "result": result, "fail_codes": fails,
        "counts": {"corpus_texts": len(docs), "eligible": len(eligible), "inventory_rows": len(inv),
                   "inventory_corpus_text_docs": len(rows), "not_in_scope": not_in_scope, "missing": len(missing),
                   "stale": len(stale), "obsolete": {k: len(v) for k, v in obsolete.items()}, "restricted": len(restricted),
                   "restricted_in_inventory": len(restricted_in_inv),
                   "ineligible": {k: len(v) for k, v in ineligible.items()},
                   "unresolved": {k: len(v) for k, v in unresolved.items()}},
        "missing": missing, "stale": stale, "obsolete": obsolete, "restricted": restricted,
        "restricted_in_inventory": restricted_in_inv, "ineligible": ineligible, "unresolved": unresolved,
        "decided_without_text": {k: sorted(v) for k, v in sorted(text_not_read.items())}})
    out["counts"]["decided_without_text"] = sum(len(v) for v in text_not_read.values())
    return out


def corpus_texts(rev: "Revision"):
    for tp in rev.paths("data/text/"):
        if tp.endswith(".txt") and "/" not in tp[len("data/text/"):]:
            yield tp[len("data/text/"):-4], tp


def decide(rev: "Revision", doc: str, tp: str, basis: dict, admission: dict, *, need_text: bool):
    """Eligibility of one corpus text, reading no more blobs than the decision needs (G4, 2026-12-10):
    a doc_id or corpus path on the restricted register is decided with no read; otherwise the metadata record is read,
    and the text is read only when the document is eligible by its metadata (its text sha256 must be known for
    missing/stale and is re-checked against the register) or when the inventory holds a row for it. A blob that is
    needed but not held locally is UNVERIFIED (never skipped). Returns (text sha256 or None, verdict, text, meta)."""
    if E.is_restricted(doc, None, None, basis):
        return None, (False, "restricted_register"), None, None
    mb = rev.read(f"data/meta/{doc}.json")
    meta = json.loads(mb.decode("utf-8")) if mb is not None else None
    verdict = E.eligibility(meta, None, basis, admission.get(doc), doc_id=doc)
    if verdict[0] is not True and not need_text:
        return None, verdict, None, meta
    tb = rev.read(tp)
    ts = hashlib.sha256(tb).hexdigest()
    return ts, E.eligibility(meta, ts, basis, admission.get(doc), doc_id=doc), tb, meta


def eligible_texts(*, revision: str, repo: Path, cache: Path, extra: list[Path], repo_id: str = DEFAULT_REPO_ID):
    """Yield (doc_id, corpus path, text sha256, text bytes, meta) for every public-eligible text at the revision: the
    rows a rebuild must hold. Shares the rule and the checked reads with ``reconcile``."""
    basis = E.load_basis(repo)
    rev = Revision(cache, revision, repo_id, extra)
    admission = E.admission_records({p: rev.read(p) for p in rev.paths("data/") if E.MANIFEST_RE.fullmatch(p)})
    for doc, tp in corpus_texts(rev):
        ts, verdict, tb, meta = decide(rev, doc, tp, basis, admission, need_text=False)
        if verdict[0] is True:
            yield doc, tp, ts, tb, meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--corpus-revision", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--extra-blobs", action="append", default=[])
    ap.add_argument("--pin")
    ap.add_argument("--repo-id", default=DEFAULT_REPO_ID)
    ap.add_argument("--candidate-tsv")
    ap.add_argument("--public-root", action="append", default=[], help="NAME=DIR for <NAME>/ in --candidate-tsv")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rep = reconcile(revision=a.corpus_revision, repo=Path(a.repo), cache=Path(a.cache), extra=[Path(x) for x in a.extra_blobs],
                    store_root=os.environ.get(miml_store.STORE_ENV), pin=a.pin, repo_id=a.repo_id,
                    candidate_tsv=a.candidate_tsv, roots={k: Path(v) for k, v in (r.split("=", 1) for r in a.public_root)})
    Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    summary = {k: rep.get(k) for k in ("result", "code", "fail_codes", "counts", "public_inventory_sha256")}
    print(json.dumps(summary, indent=1, sort_keys=True))
    return {"PASS": 0, "FAIL": 1}.get(rep["result"], 2)


if __name__ == "__main__":
    sys.exit(main())
