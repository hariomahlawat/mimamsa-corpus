# Mimamsa RC-1: independent product assessment

Fable, 15 December 2026. Based on a browser evaluation of the RC-1 evaluation copy as the test User and test Admin: every workspace walked, 17 research questions, about 40 searches, and error-path testing. Details are in `PRODUCT_EVALUATION_REGISTER.md` (38 findings) and `RESEARCH_QUESTIONS.md`. This is a preliminary independent view; final acceptance is Codex's.

## 1. Is it useful to its intended users?

**To a legal researcher: yes, today, as a search-and-read library.** It finds a section, a case number or a phrase in under a fifth of a second across 5,138 documents, opens the original at the right page, and is careful about what it has and has not checked. That is a real tool.

**To an ordinary officer or commander: not yet.** The feature built for them, Ask, gave a good result on 5 of 16 questions and a poor one on 7. It takes about a minute, returns six passages and no answer, and on the poor questions it led with law from the wrong service or an unrelated code. An officer cannot tell a good result from a poor one without already knowing the law.

**Is it trustworthy?** In the narrow sense, yes: I saw no misquoted source, the caveats are accurate, and it never claimed legal approval. In the sense that matters to a user, only partly: an unrelated section shown as a "Quotation" that "bears on the question" will be read as the answer, whatever the small print says.

## 2. Strongest and weakest capabilities

| Strongest | Weakest |
| --- | --- |
| Search speed and exact matching of sections, case numbers and neutral citations | Ask on situational, date-dependent and plainly worded questions |
| Phrase search for leading cases | Recognition of "Army Rule 180", the commonest rule citation, which finds nothing |
| The reader: original page, marked passage, text view | Statute reading on a laptop screen: the rule text is pushed off the first screen |
| Honest status of omitted provisions (Army Act s.75) | Saying when a named Act or order is not held |
| Error handling and input safety | Plain language: internal codes and project terms on most screens |
| Admin withdrawal and reinstatement; role separation | Quotable coverage: the Army Rules and the leading Supreme Court cases are discovery only |

## 3. Material release blockers

None is Critical. For a release labelled a Research Edition and given to officers, I would fix these seven first; each is small in engineering terms.

1. **PE-01:** "Army Rule 180" and similar searches return nothing.
2. **PE-11:** unrelated passages shown first, badged as quotations bearing on the question, when the model did not choose between them.
3. **PE-12:** a suggested example question fails.
4. **PE-14:** no statement when the named Act or order is not in the library.
5. **PE-24:** the statute reader shows almost none of the statute at 1366x768 and none at 1024x768.
6. **PE-28:** tribunal orders and internal codes in the statute list.
7. **PE-30:** one wording pass to replace internal terms with plain sentences.

If time allows only three, take PE-01, PE-11 and PE-24.

## 4. Recommended immediate improvements

Besides the seven above, these are quick and visible: replace the failing search example (PE-02); stop the filter panel and the Evidence panel covering content (PE-10, PE-25); say "Rule" for rules (PE-29); show rule text on the Commander pages (PE-33); tidy the Studio blanks (PE-34).

One presentation change would do more than any of them: on the landing page and above every Ask answer, say in one sentence what Ask is. For example: "Ask finds passages; it does not write an answer and may show unrelated ones. Search is faster when you know the section or case."

## 5. Roadmap

**R1.1: make Ask worth the minute**
- Service and rank vocabulary, so Army ranks get Army law (PE-13).
- Fixed headings for the response: provision, judgments, qualifying or contrary authority, not found (PE-16).
- Date-aware routing through the provision records (PE-15).
- Show search results at once and refine in place (PE-17).
- All-words matching, title boost and court-level ranking in search (PE-04, PE-07); the authority signal and ranked provision map already delivered in increment 9 can feed this.
- Reported citations, synonyms and spelling (PE-05, PE-06).
- Qualify the Army Rules and the most-cited Supreme Court judgments for quotation (PE-08).
- Feedback that can be read and acted on (PE-22); Word export (PE-35).

**Later**
- "Judgments citing this provision" on every statute page in place of the Graph form (PE-32).
- A working as-of-date view once legal review exists (PE-31).
- Commander pages that link rules, leading cases and a checklist for each task.
- Written, cited answers, only after an evaluation shows the passage selection is reliable.

## 6. Limits of this assessment

- One evaluator, one day, one machine; 17 questions is a sample, not a benchmark.
- The "expected authorities" are my research judgement and were not legally verified.
- Not tested: session timeout and lockout, the Cancel button, the Commander presentation switch, dark theme, HTML export, a keyboard-only pass, measured contrast, two users at once.
- The instance stopped once when the machine restarted; that was the machine, not the application.
- I changed nothing outside the disposable copy. Inside it I created two private Studio documents, recorded one feedback item, and withdrew and reinstated one notification as the test Admin.
