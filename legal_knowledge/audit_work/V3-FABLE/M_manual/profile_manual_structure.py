"""Structural profile of the annotated Act and Rules volume (MML 2.pdf), aggregates only.

Reads privately extracted text (pdftotext -layout, one form feed per page). Writes counts: no manual wording.
  python -I profile_manual_structure.py --text "<private>/MML 2.pdf.txt" --out MANUAL_STRUCTURE_PROFILE.json
"""
import argparse, json, re, collections
ap = argparse.ArgumentParser(); ap.add_argument("--text", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
pages = open(a.text, encoding="utf-8", errors="replace").read().split("\f")
HEAD = re.compile(r"^ {5,8}\[?(\d{1,3}[A-Z]?)\. {1,2}([A-Z][^\n]{2,90}?)\.\s?[-—–]{1,2}")
NOTE = re.compile(r"^ {8,11}(\d{1,3})\. {1,2}\S")
XREF = re.compile(r"\bnotes? +(\d+)(?:[^.;\n]{0,25}?) to +(AA|AR)\.? ?(?:s|S|r|R)?\.? ?(\d+[A-Z]?)", re.I)
PAT = {"regs_army_para": re.compile(r"Regs? ?Army,? +paras?\.? ?\d+", re.I), "form": re.compile(r"\bIAF[A-Z]-? ?\d+", re.I),
       "army_order_or_instruction": re.compile(r"\b(?:AO|AI|SAO|SAI) +\d+/", re.I),
       "case_citation": re.compile(r"\bAIR +\d{4}|\(\d{4}\) +\d+ +SCC|\bSCR\b|\bvs?\.? +(?:Union|State|Emperor|King|Queen)", re.I),
       "ipc_ref": re.compile(r"\bIPC\b|Penal Code", re.I), "crpc_ref": re.compile(r"\bCr\.? ?P\.? ?C\b|Criminal Procedure", re.I),
       "evidence_act_ref": re.compile(r"\bIEA\b|Evidence Act", re.I), "amendment_footnote": re.compile(r"\b(?:Subs|Ins|Omitted|Inserted|Substituted|Added)\b[^.\n]{0,40}\b(?:Act|SRO|S\.R\.O)", re.I),
       "illustration_or_specimen": re.compile(r"\b(?:Illustration|Specimen|e\.g\.,)", re.I), "charge_framing": re.compile(r"\bcharge(?:s|d)?\b[^.\n]{0,60}\b(?:framed|preferred|laid|particulars)", re.I),
       "proof_requirement": re.compile(r"\b(?:must be proved|may be proved|to establish|evidence of|burden)\b", re.I)}
units = []; cur = None; part = "ACT"
for pn, pg in enumerate(pages, 1):
    first = pg.strip().split("\n")[0] if pg.strip() else ""
    if "ARMY RULES" in first.upper().replace(" ", " "): part = "RULES"
    if "INDEX" in first.upper(): part = "INDEX"
    for ln in pg.split("\n"):
        m = HEAD.match(ln)
        if m and part in ("ACT", "RULES"):
            cur = {"part": part, "num": m.group(1), "page": pn, "notes": 0, "chars": 0, "xref_out": 0, "feat": collections.Counter()}
            units.append(cur); continue
        if cur is None: continue
        if NOTE.match(ln): cur["notes"] += 1
        cur["chars"] += len(ln.strip()); cur["xref_out"] += len(XREF.findall(ln))
        for k, p in PAT.items():
            if p.search(ln): cur["feat"][k] += 1
out = {"note": "Aggregates only. Heading and note detection is by layout pattern and is approximate; compare with provision_index.csv.", "pages": len(pages) - 1, "parts": {}}
for p in ("ACT", "RULES"):
    u = [x for x in units if x["part"] == p]; n = [x["notes"] for x in u]
    feat = collections.Counter(); docs = collections.Counter()
    for x in u:
        feat.update(x["feat"])
        for k in x["feat"]: docs[k] += 1
    out["parts"][p] = {"provision_headings_detected": len(u), "distinct_numbers": len({x["num"] for x in u}), "provisions_with_notes": sum(1 for v in n if v),
                       "numbered_notes": sum(n), "max_notes_on_one_provision": max(n or [0]), "outgoing_note_cross_references": sum(x["xref_out"] for x in u),
                       "lines_with_feature": dict(feat), "provisions_with_feature": dict(docs),
                       "most_annotated": [{"num": x["num"], "page": x["page"], "notes": x["notes"]} for x in sorted(u, key=lambda x: -x["notes"])[:15]]}
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1); print(json.dumps(out, indent=1))
