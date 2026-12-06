"""Golden source register (Workstream A1): the authored list of essential Indian military-law sources.

This file IS the register source. Running it writes:
  GOLDEN_SOURCE_REGISTER.jsonl            rich register (priority, family, audience, identity basis, why essential)
  GOLDEN_SOURCE_REGISTER.citations.json   the same sources as a SOURCE_CITATION_SET (Stream A coverage interface, schema /1)
  GOLDEN_SOURCE_REGISTER.md               readable register

Rules followed
- A neutral citation or doc_id is given ONLY where it was read from the corpus metadata at the pinned dataset commit
  (identity_basis = CORPUS_METADATA). Nothing else carries an exact identifier.
- OFFICIAL_SOURCE_READ_BY_SUBAGENT: identity read on the official judgment by an independent verification subagent; not in the corpus.
- Sources not found in the corpus metadata are listed from the author's recall of the law
  (identity_basis = RECALLED_UNVERIFIED): case name, court and year only. Their reported citations and dates are
  leads for acquisition and MUST be confirmed against an official copy before use. They are not evidence.
- The register says which sources a research edition should hold. It is not a statement of what the law is,
  carries no answers, and is developer-visible (protected = false).

  python -I build_golden_register.py            (writes the three files beside this script)
"""
from __future__ import annotations

import json
from pathlib import Path

PIN = {"hf_dataset_commit": "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9", "coverage_interface_commit": "ae651e75"}
C, R, O = "CORPUS_METADATA", "RECALLED_UNVERIFIED", "OFFICIAL_SOURCE_READ_BY_SUBAGENT"

