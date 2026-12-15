# Outstanding decisions: WP-1 R1, R2, R4, R7 and WP-2 D-3, D-4, D-5 (submitted 2026-12-08)

Status: decision request for the owner and producer. Nothing here is implemented, and nothing changes Contract 2.1,
receipt verification or the admission gates until it is decided. Each item gives:
- the exact question;
- the options;
- a recommendation;
- what follows from it;
- what happens if no decision is taken.

Evidence is from the corrected MKR-2 build (`P2/mkr2/corrected/MKR2_CORRECTED_BUILD_RECORD.md`), `WP1/WP1_REPORT.md`
section 6 and `WP2/WP2_REPORT.md` section 7.

Summary of the recommendations:

| Item | Recommendation | Who | Changes the contract? | Urgency |
|---|---|---|---|---|
| R1 | Pin and check the site zlib now; propose an encoder-independent G07 hash for a later contract minor | owner + producer | not now; later additive | before any site Python upgrade |
| R2 | Record the extraction library and version in GENERATION.json and the G07 receipt config in the next generation | producer | no (additive record) | next generation |
| R4 | Keep `/Matte` quarantined (as directed); support it, and any other class, only with an independent second implementation | owner | no | not blocking |
| R7 | Measure on the full population, then add the tightening byte check behind an admission revision | owner | no (tightening, fail-closed) | before comprehensive acceptance |
| D-3 | Revise the G06 rule so that it binds the derivative a document actually serves | producer + legal/technical review | admission revision, new receipts | before comprehensive acceptance |
| D-4 | Leave the 628 route B v1 records as they are; add a pointer to the successor | producer | no | low |
| D-5 | Adopt: pin PyMuPDF for producer tools and read pinned inputs from git blobs | producer | no | next producer run |

---

## WP-1 R1: the G07 hash depends on the PNG encoder

**Question.** For non-JPEG images the producer hashes MuPDF's PNG re-encoding, not the PDF's own bytes or pixels. The
site matches it only while its zlib's default-level deflate output is byte-identical to MuPDF's. That is true for
CPython 3.13 with zlib 1.3.1, which the build and site use today. Should anything change, and when?

**Options.**
- (a) Do nothing.
- (b) Pin the site's zlib now: a runtime check that refuses G07 recomputation, as UNVERIFIABLE with a reason, on any
  other zlib. Also record the zlib version in the build evidence.
- (c) Also ask the producer for a future additive contract item: a G07 hash of an encoder-independent form, such as
  the decoded samples plus width, height, bits per component and colour space, or the raw stream bytes. Receipts would
  carry both the old and the new hash during transition.

**Recommendation: (b) now, and (c) as a contract proposal.**

**Implications.**
- (b) changes no result today; all 406 still verify.
- (b) turns a silent hazard into an explicit refusal. For example, a future CPython built on zlib-ng would otherwise
  make every copy with a non-JPEG image MISMATCH.
- (c) needs a producer generation and a contract minor version, and its review belongs with the contract owners.

**If undecided.** Today's results stand. A Python or zlib upgrade on the build or site machine would make every such
copy fail closed and drop out of service. Nothing would be wrongly accepted.

## WP-1 R2: the producer's PyMuPDF version is not recorded

**Question.** The receipts and GENERATION.json do not record the PyMuPDF or MuPDF version that produced the image
inventory. The site emulates 1.26.6 / MuPDF 1.26.11, and that emulation was verified on all 407 copies. Should the
version be recorded in the exchange?

**Options.**
- (a) No.
- (b) Record `extraction_library` and its version in GENERATION.json and in the G07 receipt `config`, starting with the
  next producer generation (route B successor mode already records the PyMuPDF runtime, `e4d66964`).
- (c) As (b), and have the site refuse G07 when the recorded version is outside a list it has been verified against.

**Recommendation: (b), and (c) once two library versions have been verified.**

**Implications.**
- (b) is additive and does not change Contract 2.1.
- It lets a mismatch be diagnosed as a version change rather than a defect.
- (c) adds a fail-closed condition; its verified list would be maintained with the importer.

**If undecided.** A producer that upgrades PyMuPDF could cause unexplained G07 MISMATCH refusals. They fail closed,
but are slow to diagnose.

## WP-1 R4: unsupported image classes fail closed (`/Matte` and others)

**Question.** The site does not reproduce the following:
- soft masks with `/Matte` (1 copy in MKR-2: `hc-jkl-2025-wp-c-2914-2024-jkhc020064662024-1-2025-01-03`, sha256
  `cc1422f9…`, quarantined in the corrected build);
- CMYK, JPX, LZW and RunLength images;
- 16-bit images;
- Separation and DeviceN colour spaces;
- image masks.

Such copies are refused as UNVERIFIABLE. Should support be added?

**Owner direction already given (2026-12-08):** keep the `/Matte` copy quarantined until its image accounting can be
independently reproduced, and do not delay the broader build.

**Remaining question:** the standard for adding any class.

**Options.**
- (a) Never add classes.
- (b) Add a class only when at least one admitted copy needs it, and only when two things hold. First, a second,
  independent implementation reproduces the producer's hashes; for example, a reader not derived from the site code,
  reviewed by Codex. Second, negative tests for that class are included.
- (c) Add all classes up front.

