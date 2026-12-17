# Army pension and disability files (owner approval 2026-12-17)

These files were uploaded to the private dataset `hariomahlawat/mimamsa-corpus`, branch `stream-a-mkr2`, as new paths only. `main` is unchanged (`f8a46dfa`).

**Pin: `0b5b2384079853918a2793c10bb22dfbdf09d1a4`** (parent `89fe0f3d`). 95 new paths: 24 originals, 24 served texts, 24 metadata records, 19 unreviewed recognition texts, 4 manifest additions. The manifest sha256 is `dfb471ac…`, committed in git before the upload.

**Contents:**
- 23 letters of the Ministry of Defence / Department of Ex-Servicemen Welfare, 1984–2025, on disability pension, casualty awards, medical boards and appeals.
- The Pension Regulations for the Army, Part II (2008).
- Source: the department's site, one logged request each on 2026-12-16. The address and fetch time are in each record.

**How the records were made:**
- **Number and date are as printed.** Where recognition was doubtful, they were read from the page image: the 2001 letters (recognised as 2004), handwritten days (02.09.2021, 17 June 2021), the 2021 inter-departmental note dated at its foot, and the 2005 letter, whose number is partly illegible and is left blank.
- **Status is `unknown` for every file.** Later amendment, supersession or withdrawal has not been checked, and no letter is marked as governing. No relation between letters is proposed. Titles are the printed subject lines.
- **Text:** the PDF text layer is used where it reads as text, otherwise Tesseract (eng, 300 dpi). A second pass (400 dpi, thresholding, two page modes) raised 2 pages above 80.
- **Pages below 80 confidence (14 pages, 4 files)** are kept out of the served text and listed in `…_ocr_review.csv`. The 1984 letter (1 page, 51) therefore serves no text until a human transcription or better recognition is reviewed.
- **Disclosure:** no access marking was found on any page. The only matches were "Secretary" and quotations of the Official Secrets Act inside the regulations.

**Verification:**
- `pension24.py verify` did a fresh download at the pin: 95 of 95 files match, 0 of 56,459 parent paths changed, `main` unchanged.
- The first verification reported `attributes_file_change: UNEXPECTED`. HF stores the three smallest PDFs (44–62 KB) without LFS, so it appended 21 storage rules, not 24. The data was correct. The check now expects rules only for the files stored in LFS, and the second verification, in a fresh folder, passed (`all_ok: true`).

`pension24.py` plans, uploads and verifies.