# ---------------------------------------------------------------------------------------------------------------
# Instruments. (bundle, tier, citation_type, raw, instrument, doc_id | None, audience, why)
# tier: P1 = a research edition is not credible without it; P2 = needed for routine practice; P3 = depth/historical.
# audience: CO = commanding officers, JAG = legal practitioners, ALL = both.
# ---------------------------------------------------------------------------------------------------------------
INSTRUMENTS = [
    # Army
    ("GS-ST-ARMY", "P1", "act", "Army Act 1950 (Act 46 of 1950)", "Army Act 1950", "act-army-1950", "ALL", "Parent disciplinary statute"),
    ("GS-ST-ARMY", "P1", "rules", "Army Rules 1954", "Army Rules 1954", "rules-army-rules-1954", "ALL", "Procedure for investigation, charges, courts-martial, administrative termination"),
    ("GS-ST-ARMY", "P1", "regulations", "Regulations for the Army (Defence Service Regulations), revised edition 1987", "Regulations for the Army 1987", None, "ALL", "Non-statutory regulations relied on daily by commanders; courts treat as binding administrative instructions where not inconsistent with Act/Rules"),
    ("GS-ST-ARMY", "P1", "act", "Army and Air Force (Disposal of Private Property) Act 1950", "Army and Air Force (Disposal of Private Property) Act 1950", "act-army-af-disposal-private-property-1950", "CO", "Deceased/deserter estates; committee of adjustment"),
    ("GS-ST-ARMY", "P2", "rules", "Army and Air Force (Disposal of Private Property) Rules 1953", "Army and Air Force (Disposal of Private Property) Rules 1953", "rules-the-army-and-air-force-disposal-of-private-property-rules-1953", "CO", "Implements the 1950 Act"),
    ("GS-ST-ARMY", "P1", "rules", "Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules 1978", "Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules 1978", None, "ALL", "Operates ss.125-126 Army Act with s.475 CrPC / successor BNSS provision; governs every civil-offence case"),
    ("GS-ST-ARMY", "P2", "act", "Army (Amendment) Act 1992 (Act 37 of 1992)", "Army (Amendment) Act 1992", None, "JAG", "Amending Act: omitted field punishment (ss.75-76) and s.127, inserted s.169A etc.; needed to prove version boundaries"),
    ("GS-ST-ARMY", "P2", "act", "Territorial Army Act 1948", "Territorial Army Act 1948", None, "ALL", "Applies Army Act to TA personnel when embodied"),
    ("GS-ST-ARMY", "P3", "rules", "Territorial Army Rules 1948", "Territorial Army Rules 1948", None, "JAG", "TA discipline and discharge"),
    # Air Force
    ("GS-ST-AF", "P1", "act", "Air Force Act 1950 (Act 45 of 1950)", "Air Force Act 1950", "act-air-force-1950", "ALL", "Parent statute"),
    ("GS-ST-AF", "P1", "rules", "Air Force Rules 1969", "Air Force Rules 1969", None, "ALL", "Procedure under the Air Force Act"),
    ("GS-ST-AF", "P2", "regulations", "Regulations for the Air Force 1964", "Regulations for the Air Force 1964", None, "ALL", "Administrative regulations"),
    ("GS-ST-AF", "P3", "act", "Reserve and Auxiliary Air Forces Act 1952", "Reserve and Auxiliary Air Forces Act 1952", None, "JAG", "Reserve liability"),
    # Navy
    ("GS-ST-NAVY", "P1", "act", "Navy Act 1957 (Act 62 of 1957)", "Navy Act 1957", "act-navy-1957", "ALL", "Parent statute"),
    ("GS-ST-NAVY", "P1", "regulations", "Navy (Discipline and Miscellaneous Provisions) Regulations 1965", "Navy (Discipline and Miscellaneous Provisions) Regulations 1965", None, "ALL", "Statutory regulations for naval discipline and courts-martial"),
    ("GS-ST-NAVY", "P2", "regulations", "Regulations for the Navy Part I", "Regulations for the Navy Part I", "regs-regulations-for-the-navy-part-i", "ALL", "Held"),
    ("GS-ST-NAVY", "P2", "regulations", "Regulations for the Navy Part II (Statutory)", "Regulations for the Navy Part II", "regs-regulations-for-the-navy-part-ii", "ALL", "Held"),
    ("GS-ST-NAVY", "P2", "regulations", "Regulations for the Navy Part III", "Regulations for the Navy Part III", "regs-regulations-for-the-navy-part-iii", "ALL", "Held"),
    ("GS-ST-NAVY", "P3", "regulations", "Regulations for the Navy Part IV", "Regulations for the Navy Part IV", "regs-regulations-for-the-navy-part-iv", "ALL", "Held"),
    # Joint / inter-services
    ("GS-ST-JOINT", "P1", "act", "Inter-Services Organisations (Command, Control and Discipline) Act 2023", "Inter-Services Organisations (Command, Control and Discipline) Act 2023", None, "ALL", "Empowers commanders of inter-services organisations over personnel of all three services; changes who may exercise disciplinary power"),
    ("GS-ST-JOINT", "P1", "rules", "Inter-Services Organisations (Command, Control and Discipline) Rules 2025", "Inter-Services Organisations (Command, Control and Discipline) Rules 2025", None, "ALL", "Rules under the 2023 Act (existence and date recalled; confirm in Gazette)"),
    # AFT
    ("GS-ST-AFT", "P1", "act", "Armed Forces Tribunal Act 2007 (Act 55 of 2007)", "Armed Forces Tribunal Act 2007", "act-armed-forces-tribunal-2007", "ALL", "Forum, jurisdiction, appeals (ss.14, 15, 30, 31)"),
    ("GS-ST-AFT", "P1", "rules", "Armed Forces Tribunal (Procedure) Rules 2008", "Armed Forces Tribunal (Procedure) Rules 2008", "rules-aft-procedure-rules-2008", "JAG", "Limitation, filing, procedure"),
    ("GS-ST-AFT", "P2", "rules", "Armed Forces Tribunal (Practice) Rules 2009", "Armed Forces Tribunal (Practice) Rules 2009", "rules-aft-practice-rules-2009", "JAG", "Practice"),
    ("GS-ST-AFT", "P2", "act", "Tribunals Reforms Act 2021", "Tribunals Reforms Act 2021", "act-the-tribunals-reforms-act-2021", "JAG", "Member appointment and tenure; context for tribunal-independence litigation"),
    ("GS-ST-AFT", "P3", "act", "Finance Act 2017 (Part XIV, tribunals)", "Finance Act 2017", "act-the-finance-act-2017", "JAG", "Context for Rojer Mathew"),
    ("GS-ST-AFT", "P2", "notification", "AFT appointed-day notification (commencement of the 2007 Act)", "AFT appointed day notification", "notif-appointed-day-aft-notification", "JAG", "Fixes the date from which s.14/15/34 operate; transfers of pending cases"),
    ("GS-ST-AFT", "P2", "order", "Armed Forces Tribunal Act (Removal of Difficulties) Order 2008", "Armed Forces Tribunal Act (Removal of Difficulties) Order 2008", "xorder-armed-forces-tribunal-act-removal-of-difficulties-order-2008", "JAG", "Held"),
    # Criminal law, new and old (transition 1 July 2024)
    ("GS-ST-CRIM-NEW", "P1", "act", "Bharatiya Nyaya Sanhita 2023", "Bharatiya Nyaya Sanhita 2023", "act-bns-2023", "ALL", "Civil offences under s.69 Army Act for conduct on/after 1 July 2024"),
    ("GS-ST-CRIM-NEW", "P1", "act", "Bharatiya Nagarik Suraksha Sanhita 2023", "Bharatiya Nagarik Suraksha Sanhita 2023", "act-bnss-2023", "ALL", "Successor to CrPC s.475 (court-martial adjustment) and procedure"),
    ("GS-ST-CRIM-NEW", "P1", "act", "Bharatiya Sakshya Adhiniyam 2023", "Bharatiya Sakshya Adhiniyam 2023", "act-bsa-2023", "ALL", "Evidence law applied by courts-martial (Army Act s.133) from 1 July 2024"),
    ("GS-ST-CRIM-NEW", "P1", "notification", "Commencement notifications for BNS, BNSS and BSA (in force 1 July 2024)", "BNS BNSS BSA commencement notifications 2024", None, "JAG", "Proves the transition date and any excepted provisions"),
    ("GS-ST-CRIM-NEW", "P2", "other", "BPR&D comparison tables BNS-IPC, BNSS-CrPC, BSA-IEA", "BPRD comparison BNS IPC", "ref-bprd-comparison-bns-ipc", "ALL", "Official correspondence tables (aid, not law)"),
    ("GS-ST-CRIM-OLD", "P1", "act", "Indian Penal Code 1860 (as it stood to 30 June 2024)", "Indian Penal Code 1860", "act-ipc-1860", "ALL", "Conduct before 1 July 2024"),
    ("GS-ST-CRIM-OLD", "P1", "act", "Code of Criminal Procedure 1973 (as it stood to 30 June 2024)", "Code of Criminal Procedure 1973", "act-crpc-1973", "ALL", "s.475 and procedure for pending matters"),
    ("GS-ST-CRIM-OLD", "P1", "act", "Indian Evidence Act 1872 (as it stood to 30 June 2024)", "Indian Evidence Act 1872", "act-evidence-1872", "ALL", "Trials begun before 1 July 2024"),
    ("GS-ST-CRIM-OLD", "P1", "act", "General Clauses Act 1897", "General Clauses Act 1897", None, "JAG", "s.6 savings and s.8 construction of references: the legal basis for reading 'IPC' references in the Army Act after repeal"),
    # Constitution and cross-cutting statutes
    ("GS-ST-CONST", "P1", "other", "Constitution of India (Arts 21, 33, 34, 136(2), 226, 227(4), 309-311)", "Constitution of India", None, "ALL", "Art 33 restriction of rights; Art 136(2)/227(4) exclusions; Art 311 inapplicability"),
    ("GS-ST-ANC", "P1", "act", "Armed Forces (Special Powers) Act 1958", "Armed Forces (Special Powers) Act 1958", None, "CO", "Powers and sanction for prosecution in disturbed areas"),
    ("GS-ST-ANC", "P1", "act", "Armed Forces (Jammu and Kashmir) Special Powers Act 1990", "Armed Forces (Jammu and Kashmir) Special Powers Act 1990", None, "CO", "As above for J&K"),
    ("GS-ST-ANC", "P2", "act", "Official Secrets Act 1923", "Official Secrets Act 1923", None, "ALL", "Security offences triable with Army Act s.69"),
    ("GS-ST-ANC", "P2", "act", "Right to Information Act 2005", "Right to Information Act 2005", None, "CO", "Requests to units; s.8 exemptions and s.24"),
    ("GS-ST-ANC", "P2", "act", "Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act 2013", "Sexual Harassment of Women at Workplace Act 2013", None, "CO", "Complaints in units; interaction with service law"),
    ("GS-ST-ANC", "P2", "act", "Protection of Human Rights Act 1993", "Protection of Human Rights Act 1993", None, "JAG", "s.19 procedure for armed forces"),
    ("GS-ST-ANC", "P2", "act", "Prevention of Corruption Act 1988", "Prevention of Corruption Act 1988", None, "JAG", "Civil offence commonly tried with s.69; sanction"),
    ("GS-ST-ANC", "P2", "act", "Rights of Persons with Disabilities Act 2016 and exemption notification for armed forces", "Rights of Persons with Disabilities Act 2016", None, "JAG", "s.20 proviso exemption: retention/discharge of disabled personnel"),
    ("GS-ST-ANC", "P3", "act", "Cantonments Act 2006", "Cantonments Act 2006", None, "CO", "Station commanders"),
    ("GS-ST-ANC", "P3", "act", "Indian Soldiers (Litigation) Act 1925", "Indian Soldiers (Litigation) Act 1925", None, "CO", "Protection of serving soldiers in civil litigation"),
    ("GS-ST-ANC", "P3", "act", "Works of Defence Act 1903", "Works of Defence Act 1903", None, "CO", "Restrictions near defence works"),
    ("GS-ST-ANC", "P3", "act", "Manoeuvres, Field Firing and Artillery Practice Act 1938", "Manoeuvres Field Firing and Artillery Practice Act 1938", None, "CO", "Field firing ranges"),
    ("GS-ST-ANC", "P3", "act", "National Cadet Corps Act 1948", "National Cadet Corps Act 1948", None, "CO", "NCC"),
    # Pension and entitlement
    ("GS-RG-PENSION", "P1", "regulations", "Pension Regulations for the Army 1961 (Parts I and II)", "Pension Regulations for the Army 1961", None, "ALL", "Reg 173 disability pension, Reg 113/123 forfeiture, service pension; governs older retirees"),
    ("GS-RG-PENSION", "P1", "regulations", "Pension Regulations for the Army 2008 (Parts I and II)", "Pension Regulations for the Army 2008", None, "ALL", "Successor regulations; which edition applies turns on date of discharge"),
    ("GS-RG-PENSION", "P1", "rules", "Entitlement Rules for Casualty Pensionary Awards 1982", "Entitlement Rules for Casualty Pensionary Awards 1982", None, "ALL", "Presumption of sound health on entry and onus (the Dharamvir Singh line)"),
    ("GS-RG-PENSION", "P1", "rules", "Entitlement Rules for Casualty Pensionary Awards to Armed Forces Personnel 2008", "Entitlement Rules for Casualty Pensionary Awards 2008", None, "ALL", "Successor rules; changed presumption wording; application depends on date of discharge"),
    ("GS-RG-PENSION", "P1", "manual", "Guide to Medical Officers (Military Pensions) 2002 and 2008 amendment", "Guide to Medical Officers (Military Pensions) 2002", None, "ALL", "Medical boards; read with Entitlement Rules"),
    ("GS-RG-PENSION", "P2", "regulations", "Pension Regulations for the Air Force 1961", "Pension Regulations for the Air Force 1961", None, "ALL", "Air Force equivalent"),
    ("GS-RG-PENSION", "P2", "regulations", "Navy (Pension) Regulations 1964", "Navy (Pension) Regulations 1964", "regs-the-navy-pension-regulations-1964", "ALL", "Held"),
    ("GS-RG-PENSION", "P2", "notification", "MoD letter 31 Jan 2001 (broad-banding / rounding off of disability element)", "MoD letter 1(2)/97/D(Pen-C) 31 January 2001", None, "ALL", "Basis of the rounding-off line of cases"),
    ("GS-RG-PENSION", "P3", "act", "Pensions Act 1871", "Pensions Act 1871", None, "JAG", "Attachment immunity"),
    # Notifications that change the answer
    ("GS-NT", "P1", "notification", "Notifications under Army Act s.9 declaring persons to be on active service (incl. SRO 17E of 1977, J&K)", "Army Act section 9 active service notifications", None, "ALL", "Many offences and punishments depend on 'active service'"),
    ("GS-NT", "P2", "notification", "AFSPA disturbed-area notifications (current and historical)", "AFSPA disturbed area notifications", None, "CO", "Whether AFSPA applies on a date at a place"),
    ("GS-NT", "P2", "notification", "Commencement notification of the Inter-Services Organisations Act 2023", "Inter-Services Organisations Act commencement notification", None, "JAG", "Date from which ISO commanders hold disciplinary powers"),
    ("GS-NT", "P2", "notification", "Commencement notification of the Army (Amendment) Act 1992", "Army (Amendment) Act 1992 commencement notification", None, "JAG", "Version boundary for ss.75-76, 127, 169A"),
    ("GS-NT", "P2", "notification", "Army Rules amendment notifications (SROs), 1954 to date", "Army Rules amendment notifications", None, "JAG", "Rule versions, e.g. AR 22-24 substitution (1993), AR 180, AR 184"),
    ("GS-NT", "P2", "notification", "AFT bench jurisdiction notifications", "AFT jurisdiction notifications", "notif-jurisdiction-of-jabalpur", "JAG", "Territorial jurisdiction of benches (several held)"),
    # Manuals and historical layer
    ("GS-MAN", "P1", "manual", "Manual of Military Law (India), current edition, Vols I-III", "Manual of Military Law", None, "ALL", "Official notes to sections and rules; persuasive, edition must be identified"),
    ("GS-MAN", "P2", "manual", "Manual of Air Force Law", "Manual of Air Force Law", None, "ALL", "Air Force equivalent"),
    ("GS-MAN", "P2", "manual", "Manual of Naval Law", "Manual of Naval Law", None, "ALL", "Navy equivalent"),
    ("GS-ST-HIST", "P3", "act", "Indian Army Act 1911", "Indian Army Act 1911", None, "JAG", "Predecessor; pre-1950 cases and derivation of sections"),
    ("GS-ST-HIST", "P3", "act", "Indian Air Force Act 1932", "Indian Air Force Act 1932", None, "JAG", "Predecessor"),
    ("GS-ST-HIST", "P3", "act", "Navy (Discipline) Act 1934", "Navy (Discipline) Act 1934", None, "JAG", "Predecessor"),
    ("GS-ST-HIST", "P3", "rules", "Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules 1952", "Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules 1952", None, "JAG", "Predecessor of 1978 Rules; older judgments cite it"),
    ("GS-ST-HIST", "P3", "act", "Code of Criminal Procedure 1898 (s.549)", "Code of Criminal Procedure 1898", None, "JAG", "Older judgments on jurisdiction cite s.549"),
]

