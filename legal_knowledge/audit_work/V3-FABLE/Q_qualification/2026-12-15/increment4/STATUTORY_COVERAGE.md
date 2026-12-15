# Statutory coverage: what is missing or inadequately held

Date: 2026-12-15. Preliminary. Based on the 5,501 metadata records at corpus pin `2a9eeef413b8`, searched by
title and identifier, and on the text-layer scan. **No acquisition was made or started.** Likely sources are
stated from general knowledge and must be confirmed when an acquisition is authorised.

"Missing" means no record of that instrument was found in the corpus. It does not mean the instrument was
searched for at its source.

## Priority 1: needed for the questions the product is built for

| # | Instrument | State in corpus | Why it matters | Action |
|---|---|---|---|---|
| 1 | AFT (Procedure) Rules 2008, (Practice) Rules 2009, Procedure amendment 2011, Removal of Difficulties Order 2008 | Held only as scans with an OCR layer | Every AFT limitation, condonation, execution and procedure question | Acquire a born-digital Gazette copy of each; failing that, an OCR route with page-image review |
| 2 | Army Rules 1954, Appendices I to V as in force | Not held. The 1954 print has them as first made, as a scan | Charge forms, summary-of-evidence and court-martial forms; Document Studio depends on them | Acquire a current official print with appendices |
| 3 | Regulations for the Army 1987 | Missing | Named in the project brief; the Army Rules notes cite it; administrative action, discharge, censure | Acquire |
| 4 | Entitlement Rules for Casualty Pensionary Awards 1982 | Missing | Basis of the Dharamvir Singh line on disability pension | Acquire |
| 5 | Pension Regulations for the Army 1961 (Parts I and II) | Missing | Governs most pre-2008 disability and service pension claims | Acquire |
| 6 | Guide to Medical Officers (Military Pensions) 2002 and 2008 | Missing | Attributability and aggravation; cited in most disability judgments | Acquire |
| 7 | Pension Regulations for the Army 2008, Part II | Missing (Part I is held) | Procedure for claims and appeals | Acquire |
| 8 | Supreme Court judgments | 244 of 370 held as report scans | The leading authorities cannot be quoted | Acquire the Court's own born-digital copy for each, keeping the scan |
| 9 | AFT judgments, Principal Bench and other regional benches | Only the Guwahati bench is held (682) | The brief ranks the Principal Bench first; most AFT law is made there | Acquire by bench and year as the brief describes |

## Priority 2: important, narrower

| # | Instrument | State | Action |
|---|---|---|---|
| 10 | Air Force Rules 1969 | Missing | Acquire |
| 11 | Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules | Missing | Acquire; needed with Army Act ss.125–126 |
| 12 | Constitution of India (at least Arts. 33, 136, 226, 227, 311) | Missing | Acquire the official text |
| 13 | Inter-Services Organisations (Command, Control and Discipline) Act 2023 and its rules | Missing | Acquire |
| 14 | Code of Criminal Procedure 1973 | Two copies: an OCR scan and a consolidated copy from a non-India-Code site whose end cannot be anchored | Acquire the India Code print |
| 15 | Army Rules amendment notifications 1961–1993 | 22 held as scans; the instrument register records at least one instrument not located | Usable as witnesses; quotation needs an OCR review route |
| 16 | Army (Amendment) Act 1992 | Three scanned copies | Same; one would do |
| 17 | Navy regulations Parts I–IV and Navy (Pension) Regulations 1964 | Held, native text, no completeness evidence | Candidate for provision-level qualification |
| 18 | Armed Forces (Special Powers) Act 1958; Territorial Army Act 1948 | Missing | Acquire if in scope |

## Priority 3: historical layer

Indian Army Act 1911 and the Manual of Military Law editions are missing. They are already in the build order
as phase 6.

## Improvements to records already held (no acquisition)

| Record | Defect | Fix |
|---|---|---|
| `ca01-cda-army-pension-part-i` | Typed `judgment`, untitled. It is the Pension Regulations for the Army, Part I (2008), and contains the Entitlement Rules 2008 as Appendix IV | Correct type, title and date; cut Appendix IV as its own addressable unit |
| 337 originals | `text_method: pdf_text` although the text is an OCR layer | Correct through the metadata route (correction 1) |
| 149 originals | Labelled `ocr` though the original has native text (135 are Punjab and Haryana) | Re-derive text from the native layer; they could then qualify |
| `rules-army-rules-1954` | Recorded as the whole rules; it has no appendices and mixes notes with rule text | Record scope as an extract; serve rule text and notes as separate fields (the rule-level records already separate them) |
| Statutory records generally | `status: unknown` on most notifications and several Acts | Fill from the instrument register where it exists; otherwise leave null |
| Hindi versions of four Acts | No evidence, low use | Leave |

## Suggested order if acquisition is authorised

Items 1, 4, 6 and 3 first: they are small, and each unblocks a whole class of question. Then item 8, which is
the largest single gain in quotable authority. Item 9 is the largest in volume and is already planned.
