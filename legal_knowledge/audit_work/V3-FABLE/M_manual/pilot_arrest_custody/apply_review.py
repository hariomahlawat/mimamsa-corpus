"""Apply the independent adversarial review (INDEPENDENT_REVIEW.json, findings R1 to R33) to candidates.json.

Run once on revision 1. Every change is logged in the file's revision_log with the review finding that caused it.
Statements are the author's own wording. No manual text.
"""
import json, sys

p = sys.argv[1]
D = json.load(open(p, encoding="utf-8"))
if D.get("revision", 1) != 1:
    sys.exit("already applied")
C = {c["id"]: c for c in D["candidates"]}
log = []


def ch(cid, why, **kw):
    C[cid].update(kw)
    log.append({"candidate": cid, "review": why, "changed": sorted(kw)})


def new(why, **c):
    D["candidates"].append(c)
    C[c["id"]] = c
    log.append({"candidate": c["id"], "review": why, "changed": ["ADDED"]})


NOT_INDEP = "The same note is printed in the held annotated India Code Rules text. That is not independent confirmation: both are commentary."
D["revision"] = 2
D["sources"]["AR"]["caution"] = ("Held as one India Code document without rule-level records. It is itself an ANNOTATED edition: it prints explanatory notes "
                                 "after many rules, near-identical to the manual's notes and apparently an earlier state of them. Agreement between a manual "
                                 "note and a note in this document is therefore NOT independent confirmation. Only the rule text counts as rule authority. "
                                 "Amendment state of each rule not resolved.")
REG = dict(modality="SHOULD", modality_basis="CUSTOM_OR_UNAUTHENTICATED_REGULATION", verdict="REGULATION_NOT_HELD", authority=[], open_question="OQ-AC-9")

# ---- HIGH
ch("AC-36", "R1", statement="An officer, JCO or warrant officer under arrest does no duty other than personal routine and handing over charge of cash, stores, accounts or office.", manual=["mml:p1:chIII:para8"])
new("R1", id="AC-36B", kind="CONDITION", manual=["mml:p1:chIII:para8"], **REG,
    statement="Except on active service, an NCO under arrest or a sepoy under close arrest does no duty other than personal routine and handing over charge, and does not bear arms except in an emergency on the commanding officer's order or on the line of march. Being put on duty by mistake does not condone the offence.")
new("R1, R31", id="AC-36C", kind="CONDITION", manual=["mml:p1:chIII:para7"], **REG,
    statement="A soldier below NCO rank in open arrest stays within unit lines except on duty or with permission until his case is disposed of, but attends parades and may be ordered to perform all duties.")
ch("AC-37", "R2", manual=["mml:p1:chIII:para5", "mml:p1:chIII:para6"],
   statement="An officer's release from arrest may be ordered by the officer who imposed it or the superior to whom it was reported; but as a rule, except for obvious error, not without the sanction of the highest authority to whom the case has been referred. An officer released is not re-arrested on the same charge unless released without prejudice to re-arrest or new circumstances arise. The same applies to JCOs, warrant officers and NCOs.")
new("R2", id="AC-39", kind="PROCEDURE_STEP", modality="SHOULD", modality_basis="MANUAL_ADVICE", manual=["mml:ar:r27:n6"], verdict="MANUAL_ONLY", authority=[], note=NOT_INDEP, open_question="OQ-AC-2",
    statement="Where trial cannot be convened within the two or three month limit, the accused may be released from arrest without prejudice to re-arrest; if longer custody is needed, sanction should be sought well in advance.")
new("R3", id="AC-40", kind="DUTY", actor="magistrate or police officer; commanding officer applies", modality="MUST", modality_basis="STATUTE", manual=["mml:p1:chIII:para1"], verdict="CONFIRMED_BY_STATUTE",
    statement="On a written application signed by the commanding officer, a magistrate or police officer within whose jurisdiction a person accused of an offence under the Act is found must aid in his apprehension and delivery to military custody.",
    authority=[{"src": "AA", "provision": "s.104", "quote": "such magistrate or police officer shall aid in the apprehension and delivery to military custody of such person upon receipt of a written application to that effect signed by his commanding officer"}])
