"""Authority signal, subject and force labels for every judgment, and a ranked provision-to-authority map over the
qualified pool. Read-only screening aids for retrieval ranking and display; they state no law.
Usage: python -I authority_signals.py <cache_root> <qualified_pool.jsonl> <isolated_ids.txt> <out_dir>"""
import sys, json, re, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
c = Cache(sys.argv[1]); out = Path(sys.argv[4]); out.mkdir(exist_ok=True)
P = {json.loads(l)["doc_id"]: json.loads(l) for l in open(sys.argv[2], encoding="utf-8")}
iso = {l.strip() for l in open(sys.argv[3], encoding="utf-8") if l.strip()}
PROC = [("WITHDRAWN", r"dismissed as withdrawn|(is|are|stands?) withdrawn|permission to withdraw|seeks? (leave|permission|liberty) to withdraw|not pressed"),
        ("INFRUCTUOUS", r"infructuous"), ("NON_PROSECUTION", r"non[- ]prosecution|dismissed in default|for want of prosecution"),
        ("RELEGATED", r"liberty to (approach|file|move|make a representation|represent)|treated as a representation|decide the representation|alternat(e|ive) remedy")]
CITE = re.compile(r"\b(AIR\s+\d{4}|\(\d{4}\)\s*\d+\s*SCC|\d{4}\s+INSC\s+\d+|\[\d{4}\]\s*\d+\s*SCR|\d{4}\s*\(\d+\)\s*SCC|SCC\s+OnLine|\d{4}:[A-Z]{3,5}:\d+)")
PROV = re.compile(r"\b(Section|Sec\.|Rule|Regulation|Article|Para(?:graph)?)\s+\d+[A-Z]?", re.I)
INTERIM = re.compile(r"\b(list (it |the matter |this matter |the case )?(on|for|before|again)|re-?notify|renotif|adjourned|put up (on|for)|next date|to come up on|issue notice|notice (is |be )?issued|file (a )?(reply|counter|rejoinder))\b", re.I)
SUBJ = {
 "posting_transfer": r"\b(posting|posted (to|at|out)|transfer(red)? (to|from|order)|movement order|compassionate posting|last[- ]leg posting|co-?location)",
 "discharge_for_civil_employment": r"\b(no objection certificate|NOC)\b.{0,200}\b(discharge|civil|employment|post)|discharge.{0,120}(civil (employment|post)|to join)",
 "pro_rata_pension": r"pro[- ]?rata pension",
 "disability_pension": r"disability (pension|element)|invalid(ed|ment|ation)? (out|pension)|invalid pension|attributable to|aggravated by",
 "family_pension": r"family pension",
 "service_pension_other": r"second service pension|condonation of (shortfall|deficiency)|one rank one pension|OROP|service pension",
 "premature_retirement_resignation": r"premature (retirement|release)|resignation of (his |her )?commission|resign(ation)? from (the )?(service|army|navy|air force)",
 "promotion_selection_board": r"selection board|promotion board|empanel(led|ment) for promotion|non-?empanelment|supersession|annual confidential report|\bACR\b|confidential report",
 "court_martial_discipline": r"court[- ]martial|summary (trial|court)|summary of evidence|court of inquiry|\bGCM\b|\bSCM\b|\bSGCM\b|reprimand|red ink entr",
 "dismissal_discharge_administrative": r"show cause notice.{0,200}(dismiss|discharg|terminat)|administrative(ly)? (action|discharg|terminat)|undesirable|discharged? (from service )?(under|as)|dismiss(ed|al) from service",
 "desertion_absence": r"desert(er|ion)|absent without leave|\bAWL\b|overstay(ed|ing|al) (of )?leave",
 "recruitment_enrolment_medical": r"recruitment|enrol(l)?ment|candidat(e|ure)|medical(ly)? unfit|review medical board|selection process",
 "permanent_commission": r"permanent commission|short service commission",
 "un_mission_deputation_secondment": r"united nations|\bUN (mission|peace)|deputation|secondment",
 "leave_accommodation_allowances": r"\b(annual|study|maternity|child care) leave|married accommodation|retention of (the )?(accommodation|quarter)|house rent allowance|allowance",
 "medical_reimbursement_echs": r"\bECHS\b|ex-?servicemen contributory health|medical reimbursement|reimbursement of (medical|hospital)",
 "ex_servicemen_resettlement": r"directorate general (of )?resettlement|\bDGR\b|ex-?servicem[ae]n (quota|category|reservation)|reserv(ed|ation) for ex-?servicem",
 "aft_jurisdiction_procedure": r"armed forces tribunal.{0,200}(jurisdiction|maintainab|section 14|section 15|appeal|leave to appeal)|section (30|31) of the (armed forces tribunal|AFT)|condonation of delay",
}
SUBJ = {k: re.compile(v, re.I | re.S) for k, v in SUBJ.items()}
FORCE = [(k, re.compile(v, re.I)) for k, v in [("ARMY", r"\barmy\b|army headquarters|chief of (the )?army staff|\bCOAS\b"), ("AIR_FORCE", r"air force|air headquarters|\bIAF\b|chief of (the )?air staff"),
         ("NAVY", r"\bnavy\b|naval|chief of (the )?naval staff"), ("CAPF", r"\b(CRPF|BSF|CISF|ITBP|SSB)\b|central reserve police|border security force|central industrial security|indo[- ]tibetan|sashastra seema|assam rifles"),
         ("COAST_GUARD", r"coast guard"), ("TERRITORIAL_ARMY", r"territorial army"), ("DSC", r"defence security corps")]]
