"""FROZEN REFERENCE: the S3-A importer (fa69e18b) with parsed records held in memory, kept verbatim for the C16 S4-02
parity check only (`parity.py`; MIMAMSA_IMPORTER_PARITY=1). Never called on the import path. Crash points are no-ops
here (a parity run never consumes a test's crash or tamper hook); helpers shared with the live importer are imported.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from mimamsa_contract.bundle import validate_bundle

from .importer import (ACTIVATION_JOURNAL, LATCH, MATERIALIZED_FORMAT, RESEARCH_PREFIX, ImporterError, ImportResult,
                       _detect_type, _fsync_dir, _page_count, _sha, _site_mode, _split_pages, _write_atomic,
                       active_generation, journal_managed)
from .streaming import BlobChanged, BlobIndex, PageCache, PathFiles, VerifiedFile, sha256_path


def _crashpoint(name: str):
    """No-op in the reference (see the module docstring)."""


def _jsonl(path: Path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _records(root: Path, manifest: dict, kind: str):
    out = []
    for f in manifest.get("files", []):
        if f.get("kind") == kind:
            out += _jsonl(root / f["path"])
    return out


def _research_files(bundle: Path, manifest: dict, register) -> tuple[dict[str, bytes], list[tuple[str, str]]]:
    """Signed, checksummed `report` files under research/ (JSONL research aids such as A4 provision versions).
    They are not source evidence: the importer only re-checks the restricted register on every line (fail closed for
    the whole file) and copies them verbatim; the application resolves any copy/page they name against the verified
    copies of the active generation and labels them AUTOMATED_CANDIDATE_NOT_VERIFIED."""
    from mimamsa_contract.restricted import load_register
    reg = register or load_register()
    keep, rejected = {}, []
    for f in manifest.get("files", []):
        rel = f.get("path", "")
        if f.get("kind") != "report" or not rel.startswith(RESEARCH_PREFIX) or not rel.endswith(".jsonl"):
            continue
        data = (bundle / rel).read_bytes()
        try:
            lines = [json.loads(x) for x in data.decode("utf-8").splitlines() if x.strip()]
        except (UnicodeDecodeError, ValueError):
            rejected.append((rel, "research file is not valid UTF-8 JSONL"))
            continue
        if reg.match(path=rel) or any(reg.deep_match(x) for x in lines):
            rejected.append((rel, "research file references restricted material"))
            continue
        keep[rel] = data
    return keep, rejected


def _materialize(gdir: Path, manifest: dict, docs, derived, cands, texts: dict, verified: dict, research: dict, extra=None):
    """Write the verified records and verified derivative text into the (temporary) generation directory, so that a
    serving process reads only importer-verified evidence from the ACTIVE generation (plus vault originals). Items
    that are UNRESOLVED are never written. Same fsync discipline as generation.json; the directory is renamed into
    place as a whole, so a crash leaves either nothing or a complete generation."""
    ok_docs = set(verified["documents"])
    ok_der = set(verified["derived_text"])
    ok_cand = set(verified["candidates"])

    def did(t):
        return f"{t['doc_id']}@{t['pipeline']['name']}/{t['pipeline']['version']}"

    out = {
        "records/documents.jsonl": [d for d in docs if d["doc_id"] in ok_docs],
        "records/derived_text.jsonl": [t for t in derived if did(t) in ok_der],
        "records/candidates.jsonl": [c for c in cands if c["candidate_id"] in ok_cand],
    }
    files = {rel: "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in recs).encode("utf-8")
             for rel, recs in out.items()}
    for t in out["records/derived_text.jsonl"]:   # streamed: re-hashed against the verified text_sha256 while copying
        dst = gdir / f"derived/{t['text_sha256']}.txt"
        if isinstance(texts, PathFiles):
            texts.copy_to(t["text_path"], dst, t["text_sha256"])
        else:
            files[f"derived/{t['text_sha256']}.txt"] = texts[t["text_path"]]
    files["release/RELEASE.json"] = json.dumps({k: manifest.get(k) for k in (
        "release_id", "release_sequence", "created_at", "pinned", "candidate_banner", "auth_ledger_version",
        "restricted_material", "schema_versions")}, indent=1, sort_keys=True).encode()
    for rel, data in research.items():
        files[rel] = data
    for rel, data in (extra or {}).items():  # C16: corpus-v2/, c16/, registers/ (verified, see c16.materialize)
        files[rel] = data
    for rel, data in files.items():
        p = gdir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, VerifiedFile):   # accelerator files: streaming, re-hashing copy (never held in memory)
            data.write_to(p)
            continue
        with open(p, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    for sub in {p.parent for p in gdir.rglob("*") if p.is_file()}:
        _fsync_dir(sub)


def import_release(bundle: Path, site: Path, *, trust_list=None, trusted_public_key=None, mode="production",
                   register=None, rollback=False, today=None, exclusions=None, stage_only=False) -> ImportResult:
    """See `_import_release`. Bundle bytes that change after this import verified them (streaming re-checks) fail
    closed as an ImporterError; nothing is activated and an unrenamed generation is quarantined by the next import."""
    try:
        return _import_release(bundle, site, trust_list=trust_list, trusted_public_key=trusted_public_key, mode=mode,
                               register=register, rollback=rollback, today=today, exclusions=exclusions, stage_only=stage_only)
    except BlobChanged as exc:
        raise ImporterError(f"bundle bytes changed during import: {exc}") from exc


def _import_release(bundle: Path, site: Path, *, trust_list=None, trusted_public_key=None, mode="production",
                    register=None, rollback=False, today=None, exclusions=None, stage_only=False) -> ImportResult:
    """exclusions: the site's current ExclusionState (optional). The C16 stage uses it for I-5 legacy establishment
    and to keep withdrawn or restricted copies out of service; serving still applies the current state per request."""
    bundle, site = Path(bundle), Path(site)
    try:
        manifest = json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))
        sums_digest = _sha((bundle / "SHA256SUMS").read_bytes())
    except (OSError, ValueError):
        manifest, sums_digest = {}, None
    res = ImportResult(release_id=manifest.get("release_id"), activated=False)

    # C16 CP-1: on a site managed by the activation journal (B06), only the journal switches ACTIVE. A direct
    # activation is refused before anything is written; the import must be stage_only (rollbacks go through the journal).
    if journal_managed(site) and not stage_only:
        res.refused_reasons.append("ACTIVATION_JOURNAL_MANAGED: this site is activated through the journal; import with stage_only")
        return res

    # 0a exclusion-mode latch and store integrity (review N4)
    exclusion_mode = _site_mode(site)
    if (site / LATCH).exists():
        acc = site / "exclusions" / "ACCEPTED.json"
        try:
            json.loads(acc.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ImporterError("exclusion store missing or unreadable on a latched site: integrity failure; "
                                "import refused (restore the store from custody)") from exc

    # 0 recovery, replay / no-op
    try:
        active = active_generation(site)
        gens = site / "generations"
        if gens.exists():
            for g in list(gens.iterdir()):
                pending = g.name.startswith(".tmp-")
                if not pending and (g / "generation.json").is_file():
                    meta = json.loads((g / "generation.json").read_text(encoding="utf-8"))
                    if meta.get("activation") == ACTIVATION_JOURNAL:
                        continue   # staged for the activation journal (B06): neither residue nor resumable here
                    if (meta.get("release_sequence") or 0) > ((active or {}).get("release_sequence") or 0):
                        if meta["release_id"] == res.release_id and meta.get("sums_sha256") == sums_digest:
                            # crash after the rename, before ACTIVE: resume activation of the identical bundle
                            _write_atomic(site / "ACTIVE", meta["release_id"].encode())
                            res.activated = res.resumed = True
                            return res
                        pending = True
                if pending:  # never-activated residue: quarantined, not deleted
                    q = site / "quarantine" / "generations"
                    q.mkdir(parents=True, exist_ok=True)
                    os.replace(g, q / f"{g.name.lstrip('.')}-{time.time_ns()}")
    except OSError as exc:
        raise ImporterError(f"site generation recovery failed: {type(exc).__name__}") from exc
    gdir = site / "generations" / str(res.release_id)
    if active and active["release_id"] == res.release_id and active.get("sums_sha256") == sums_digest:
        res.noop = True
        return res
    if res.release_id and gdir.exists():
        res.refused_reasons.append("a generation with this release_id already exists; generations are never rewritten")
        return res
    current = active["release_sequence"] if active else 0

    # 1 contract
    rep = validate_bundle(bundle, trust_list=trust_list, trusted_public_key=trusted_public_key, mode=mode,
                          register=register, current_release_sequence=current, rollback=rollback, today=today)
    if not rep.ok:
        res.contract_errors = sorted({i.code for i in rep.errors})
        res.refused_reasons.append("contract validation failed: " + ", ".join(res.contract_errors))
        return res

    # C16 Stage 3 (S3-A): originals and derivative texts are held as verified PATHS and read one at a time (streaming
    # hash, re-verified on every later read or copy), so memory no longer grows with the corpus (streaming.py)
    # (validate_bundle above checked every listed sha256 against the signed SHA256SUMS and the bytes; not re-hashed here)
    originals = BlobIndex(entries=[(bundle / f["path"], f["sha256"], f["bytes"]) for f in manifest.get("files", [])
                                   if f.get("kind") == "original"])
    texts = PathFiles(bundle, [f["path"] for f in manifest.get("files", []) if f.get("kind") == "text"])
    docs = _records(bundle, manifest, "documents_jsonl")
    derived = _records(bundle, manifest, "derived_text_jsonl")
    cands = _records(bundle, manifest, "candidates_jsonl")

    # 2 documents
    copy_pages: dict[str, int] = {}
    doc_by_id = {}
    for d in docs:
        sc = d["source_copy"]
        h, reasons = sc["sha256"], []
        data = originals.get(h)
        if data is None:
            reasons.append("claimed original not present in the bundle (no bundled bytes with this SHA-256)")
        else:
            if len(data) != sc["bytes"]:
                reasons.append(f"size mismatch: declared {sc['bytes']}, bundled {len(data)}")
            if sc["vault_path"] != f"vault/sha256/{h[:2]}/{h}":
                reasons.append("vault key does not match the content hash")
            detected = _detect_type(data)
            if detected != sc["mime_type"]:
                reasons.append(f"content type mismatch: declared {sc['mime_type']}, detected {detected or 'unverifiable'}")
            pages = _page_count(data, detected) if detected == sc["mime_type"] else None
            if detected == sc["mime_type"] and pages is None:
                reasons.append(f"physical page count cannot be verified for {detected} (unopenable)")
            elif pages is not None and sc.get("page_count") is not None and pages != sc["page_count"]:
                reasons.append(f"page count mismatch: declared {sc['page_count']}, measured {pages}")
            if pages is not None and not reasons:
                copy_pages[h] = pages
        if reasons:
            res.refused_reasons.append(f"document {d['doc_id']}: " + "; ".join(reasons))
            res.unresolved.append({"kind": "document", "id": d["doc_id"], "reasons": reasons})
        else:
            res.verified["documents"].append(d["doc_id"])
            doc_by_id[d["doc_id"]] = d
    if res.refused_reasons:
        return res

    # 3 derivatives
    verified_derivs = {}
    item_document = {"documents": {d: [d, doc_by_id[d]["source_copy"]["sha256"]] for d in doc_by_id},
                     "derived_text": {}, "candidates": {}}
    for t in derived:
        key = (t["source_copy_sha256"], t["pipeline"]["name"], t["pipeline"]["version"], t["text_sha256"])
        reasons = []
        doc = doc_by_id.get(t["doc_id"])
        if doc is None or doc["source_copy"]["sha256"] != t["source_copy_sha256"]:
            reasons.append("declared source is not the verified copy of this doc_id")
        raw = texts.get(t["text_path"])
        pages_txt = None
        if raw is None:
            reasons.append("derived text file not bundled")
        elif _sha(raw) != t["text_sha256"]:
            reasons.append("derived text SHA-256 mismatch")
        else:
            pages_txt = _split_pages(raw.decode("utf-8"))
            if pages_txt is None:
                reasons.append("derived text lacks well-formed [[page N]] markers")
        phys = copy_pages.get(t["source_copy_sha256"])
        for pg in t["pages"]:
            if phys is None or not (1 <= pg["page"] <= phys):
                reasons.append(f"page {pg['page']} is not a physical page of the original")
            elif pages_txt is not None:
                if pg["page"] not in pages_txt:
                    reasons.append(f"page {pg['page']} absent from the derived text")
                elif len(pages_txt[pg["page"]]) != pg["char_count"]:
                    reasons.append(f"page {pg['page']} char_count {pg['char_count']} != measured {len(pages_txt[pg['page']])}")
        for ps in t["passages"]:
            body = (pages_txt or {}).get(ps["page"])
            if body is None:
                reasons.append(f"passage {ps['passage_id']} on a page without verified text")
            elif not (0 <= ps["char_start"] <= ps["char_end"] <= len(body)):
                reasons.append(f"passage {ps['passage_id']} offsets outside its page")
            elif _sha(body[ps["char_start"]:ps["char_end"]].encode("utf-8")) != ps["text_sha256"]:
                reasons.append(f"passage {ps['passage_id']} text hash mismatch")
        did = f"{t['doc_id']}@{t['pipeline']['name']}/{t['pipeline']['version']}"
        if reasons:
            res.unresolved.append({"kind": "derived_text", "id": did, "reasons": reasons})
        else:
            res.verified["derived_text"].append(did)
            item_document["derived_text"][did] = [t["doc_id"], t["source_copy_sha256"]]
            # pages are not kept for the whole corpus: an anchor check re-reads (and re-verifies) them through a small LRU
            verified_derivs[key] = {"passages": {p["passage_id"]: p for p in t["passages"]}, "text_path": t["text_path"]}

    def _load_pages(k):
        raw = texts[verified_derivs[k]["text_path"]]
        if _sha(raw) != k[3]:
            raise BlobChanged("derivative text changed after verification")
        return _split_pages(raw.decode("utf-8"))
    page_cache = PageCache(_load_pages)

    # 4 candidate anchors
    evidence = {}
    for c in cands:
        reasons, served_anchors = [], []
        doc = doc_by_id.get(c["source_doc_id"])
        own = {doc["source_copy"]["sha256"], *doc.get("alternate_copy_sha256", [])} if doc else set()
        for a in c["anchors"]:
            h = a["source_copy_sha256"]
            if h not in own:
                reasons.append("anchor copy is not the source document's copy")
            if h not in copy_pages:
                reasons.append("anchor copy not verified")
            elif not (1 <= a["page"] <= copy_pages[h]):
                reasons.append(f"anchor page {a['page']} is not a physical page of the copy")
            has_span = any(a.get(k) is not None for k in ("passage_id", "char_start", "char_end"))
            bound = all(a.get(k) for k in ("pipeline_name", "pipeline_version", "derivative_text_sha256"))
            served = {"source_copy_sha256": h, "page": a["page"], "page_only": True, "text_sha256": None}
            if bound:
                dkey = (h, a["pipeline_name"], a["pipeline_version"], a["derivative_text_sha256"])
                dv = verified_derivs.get(dkey)
                body = page_cache.get(dkey).get(a["page"]) if dv else None
                if dv is None:
                    reasons.append("span bound to an unverified or absent derivative")
                elif body is None:
                    reasons.append("span page has no verified derivative text")
                else:
                    lo, hi = 0, len(body)
                    if a.get("passage_id") is not None:
                        p = dv["passages"].get(a["passage_id"])
                        if p is None or p["page"] != a["page"]:
                            reasons.append("span passage not on this page of the derivative")
                        else:
                            lo, hi = p["char_start"], p["char_end"]
                    cs = a["char_start"] if a.get("char_start") is not None else lo
                    ce = a["char_end"] if a.get("char_end") is not None else hi
                    if not (lo <= cs <= ce <= hi):
                        reasons.append("span offsets outside the verified page/passage")
                    elif a.get("text_sha256") and _sha(body[cs:ce].encode("utf-8")) != a["text_sha256"]:
                        reasons.append("anchor text hash does not match the verified derivative text")
                    else:
                        served.update(page_only=False, passage_id=a.get("passage_id"), char_start=cs, char_end=ce,
                                      text_sha256=_sha(body[cs:ce].encode("utf-8")),
                                      derivative_text_sha256=a["derivative_text_sha256"])
            elif has_span:
                served["span_stripped"] = "unbound span: passage id, offsets and hash not verified, not served"
            served_anchors.append(served)
        if reasons:
            res.unresolved.append({"kind": "candidate", "id": c["candidate_id"], "reasons": sorted(set(reasons))})
        else:
            res.verified["candidates"].append(c["candidate_id"])
            item_document["candidates"][c["candidate_id"]] = [c["source_doc_id"], doc["source_copy"]["sha256"]]
            evidence[c["candidate_id"]] = {"artefact_commit": c["extractor"]["artefact_commit"], "anchors": served_anchors}

    # C16 (Tranche B B01): strict exchange, typed receipts, byte checks, label readings, I-5 legacy, accounting.
    # Runs before anything is written: a refusal leaves the site untouched.
    from mimamsa_contract.bundle import parse_sums
    from mimamsa_contract.restricted import load_register
    from . import c16 as c16mod
    try:
        sums, _ = parse_sums((bundle / "SHA256SUMS").read_text(encoding="utf-8"))
        c16res = c16mod.run(bundle=bundle, manifest=manifest, sums=sums, site=site, docs=docs, verified_docs=doc_by_id,
                            originals=originals, copy_pages=copy_pages, register=register or load_register(),
                            exclusions=exclusions)
    except c16mod.C16SiteError as exc:
        raise ImporterError(str(exc)) from exc
    res.c16 = c16res.report()
    if c16res.refusals:
        res.contract_errors = sorted({i.code for i in c16res.refusals})
        res.refused_reasons.append("C16 exchange refused: " + ", ".join(res.contract_errors))
        return res
    locally_excluded = None
    if c16res.active:
        allowed, search = c16res.allowed_docs, c16res.search_docs
        res.verified["documents"] = [d for d in res.verified["documents"] if d in allowed]
        item_document["documents"] = {k: v for k, v in item_document["documents"].items() if k in allowed}
        keep_der = {k for k, v in item_document["derived_text"].items() if v[0] in search}
        res.verified["derived_text"] = [d for d in res.verified["derived_text"] if d in keep_der]
        item_document["derived_text"] = {k: v for k, v in item_document["derived_text"].items() if k in keep_der}
        item_document["candidates"] = {k: v for k, v in item_document["candidates"].items() if v[0] in allowed}
        res.verified["candidates"] = [x for x in res.verified["candidates"] if x in item_document["candidates"]]
        evidence = {k: v for k, v in evidence.items() if k in item_document["candidates"]}
        # restricted copies are not written to the vault and not named in the generation (page counts by hash)
        copy_pages = {h: n for h, n in copy_pages.items() if h not in c16res.restricted_shas}
        # S3-C: copies withdrawn/tombstoned by the SITE's exclusion state are materialised as shipped (records,
        # derivatives, candidates, vault) but MARKED not servable: moved from `servable` to `locally_excluded`.
        # Serving enforces the current state anyway (response boundary); B03 re-derivation reads the whole release.
        lx_docs = {d for d, _ in c16res.locally_excluded} & set(res.verified["documents"])
        if lx_docs:
            locally_excluded = {
                "documents": sorted(lx_docs),
                "derived_text": sorted(d for d in res.verified["derived_text"] if item_document["derived_text"][d][0] in lx_docs),
                "candidates": sorted(x for x in res.verified["candidates"] if item_document["candidates"][x][0] in lx_docs),
            }
            for k, ids in locally_excluded.items():
                res.verified[k] = [x for x in res.verified[k] if x not in set(ids)]

    # 5 vault (retained across generations), held-copies index, generation, atomic activation
    vault = site / "vault" / "sha256"
    for h in copy_pages:
        target = vault / h[:2] / h
        if target.exists():
            if sha256_path(target)[0] != h:
                res.refused_reasons.append(f"vault object {h[:12]} exists with different bytes; halt")
                return res
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            originals.copy_to(h, target)   # streaming, re-hashing, atomic (temporary file, fsync, rename)
            _fsync_dir(target.parent)
            os.chmod(target, 0o444)
        except OSError as exc:
            raise ImporterError(f"vault write failed: {type(exc).__name__}") from exc
        _crashpoint("after_vault_object")
    research, research_rejected = _research_files(bundle, manifest, register)
    for rel, why in research_rejected:
        res.unresolved.append({"kind": "research_file", "id": rel, "reasons": [why]})
    generation = {"release_id": res.release_id, "release_sequence": manifest.get("release_sequence"),
                  "sums_sha256": sums_digest, "servable": res.verified, "quarantine": res.unresolved,
                  **({"locally_excluded": locally_excluded} if locally_excluded else {}),
                  "item_document": item_document, "candidate_evidence": evidence,
                  "page_counts": copy_pages, "exclusion_channel": exclusion_mode,
                  "materialized": {"format": MATERIALIZED_FORMAT, "records": "records/",
                                   "derived": "derived/<text_sha256>.txt", "research": sorted(research)}}
    # C16-CP1-04: the verification mode is recorded so staging can refuse a development-signed release in production
    generation["import_mode"] = "production" if mode == "production" else "development"
    if stage_only:
        generation["activation"] = ACTIVATION_JOURNAL
    c16files = None
    if c16res.active:
        c16out = c16mod.materialize(c16res)
        c16files = c16out["files"]
        generation["c16"] = c16out["section"]
        generation["materialized"]["corpus_v2"] = c16out["materialized"]
        try:  # governance is recorded before the generation exists: a crash can only leave the site stricter
            _write_atomic(site / c16mod.DECISION_INDEX, c16mod.merged_index(site, c16res.index_entries))
        except (OSError, c16mod.C16SiteError) as exc:
            raise ImporterError(f"C16 decision index write failed: {type(exc).__name__}") from exc
        _crashpoint("after_c16_index")
    try:
        gens = site / "generations"
        gens.mkdir(parents=True, exist_ok=True)
        tmpdir = gens / f".tmp-{res.release_id}"
        tmpdir.mkdir()
        _materialize(tmpdir, manifest, docs, derived, cands, texts,   # S3-C: locally excluded items are materialised as shipped
                     {k: list(v) + list((locally_excluded or {}).get(k, [])) for k, v in res.verified.items()}, research, extra=c16files)
        with open(tmpdir / "generation.json", "wb") as fh:
            fh.write(json.dumps(generation, indent=1, sort_keys=True).encode())
            fh.flush()
            os.fsync(fh.fileno())
        _fsync_dir(tmpdir)
        _crashpoint("before_rename")
        os.replace(tmpdir, gdir)
        _fsync_dir(gens)
        if stage_only:   # C16 CP-1: the activation journal (B06), not the importer, switches ACTIVE
            res.staged = True
            return res
        _crashpoint("before_active")
        _write_atomic(site / "ACTIVE", str(res.release_id).encode())
    except OSError as exc:
        raise ImporterError(f"generation activation failed: {type(exc).__name__}") from exc
    res.activated = True
    return res
