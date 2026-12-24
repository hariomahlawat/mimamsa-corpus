# Issue frameworks on the Commander page

Three subjects are laid out as a course of action: **Arrest, hearing and inquiry**, **Disciplinary matters** and **Administrative action**. Each has facts to settle first, ordered steps, the provisions for each step with the role each plays (authority, procedure, safeguard, limit, exception, remedy), and a list of safeguards.

**What it is not.** It is an AI-prepared navigation aid. No one has reviewed it as law. Step labels are navigation wording; the law appears only as printed text from the held copy, with a link to the provision's own page. A step may not apply to a case.

**How it was made.** Steps were ordered from the existing structured statements (857 across the three subjects, AI-reviewed only) and the held printed text. The makers saw no officer question. The provisions are named by number in `CommanderWorkspace.cs`, resolved through the provision index, and shown as "not available" if the held heading does not fit.

**Where it acts.** Only on the Commander page. It is not read by search and does not change any answer.

**Status.** Experimental. First comparison with the earlier pages (32 development problems, AI readers): officers could find 4.45 of five things they need, against 3.95. It did not pass, because one provision cut short on the page misled on one problem. The page now lists each provision on one line and opens its text whole. That form is being read once more; if it does not pass, the earlier pages return.

**Known gaps**
- The administrative subject is the weakest: 8 of its provisions had no supporting statement and were chosen from the printed text.
- Not covered: convening and conduct of general and district courts-martial, confirmation, framing of charges, reduction in rank, pension consequences, and the forms in the appendices.
- Regulations paragraphs on courts of inquiry and the review of summary awards are held but not yet placed.
