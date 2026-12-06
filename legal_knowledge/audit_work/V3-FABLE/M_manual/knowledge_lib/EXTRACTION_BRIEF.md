# Brief for an independent extractor of manual-anchored legal knowledge candidates

You are one of two extractors working **independently** on the same stage. Do not look for, read or rely on any other extractor's output, any `candidates*.json`, any earlier pilot report, or anything under `E:\Mimamsa-Protected-Eval`. Work only from the bundle you are given and the held corpus.

## What you are doing

The Manual of Military Law (restricted, unauthenticated edition) explains procedure. It is **not law**. You read its explanation of one procedural stage and turn it into short, checkable **candidates**, and you check each one against the held text of the Army Act, the Army Rules and held judgments. A candidate records exactly what the check found. Nothing you write is legal advice or legally reviewed.

## Sources

| Source | Where | Status |
| --- | --- | --- |
| Private bundle for the stage | path given in your task | Sections A and B are restricted manual text. C and E are public law text. D is public commentary |
| Held Army Act sections | `E:/Mimamsa-Data/v3-fable/corpus/data/sections/act-army-1950/s<N>.json` (field `text`) | Public law text |
| Held judgments | `E:/Mimamsa-Data/v3-fable/corpus/data/text/*.txt`, metadata in `.../meta/<doc_id>.json` | Public. Read-only |

Rules about sources:

