# Regulations for the Army: ingestion and Hugging Face record (2026-12-16)

The owner approved both volumes for the local development library and the private dataset on 2026-12-16 and stated that
they are unclassified. No text of the Regulations is held in this repository.

| Item | Value |
|---|---|
| Dataset, branch | `hariomahlawat/mimamsa-corpus` (private), `stream-a-mkr2` |
| **Pinned revision** | `a55fe511cbcb01cb274ce6b6eff222826d262a9d` (correction) |
| First commit | `481e952a6d1e2a8e47a25a388b50b5f6e4c79b76` |
| Parent | `0be2b74d4dfaa6157e8109f9310854e63c035770`; `main` unchanged (`f8a46dfa`) |
| Added | 1,094 new paths: 2 originals, 2 text files, 2 metadata records, 1,085 paragraph records, 3 manifest additions |
| Corrected | 2 paragraph records added (473, 1368), 103 replaced, 1 batch note |
| Volume I | sha256 `78e58832ce6be898a37b57346500b0da2f750b6e5d8a3d73980cc44ea3a81b81`, 154 pages, paragraphs 1 to 550 |
| Volume II | sha256 `49b207c08f26e88373fe4f8e9b54de939381977c806179bcc0c0caeee4318c89`, 178 pages, paragraphs 551 to 1405 |
| Verification | fresh download of both batches at the pinned revision: 0 of 1,097 differ. First batch: 0 of 55,336 earlier files changed, apart from two storage rules that the library appends to `.gitattributes` |

## What is known and not known

- **Source:** owner-supplied typed copies. No title page, publisher or date is printed.
- **Edition:** 1987 is inferred. A draft amendment typed into Volume I at paragraph 364 names the "Revised Edition, 1987".
- **Amendments:** completeness is not verified. Every record has status `unknown`. The latest year that reads as a real date
  is August 2003 (Volume I); later-looking numbers (2006, 2016, 2018) are form numbers.
- **Access marking:** none is printed in either volume.
- **Paragraph 364 (complaints):** the copy itself marks this wording as a *draft* amendment. Whether it was issued is not
  known, so it must not be shown as settled text.
- **Numbers without text:** 279 numbers are printed blank and 40 are not in the copy. `PARAGRAPH_REGISTER.json` lists both.
- **Correction:** the first batch missed paragraphs 473 and 1368, leaving their words at the end of 472 and 1367, and dropped
  the first letter of three headings (57, 409, 630). A second splitter, written for the application, exposed the fault. Both
  now agree on every paragraph, and every number without text was checked again against the source. The batch note in the
  dataset does not mention the three headings; this file does.
- **Excluded:** the owner's travel regulations file, on the owner's instruction.

The owner's designation of this copy as the project's reference is not source authentication or legal validation.

## Reproduce

`regs_paragraphs.py` splits the volumes; `hf_regs_write.py` has `plan` (with `--check`), `upload` and `verify`. The manifest
was committed (`995ca20e`) before the upload and reproduces from the splitter at that commit. `hf_regs_correct.py` makes the
correction with the present splitter. `HF_WRITE_RECORD.json` and `HF_CORRECTION_RECORD.json` hold the verification results.
