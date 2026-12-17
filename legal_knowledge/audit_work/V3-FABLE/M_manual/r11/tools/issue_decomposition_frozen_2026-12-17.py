"""Deterministic issue decomposition for military-law questions (research; Fable).
No provision numbers anywhere in this file. A concept maps ordinary wording (trigger regex)
to the statute's own vocabulary for that legal category (expansion terms)."""
import re
norm = lambda s: ' '.join(re.sub(r'[^a-z0-9 ]', ' ', (s or '').lower().replace('-', ' ').replace('’', "'").replace("'", '')).split())

# facet -> list of (concept, trigger regex on normalised question, expansion terms)
F = {
 'offence': [
  ('absence', r'\b(late|overstay\w*|did not (return|report|come back|rejoin)|failed to (return|rejoin|report)|absent\w*|not (come|returned|reported) back|awol|without leave|without permission|gone missing|went missing|stayed away)\b', 'absence without leave absents himself overstays leave sufficient cause'),
  ('desertion', r'\b(ran away|run away|running away|runs away|desert\w*|never (to )?return|no intention of (coming|returning)|abscond\w*|gone for (\w+ )?(months|years)|has been gone)\b', 'desertion deserts attempts to desert aiding'),
  ('disobedience', r'\b(refus\w+ (to|an order|orders|point blank)|flatly refused|disobey\w*|disobedien\w*|would not (obey|go|do|carry)|ignored (an |the |his )?orders?|did not carry out|defied)\b', 'disobedience lawful command superior officer wilful defiance'),
  ('violence_superior', r'\b(hit|struck|slapp\w+|punch\w+|assault\w+|attack\w+|beat|pushed|manhandl\w+|threaten\w*|abus\w+|insult\w+|shouted at|swore at)\b.*\b(officer|jco|superior|commander|major|captain|colonel|subedar|senior|adjutant|co)\b', 'striking threatening superior officer criminal force assaults insubordinate language'),
  ('ill_treatment', r'\b(hit|struck|slapp\w+|beat\w*|ill ?treat\w*|bull\w+|rag\w+|humiliat\w+|kick\w+|punish\w+ unofficially)\b.*\b(recruits?|subordinates?|juniors?|sepoys?|jawans?|men under|trainees?)\b', 'ill treating subordinate criminal force'),
  ('intoxication', r'\b(drunk\w*|intoxicat\w+|liquor|alcohol|under the influence|drinking)\b', 'intoxication'),
  ('sentry_guard', r'\b(sentry|guard duty|on guard|picquet|asleep|sleeping|left his post|left the post|patrol|watchword|password)\b', 'sentry sleeps upon his post leaves guard picquet patrol without orders'),
  ('enemy', r'\b(enemy|prisoner of war|taken prisoner|captured|surrender\w*|coward\w*|abandon\w+|white flag|spy\w*|passing information)\b', 'offences in relation to the enemy prisoner want of due precaution shamefully abandons treacherously intelligence'),
  ('mutiny', r'\b(mutin\w+|collective\w* refus\w+|group of (men|soldiers|jawans) refus\w+|incit\w+|whole (platoon|company) refus\w+|sit down strike)\b', 'mutiny joins excites conspires suppress'),
  ('property_theft', r'\b(stole|stolen|steal\w*|theft|sold|selling|misappropriat\w+|pocketed|embezzl\w+|kept the money|siphon\w+|pilfer\w+|missing (stores|money|funds|cash|rations)|took (money|stores|rations|fuel)|diverted)\b', 'offences in respect of property theft dishonestly misappropriates criminal breach of trust receives government property'),
  ('equipment', r'\b(lost|loss of|losing|misplaced|damag\w+|broke|destroy\w+|smash\w+|burnt|pawned|sold)\b.*\b(rifle|weapon|kit|equipment|uniform|clothing|stores|vehicle|property|arms|ammunition|identity card|medals?|windows?|animal|mule|horse)\b', 'making away with equipment loses by neglect destroys injures property arms clothing'),
  ('extortion', r'\b(extort\w+|forced .* to (pay|hand)|demand\w+ money|protection money|took (money|rations|goods) from (the )?(shopkeepers?|civilians?|villagers?|locals?)|frighten\w+)\b', 'extortion exacts money provisions without proper authority'),
  ('false_document', r'\b(fals\w+|forg\w+|fake\w*|tamper\w+|alter\w+|changed|fudg\w+|doctor\w+|backdated?|blank)\b.*\b(records?|registers?|documents?|certificates?|entry|entries|returns?|reports?|claims?|bills?|signature|ledger|muster|vouchers?)\b', 'falsifying official documents false declaration false statement alters signing in blank'),
  ('false_accusation', r'\b(false (complaint|accusation|allegation|charge)|knew (it )?(was|to be) (untrue|false)|malicious\w* complain\w*|made up (a |the )?(complaint|story))\b', 'false accusations false statement complaint'),
  ('unbecoming', r'\b(officer|major|captain|colonel|lieutenant)\b.*\b(cheat\w+|cheque|affair|misbehav\w+|scandal\w*|indecen\w+|dishonourabl\w+|debts?|borrow\w+|brawl|gambl\w+)\b', 'unbecoming conduct officer position character expected'),
  ('disgraceful', r'\b(malinger\w+|pretend\w+ (to be )?(ill|sick)|feign\w+|faked (an )?(illness|injury)|self inflicted|injur\w+ himself|shot himself|cut himself|indecent|unnatural|cruel\w*)\b', 'disgraceful conduct malingers feigns disease infirmity hurt himself unfit for service'),
  ('good_order', r'\b(misconduct|misbehav\w+|indisciplin\w+|improper\w*|no (specific|named) offence|does not fit|fits no|unruly|quarrel\w*|brawl\w*|fight\w*)\b', 'violation of good order and discipline act prejudicial'),
  ('misc', r'\b(suicide|kill himself|take his own life|bribe\w*|gratification|religio\w+|place of worship|carrying (a )?(weapon|rifle) (in|to) (the )?(town|bazaar|market))\b', 'miscellaneous offences attempts to commit suicide gratification religion offensive weapon'),
  ('pay_detention', r'\b(kept back|withheld|held back|did not (hand over|pay out|give)|pocketed)\b.*\b(pay|salary|wages)\b|\b(pay|salary|wages)\b.*\b(kept (it )?back|withheld|not hand\w* (it )?over)\b', 'unlawful detention of pay'),
  ('attempt', r'\b(tried to|attempt\w+|was about to|caught before)\b', 'attempt to commit offence'),
  ('abetment', r'\b(helped|encourag\w+|instigat\w+|urged|planned with|abet\w*|put him up to|egged)\b', 'abetment of offences abets committed not committed'),
  ('enrol_offence', r'\b(false (name|answers?|information|particulars|age)|hid|conceal\w+|lied|new name|second time|another regiment|another unit)\b.*\b(enrol\w+|recruit\w+|joining|joined|rejoin\w+)\b|\b(enrol\w+|recruit\w+|joining|joined)\b.*\b(false|hid|conceal\w+|lied|new name|without (his )?discharge)\b', 'fraudulent enrolment false answers on enrolment'),
  ('escape', r'\b(escap\w+|broke out|ran (away |off )?from (the )?(quarter guard|custody|cell|escort|guard room)|gave (the )?escort the slip)\b', 'escape from custody lawful custody'),
  ('custody_irregular', r'\b(let (him|the prisoner|them) go|allowed .* to escape|released (him )?without|failed to report (the )?arrest|kept (him )?locked up without)\b', 'permitting escape of person in custody irregularity in connection with arrest or confinement'),
  ('court_offences', r'\b(lied (to|before) the court|false evidence|perjur\w+|refus\w+ to (answer|attend|be sworn|testify)|disrupt\w+ the (court|trial)|contempt|did not turn up as a witness)\b', 'offences relating to courts martial false evidence contempt summoned witness'),
  ('restrictions', r'\b(politic\w+|press|newspaper|media|article|blog|social media|trade union|union|association|rally|demonstration|strike|speech|lecture|election|candidate|interview)\b', 'political non military activities communications to the press lectures unauthorised organisation'),
 ],
 'jurisdiction': [
  ('civil_offence', r'\b(murder\w*|kill\w+|rape\w*|civilians?|police|fir|magistrate|civil court|criminal court|road accident|hit and run|molest\w+|dowry|outside the unit|while on leave)\b', 'civil offences criminal court and court martial choice jurisdiction magistrate successive trials'),
  ('limitation', r'\b(\d+ (years?|months?) (ago|later|back|after|earlier)|(years?|months?) (ago|later|after|back)|came to light|comes to light|come to light|came out|now come out|discovered (only )?(now|later|recently)|long (ago|time)|old (case|offence|matter)|too late|time limit|still be tried|in (19|20)\d\d\b.*\b(now|today|this year))\b', 'period of limitation for trial three years knowledge'),
  ('ceased_subject', r'\b(left the (service|army)|has (since )?retired|retired|discharged|no longer (serving|in service|in the army)|ex ?service\w*|after (his )?(release|retirement|discharge))\b', 'liability of offender who ceases to be subject to act'),
  ('persons_subject', r'\b(civilian (employee|clerk|contractor|porter)|follower|camp follower|attached (from|to)|navy|air force|territorial army|reservist|deputation|cadet)\b', 'persons subject to act special provision attached naval air force'),
  ('second_trial', r'\b(already (been )?(tried|punished|dealt with)|tried (once|twice|again)|second time|punished twice|again for the same)\b', 'prohibition of second trial plea in bar'),
  ('scm', r'\b(summary court ?martial|scm|co sitting alone|tried by (his|the) (own )?co)\b', 'summary court martial powers proceedings officer holding trial'),
 ],
 'authority': [
  ('summary_punishment', r'\b(punish\w* (him|them|the (man|sepoy|soldier|jawan|havildar|naik))? ?(himself|summarily|on the spot|at (the )?orderly room|without (a |any )?(trial|court ?martial))|summarily|summary (punishment|disposal|award)\w*|reprimand\w*|without sending (him )?for trial|extra (duties|guards)|confinement to (the )?lines|days (of )?(detention|imprisonment|rigorous|rl|pay fine)|minor punishments?)\b', 'punishment otherwise than by court martial summary minor punishments commanding officer limit'),
  ('summary_punishment_senior', r'\b(officer|major|captain|colonel|lieutenant|jco|subedar|naib|warrant officer)\b.*\b(punish\w*|reprimand\w*|summar\w+|forfeit\w+|seniority|censure\w*)\b', 'punishment of officers junior commissioned officers warrant officers brigade commanders forfeiture of seniority severe reprimand transmission of proceedings'),
  ('convening', r'\b(conven\w+|order(ed|ing|s)? (a |the )?(court ?martial|trial)|who can (order|set up|assemble|constitute)|set up (a |the )?court|assemble (a |the )?court)\b', 'power to convene general district summary general court martial warrant convening officer'),
  ('confirmation', r'\b(confirm\w+|approv\w+ (of )?the (finding|sentence|verdict)|sent up|goes up|go up|higher authority (must|has to))\b', 'confirmation of finding and sentence power to confirm confirming authority'),
  ('discharge', r'\b(discharg\w+|dismiss\w+|remov\w+ from (the )?service|terminat\w+|sent (out|home)|get rid of|sack\w*|thrown out|compulsor\w+ retir\w+|release\w* from (the )?service|not wanted|unsuitable|weed\w* out)\b', 'dismissal removal discharge termination of service authority competent show cause'),
  ('reduction', r'\b(reduc\w+ (in|to (the )?)rank\w*|demot\w+|revert\w+|stripped of (his )?rank|lose his rank|reduced)\b', 'reduction to ranks lower grade dismissal removal reduction'),
  ('prescribed', r'\b(who (decides|is competent|has (the )?power|can|may|must|signs?|orders?|approves?)|which (officer|authority)|competent authority|whose (job|decision))\b', 'prescribed officer authority power'),
 ],
 'procedure': [
  ('arrest_custody', r'\b(arrest\w*|custody|locked up|quarter guard|guard room|confin\w+|detain\w+|detention|held for|under guard|close arrest|open arrest)\b', 'arrest custody of offenders duty of commanding officer investigation forty eight hours report delay'),
  ('hearing_charge', r'\b(charges? (was|is|were|are)? ?(first )?(brought|heard|read|put)|heard the charge|brought before (him|the co)|orderly room|tentative charge|look\w* into the (case|charge|matter)|investigat\w+)\b', 'hearing of charge investigation commanding officer dismiss remand'),
  ('summary_evidence', r'\b(summary of evidence|evidence (to be |is |was |be )?(recorded|written|taken)( down)?( in writing)? before|statements? (of|from) (the )?witnesses (were |was |are )?(recorded|taken|written)|written record of (the )?evidence)\b', 'procedure for taking down summary of evidence writing cross examine accused statement'),
  ('elect_trial', r'\b(choose|opt\w*|elect\w*|ask\w* for|demand\w*|insist\w* on|prefer\w*)\b.*\b(court ?martial|trial)\b', 'option right to elect trial by court martial'),
  ('charge_sheet', r'\b(charge ?sheet|paper (listing|setting out|with) the (charges|accusations)|fram\w+ (of |the )?charges?|wording of the charge|mistake in the charge|amend\w* the charge|charges? (is|are|was|were) (wrong\w*|defective|vague))\b', 'charge sheet charges framing contents signature amendment validity'),
  ('preparation_defence', r'\b(time to prepare|prepare (his|the) defence|papers? (given|handed|supplied) to (the )?accused|before (the |his )?trial (he|the accused) (must|should|is to) (get|be given)|copy of (the )?(charge|evidence)|warn\w+ for trial|notice of trial)\b', 'rights of accused to prepare defence warning for trial copy of summary of evidence charge sheet'),
  ('composition', r'\b(members?|how many officers|sit on|composition|presiding officer|junior to (the )?accused|same unit|rank of (the )?members)\b', 'composition of court martial members eligibility ineligibility disqualification presiding officer'),
  ('challenge', r'\b(object\w* to (a |the |any )?(member|officer on the court)|challeng\w+ (a |the )?member|bias\w*|prejudiced|personal (grudge|interest))\b', 'challenge objection by accused to members'),
  ('pleas', r'\b(no (power|jurisdiction|right|authority) to try|plead\w*|plea|admit\w*|confess\w* (at|before) the (court|trial)|nothing (for him )?to answer|no case)\b', 'special plea to jurisdiction general plea guilty not guilty plea in bar no case procedure'),
  ('defence_counsel', r'\b(lawyers?|counsel|advocates?|defending officer|friend of (the )?accused|defend himself|represent\w+|legal help)\b', 'defending officer counsel friend of accused'),
  ('witness_evidence', r'\b(witness\w*|testif\w+|documents? produced|confession|oath|sworn|affirm\w*|cross examin\w+|evidence (act|given|taken)|hearsay|expert)\b', 'witnesses summoning oath affirmation rules of evidence examination cross examination'),
  ('judge_advocate', r'\b(judge advocate|ja|legal adviser to the court)\b', 'judge advocate appointment powers duties summing up disqualification'),
  ('voting', r'\b(vote\w*|majority|opinions? of (the )?members|split|divided|equally|how is (it|the result) decided|order (do|in which) they (speak|give))\b', 'decisions of courts martial majority of votes opinions members junior'),
  ('finding_sentence', r'\b(verdict|finding\w*|found (him )?(guilty|not guilty)|sentenc\w+|acquit\w+|convict\w+|maximum|heaviest|how (long|much|heavy)|what (punishment|can he get|is the most))\b', 'finding sentence punishments awardable by courts martial powers of general district summary court martial announcement'),
  ('revision', r'\b(revis\w+|reconsider\w*|sent back|sends? (it|the case) back|change its mind|second look|enhance\w*)\b', 'revision of finding or sentence'),
  ('promulgation', r'\b(promulgat\w+|announc\w+|told (of )?the (result|verdict|sentence|finding)|(result|verdict|sentence|finding) (is |was |be )?told|read out|informed of the (result|sentence))\b', 'promulgation announcement of finding sentence'),
  ('open_court', r'\b(open to (the )?public|public|spectators?|closed court|in camera|behind closed doors|reporters? (present|attend))\b', 'courts martial to be public sitting in closed court'),
  ('joint_trial', r'\b(together|jointly|both (men|of them)|co accused|(two|three|four|several) (men|soldiers|sepoys|jawans|of them)|tried alone|separate(ly)?)\b', 'joint trial of several accused persons separate trial'),
  ('adjourn_absence', r'\b(adjourn\w*|postpon\w+|member (was|fell|is|became) (absent|ill|away|sick)|away (while|during)|accused (fell|is|became) (seriously )?ill|falls (seriously )?ill|died during|too few (officers|members))\b', 'adjournment absence of member death illness of accused view'),
  ('unsound_mind', r'\b(unsound mind|insan\w+|mental\w*|mad|lunatic|psychiatric|cannot (follow|understand) (the |what)|not in his senses)\b', 'lunacy of accused unsoundness of mind incapable of making defence finding of insanity custody'),
  ('court_of_inquiry', r'\b(court of inquiry|c of i|coi|inquiry|enquiry|inquest|blamed (him|an officer|a jco)|reputation|character)\b', 'court of inquiry assembly procedure character military reputation affected evidence not admissible'),
  ('arms_loss', r'\b(rifles?|weapons?|arms|ammunition|pistols?)\b.*\b(lost|missing|stolen)\b|\b(lost|missing|stolen|loss of)\b.*\b(rifles?|weapons?|arms|ammunition|pistols?)\b', 'losses thefts of arms court of inquiry collective fines'),
  ('absence_inquiry', r'\b(absent|missing|gone|away)\b.*\b(\d+ (days|weeks|months)|a month|for (weeks|months)|thirty days|month)\b', 'inquiry into absence without leave court of inquiry thirty days declaration deserter'),
  ('proceedings_record', r'\b(copy of the proceedings|record of (the |his )?trial|proceedings (were |was |are )?lost|record (was |is )?lost|preserv\w+|how long .* kept)\b', 'proceedings preservation right to copy loss of proceedings'),
  ('trial_property', r'\b(seized|recovered|exhibits?|produced at (the |a )?trial|case property|stolen (stores|goods|property) (were|was) (recovered|produced))\b', 'order for custody and disposal of property pending trial regarding which offence committed'),
 ],
 'consequence': [
  ('pay', r'\b(pay|salary|wages|deduct\w+|recover\w+ (the )?(cost|money|loss|amount)|stoppage\w*|forfeit\w+|fined?|cost of)\b', 'deductions from pay and allowances penal deductions forfeiture stoppages limit'),
  ('execution', r'\b(prison|jail|warrants?|serv\w+ (his|the) sentence|military custody|civil prison|execut\w+|hang\w*|carried out|where (will|does) he)\b', 'execution of sentence imprisonment commencement committal warrant military prison'),
  ('deceased', r'\b(died|dead|death of|deceased|killed in|estate|belongings|personal effects|next of kin)\b', 'property of deceased persons deserters persons of unsound mind disposal'),
  ('enrolment', r'\b(enrol\w+|recruit\w+|join\w* the army|taken into the army|attest\w+|aliens?|foreign\w*|not (an )?indian|citizens?|women|female|joining papers|drawn pay)\b', 'enrolment eligibility attestation enrolling officer validity of enrolment aliens females'),
  ('privileges', r'\b(debts?|decree|loans?|attach\w+|creditors?|civil suit|land case|court case at home|litigation|toll\w*|bank)\b', 'service privileges immunity from attachment arrest for debt priority litigation'),
 ],
 'remedy': [
  ('petition', r'\b(appeal\w*|petition\w*|unjust|unfair|set aside|redress|complain\w*|wronged|grievance|what can he do|remed\w+|review\w*|challenge (it|the)|get it (looked at|changed|cancelled)|quash\w*|annul\w*)\b', 'remedy against order finding sentence of court martial petition aggrieved complaint redress annulment review of proceedings'),
  ('pardon', r'\b(pardon\w*|remission|remit\w*|mitigat\w+|commut\w+|suspend\w* (the |his )?sentence|reduce the sentence|mercy|lenien\w+|let off|harsh\w*|hard on|too severe)\b', 'pardon remission mitigation commutation suspension of sentence recommendation to mercy'),
 ],
}
RANK = [
 (r'\b(officers?|majors?|captains?|colonels?|lieutenants?|brigadiers?|generals?)\b', 'officer'),
 (r'\b(jcos?|subedars?|naib|risaldars?|warrant officers?)\b', 'junior commissioned officer warrant officer'),
 (r'\b(ncos?|havildars?|naiks?|lance)\b', 'non commissioned officer'),
 (r'\b(sepoys?|jawans?|soldiers?|recruits?|riflem[ae]n|sappers?|gunners?|signalm[ae]n|clerks?|storem[ae]n|drivers?)\b', 'person other than officer'),
]
ACTIVE = r'\b(active service|operations?|field area|war|deployed|counter insurgency|front|forward area|line of control)\b'
RANK_FACETS = {'authority'}     # rank words are added only to authority queries
MISSING = [  # (facet needing the fact, test that the fact is absent, what to ask)
 ('rank', lambda q, hit: not any(re.search(p, q) for p, _ in RANK) and ('authority' in hit or 'offence' in hit), 'rank or status of the person (officer, JCO, NCO, other rank, civilian subject to the Act)'),
 ('date', lambda q, hit: 'limitation' in hit['concepts'] and not re.search(r'\b(19|20)\d\d\b|\d+ (years?|months?)', q), 'date of the act, and date it became known to the authority'),
 ('active_service', lambda q, hit: 'offence' in hit and not re.search(ACTIVE, q), 'whether the person was on active service at the time'),
 ('how_awarded', lambda q, hit: 'petition' in hit['concepts'] and not re.search(r'court ?martial|summar\w+|scm|trial|tried', q), 'how the punishment or order was made (summary award, court-martial, administrative order)'),
 ('stage', lambda q, hit: 'procedure' in hit and not re.search(r'before|after|during|halfway|once|when|at the', q), 'the stage the case has reached'),
]

def decompose(question):
    """-> dict(issues=[(facet, concept, query)], missing=[...]). Deterministic."""
    q = norm(question)
    rank = ' '.join(t for p, t in RANK if re.search(p, q))
    active = ' active service' if re.search(ACTIVE, q) else ''
    issues = []
    for facet, cs in F.items():
        for name, trig, exp in cs:
            if re.search(trig, q):
                query = exp + ((' ' + rank) if facet in RANK_FACETS and rank else '') + (active if facet == 'offence' else '')
                issues.append((facet, name, query))
    hit = {f for f, _, _ in issues}
    hitd = {f: True for f in hit}; hitd['concepts'] = {c for _, c, _ in issues}
    class H(dict):
        def __contains__(self, k): return dict.__contains__(self, k)
    h = H(hitd)
    missing = [(k, ask) for k, test, ask in MISSING if test(q, h)]
    return {'issues': issues, 'missing': missing}