# ---------------------------------------------------------------------------------------------------------------
# Provisions whose VERSION matters. (bundle, tier, instrument, section, required_as_of | None, why)
# ---------------------------------------------------------------------------------------------------------------
PROVISIONS = [
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "2", None, "Persons subject to the Act"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "3", None, "Definitions: active service, civil offence, commanding officer"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "9", None, "Power to declare persons on active service"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "69", "2024-07-01", "Civil offences: which penal code the reference reaches on/after 1 July 2024"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "69", "2024-06-30", "Civil offences: position immediately before the BNS"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "70", None, "Civil offences not triable by court-martial"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "122", None, "Period of limitation for trial"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "123", None, "Liability of offender who ceases to be subject to the Act"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "125", None, "Choice between criminal court and court-martial"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "126", None, "Power of criminal court to require delivery of offender"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "127", "1992-01-01", "Successive trials: the section as it stood before omission in 1992"),
    ("GS-SEC-AA-JURIS", "P1", "Army Act 1950", "127", "2000-01-01", "Successive trials: must be shown as omitted"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "19", None, "Termination of service by Central Government"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "20", None, "Dismissal, removal or reduction by COAS and other officers"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "21", None, "Power to modify fundamental rights"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "71", None, "Punishments awardable by courts-martial"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "75", "1990-01-01", "Field punishment as it stood before omission in 1992"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "75", "2000-01-01", "Field punishment: must be shown as omitted"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "80", None, "Punishment of persons other than officers, JCOs and WOs"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "83", None, "Punishment of officers, JCOs and WOs by brigade commanders and others"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "84", None, "Punishment by area commanders and others"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "116", None, "Summary court-martial"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "120", None, "Powers of summary courts-martial"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "153", None, "Finding and sentence not valid unless confirmed"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "164", None, "Remedy against order, finding or sentence of court-martial"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "169A", "1990-01-01", "Set-off of pre-trial custody: must be shown as not yet inserted"),
    ("GS-SEC-AA-PUNISH", "P1", "Army Act 1950", "169A", "2000-01-01", "Set-off of pre-trial custody: as inserted in 1992"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "34", None, "Offences in relation to the enemy punishable with death"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "38", None, "Desertion and aiding desertion"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "39", None, "Absence without leave"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "41", None, "Disobedience to superior officer"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "45", None, "Unbecoming conduct"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "52", None, "Offences in respect of property"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "63", None, "Violation of good order and discipline"),
    ("GS-SEC-AA-OFFENCE", "P1", "Army Act 1950", "106", None, "Inquiry into absence of a person subject to the Act"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "13", None, "Authorities empowered to authorise discharge (incl. red-ink-entry discharges)"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "14", None, "Termination of service by Central Government on account of misconduct"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "17", None, "Dismissal or removal by COAS and other officers"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "22", "1990-01-01", "Hearing of charge: text before the 1993 substitution"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "22", "2000-01-01", "Hearing of charge: current text"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "23", None, "Procedure for taking down the summary of evidence"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "24", None, "Remand of accused"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "34", None, "Warning of accused for trial"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "37", None, "Convening of general and district courts-martial"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "39", None, "Ineligibility and disqualification of officers for court-martial"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "52", None, "General plea of guilty or not guilty"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "115", None, "Summary court-martial: general plea of guilty or not guilty"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "129", None, "Friend of accused at summary court-martial"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "177", None, "Courts of inquiry"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "180", None, "Procedure when character of a person subject to the Act is involved"),
    ("GS-SEC-AR", "P1", "Army Rules 1954", "184", None, "Right of certain persons to copies of statements and documents"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "3", None, "Definitions: 'service matters' and its exclusions"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "14", None, "Jurisdiction in service matters"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "15", None, "Jurisdiction in matters of appeal against court-martial"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "21", None, "Exhaustion of other remedies"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "22", None, "Limitation"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "30", None, "Appeal to the Supreme Court"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "31", None, "Leave to appeal"),
    ("GS-SEC-AFT", "P1", "Armed Forces Tribunal Act 2007", "34", None, "Transfer of pending cases"),
    ("GS-SEC-CRIM", "P1", "Code of Criminal Procedure 1973", "475", "2024-06-30", "Delivery to commanding officers of persons liable to court-martial (old law)"),
    ("GS-SEC-CRIM", "P1", "Bharatiya Nagarik Suraksha Sanhita 2023", "521", "2024-07-01", "Delivery to commanding officers of persons liable to be tried by court-martial (successor to CrPC s.475; heading confirmed from the held section record)"),
    ("GS-SEC-CRIM", "P1", "Bharatiya Nyaya Sanhita 2023", "358", "2024-07-01", "Repeal and savings (heading confirmed from the held section record)"),
    ("GS-SEC-CRIM", "P1", "Bharatiya Nagarik Suraksha Sanhita 2023", "531", "2024-07-01", "Repeal and savings: pending trials and investigations (heading confirmed from the held section record)"),
    ("GS-SEC-CRIM", "P1", "Bharatiya Sakshya Adhiniyam 2023", "170", "2024-07-01", "Repeal and savings (heading confirmed from the held section record)"),
]