- **Never copy manual wording.** No more than eight consecutive words from sections A or B may appear anywhere in your output. Write in your own words.
- Section D (notes printed in the India Code edition of the Rules) is commentary and is **not independent** of the manual: it is an earlier state of the same notes. Agreement between B and D confirms nothing.
- Quotes of law must be **exact** substrings of section C or E text (or of a held Act section file), and must name the exact unit: `s.80`, `r.22(1)`, `r.23(4)`, `r.22(3)(a)`. Use the most specific unit that contains the quote. A quote that runs across two units must be split.
- A judgment quote must be from the **court's own reasoning**, not a headnote, not counsel's submission, not a passage the court quotes from elsewhere. Give `doc_id`, the 1-based line number in the held `.txt` where the quote starts, and the quote (one line's worth, exact).
- Search the held judgments yourself (Grep) for the provisions and terms of the stage. Record what you searched for, including searches that found nothing. Do not use the web. Do not use commercial databases.
- If the law says something material that the manual does not (later amendment, proviso, judgment), make a candidate for it with an empty `manual` list.
- Do not write to the corpus folder. Do not write anywhere except the output path given.

## Output

One JSON file at the output path given, UTF-8:

```json
{
 "extractor": "A or B",
 "stage": "...",
 "searches": [{"what": "pattern or question", "where": "sections|text", "found": "n files / none", "note": "..."}],
 "candidates": [
  {
   "id": "X-01",
   "kind": "DEFINITION | POWER | DUTY | RIGHT | CONDITION | EXCEPTION | PROCEDURE_STEP | EVIDENCE_REQUIREMENT | CONSEQUENCE | RELATIONSHIP",
   "topic": "neutral label of at most 8 words that names the subject without stating the proposition",
   "statement": "one or two sentences, your own words",
   "actor": "who acts or is bound, or null",
   "modality": "MUST | MUST_NOT | MAY | SHOULD | DEFINES | EXEMPTS | INTERPRETS | CONSEQUENCE",
   "modality_basis": "STATUTE | RULE | JUDGMENT | ADMINISTRATIVE_ORDER_UNDER_RULE | ADMINISTRATIVE_DIRECTION | MANUAL_COMMENTARY | MANUAL_ADVICE | CUSTOM_OR_UNAUTHENTICATED_REGULATION",
   "time_limit": "or null",
   "form": "or null",
   "manual": ["mml:p1:chIII:para13", "mml:ar:r22:n3"],
   "authority": [{"src": "AR", "unit": "r.22(1)", "quote": "exact words"}, {"src": "AA", "unit": "s.80", "quote": "exact words"}],
   "judicial": [{"doc_id": "...", "line": 123, "quote": "exact words", "effect": "HOLDS | APPLIES | RESTATES | QUALIFIES"}],
   "verdict": "one value from the list below",
   "searched": "for a negative: what was searched and found empty, else null",
   "open_question": "the question a competent legal adviser should be asked, or null",
   "note": "anything a reviewer needs, or null"
  }
 ],
 "not_extracted": ["topics present in the bundle that you chose not to extract, and why"]
}
```

Manual anchors: a Part I paragraph is `mml:p1:<chapter>:para<N>` exactly as headed in section A; a note is `mml:ar:r<N>:n<k>` or `mml:aa:s<N>:n<k>` where k is the note's printed number in section B; reproduced rule or section text in the manual is `mml:ar:r<N>:text`.

## Modality and basis: hard rules (the checker enforces them)

- `MUST` and `MUST_NOT` are allowed **only** with basis `STATUTE` or `RULE` and at least one exact quote from that instrument that itself carries the obligation ("shall", "shall not"). Where the rule says "may", the modality is `MAY`.
- Basis `JUDGMENT` needs at least one judgment quote and takes modality `CONSEQUENCE` or `INTERPRETS`.
- `MANUAL_COMMENTARY` takes `INTERPRETS`. `MANUAL_ADVICE` and `CUSTOM_OR_UNAUTHENTICATED_REGULATION` take `SHOULD` or `MAY`. None of the three can be `MUST`.
- Anything the manual rests on the Regulations for the Army or on usage is `CUSTOM_OR_UNAUTHENTICATED_REGULATION` with verdict `REGULATION_NOT_HELD` (no edition is held).

## Verdicts

`CONFIRMED_BY_STATUTE`, `CONFIRMED_BY_RULE_TEXT_VERSION_UNRESOLVED`, `FOLLOWS_FROM_STATUTE_TEXT`, `FOLLOWS_FROM_RULE_TEXT`, `CONFIRMED_BY_JUDGMENT`, `CONFIRMED_BY_RULE_TEXT_AND_JUDGMENT_VERSION_UNRESOLVED`, `JUDICIAL_QUALIFICATION_NOT_IN_MANUAL`, `LAW_LATER_THAN_MANUAL` (held law text says something the manual's text predates or omits), `MANUAL_INTERPRETATION_STATUTE_SILENT`, `MANUAL_INTERPRETATION_CONSISTENT_WITH_STATUTE`, `MANUAL_ONLY_NO_HELD_AUTHORITY_FOUND`, `MANUAL_ONLY_CONSISTENT_WITH_PERMISSIVE_STATUTE`, `MANUAL_WIDER_THAN_CITED_AUTHORITY`, `MANUAL_DIFFERS_FROM_STATUTE`, `MANUAL_DIFFERS_FROM_RULE`, `STATUTE_RULE_DIFFERENCE`, `SOURCES_DIFFER_ON_INSTRUMENT`, `PARTLY_CONFIRMED_COMPLETENESS_NOT_CHECKED`, `REGULATION_NOT_HELD`.

Every rule-based confirmation is "version unresolved": the amendment state of the held Rules text is not established. Where the manual's reproduced rule differs from the held rule text, say so (`MANUAL_DIFFERS_FROM_RULE`) and describe the difference without quoting the manual.

## What good work looks like

- One candidate, one checkable statement. Split compound statements.
- Cover the whole stage: who, what, when, in what form, with what rights for the accused, what follows from a breach, exceptions and provisos, and how this stage connects to the next.
- Be exact about scope words: "shall" against "may", "every" against "a", who the duty falls on, when it arises.
- Prefer an honest `MANUAL_ONLY` or an open question to a confident statement you cannot support.
- Do not resolve a legal doubt. Record it as an `open_question`.

Finish by replying with: the output path, the number of candidates, counts by verdict, and up to five points you think a legal adviser most needs to see. Do not include manual wording in your reply.
