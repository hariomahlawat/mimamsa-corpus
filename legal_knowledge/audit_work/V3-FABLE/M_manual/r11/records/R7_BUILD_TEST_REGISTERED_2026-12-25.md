# Evaluation build r7: marks (registered 25 December 2026, before the build exists)
**Expected content:** release/r1.1 with PR 230 (keyboard use), PR 232 (judgment named in a question, e23a548c, only after a clean Codex review) and the register with 522 damaged judgment pages withheld (8ccc3681); library exp18h, search data 889d65fa and all other settings of r6. Not in it: Part I of the Pension Regulations. The block for court passages only on the owner's yes; it then has its own marks (JUDGMENTS_IN_ANSWERS_REGISTERED), run again on the build.

Tested on the reviewer's own copy with its own database. All marks needed:
1. **Identity:** commit on release/r1.1; every file agrees with SHA256SUMS; library and search data as in r6, register 8ccc3681; settings differ only in the register and folder names; 17,589 texts loaded.
2. **Answers:** the 80, the 18 and the 48 as in r6: same passages, text, order and notices. A difference is allowed only where a question names a judgment as "X v. Y" or a withheld page stood in the answer; each one is listed.
3. **Named judgments:** the first 24 questions, both sets of 20 and the small sets give the replies of e23a548c as tested, except where a page is now withheld. No judgment of another person is presented as the named one without the stated number of judgments with these parties. A named judgment whose pages are withheld is said to be held.
4. **Withheld pages:** none of the 522 pages can be quoted, by the page check and in any answer of these runs. Quoting on all other pages as in r6 (corrected pages one by one; of the rest a sample of 300).
5. **Keyboard:** on the screen, an answer's links, buttons and closed blocks can be reached and opened with Tab, Enter and Space, with a visible focus, and nothing traps the focus.
6. **Use:** start script, sign-in, answer, original page, print, saved work after a restart; written answers off; no call outside the computer. No page of the 17 letters quotable; code pairs 1,284 of 1,284.
7. **Way back:** r6 starts on the same database, shows the saved work and gives its earlier answers.
A build that fails a mark is not given to the owner. Not a release, not for production.

## Addition (25 December 2026, before the build exists): the block for court passages goes in
The owner decided PD-JB-01: "Yes, closed block". So r7 also holds claude/r11-judgments-block (b56f81bd, tested by the reviewer; a trial merge with e23a548c shows no conflict).
- **Mark 2** then allows one more difference in the reply: the new field `judgments_apart`.
- **Mark 8 (new):** the six marks of JUDGMENTS_IN_ANSWERS_REGISTERED are met again on the build: on the 80, all law passages above as in r6, every court passage in the closed block of its own answer, at least 10 % fewer letters above the block; heading in sight, opened by click, Enter and Space; printed in full.
- **Mark 9 (new), both changes together:** where the program says that the question names a held judgment, that judgment stands in the open list, not in a closed block. Tested on the first 24 questions and the two sets of 20. A question that names no case gets the block.
- **Way back (mark 7):** an answer saved in r7 opens in r6 with all its passages, and one saved in r6 opens in r7.

## The clash between the two changes: repair read, not yet tested by the reviewer (25 December 2026)
Engineering session, local version 3ad00549 (b56f81bd + e23a548c + one line in `NamesCase`, one test). The reviewer compared it with a plain merge of the two accepted versions: nothing else differs. The block now asks the same function that writes the reply's note on a named judgment, so the two cannot disagree on that. **The difference is accepted as code.**
The engineer's own measurement (not the reviewer's): of 304 questions 145 replies name a held judgment and none of them has a block; 154 of 156 used questions as in r6 apart from the block; 2,020 of 2,020 tests.
**Still to do by the reviewer:** marks 8 and 9 on the build itself, on questions of the reviewer's own.

