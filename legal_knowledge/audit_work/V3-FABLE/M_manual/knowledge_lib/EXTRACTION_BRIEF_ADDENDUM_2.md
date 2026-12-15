# Addendum 2 to the extraction brief (7 December 2026)

Read `EXTRACTION_BRIEF.md` first. Everything there stands. This addendum adds to it.

## 1. The bundle is wider than before

Bundles now also carry:

- **Amendment footnotes** under each Army Act section in section E. They are India Code's printed footnotes. They are not law text and are **not quotable**, but they tell you a section was substituted, inserted or omitted and by which Act. Where the manual's account predates the change, that is `LAW_LATER_THAN_MANUAL`.
- **Section F: other held Acts.** Quote them with their own source code as `src`: `AFTA` (Armed Forces Tribunal Act 2007), `CRPC` (Code of Criminal Procedure 1973, repealed from 1 July 2024), `BNSS`, `IEA` (Indian Evidence Act 1872, repealed from 1 July 2024), `BSA`, `IPC` (repealed from 1 July 2024), `BNS`. Unit form is the same: `s.475`, `s.14(1)`. Every section of these Acts is held at `E:/Mimamsa-Data/v3-fable/corpus/data/sections/<doc_id>/s<N>.json` with doc ids `act-armed-forces-tribunal-2007`, `act-crpc-1973`, `act-bnss-2023`, `act-evidence-1872`, `act-bsa-2023`, `act-ipc-1860`, `act-bns-2023`. You may read and quote sections that are not printed in the bundle. Where you rely on a repealed code, say so in `note`, and where the successor code has a corresponding provision, add a separate candidate or a quote for it. Do not assume the successor says the same thing: read it.
- **Section G: judgment leads.** A program listed held judgments that name each provision. A lead is not a finding. Open the ones that matter, and search further yourself.

## 2. Do not stop at the provisions the manual discusses

For every provision in the bundle, go through it clause by clause and make sure the candidates cover:

- every **definition** the stage depends on (section 3 of the Army Act is in several bundles; you may read any other held Army Act section);
- every **proviso, exception and "unless"**;
- every **condition** on a power: who may exercise it, over whom, in what circumstances, with whose sanction or approval;
- every **time limit**;
- every **right or safeguard** of the person affected;
- every **consequence** of doing or failing to do the thing, and every **remedy**;
- every **form or document** the law names;
- every **prescribing rule** (rules 188 to 205 name the "prescribed officer" or "prescribed manner" for sections of the Act);
- every **related provision** the text itself points to. If it is outside the bundle, read it in the held text and quote it. If it is not held, say so.

A provision of the bundle for which you make no candidate must be listed in `not_extracted` with the reason.

## 3. Record what is missing

Add a top-level list `missing_sources`: every instrument the stage needs that is not held (a regulation, an order, a notification, a rule not located in the held text, a judgment named in a held judgment but not held). For each: `{"instrument": "...", "needed_for": "...", "evidence_of_need": "where the held text or manual points to it"}`. Never fill such a gap from memory.

Add a top-level list `unresolved_questions`: legal questions the sources leave open, each one sentence.

## 4. Links (new field on every candidate, may be empty)

`links` is a list of typed pointers from this candidate to **provisions** (not to other candidates). They let a program build a graph of what depends on what.

```json
"links": [{"type": "PRECONDITION_OF", "target": "AR:r.24"}, {"type": "REMEDY_AGAINST", "target": "AA:s.80"}]
```

Types (use only these):

| Type | Meaning: this candidate states ... |
| --- | --- |
| `PRECONDITION_OF` | something that must exist or be done before the target provision can be used |
| `EXCEPTION_TO` | an exception or proviso cutting down the target |
| `REQUIRES_APPROVAL_UNDER` | that sanction, approval or reference to a superior under the target is needed |
| `TIME_LIMIT_FOR` | a time limit governing action under the target |
| `SAFEGUARD_IN` | a right or safeguard of the person affected when the target is used |
| `CONSEQUENCE_OF_BREACH_OF` | what follows if the target is not complied with |
| `REMEDY_AGAINST` | a remedy against action taken under the target |
| `NEXT_STEP_AFTER` | the step that follows action under the target |
| `USES_FORM_FOR` | a form or document required for action under the target |
| `DEFINES_TERM_USED_IN` | a definition the target depends on |
| `PRESCRIBES_FOR` | that a rule names the officer, authority or manner "prescribed" for the target |
| `LIMITS_POWER_UNDER` | a ceiling or restriction on a power the target gives |

Target form: source code, colon, unit: `AA:s.80`, `AR:r.22(1)`, `AFTA:s.15`. Give a link only where the candidate's own quoted evidence supports it. A link is a research pointer, not a legal relation.

## 5. Practical

- Work only in the output folder you are given. Do not run any script you did not write yourself in this task. Do not read any file in the private store other than the bundle you are given.
- Use id prefix `A-` or `B-` as told.
- Keep the same output format; add `links`, `missing_sources`, `unresolved_questions`.
- At the end, also report how long the work took you in your own estimate (minutes) and how many held judgment files you opened.
