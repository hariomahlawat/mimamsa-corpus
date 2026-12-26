# Part I: the comparison with the department's published file

The completeness record says "the same bytes as the department's published file fetched in December" and cites a document that is
not in this branch. This page gives the evidence behind that sentence and its limits. It changes neither the record nor its finding.

| | Address | Bytes | Pages | SHA-256 | Recorded |
| --- | --- | --- | --- | --- | --- |
| The copy in the library | https://www.cdaguwahati.gov.in/pages/books/Pension%20Regulation%20army%20Pt-I.pdf | 750,383 | 145 | `82717d4e0f5137efdb6a3ff6ddea82a2afdbb14ca0fb61b9c3bd64f2a7a1cf76` | identity record of the corpus generation; library document record: retrieved 26 November 2026 |
| The department's copy (Department of Ex-Servicemen Welfare, Ministry of Defence) | https://desw.gov.in/sites/default/files/PRA-Pt-I(2008).pdf | 750,383 | 145 | `82717d4e0f5137efdb6a3ff6ddea82a2afdbb14ca0fb61b9c3bd64f2a7a1cf76` | reviewer's document of 16 December 2026, section 10 |

So two government sites, at two addresses, gave the same file on two dates.

**Where the second row comes from:** `legal_knowledge/audit_work/V3-FABLE/M_manual/r11/CORPUS_GAP_AND_QUALIFICATION_R11.md` at commit
`de20740eaf7e04ff17c66f44e1860cca66ad913a` of this repository (branch `claude/v3-fable-corpus-qualification`), SHA-256 of that document
`5bbbeea540af03cda5a7d38776bdde082a20d36f497fdd3410d3f7625a443ad2`. The row was copied from it on 25 December 2026.

**Limits**
- The match rests on the size and SHA-256 that the reviewer wrote down. No separate log of that download is held, and the file was not
  fetched again for this page.
- "Published" means: offered for download by the department. It does not show that a printed edition reads the same, nor why the file's
  internal title says "Final Draft".
- The finding itself ("complete by manual examination of this copy") rests on the examination of the pages, not on this comparison.