# ---------------------------------------------------------------------------------------------------------------
# Judgments, grouped into judicial families.
# (bundle, tier, case name, court, year, neutral | None, doc_id | None, basis, reported lead | None, role in family)
# ---------------------------------------------------------------------------------------------------------------
SC = "Supreme Court of India"
JUDGMENTS = [
    # Family: High Court writ jurisdiction over AFT orders (the pilot issue)
    ("GS-J-AFTWRIT", "P1", "L. Chandra Kumar v. Union of India", SC, 1997, None, None, R, "(1997) 3 SCC 261", "Constitution Bench (7): judicial review under Arts 226/227 is basic structure; root authority"),
    ("GS-J-AFTWRIT", "P1", "S.N. Mukherjee v. Union of India", SC, 1990, "1990 INSC 257", "sc-1990-s-n-mukherjee-1990insc257", C, None, "Constitution Bench: court-martial findings open to judicial review under Arts 32/226; reasons"),
    ("GS-J-AFTWRIT", "P1", "Union of India v. Major General Shri Kant Sharma", SC, 2015, "2015 INSC 206", "sc-2015-union-of-india-ors-2015insc206", C, None, "Two judges: High Court should not entertain writs against AFT orders. Later held not to lay down correct law"),
    ("GS-J-AFTWRIT", "P1", "Rojer Mathew v. South Indian Bank Ltd", SC, 2019, None, None, R, "(2020) 6 SCC 1", "Constitution Bench (5): comments on Shri Kant Sharma; writ jurisdiction cannot be ousted"),
    ("GS-J-AFTWRIT", "P1", "Balkrishna Ram v. Union of India", SC, 2020, "2020 INSC 26", "sc-2020-balkrishna-ram-2020insc26", C, None, "Two judges: applies L. Chandra Kumar and Rojer Mathew to the AFT"),
    ("GS-J-AFTWRIT", "P1", "Union of India v. Parashotam Dass", SC, 2023, "2023 INSC 265", "sc-2023-union-of-india-ors-2023insc265", C, None, "Three judges: Shri Kant Sharma does not lay down the correct law; Art 226 not inhibited"),
    ("GS-J-AFTWRIT", "P2", "Union of India v. Brigadier P.S. Gill", SC, 2012, "2012 INSC 146", "sc-2012-union-of-india-and-ors-2012insc146", C, None, "Scope of appeal under ss.30-31 AFT Act (point of law of general public importance)"),
    ("GS-J-AFTWRIT", "P2", "Union of India v. Thomas Vaidyan M. (CA 5327/2015)", SC, 2023, None, None, R, None, "Disposed within Parashotam Dass (para 33(III)); no separate reported decision was found. Listed so that searches for it resolve to Parashotam Dass"),
    ("GS-J-AFTWRIT", "P2", "Madras Bar Association v. Union of India (2014)", SC, 2014, "2014 INSC 685", "sc-2014-madras-bar-association-2014insc685", C, None, "Tribunalisation limits"),
    ("GS-J-AFTWRIT", "P2", "Union of India v. R. Gandhi, President, Madras Bar Association", SC, 2010, "2010 INSC 305", "sc-2010-union-of-india-2010insc305", C, None, "Tribunal independence standards"),
    ("GS-J-AFTWRIT", "P2", "Madras Bar Association v. Union of India (2021)", SC, 2021, "2021 INSC 332", "sc-2021-madras-bar-association-2021insc332", C, None, "Tribunals Reforms Ordinance/Act challenge"),
    # Family: judicial review of courts-martial; fairness, bias, reasons, proportionality
    ("GS-J-CMREVIEW", "P1", "Ranjit Thakur v. Union of India", SC, 1987, "1987 INSC 285", "sc-1987-ranjit-thakur-1987insc285", C, None, "Bias (s.130), proportionality of sentence"),
    ("GS-J-CMREVIEW", "P1", "Lt Col Prithi Pal Singh Bedi v. Union of India", SC, 1982, "1982 INSC 65", "sc-1982-lt-col-prithi-pal-singh-bedi-e-1982insc65", C, None, "Art 33; AR 22-25; composition of court-martial"),
    ("GS-J-CMREVIEW", "P1", "Union of India v. Himmat Singh Chahar", SC, 1999, "1999 INSC 242", "sc-1999-union-of-india-1999insc242", C, None, "Limits of High Court review of court-martial findings"),
    ("GS-J-CMREVIEW", "P1", "Union of India v. Major A. Hussain", SC, 1997, "1997 INSC 793", "sc-1997-union-of-india-and-others-1997insc793", C, None, "Court-martial proceedings not to be compared with civil trials; restraint in review"),
    ("GS-J-CMREVIEW", "P1", "Som Datt Datta v. Union of India", SC, 1968, "1968 INSC 246", "sc-1968-som-datt-datta-1968insc246", C, None, "ss.125-126; no general duty to give reasons on confirmation (pre-S.N. Mukherjee)"),
    ("GS-J-CMREVIEW", "P1", "Captain Harish Uppal v. Union of India", SC, 1972, "1972 INSC 286", "sc-1972-captain-harish-uppal-1972insc286", C, None, "Revision of sentence; confirming authority; hearing"),
    ("GS-J-CMREVIEW", "P1", "Union of India v. Charanjit S. Gill", SC, 2000, "2000 INSC 231", "sc-2000-union-of-india-and-anr-2000insc231", C, None, "Judge Advocate's rank relative to accused; prospective operation"),
    ("GS-J-CMREVIEW", "P2", "Charanjit Lamba v. Commanding Officer, Southern Command", SC, 2010, "2010 INSC 364", "sc-2010-charanjit-lamba-2010insc364", C, None, "Proportionality of punishment"),
    ("GS-J-CMREVIEW", "P2", "Union of India v. Bodupalli Gopalaswami", SC, 2011, "2011 INSC 672", "sc-2011-union-of-india-ors-2011insc672", C, None, "Court-martial procedure and review"),
    ("GS-J-CMREVIEW", "P2", "Major G.S. Sodhi v. Union of India", SC, 1991, None, None, R, "(1991) 2 SCC 382", "AR 22-24 compliance; prejudice"),
    ("GS-J-CMREVIEW", "P2", "Major General Inder Jit Kumar v. Union of India", SC, 1997, None, None, R, "(1997) 9 SCC 1", "AR 22, AR 37, convening"),
    ("GS-J-CMREVIEW", "P2", "Union of India v. Ex Flt Lt G.S. Bajwa", SC, 2003, "2003 INSC 274", "sc-2003-union-of-india-and-ors-2003insc274", C, None, "Art 33 and fair-trial arguments under Air Force Act"),
    ("GS-J-CMREVIEW", "P2", "Chandra Kumar Chopra v. Union of India", SC, 2012, "2012 INSC 231", "sc-2012-chandra-kumar-chopra-2012insc231", C, None, "Bias and court-martial review"),
    ("GS-J-CMREVIEW", "P2", "Ajmer Singh v. Union of India", SC, 1987, "1987 INSC 142", "sc-1987-ajmer-singh-etc-etc-1987insc142", C, None, "s.428 CrPC set-off not available to court-martial sentences (pre-s.169A): a proposition later changed by amendment"),
    # Family: choice of forum, ss.125-126 and criminal courts
    ("GS-J-JURIS125", "P1", "Ram Sarup v. Union of India", SC, 1963, None, None, R, "AIR 1965 SC 247", "Constitution Bench: s.125 discretion and Art 14"),
    ("GS-J-JURIS125", "P1", "Major E.G. Barsay v. State of Bombay", SC, 1961, None, None, R, "AIR 1961 SC 1762", "Concurrent jurisdiction; Adjustment of Jurisdiction Rules"),
    ("GS-J-JURIS125", "P1", "Delhi Special Police Establishment v. Lt Col S.K. Loraiya", SC, 1972, "1972 INSC 187", "sc-1972-delhi-special-police-establish-1972insc187", C, None, "s.122 limitation and s.125; s.549 CrPC 1898"),
    ("GS-J-JURIS125", "P1", "Joginder Singh v. State of Himachal Pradesh", SC, 1970, None, None, R, "(1971) 3 SCC 86", "When ss.125-126 are attracted"),
    ("GS-J-JURIS125", "P1", "Balbir Singh v. State of Punjab", SC, 1994, None, None, R, "(1995) 1 SCC 90", "Air Force Act equivalents; option lies first with service authorities"),
    ("GS-J-JURIS125", "P1", "General Officer Commanding v. CBI", SC, 2012, "2012 INSC 196", "sc-2012-general-officer-commanding-2012insc196", C, None, "s.125 option and AFSPA s.7 sanction (Pathribal)"),
    ("GS-J-JURIS125", "P1", "State of Sikkim v. Jasbir Singh", SC, 2022, None, None, R, None, "ss.125-126 and s.475 CrPC: recent restatement"),
    ("GS-J-JURIS125", "P2", "Union of India v. Major General Madan Lal Yadav", SC, 1996, "1996 INSC 425", "sc-1996-union-of-india-and-ors-1996insc425", C, None, "s.123: when trial 'commences'"),
    ("GS-J-JURIS125", "P2", "Union of India v. L.D. Balam Singh", SC, 2002, "2002 INSC 224", "sc-2002-union-of-india-and-ors-2002insc224", C, None, "NDPS safeguards in court-martial for a civil offence"),
    ("GS-J-JURIS125", "P2", "Som Datt Datta v. Union of India (forum point)", SC, 1968, "1968 INSC 246", "sc-1968-som-datt-datta-1968insc246", C, None, "ss.125-126 need a criminal court also seized"),
    # Family: limitation for trial, s.122
    ("GS-J-LIMIT122", "P1", "Union of India v. V.N. Singh", SC, 2010, "2010 INSC 201", "sc-2010-union-of-india-ors-2010insc201", C, None, "Date of knowledge of the competent authority"),
    ("GS-J-LIMIT122", "P1", "J.S. Sekhon v. Union of India", SC, 2010, "2010 INSC 492", "sc-2010-j-s-sekhon-2010insc492", C, None, "s.122 computation"),
    ("GS-J-LIMIT122", "P1", "Union of India v. Harjeet Singh Sandhu", SC, 2001, "2001 INSC 202", "sc-2001-union-of-india-and-ors-2001insc202", C, None, "s.19 with AR 14 after court-martial is time-barred"),
    ("GS-J-LIMIT122", "P1", "Chief of the Army Staff v. Major Dharam Pal Kukrety", SC, 1985, "1985 INSC 65", "sc-1985-chief-of-the-army-staff-and-ot-1985insc65", C, None, "Administrative action after non-confirmed court-martial finding"),
    ("GS-J-LIMIT122", "P2", "Union of India v. S.K. Rao", SC, 1971, "1971 INSC 320", "sc-1971-union-of-india-1971insc320", C, None, "AR 14 validity"),
    ("GS-J-LIMIT122", "P2", "Rajiv Arora v. Union of India", SC, 2008, "2008 INSC 990", "sc-2008-rajiv-arora-2008insc990", C, None, "s.122 knowledge point"),
    # Family: summary court-martial and summary disposal
    ("GS-J-SCM", "P1", "Union of India v. Vishav Priya Singh", SC, 2016, "2016 INSC 495", "sc-2016-union-of-india-ors-2016insc495", C, None, "SCM is an exception; who may convene; immediacy"),
    ("GS-J-SCM", "P1", "Union of India v. Dinesh Kumar", SC, 2010, "2010 INSC 99", "sc-2010-union-of-india-anr-2010insc99", C, None, "SCM: reasons not required"),
    ("GS-J-SCM", "P1", "Vidya Prakash v. Union of India", SC, 1988, "1988 INSC 39", "sc-1988-vidya-prakash-1988insc39", C, None, "SCM for absence; dismissal"),
    ("GS-J-SCM", "P2", "Ex-Havildar Ratan Singh v. Union of India", SC, 1991, None, None, R, "1992 Supp (1) SCC 716", "s.120(2): offences an SCM may not try without reference"),
    # Family: administrative termination and discharge
    ("GS-J-DISCHARGE", "P1", "Veerendra Kumar Dubey v. Chief of Army Staff", SC, 2015, "2015 INSC 797", "sc-2015-veerendra-kumar-dubey-2015insc797", C, None, "Discharge on red ink entries under AR 13: procedural safeguards"),
    ("GS-J-DISCHARGE", "P1", "Ex Sepoy Madan Prasad v. Union of India", SC, 2023, "2023 INSC 656", "sc-2023-ex-sepoy-madan-prasad-2023insc656", C, None, "Absence without leave and dismissal"),
    ("GS-J-DISCHARGE", "P2", "Amit Kumar Roy v. Union of India", SC, 2019, "2019 INSC 720", "sc-2019-amit-kumar-roy-2019insc720", C, None, "No unqualified right to leave service"),
    ("GS-J-DISCHARGE", "P2", "Union of India v. Manoj Deswal", SC, 2015, "2015 INSC 810", "sc-2015-union-of-india-ors-2015insc810", C, None, "Discharge/enrolment irregularity"),
    # Family: Art 33 and restriction of rights
    ("GS-J-ART33", "P1", "R. Viswan v. Union of India", SC, 1983, "1983 INSC 60", "sc-1983-r-viswan-others-1983insc60", C, None, "Constitution Bench: s.21 Army Act and Art 33"),
    ("GS-J-ART33", "P1", "Ous Kutilingal Achudan Nair v. Union of India", SC, 1975, "1975 INSC 286", "sc-1975-ous-kutilingal-achudan-nair-an-1975insc286", C, None, "Civilian employees of defence establishments and Art 33"),
    # Family: AFSPA
    ("GS-J-AFSPA", "P1", "Naga People's Movement of Human Rights v. Union of India", SC, 1997, "1997 INSC 763", "sc-1997-naga-people-s-movement-of-huma-1997insc763", C, None, "Constitution Bench: validity of AFSPA; dos and don'ts"),
    ("GS-J-AFSPA", "P1", "Extra Judicial Execution Victim Families Association v. Union of India", SC, 2016, "2016 INSC 527", "sc-2016-extra-judicial-execution-victi-2016insc527", C, None, "Use of force and accountability under AFSPA"),
    # Family: disability pension, attributability and onus
    ("GS-J-DISABILITY", "P1", "Dharamvir Singh v. Union of India", SC, 2013, "2013 INSC 408", "sc-2013-dharamvir-singh-2013insc408", C, None, "Presumption of sound health on entry under 1982 Entitlement Rules; onus on employer"),
    ("GS-J-DISABILITY", "P1", "Union of India v. Rajbir Singh", SC, 2015, "2015 INSC 114", "sc-2015-union-of-india-anr-2015insc114", C, None, "Follows and extends Dharamvir Singh"),
    ("GS-J-DISABILITY", "P1", "Sukhvinder Singh v. Union of India", SC, 2014, "2014 INSC 421", "sc-2014-sukhvinder-singh-2014insc421", C, None, "Invalidment implies disability above 20%"),
    ("GS-J-DISABILITY", "P1", "Union of India v. Angad Singh Titaria", SC, 2015, "2015 INSC 150", "sc-2015-union-of-india-ors-2015insc150", C, None, "Medical board must give reasons"),
    ("GS-J-DISABILITY", "P1", "Veer Pal Singh v. Secretary, Ministry of Defence", SC, 2013, "2013 INSC 404", "sc-2013-veer-pal-singh-2013insc404", C, None, "Review medical board; psychiatric conditions"),
    ("GS-J-DISABILITY", "P1", "Secretary, Ministry of Defence v. A.V. Damodaran", SC, 2009, "2009 INSC 1059", "sc-2009-secretary-ministry-of-defence-2009insc1059", C, None, "Earlier line: primacy of medical board opinion (contrary emphasis)"),
    ("GS-J-DISABILITY", "P1", "Union of India v. Keshar Singh", SC, 2007, "2007 INSC 446", "sc-2007-union-of-india-and-ors-2007insc446", C, None, "Earlier line: primacy of medical board"),
    ("GS-J-DISABILITY", "P1", "Controller of Defence Accounts (Pension) v. S. Balachandran Nair", SC, 2005, "2005 INSC 515", "sc-2005-controller-of-defence-accounts-2005insc515", C, None, "Earlier line: primacy of medical board"),
    ("GS-J-DISABILITY", "P1", "Narsingh Yadav v. Union of India", SC, 2019, "2019 INSC 1121", "sc-2019-no-1466828m-ex-cfn-narsingh-ya-2019insc1121", C, None, "Qualifies Dharamvir Singh for conditions not detectable at entry"),
    ("GS-J-DISABILITY", "P1", "Union of India v. Ex Sep R. Munusamy", SC, 2022, "2022 INSC 731", "sc-2022-union-of-india-ors-2022insc731", C, None, "Not every disability is presumed attributable"),
    ("GS-J-DISABILITY", "P1", "Bijender Singh v. Union of India", SC, 2025, "2025 INSC 549", "sc-2025-bijender-singh-2025insc549", C, None, "Recent restatement of onus and reasons"),
    ("GS-J-DISABILITY", "P1", "Union of India v. Ram Avtar", SC, 2014, None, None, R, None, "Rounding off of disability element extends beyond invalided personnel"),
    ("GS-J-DISABILITY", "P1", "K.J.S. Buttar v. Union of India", SC, 2011, "2011 INSC 249", "sc-2011-k-j-s-buttar-2011insc249", C, None, "Rounding off; cut-off dates"),
    ("GS-J-DISABILITY", "P1", "Union of India v. Col. NC Isaac (Retd.)", SC, 2026, "2026 INSC 993", None, O, None, "15 Sept 2026: 2008 Entitlement Rules; onus stays on employer; proviso to rule 7 shifts onus for claims made over 15 years after discharge. Identity read on the official judgment by an independent subagent; pages 7-75 unread"),
    # Family: pension generally, arrears and equality
    ("GS-J-PENSION", "P1", "Union of India v. Tarsem Singh", SC, 2008, "2008 INSC 930", "sc-2008-union-of-india-ors-2008insc930", C, None, "Continuing wrong; arrears limited to three years"),
    ("GS-J-PENSION", "P1", "D.S. Nakara v. Union of India", SC, 1982, None, None, R, "(1983) 1 SCC 305", "Constitution Bench: pensioners as one class"),
    ("GS-J-PENSION", "P2", "Union of India v. SPS Vains", SC, 2008, None, None, R, "(2008) 9 SCC 125", "Parity among pensioners of same rank"),
    ("GS-J-PENSION", "P2", "Indian Ex-Servicemen Movement v. Union of India", SC, 2022, None, None, R, None, "One Rank One Pension policy upheld"),
    ("GS-J-PENSION", "P2", "Union of India v. Brig P.K. Dutta (Retd)", SC, 1994, "1994 INSC 583", "sc-1994-union-of-india-and-ors-1994insc583", C, None, "s.71(h)-(k) forfeiture and Pension Regulations"),
    ("GS-J-PENSION", "P2", "Major (Retd) Hari Chand Pahwa v. Union of India", SC, 1994, None, None, R, "1995 Supp (1) SCC 221", "Forfeiture of pension under regulation 16(a)"),
    ("GS-J-PENSION", "P2", "Shish Ram v. Union of India", SC, 2011, "2011 INSC 817", "sc-2011-shish-ram-2011insc817", C, None, "Pension eligibility"),
    # Family: women officers, permanent commission
    ("GS-J-WOMENPC", "P1", "Secretary, Ministry of Defence v. Babita Puniya", SC, 2020, "2020 INSC 198", "sc-2020-the-secretary-ministry-of-defe-2020insc198", C, None, "Permanent commission for women officers (Army)"),
    ("GS-J-WOMENPC", "P1", "Union of India v. Lt Cdr Annie Nagaraja", SC, 2020, "2020 INSC 300", "sc-2020-union-of-india-ors-2020insc300", C, None, "Permanent commission for women officers (Navy)"),
    ("GS-J-WOMENPC", "P1", "Lt Col Nitisha v. Union of India", SC, 2021, "2021 INSC 210", "sc-2021-lt-col-nitisha-ors-2021insc210", C, None, "Indirect discrimination in evaluation criteria"),
    # Family: promotion, ACRs and service matters
    ("GS-J-PROMO", "P2", "Union of India v. Lt Gen Rajendra Singh Kadyan", SC, 2000, None, None, R, "(2000) 6 SCC 698", "Limits of review of senior promotions"),
    ("GS-J-PROMO", "P2", "Major General I.P.S. Dewan v. Union of India", SC, 1995, None, None, R, "(1995) 3 SCC 383", "Adverse remarks and non-statutory complaints"),
    ("GS-J-PROMO", "P2", "Union of India v. Major Bahadur Singh", SC, 2005, None, None, R, "(2006) 1 SCC 368", "ACR grading and communication"),
    ("GS-J-PROMO", "P2", "Sukhdev Singh v. Union of India", SC, 2013, None, None, R, "(2013) 9 SCC 566", "Communication of every ACR entry"),
    ("GS-J-PROMO", "P2", "Union of India v. Colonel G.S. Grewal", SC, 2014, None, None, R, "(2014) 7 SCC 303", "What is a 'service matter' under s.3(o) AFT Act"),
    ("GS-J-PROMO", "P2", "Air Commodore Naveen Jain v. Union of India", SC, 2019, "2019 INSC 1120", "sc-2019-air-commodore-naveen-jain-2019insc1120", C, None, "Promotion boards"),
    ("GS-J-PROMO", "P2", "Lt Gen Ravi Dastane v. Union of India", SC, 2019, "2019 INSC 301", "sc-2019-lt-gen-ravi-dastane-avsm-vsm-2019insc301", C, None, "Senior appointments; AFT review"),
]