new("R3", id="AC-41", kind="DUTY", actor="commanding officer", modality="MUST", modality_basis="STATUTE", manual=["mml:p1:chIII:para1"], verdict="CONFIRMED_BY_STATUTE",
    statement="When a person deserts, his commanding officer must give written information of the desertion to the civil authorities able to help capture him; they must then act as if a warrant had issued and deliver him into military custody.",
    authority=[{"src": "AA", "provision": "s.105", "quote": "shall give written information of the desertion to such civil authorities as, in his opinion, may be able to afford assistance towards the capture of the deserter"}])
new("R3", id="AC-42", kind="POWER", actor="police officer", modality="MAY", modality_basis="STATUTE", manual=["mml:p1:chIII:para1"], verdict="CONFIRMED_BY_STATUTE",
    statement="A police officer may arrest without warrant a person reasonably believed to be subject to the Act and a deserter or travelling without authority, and must bring him without delay before the nearest magistrate.",
    authority=[{"src": "AA", "provision": "s.105", "quote": "and shall bring him without delay before the nearest magistrate, to be dealt with according to law"}])
new("R3", id="AC-43", kind="RELATIONSHIP", modality="INTERPRETS", modality_basis="MANUAL_COMMENTARY", manual=["mml:p1:chIII:para1"], verdict="MANUAL_DIFFERS_FROM_STATUTE", open_question="OQ-AC-12",
    statement="The Part I summary of civil arrest differs from the Act: it states the section 104 duty of civil authorities as a permission to arrest and merges it with desertion, does not state the commanding officer's own duty to inform civil authorities of a desertion, and omits production before the nearest magistrate.",
    authority=[{"src": "AA", "provision": "s.104", "quote": "shall aid in the apprehension and delivery to military custody"},
               {"src": "AA", "provision": "s.105", "quote": "shall bring him without delay before the nearest magistrate"}])

# ---- MEDIUM
new("R4, R24", id="AC-44", kind="RELATIONSHIP", modality="INTERPRETS", modality_basis="STATUTE", manual=["mml:aa:s103:n4", "mml:ar:r27:text"], verdict="STATUTE_RULE_DIFFERENCE", open_question="OQ-AC-11",
    statement="The Act and the Rules state different end-points for the eight-day reports: the Act says until a court-martial is assembled; the rule says until one is ordered to assemble, or a section 80 punishment is awarded. The manual's note follows the rule.",
    authority=[{"src": "AA", "provision": "s.103", "quote": "is assembled or such person is released from custody"},
               {"src": "AR", "provision": "r.27", "quote": "every eight days until a court-martial is ordered to assemble"}])
ch("AC-15", "R4", note="End-point differs between Act and rule: see AC-44. The manual note anchored here states the rule's end-point.")
ch("AC-16", "R24", note="'Part IV' of Appendix III comes from the manual's note; the rule says 'Appendix III'. Summary awards under ss.83 to 85 are not mentioned by the rule.",
   statement="Under the rule the eight-day report is made in the form in Appendix III to the officer empowered to convene a general or district court-martial. It is not required if a section 80 punishment has been awarded, and stops when a court-martial is ordered to assemble, such a punishment is awarded, or the person is released.")
ch("AC-25", "R5", note="The Supreme Court agreed with a High Court finding that the respondents did not contest, 'in the established facts and circumstances of the case'. Rule as it stood in 1989.",
   statement="Where rule 27(3) applies (person not on active service; no court-martial ordered to assemble), custody beyond three months without Central Government approval is illegal detention.")
