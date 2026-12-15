# The manual as a source of legal knowledge candidates: model

**Status:** research design, refining `MANUAL_INCORPORATION_STRATEGY.md` after the owner's review of 6 December 2026. It replaces that document's treatment of the manual as only a commentary and navigation layer, and its currency states (section 6 there). Nothing here is legal validation. AUTH-LEDGER stays at v0.

## 1. Change of stance

The earlier strategy kept the manual beside the law as something to display. The owner's direction is to use it as a **source from which knowledge is extracted**: concepts, procedure, conditions, exceptions, responsibilities, definitions, evidence requirements and relationships.

The rule that does not change: **manual commentary cannot by itself establish binding law.** The model squares the two by making every extracted item a *candidate* that must be checked against statute, rule, authenticated regulation and judgment, and by recording on the candidate exactly what the check found.

The manual's value is that it tells us **what to look for and how the pieces relate**. The law's text tells us whether the manual is right.

## 2. The candidate

One candidate is one checkable statement. Fields (the pilot file `pilot_arrest_custody/candidates.json` uses them):

| Field | Meaning |
| --- | --- |
| `kind` | DEFINITION, POWER, DUTY, RIGHT, CONDITION, EXCEPTION, PROCEDURE_STEP, EVIDENCE_REQUIREMENT, CONSEQUENCE, RELATIONSHIP |
| `statement` | Short, in the project's own words. Never manual wording |
| `actor` | Who acts or is bound |
| `modality` | MUST, MUST_NOT, MAY, SHOULD, DEFINES, EXEMPTS, INTERPRETS, CONSEQUENCE |
| `modality_basis` | Where the force comes from: section 4 below |
| `time_limit`, `form`, `temporal` | Where the statement carries them |
| `manual` | Manual unit anchors the statement was drawn from. Empty where the law says something the manual does not |
| `authority` | Exact quotes from held statute or rule text, with provision |
| `judicial` | Exact quotes from held judgments, with line, and the effect: RESTATES, APPLIES, HOLDS, QUALIFIES, QUOTES_REGULATION |
| `verdict` | What the check found: section 3 |
| `searched` | For a negative: what was searched and found empty |
| `open_question` | Pointer to a question for a competent human |

## 3. Verdicts: what checking a manual statement can find

| Verdict | Meaning | May it be shown as law? |
| --- | --- | --- |
| `CONFIRMED_BY_STATUTE` | Held statute text says it, quoted | The statute may be; the manual adds explanation |
| `CONFIRMED_BY_RULE_TEXT_VERSION_UNRESOLVED` | Held rule text says it, but the rule's amendment state is not resolved | Rule text may be shown with that caution |
| `FOLLOWS_FROM_RULE_TEXT` | A direct consequence of the quoted words | With the quote |
| `CONFIRMED_BY_JUDGMENT` | A held judgment holds it, in the court's own words | The judgment may be |
| `MANUAL_INTERPRETATION_STATUTE_SILENT` | The manual reads words of the statute a particular way; the text does not settle it | No. Shown as the manual's reading |
| `MANUAL_INTERPRETATION_CONSISTENT_WITH_DEFINITION` | As above, and consistent with a definition | No |
| `MANUAL_ONLY` / `..._CONSISTENT_WITH_PERMISSIVE_STATUTE` / `..._NO_HELD_AUTHORITY_FOUND` | Advice or a proposition with no located legal source | No. Advice |
| `MANUAL_WIDER_THAN_CITED_AUTHORITY` | The manual states more than the provisions it cites support | No. Flagged |
| `MANUAL_DIFFERS_FROM_STATUTE` | The manual contradicts or misdescribes held text | No. Blocked; fidelity or currency finding |
| `STATUTE_RULE_DIFFERENCE` | The Act and the Rules say different things on the same point | Both shown; open question |
| `SOURCES_DIFFER_ON_INSTRUMENT` | Two sources name different instruments or dates for the same thing | No. Open question |
| `JUDICIAL_QUALIFICATION_NOT_IN_MANUAL` | A judgment adds or limits something the manual is silent on | The judgment may be; the manual is marked incomplete |
| `REGULATION_NOT_HELD` | Rests on a regulation of which no edition is held | No |
| `PARTLY_CONFIRMED_COMPLETENESS_NOT_CHECKED` | Part confirmed; the "only" or "no other" part unchecked | Only the confirmed part |

The pilot produced every row of this table from fifty-five candidates on one stage. That spread is the argument for the model: a manual passage is not one kind of thing.