## Amendment to mark 1 (26 December 2026, before the build exists): the block is a setting
Codex found on 61be3b42 that the closed block would also have reached ordinary sites, although PD-JB-01 covers evaluation builds only. The reviewer had missed this when accepting b56f81bd. Commit 9092c1e9 makes it the setting `JudgmentsApart`: 0 by default, refused as a development setting with activation enabled, 1 in the evaluated profile `config/research/wp7.json`.
**Read by the reviewer:** with the setting at 1 the rule is that of 3ad00549 (court passages, not contrary ones, none when a held judgment is named). Accepted as code; not run by the reviewer.
- **Mark 1 now allows one more difference:** the profile. The profile of r7 must equal that of r6 except for the one added entry `"JudgmentsApart": 1`, compared entry by entry; its hash in the settings must be the hash of the file. Register and folder names as before. Any other difference fails.
- **Added to mark 8:** the block is there because of the setting: the same program with r6's profile gives replies without the field `judgments_apart` (five questions).
- All other marks stand unchanged.

**For the signing decision:** a signed release that carries this profile would show the block on a site. PD-JB-01 does not decide that.

## Result (26 December 2026): r7 accepted as evaluation build, nine marks met
Build r7, commit fda54f37 (on release/r1.1), SHA256SUMS ee082bb9…. Tested on the reviewer's own copy with its own database, started by the build's own start script. By script and by looking at the screen; no legal review.
1. **Identity:** 359 of 359 files agree with SHA256SUMS. Against r6 only the register, the profile and `build.json` differ among the data files; the profile by the one entry `JudgmentsApart` 1. 17,589 texts loaded.
2. **Answers:** 80 of 80, 18 of 18 and 48 of 48 as r6 gave them: passages, text, order, notices and all other fields, apart from the block. None of the allowed differences was needed.
3. **Named judgments:** 125 questions in twelve sets; 124 as e23a548c. One differs, as allowed: a passage from a page that is now withheld changes from quotation to pointer. **Withheld judgments asked for by name:** 8 of 8 are said to be held; 5 are said not to be quotable, in 3 others judgments with the same parties are shown with their number (2, 7 and 2).
4. **Withheld pages:** 0 of 522 quotable. One stood in an answer, as a pointer that says it is not a quotation; its torn text is still printed there. 2,086 corrected pages served, 53 quotable, as in r6. Of 300 other pages drawn, 294 exist and all are as in r6, text and permission (6 numbers lie beyond the end of their document).
5. **Keyboard:** on one answer all 51 links, buttons and closed parts are reached by Tab, each with a visible focus, and the round closes; all 6 closed parts open and close with Enter and Space; a link opens with Enter.
6. **Use:** start script, sign-in, answer, original page, print and saved work after a restart work; no language model, written answers off. The browser asked no host but this computer; one look at the program's connections showed none to the outside. 0 of 79 pages of the 17 letters quotable. The code pairs give the same output as in r6 (1,284 rows; for 23 new provisions the program names no older section, which the script lists separately).
7. **Way back:** r6 started on the same database, showed the saved work and gave its answers (18 of 18). Whole answers cannot be saved in this program; their passages, kept in Studio with place and text, opened unchanged both ways.
8. **Closed block:** drawn on the screen for 98 questions, 87 with a block: every law passage above as in r6, every court passage in the block of its own answer, 922 passages, none lost. On the 80: 74 blocks, 16.5 % fewer letters above. Opens by click, Enter and Space, printed. With r6's profile the same program gives no block (18 questions; five were required).
9. **Both changes together:** 98 of the 125 questions are answered with the note that a held judgment is named; none of them has a block.

**Seen in passing:** where a question names a case that is not held, the court passages mostly stay in the open list (10 questions). That is the rule as accepted, not a fault.
**A mistake of the reviewer's, corrected:** the first run of the 80 compared old files in a folder of the same name; asked again in a new folder.
**Not tried:** a double click on the start file, a new user name typed by hand, the owner's own database, Shift+Tab, a screen reader. No quotable corrected page has been checked by a person.
Not a release, not for production.