A = {}
for p in sorted(c.index):
    if not (p.startswith("data/meta/") and p.endswith(".json")): continue
    d = p[len("data/meta/"):-5]; m = json.loads(c.read(p))
    if m.get("doc_type") not in ("judgment", "order") or not c.has(f"data/text/{d}.txt"): continue
    t = c.read(f"data/text/{d}.txt").decode("utf-8", "replace"); raw = re.sub(r"\s+", " ", t); flat = re.sub(r"\s+", " ", re.sub(r"\[\[page \d+\]\]", " ", t)); L = len(flat)
    tail = flat[-1800:] if L > 2500 else flat; proc = [k for k, rx in PROC if re.search(rx, tail, re.I)]
    cites = len(set(CITE.findall(flat))); provs = len(set(x.group(0).lower() for x in PROV.finditer(flat)))
    if L < 300: cls = "NO_USABLE_TEXT"
    elif L < 4000 and cites == 0 and provs <= 1: cls = "BARE_ORDER"
    elif L < 9000 and any(k in proc for k in ("WITHDRAWN", "INFRUCTUOUS", "NON_PROSECUTION")): cls = "PROCEDURAL_DISPOSAL"
    elif L < 9000: cls = "SHORT_ORDER"
    elif cites >= 2 or provs >= 4: cls = "REASONED_JUDGMENT"
    else: cls = "LONG_FEW_REFERENCES"
    interim = bool(INTERIM.search(raw[-1500:])) and L < 9000
    if interim and cls in ("BARE_ORDER", "SHORT_ORDER"): cls = "INTERIM_OR_LISTING_ORDER"
    hits = {k: len(rx.findall(raw)) for k, rx in SUBJ.items()}; hits = {k: v for k, v in hits.items() if v >= (1 if L < 9000 else 3)}
    A[d] = {"doc_id": d, "court": m.get("court") or m.get("issuing_authority"), "characters": L, "pages": len(re.findall(r"\[\[page \d+\]\]", t)), "distinct_citations": cites,
            "distinct_provision_refs": provs, "disposal_signals": proc, "authority_signal": cls, "interim_signal": interim,
            "subject_labels": [k for k, _ in sorted(hits.items(), key=lambda kv: -kv[1])][:4], "forces_mentioned": [k for k, rx in FORCE if rx.search(raw)]}
