"""Deterministic evidence checks for the arrest-and-custody knowledge candidates.

Checks, per candidate:
  Q  every statutory or rule quote is an exact substring (whitespace-normalised) of the held text of the named provision
  J  every judgment quote occurs within three lines of the stated line of the held judgment text
  M  every manual anchor resolves to a private manual unit (note anchors: the note number exists); a hash of the unit is recorded
  D  modality discipline: MUST / MUST_NOT only on a STATUTE or RULE basis with a verified quote; STATUTE basis needs an Army Act
     quote; JUDGMENT basis needs a verified judgment quote; commentary, advice and custom can never be MUST
  V  verdict is from the fixed vocabulary
A pass means the evidence is where the candidate says it is. It does not mean the candidate is legally correct.
"""
import argparse, hashlib, json, os, re, sys, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--corpus", required=True, help="held corpus data folder (sections/, text/)")
ap.add_argument("--units", required=True, help="private manual units folder")
ap.add_argument("--candidates", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()

C = json.load(open(a.candidates, encoding="utf-8"))
U = json.load(open(os.path.join(a.units, "provision_units.private.json"), encoding="utf-8"))
P1 = {p["unit_id"]: p for p in json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))}
ws = lambda s: re.sub(r"\s+", " ", s).strip()
sha = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()

rules_raw = open(os.path.join(a.corpus, "text", "rules-army-rules-1954.txt"), encoding="utf-8", errors="replace").read()
rules = ws(re.sub(r"\[\[page \d+\]\]", " ", rules_raw))
RULE_MARK = {"r.27": "Delay reports.", "r.33": "Rights of accused to prepare defence"}


def rule_region(p):
    marks = {"r.27": "27. Delay reports.", "r.33": "33. Rights of accused to prepare defence", "r.36": "36. Suspension of rules"}
    i = rules.find(marks[p])
    return rules[i:i + 9000] if i >= 0 else ""


def section_text(p):
    f = os.path.join(a.corpus, "sections", "act-army-1950", "s" + p[2:] + ".json")
    s = json.load(open(f, encoding="utf-8"))
    return ws(s["text"]), s


VERDICTS = {"CONFIRMED_BY_STATUTE", "CONFIRMED_BY_RULE_TEXT_VERSION_UNRESOLVED", "CONFIRMED_BY_RULE_TEXT_AND_JUDGMENT", "CONFIRMED_BY_JUDGMENT",
            "CONFIRMED_BY_STATUTE_AND_JUDGMENT_PART_I_PREDATES", "FOLLOWS_FROM_RULE_TEXT", "MANUAL_INTERPRETATION_STATUTE_SILENT",
            "MANUAL_INTERPRETATION_CONSISTENT_WITH_DEFINITION", "MANUAL_ONLY", "MANUAL_ONLY_CONSISTENT_WITH_PERMISSIVE_STATUTE",
            "MANUAL_ONLY_NO_HELD_AUTHORITY_FOUND", "MANUAL_WIDER_THAN_CITED_AUTHORITY", "SOURCES_DIFFER_ON_INSTRUMENT",
            "JUDICIAL_QUALIFICATION_NOT_IN_MANUAL", "FOLLOWS_FROM_STATUTE_TEXT", "STATUTE_RULE_DIFFERENCE", "MANUAL_DIFFERS_FROM_STATUTE",
            "MANUAL_INTERPRETATION_CONSISTENT_WITH_STATUTE", "CONFIRMED_BY_RULE_TEXT_AND_JUDGMENT_VERSION_UNRESOLVED", "PARTLY_CONFIRMED_COMPLETENESS_NOT_CHECKED", "REGULATION_NOT_HELD"}
