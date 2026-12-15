"""Evidence state per provision on separate axes, so that a missing record is never read as 'no issue'.

Axes (each provision gets one value on every axis):
  instrument   INSTRUMENT_HELD_SPLIT | INSTRUMENT_HELD_UNSPLIT | INSTRUMENT_NOT_HELD
  record       RECORD_HELD | RECORD_MISSING | PROVISION_OMITTED_OR_REPEALED
  version      VERSION_HISTORY_ON_RECORD | VERSION_UNRESOLVED
  issue        P1_CONFLICT_RECORDED | ISSUE_RECORDED | NONE_RECORDED
  issue_basis  COMPARED_WITH_HELD_RECORD | NOT_COMPARABLE_NO_RECORD        (how far 'NONE_RECORDED' can be trusted)
  manual       ANNOTATED_WITH_NOTES | REPRODUCED_NO_NOTES | NOT_LOCATED
  part_one     CITED_IN_PART_I (historical commentary, predates 1993 rule amendments) | NOT_CITED
  judgments    MENTIONS_FOUND(n) | SEARCHED_NONE_FOUND | (pattern search; a lower bound, not a finding of absence of law)
  display      the single state a commander-facing page may show, derived by fixed rules below

Inputs are committed registers, held section records and held judgment text. No manual wording is read or written.
"""
import argparse, csv, json, os, re, sys, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True)
ap.add_argument("--corpus", required=True)
ap.add_argument("--profile-units", default=None, help="optional private units file, used only for a has-notes flag")
ap.add_argument("--out-csv", required=True)
ap.add_argument("--out-json", required=True)
a = ap.parse_args()
WS = os.path.join(a.repo, "legal_knowledge", "audit_work", "WS-C-MML")
rows = lambda n: list(csv.DictReader(open(os.path.join(WS, n), encoding="utf-8")))


def provs(text):
    out = set()
    for m in re.finditer(r"\b(?:AA\s*)?s{1,2}\.\s?(\d+[A-Z]?)", text or ""):
        out.add("s." + m.group(1))
    for m in re.finditer(r"\b(?:AR\s*|r{1,2}\.\s?)(\d+[A-Z]?)", text or ""):
        out.add("r." + m.group(1))
    return out


issues = collections.defaultdict(list)
for r in rows("procedural_contradictions_cycle3.csv"):
    for p in provs(r["provision"]):
        issues[p].append((r["pc_id"], r["severity"]))
for r in rows("procedure_gap_conflict_register.csv"):
    for p in provs(r["provision"]):
        issues[p].append((r["pg_id"], r["severity"]))
for r in rows("doc_pdf_fidelity_register.csv"):
    for p in provs(r["provision"]):
        issues[p].append((r["fid_id"], r["severity"]))
FIXED = {"r.23": ("FIXED-r.23(3)-CONFLICTING", "P1"), "r.193": ("C-08-OPEN", "P1"), "r.194": ("C-09-PROPOSAL", "P1")}
for p, v in FIXED.items():
    issues[p].append(v)

held = {}
d = os.path.join(a.corpus, "sections", "act-army-1950")
for fn in os.listdir(d):
    s = json.load(open(os.path.join(d, fn), encoding="utf-8"))
    held["s." + str(s["number"])] = s
rules_doc_held = os.path.exists(os.path.join(a.corpus, "text", "rules-army-rules-1954.txt"))

p1 = set()
for r in rows("mml1_para_index.csv"):
    for col, pre in (("aa_sections_cited", "s"), ("ar_rules_cited", "r")):
        for t in re.split(r"[;|]", r[col] or ""):
            m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", t)
            if m:
                p1.add(f"{pre}.{m.group(1)}")

units = json.load(open(a.profile_units, encoding="utf-8")) if a.profile_units else {}

