# Old and new criminal codes: about forty rows of the comparison are read wrongly (found 25 December 2026)
**This is in builds already made**, r4 included (same parser, Statutes/Correspondence.cs), wherever the relations of a statute are shown (/api/documents/…/relations). It was found while checking mark 4 of the third criminal-law idea.

- The table held (Bureau of Police Research and Development) is right where looked at: its page 4 sets section 35 of the new procedure code against 41 and 41A of the old.
- The program reads some rows shifted: the old section number, printed on a line of its own with the comment, is taken for the start of a new row. So section 35 (arrest without warrant) is given the old section 30, and **section 42 (protection of members of the Armed Forces from arrest) the old section 40 instead of 45.** Old section 45 then has no counterpart at all.
- Second fault: a row whose comment begins with "New" ("New proviso is added") is marked as a new provision, though the table names the old section beside it.

**Extent, by script:** every section of the three new codes was asked, and the heading compared with the headings of the old code.
| Table | clear heading match | agrees | differs |
| --- | --- | --- | --- |
| BNSS and CrPC | 462 | 432 | 30 (21 another section, 9 "new") |
| BNS and IPC | 260 | 248 | 12 |
| BSA and Evidence Act | 153 | 152 | 1 |

List: CODE_CORRESPONDENCE_MISREAD_ROWS.json (43 rows). Not each is an error: headings mislead in a few (BSA 132, BNS 304 and 309; "heading says" is a hint, the table decides). About 40 are. Rows without a clear heading match were not checked (BNSS 531 sections, 36 without any row; BNS 58 without any row), so the true number may be higher.
What softens it: the app calls each row a candidate from a secondary source and prints the row. What does not: the wrong section stands there as a link, on the very provisions a commander needs when police want a soldier.

## Asked of the engineer, before any further evaluation build
1. Until repaired, a row whose two headings do not agree and whose reading is doubtful is not shown as a counterpart; the page of the table is linked instead.
2. Read the table by its columns (positions on the page), not by the order of lines; for a fixed table a checked data file made at development time is equally good.
3. Marks: every row of the three tables compared with the page image by two independent readers; no wrong pair; a section without a row says so; "new" only where the table's own old-section column says so.
