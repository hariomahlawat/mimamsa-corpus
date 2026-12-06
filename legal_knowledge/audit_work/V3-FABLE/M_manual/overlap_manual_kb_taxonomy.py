"""Three-way overlap by provision: manual (annotated volume and Part I), the 658 curated records, the curated taxonomy.

Aggregates only. Inputs:
  --manual-text   private pdftotext of the annotated volume
  --ws-c          legal_knowledge/audit_work/WS-C-MML (committed indices)
  --nomenclature  local taxonomy outputs (not in git)
"""
import argparse, json, re, csv, os, collections, importlib.util

ap = argparse.ArgumentParser()
ap.add_argument("--manual-text", required=True)
ap.add_argument("--ws-c", required=True)
ap.add_argument("--nomenclature", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()

HEAD = re.compile(r"^ {5,8}\[?(\d{1,3}[A-Z]?)\. {1,2}([A-Z][^\n]{2,90}?)\.\s?[-—–]{1,2}")
NOTE = re.compile(r"^ {8,11}(\d{1,3})\. {1,2}\S")
notes = collections.Counter()
part, cur = "s", None
for pg in open(a.manual_text, encoding="utf-8", errors="replace").read().split("\f"):
    first = pg.strip().split("\n")[0].upper() if pg.strip() else ""
    if "ARMY RULES" in first:
        part = "r"
    if "INDEX" in first:
        part = None
    for ln in pg.split("\n"):
        m = HEAD.match(ln)
        if m and part:
            cur = f"{part}.{m.group(1)}"
            notes[cur] += 0
        elif cur and part and NOTE.match(ln):
            notes[cur] += 1
manual_annotated = {k for k, v in notes.items() if v}


def norm(tok, pre):
    m = re.match(r"\s*(?:s|r)?\.?\s*(\d+[A-Z]?)", tok.strip())
    return f"{pre}.{m.group(1)}" if m else None


kb_prov = collections.defaultdict(set)
kb_mod = {}
for r in csv.DictReader(open(os.path.join(a.ws_c, "kb658_source_coverage_inventory.csv"), encoding="utf-8")):
    kb_mod[r["record_id"]] = (r["module"], r["kind"])
    for col, pre in (("aa_sections", "s"), ("ar_rules", "r")):
        for tok in re.split(r"[;|]", r[col] or ""):
            p = norm(tok, pre)
            if p:
                kb_prov[p].add(r["record_id"])

part1 = collections.defaultdict(set)  # provision -> Part I chapter
ch_title = {}
for r in csv.DictReader(open(os.path.join(a.ws_c, "mml1_para_index.csv"), encoding="utf-8")):
    ch_title[r["chapter"]] = r["chapter_title"]
    for col, pre in (("aa_sections_cited", "s"), ("ar_rules_cited", "r")):
        for tok in re.split(r"[;|]", r[col] or ""):
            p = norm(tok, pre)
            if p:
                part1[p].add(r["chapter"])

tax = collections.Counter()
for l in open(os.path.join(a.nomenclature, "EDGES.jsonl"), encoding="utf-8"):
    e = json.loads(l)
    if e["edge_kind"] == "associated_with_provision" and e.get("target"):
        m = re.match(r"PROV:(AA-1950|AR-1954):(s|r)\.(\w+)", e["target"])
        if m:
            tax[f"{m.group(2)}.{m.group(3)}"] += 1

M, K, T, P = manual_annotated, set(kb_prov), set(tax), set(part1)
allp = M | K | T | P


def cnt(pred):
    return sum(1 for p in allp if pred(p))


mod_ch = collections.defaultdict(collections.Counter)
mod_n = collections.Counter()
for p, recs in kb_prov.items():
    for rid in recs:
        mod = kb_mod[rid][0]
        for ch in part1.get(p, ()):
            mod_ch[mod][ch] += 1
for rid, (mod, kind) in kb_mod.items():
    mod_n[mod] += 1
rec_with_prov = {rid for recs in kb_prov.values() for rid in recs}
rec_reach_manual = {rid for p, recs in kb_prov.items() if p in M for rid in recs}
rec_reach_part1 = {rid for p, recs in kb_prov.items() if p in P for rid in recs}
kinds_no_prov = collections.Counter(kb_mod[r][1] for r in kb_mod if r not in rec_with_prov)
out = {
    "note": "Aggregates only. Provision keys are Army Act sections (s.) and Army Rules (r.). Manual note detection is approximate.",
    "provisions": {
        "annotated_in_manual_volume": len(M), "cited_in_part_one_commentary": len(P), "cited_by_curated_records": len(K), "in_curated_taxonomy": len(T),
        "in_all_four": cnt(lambda p: p in M and p in K and p in T and p in P),
        "kb_and_manual_notes": len(K & M), "kb_without_manual_notes": len(K - M),
        "taxonomy_and_manual_notes": len(T & M), "taxonomy_without_manual_notes": len(T - M),
        "manual_notes_but_neither_kb_nor_taxonomy": len(M - K - T),
    },
    "curated_records": {
        "total": len(kb_mod), "with_an_army_act_or_rules_pinpoint": len(rec_with_prov),
        "reach_a_manual_note_through_a_shared_provision": len(rec_reach_manual),
        "reach_part_one_commentary_through_a_shared_provision": len(rec_reach_part1),
        "without_pinpoint_by_kind": dict(kinds_no_prov.most_common()),
    },
    "taxonomy_files_on_provisions_with_manual_notes": sum(v for p, v in tax.items() if p in M),
    "taxonomy_files_on_army_act_or_rules_provisions": sum(tax.values()),
    "module_to_part_one_chapter_affinity": {m: {"records": mod_n[m], "shared_provision_links_by_chapter": {f"{c} {ch_title.get(c, '')[:40]}": n for c, n in v.most_common(4)}} for m, v in sorted(mod_ch.items())},
    "most_linked_provisions": [{"provision": p, "manual_notes": notes.get(p, 0), "kb_records": len(kb_prov.get(p, ())), "taxonomy_files": tax.get(p, 0), "part_one_chapters": sorted(part1.get(p, ()))}
                               for p in sorted(allp, key=lambda p: -(len(kb_prov.get(p, ())) + tax.get(p, 0)))[:25]],
}
json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
print(json.dumps(out, indent=1))