# judgment mentions (conservative patterns; lower bound)
SEC = re.compile(r"[Ss]ections?\s+(\d{1,3}[A-Z]?)(?:\s*\([^)]{1,6}\))*\s+of\s+the\s+Army\s+Act")
RUL = re.compile(r"(?:Army\s+Rule|Rule)\s+(\d{1,3}[A-Z]?)(?:\s*\([^)]{1,6}\))*\s+of\s+the\s+Army\s+Rules|Army\s+Rule\s+(\d{1,3}[A-Z]?)")
ment = collections.Counter()
tdir = os.path.join(a.corpus, "text")
nfiles = 0
for fn in os.listdir(tdir):
    if fn.startswith(("act-", "rules-", "regs-")):
        continue
    nfiles += 1
    t = open(os.path.join(tdir, fn), encoding="utf-8", errors="replace").read()
    seen = set("s." + m.group(1) for m in SEC.finditer(t)) | set("r." + (m.group(1) or m.group(2)) for m in RUL.finditer(t))
    ment.update(seen)

out = []
for r in rows("provision_index.csv"):
    pre = "s" if r["instrument"].startswith("Army Act") else "r"
    k = f"{pre}.{r['provision'].split('.', 1)[1]}"
    h = held.get(k)
    instrument = "INSTRUMENT_HELD_SPLIT" if pre == "s" else ("INSTRUMENT_HELD_UNSPLIT" if rules_doc_held else "INSTRUMENT_NOT_HELD")
    if h and (h["status"] in ("repealed", "omitted") or re.search(r"omitted|repealed", (h["heading"] or "") + " " + (h["text"] or "")[:80], re.I)):
        record = "PROVISION_OMITTED_OR_REPEALED"
    else:
        record = "RECORD_HELD" if h else "RECORD_MISSING"
    version = "VERSION_HISTORY_ON_RECORD" if h else "VERSION_UNRESOLVED"
    iss = issues.get(k, [])
    issue = "P1_CONFLICT_RECORDED" if any(s == "P1" for _, s in iss) else ("ISSUE_RECORDED" if iss else "NONE_RECORDED")
    basis = "COMPARED_WITH_HELD_RECORD" if h else "NOT_COMPARABLE_NO_RECORD"
    u = units.get(k)
    manual = "NOT_PROFILED" if not units else ("NOT_LOCATED" if not u or not u["anchor_resolved"] else ("ANNOTATED_WITH_NOTES" if u["manual_notes"].strip() else "REPRODUCED_NO_NOTES"))
    n = ment.get(k, 0)
    if record == "PROVISION_OMITTED_OR_REPEALED":
        display = "HISTORICAL_PROVISION_OMITTED"
    elif issue == "P1_CONFLICT_RECORDED":
        display = "BLOCKED_RECORDED_CONFLICT"
    elif issue == "ISSUE_RECORDED":
        display = "QUALIFIED_RECORDED_ISSUE"
    elif record == "RECORD_MISSING":
        display = "NOT_VERIFIABLE_RECORD_MISSING"      # never 'no recorded issue'
    else:
        display = "UNVERIFIED_NO_ISSUE_RECORDED"
    out.append({"provision": k, "instrument": instrument, "record": record, "version": version, "issue": issue, "issue_basis": basis,
                "issue_refs": ";".join(i for i, _ in iss), "manual": manual, "part_one": "CITED_IN_PART_I" if k in p1 else "NOT_CITED",
                "judgment_files_mentioning": n, "judgments": "MENTIONS_FOUND" if n else "SEARCHED_NONE_FOUND", "display": display})

with open(a.out_csv, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
agg = {"note": "Axes are independent. 'NONE_RECORDED' with basis NOT_COMPARABLE_NO_RECORD is not evidence of correctness. Judgment mentions use two conservative patterns and are a lower bound.",
       "provisions": len(out), "judgment_files_searched": nfiles}
for ax in ("instrument", "record", "version", "issue", "issue_basis", "manual", "part_one", "judgments", "display"):
    agg[ax] = dict(collections.Counter(o[ax] for o in out).most_common())
agg["old_state_would_have_said_no_recorded_issue_but_record_missing"] = sum(1 for o in out if o["issue"] == "NONE_RECORDED" and o["record"] == "RECORD_MISSING")
agg["most_mentioned_in_judgments"] = [(o["provision"], o["judgment_files_mentioning"]) for o in sorted(out, key=lambda o: -o["judgment_files_mentioning"])[:20]]
json.dump(agg, open(a.out_json, "w", encoding="utf-8"), indent=1)
print(json.dumps(agg, indent=1))
