# Copy links: HF write record (2026-12-08)

The owner directive of 2026-12-08 asks for the nine truncated originals to be linked to their verified complete
alternate copies, keeping each original's identity, hashes, provenance and withdrawal history. This batch writes those
links. The write is a routine, versioned, non-destructive metadata addition under the standing owner instruction (ADR-0004,
`docs/governance/CORPUS_REPOSITORY_GOVERNANCE.md`).

| Item | Value |
|---|---|
| Dataset, branch | `hariomahlawat/mimamsa-corpus` (private), branch `stream-a-mkr2` |
| Batch | `copylinks_2026-12-08` (additions only), tool `P2/hf_branch_write.py` at git `321810e0` |
| Parent revision | `78d211362c7b41e16929c8e9497c3d5a82b6eaf6` (the verified wp2_2026-12-07 revision; live tree 50,483 paths, listing sha256 `b2dcad94…`) |
| HF commit | `fc51640c9abbd1b6adc44c43015f2030ffcf4b91` |
| **Pinned revision** | **`fc51640c9abbd1b6adc44c43015f2030ffcf4b91`** |
| Paths added | `data/manifest_additions/v3a_2026-12-08_copy_links.jsonl` (131,189 bytes, sha256 `5310d62c…`), `data/manifest_additions/v3a_2026-12-08_README.md` (1,979 bytes, sha256 `e6a78669…`) |
| Upload manifest | `HF_UPLOAD_MANIFEST_copylinks_2026-12-08.tsv` (sha256 `9fb38341…`), committed in git (`321810e0`) before the write |
| `main` | unchanged (`f8a46dfa`) |

## Verification (governance section 2)

1. A fresh-directory re-download of both files at `fc51640c` matched the git-held manifest on sha256 and size, with
   0 mismatched or failed.
2. A full tree comparison against the live parent listing found all 50,483 parent paths present with the same blob ids
   (0 changed or missing). Exactly the 2 planned paths were added, `.gitattributes` was not changed, and 0 metadata
   records were replaced.
3. `main` was at `f8a46dfa` before and after the write.

The machine-readable record is `HF_WRITE_RECORD_copylinks_2026-12-08.json`.

## What the links are

There are 9 records, valid against `schema/copy_link.schema.json`. They were produced by `build_copy_links.py` at git
`82ab8465`, which re-verified each link from local bytes. `--check` reproduces the file byte for byte. Seven truncated
originals link to complete copy `ce55eaab…` (17 pages). Two link to complete copy `e1eafb46…` (35 pages). Each link was
checked as follows:

- sha256 values were recomputed;
- the truncated copy is a strict byte prefix of the complete copy;
- under F-2, the truncated copy is TRUNCATED and the complete copy is COMPLETE_TAIL;
- PDFium opens the complete copy;
- both `/ByteRange` sizes equal the complete copy's size;
- identity: the truncated copy's case number appears in the text of every complete-copy doc_id (6 of 6 and 31 of 31),
  with the date equal in metadata.

The relation is `COMPLETE_COPY_OF_SAME_WORK`, a copy relation and not a legal relation. Verification is
`EXTRACTED_BYTE_AND_IDENTITY_CHECKED`, which is automated and not a human or legal review. The contract 2.1 form is
`SAME_WORK_CANDIDATE` / `EXTRACTED_STRUCTURE`.

The batch changes no doc_id, sha256, byte count, metadata record or provenance of either copy. The truncated copy's
register row, its v1 metadata provenance, the S2 completeness flag and the bundle record are copied verbatim. The
bundle `CHANGES.json` lists each item as `added` and none as `withdrawn`.

## README

`data/manifest_additions/README.md` was not changed. The governed tool adds new paths only and has no append-only mode
for an existing file. The new `<stem>_copy_links.jsonl` kind is therefore described in the new batch note
`v3a_2026-12-08_README.md`, as the c13 and v3a batches did with their own notes. The shared README with the one bullet
appended is prepared in `manifest_additions_README_PREPARED.md`. It has not been uploaded. Changing the shared README in
place would need a tool change and a decision.

## Not done

- No other batch was touched. The D-3 successor batch (`d3_2026-12-08`) was not uploaded.
- No relevance decision was made for these Delhi High Court items.
- Nothing was pushed or merged.