## 4. Where a duty's force comes from

A commander must be able to tell a legal requirement from good practice. `modality_basis` takes exactly one value:

| Basis | Source | Strongest modality allowed | Display label |
| --- | --- | --- | --- |
| `STATUTE` | An Act, held and quoted | MUST | Required by the Act |
| `RULE` | Statutory rules, held and quoted | MUST | Required by the Rules |
| `BINDING_REGULATION_AUTHENTICATED` | A regulation whose edition and binding character are authenticated under the evidence standard | MUST | Required by Regulations |
| `ADMINISTRATIVE_ORDER_UNDER_RULE` | An order or authorisation made under a rule (for example, who may sanction) | MAY, DEFINES or CONSEQUENCE; never MUST | Order under the Rules |
| `ADMINISTRATIVE_DIRECTION` | Policy letters, Army Orders, instructions | SHOULD until authenticated and its binding character is legally confirmed | Administrative direction |
| `JUDGMENT` | A held decision, court's own words | CONSEQUENCE or INTERPRETS; never MUST | Held by the court |
| `MANUAL_COMMENTARY` | The manual's reading of the law | INTERPRETS | The manual's reading |
| `MANUAL_ADVICE` | The manual's recommendation | SHOULD | The manual advises |
| `CUSTOM_OR_UNAUTHENTICATED_REGULATION` | Usage of the service, or a regulation cited but not held | SHOULD | Service practice (source not held) |

**Single source of truth (7 December 2026):** `knowledge_lib/modality_rules.json`, version 2. This table summarises it; where they differ the file governs. The checker, the sanitiser, the custody timeline and the roadmap read or cite that file. The rules it enforces:

- MUST or MUST_NOT needs a `STATUTE` or `RULE` basis, a quote verified inside the exact provision or sub-rule named (editorial notes and printed orders excluded), and a word of obligation or prohibition in that quote. `BINDING_REGULATION_AUTHENTICATED` is defined but unavailable: no regulation is held and authenticated, so the checker rejects it.
- A judgment never produces MUST. A holding is shown in the court's words with its date and bench. Turning it into a standing duty is a decision on ratio and current status, which is a review item.
- Commentary, advice, custom and administrative direction can never be MUST.
- Basis and verdict must agree (for example, a `RULE` basis cannot carry a manual-only verdict).
- A statement on a law basis labelled INTERPRETS needs a FOLLOWS or DIFFERENCE verdict.

These are engineering rules for research candidates. They are not a statement of what binds in law, and a candidate that satisfies them is not legally validated.

Today no regulation is authenticated, so `BINDING_REGULATION_AUTHENTICATED` is empty. Everything the manual attributes to the Regulations for the Army sits in the last row until an edition is admitted.

## 5. Evidence states: seven separate questions

The earlier demonstrations folded several different situations into one "no recorded issue" state. They are separated here. `evidence_states.py` computes them for all 410 provisions; results in `PROVISION_EVIDENCE_STATES.csv`.

| Axis | Values | Question it answers |
| --- | --- | --- |
| Instrument | `HELD_SPLIT`, `HELD_UNSPLIT`, `NOT_HELD` | Do we hold this Act, Rules or Regulations at all, and in usable form? |
| Record | `RECORD_HELD`, `RECORD_MISSING`, `PROVISION_OMITTED_OR_REPEALED` | Is there a record for this provision? |
| Version | `VERSION_HISTORY_ON_RECORD`, `VERSION_UNRESOLVED` | Do we know what the provision said on a given date? |
| Issue | `P1_CONFLICT_RECORDED`, `ISSUE_RECORDED`, `NONE_RECORDED` | Has a conflict or defect been recorded? |
| Issue basis | `COMPARED_WITH_HELD_RECORD`, `NOT_COMPARABLE_NO_RECORD` | Could a defect have been found? |
| Manual | `ANNOTATED_WITH_NOTES`, `REPRODUCED_NO_NOTES`, `NOT_LOCATED`; plus `CITED_IN_PART_I` (historical commentary) | What does the manual offer here? |
| Judgments | `MENTIONS_FOUND(n)`, `SEARCHED_NONE_FOUND`, `NOT_SEARCHED` | Was judicial evidence looked for, and found? |

Measured over the 410 indexed provisions:

