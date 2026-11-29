# Cycle 16 local corpus reconciliation

Deterministic, read-only inventory, OCR, conversion-evidence and reconciliation tooling for the owner's local corpus. Source documents are read from `E:\Judgements`; generated text, page renders, searchable PDFs and full registers remain outside Git under `E:\Mimamsa-Data\local-corpus-reconciliation\generation-v5`.

## Pinned authorities

- Git comparison base: `9837bb3827c091d823ea0bfa28448b9343b69a2d`
- Hugging Face canonical: `f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9`
- Hugging Face cycle15: `217020dbd969e14c2373697f4094fa00557962a6`
- accepted contract 2.0: `8052792186b822881508e0e4b95f586df6772a25`
- contract merge: `5bdc8e68abf564f7a1c1765f0319d4f4e90738ab`
- additive Contract 2.1 producer interface: `1e3060def474d8486d853b62bd5a25d9bc04372b`

The producer exchange adapter remains separate from OCR state, so Contract 2.1 receipts, accounting and package regeneration do not repeat OCR or conversion. Its output is checked by the pinned Contract 2.1 strict reference validator.

## Reproducibility

Use the existing external environment and official pinned Hindi model. OCR state is immutable and namespaced by a SHA-256 of engine version, traineddata hashes, TSV configuration, PSMs and preprocessing.

```powershell
$py = 'E:\Mimamsa-Data\venv\Scripts\python.exe'
$root = 'E:\Mimamsa-Data\local-corpus-reconciliation\generation-v5'
$models = 'E:\Mimamsa-Data\tessdata-c16'
$tool = 'legal_knowledge\audit_work\C16-LOCAL-CORPUS\c16_ocr.py'

& $py $tool --mode second-pass --source 'E:\Judgements' `
  --inventory "$root\inventory-checkpoint.jsonl" `
  --primary-register "$root\ocr-images-v2\OCR_PROCESSING_REGISTER-11b3323a9665.jsonl" `
  --output "$root\ocr-images-second-pass-v2" --tessdata $models --workers 2

& $py $tool --mode pdf-pages --source 'E:\Judgements' `
  --inventory "$root\inventory-checkpoint.jsonl" `
  --output "$root\ocr-pdf-pages-v2" --tessdata $models --workers 8
```

Successful hashes/page keys are skipped on restart. Empty OCR is always `HELD_UNREADABLE_OR_PROCESSING_ERROR`; small dimensions only nominate decorative review and never clear content.

After all three registers exist, generate the document/derivative access register with `--mode access-register`, supplying the primary image, second-pass image and PDF-page registers plus the accepted configuration hashes through repeatable `--image-config` and `--pdf-config` arguments. Clean evidence from any other configuration cannot release a document. Any missing, unreadable, failed or marked component holds the containing document and all derivatives; a positive marking in any attempt survives later clean attempts.

Run `c16_exchange_v21.py` only after access propagation. It consumes the inventory, legal-identity assessment, v2 OCR evidence, access holds and taxonomy registers; emits canonical Contract 2.1 exchange populations, grouped OCR derivatives, per-source accounting and safe exact source/export candidate-set digests; and invokes the pinned strict validator plus a consumer held-only dry run. The full access register and quarantine evidence remain local. All admissions remain ineligible unless independent gate receipts and legal validation establish otherwise.

Final v5 closure: PDF OCR is 3,522/3,522 with zero errors or pending pages; document access accounting is 1,822 clean, two access holds and 141 unreadable/incomplete holds across 1,965 documents. The final producer package passes strict Contract 2.1 validation and both source-accounting validations with zero issues.

The Word conversion script is intentionally targeted. It verifies source hashes, disables macros and link updates, requires every embedded image to be cleared, preserves originals, and labels PDFs as locally reconstructed reference copies.

Review-round-2 closure is recorded in `C16_R2_CLOSURE_REGISTER.md`. `C16_CLOUD_PRESERVATION_PLAN.md` defines the prepared, content-addressed cloud preservation unit, immutable remote reconciliation, expected storage, recovery test and post-upload verification. It is a plan and assurance record only: no cloud upload is authorised before independent acceptance and explicit external-storage eligibility.

Follow-up Review `6098863933` is closed in `C16_R2_FOLLOWUP_CLOSURE.md`. The producer now recomputes access from verified evidence before export, publishes from isolated exact staging roots, invokes the real pinned B01 consumer through `c16_b01_verify.py`, and creates the full local preservation inventory with `c16_preservation_inventory.py`. Dedicated CI is `.github/workflows/c16-producer-ci.yml`.

Final preservation Review `6101443779` is implemented in `C16_FINAL_PRESERVATION_REGISTER.md`, with machine-readable aggregate evidence in `C16_PRESERVATION_ASSURANCE_R5.json`. Relationship/taxonomy export is observation-bound, package publication is strict-validation and immutable-input gated, B01 verifies exact checksum/copy coverage, and `c16_preservation_upload.py` produces additive content-addressed batches only from an explicit external-authority allowlist. A clean access screen is never treated as storage authority.

## Governance boundaries

- No local document is uploaded, admitted, approved or promoted.
- Exact binary identity is distinct from normalized-text similarity, derivative hashes and LFS object identity.
- Filename provisions, relevance and legal-work identity remain candidates pending legal validation.
- Every source path and all 5,294 classification relationships are preserved locally. Relationships belonging to restricted documents remain only in the external hold evidence and are never exported.
- OCR, conversion and access registers are evidence inputs to the modular exchange adapter, not core admission decisions.
