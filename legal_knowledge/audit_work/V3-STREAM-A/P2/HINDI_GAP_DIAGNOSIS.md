# P2-4 — Hindi gap: diagnosis and targeted rectification

**Status:** engineering result. T0_RESEARCH_ONLY. Nothing has been uploaded yet; the HF write is P2-6.

## Diagnosis

MKR-1 left five Hindi military Acts out of the lexical index:
- act-air-force-1950-hi
- act-armed-forces-tribunal-2007-hi
- act-army-1950-hi
- act-army-af-disposal-private-property-1950-hi
- act-navy-1957-hi

The cause is the stored text layer, not the tokenizer (`Text.cs`). The P0 addendum blamed the tokenizer; that was wrong.

The PDFs embed legacy (non-Unicode) Devanagari fonts, so the extracted text is mis-ordered: matras and viramas come out before their base consonants. `TextQuality.cs` catches this. If 1% or more of the Devanagari words begin with a dependent sign or a virama, it marks the text unreliable and leaves it out of the index. The rule works as intended.

## Rectification

Only these five documents were OCR'd, using the generation-v5 OCR configuration:

| Setting | Value |
| --- | --- |
| Engine | Tesseract 5.3.0 |
| Languages | eng+hin, with model hashes recorded |
| Page segmentation | psm 1 |
| Rendering | 300 dpi |
| Preprocessing | exif_transpose, grayscale, autocontrast |

There was no bulk OCR. The tool is `hindi_rectification.py`, and the full report with every digest is `HINDI_RECTIFICATION.json`.

| doc_id | Pages | Signature before | Signature after | Mean confidence | Low-confidence pages (<60) |
| --- | --- | --- | --- | --- | --- |
| act-air-force-1950-hi | 37 | 3.35% | 0.13% | 92.88 | 0 |
| act-armed-forces-tribunal-2007-hi | 13 | 54.51% | 0.18% | 92.73 | 0 |
| act-army-1950-hi | 38 | 5.83% | 0.12% | 92.86 | 0 |
| act-army-af-disposal-private-property-1950-hi | 5 | 11.63% | 0.03% | 93.54 | 0 |
| act-navy-1957-hi | 49 | 6.56% | 0.13% | 92.86 | 0 |

All five now pass the reliability rule. The originals are unchanged. The OCR text is a new derivative, recorded with its sha256 alongside the hash of the text it replaces.

## Still open

- **P2-6.** Write the OCR texts as new paths on HF branch `stream-a-mkr2`. Add metadata corrections (`text_method: ocr`, `ocr_confidence`, `text_path`) as new revisions. Verify by re-downloading.
- **MKR-2 build.** Confirm that `TextQuality` accepts the texts and that Hindi queries return the five Acts. This belongs to the H-G3 evidence.
- **Not checked.** Nobody has proofread the OCR text against the printed pages. A mean confidence of about 93 is not a fidelity certification.
