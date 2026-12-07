# Wider disclosure assessment: manual wording in the repository

**Date:** 7 December 2026. **Revision scanned:** `b912beb5` (whole tree, 3,071 text files). **Status:** screening result and recommendation. No file outside the research folder was changed. Git history was not rewritten.

## 1. Conclusion

The wider scan found **no file in which a long passage of manual commentary is shown to be reproduced.** The eight files with the longest shared runs hold transcriptions of statutory forms from the Gazette copy of the Army Rules, which the manual also prints. Thirty-two further files hold sentence-length runs that this method cannot attribute. They need a provenance check by the folder owners, and none is in the research folder. Research recommends leaving history as it is.

## 2. Method

The first scan compared the repository with manual text after removing only the Army Act and the held Army Rules document. That set was too narrow, so anything the manual reprints from another public source counted as manual wording.

This scan (`knowledge_lib/disclosure_audit_wide.py`) removes every nine-word run that also occurs in any held public text: every section of every held Act, every held rule, regulation and notification, and all 4,300 held judgments. What survives is classed by the longest surviving run in each file. The output (`DISCLOSURE_AUDIT_WIDE.json`) holds paths, lengths and hashes only.

## 3. Result

| Measure | Count |
| --- | --- |
| Files with any run under the narrow comparison | 318 |
| Distinct nine-word runs found in those files | 6,741 |
| Runs explained by another held Act or its headings | 2,587 |
| Runs explained by a held judgment | 915 |
| Runs explained by another held public instrument | 224 |

| Class after widening | Longest surviving run | Files |
| --- | --- | --- |
| None | nothing survives | 155 |
| Short | under 15 words (heading, title, stock phrase) | 123 |
| Sentence | 15 to 39 words | 32 |
| Passage | 40 words or more | 8 |

### The eight "passage" files

All eight are form registers and their generators in `C13-A6-FORMS` (6) and `C12-CONSOLIDATION/forms_registry` (2). Longest runs are 45 to 53 words.

Research checked where these runs sit in the manual, by program and without printing any wording. In the three largest files, 93% to 97% of the shared runs lie within 400 words of the word "form" in the manual, and about 83% lie near "appendix". The register's own columns name the source as the Gazette copy of the Army Rules (source key `AR54-GAZ`), read from page images of Appendix III.

So the shared wording is the statutory forms. The scan flagged them because the held Army Rules text file stops before the appendices: it contains no form text at all. This is a gap in the comparison set, and also a corpus gap (section 5).

### The 32 "sentence" files

| Folder | Files | What the file names indicate |
| --- | --- | --- |
| WS-C-MML | 5 | manual paragraph index, edition status, page-image checks |
| WS-A-STATUTORY | 4 | transcription and amendment registers for rules |
| C12-CONSOLIDATION | 4 | statutory citation checks, form fields, marking hits |
| C13-A4-STATUTORY | 3 | provision versions and page evidence |
| C8-EVIDENCE | 3 | Gazette page-image checks |
| CALIBRATION-02 | 3 | reviewer page-image checks |
| PILOT-01, C13-A6-FORMS | 2 each | review records; form generators |
| six other folders | 1 each | registers and one OCR text file |

Most of these are registers that record what a page says, often an older version of a rule taken from a Gazette page. An older rule text is public law, but it is not in the held (current) rules file, so it cannot be explained away by this scan. Some files, by their names, record readings of manual pages (`WS-C-MML/mml1_para_index.csv`, `page_image_checks_wsc.csv`). Those are the ones most likely to contain manual wording, at sentence length.

Research did not open these files to classify them, because they belong to other work streams.

### The research folder

`V3-FABLE` has 20 files with runs under the narrow set. After widening, 14 have none and 6 have short runs only (headings and stock phrases). The earlier findings and the move of manual-derived statements to the private store stand (`DISCLOSURE_FINDINGS.md`).

## 4. Limits

- The scan finds copied wording. It cannot find paraphrase. A close paraphrase of manual commentary is still manual-derived.
- Nine words is a screening threshold. Shorter borrowed phrases pass.
- It does not decide whether the manual is restricted. All eight originals remain `UNVERIFIED_MANUAL` / `USER_SUPPLIED`.
- Only the tree at `b912beb5` was scanned, plus the research folder's own earlier commits (reported before). Other branches and older commits of other folders were not scanned.

## 5. Recommendations

| # | Recommendation | For |
| --- | --- | --- |
| 1 | Leave Git history unchanged. No passage-length reproduction of manual commentary was found, and the repository is private | Owner |
| 2 | Review the 32 sentence-class files by provenance. Where a run is manual commentary, replace it in a new commit with a locator and hash. Start with the WS-C-MML files | Engineering (folder owners) |
| 3 | Add the Army Rules appendices (forms) to the held rules text. The held file has no form text, which both inflates this scan and leaves the forms unsearchable | Engineering (corpus) |
| 4 | Add this scan to the checks run before a commit that touches manual-derived work, using the wide comparison set, and fail on any surviving run of 40 words or more | Engineering |
| 5 | Re-run after recommendation 3. The eight passage files should then fall to "none" or "short"; any that do not need a second look | Research |
| 6 | If the owner later decides the manual is restricted and wants history cleaned, scope it from the sentence-class review, not from the raw counts | Owner |
