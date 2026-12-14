# Corpus-tree digest: forensics and an additive inputs-digest proposal (V3 successor, 2026-12-14)

Status: **PROPOSAL FOR INDEPENDENT REVIEW. Not on the successor build pin, not merged, no signed build depends on it.**
It changes the reconcile tool (`tools/legal_audit/miml_public_reconcile.py`, so its `tool_sha256`), the reports it
writes and the kbuild reconcile record. Directive item 3: "Do not simply exclude the differing field."
The original `corpus_tree_sha256` is kept unchanged, and so is the S2/S8 freshness rule.

## Forensics (corpus revision 2a9eeef4…, read-only, tree listings only; no blob or document text was read)

| Build | Cache | `corpus_tree_sha256` | Listing file |
|---|---|---|---|
| Stage 1 signing build (R16-mkr2e…) | `<BUILD>/v3mkr2/cache` | `6c50fe77…` | 11,365,821 B, 34,334 entries (10 `prefix:` entries) |
| Resumed repro r2 | `<BUILD>/v3r2_s2_repro_cache` | `58ec9e28…` | 9,021,304 B, 29,222 entries (7 `prefix:` entries) |
| Successor 67f0d147 | `<BUILD>/v3succ_67f0d147_cache` | `58ec9e28…` | byte-identical to repro r2 |

Comparison:
- Stage 1's listing is the repro listing plus:
  - 5,109 file entries: `legal_knowledge/preservation/` 5,023, `data/raw/` 50, `data/meta_ocr/` 36;
  - 3 extra `prefix:` listings.
- None of these 5,109 entries is a reconcile input (manifests, top-level `data/text/<id>.txt`, `data/meta/<id>.json`).
- On the 29,215 common entries, `blob_id`, `lfs_sha256` and `size` agree everywhere (0 differences).
- The 7 common `prefix:` listings are identical.
- Reconcile reports: Stage 1 and successor S2/S8 public-reconcile reports differ only in `/corpus_tree_sha256`. The
  kbuild reconcile records also differ in `report_sha256`, which is a consequence of the first difference.

**Cause:**
- `hf_fetch.PinnedRepo` merges each `tree()` / `list_prefix()` answer into `cache/trees/<repo>/<rev>.json` lazily.
- The Stage 1 cache had also listed preservation and OCR prefixes for earlier work.
- The digest therefore records cache history as well as the revision's content.
- The difference is not caused by serialisation and not by any difference in content.
- S2/S8 freshness still holds within each build, because each build uses one cache.

## Proposal: `corpus_inputs_sha256` beside `corpus_tree_sha256`

- Definition: sha256 of the canonical JSON list `[path, blob_id, lfs_sha256, size]` (or `[path, null]` when not
  listed), sorted by path. It covers every manifest matched by `MANIFEST_RE`, every top-level `data/text/<doc_id>.txt`
  and the `data/meta/<doc_id>.json` of each of those doc_ids. That is exactly what the reconcile reads or decides from.
- When it is computed: from the same verified tree listing, before any blob is read. A missing listing still gives
  `CORPUS_TREE_MISSING` and produces no inputs digest.
- kbuild: the field is copied into the reconcile record and added to `_RECONCILE_SAME`, so S8 must also match S2 on
  it. No comparison is removed.
- Real caches: all three give the same digest, `4f1b9c5c1d89d3eaf83a8aa93005813a1d415ad6e01b14ff03ec296a65b92ff5`
  (10,969 entries), while their tree digests differ (6c50fe77 against 58ec9e28).
  - The entry count is smaller than the earlier forensic subset of 10,990, because the proposal takes only the metas
    of corpus-text doc_ids.
- Tests (`tests/test_miml_public_reconcile.py`, synthetic only):
  - Merging unrelated listing entries changes the tree digest but not the inputs digest. Those entries are
    preservation, raw, OCR, a nested text path and a `prefix:` entry.
  - Changing a text blob id, a meta size or the manifest hash changes the inputs digest. So does adding a corpus text,
    adding a manifest addition or dropping a meta from the listing.
  - A missing tree gives UNVERIFIED with no inputs digest.
  - The reconcile suite gives 22 passed. The kbuild MIML suites give 111 passed.

## What review must decide (not decided here)

1. Whether to adopt the field. Adopting it changes reconcile tool identity and kbuild code, so a fresh signing build
   is needed, under the same independent review as the pin containment.
2. Whether any consumer should ever accept *equal inputs digest, unequal tree digest* as the same corpus between
   builds. This proposal makes no such acceptance: freshness inside a build is unchanged.
3. Whether caches should instead be built cold per signing build (an operational alternative needing no code).

No N1000/N20 rerun is needed, since no serving or retrieval code changes.
