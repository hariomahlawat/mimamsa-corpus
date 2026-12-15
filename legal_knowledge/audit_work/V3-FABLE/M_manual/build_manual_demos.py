"""Commander brief skeletons for unit-level questions, assembled from locators only.

No manual wording is read or written here. Inputs are committed indices (WS-C-MML), the curated records,
and optionally the local taxonomy and held Army Act section records. Each element of a brief gets a
currency state from deterministic gates. Nothing here is guidance.

  python -I build_manual_demos.py --repo <repo root> [--nomenclature <dir>] [--sections <corpus>/data/sections]
"""
import re as _re


def side_heading(h):
    """Printed side-heading only. Where the index holds the opening words of a paragraph instead (it has a verb), print no wording."""
    h = h.split(". ")[0].rstrip(".")[:60]
    return "(no printed side-heading)" if _re.search(r"(is|are|must|specifies|applies|may|shall|should|has|have|will|was|were|can|taken)", h, _re.I) else h


import argparse, csv, json, os, re, collections

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True)
ap.add_argument("--nomenclature")
ap.add_argument("--sections")
a = ap.parse_args()
WS = os.path.join(a.repo, "legal_knowledge", "audit_work", "WS-C-MML")
HERE = os.path.dirname(os.path.abspath(__file__))


def rows(name):
    return list(csv.DictReader(open(os.path.join(WS, name), encoding="utf-8")))


def key(instr, prov):
    return ("s." if "Act" in instr else "r.") + re.sub(r"^[sr]\.", "", prov)


pidx = {key(r["instrument"], r["provision"]): r for r in rows("provision_index.csv")}
part1 = collections.defaultdict(list)
for r in rows("mml1_para_index.csv"):
    for col, pre in (("aa_sections_cited", "s."), ("ar_rules_cited", "r.")):
        for tok in re.split(r"[;|]", r[col] or ""):
            m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", tok)
            if m:
                part1[pre + m.group(1)].append(r)
kb = collections.defaultdict(list)
for r in rows("kb658_source_coverage_inventory.csv"):
    for col, pre in (("aa_sections", "s."), ("ar_rules", "r.")):
        for tok in re.split(r"[;|]", r[col] or ""):
            m = re.match(r"\s*(\d+[A-Z]?)", tok)
            if m:
                kb[pre + m.group(1)].append(r["record_id"])
rec = {}
for l in open(os.path.join(a.repo, "legal_knowledge", "curated_originals", "knowledge_base", "v0.9", "records_658.jsonl"), encoding="utf-8"):
    j = json.loads(l)
    rec[j["id"]] = j


def provs_in(text):
    out = set()
    for m in re.finditer(r"\b(AA|AR)?\s*(ss?|rr?)\.\s?(\d+[A-Z]?)(?:\s?[-–]\s?(?:(?:s|r)\.)?(\d+))?", text):
        pre = "s." if m.group(2).startswith("s") else "r."
        lo = m.group(3)
        out.add(pre + lo)
        if m.group(4) and lo.isdigit() and 0 < int(m.group(4)) - int(lo) < 12:
            out.update(pre + str(n) for n in range(int(lo), int(m.group(4)) + 1))
    return out


flags = collections.defaultdict(list)
for name, idc, sevc, natc in (("procedural_contradictions_cycle3.csv", "pc_id", "severity", "nature"),
                              ("procedure_gap_conflict_register.csv", "pg_id", None, "issue_type"),
                              ("doc_pdf_fidelity_register.csv", "fid_id", None, "classification")):
    for r in rows(name):
        for p in provs_in(r["provision"]):
            flags[p].append({"id": r[idc], "severity": r[sevc] if sevc else "", "nature": (r[natc] or "")[:60],
                             "files": (r.get("mml_file") or r.get("file_a") or "")[:60]})
# Fixed determinations of the programme (WS-C-MML STATUS.md). Not changed here.
for p_, id_, nat in (("r.23", "FIXED-r.23(3)", "CONFLICTING: caution wording differs between sources"),
                     ("r.193", "C-08", "OPEN"), ("r.194", "C-09", "PROPOSAL")):
    flags[p_].append({"id": id_, "severity": "P1", "nature": nat, "files": ""})
tax = collections.Counter()
if a.nomenclature:
    for l in open(os.path.join(a.nomenclature, "EDGES.jsonl"), encoding="utf-8"):
        e = json.loads(l)
        m = re.match(r"PROV:(AA-1950|AR-1954):(s|r)\.(\w+)", e.get("target") or "") if e["edge_kind"] == "associated_with_provision" else None
        if m:
            tax[f"{m.group(2)}.{m.group(3)}"] += 1