for j in C["AC-25"]["judicial"]:
    j["effect"] = "HOLDS_ON_UNCONTESTED_FINDING"
new("R6", id="AC-45", kind="CONSEQUENCE", modality="INTERPRETS", modality_basis="MANUAL_COMMENTARY", manual=["mml:ar:r27:n6"], verdict="MANUAL_ONLY_NO_HELD_AUTHORITY_FOUND", authority=[], open_question="OQ-AC-7",
    statement="Custody beyond two months without the sanction required at that stage is itself illegal.", searched="The Supreme Court decision examined only the period beyond three months.")
new("R6", id="AC-45B", kind="RELATIONSHIP", modality="INTERPRETS", modality_basis="MANUAL_COMMENTARY", manual=["mml:aa:s103:n4", "mml:aa:s102:n5"], verdict="MANUAL_INTERPRETATION_CONSISTENT_WITH_STATUTE",
    statement="Rule 27(3) is made under section 102(4); rule 27(1) supplies the 'manner prescribed' for the section 103 report.",
    authority=[{"src": "AA", "provision": "s.102", "quote": "the Central Government may make rules providing for the manner in which and the period for which any person subject to this Act may be taken into and detained in military custody"},
               {"src": "AA", "provision": "s.103", "quote": "in the manner prescribed"}])
ch("AC-12", "R7", statement="Sundays and other public holidays are left out in counting the forty-eight hours of section 102(1).")
ch("AC-13", "R7", verdict="FOLLOWS_FROM_STATUTE_TEXT", note="The limitation follows from the words quoted; the manual's examples (punishment, pay) are manual-only.",
   statement="That exclusion applies only to the forty-eight hours of section 102(1). It does not apply to the separate forty-eight hours for the written account under section 50(b), nor to the eight-day, forty-eight-day, two-month or three-month periods. The manual adds that it does not apply to periods of punishment or pay deduction.")
ch("AC-31", "R8", manual=["mml:aa:s50:text"],
   statement="Whoever commits a person to military custody must, unless he has reasonable cause, give the person receiving him a signed written account of the offence charged, at the time or as soon as practicable, and in any case within forty-eight hours. Failure is an offence.",
   authority=[{"src": "AA", "provision": "s.50", "quote": "fails without reasonable cause to deliver at the time of such committal, or as soon as practicable, and in any case within forty-eight hours"},
              {"src": "AA", "provision": "s.50", "quote": "an account in writing signed by himself of the offence with which the person so committed is charged"}])
new("R8", id="AC-46", kind="CONDITION", modality="INTERPRETS", modality_basis="MANUAL_COMMENTARY", manual=["mml:aa:s50:n4"], verdict="MANUAL_INTERPRETATION_STATUTE_SILENT", authority=[], open_question="OQ-AC-3",
    statement="A guard commander may not refuse to receive a person committed to him, nor release him, because the written account has not been given; wilful refusal without reasonable excuse is itself an offence.",
    note="The manual cites section 49(a); that section was not compared.")
C["AC-10"].setdefault("judicial", []).append({"src": "BS", "line": 560, "quote": "Section 102(2) of the Act enjoins that the reasons thereof shall", "effect": "RESTATES"})
ch("AC-10", "R9", note="The Act requires the report for every person held beyond 48 hours, whether or not investigation has begun. The manual's note frames it as reasons for detention without investigation, and Part I para 10 cites rule 27(1), an eight-day provision, for it. See OQ-AC-4.")
ch("AC-23", "R10", open_question="OQ-AC-6",
   judicial=[{"src": "BS", "line": 579, "quote": "been ordered to assemble (before the commencement of the trial), would", "effect": "IN_TENSION_POSSIBLE_SLIP",
              "note": "The Court's description states the opposite condition from the rule text. If not a slip, this candidate is contradicted. See OQ-AC-6."}],
   note="Only the rule's sanction condition falls away on a convening order. " + NOT_INDEP)
