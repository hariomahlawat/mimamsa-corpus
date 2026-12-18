# Punjab and Haryana High Court judgments: identity audit (18 December 2026)

Scope: the 121 Punjab and Haryana High Court judgments in the R1.1 library. For each I read the first and the last page from the image: 222 pages, read by claude-opus-5-5. I then compared the identity fields with the application's metadata. Per-document results are in `PH_HC_IDENTITY_AUDIT_2026-12-18.jsonl`. This is an AI reading with rule-based field parsing. It has not been independently verified, and no metadata was changed.

## How these files are made

The files are not scans:

- 102 of the 121 were typeset in a word processor and printed to PDF through Ghostscript. Their body text is vector type, so it renders cleanly at any resolution.
- Their fonts carry no glyph-to-character mapping, so text extraction returns control codes. This is why engineering found no usable text layer, and why the app holds OCR text for them.

This reconciles my earlier "born-digital" claim, which I withdrew, with engineering's finding: both were partly right. In practice the vision reading of the body is reliable. The remaining 19 files have no extractable text at all.

**Neutral citation.** The citation printed beside the QR code (for example 2025:PHHC:…-DB) is a small raster image, about 113 × 28 pixels. Rendering it at 600 dpi adds no detail.

- On 33 documents the readers could not read it, or marked their reading as doubtful.
- On the other 88 a reading was recorded, but at this resolution it is a candidate only.
- The application stores no neutral citation for any of the 121, which is correct.

Recommendation to engineering: take the neutral citation from the court's own listing, not from these files.

## Results

| Check | Result |
| --- | --- |
| Case number on page 1 v. application `case_numbers` | 121 of 121 consistent; no conflicting number |
| Decision date v. application `issue_date` | 82 match a "Date of Decision" line; the other 39 have no such line, and the application date appears elsewhere on the pages read. 0 conflicts |
| Bench (CORAM) | Read on 117 documents; the application lists judges for only 19 |
| Disposition words on the last page | Found on 118 of 121 (mostly "dismissed" or "disposed of"; "allowed" on 8) |
| Several case numbers on page 1 | 13 documents decide companion petitions together. The application records only the main number |

The 13 common orders include CWP 29368 and 29369 of 2025. They are two files of one order covering six petitions, so the identical text is expected and they are not duplicates.

## Proposed metadata corrections (for engineering; not applied)

1. Add the bench from the CORAM line for the 98 documents where the application lists no judges. The names are in the `vision_judges` field.
2. Add the companion case numbers for the 13 common orders.
3. Leave `neutral_citation` empty until it is confirmed from the court's listing.

No body-text retranscription is proposed: on the earlier 17-page sample the stored body text was close to the image (0.8% words missing).