def section_state(p):
    if not a.sections:
        return "NOT_CHECKED"
    if p.startswith("r."):
        return "NO_RULE_RECORDS_HELD"
    f = os.path.join(a.sections, "act-army-1950", f"s{p[2:]}.json")
    if not os.path.exists(f):
        return "SECTION_RECORD_NOT_FOUND"
    j = json.load(open(f, encoding="utf-8"))
    st = j.get("status") or "unknown"
    return f"HELD:{st}" + (f" ({len(j.get('amendment_history') or [])} amendment notes)" if j.get("amendment_history") else "")


# Held judgments the golden source register associates with a provision. Research candidates, not findings.
JUDGMENT_LEADS = {
    "s.120": ["sc-2016-union-of-india-ors-2016insc495"], "s.116": ["sc-2016-union-of-india-ors-2016insc495"],
    "s.122": ["sc-2010-union-of-india-ors-2010insc201", "sc-2010-j-s-sekhon-2010insc492", "sc-2008-rajiv-arora-2008insc990"],
    "s.123": ["sc-1996-union-of-india-and-ors-1996insc425"],
    "s.125": ["sc-1968-som-datt-datta-1968insc246", "sc-1972-delhi-special-police-establish-1972insc187", "sc-2012-general-officer-commanding-2012insc196"],
    "s.126": ["sc-1968-som-datt-datta-1968insc246"], "s.130": ["sc-1987-ranjit-thakur-1987insc285"],
    "s.19": ["sc-2001-union-of-india-and-ors-2001insc202", "sc-1971-union-of-india-1971insc320"],
    "r.14": ["sc-2001-union-of-india-and-ors-2001insc202", "sc-1971-union-of-india-1971insc320"],
    "r.13": ["sc-2015-veerendra-kumar-dubey-2015insc797"], "s.39": ["sc-2023-ex-sepoy-madan-prasad-2023insc656", "sc-1988-vidya-prakash-1988insc39"],
    "s.164": ["sc-1990-s-n-mukherjee-1990insc257"], "s.69": ["sc-2002-union-of-india-and-ors-2002insc224"],
}

QUESTIONS = [
    ("MQ01", "A sepoy overstayed leave by three days and has rejoined on his own. What must the commanding officer do, and what can he award?", ["s.39", "s.80", "s.82", "r.22", "s.91", "s.92", "s.97", "r.195"], []),
    ("MQ02", "A sepoy has been absent without leave for five weeks. What must the unit do now?", ["s.38", "s.39", "s.106", "r.183", "s.104", "s.105", "s.142"], []),
    ("MQ03", "A soldier was placed in close arrest on Friday. It is Monday and the charge has not been heard. What is required?", ["s.101", "s.102", "s.103", "r.27"], ["Appendix III Part IV, form of delay report: annotated volume PDF p.304"]),
    ("MQ04", "A JCO was insubordinate to the adjutant. Who can deal with him summarily, and can he ask for a court-martial?", ["s.41", "s.84", "s.85", "r.26", "s.87", "s.88"], []),
    ("MQ05", "The summary of evidence is being recorded. Must the accused be cautioned before he makes a statement, and in what words?", ["r.23", "r.24", "r.22"], []),
    ("MQ06", "A rifle is missing from the unit kote. Can a collective fine be imposed, and how?", ["s.89", "r.186", "s.54", "s.106"], []),
    ("MQ07", "A jawan has been arrested by the civil police for theft in the town. Who tries him, and what does the commanding officer do?", ["s.69", "s.70", "s.125", "s.126", "s.104", "s.105"], ["Vol 3 reproduces CrPC 1973, IPC 1860 and the Evidence Act 1872: see PG-17"]),
    ("MQ08", "On active service, can a commanding officer award field punishment?", ["s.75", "s.76", "s.77", "s.80", "r.172"], []),
    ("MQ09", "A sepoy struck his company commander. Can the commanding officer hold a summary court-martial at once?", ["s.40", "s.116", "s.120", "r.22", "r.106", "r.130"], []),
    ("MQ10", "A court of inquiry into a vehicle accident is likely to blame the driver. What are his rights before the court?", ["r.177", "r.179", "r.180", "r.182", "r.184"], []),
    ("MQ11", "The commanding officer wants an undesirable soldier with repeated red ink entries discharged. What procedure applies?", ["r.13", "r.17", "s.20", "s.22", "s.23"], []),
    ("MQ12", "An offence came to the commanding officer's knowledge two years and ten months ago. Is there still time to try it?", ["s.122", "s.123"], ["Appendix II illustration internally inconsistent on dates: see PC-18 / PG-16"]),
]

