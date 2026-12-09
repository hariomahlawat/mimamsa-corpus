| Row | Query | Form | Expected (from inventory) | Source | xUnit | Corpus split |
|---|---|---|---|---|---|---|
| AA-01 | `s.69` | bare abbreviation, no instrument | ambiguous/instrument_not_named (7 candidates) | directive | pass | pass |
| AA-02 | `sec 69` | bare 'sec', no instrument | ambiguous/instrument_not_named (7 candidates) | directive | pass | pass |
| AA-03 | `section 69 of the Army Act` | section N of the <Act> | resolved AA1950#s69 | directive | pass | pass |
| AA-04 | `Army Act s 69` | <Act> s N | resolved AA1950#s69 | directive | pass | pass |
| AA-05 | `AA 69` | abbreviation + number | resolved AA1950#s69 | directive | pass | pass |
| AA-06 | `Army Act, 1950, section 69` | year with commas | resolved AA1950#s69 | directive | pass | pass |
| AA-07 | `Army Act 1950 section 69` | year without comma | resolved AA1950#s69 | directive | pass | pass |
| AA-08 | `ARMY ACT 1950 SECTION 69` | capitals (not a neutral citation) | resolved AA1950#s69 | directive | pass | pass |
| AA-09 | `AA s.69` | abbreviation + s.N | resolved AA1950#s69 | directive | pass | pass |
| AA-10 | `A.A. 69` | dotted abbreviation + number | resolved AA1950#s69 | directive | pass | pass |
| AA-11 | `u/s 69 AA` | u/s N <abbr> | resolved AA1950#s69 | directive | pass | pass |
| AA-12 | `section 69 read with section 70 of the Army Act` | read with (instrument printed once) | resolved AA1950#s69; resolved AA1950#s70 | directive | pass | pass |
| AA-13 | `ss. 75-76 Army Act` | range ss. N-M (omitted provisions) | resolved AA1950#s75; resolved AA1950#s76 | directive | pass | pass |
| AA-14 | `sections 75 to 76 of the Army Act` | range 'sections N to M' | resolved AA1950#s75; resolved AA1950#s76 | directive | pass | pass |
| AA-15 | `section 127 of the Army Act` | omitted provision | resolved AA1950#s127 | directive | pass | pass |
| AA-16 | `section 3(xviii) of the Army Act` | Roman sub-clause | resolved AA1950#s3 sub (xviii) | directive | pass | pass |
| AA-17 | `clause (a) of section 69 of the Army Act` | clause before the section | resolved AA1950#s69 sub (a) | directive | pass | pass |
| AA-18 | `Army Act 1957 section 69` | wrong year (fails closed) | unresolved/instrument_not_held | directive | pass | pass |
| AA-19 | `Army Act s.69 civil offence` | reference + topic words | resolved AA1950#s69 | directive | pass | pass |
| AA-20 | `punishment under section 69 of the Army Act` | topic words + reference | resolved AA1950#s69 | directive | pass | pass |
| AA-21 | `AA 75-76` | abbreviation + range | resolved AA1950#s75; resolved AA1950#s76 | directive | pass | pass |
| AA-22 | `section 5 of the Army Act` | omitted provision (low number) | resolved AA1950#s5 | directive | pass | pass |
| AA-23 | `Army Act 1950 rule 22` | wrong kind: rule of an Act | unresolved/kind_mismatch | **codex-differential-2026-12-09** | pass | pass |
| AA-24 | `rule 69 of the Army Act` | wrong kind: rule N of the Act | unresolved/kind_mismatch | coordinator wrong-kind | pass | pass |
| AR-01 | `Army Rules 1954 rule 22` | <Rules> <year> rule N (year read as title) | resolved AR1954#r22 | **codex-differential-2026-12-09** | pass | pass |
| AR-02 | `rule 22 of the Army Rules` | rule N of the <Rules> | resolved AR1954#r22 | directive | pass | pass |
| AR-03 | `AR 22` | abbreviation + number | resolved AR1954#r22 | directive | pass | pass |
| AR-04 | `r. 22(2)` | r. N(sub), no instrument | ambiguous/instrument_not_named (3 candidates) sub (2) | directive | pass | pass |
| AR-05 | `rule 22 sub-rule (2) of the Army Rules` | rule N sub-rule (k) | resolved AR1954#r22 sub (2) | directive | pass | pass |
| AR-06 | `sub-rule (2) of rule 22 of the Army Rules, 1954` | sub-rule (k) of rule N | resolved AR1954#r22 sub (2) | directive | pass | pass |
| AR-07 | `proviso to rule 22 of the Army Rules` | proviso to rule N | resolved AR1954#r22 proviso | directive | pass | pass |
| AR-08 | `Army Rules, 1954, r. 22` | year with commas, r. N | resolved AR1954#r22 | directive | pass | pass |
| AR-09 | `Army Rules 1954 r.22` | <Rules> <year> r.N | resolved AR1954#r22 | **codex-differential-2026-12-09** | pass | pass |
| AR-10 | `Army Rules 1954 r 22` | <Rules> <year> r N | resolved AR1954#r22 | **codex-differential-2026-12-09** | pass | pass |
| AR-11 | `rule 22 Army Rules 1954` | rule N <Rules> <year> | resolved AR1954#r22 | **codex-differential-2026-12-09** | pass | pass |
| AR-12 | `Army Rule 22` | singular 'Army Rule N' (narrowed by kind) | resolved AR1954#r22 | **codex-differential-2026-12-09** | pass | pass |
| AR-13 | `Army Rules r22` | r22 without space | resolved AR1954#r22 | **codex-differential-2026-12-09** | pass | pass |
| AR-14 | `rule 25 of the Army Rules` | omitted rule | resolved AR1954#r25 | directive | pass | pass |
| AR-15 | `rules 22 to 24 of the Army Rules` | range rules N to M | resolved AR1954#r22; resolved AR1954#r23; resolved AR1954#r24 | directive | pass | pass |
| AR-16 | `rule 22` | rule N, no instrument (same number in several Rules) | ambiguous/instrument_not_named (3 candidates) | directive | pass | pass |
| AR-17 | `Army Rules 1954 section 22` | wrong kind: section of Rules | unresolved/kind_mismatch | coordinator wrong-kind | pass | pass |
| AR-18 | `Army Rules 1960 rule 22` | wrong year (fails closed) | unresolved/instrument_not_held | directive | pass | pass |
| AR-19 | `rule 22 and rule 23 of the Army Rules` | two rules, instrument printed once | resolved AR1954#r22; resolved AR1954#r23 | directive | pass | pass |
| AR-20 | `Army Rules rule 22 read with Army Act section 69` | two instruments read together | resolved AR1954#r22; resolved AA1950#s69 | directive | pass | pass |
| AR-21 | `first proviso to sub-rule (2) of rule 22 of the Army Rules` | ordinal proviso + sub-rule | resolved AR1954#r22 sub (2) first proviso | directive | pass | pass |
| AR-22 | `Army Rules 1954 AR 22` | title + abbreviation + number (not a neutral citation) | resolved AR1954#r22 | directive | pass | pass |
| AF-01 | `section 71 of the Air Force Act` | section N of the <Act> | resolved act-air-force-1950#s71 | directive | pass | pass |
| AF-02 | `AFA 71` | abbreviation + number | resolved act-air-force-1950#s71 | directive | pass | pass |
| AF-03 | `Air Force Act, 1950 s.71` | year with comma, s.N | resolved act-air-force-1950#s71 | directive | pass | pass |
| AF-04 | `Air Force Rules rule 22` | instrument not held | unresolved/instrument_not_held | directive | pass | pass |
| AF-05 | `Air Force Act rule 22` | wrong kind: rule of an Act | unresolved/kind_mismatch | coordinator wrong-kind | pass | pass |
| AF-06 | `section 69 of the Air Force Act` | same number in several Acts (scoped) | resolved act-air-force-1950#s69 | directive | pass | pass |
| NA-01 | `Navy Act 1957 section 48` | <Act> <year> section N | resolved act-navy-1957#s48 | directive | pass | pass |
| NA-02 | `NA 48` | abbreviation + number | resolved act-navy-1957#s48 | directive | pass | pass |
| NA-03 | `section 48 of the Navy Act, 1957` | section N of the <Act>, <year> | resolved act-navy-1957#s48 | directive | pass | pass |
| NA-04 | `Navy Act regulation 3` | wrong kind: regulation of an Act | unresolved/kind_mismatch | coordinator wrong-kind | pass | pass |
| NA-05 | `section 186 of the Navy Act` | omitted provision | resolved act-navy-1957#s186 | directive | pass | pass |
| NA-06 | `Navy Rules rule 5` | instrument not held | unresolved/instrument_not_held | directive | pass | pass |
| AFT-01 | `AFT Act s 14` | short name + s N | resolved act-armed-forces-tribunal-2007#s14 | directive | pass | pass |
| AFT-02 | `section 14 of the Armed Forces Tribunal Act, 2007` | full title + year | resolved act-armed-forces-tribunal-2007#s14 | directive | pass | pass |
| AFT-03 | `AFT Act 2007 section 30` | short name + year | resolved act-armed-forces-tribunal-2007#s30 | directive | pass | pass |
| AFT-04 | `AFT Act rule 5` | wrong kind: rule of an Act | unresolved/kind_mismatch | coordinator wrong-kind | pass | pass |
| AFT-05 | `section 14(1) of the AFT Act` | sub-section | resolved act-armed-forces-tribunal-2007#s14 sub (1) | directive | pass | pass |
| BNS-01 | `BNS 103` | abbreviation + number | resolved act-bns-2023#s103 | directive | pass | pass |
| BNS-02 | `section 103 BNS` | section N <abbr> | resolved act-bns-2023#s103 | directive | pass | pass |
| BNS-03 | `Bharatiya Nyaya Sanhita, 2023 section 103` | full title + year | resolved act-bns-2023#s103 | directive | pass | pass |
| BNS-04 | `BNS s.302` | abbreviation + s.N | resolved act-bns-2023#s302 | directive | pass | pass |
| IPC-01 | `IPC 302` | abbreviation + number | resolved act-ipc-1860#s302 | directive | pass | pass |
| IPC-02 | `302 IPC` | number + abbreviation | resolved act-ipc-1860#s302 | directive | pass | pass |
| IPC-03 | `I.P.C. 302` | dotted abbreviation | resolved act-ipc-1860#s302 | directive | pass | pass |
| IPC-04 | `section 302 of the Indian Penal Code` | full title (title prints no year) | resolved act-ipc-1860#s302 | directive | pass | pass |
| IPC-05 | `IPC 1860 s 302` | year from the instrument number | resolved act-ipc-1860#s302 | directive | pass | pass |
| IPC-06 | `BNS equivalent of IPC 302` | equivalence question: IPC only, nothing mapped | resolved act-ipc-1860#s302 | directive | pass | pass |
| IPC-07 | `section 302 IPC and section 103 BNS` | two instruments in one query | resolved act-ipc-1860#s302; resolved act-bns-2023#s103 | directive | pass | pass |
| IPC-08 | `section 34 IPC` | section N <abbr> | resolved act-ipc-1860#s34 | directive | pass | pass |
| CRPC-01 | `CrPC 125` | abbreviation + number | resolved act-crpc-1973#s125 | directive | pass | pass |
| CRPC-02 | `Cr.P.C. 125` | dotted abbreviation | resolved act-crpc-1973#s125 | directive | pass | pass |
| CRPC-03 | `section 125 of the Code of Criminal Procedure` | full title | resolved act-crpc-1973#s125 | directive | pass | pass |
| CRPC-04 | `CrPC 482` | not in the (incomplete) split | unresolved/provision_not_found | directive | pass | pass |
| BNSS-01 | `BNSS 144` | abbreviation + number | resolved act-bnss-2023#s144 | directive | pass | pass |
| BSA-01 | `BSA 63` | abbreviation + number | resolved act-bsa-2023#s63 | directive | pass | pass |
| IEA-01 | `section 65B of the Indian Evidence Act` | not in the (incomplete) split | unresolved/provision_not_found | directive | pass | pass |
| IEA-02 | `IEA 3` | abbreviation; not in the split | unresolved/provision_not_found | directive | pass | pass |
| IEA-03 | `Evidence Act 1872 section 1` | title + year | resolved act-evidence-1872#s1 | directive | pass | pass |
| NH-01 | `section 3 of the Official Secrets Act` | capitalised title of an instrument not held | unresolved/instrument_not_held | directive | pass | pass |
| NH-02 | `Air Force Rules 1969 rule 14` | Rules title + year not held | unresolved/instrument_not_held | directive | pass | pass |
| REG-01 | `Regulations for the Army para 381` | instrument not held | unresolved/instrument_not_held | directive | pass | pass |
| REG-02 | `Regulations for the Army 1987 para 381` | instrument + year not held | unresolved/instrument_not_held | directive | pass | pass |
| REG-03 | `regulation 3 of the Navy (Pension) Regulations, 1964` | regulation N of the <Regulations> | resolved regs-the-navy-pension-regulations-1964#reg3 | directive | pass | pass |
| AMB-01 | `section 22 of the Act` | generic instrument word | ambiguous/instrument_ambiguous (6 candidates) | directive | pass | pass |
| AMB-02 | `rule 5 of the Rules` | generic instrument word | ambiguous/instrument_ambiguous (7 candidates) | directive | pass | pass |
| AMB-03 | `Tribunals Reforms Act section 3` | two editions, no year | ambiguous/several_editions (0 candidates) | directive | pass | pass |
| AMB-04 | `s.3` | very common number, no instrument | ambiguous/instrument_not_named (13 candidates) | directive | pass | pass |
| STR-01 | `rule 3 of the Army and Air Force (Disposal of Private Property) Rules, 1953` | held but not split (segmenter failure visible) | unresolved/structure_unavailable | directive | pass | pass |