| Finding | Count |
| --- | --- |
| Army Act provisions with a held record | 198 (7 of them omitted or repealed) |
| Army Rules provisions with a held rule-level record | **0 of 212** (the Rules are held as one unsplit document) |
| Provisions with a recorded issue | 44 (16 at priority one) |
| **Provisions the old state called "no recorded issue" where no record exists to compare against** | **186** |
| Provisions with at least one held judgment naming them (pattern search, lower bound) | 157 |
| Provisions with none found | 253 |

**Display rule.** A page shows one derived state, in this order: omitted → blocked by recorded conflict → qualified by recorded issue → **not verifiable, record missing** → unverified, no issue recorded. The fourth is new. "No issue recorded" is now only ever said of a provision that had a held record to be compared with.

**Genuine absence of evidence** is a separate statement and needs a recorded search: what was searched, with what patterns, on which corpus release. `SEARCHED_NONE_FOUND` on the judgments axis means two conservative patterns found no file naming the provision. It does not mean no decision exists.

An example of why the axes matter: rules 25 and 172 to 176 were omitted in 1993. Because no rule records are held, the system cannot know that from its own data; it knows only because earlier audit work recorded it. The record axis says `RECORD_MISSING`, not `OMITTED`, and the display state is "not verifiable".

## 6. How candidates are produced and checked

| Step | By | Output |
| --- | --- | --- |
| 1. Select the stage and its manual units | Rule: Part I sub-heading, provisions cited, notes on those provisions | Unit list with locators and hashes |
| 2. Draft candidates from the units | Model, reading privately | Candidates with anchors |
| 3. Attach authority | Model proposes quotes; **program verifies each quote is in the held text at the stated provision or line** | Verified quotes or a failure |
| 4. Assign verdict and basis | Model | Verdict from the fixed list |
| 5. Deterministic checks | Program | Quote, anchor, modality-discipline and vocabulary checks |
| 6. Independent adversarial review | A second model, given the sources and told to find errors and omissions | Findings by severity |
| 7. Correction | Author, with each change logged | Revised candidates |
| 8. Legal review | Competent human, at the tier the output needs | The only step that can make a candidate usable |

Steps 1 to 7 were run for the arrest and custody stage. Step 8 has not happened for anything.

What the pilot showed about this method is in `pilot_arrest_custody/PILOT_ARREST_CUSTODY.md`. In brief: the program caught two misquotes and three wrong line numbers of mine before review; the independent reviewer then made 33 findings, 3 of high severity, including two paraphrases that changed the manual's practical effect and one whole topic (civil arrest) I had omitted. All 38 original candidates had passed the deterministic checks before that review. The checks show the evidence is where it is said to be, not that the statement is right or complete.

## 7. What the manual contributes that the statute does not

From the pilot stage, by candidate kind:

- **Structure.** The order of duties over time (on committal, at 48 hours, every eight days, at the 48th day, at two months, at three months) is assembled from one section of the Act, one more section, three sub-rules and two notes. No single legal text sets it out. The manual does.
- **Relationships.** Which definition a term in a section depends on; which rule was made under which sub-section; which form goes with which report; which offence is committed by breach of which duty.
- **Interpretive glosses.** How a phrase is understood in practice. Valuable, unverified, and exactly the points a legal adviser should be asked about.
- **Evidence requirements.** What must be proved for an offence and how. The statute never states these.
- **Advice and custom.** How to do the thing properly.

And what it lacks: everything decided by courts (in the pilot stage, that illegal pre-trial custody does not undo the trial but can attract compensation), and everything after its date (set-off of custody against sentence, 1992).

## 8. Scale

The pilot stage produced 55 candidates from 12 Part I paragraphs and the notes to 5 provisions. Part I has 352 paragraphs and the annotated volume at least 1,285 notes. A rough projection is some thousands of candidates. That is an estimate from one stage, not a measurement, and stages differ.

The limiting step is legal review, not extraction. The model therefore ranks candidates for review: `MANUAL_WIDER`, `SOURCES_DIFFER`, `MANUAL_INTERPRETATION` and anything with a time limit first; `CONFIRMED_BY_STATUTE` last, since the statute speaks for itself.

## 9. Restrictions preserved

- Candidate statements are short and in the project's words. Manual wording stays in the private store. The reviewer was told not to copy more than twelve consecutive words.
- Publication stays locator-only. A candidate drawn from the manual is shown to users only under the same decision that governs manual text, unless its verdict is a confirmation by public law, in which case the law is shown and the manual is cited as locator.
- No candidate enters AUTH-LEDGER. No edge is created from a candidate.
- Edition authentication remains NONE. Work continues without it, as directed; every citation still says so.
