# WP-1 R7: full-population measurement (owner decision 2026-12-08: C, then B after review)

Status: measurement done. Submitted for review before the check (option B) is added. Read-only; nothing in the
importer or the gates has changed.

## Question

A C16 PDF copy whose identity lists no embedded images gets G07 NOT_APPLICABLE and no receipt, so nothing compares
the claim with the PDF. Option B would refuse a PDF whose recomputed image inventory is non-empty while its identity
lists none. How many copies would that refuse today?

## Method

`measure_r7.py` takes every PDF identity in the corrected MKR-2 bundle's `corpus-v2` identities (generation
`CG-20261207-streama-c14-95dfc4c6`, build `B-20261208-mkr2c-78d21136`). For each one whose `embedded_images` is `[]`,
it:
1. reads the original's bytes, from the bundle or, for unbundled (ineligible) copies, from the build's
   content-addressed HF cache;
2. checks their sha256;
3. recomputes the image inventory with the site's own enumerator (`mimamsa_importer.pdf_images.image_hashes`).

All 2,383 C16 PDF identities are covered, eligible or not.

    <PY> -I legal_knowledge/audit_work/V3-STREAM-A/R7/measure_r7.py <BUILD>/corrected-r3/build/B-20261208-mkr2c-78d21136/S8/bundle <REPO> R7_MEASUREMENT.json <BUILD>/cache/cas

## Result (`R7_MEASUREMENT.json`)

| | Copies |
|---|---|
| PDF identities with listed images (G07 receipt; outside R7) | 925 |
| PDF identities listing no images | **1,458** |
| of which the site inventory is empty (consistent) | **1,458** |
| of which the site inventory is non-empty (would be refused by B) | **0** |
| of which the site inventory cannot be reproduced | 0 |
| originals missing or with a hash mismatch | 0 |

## Implication for option B

The check would refuse no copy in the current corpus. Adding it changes no served count or verdict today. It closes
the gap for future producer generations, where an identity that omitted images would then be refused rather than
accepted unchecked.

Proposed form, for review: in the importer's byte checks, a PDF whose identity lists no images and whose
`pdf_images.image_hashes` is a non-empty list is refused with a new reason code,
`C16_IDENTITY_OMITS_EMBEDDED_IMAGES`. An unreproducible inventory (`None`) keeps today's behaviour, because the check
cannot be decided. The change ships with a positive and a negative fixture test and a fixture expectation update.
