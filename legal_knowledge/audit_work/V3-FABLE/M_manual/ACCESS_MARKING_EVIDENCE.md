# Manual of Military Law: access-marking evidence and recommended dispositions

**Status:** evidence and recommendations for the owner. Not an access decision. Custody and redistribution restrictions are unchanged. Publication mode stays locator-only (owner direction, 6 December 2026).

## 1. The reported "CONFIDENTIAL" marking

**Finding: it is not a document classification marking.** It is one word printed inside a specimen form.

| Evidence | Detail |
| --- | --- |
| Where it occurs | Three files, once each: `MML 2.pdf` PDF p.304; `MML vol 2(AR).doc-1.doc`; `MML vol 2(AR).doc.doc` |
| What it sits in | Army Rules, Appendix III, Part IV, "Form of Delay Report". The word is the first line of the specimen, above the blank reference number, unit address and date lines |
| What it means | An instruction on how the *completed report* is to be marked when a unit sends it. It is part of the form the Rules prescribe |
| Where it does not occur | No file carries the word in a header, footer, cover, first page or last page. It does not occur at all in the Part I file, either Army Act file, or either Volume 3 file as a standalone line |
| Other occurrences of the word | Lower-case, in running text: confidential reports as evidence (Part I), and the Evidence Act's section on confidential communications with legal advisers (Volume 3). Ordinary legal usage |

## 2. Search for any classification marking

Method: private text of all eight files searched for CONFIDENTIAL, RESTRICTED, SECRET, OFFICIAL USE, NOT TO BE (published or communicated), copyright and printing lines; the eight original binaries searched for the same strings in single-byte and two-byte encodings; PDF metadata read; embedded images in the typeset PDF profiled.

| Check | Result |
| --- | --- |
| Standalone marking lines (whole line is a marking word) | One per file in the three files above; all are the delay-report form |
| "RESTRICTED" as a marking | None. All occurrences are the ordinary verb in running text |
| "SECRET" as a marking | None. Occurrences are the Official Secrets Act, "secret official code", votes kept secret, and a specimen charge about a lost secret document |
| "For Official Use Only", "Not to be published" | None |
| Copyright or publisher's rights statement | None found. No cover or preliminary pages exist in any file |
| Binary scan of the eight originals | Same three form occurrences; one "SECRET" inside Volume 3 running text. Nothing in two-byte (header and footer) text |
| PDF metadata | Typeset PDF: assembled 4 February 2012, no title or author. The two Word-export PDFs: created 19 March 2017, author field holds a departmental account label |
| Embedded images in the typeset PDF | 651 small images, largest 58 by 238 pixels: glyph-sized inserts, not page stamps. Their content was not read |

**Limits.** No cover, title page or preliminary pages exist, and a classification, if the printed book carried one, would normally be there. Word headers and footers were checked by string search of the binaries, not by opening each file in Word. The small images were not read. So the finding is: *no classification marking is present in the files as held*; it is not proof that the printed editions carried none.

## 3. A related fact that bears on access

**The held official text of the Army Rules already prints most of the manual's notes on the Rules.** The corpus holds `rules-army-rules-1954`, downloaded from India Code. Measured by six-word sequences:

| Manual material (typeset volume, Rules part) | Share also present in the held India Code text |
| --- | --- |
| Notes on the Rules | 85% |
| Rule text as reproduced | 85% |

The India Code document prints "NOTES" blocks after rules (158 such blocks) and the same explanatory notes. So the notes on the Army Rules are, in substance, already in a Government-published public source held in the corpus. The comparable check for the Army Act gives 2%: the held Army Act is the bare Act, and the manual's notes on the Act are not in it. Part I commentary and Volume 3 were not found in any held public text.

This does not settle redistribution. It does mean the Rules notes can be served from the held public document, with its own provenance, without relying on the user-supplied manual files at all.

## 4. Recommended dispositions

Recommendations only. `access_marking` in the manifest stays `NOT_YET_ASSESSED` until the owner records a decision. The machine-readable form is `access_dispositions.csv`.

| File | Marking evidence | Recommended access marking | Recommended app disposition now | For later authorised full text |
| --- | --- | --- | --- | --- |
| `MML 1.doc` (Part I commentary) | None found | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only | Admin first, then all users, after owner decision on redistribution. No public equivalent found |
| `MML 2.pdf` (typeset Act and Rules with notes) | Form heading only | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only | Preferred display rendition. Rules part largely duplicated by held India Code text |
| `MML vol 2(AA).doc.doc` | None found | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only; comparison use | Not for display: known transcription errors |
| `MML vol 2(AA).pdf` | None found | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only; comparison use | Not for display: export of the transcription |
| `MML vol 2(AR).doc-1.doc` | Form heading only | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only; comparison use | Not for display |
| `MML vol 2(AR).doc.doc` | Form heading only | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only; comparison use | Not for display |
| `MML vol 3.doc.doc` | None found | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only | Low value: reproduces public Acts, three of them replaced on 1 July 2024. Serve the Acts from held statute records |
| `MML vol 3.pdf.pdf` | None found | `NO_MARKING_FOUND_COVER_ABSENT` | Locator only | As above |

## 5. What the owner is asked to decide (unchanged, now with evidence)

1. Record an access marking for each file. Recommended value above.
2. Whether the manuals join the restricted-material register. Evidence here does not require it; absence of covers argues for caution until a custodian confirms.
3. Whether the Rules notes may be shown from the held India Code document now, as public official text, with the label "notes printed in the official publication; not rule text". This needs no manual file.
4. Redistribution of Part I and the Act notes, for which no public equivalent was found.

## 6. Design consequence

The system is designed so that full-text search, display and local model use can be switched on per work and per role by a recorded owner decision, with no rebuild: text is admitted to the private store now, indexed locally, and served only when `publication` allows. See `OPUS_DIRECTIVE_MANUAL_INCORPORATION.md` sections 1 and 9.
