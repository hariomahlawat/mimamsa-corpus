"""PRIVATE C4 evidence builder for the 12-word referral. Writes per-run evidence to the private store only.
Prints counts/locator-types only. Never prints manual or file wording."""
import collections, csv, hashlib, json, os, re, sys
from pathlib import Path

REPO_TOOLS = Path(sys.argv[1])          # worktree tools/legal_audit
CHECKOUT = Path(sys.argv[2])            # int-eb33cf5b checkout (read files only)
REF = Path(sys.argv[3])                 # folder with register + findings
PUB = Path(sys.argv[4])                 # miml-public-r2
TIERB = Path(sys.argv[5])               # miml-public-tierB
OUT = Path(sys.argv[6])                 # private output dir (inside store)
sys.path.insert(0, str(REPO_TOOLS))
import miml_store as S

store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
fp = json.loads((store.root / "fingerprints.json").read_text(encoding="utf-8"))
KEY, N, FPS = bytes.fromhex(fp["key_hex"]), int(fp["n"]), set(fp["fingerprints"])
WORD = re.compile(r"[a-z0-9]+")


def f12(ws):
    return hashlib.blake2b(" ".join(ws).encode("utf-8"), digest_size=12, key=KEY).hexdigest()

if os.environ.get("C4_MODE") == "short":
    _d = json.loads((store.root / "disclosure_index.json").read_text(encoding="utf-8"))
    KEY, N = bytes.fromhex(_d["key_hex"]), int(_d["n"])
    FPS = {int(h, 16) for hs in _d["grams_by_region"].values() for h in hs}
    def f12(ws):
        return int.from_bytes(hashlib.blake2b(" ".join(ws).encode(), digest_size=8, key=KEY).digest(), "big")


def toks_lines(text):
    t, l = [], []
    for ln, line in enumerate(text.splitlines(), 1):
        for w in WORD.findall(line.lower()):
            t.append(w); l.append(ln)
    return t, l


# ---- manual renditions
NAMES = {}
for e in store.events():
    if e.get("kind") == "ADMIT_ORIGINAL":
        NAMES[e["rendition_id"]] = e["filename"]
man = {}
for rid, r in store.renditions().items():
    text = store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD")
    lines = text.split("\n")
    # page of each line (form feeds)
    page_of, p = [], 1
    for line in lines:
        page_of.append(p)
        p += line.count("\f")
    t, l = toks_lines(text.replace("\f", "\n"))  # keep line numbering aligned: \f inside lines -> pdftotext puts \f at line start
    man[rid] = {"name": NAMES[rid], "lines": lines, "page_of": page_of, "tok": t, "tline": l}
# Fix: page/line alignment when \f replaced by \n changes line count; recompute with raw splitlines of text without \f
for rid, m in man.items():
    raw = store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD")
    lines, page_of, p = [], [], 1
    for line in raw.split("\n"):
        p += line.count("\f")
        lines.append(line.replace("\f", ""))
        page_of.append(p)
    t, l = toks_lines("\n".join(lines))
    m.update(lines=lines, page_of=page_of, tok=t, tline=l)

loc = collections.defaultdict(list)   # fp -> [(rid, tokidx)]
for rid, m in man.items():
    t = m["tok"]
    for i in range(len(t) - N + 1):
        h = f12(t[i:i + N])
        if h in FPS and len(loc[h]) < 6:
            loc[h].append((rid, i))

PROV = re.compile(r"^\s{0,60}(?:\d{0,2}\s?\[)?\s?\d{1,3}[A-Z]{0,2}\s?\.\s{0,3}[A-Z\[].{0,140}?\.\s?[—–-]{1,2}")
BAD = re.compile(r"^\s*\d{1,3}[A-Z]{0,2}\s?\.\s{0,3}(Sub-?sec|Sub-?rule|Clause|Clauses|See|As to|This|For|The |In |A |An |It |If |When|Where|Under)")
NOTES = re.compile(r"^\s*NOTES?\s*\.?\s*$")
FOOT = re.compile(r"(?i)\b(subs\.|ins\.|omitted|added by|vide|w\.?\s?e\.?\s?f|s\.\s?r\.\s?o|substituted|inserted)\b")
PRIORITY = ["MML 2.pdf", "MML vol 2(AA).pdf", "MML vol 2(AA).doc.doc", "MML vol 2(AR).doc-1.doc", "MML vol 2(AR).doc.doc",
            "MML 1.doc", "MML vol 3.pdf.pdf", "MML vol 3.doc.doc"]