out = []
for qid, q, provs, extra in QUESTIONS:
    els, gate = [], collections.Counter()
    p1 = {}
    for p in provs:
        r = pidx.get(p)
        fl = flags.get(p, [])
        sec = section_state(p)
        state = ("PROVISION_OMITTED_MANUAL_HISTORICAL" if "omitted" in sec.lower() or "repealed" in sec.lower()
                 else "BLOCKED_RECORDED_P1_CONFLICT" if any(f["severity"] == "P1" for f in fl)
                 else "QUALIFIED_RECORDED_ISSUE" if fl
                 else "UNVERIFIED_NO_RECORDED_ISSUE")
        gate[state] += 1
        els.append({"provision": p, "annotated_volume_pdf_page": r["mml2_pdf_page"] if r else None,
                    "locator_evidence": r["evidence_level"] if r else "NOT_IN_INDEX",
                    "held_statute_record": sec, "recorded_issues": fl, "state": state,
                    "curated_records": sorted(set(kb.get(p, [])))[:40], "curated_record_count": len(set(kb.get(p, []))),
                    "taxonomy_files": tax.get(p, 0), "judgment_leads": JUDGMENT_LEADS.get(p, [])})
        for r1 in part1.get(p, []):
            p1[(r1["chapter"], r1["para"])] = r1
    kinds = collections.Counter(rec[i]["kind"] for e in els for i in e["curated_records"] if i in rec)
    actionable = [i for e in els for i in e["curated_records"] if i in rec and rec[i]["kind"] in ("CHECKLIST", "WORKFLOW", "SCENARIO", "DRAFTING_AID", "TEMPLATE")]
    out.append({"id": qid, "question": q, "elements": els, "gate_summary": dict(gate),
                "part_one_paragraphs": [{"chapter": c, "para": pa, "heading": side_heading(r1["para_heading_short"]), "locator": r1["derived_line"],
                                         "state": "COMMENTARY_PREDATES_1993_RULE_AMENDMENTS_UNVERIFIED"} for (c, pa), r1 in sorted(p1.items(), key=lambda x: (x[0][0], int(re.sub(r"\D", "", x[0][1]) or 0)))][:14],
                "curated_record_kinds": dict(kinds), "actionable_curated_records": [{"id": i, "kind": rec[i]["kind"], "title": rec[i]["title"][:70]} for i in dict.fromkeys(actionable)][:8],
                "other_locators": extra})
json.dump({"note": "Locators and states only. No manual wording. Research candidates; not guidance.", "questions": out},
          open(os.path.join(HERE, "MANUAL_DEMONSTRATIONS.json"), "w", encoding="utf-8"), indent=1)

L = ["# Manual-anchored commander briefs: demonstrations", "",
     "Generated by `build_manual_demos.py`. **Locators and states only; no manual wording.** Research candidates, not guidance. A state is never \"current law\": the best a manual passage can be here is `UNVERIFIED_NO_RECORDED_ISSUE`.", ""]
for d in out:
    L += [f"## {d['id']}. {d['question']}", "", f"Gate summary: {', '.join(f'{k} {v}' for k, v in d['gate_summary'].items())}.", "",
          "| Provision | Annotated volume, PDF page | Held statute record | State | Recorded issues | Curated records | Taxonomy files | Judgment leads |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for e in d["elements"]:
        iss = "; ".join(f"{f['id']}{' ' + f['severity'] if f['severity'] else ''}" for f in e["recorded_issues"]) or "none"
        L.append(f"| {e['provision']} | {e['annotated_volume_pdf_page'] or 'not indexed'} | {e['held_statute_record']} | `{e['state']}` | {iss} | {e['curated_record_count']} | {e['taxonomy_files']} | {len(e['judgment_leads'])} |")
    L += ["", "**Part I commentary paragraphs citing these provisions** (all predate the 1993 rule amendments; unverified)", ""]
    L += [f"- Ch {p['chapter']} para {p['para']}: {p['heading']} ({p['locator']})" for p in d["part_one_paragraphs"]] or ["- none indexed"]
    L += ["", "**Curated records a commander could act from** (review pending)", ""]
    L += [f"- {r['id']} ({r['kind']}): {r['title']}" for r in d["actionable_curated_records"]] or ["- none"]
    if d["other_locators"]:
        L += ["", "**Other locators**", ""] + [f"- {x}" for x in d["other_locators"]]
    L.append("")
open(os.path.join(HERE, "MANUAL_DEMONSTRATIONS.md"), "w", encoding="utf-8").write("\n".join(L))
for d in out:
    print(d["id"], d["gate_summary"], "part1:", len(d["part_one_paragraphs"]), "kb:", sum(e["curated_record_count"] for e in d["elements"]), "tax:", sum(e["taxonomy_files"] for e in d["elements"]))
