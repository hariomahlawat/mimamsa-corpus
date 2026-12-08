# R1 / R2 runtime compatibility: what is enforced now, and the R1 C contract proposal (2026-12-08)

Owner decisions of 2026-12-08:
- **R1:** approve B now; C as a future contract proposal.
- **R2:** approve B, and prepare verified runtime compatibility enforcement.

Status: implemented in the importer on branch `claude/v3-streamA-exec`; pending Codex review. No contract file was changed.

## The problem

The G07 (IMAGE_ACCOUNTING) image hash depends on two things besides the PDF itself.

1. **The PNG re-encoding.** The producer hashes what PyMuPDF's `extract_image` returns. For every image other than a
   DCT image, that is MuPDF's PNG re-encoding, and the PNG's IDAT bytes depend on zlib's deflate implementation.
   - The site (`app/importer/mimamsa_importer/pdf_images.py`) re-implements the encoding with Python's `zlib`.
   - Agreement byte for byte was verified only for **zlib 1.3.1**, both in the importer's CPython 3.13.14 and in
     MuPDF 1.26.11's bundled copy.
2. **The extraction library.** The enumeration order, the decode rules and the bytes all follow PyMuPDF/MuPDF
   behaviour, verified only for **PyMuPDF 1.26.6 with MuPDF 1.26.11**.

A different runtime on either side could produce different hashes. The receipt would then show a site mismatch, or,
worse, the site could appear to agree for reasons that have not been verified.

## R1 B: site zlib check (enforced)

`pdf_images.VERIFIED_ZLIB_RUNTIMES = {"1.3.1"}`. `_png` raises `Unsupported` when `zlib.ZLIB_RUNTIME_VERSION` is not in
that set.
- `image_hashes` then returns None, the site supplies no fact, and the receipt is `C16_RECEIPT_UNVERIFIABLE`.
- Only PDFs that need a re-encoded PNG are affected. JPEG-only PDFs and empty inventories are not.

## R2 B: producer extraction runtime (enforcement prepared and active)

**Where the runtime is recorded.** The receipt artefact schema (`GATE_RECEIPT_ARTEFACT_SCHEMA.json`) is strict
(`additionalProperties: false`): there is no configuration body, and `producer` is a fixed `tool` object. So the runtime
cannot go in the receipt without a contract change.
- It goes in the corpus generation manifest instead, as two `pinned_inputs.tools` entries. These use the existing
  contract 2.1 `tool` definition, so no change is needed:
  `{"name": "PyMuPDF", "version": "1.26.6"}` and `{"name": "MuPDF", "version": "1.26.11"}`.
- Each receipt binds to its generation through `corpus_generation_id`, and the manifest is hash-bound by
  source-admission accounting.

**What the importer does with it.** `pdf_images.extraction_runtime_state(GENERATION.json)` returns one of three states.
`c16.site_facts(image_runtime=…)` applies it.

| State | Condition | Site behaviour for a PDF that lists images |
|---|---|---|
| VERIFIED | both entries are present, and the pair is in `VERIFIED_EXTRACTION_RUNTIMES` | recompute as normal |
| UNVERIFIED | any other recorded combination: another version, only one of the two entries, or a name recorded twice | no fact, so `C16_RECEIPT_UNVERIFIABLE` |
| UNRECORDED | neither entry is present (generations produced before R2, including 95dfc4c6) | recompute as before (legacy, documented) |

- The D-3 successor generation records the entries.
- Once a generation records them, the receipts of any later generation produced on another library release are refused
  until that release has been verified and added. Adding a release is a verification exercise, not a configuration
  edit.
- **Open for review:** whether UNRECORDED should eventually become UNVERIFIED, after the predecessor generations are
  retired. That would be a contract-level policy, so it is not done now.

## Tests

`app/importer/tests/test_c16_pdf_images.py` covers:
- the eight state cases;
- that this site runs a verified zlib;
- that VERIFIED and UNRECORDED runtimes still site-verify the oracle PDF;
- that an UNVERIFIED runtime is UNVERIFIABLE;
- that a monkeypatched unverified zlib makes `image_hashes` None, and the receipt UNVERIFIABLE.

## R1 C: contract proposal (future; NOT implemented, needs contract review)

**Proposal.** Make the G07 image hash independent of the encoder. Hash a canonical decoded form instead of
PyMuPDF's re-encoded bytes. The canonical form:
- `width`, `height`, `components`, `bits=8`, then the raw decoded pixel rows;
- with Decode and Indexed applied as now;
- for DCT images, the compressed stream as now, because those bytes are already encoder-independent.

**Consequences.**
- Contract 2.2 would define `image_sha256` as `sha256("MIMAMSA-IMG-1\n" + header + pixels)` for non-DCT images. The
  receipt `rule` would name the new rule.
- No zlib dependence on either side, so R1 B could then be retired for receipts under the new rule.
- The producer must emit the new hash. MuPDF output stays, as provenance only.
- A succession generation is needed. Earlier generations keep the 2.1 rule and are verified as now.
- **Not addressed:** dependence on the decoder (CCITT/JBIG2 through PDFium, and PyMuPDF's decode decisions) remains. R2
  enforcement stays.

This proposal is submitted for owner and Codex contract review. Nothing in `app/contract/` was changed.
