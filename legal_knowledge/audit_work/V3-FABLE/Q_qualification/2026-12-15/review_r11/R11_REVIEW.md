# Independent review: R11 text-layer check and completeness register v3

Date: 2026-12-15. Preliminary reviewer's findings for the producer; acceptance stays with Codex. Read-only.
Reviewed: `claude/r1-corpus-sc1` at `75abfea6` (`text_layer.py` from `cf4ba262`, register v3 from `4ebf5ec6`).

## Verdict

**No objection to building with R11 and register v3.** On the 2,247 register originals, none of the hidden-text
forms R11 cannot see is present in any material amount. R11 does have blind spots, shown on synthetic pages
below. They should be closed before the register grows beyond copies I have scanned.

## 1. Is 5% of a page right, and are there false negatives?

The threshold is fine. The blind spots are elsewhere. Synthetic single-page tests against the same logic:

| Page | R11 result | Correct? |
|---|---|---|
| Invisible (mode 3) text over an image | OCR_LAYER | Yes |
| Clip-only (mode 7) text over an image, no other text | IMAGE_WITHOUT_TEXT | Refused, so safe |
| Clip-only text on a page that also has visible text | NATIVE | **No.** The trace does not report clip text; `get_text` does, so it reaches the derived text uncounted |
| White text over an image | NATIVE | **No** |
| Visible text drawn underneath a full-page image | NATIVE | **No** |
| Text with fill opacity 0 | NATIVE | **No** |
| 0.5-point text | NATIVE | **No** |
| Visible recognised text printed over a scan | NATIVE | **No**, and not detectable from render data alone |
| 96% visible, 4% invisible text | NATIVE | Acceptable; see 1.2 |

### 1.1 What the real copies show

`r11_review_scan.py` read every page of all 2,247 originals (43,544 pages, 74.4 million characters):

| Form | Copies |
|---|---|
| Any mode-3 character | 0 |
| White-filled text | 0 |
| Page where `get_text` returns materially more than the trace (clip text) | 0 |
| Image page with no text | 0 |
| Zero-opacity text | 2 (117 characters each, one line on page 1 of two Jammu and Kashmir judgments) |
| Text under 1.5 points | 295, never more than 1.3% of a copy's characters |
| Page with an image covering 60% or more and 100+ visible characters | 6, all Delhi High Court |

I looked at the six. Each is a court watermark at screen resolution (about 72 dpi) behind typeset text with
embedded fonts. They are native. So the register as it stands is clean on every form tested.

### 1.2 Recommended additions, in order

1. **Count hidden text by more than mode 3.** Treat a character as hidden if its render type is 3, its opacity
   is 0, its fill is white, or its size is under 1.5 points. Keep the 5% page threshold on that total.
2. **Compare the trace with the extracted text.** If a page's `get_text` character count exceeds the traced
   count by more than about 20%, call the page UNDETERMINED. This closes the clip-text gap.
3. **Flag scans carrying visible text.** A page with an image covering most of the page at 100 dpi or more,
   plus text, should be SCAN_WITH_TEXT and refused. A watermark is low resolution and stays native. The 80 to
   100 dpi boundary separates all six real cases correctly, but six is a small sample; report the measured
   value so it can be tuned.
4. **Drawing order.** If most text on a page is drawn before a covering image, refuse. One real page met this
   test (a figure on page 3 of an 18-page judgment), so apply it only to images covering most of the page.

A page-level 5% allowance means up to 5% hidden text can reach a quotable copy. That is acceptable only because
quotations are checked verbatim against the page. If a hidden span were ever quoted it would be a quotation of
text a reader cannot see. A stricter rule is cheap: keep 5% for classifying the page, and separately record any
hidden characters so the quoting step can avoid those offsets.

## 2. Does IMAGE_WITHOUT_TEXT over-refuse?

In principle yes: a native judgment ending in a scanned signature or annexure page would be refused whole. In
this register it refuses nothing; no copy has an image page without text. Keeping it conservative is right.
When it does start refusing copies, the better outcome is the same as for a partial extract: the copy's native
pages are sound and the image page simply has no quotable text. That belongs with the provision-level proposal,
not with R11.

One gap: a page that is entirely vector drawing (no image, no text) counts as native and blank. Two copies have
such pages. They are harmless here, but a scan stored as vector paths would pass.

## 3. Register v3 inclusion

Checked entry by entry against `QUALIFIED_POOL_CURRENT.jsonl`: all 2,247 entries are in the pool with the same
SHA-256, none is a withdrawn copy, and the only pool copies left out are the 112 SC-3 reports, which is what I
asked for. By my rules the register holds 1,676 SC-1, 524 SC-4, 39 SC-1b and 8 SC-2.

Nothing I would not apply. Three things to carry with it:

- **SC-4** shows the file is as the court signed it. Certificate chains and revocation were not validated, and
  40 court-signed copies outside the register have page labels that do not match their page count. Codex
  should see that before SC-4 is relied on beyond development.
- **Relevance is a separate question.** One of the six watermark copies I opened,
  `hc-delhi-2018-w-p-c-6151-2016-…`, is an excise-duty refund case. Completeness says nothing about whether a
  judgment belongs in a military-law corpus; the owner's standing instruction is item review for High Court
  relevance.
- **Outside the register,** the application's OCR refusal still keys on the metadata label. Your build plan
  records this. It must be closed before any second route to quotation exists.

## Limits of this review

I did not run the producer's tests or build. The synthetic pages were classified by a copy of the R11 logic,
not by importing the module. The scan used PyMuPDF 1.26.6 with MuPDF 1.26.11.
