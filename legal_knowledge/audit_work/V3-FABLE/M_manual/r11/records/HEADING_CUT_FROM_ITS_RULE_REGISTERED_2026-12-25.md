# Entitlement Rules 2008: headings cut off from their rules (25 December 2026, before any code)
**Finding.** In the text of these Rules 12 of the 14 rule headings stand as a paragraph of their own (rules 3 to 14). The passages shown in answers put such a heading at the end of the passage **before** it:
- A question that needs rule 12 (Competent Authorities) is shown rule 11, whose passage ends with the heading of rule 12. A question that needs rule 4 (Invalidment from Service) is shown rule 3 in the same way.
- One answer quotes nothing but the heading of rule 4 (28 letters).
- Rule 9 (Duty) is shown without its heading.

**Extent.** In 1,361 passages of law in stored answers of used questions, a script finds 28 that end with a numbered line and 7 that are only one. Read by kind: in the Entitlement Rules 2008 these are headings (12 passages); in the Army, Air Force and Penal Code most are footnotes of the print; a few single cases in the Army Regulations and the Tribunal Act. Other books of the library were not searched.

**What it explains.** Two of the seven misses among the eight needed rules (rules 4 and 12). For rules 8, 9, 10 and 14 the cause is still open. The likely way (from the pattern, not from the code): the words of the heading find the wrong passage.
**Not the same as** the repair of the endings of 25 December (PD-END-01), which corrected where a provision ends on the page of the provision.

## Marks for a repair, all needed
1. In these Rules every heading stands at the start of the passage with the first text of its rule; no passage ends with the heading of another rule, none consists of a heading alone. Checked for all 14 rules, by script and by reading.
2. No text is lost, doubled or changed; every passage keeps its page, and its place on the page is right.
3. General rule by the form of the text, not by book or rule number. Every other passage of the library that changes is listed; a random sample of 40 is read by the reviewer and none may be worse.
4. On the used sets (80, 18, 48) no needed provision is lost; every changed answer is listed.
5. Of the eight needed rules more than one is shown. No number is promised.
6. If the change alters the search data, it goes through the owner's rule on search data (24 December) first.

## Correction and addition (25 December 2026, still before any code)
**The reviewer's likely way was wrong.** The engineering session read the code: the search by provision finds the right rule. The rule is then tied to every passage it touches, and the answer opens the first of these, which is the passage before, because the heading stands at its end. The words of the heading mislead nothing there.
**The extent is larger than written above.** A rough count by the engineering session over the whole library, by form, gives 622 passages in 37 of 117 law books that end with a numbered heading (CrPC 1973 124, IPC 102, Navy Act 46, Evidence Act 43, Entitlement Rules 2023 39, Army Act 26). Tables of contents are counted too, so the real number is smaller. The count above concerned stored answers only.

**Two possible forms.** (a) In the app: when the first passage of a provision holds no more of it than its heading, the next one is opened. (b) New cuts in the library. Form (a) is tried first: it leaves library, word index and search data as they are, so the owner's rule on search data is not touched.

**Marks for form (a), all needed.** Marks 1, 2, 3 and 6 above were written for form (b); they stay for that form. For form (a) they read:
- **a1.** For each of the 14 rules, the passage opened for it holds the first text of that rule. The heading is seen with it, marked as coming from the passage before; page and place of both are right.
- **a2.** Library, word index and search data are byte for byte those of the build it is compared with.
- **a3.** For every provision of every law book: the passage opened before and after. Only provisions whose first passage holds nothing but the heading may change. All changes are listed by book; the reviewer reads a random sample of 40, and none may be worse.
- **a4.** On the 80, the 18 and the 48 no needed provision is lost; every changed answer is listed; the main list of the 80 is at most 2 % longer in letters.
- **a5.** Of the eight needed rules more than one is shown.
- **a6.** No answer of these sets shows a passage that holds nothing but a heading, from whichever search. Such a passage gives its place to the next one, with the heading above it; when that one may not be quoted, or stands in the answer already, the place goes to the next result. A page can still be found by its heading in the search.
- **a7.** What may not be quoted before may not be quoted after. If the next passage is withheld, nothing of it is shown and the answer does not present the passage before as the rule.

## Result on 123d9fb6 (25 December 2026): all marks a1 to a7 met
Tested on a program the reviewer built from the commit, with library exp18h, the search data of r6 and the register with 522 withheld pages.

| Mark | Result |
| --- | --- |
| a1 | met: rules 3 to 8 and 11 to 14 now open at their own text with the heading above; rules 1, 2, 9 and 10 did so already (by the engineer's list) |
| a2 | met as far as checked: only program code changes; same library and the same search data file (hash checked at start). The word index is built from that library by unchanged code; it was not hashed |
| a3 | met: 42 of 6,005 provisions change, none of an Act. The reviewer read the opening of all 42 instead of a sample: each begins with the provision's own text |
| a4 | met: no needed provision lost. The 80: 12 answers change, 0.2 % shorter; the 18: none; the 48: two |
| a5 | met: three of the eight needed Entitlement Rules shown instead of one (4 and 12 are new) |
| a6 | met: a heading alone in one answer before, in none after |
| a7 | met: no page newly shown from a withheld one. 40 excerpts from withheld pages of the Army Rules stood in the answers before and stand there unchanged, as pointers to the page and not as quotations |

**Gain:** needed provisions 49 to 52 in the main list, 52 to 55 anywhere (Army Rule 95, Entitlement Rules 4 and 12). The questions are used ones.
**To know:**
- The rough 622 passages of the first count were nearly all something else; 42 provisions are concerned.
- When the page with the heading is withheld, the rule opens without its printed heading (Army Rule 30). The label with the rule's number stays.
- In questions that name a judgment, Army Rule 9 (oath) now often stands where Rules 7 or 8 stood. None of these fits; that is the old weakness of the word search.

**Looked at in passing, no substitute for the test of r7:** this version also holds the named case and the closed block. 84 questions naming a judgment: 81 replies say that a held judgment is named, none of them has a block; three name none and have one. On the 80 the block stands under 74 answers, 16.5 % less above it. No page of the 522 is shown.
**Decision:** accepted for the release branch after r7, as a change of its own with full checks and a clean Codex review. Not part of r7.