ch("AC-33", "R11", note="'No general right' is the manual's statement; the Act is silent. Section 80 and the Rules were not compared.",
   statement="There is no general right to demand a court-martial. The Act gives an election only under section 84(a): an officer below the rank of lieutenant-colonel, a JCO or a warrant officer, before an award of forfeiture of seniority or of service for promotion, may elect trial by court-martial. Sections 83 and 85 as held give no election.",
   authority=[{"src": "AA", "provision": "s.84", "quote": "proceed against an officer below the rank of lieutenant-colonel, a junior commissioned officer or a warrant officer"},
              {"src": "AA", "provision": "s.84", "quote": "subject to the right of the accused previous to the award to elect to be tried by a court-martial"}])
new("R11", id="AC-47", kind="RIGHT", actor="person arrested", modality="MAY", modality_basis="STATUTE", manual=["mml:p1:chIII:para9"], verdict="CONFIRMED_BY_STATUTE",
    statement="A person who considers himself wronged by his arrest may use the statutory complaint: a person other than an officer complains to the officer under whom he serves or his company commander; an officer, after applying to his commanding officer without redress, may complain to the Central Government.",
    authority=[{"src": "AA", "provision": "s.26", "quote": "who deems himself wronged by any superior or other officer may"},
               {"src": "AA", "provision": "s.27", "quote": "Any officer who deems himself wronged by his commanding officer or any superior officer"}],
    note="That these sections are the remedy for wrongful arrest is the manual's application of them.")
new("R12", id="AC-48", kind="CONDITION", actor="commanding officer", modality="SHOULD", modality_basis="MANUAL_ADVICE", manual=["mml:p1:chIII:para3", "mml:p1:chIII:para6"], verdict="MANUAL_ONLY", authority=[], open_question="OQ-AC-2",
    statement="The manual also gives directive guidance on when to arrest: an officer is not as a rule arrested before the complaint is investigated, but should always be arrested once the commanding officer decides to prefer a charge; a JCO, warrant officer or NCO charged with a serious offence is as a rule arrested at once, though arrest may wait where the offence is in doubt.",
    judicial=[{"src": "DHC", "line": 236, "quote": "but he will not ordinarily be placed under arrest by an authority other than", "effect": "QUOTES_REGULATION", "note": "High Court's reproduction of Regulation 392(b); a secondary quotation."}])
ch("AC-06", "R12", note="Read with AC-48: the same chapter contains directive statements on arrest of officers, JCOs, warrant officers and NCOs.")
dhc = C["AC-34"].pop("judicial")
ch("AC-34", "R13", manual=["mml:p1:chIII:para2"], statement="An officer's custody is open or close arrest as directed by the officer ordering it; he should be told in writing which, and of any change.",
   note="No held authority. The High Court quotation of Regulation 392(a) concerns the power to arrest and is attached to AC-03.")
new("R13", id="AC-34B", kind="PROCEDURE_STEP", manual=["mml:p1:chIII:para4"], **REG,
    statement="An officer is put in arrest directly by the officer ordering it or through a subordinate such as the adjutant or a staff officer; the order may be verbal or written, written being preferred except where the offence was committed in the superior's presence.")
C["AC-03"]["judicial"] = dhc
ch("AC-03", "R13, R23", note="The Supreme Court remarks that the method of arrest is informal (1993 INSC 280, line 547).",
   statement="Any officer superior to the person concerned may order him into military custody; 'superior officer' includes a JCO, warrant officer and NCO and, for persons placed under their orders, certain Navy and Air Force ranks. The definition is inclusive.")
ch("AC-07", "R14", note="The extended meaning of provost-marshal (section 107(4)) and the manual's advice on arrest of JCOs were not extracted.",
   statement="A provost-marshal may arrest and detain for trial a person subject to the Act who commits, or is charged with, an offence; but an officer may be arrested only on the order of another officer.",
   authority=[{"src": "AA", "provision": "s.107", "quote": "arrest and detain for trial any person subject to this Act who commits, or is charged with, an offence"},
              {"src": "AA", "provision": "s.107", "quote": "Provided that no officer shall be so arrested or detained otherwise than on the order of another officer."}])