def build() -> tuple[list[dict], dict]:
    reg, items = [], {}
    n = 0

    def add(bundle, rec, cit):
        nonlocal n
        n += 1
        rec = {"source_id": f"GS-{n:04d}", "bundle": bundle, **rec, "citation": cit}
        reg.append(rec)
        items.setdefault(bundle, []).append(cit)

    for b, tier, ctype, raw, inst, doc_id, aud, why in INSTRUMENTS:
        cit = {"citation_type": ctype, "raw": raw, "instrument": inst, "essential": tier == "P1"}
        if doc_id:
            cit["doc_id"] = doc_id
        add(b, {"tier": tier, "kind": "instrument", "audience": aud, "why": why,
                "identity_basis": C if doc_id else R}, cit)
    held = {i[4]: i[5] for i in INSTRUMENTS if i[5]}
    for b, tier, inst, sec, asof, why in PROVISIONS:
        cit = {"citation_type": "section", "raw": f"{inst}, {sec}" + (f" (as on {asof})" if asof else ""),
               "instrument": inst, "section": sec, "essential": tier == "P1"}
        if inst in held:  # the instrument's corpus doc_id (the coverage tool's slug match misses abbreviated ids such as act-bns-2023)
            cit["doc_id"] = held[inst]
        if asof:
            cit["required_as_of"] = asof
        add(b, {"tier": tier, "kind": "provision_version" if asof else "provision", "audience": "ALL", "why": why,
                "identity_basis": R}, cit)
    for b, tier, name, court, year, nc, doc_id, basis, lead, role in JUDGMENTS:
        cit = {"citation_type": "judgment", "raw": f"{name} ({year})", "court": court, "essential": tier == "P1"}
        if nc and basis in (C, O):
            cit["neutral_citation"] = nc
        if doc_id and basis == C:
            cit["doc_id"] = doc_id
        add(b, {"tier": tier, "kind": "judgment", "audience": "ALL", "why": role, "identity_basis": basis,
                "year": year, "unverified_reported_citation_lead": lead if basis == R else None}, cit)
    cset = {"schema": "mimamsa.v3.evaluation.source-citation-set/1", "set_id": "golden-source-register-v1",
            "purpose": "CORPUS_COVERAGE", "protected": False, "version": "1.0",
            "prepared_by": "legal knowledge engineering stream (golden source register; developer-visible; no answers)",
            "items": [{"question_id": b, "topic": TOPICS.get(b, b), "citations": c} for b, c in items.items()]}
    return reg, cset