with open(out / "JUDGMENT_AUTHORITY_SIGNAL.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for d in sorted(A): f.write(json.dumps(A[d], sort_keys=True, ensure_ascii=True) + "\n")
NUMS = r"((?<!\d)\d{1,3}[A-Z]?(?![\dA-Za-z])(?:\s*\(\w{1,3}\))*)"; LIST = NUMS + r"(?:\s*(?:,|and|&|read\s+with|r/w|to)\s*" + NUMS + r")*"
PAT = [(a, b, re.compile(x)) for a, b, x in [("act-army-1950", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+Army\s+Act"), ("act-army-1950", "s", rf"Army\s+Act(?:,?\s*1950)?\s*,?\s*[Ss]ections?\s+({LIST})"),
       ("act-air-force-1950", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+Air\s+Force\s+Act"), ("act-navy-1957", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+Navy\s+Act"),
       ("act-armed-forces-tribunal-2007", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+(?:Armed\s+Forces\s+Tribunal|AFT)\s+Act"),
       ("rules-army-rules-1954", "r", rf"[Rr]ules?\s+({LIST})\s+of\s+the\s+Army\s+Rules"), ("rules-army-rules-1954", "r", rf"Army\s+Rule\s+({LIST})")]]
CUE = {k: re.compile(v, re.I) for k, v in {
 "QUALIFIES": r"\b(directory|not mandatory|substantial compliance|no prejudice|does not vitiate|not fatal|read down|harmonious|subject to|exception|proviso)\b",
 "STRICT": r"\b(mandatory|vitiat(es|ed)|non-?compliance|violation of|in breach of|illegal|void|nullity|without jurisdiction)\b",
 "VALIDITY": r"\b(ultra vires|unconstitutional|struck down|constitutional validity|intra vires|upheld the validity)\b",
 "NOT_APPLICABLE": r"\b(not applicable|has no application|does not apply|inapplicable|not attracted)\b",
 "PRECEDENT_TREATMENT": r"\b(overruled|per incuriam|distinguish(ed|able)|no longer good law|doubted|referred to a larger bench)\b"}.items()}
RANK = {"REASONED_JUDGMENT": 0, "LONG_FEW_REFERENCES": 1, "SHORT_ORDER": 2, "PROCEDURAL_DISPOSAL": 3, "BARE_ORDER": 4, "INTERIM_OR_LISTING_ORDER": 4, "NO_USABLE_TEXT": 5}
TIER = lambda d: "SUPREME_COURT" if d.startswith("sc-") else "HIGH_COURT" if d.startswith("hc-") else "AFT"
M = collections.defaultdict(dict)
for d in sorted(P):
    if d in iso or not d.startswith(("hc-", "sc-", "aft-")) or d not in A: continue
    flat = re.sub(r"\s+", " ", c.read(f"data/text/{d}.txt").decode("utf-8", "replace"))
    for doc, u, rx in PAT:
        for m in rx.finditer(flat):
            win = flat[max(0, m.start() - 250):m.end() + 350]; cues = [k for k, cr in CUE.items() if cr.search(win)]
            for n in re.findall(r"(?<![\d(])\d{1,3}[A-Z]?(?![\dA-Za-z)])", m.group(1)):
                if 0 < int(re.match(r"\d+", n).group()) <= 205:
                    e = M[f"{doc}#{u}{n}"].setdefault(d, {"mentions": 0, "cues": collections.Counter(), "first": m.start()}); e["mentions"] += 1; e["cues"].update(cues)
rows = []
for k, js in M.items():
    L = []
    for d, e in js.items():
        a = A[d]; role = "DISCUSSES" if e["mentions"] >= 3 and RANK[a["authority_signal"]] <= 1 else "REFERS" if RANK[a["authority_signal"]] <= 2 else "ORDER_ONLY"
        L.append({"doc_id": d, "original_sha256": P[d]["original_sha256"], "court_tier": TIER(d), "authority_signal": a["authority_signal"], "mentions": e["mentions"], "role": role,
                  "treatment_cues": dict(e["cues"]), "year": (re.search(r"-(\d{4})-", d) or [None, None])[1], "first_mention_char_offset": e["first"]})
    L.sort(key=lambda x: ({"DISCUSSES": 0, "REFERS": 1, "ORDER_ONLY": 2}[x["role"]], {"SUPREME_COURT": 0, "HIGH_COURT": 1, "AFT": 2}[x["court_tier"]], -x["mentions"], -(int(x["year"] or 0)), x["doc_id"]))
    rows.append({"provision_id": k, "quotable_judgments": len(L), "discussing": sum(x["role"] == "DISCUSSES" for x in L),
                 "supreme_court_discussing": sum(x["role"] == "DISCUSSES" and x["court_tier"] == "SUPREME_COURT" for x in L),
                 "with_qualifying_cue": sum("QUALIFIES" in x["treatment_cues"] or "NOT_APPLICABLE" in x["treatment_cues"] for x in L),
                 "with_strict_cue": sum("STRICT" in x["treatment_cues"] for x in L), "judgments": L[:40]})
rows.sort(key=lambda r: (-r["discussing"], -r["quotable_judgments"], r["provision_id"]))
with open(out / "PROVISION_AUTHORITY_MAP_RANKED.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in rows: f.write(json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n")
print(len(A), collections.Counter(a["authority_signal"] for a in A.values()), len(rows), sum(r["discussing"] > 0 for r in rows))
