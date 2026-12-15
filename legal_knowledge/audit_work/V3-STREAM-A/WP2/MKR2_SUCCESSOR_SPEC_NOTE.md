# WP-2 section 8 step 4: MKR-2 spec and fetch-plan changes for the successor (prepared, not run)

Status: PREPARED ONLY. Nothing here has been applied to `app/kbuild/specs/`, and no build has been run with it.
`<R_WP2>` is a placeholder for the HF commit that the owner's write of batch `wp2_2026-12-07` will create
(`hf_branch_write.py upload --batch wp2_2026-12-07`, then `hf_receipts_transport.py verify --batch wp2_2026-12-07`
with `all_ok: true`). Do not fill it in before that verification is recorded in `WP2/HF_WRITE_RECORD_wp2_2026-12-07.json`.

## 1. Spec (`mkr2-2a9eeef4.spec.json`, or a copy under a new build id)

`inputs.producer_generations`: keep the predecessor first and add the successor after it. Succession pins
generations oldest first, and the last one is CURRENT_SHIPPED. The predecessor stays as RETAINED_GOVERNANCE.

```json
"producer_generations": [
 {
  "corpus_generation_id": "CG-20261206-streama-c14-e4732b81",
  "generation_manifest_sha256": "0591ee5b58fb2b4bbb93c3f37b0866f3fd6772e3a6ad3d3f8b983328ffc7806e",
  "hf_repo": "hariomahlawat/mimamsa-corpus",
  "hf_revision": "2a9eeef413b85f845af8b34748a2db59d4754906",
  "path": "legal_knowledge/producer_generations/CG-20261206-streama-c14-e4732b81/GENERATION.json"
 },
 {
  "corpus_generation_id": "CG-20261207-streama-c14-95dfc4c6",
  "generation_manifest_sha256": "e7cb8225e0e15833f1b2504ad38654f61e0471b9219ec69e5c8266f4a118a3f7",
  "hf_repo": "hariomahlawat/mimamsa-corpus",
  "hf_revision": "<R_WP2>",
  "path": "legal_knowledge/producer_generations/CG-20261207-streama-c14-95dfc4c6/GENERATION.json"
 }
]
```

`inputs.hf`: add the new revision. S0 refuses (`BUILD_INPUT_UNPINNED`) a generation whose revision is not pinned here.

```json
{"purpose": "branch stream-a-mkr2: WP-2 successor generation CG-20261207-streama-c14-95dfc4c6 and its receipts transport (batch wp2_2026-12-07, new paths only on 2a9eeef4)",
 "repo": "hariomahlawat/mimamsa-corpus", "revision": "<R_WP2>"}
```

`inputs.git`: add the commit that holds the successor's producing tool. Route B 1.1.0 is at 0fe8f519, and its tool
inputs are identical to e4d66964 on the shared branch. See WP2_REPORT.md for the ref that must keep 0fe8f519 reachable.

`inputs.tools[mimamsa_kbuild.fetch_plan].config_sha256` must be changed to the sha256 of the new fetch plan.
`release.release_id` embeds its first 8 hex digits (`R16-mkr2-2a9eeef4-20261207-<fetch8>`), so update that too.
If this is a new build, also update `build_id` and `output_dir`.

The canonical corpus pin (`inputs.hf[0]` and `canonical.revision` = 2a9eeef4) does not change. The write adds new
paths only, and `verify` checks that every 2a9eeef4 path is unchanged at `<R_WP2>`.

## 2. Fetch plan (`mkr2-2a9eeef4.fetch.json`)

Only `producer_generation_transport` changes. Add the successor's entry after the predecessor's. Leave the
predecessor's entry unchanged at 2a9eeef4: S1 checks every transport against its own generation's repo@revision.

```json
{
 "archive_path": "legal_knowledge/producer_generations_transport/CG-20261207-streama-c14-95dfc4c6/registers_receipts.tar",
 "archive_sha256": "<from WP2/HF_TRANSPORT_wp2_2026-12-07.json>",
 "corpus_generation_id": "CG-20261207-streama-c14-95dfc4c6",
 "hf_repo": "hariomahlawat/mimamsa-corpus",
 "hf_revision": "<R_WP2>",
 "receipt_count": 10028,
 "receipt_list_path": "legal_knowledge/producer_generations_transport/CG-20261207-streama-c14-95dfc4c6/HF_TRANSPORT_RECEIPTS.tsv",
 "receipt_list_sha256": "<from WP2/HF_TRANSPORT_wp2_2026-12-07.json>",
 "transport_manifest": "legal_knowledge/audit_work/V3-STREAM-A/WP2/HF_TRANSPORT_wp2_2026-12-07.json"
}
```

The archive and receipt-list hashes are in `WP2/HF_TRANSPORT_wp2_2026-12-07.json`, and also in WP2_REPORT.md section 10.

Tool gap to settle before regenerating the plan: `make_fetch_plan.py --receipts-transport` stamps every transport
entry with the single canonical `--revision`. Regenerating with both transport manifests would therefore put the
successor's transport at 2a9eeef4, where it does not exist. There are two ways to fix this:

- (a) a small change to `make_fetch_plan.py`, which takes a per-manifest revision;
- (b) appending the entry above by hand and re-hashing the plan.

Either way, S1 (`transport_issues`) refuses a transport that is not at its generation's pinned revision. This check
catches a wrong stamp, so the gap cannot pass silently.

## 3. Expected effect

The successor ships. Its G06 receipts for the 113 F-1C copies name derivatives at their own-sha paths, which
`_generation_derivatives` fetches. The WP-2 site simulation (WP2_REPORT.md) expects G06 to verify for all 113:

- 35 become fully verifiable;
- 78 remain refused, only on G07 image accounting (F-1B, out of WP-2 scope).

Gates and acceptance oracles are unchanged (D-3).
