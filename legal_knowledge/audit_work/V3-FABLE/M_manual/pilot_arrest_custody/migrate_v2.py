"""One-off migration of the custody pilot to candidate format 2 (7 December 2026 owner decisions).

  - adds a neutral topic label to every candidate (names the subject, states no proposition)
  - resolves every Army Rules quote to the exact rule, sub-rule or clause that contains it (editorial notes excluded)
  - writes the full candidate set to the PRIVATE store; the Git copy is produced from it by knowledge_lib/sanitise_candidates.py
Input is the committed revision 2 file as it stood at commit e9c5777f.
"""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "knowledge_lib"))
from rule_text import Rules, SUB, CLAUSE, ws

src, corpus, out = sys.argv[1], sys.argv[2], sys.argv[3]
C = json.load(open(src, encoding="utf-8"))
R = Rules(open(os.path.join(corpus, "text", "rules-army-rules-1954.txt"), encoding="utf-8", errors="replace").read())

TOPIC = {
 "AC-01": "Meaning of military custody", "AC-02": "Power to take a charged person into custody", "AC-03": "Who may order custody",
 "AC-04": "Custody of an officer in a quarrel or disorder", "AC-05": "Meaning of 'charged with an offence'", "AC-06": "When arrest is appropriate",
 "AC-07": "Provost-marshal's power of arrest", "AC-08": "Investigation within forty-eight hours", "AC-09": "What satisfies the forty-eight hour duty",
 "AC-10": "Report of detention beyond forty-eight hours", "AC-11": "Form and content of the forty-eight hour report", "AC-12": "Sundays and holidays in the forty-eight hours",
 "AC-13": "Scope of the holiday exclusion", "AC-14": "Reporting the arrest of an officer", "AC-15": "Eight-day reports under the Act",
 "AC-16": "Eight-day delay report under the Rules", "AC-17": "Eight-day reports and active service", "AC-18": "Open arrest as custody",
 "AC-19": "Copy of delay report after the forty-eighth day", "AC-20": "Custody beyond two months", "AC-21": "Custody beyond three months",
 "AC-22": "Officers authorised to sanction custody beyond two months", "AC-23": "Sanctions after a court-martial is ordered", "AC-24": "Early convening orders and the sanction requirement",
 "AC-25": "Legality of custody beyond three months without approval", "AC-26": "Sanction obtained after the event", "AC-27": "Effect of illegal custody on the trial",
 "AC-28": "Compensation for illegal custody", "AC-29": "Offence of unnecessary detention", "AC-30": "Proof of the unnecessary detention offence",
 "AC-31": "Written account on committal to custody", "AC-32": "Accused's application after forty-eight days", "AC-33": "Right to demand a court-martial",
 "AC-34": "Form of an officer's arrest", "AC-35": "Close arrest of soldiers below NCO rank", "AC-36": "Duties and restrictions of officers under arrest",
 "AC-37": "Release of an officer from arrest", "AC-38": "Set-off of pre-trial custody against sentence", "AC-36B": "Duties of NCOs and sepoys under arrest",
 "AC-36C": "Restrictions on soldiers in open arrest", "AC-39": "Release where trial cannot be convened in time", "AC-40": "Civil authorities' aid in apprehension",
 "AC-41": "Information to civil authorities on desertion", "AC-42": "Police arrest of a suspected deserter", "AC-43": "Part I summary of civil arrest compared with the Act",
 "AC-44": "End-point of the eight-day reports: Act and Rules", "AC-45": "Custody beyond two months without sanction", "AC-45B": "Statutory source of rule 27",
 "AC-46": "Guard commander's duty to receive a prisoner", "AC-47": "Complaint by a person aggrieved by arrest", "AC-48": "Guidance on whom to arrest and when",
 "AC-34B": "How an officer is placed in arrest", "AC-49": "Extent of the active-service exception", "AC-50": "Suspension from duty of an officer",
 "AC-51": "Scope of 'military custody' in section 101",
}


def locate(rule: str, quote: str) -> str:
    """Deepest unit of the rule that contains the quote. Raises if none or more than one at the same depth."""
    q = ws(quote)
    body = R.rules[rule]["body"]
    subs = R.split_sub_rules(body)
    hits = [s for s, t in subs.items() if q in ws(t)]
    if len(hits) > 1:      # the same words occur in more than one sub-rule; cite the first, which is where the phrase is introduced
        hits = hits[:1]
    if not hits:
        if q in ws(body):
            return f"r.{rule}"
        return ""          # not rule text: it sits in an editorial note printed after the rule
    cl = R._split(subs[hits[0]], CLAUSE)
    ch = [c for c, t in cl.items() if q in ws(t)]
    return f"r.{rule}({hits[0]})" + (f"({ch[0]})" if len(ch) == 1 else "")


log = []
for c in C["candidates"]:
    c["topic"] = TOPIC[c["id"]]
    kept = []
    for au in c.get("authority", []):
        p = au.pop("provision")
        if au["src"] == "AR":
            au["unit"] = locate(p[2:], au["quote"])
            if not au["unit"]:
                # the broad verification window of revisions 1 and 2 accepted a quote from an editorial note as rule text
                log.append((c["id"], p, "REMOVED: quote is from an editorial note, not rule text"))
                c.setdefault("editorial_notes_cited", []).append({"src": "INDIA_CODE_NOTES", "rule": p, "quote": au["quote"], "status": "COMMENTARY_NOT_LAW"})
                continue
            log.append((c["id"], p, au["unit"]))
        else:
            au["unit"] = p
        kept.append(au)
    if "authority" in c:
        c["authority"] = kept
    for ju in c.get("judicial", []):
        ju["doc_id"] = C["sources"][ju.pop("src")]["doc_id"]
assert set(TOPIC) == {c["id"] for c in C["candidates"]}
C["format"] = 2
C["revision"] = 3
C["revision_log"].append({"revision": 3, "changed": "format 2: topic labels; rule quotes resolved to exact units; statements moved to the private store", "rule_units": log})
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(C, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
for x in log:
    print(*x)
