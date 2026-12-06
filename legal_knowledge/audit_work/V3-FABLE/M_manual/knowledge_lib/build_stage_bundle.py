"""Assemble the PRIVATE working bundle for one procedural stage. Output goes to the private store, never to Git.

The bundle puts side by side, for the units of one stage:
  A  manual Part I paragraphs (restricted; private)
  B  manual notes on each provision (restricted; private)
  C  held rule text, cut to exact rule and sub-rule boundaries, editorial notes excluded (public law text)
  D  the notes the held India Code edition prints after each rule (public, but commentary, not law)
  E  held Army Act section text (public law text)
What is committed about a bundle is only its manifest: unit ids, locators and hashes (see --manifest).
"""
import argparse, hashlib, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rule_text import Rules, NOTES, ws

ap = argparse.ArgumentParser()
ap.add_argument("--corpus", required=True); ap.add_argument("--units", required=True)
ap.add_argument("--stage", required=True); ap.add_argument("--part1", nargs="*", default=[], help="e.g. chIII:13-18")
ap.add_argument("--rules", nargs="*", default=[]); ap.add_argument("--sections", nargs="*", default=[])
ap.add_argument("--out", required=True, help="private bundle (.md)"); ap.add_argument("--manifest", required=True, help="committable manifest (.json)")
a = ap.parse_args()
sha = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]

U = json.load(open(os.path.join(a.units, "provision_units.private.json"), encoding="utf-8"))
P1 = json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))
raw = open(os.path.join(a.corpus, "text", "rules-army-rules-1954.txt"), encoding="utf-8", errors="replace").read()
R = Rules(raw)
out, man = [f"# PRIVATE working bundle: {a.stage}\n\nRESTRICTED. Sections A and B are manual text. Do not copy into any committed file.\n"], {"stage": a.stage, "units": []}

out.append("\n## A. Manual Part I paragraphs (RESTRICTED)\n")
for spec in a.part1:
    ch, rng = spec.split(":"); lo, hi = (int(x) for x in rng.split("-"))
    for p in P1:
        if p["unit_id"].split(":")[2] == ch and lo <= int(p["para"]) <= hi:
            out.append(f"\n### {p['unit_id']}  [{p['sub_heading']}]  (MML 1.doc {p['line']})\n\n{p['text']}\n")
            man["units"].append({"unit": p["unit_id"], "class": "MANUAL_PART_I", "locator": "MML 1.doc " + str(p["line"]), "sha256_16": sha(p["text"])})

out.append("\n## B. Manual notes on provisions (RESTRICTED)\n")
for k in [f"r.{r}" for r in a.rules] + [f"s.{s}" for s in a.sections]:
    u = U.get(k)
    if not u:
        out.append(f"\n### {k}: no manual unit located\n"); man["units"].append({"unit": k, "class": "MANUAL_NOTES", "state": "NOT_LOCATED"}); continue
    kind = "ar" if k[0] == "r" else "aa"
    out.append(f"\n### mml:{kind}:{k[0]}{k[2:]}:n<number>   {k} {u['heading']}  (MML 2.pdf PDF p.{u['pdf_page']})\n\n{u['manual_notes'] or '(no note block)'}\n")
    man["units"].append({"unit": f"mml:{kind}:{k[0]}{k[2:]}", "class": "MANUAL_NOTES", "locator": f"MML 2.pdf PDF p.{u['pdf_page']}", "sha256_16": sha(u["manual_notes"] or "")})

out.append("\n## C. Held rule text, exact boundaries (public law text; amendment state unresolved)\n")
t = R.t
for r in a.rules:
    if r not in R.rules:
        out.append(f"\n### r.{r}: NOT LOCATED in held text (quotes from it will be refused)\n"); man["units"].append({"unit": f"r.{r}", "class": "HELD_RULE", "state": "NOT_LOCATED"}); continue
    x = R.rules[r]
    subs = R.sub_rules(r)
    out.append(f"\n### r.{r} {x['heading']}   addressable units: {', '.join(f'r.{r}({s})' for s in subs) or f'r.{r} only'}\n\n{x['body'].strip()}\n")
    man["units"].append({"unit": f"r.{r}", "class": "HELD_RULE", "sub_rules": subs, "sha256_16": sha(ws(x["body"])), "omitted": x["omitted"]})

out.append("\n## D. Notes printed after each rule in the held India Code edition (public; COMMENTARY, not law; not independent of the manual)\n")
for r in a.rules:
    if r not in R.rules:
        continue
    notes = R.rules[r]["editorial_tail"] or "(none printed)"
    out.append(f"\n### india-code-notes r.{r}\n\n{notes}\n")
    man["units"].append({"unit": f"india-code-notes:r.{r}", "class": "HELD_EDITORIAL_NOTES", "sha256_16": sha(ws(notes))})

out.append("\n## E. Held Army Act section text (public law text)\n")
for s in a.sections:
    f = os.path.join(a.corpus, "sections", "act-army-1950", f"s{s}.json")
    if not os.path.exists(f):
        out.append(f"\n### s.{s}: no held record\n"); man["units"].append({"unit": f"s.{s}", "class": "HELD_SECTION", "state": "RECORD_MISSING"}); continue
    d = json.load(open(f, encoding="utf-8"))
    out.append(f"\n### s.{s}  status {d['status']}  amendment events {len(d['amendment_history'])}\n\n{d['text']}\n")
    man["units"].append({"unit": f"s.{s}", "class": "HELD_SECTION", "status": d["status"], "sha256_16": sha(d["text"])})

os.makedirs(os.path.dirname(a.out), exist_ok=True)
open(a.out, "w", encoding="utf-8", newline="\n").write("\n".join(out))
man["held_rules_document_sha256_16"] = sha(raw); man["rules_not_located"] = R.not_located
json.dump(man, open(a.manifest, "w", encoding="utf-8"), indent=1)
print(a.stage, "units", len(man["units"]), "chars", sum(len(x) for x in out))
