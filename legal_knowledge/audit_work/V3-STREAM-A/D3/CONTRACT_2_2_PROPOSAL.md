# PROPOSAL (not adopted): contract 2.2 optional `predecessor_generations` and `producer_config` in GENERATION.json

**Status: PROPOSAL ONLY.** Owner decision Q3 = B (2026-12-09). No contract 2.1 code, schema, fixture or test was changed,
and nothing here is in force. The D-3 successor generation is published under contract **2.1 unchanged**. Adopting this
proposal needs a contract-owner decision, its own schema change, fixtures and tests, and a contract minor release. It
is tracked together with the WP-1 **R1 C** proposal (an encoder-independent G07 image hash for a later contract minor,
`DECISIONS_WP1_WP2_2026-12-08.md` on `claude/v3-streamA-exec`), so that both additive changes can land in one 2.2.

## 1. Problem

`CORPUS_GENERATION_MANIFEST_SCHEMA.json` (contract 2.1) is closed at every level (`additionalProperties: false`). A
successor generation therefore cannot say, in GENERATION.json itself, which generations it succeeds or where the
configuration of its producer is published. The D-3 successor (owner decision D-4 B) works around this:
- the machine-readable succession record (predecessor `95dfc4c6`, original `e4732b81`, `supersedes`, the 628 route B
  v1 records) lives in the **producer configuration**, `producer_config/<config_sha256>.json`;
- GENERATION.json binds that configuration only indirectly, by `pinned_inputs.tools[0].config_sha256`, and every
  receipt binds it by `config_sha256`;
- both predecessors are also pinned as free-text `purpose` entries in `pinned_inputs.hf`.

This is correct and verifiable, but a consumer must fetch `producer_config/` and know the producer's own layout to
learn the succession. The site does not fetch it (S1 needs only the exchange, receipts and derivatives).

## 2. Proposed change (additive, optional, backward compatible)

Two **optional** top-level properties in GENERATION.json. Nothing else changes: all existing required fields, the
closed schema elsewhere, receipt and admission schemas, and the id rules stay as in 2.1.

```json
"predecessor_generations": [
  {
    "corpus_generation_id": "CG-20261207-streama-c14-95dfc4c6",
    "generation_manifest_sha256": "<64 hex>",
    "hf_repo": "<owner>/<dataset>",
    "hf_revision": "<40 hex>",
    "relation": "SUCCEEDS"
  },
  {
    "corpus_generation_id": "CG-20261206-streama-c14-e4732b81",
    "generation_manifest_sha256": "<64 hex>",
    "hf_repo": "<owner>/<dataset>",
    "hf_revision": "<40 hex>",
    "relation": "SUCCEEDS_TRANSITIVELY"
  }
],
"producer_config": {
  "path": "producer_config/<sha256>.json",
  "sha256": "<64 hex>"
}
```

Proposed schema rules:

| Field | Rule |
|---|---|
| `predecessor_generations` | optional array, `minItems` 1, items closed (`additionalProperties: false`), all five fields required |
| `corpus_generation_id` | the 2.1 generation id pattern; must differ from this manifest's id and from each other |
| `generation_manifest_sha256` | sha256 of the predecessor's GENERATION.json bytes |
| `hf_repo`, `hf_revision` | as in `pinned_inputs.hf` (the v1 `hf_revision` definition); each pair must also appear in `pinned_inputs.hf`, so the existing pinning rule still covers it |
| `relation` | enum `SUCCEEDS` (direct predecessor) or `SUCCEEDS_TRANSITIVELY`; exactly one `SUCCEEDS` |
| `producer_config` | optional object, closed; `path` is generation-relative, `sha256` must equal `pinned_inputs.tools[0].config_sha256`, and the file must hash to it when present |

Semantics:
- The fields are **descriptive provenance**. They do not change admission, eligibility, service or any gate. A
  predecessor listed here is not served, merged or withdrawn by this listing.
- No legal meaning: succession says which producer output replaces which, not that any text or decision is legally
  correct. Fences of the content (`SEARCH_ONLY`, `quoting_permitted: false`, `text_reliability: not_assessed` for page
  OCR) are unaffected.

## 3. Compatibility

- **2.1 readers** must refuse an unknown property under the closed schema, so a 2.2 manifest carrying the new fields is
  **not** readable by a strict 2.1 importer. Backward compatibility therefore means: every 2.1 manifest is a valid 2.2
  manifest (the fields are optional), and a 2.2 producer that omits both fields emits a manifest byte-identical in
  shape to 2.1. A producer must not emit the fields until the sites it targets accept contract 2.2.
- The importer's `SUPPORTED_CONTRACTS` would add `mimamsa-corpus-contract/2.2`; the S0/S1 build spec would accept the
  new contract string. Neither is changed now.
- Existing generations (`e4732b81`, `95dfc4c6`, the D-3 successor) stay 2.1 and are not re-issued.

## 4. Tests a 2.2 change would need (not written)

- Positive: a 2.1 manifest validates under 2.2 unchanged; a 2.2 manifest with both fields validates.
- Negative: `predecessor_generations` naming this manifest's own id; two `SUCCEEDS` entries; a predecessor revision not
  in `pinned_inputs.hf`; `producer_config.sha256` differing from `tools[0].config_sha256`; a present
  `producer_config` file not hashing to it; an extra property inside either object; a strict 2.1 importer refusing a
  2.2 manifest (fail closed, not silently accepted).

## 5. What is deliberately not proposed

- No change to the closed 2.1 schema in place (option C, rejected by the owner).
- No new receipt field (GATE_RECEIPT_ARTEFACT_SCHEMA stays closed; the extraction runtime stays in
  `pinned_inputs.tools`, as decided under R2).
- No rename of the producer rule set into a C16 name: `streama-route-b-admission` 1.2 (Q2 B) remains a producer label
  that contract owners may later adopt.
