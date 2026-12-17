"""Turn Fable's Claude Vision transcription candidates into PROPOSED TC-1 entries for one built generation.

usage: import_vision_candidates.py <generation S4 tree> <candidates.jsonl> <candidate root dir> <out register json>

Each candidate names doc_id, source_copy_sha256, page, method, transcription_file, transcription_sha256 and verification.
An entry is drafted only when the copy in the generation is the same sha256 and the transcription file hashes to its
recorded sha256 (else the candidate is listed as skipped with the reason). The original page text is pinned from the
generation. Verification is NOT_INDEPENDENTLY_VERIFIED unless the candidate records an independent check, so the drafts
stay PROPOSED: approval is a separate, attributable step after independent verification against the page image."""
import hashlib, json, sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "app" / p) for p in ("importer", "contract")]
from mimamsa_importer.importer import _split_pages  # noqa: E402

tree, cands, root, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
h = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()  # noqa: E731
docs = {json.loads(l)["doc_id"]: json.loads(l) for l in (tree / "data/documents.jsonl").open(encoding="utf8")}
der = {}
for l in (tree / "data/derived_text.jsonl").open(encoding="utf8"):
    t = json.loads(l); der[t["doc_id"]] = t
reg = json.loads(out.read_text(encoding="utf8")) if out.is_file() else {
    "record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
    "owner_decision": "2026-12-17 owner standing decision: precompute-first; approved corrections persist in the master corpus",
    "entries": []}
have = {e["correction_id"] for e in reg["entries"]}
pages_cache, skipped, added = {}, [], 0
for line in cands.open(encoding="utf8"):
    c = json.loads(line); did, page = c["doc_id"], int(c["page"])
    cid = f"TC-{did}-p{page:04d}-{c['transcription_sha256'][:8]}"
    if cid in have:
        continue
    d = docs.get(did)
    if d is None or d["source_copy"]["sha256"] != c["source_copy_sha256"]:
        skipped.append((did, page, "COPY_NOT_IN_GENERATION")); continue
    f = root / c["transcription_file"]
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != c["transcription_sha256"]:
        skipped.append((did, page, "TRANSCRIPTION_FILE_HASH")); continue
    if did not in pages_cache:
        pages_cache[did] = _split_pages((tree / der[did]["text_path"]).read_text(encoding="utf8"))
    if page > (d["source_copy"].get("page_count") or 0):
        skipped.append((did, page, "PAGE_BEYOND_COPY")); continue
    orig = pages_cache[did].get(page, "")   # a page the extraction left out is the empty text (TC-1 adds it)
    fixed = f.read_bytes().decode("utf-8").replace("\r\n", "\n").rstrip("\n")
    if h(fixed) == h(orig):
        skipped.append((did, page, "SAME_AS_EXTRACTED")); continue
    v = "HUMAN_VERIFIED_AGAINST_PAGE_IMAGE" if "human verified" in c.get("verification", "").lower() and "not human" not in c.get("verification", "").lower() \
        else "NOT_INDEPENDENTLY_VERIFIED"
    reg["entries"].append({"correction_id": cid, "doc_id": did, "source_copy_sha256": c["source_copy_sha256"], "page": page,
                           "original_page_text_sha256": h(orig), "corrected_text": fixed, "corrected_page_text_sha256": h(fixed),
                           "method": "CLAUDE_VISION_TRANSCRIPTION", "method_version": c["method"][:64], "verification": v,
                           "approval": {"state": "PROPOSED", "by": "-", "date": "-", "basis": "-"}, "supersedes": None,
                           "discrepancies": [f"unsure: {u}" for u in c.get("unsure", [])][:20]})
    added += 1
reg["entries"].sort(key=lambda e: (e["doc_id"], e["page"], e["correction_id"]))
out.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
print("added", added, "skipped", len(skipped), skipped[:10])