TOPICS = {
    "GS-ST-ARMY": "Army: Act, Rules, Regulations", "GS-ST-AF": "Air Force: Act, Rules, Regulations", "GS-ST-NAVY": "Navy: Act and Regulations",
    "GS-ST-JOINT": "Inter-services organisations", "GS-ST-AFT": "Armed Forces Tribunal: Act, Rules, notifications",
    "GS-ST-CRIM-NEW": "Criminal law from 1 July 2024", "GS-ST-CRIM-OLD": "Criminal law to 30 June 2024 and savings",
    "GS-ST-CONST": "Constitution", "GS-ST-ANC": "Ancillary statutes", "GS-RG-PENSION": "Pension and entitlement instruments",
    "GS-NT": "Notifications that change the answer", "GS-MAN": "Service law manuals", "GS-ST-HIST": "Historical layer",
    "GS-SEC-AA-JURIS": "Army Act: jurisdiction provisions and versions", "GS-SEC-AA-PUNISH": "Army Act: punishment and review provisions and versions",
    "GS-SEC-AA-OFFENCE": "Army Act: principal offences", "GS-SEC-AR": "Army Rules: key rules and versions", "GS-SEC-AFT": "AFT Act: key sections",
    "GS-SEC-CRIM": "Criminal law transition provisions",
    "GS-J-AFTWRIT": "Family: High Court review of AFT orders", "GS-J-CMREVIEW": "Family: judicial review of courts-martial",
    "GS-J-JURIS125": "Family: court-martial or criminal court", "GS-J-LIMIT122": "Family: limitation and administrative action",
    "GS-J-SCM": "Family: summary court-martial", "GS-J-DISCHARGE": "Family: discharge and dismissal", "GS-J-ART33": "Family: Article 33",
    "GS-J-AFSPA": "Family: AFSPA", "GS-J-DISABILITY": "Family: disability pension", "GS-J-PENSION": "Family: pension generally",
    "GS-J-WOMENPC": "Family: women officers", "GS-J-PROMO": "Family: promotion, ACR and service matters",
}


