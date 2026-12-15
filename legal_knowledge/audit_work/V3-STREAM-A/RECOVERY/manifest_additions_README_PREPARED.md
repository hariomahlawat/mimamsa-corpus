# data/manifest_additions/

Additive manifest files for corpus refreshes made directly on the HF dataset under the standing owner
instruction (docs/governance/CORPUS_REPOSITORY_GOVERNANCE.md). The base files data/manifest.csv,
data/raw_manifest.csv, data/SHA256SUMS and data/excluded_judgments.jsonl are never rewritten in place.

The current corpus view is: base file + every additions file, applied in file-name (date) order.

- `<stem>_manifest.csv`, `<stem>_raw_manifest.csv`: rows with the same columns as the base files.
- `<stem>_SHA256SUMS`: checksum lines for the raw files added.
- `<stem>_excluded_overrides.jsonl`: sha256 values listed in data/excluded_judgments.jsonl that are now
  ingested; for these the exclusion no longer applies.
- `<stem>_relations.jsonl`: edges to append to data/relations.jsonl (only when non-empty).
- `<stem>_copy_links.jsonl`: copy links (schema/copy_link.schema.json): each line links a copy truncated at
  source to a verified complete copy of the same work. Linked, never merged: neither copy's doc_id, sha256,
  record or provenance changes. Not a legal relation; verification is automated, not human review.

Records of each refresh (tool, HF commit id, verification) are in GitHub:
legal_knowledge/audit_work/C12-CONSOLIDATION/judicial_recovery_c12/ for c12_2026-11-24.
