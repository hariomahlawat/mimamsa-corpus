# Unreadable text that displaces readable English: whole library (24 December 2026)
Asked for by the owner (direction 5). Script: `tools_pkg/lang_scan.py`, `lang_an.py`. Machine classification with a sample read by the reviewer; not a person's check.

**Method.** All 72,896 pages of the present library's 5,168 documents. A page is readable English when at least 62% of its words are common in the library, Hindi when 30% or more of its characters are Devanagari, unreadable below 42%.

| Pages | Number |
| --- | --- |
| Readable English | 71,164 |
| Hindi in proper characters | 713 |
| Classed unreadable | 638 |
| Doubtful | 127 |
| Nearly empty | 254 |

**Of the 638, 477 are pages of Delhi High Court judgments; all those sampled are lists of case numbers and counsel**, not bad text. 70 are treasury lists in the Navy Pension Regulations. The real cases are the Hindi halves of two-language gazettes.

## Where readable English is displaced
| Document | What happens | Readable English lost to lookup by number |
| --- | --- | --- |
| **AFT (Procedure) Rules 2008** | pages 1 to 22 unreadable Hindi, English from 23; the library divided the Hindi half | about 30 rules: 16 numbers open unreadable text, others are not found; only 43 and 45 are right |
| AFT (Procedure) Amendment Rules 2011 | page 1 unreadable, English on 2 | rule 1 opens unreadable text; rule 3 not found |
| AFT (Procedure for Investigation) Rules 2008 | pages 1 to 3 and 6 unreadable | rule 3 (definitions, page 4) not found; rule 2 begins on a mixed page |
| AFT Group B Recruitment Rules | Hindi pages 2 to 10, English begins low on 10 | none lost; rules 1 and 2 sit on a mixed page |

Group A, Group C, Accounts, Salary, Financial Powers, UPSC and Inter-Services rules also hold two languages, but their English is divided correctly. No answer to the 80 used questions shows an unreadable page.

## Found on the way: an instrument filed as a judgment
**Pension Regulations for the Army, Part I (2008) is in the library** (`ca01-cda-army-pension-part-i`, 145 pages, readable), typed "judgment" and untitled. It is not divided into regulations, and the application says it is not held. My earlier statement that it was not held is wrong. Among all judgments and orders it is the only misfiled instrument found; the 59 others without court words at the start are letters correctly typed as orders, or judgments whose first lines are garbled.

## To do
1. Correct the four instruments from the English half; keep the Hindi pages and their original images; do not divide the unreadable half.
2. Correct the record of Part I and divide it.
3. Repeat this script on every library build: a provision's page must not be classed unreadable.

**Limits.** A page that mixes both languages can pass as English. Bad digits in good words are not detected. Counts of lost rules rest on headings found by pattern.

**Correction, 25 December.** Page 7 of the Investigation Rules file does not belong to those Rules: the engineer found that it is the English end of S.R.O. 65 (appointment of the Vice-Chairperson and Members), whose Hindi title stands at the foot of page 5. This diagnostic had taken it as part of the Investigation Rules.
