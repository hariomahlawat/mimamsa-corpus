"""Build the PRIVATE provision-level and paragraph-level manual units used by the retrieval experiment.

Reads private derived manual text and the committed WS-C indices. Writes units (which contain manual
wording) ONLY to a private folder outside every repository. Prints aggregates only.

  --derived   private folder holding 'MML 2.pdf.txt' (pdftotext -layout) and 'MML 1.doc.txt' (antiword -w 0)
  --ws-c      legal_knowledge/audit_work/WS-C-MML
  --sections  held statute section records (data/sections)
  --out       private output folder
"""
import argparse, csv, json, os, re, sys, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--derived", required=True)
ap.add_argument("--ws-c", required=True)
ap.add_argument("--sections", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

pages = open(os.path.join(a.derived, "MML 2.pdf.txt"), encoding="utf-8", errors="replace").read().split("\f")
# flat line list with page numbers
lines = []
for pn, pg in enumerate(pages, 1):
    for ln in pg.split("\n"):
        lines.append((pn, ln))
page_first = {}
for i, (pn, _) in enumerate(lines):
    page_first.setdefault(pn, i)

BAD = re.compile(r"^(Sub-?sec|Sub-?rule|Clause|Clauses|See|As to|This|For|The |In |A |An |It |If |When|Where|Under)")
idx = list(csv.DictReader(open(os.path.join(a.ws_c, "provision_index.csv"), encoding="utf-8")))
anchors = []  # (key, line_index or None, page)
prev = 0
found = 0
for r in idx:
    pre = "s" if r["instrument"].startswith("Army Act") else "r"
    num = r["provision"].split(".", 1)[1]
    key = f"{pre}.{num}"
    try:
        pg = int(r["mml2_pdf_page"])
    except ValueError:
        anchors.append((key, None, None)); continue
    start = max(prev + 1, page_first.get(pg, 0))
    end = page_first.get(pg + 2, len(lines))
    pat = re.compile(r"^(\s{3,40})(?:\d{0,2}\s?\[)?\s?" + re.escape(num) + r"\s?\.\s{0,3}(\S.*)$")
    cands = []
    for i in range(start, end):
        m = pat.match(lines[i][1])
        if m:
            rest = m.group(2)
            score = (0 if re.search(r"\.\s?[-—–]{1,2}", rest[:140]) else 1, 1 if BAD.match(rest) else 0, i)
            cands.append((score, i))
    if cands:
        cands.sort()
        pos = cands[0][1]
        anchors.append((key, pos, lines[pos][0])); prev = pos; found += 1
    else:
        anchors.append((key, None, pg))

# segments: anchor to next resolved anchor
resolved = [(k, p) for k, p, _ in anchors if p is not None]
seg = {}
for j, (k, p) in enumerate(resolved):
    q = resolved[j + 1][1] if j + 1 < len(resolved) else page_first.get(232, len(lines))
    q = min(q, p + 900)
    body = [l for _, l in lines[p:q]]
    cut = next((i for i, l in enumerate(body) if re.match(r"^\s+NOTES?\s*$", l)), None)
    law = "\n".join(body[:cut] if cut is not None else body)
    notes = "\n".join(body[cut + 1:]) if cut is not None else ""
    seg[k] = (law, notes)

# held statute sections (Army Act only; no Army Rules records are held)
held = {}
d = os.path.join(a.sections, "act-army-1950")
for fn in os.listdir(d):
    s = json.load(open(os.path.join(d, fn), encoding="utf-8"))
    held["s." + str(s["number"])] = s

# Part I paragraphs
p1 = open(os.path.join(a.derived, "MML 1.doc.txt"), encoding="utf-8", errors="replace").read().split("\n")
pidx = list(csv.DictReader(open(os.path.join(a.ws_c, "mml1_para_index.csv"), encoding="utf-8")))
ROM = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
chap_line = {}
for i, l in enumerate(p1):
    m = re.match(r"^\s*CHAPTER\s+([IVX]+)\s*$", l.strip())
    if m and m.group(1) in ROM and m.group(1) not in chap_line:
        chap_line[m.group(1)] = i
paras, pfound, cur = [], 0, {}
for r in pidx:
    ch = r["chapter"]
    lo = max(cur.get(ch, chap_line.get(ch, 0)), chap_line.get(ch, 0))
    nxt = ROM.index(ch) + 1 if ch in ROM else None
    hi = chap_line.get(ROM[nxt], len(p1)) if nxt is not None and nxt < len(ROM) else len(p1)
    pat = re.compile(r"^\s*" + re.escape(r["para"]) + r"\s?\.\s?\S")
    pos = next((i for i in range(lo, hi) if pat.match(p1[i])), None)
    text = ""
    if pos is not None:
        j = pos + 1
        while j < hi and not re.match(r"^\s*\d{1,3}\s?\.\s?[A-Z]", p1[j]) and j - pos < 12:
            j += 1
        text = "\n".join(p1[pos:j]); cur[ch] = pos + 1; pfound += 1
    paras.append({"unit_id": f"mml:p1:ch{ch}:para{r['para']}", "chapter": ch, "chapter_title": r["chapter_title"], "sub_heading": r["sub_heading"],
                  "para": r["para"], "heading": r["para_heading_short"], "line": r["derived_line"],
                  "aa": [x.strip() for x in re.split(r"[;|]", r["aa_sections_cited"] or "") if x.strip()],
                  "ar": [x.strip() for x in re.split(r"[;|]", r["ar_rules_cited"] or "") if x.strip()], "text": text})


def norm(tok, pre):
    m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", tok)
    return f"{pre}.{m.group(1)}" if m else None


p1_heads = collections.defaultdict(list)
for p in paras:
    for pre, col in (("s", "aa"), ("r", "ar")):
        for tok in p[col]:
            k = norm(tok, pre)
            if k:
                p1_heads[k].append(p["heading"])

units = {}
for (k, pos, pg), r in zip(anchors, idx):
    law, notes = seg.get(k, ("", ""))
    h = held.get(k)
    first = law.strip().split("\n")[0] if law.strip() else ""
    mh = re.match(r"^\s*(?:\d{0,2}\s?\[)?\s?\d+[A-Z]?\s?\.\s{0,3}(.{2,110}?)\.\s?[-—–]", first)
    units[k] = {
        "key": k, "instrument": r["instrument"], "pdf_page": pg, "anchor_resolved": pos is not None,
        "heading": (h["heading"] if h else (mh.group(1) if mh else "")),
        "statute_text_held": (h["text"] if h else None), "statute_status": (h["status"] if h else None),
        "manual_reproduced_text": law, "manual_notes": notes, "part1_headings": p1_heads.get(k, []),
    }
json.dump(units, open(os.path.join(a.out, "provision_units.private.json"), "w", encoding="utf-8"))
json.dump(paras, open(os.path.join(a.out, "part1_paras.private.json"), "w", encoding="utf-8"))
agg = {
    "index_rows": len(idx), "anchors_resolved_in_annotated_volume": found,
    "with_note_block": sum(1 for u in units.values() if u["manual_notes"].strip()),
    "army_act_with_held_statute_text": sum(1 for k, u in units.items() if k.startswith("s.") and u["statute_text_held"]),
    "army_rules_with_held_statute_text": sum(1 for k, u in units.items() if k.startswith("r.") and u["statute_text_held"]),
    "army_rules_units": sum(1 for k in units if k.startswith("r.")),
    "part1_index_rows": len(pidx), "part1_paragraphs_resolved": pfound,
    "median_note_block_chars": sorted(len(u["manual_notes"]) for u in units.values())[len(units) // 2],
}
print(json.dumps(agg, indent=1))