def manual_kind(rid, tokidx):
    m = man[rid]; name = m["name"]; ln = m["tline"][tokidx]  # 1-based line
    page = m["page_of"][ln - 1]
    if name == "MML 1.doc":
        return "PART_I_COMMENTARY", page, ln
    if name.startswith("MML vol 3"):
        return "VOL3_REPRODUCED_OTHER_INSTRUMENT", page, ln
    if name == "MML 2.pdf" and 232 <= page <= 327:
        return "APPENDIX_FORMS", page, ln
    if name == "MML 2.pdf" and 329 <= page <= 339:
        return "GENERAL_INDEX", page, ln
    if FOOT.search(m["lines"][ln - 1]) and len(m["lines"][ln - 1].strip()) < 200:
        foot = True
    else:
        foot = False
    # walk back: NOTES heading seen before a provision heading => inside notes
    for j in range(ln - 1, max(-1, ln - 1500), -1):
        s = m["lines"][j]
        if NOTES.match(s):
            return ("NOTES_COMMENTARY", page, ln)
        if PROV.match(s) and not BAD.match(s) and j < ln - 1:
            return ("AMENDMENT_FOOTNOTE" if foot else "REPRODUCED_LEGAL_TEXT", page, ln)
    return ("AMENDMENT_FOOTNOTE" if foot else "UNPLACED", page, ln)


# ---- public statutory 6-gram set (for near-public check) and C5 undocumented exact 12-grams
def grams6(t):
    return {hashlib.blake2b(" ".join(t[i:i + 6]).encode(), digest_size=8).digest() for i in range(len(t) - 5)}


pub6 = set()
doc6 = {}
def adddoc(name, t):
    g = grams6(t); doc6.setdefault(name, set()).update(g); return g
STAT = re.compile(r"^(act-|rules-|regs-|notif-|xorder-|ref-)")
for d in (PUB / "held_filtered").iterdir():
    for root, _, fns in os.walk(d):
        for fn in fns:
            p = Path(root) / fn
            if fn.endswith(".json"):
                try:
                    j = json.loads(p.read_text(encoding="utf-8"))
                    pub6 |= adddoc("sections/" + p.parent.name, WORD.findall(f"{j.get('heading') or ''} {j.get('text') or ''}".lower()))
                except Exception:
                    pass
            elif fn.endswith(".txt") and STAT.match(fn):
                pub6 |= adddoc("text/" + fn, WORD.findall(p.read_text(encoding="utf-8", errors="replace").lower()))
for p in (PUB / "held_pdf_text").rglob("*.txt"):
    pub6 |= adddoc("c5_documented/" + p.name, WORD.findall(p.read_text(encoding="utf-8", errors="replace").lower()))
documented = {p.name for p in (PUB / "held_pdf_text").rglob("*.txt")}
undoc12, undoc6 = set(), set()
for p in (TIERB / "held_pdf_text").rglob("*.txt"):
    if p.name in documented:
        continue
    t = WORD.findall(p.read_text(encoding="utf-8", errors="replace").lower())
    undoc12 |= {f12(t[i:i + N]) for i in range(len(t) - N + 1)}
    undoc6 |= grams6(t)
judg6 = set()  # held judgments: near-match signal for quotations in judgments
for root, _, fns in os.walk(PUB / "held_filtered"):
    for fn in fns:
        if re.match(r"(sc|hc|aft)-", fn) and fn.endswith(".txt"):
            judg6 |= grams6(WORD.findall((Path(root) / fn).read_text(encoding="utf-8", errors="replace").lower()))