new("R15", id="AC-49", kind="EXCEPTION", modality="INTERPRETS", modality_basis="STATUTE", manual=["mml:ar:r27:n2"], verdict="FOLLOWS_FROM_STATUTE_TEXT", open_question="OQ-AC-13",
    statement="The active-service exception is written into section 103 and rule 27 only. Sections 102 and 50 as held contain no such exception, so the forty-eight hour duties run on active service too. Whether a person is on active service can depend on a declaration under section 9.",
    authority=[{"src": "AA", "provision": "s.103", "quote": "and as is not on active service"}, {"src": "AR", "provision": "r.27", "quote": "who is not on active service"}],
    note="Sections 3(i) and 9 and any current notifications were not examined.")
ch("AC-32", "R16", note="Manual note says 'custody' and 'petition'; the rule says 'under arrest' and 'application'. " + NOT_INDEP,
   statement="An accused kept under arrest longer than forty-eight days without being brought to trial, or not given full liberty to prepare his defence, has the right to apply to the Deputy or Assistant Judge Advocate General of the command he is in. Rule 33 is among the rules a convening officer or senior officer on the spot may suspend by signed declaration for military exigencies or necessities of discipline.",
   authority=[{"src": "AR", "provision": "r.33", "quote": "The accused person shall have the right to address an application to the Deputy or"},
              {"src": "AR", "provision": "r.36", "quote": "render it impossible or inexpedient to observe any of the rules 23, 24, 33 and 34"}])
for cid in ("AC-24", "AC-26", "AC-18"):
    ch(cid, "R17", note=NOT_INDEP)
ch("AC-20", "R18", statement=C["AC-20"]["statement"].replace("the total may not pass three months on that sanction", "he may sanction further custody for a specific period, extendable, up to three months in all"),
   note="The manual's notes on rule 27 and the notes printed in the held text differ: see the difference table in the pilot report.")
new("R19", id="AC-50", kind="POWER", modality="MAY", modality_basis="CUSTOM_OR_UNAUTHENTICATED_REGULATION", manual=["mml:p1:chIII:para9"], verdict="REGULATION_NOT_HELD", authority=[], open_question="OQ-AC-14",
    statement="An officer whose conduct is impugned, or who is charged before a civil criminal court, may be suspended from duty and is then under the same restrictions as open arrest.")
new("R20", id="AC-51", kind="DEFINITION", modality="INTERPRETS", modality_basis="MANUAL_COMMENTARY", manual=["mml:aa:s101:n3"], verdict="MANUAL_INTERPRETATION_STATUTE_SILENT", authority=[], open_question="OQ-AC-3",
    statement="In section 101 'military custody' is confined to custody of persons charged with offences; it does not cover custody while undergoing sentence.")

# ---- LOW
ch("AC-14", "R21", source_modality="MUST (the manual calls it a duty)",
   note="Assessed as SHOULD because the cited provisions do not support a duty to report every arrest. The High Court's quotation of Regulation 392(b) is a lead. The section 50(b) written account is a different document, to the custodian.")
ch("AC-08", "R22", manual=["mml:aa:s102:text", "mml:aa:s102:n1", "mml:aa:s102:n2"],
   statement="The commanding officer must see that a person under his command who is charged with an offence is not kept in custody for more than forty-eight hours after the committal is reported to him without the charge being investigated, unless investigation within that time seems to him impracticable having regard to the public service.",
   note="Part I para 10 adds 'without unnecessary delay', words not in the section, and states the duty as one to begin investigation (AC-09). The manual notes the sub-section applies to officers as well as other ranks.")