**Recommendation: (b).** For `/Matte` this means implementing MuPDF's un-blend, `c = (c' - m) / a + m` per component
before PNG encoding, with an independent oracle. MKR-2 has only one such copy.

**Implications.**
- (b) keeps the site's acceptance surface exactly as wide as the evidence.
- The 1 copy stays unserved meanwhile. Its document remains in the bundle, but its C16 copy is quarantined, so it is
  not served at all; its v1 record does not stand in for it.

**If undecided.** The current fail-closed behaviour continues, which is safe.

## WP-1 R7: an identity that lists no images is not checked against the PDF

**Question.** A copy whose identity lists no images gets G07 NOT_APPLICABLE and no receipt, so nothing compares that
claim with the PDF. Should the importer refuse a PDF when its own recomputed image inventory is non-empty while the
identity lists none?

**Options.**
- (a) No check (current).
- (b) Add the check to `byte_issues` as a refusal, with a new reason code, behind an admission or importer revision.
- (c) As (b), but first measure on the full MKR-2 population how many admitted PDFs would be refused.

**Recommendation: (c), then (b).** In P1b, all 662 such PDFs had an empty site inventory, so no refusals are expected.
That has not yet been measured on the full 5,459-document bundle. The measurement is read-only and can run on the
corrected build.

**Implications.**
- This is a tightening, not a relaxation. It could only take copies out of service.
- Any copy it refused would point to a producer identity defect, to be corrected through the producer, not the site.
- It changes admission behaviour, so it needs the owner's approval and a fixture expectation update.

**If undecided.** A producer identity that omits images would go unchecked, and the gap would stay open.

## WP-2 D-3: which derivative G06 should bind

**Question.** For the 113 route B copies, G06 verifies the native PDF text layer. Route B itself found that layer
unreadable: its vocabulary overlap with the page OCR is below 0.5. In the corrected build, the document text for all
113 is the page-OCR derivative (`text_method: ocr`; for example confidence 95.6). The G06-verified derivative ships under
`text/<sha>.txt`, but it is not the text users search and read. No receipt covers the page-OCR text. Should G06 bind
the served derivative?

**Options.**
- (a) Keep G06 as is. This is correct for reconciliation, but it vouches for a text nobody reads.
- (b) A new admission revision in which G06 binds the derivative the document actually serves, the page-OCR text for
  these 113, with receipts re-issued in a successor generation.
- (c) Bind both: native layer for the source and the served derivative, as two receipts.

**Recommendation: (b)**, with the derivative selection rule written into the gate definition, and reviewed before
comprehensive corpus acceptance. It makes G06's guarantee describe what is served.

**Implications.**
- It needs a gate-rule decision, a successor generation with new receipts, and an HF write under ADR-0004.
- The rule must also cover the image-OCR case: 60 copies are refused today as `C16_IMAGE_OCR_DERIVATIVE_MISSING`.
- Contract 2.1 is unchanged if the receipt kind stays DERIVATIVE_VERIFICATION.

**If undecided.** The 113 remain served with page-OCR text that no G06 receipt covers. The status quo is acceptable for
engineering, but it should not pass comprehensive acceptance without an explicit decision.

## WP-2 D-4: the 628 route B v1 records cite the predecessor

**Question.** The 628 route B v1 records (P2-6 batch 1) say in their curation text that they rest on an eligible
admission in `e4732b81`. The successor `95dfc4c6` now ships, and the predecessor is retained and pinned. Should those
texts be regenerated against the successor?

**Options.**
- (a) Leave them.
- (b) Leave them, and add a machine-readable pointer (predecessor → successor) in the successor's generation record.
- (c) Regenerate all 628.

**Recommendation: (b).** The predecessor is retained for governance, so the citation stays true and verifiable.
Regenerating records whose meaning has not changed adds churn and review load.

**Implications.** No served text or verdict changes. A reader following the citation finds the predecessor, and the
pointer to its successor.

**If undecided.** Same as (a). This is cosmetic and low risk.

## WP-2 D-5: pin PyMuPDF for producer tools and read pinned inputs from git blobs

**Question.** Two conditions limited WP-2's reproduction:
- R-1: two registers were committed with CRLF renderings, so a working-tree read differs from the committed bytes;
- R-2: PyMuPDF is unpinned for producer tools.

Should producer tools pin PyMuPDF and read their pinned inputs from git blobs, `git show <commit>:<path>`, rather
than from the working tree?

**Options.**
- (a) No.
- (b) Pin PyMuPDF (1.26.6) in the producer requirements, record the runtime in every generation, and read pinned
  inputs from blobs.
- (c) As (b), and also add a `-text` attribute to the pinned register paths.

**Recommendation: (c).** WP-2 showed that both conditions are needed to rebuild a generation byte for byte. The kbuild
specs already use `-text`, which is why their pinned hashes hold on any checkout.

**Implications.**
- Producer reproduction becomes platform-independent.
- The PyMuPDF pin interacts with R2: the site emulation is verified for that version.
- Changing `.gitattributes` on existing paths needs a renormalising commit that changes no file content.

**If undecided.** Reproduction keeps depending on knowing those two conditions, as WP-2 documented.

---

## Not requested but open

- WP-1 R3: ocr_state and decorative status are asserted, not recomputed.
- WP-1 R5, R6 and R8, which are informational.
- Recovery of the 34 truncated originals: `RECOVERY/`.
- C-2: a distinct out-of-memory code.