for p in (PUB / "acquired_bodies").rglob("*.txt"):
    judg6 |= grams6(WORD.findall(p.read_text(encoding="utf-8", errors="replace").lower()))

# ---- scan referred files
reg = list(csv.DictReader(open(REF / "C4_REFERRAL_REGISTER_eb33cf5b.csv", encoding="utf-8")))
OUT.mkdir(exist_ok=True)
runs_out, summary = [], {}
for row in reg:
    if bool(int(row["fp12_matches"] or 0)) == (os.environ.get("C4_MODE") == "short"):
        continue
    path = row["path"]
    text = (CHECKOUT / path).read_bytes().decode("utf-8", errors="replace")
    t, l = toks_lines(text)
    pos = [i for i in range(len(t) - N + 1) if f12(t[i:i + N]) in FPS]
    runs = []
    for p in pos:
        if runs and p <= runs[-1][1] - N + 1 and os.environ.get("C4_MODE") != "short" or runs and p == runs[-1][1] - N + 1:
            runs[-1][1] = p + N
        else:
            runs.append([p, p + N])
    kinds = collections.Counter(); near = []; recs = []
    for s, e in runs:
        hits = [h for i in range(s, e - N + 1) for h in loc.get(f12(t[i:i + N]), [])]
        if hits:
            hits.sort(key=lambda x: PRIORITY.index(man[x[0]]["name"]))
            k, page, ln = manual_kind(*hits[0])
            rend = man[hits[0][0]]["name"]
            all_kinds = sorted({manual_kind(*h)[0] for h in hits[:12]})
        else:
            k, page, ln, rend, all_kinds = "NOT_LOCATED", None, None, None, []
        span = t[s:e]
        g = grams6(span)
        frac_pub = round(len(g & pub6) / len(g), 2) if g else 0
        frac_undoc = round(len(g & undoc6) / len(g), 2) if g else 0
        frac_judg = round(len(g & judg6) / len(g), 2) if g else 0
        exact_undoc = any(f12(span[i:i + N]) in undoc12 for i in range(len(span) - N + 1))
        best = max(doc6, key=lambda d: len(g & doc6[d])) if g and frac_pub > 0 else None
        best_frac = round(len(g & doc6[best]) / len(g), 2) if best else 0
        r = {"closest_public_doc": best, "closest_public_frac": best_frac, "path": path, "file_line": l[s], "run_words": e - s, "manual_kind": k, "manual_kinds_any": all_kinds,
             "rendition": rend, "manual_page": page, "manual_line": ln, "near_public_statutory_6gram_frac": frac_pub,
             "near_undocumented_c5_6gram_frac": frac_undoc, "exact_12_in_undocumented_c5": exact_undoc,
             "near_judgment_6gram_frac": frac_judg}
        recs.append(r); kinds[k] += 1
    runs_out += recs
    summary[path] = {"v3": row["v3"], "fp12": int(row["fp12_matches"]), "runs": len(runs), "kinds": dict(kinds),
                     "max_run": max((e - s for s, e in runs), default=0),
                     "runs_near_public_ge_0.8": sum(1 for r in recs if r["near_public_statutory_6gram_frac"] >= 0.8),
                     "runs_near_judgment_ge_0.8": sum(1 for r in recs if r["near_judgment_6gram_frac"] >= 0.8),
                     "runs_in_undoc_c5": sum(1 for r in recs if r["exact_12_in_undocumented_c5"] or r["near_undocumented_c5_6gram_frac"] >= 0.8)}
(OUT / "runs.json").write_text(json.dumps(runs_out, indent=1), encoding="utf-8")
(OUT / "files.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
print(json.dumps({"files": len(summary), "runs": len(runs_out), "fp12_total": sum(v["fp12"] for v in summary.values()),
                  "kinds": dict(collections.Counter(r["manual_kind"] for r in runs_out))}))
