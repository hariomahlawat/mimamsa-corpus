# Measure for irrelevant or potentially misleading provisions: design (PD-L1-01 item 6), 19 December 2026

**Status:** proposed method. Not yet applied, and nothing in it is a demonstrated result. Fable designs and owns the measure. Opus owns any applicability mechanism (item 5). The two must stay independent, so the mechanism must not use this measure's tables or annotations.

## What the current scoring misses

- The keyed and sibling-harm measures count only the expected provisions and six fixed sibling groups.
- Examples they did not count:
  - an officer-only rule shown for a sepoy question (Z59, AR r.15);
  - L3's s.74 (cashiering of officers) shown in sepoy cases;
  - a district court-martial powers section where the question concerns a summary court-martial.

## Two oracles, built from sources and questions, never from system output

1. **Provision applicability table (from the source text).** For each Army Act section and Army Rule, record:
   - **Personnel category** the provision's own words limit it to: officers, JCOs, warrant officers, NCOs, other ranks ("persons other than officers"), persons subject to the Act generally, civilians subject to the Act, or no limit.
   - **Forum or procedure** it belongs to: GCM, DCM, SGCM, SCM, court of inquiry, summary disposal, administrative action, or none.
   - **Evidence:** the heading or sub-section words relied on, at most eight words quoted.
   - **Authorship and check:** Fable drafts the table. A blind AI reader checks a seeded 25% sample against the printed text. That is AI reading; legal review is still needed before any use as advice.
2. **Question annotations (from the question text only).** For each development, Z, F and G item, record:
   - the category of the person whose conduct or rights are in question;
   - the forum or procedure in issue, if the question fixes one;
   - "unknown" where the question does not say.
   - Fable writes these before looking at any reply, and they are frozen by hash.

## Classification of each shown AA or AR item

| Class | Rule |
| --- | --- |
| KEYED | A keyed provision (as now). |
| MISLEADING-CATEGORY | The provision is limited to a category incompatible with the subject's known category. Example: officers-only for a sepoy. |
| MISLEADING-FORUM | The provision belongs to a forum or procedure different from the one the question fixes. Example: DCM powers for an SCM question. |
| UNKNOWN-APPLICABILITY | The subject's category or forum is unknown, so incompatibility cannot be decided. Counted separately, never as misleading. |
| OTHER-IRRELEVANT | None of the above, and not on the key, a page of the key, or a provision the key's issues cite. Reported, but a weak signal, because keys are not exhaustive. |

**Reported per site:** misleading items per 100 shown statutory items, overall and within the first six; and the list of items.

**Proposed use:** a candidate must not raise misleading items above the reference. This becomes a gate only once frozen, and never retroactively for PD-L1-01.

## Limits

- Category words are sometimes implicit, for example "commanding officer's powers over persons other than officers". The table records only what the text states and marks the rest unclear.
- Judgments and regulations are not covered in the first version.
- The same AI family writes the table, the annotations and the key. That is self-audit, not independent verification.