def markdown(reg: list[dict]) -> str:
    out = ["# Golden source register v1.0", "",
           "Generated by `build_golden_register.py`; edit the script, not this file.", "",
           f"Pins: dataset commit `{PIN['hf_dataset_commit'][:8]}`, coverage interface `{PIN['coverage_interface_commit']}`.", "",
           "`CORPUS_METADATA` = identifier read from corpus metadata. `RECALLED_UNVERIFIED` = named from recall; confirm against an official copy before acquisition or citation.", ""]
    for b in dict.fromkeys(r["bundle"] for r in reg):
        rows = [r for r in reg if r["bundle"] == b]
        out += [f"## {b}: {TOPICS.get(b, b)}", "", "| ID | Tier | Source | Identity | Why essential |", "| --- | --- | --- | --- | --- |"]
        for r in rows:
            c = r["citation"]
            ident = c.get("doc_id") or c.get("neutral_citation") or "none"
            out.append(f"| {r['source_id']} | {r['tier']} | {c['raw']} | {r['identity_basis']}: {ident} | {r['why']} |")
        out.append("")
    return "\n".join(out)


def main() -> int:
    here = Path(__file__).resolve().parent
    reg, cset = build()
    (here / "GOLDEN_SOURCE_REGISTER.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in reg), encoding="utf-8")
    (here / "GOLDEN_SOURCE_REGISTER.citations.json").write_text(json.dumps(cset, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (here / "GOLDEN_SOURCE_REGISTER.md").write_text(markdown(reg), encoding="utf-8")
    tiers = {}
    for r in reg:
        tiers[(r["kind"], r["tier"], r["identity_basis"])] = tiers.get((r["kind"], r["tier"], r["identity_basis"]), 0) + 1
    print(json.dumps({"sources": len(reg), "bundles": len(cset["items"]), "breakdown": {"/".join(k): v for k, v in sorted(tiers.items())}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