ch("AC-21", "R25", verdict="CONFIRMED_BY_RULE_TEXT_AND_JUDGMENT_VERSION_UNRESOLVED", note="The judgment applies the rule as it stood in 1989.",
   judicial=[{"src": "BS", "line": 635, "quote": "the pre-trial detention of the appellant for a period beyond three months", "effect": "APPLIES"},
             {"src": "BS", "line": 637, "quote": "27(3)(ii) of the Rules was illegal", "effect": "APPLIES"}])
ch("AC-22", "R26", statement="As at the dated instruments printed (1987 order; 1998 letter), the officers authorised to sanction custody beyond two months, up to the three-month limit, were the General Officers Commanding-in-Chief of the commands, including for officers and JCOs. Current status unknown.")
ch("AC-27", "R27", statement="Illegal pre-trial custody does not by itself invalidate a validly convened court-martial, its jurisdiction, the conviction or the sentence.",
   note="The Court stressed that the court-martial was validly convened and its proceedings complied with the Act and Rules, and that no bad faith was alleged. Custody conditions that impair preparation of the defence are a separate matter (rule 33).")
ch("AC-28", "R28", statement="The Supreme Court, or a High Court in writ jurisdiction, may award compensation against the State for illegal pre-trial military custody as a breach of personal liberty under Article 21. In the decided case negligence sufficed; no bad faith was shown.",
   judicial=[{"src": "BS", "line": 810, "quote": "appellant shall be entitled to a sum of Rs. 30,000 as compensation for his", "effect": "HOLDS"},
             {"src": "BS", "line": 812, "quote": "illegal pre-trial detention and we make an order accordingly", "effect": "HOLDS"}])
ch("AC-29", "R29", statement="Unnecessarily keeping a person in arrest or confinement without bringing him to trial, or failing to bring his case before the proper authority for investigation, is an offence triable by court-martial, punishable with imprisonment up to two years or less punishment.",
   authority=[{"src": "AA", "provision": "s.50", "quote": "unnecessarily detains a person in arrest or confinement without bringing him to trial, or fails to bring his case before the proper authority for investigation"},
              {"src": "AA", "provision": "s.50", "quote": "be liable to suffer imprisonment for a term which may extend to two years"}])
ch("AC-38", "R30", note="Commencement date of Act 37 of 1992 not established here. The Court relied on Ajmer Singh (1987) for the point that section 428 CrPC does not apply; that decision was not read.",
   statement="Time spent in civil or military custody during investigation, inquiry or trial of the same case, before the date of the sentence, is set off against a court-martial sentence of imprisonment (other than imprisonment in default of fine). The provision was inserted in 1992 and did not benefit a person sentenced before it came into force.")

D["open_questions"].update({
    "OQ-AC-11": "The Act says the eight-day reports continue until a court-martial 'is assembled'; rule 27(1) says until one 'is ordered to assemble'. After a convening order and before assembly, are reports still required by the Act?",
    "OQ-AC-12": "Part I para 1 summarises ss.104 and 105 differently from the Act (permission instead of duty; magistrate step omitted). Confirm the Act controls and whether current practice instructions add anything.",
    "OQ-AC-13": "Which section 9 declarations of active service are currently in force? The eight-day reports and rule 27(3) sanctions turn on this.",
    "OQ-AC-14": "Does suspension from duty with open-arrest restrictions count as military custody for ss.102 and 103, rule 27 and s.169A?"})
D["open_questions"]["OQ-AC-4"] += " Para 10 also cites rule 27(1) for the 48-hour report. Lead: the Delhi High Court's quotation of Regulation 392(b)."
D["open_questions"]["OQ-AC-5"] += " The held text's note 4 on rule 27 is garbled and omits the Chief of the Army Staff: a defect in the held document to be checked against the source PDF."
D["revision_log"] = log
json.dump(D, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("candidates", len(D["candidates"]), "changes", len(log))