jcache = {}
rows, fails = [], []
sect_meta = {}
for c in C["candidates"]:
    r = {"id": c["id"], "kind": c["kind"], "modality": c["modality"], "modality_basis": c["modality_basis"], "verdict": c["verdict"], "checks": {}}
    okq = []
    for au in c.get("authority", []):
        if au["src"] == "AA":
            t, s = section_text(au["provision"])
            sect_meta[au["provision"]] = {"status": s["status"], "amendment_events": len(s["amendment_history"]), "text_sha256_16": sha(s["text"])[:16]}
            okq.append(ws(au["quote"]) in t)
        elif au["src"] == "AR":
            okq.append(ws(au["quote"]) in rule_region(au["provision"]))
        else:
            okq.append(False)
        if not okq[-1]:
            fails.append((c["id"], "Q", au["provision"], au["quote"][:60]))
    r["checks"]["Q_quotes"] = f"{sum(okq)}/{len(okq)}"
    okj = []
    for ju in c.get("judicial", []):
        doc = C["sources"][ju["src"]]["doc_id"]
        if doc not in jcache:
            jcache[doc] = open(os.path.join(a.corpus, "text", doc + ".txt"), encoding="utf-8", errors="replace").read().split("\n")
        L = jcache[doc]
        win = ws(" ".join(L[max(0, ju["line"] - 4): ju["line"] + 3]))
        okj.append(ws(ju["quote"]) in win)
        if not okj[-1]:
            fails.append((c["id"], "J", doc, ju["line"], ju["quote"][:60]))
    r["checks"]["J_judgment_quotes"] = f"{sum(okj)}/{len(okj)}"
    okm, hashes = [], []
    for mu in c.get("manual", []):
        if mu in P1:
            okm.append(bool(P1[mu]["text"])); hashes.append({"unit": mu, "locator": "MML 1.doc " + P1[mu]["line"], "unit_sha256_16": sha(P1[mu]["text"])[:16]})
        else:
            m = re.match(r"mml:(aa|ar):([sr])(\d+[A-Z]?):(n(\d+)|text)$", mu)
            k = f"{m.group(2)}.{m.group(3)}" if m else None
            u = U.get(k)
            if not u:
                okm.append(False)
            elif m.group(4) == "text":
                okm.append(bool(u["manual_reproduced_text"])); hashes.append({"unit": mu, "locator": f"MML 2.pdf PDF p.{u['pdf_page']}", "unit_sha256_16": sha(u["manual_reproduced_text"])[:16]})
            else:
                has = re.search(r"(?m)^\s*" + m.group(5) + r"\s?\.\s", u["manual_notes"]) is not None
                okm.append(has); hashes.append({"unit": mu, "locator": f"MML 2.pdf PDF p.{u['pdf_page']} (note block)", "note_block_sha256_16": sha(u["manual_notes"])[:16]})
        if not okm[-1]:
            fails.append((c["id"], "M", mu))
    r["checks"]["M_manual_anchors"] = f"{sum(okm)}/{len(okm)}"
    r["manual_locators"] = hashes
    d = True
    if c["modality"] in ("MUST", "MUST_NOT"):
        d = c["modality_basis"] in ("STATUTE", "RULE") and len(okq) > 0 and all(okq)
    if c["modality_basis"] == "STATUTE":
        d = d and any(x["src"] == "AA" for x in c.get("authority", [])) and all(okq)
    if c["modality_basis"] == "JUDGMENT":
        d = d and len(okj) > 0 and all(okj)
    if c["modality_basis"] in ("MANUAL_COMMENTARY", "MANUAL_ADVICE", "CUSTOM_OR_UNAUTHENTICATED_REGULATION") and c["modality"] in ("MUST", "MUST_NOT"):
        d = False
    if not d:
        fails.append((c["id"], "D"))
    r["checks"]["D_modality_discipline"] = d
    v = c["verdict"] in VERDICTS
    if not v:
        fails.append((c["id"], "V", c["verdict"]))
    r["checks"]["V_verdict_vocabulary"] = v
    r["pass"] = all(okq) and all(okj) and all(okm) and d and v
    rows.append(r)

out = {
    "note": "Deterministic checks only. A pass means the cited evidence exists at the stated place; it is not a finding of legal correctness.",
    "candidates": len(rows), "passed": sum(r["pass"] for r in rows), "failures": fails,
    "by_verdict": dict(collections.Counter(r["verdict"] for r in rows).most_common()),
    "by_modality_basis": dict(collections.Counter(r["modality_basis"] for r in rows).most_common()),
    "by_kind": dict(collections.Counter(r["kind"] for r in rows).most_common()),
    "held_sections_used": sect_meta,
    "held_rules_document_sha256_16": sha(rules_raw)[:16],
    "rows": rows,
}
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
print(json.dumps({k: out[k] for k in ("candidates", "passed", "failures", "by_verdict", "by_modality_basis", "by_kind")}, indent=1))
