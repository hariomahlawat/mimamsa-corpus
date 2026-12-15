"""Relevance signal and provision-citation map over the qualified pool. Read-only; a screen for item review, not a
relevance decision. Usage: python -I authority_map.py <cache_root> <pool.jsonl> <out_dir>"""
import sys, json, re, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
c = Cache(sys.argv[1]); P = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]; out = Path(sys.argv[3]); out.mkdir(exist_ok=True)
CORE = {"army_act": r"army\s+act", "air_force_act": r"air\s+force\s+act", "navy_act": r"navy\s+act", "aft": r"armed\s+forces\s+tribunal",
        "court_martial": r"court[\s-]*martial", "summary_of_evidence": r"summary\s+of\s+evidence", "disability_pension": r"disability\s+(pension|element)",
        "entitlement_rules": r"entitlement\s+rules", "invalided": r"invalided|invalidment|invaliding", "medical_board": r"release\s+medical\s+board|invaliding\s+medical\s+board",
        "pension_regs": r"pension\s+regulations\s+for\s+the\s+(army|air\s+force)|navy\s*\(pension\)", "army_rules": r"army\s+rules?\b", "court_of_inquiry": r"court\s+of\s+inquiry"}
WEAK = {"service_words": r"\b(indian\s+army|air\s+force|indian\s+navy|armed\s+forces|ex-?servicem[ae]n|jawan|sepoy|havildar|naik|subedar|commanding\s+officer|territorial\s+army|defence\s+services|ministry\s+of\s+defence)\b",
        "other_forces": r"\b(crpf|central\s+reserve\s+police|bsf|border\s+security\s+force|cisf|itbp|ssb|sashastra|assam\s+rifles|coast\s+guard)\b"}
NUMS = r"((?<!\d)\d{1,3}[A-Z]?(?![\dA-Za-z])(?:\s*\(\w{1,3}\))*)"
LIST = NUMS + r"(?:\s*(?:,|and|&|read\s+with|r/w|to)\s*" + NUMS + r")*"
PAT = [("act-army-1950", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+Army\s+Act"), ("act-army-1950", "s", rf"Army\s+Act(?:,?\s*1950)?\s*,?\s*[Ss]ections?\s+({LIST})"),
       ("act-air-force-1950", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+Air\s+Force\s+Act"), ("act-navy-1957", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+Navy\s+Act"),
       ("act-armed-forces-tribunal-2007", "s", rf"[Ss]ections?\s+({LIST})\s+of\s+the\s+(?:Armed\s+Forces\s+Tribunal|AFT)\s+Act"),
       ("rules-army-rules-1954", "r", rf"[Rr]ules?\s+({LIST})\s+of\s+the\s+Army\s+Rules"), ("rules-army-rules-1954", "r", rf"Army\s+Rule\s+({LIST})"), ("rules-army-rules-1954", "r", rf"Army\s+Rules,?\s*1954\s*,?\s*[Rr]ules?\s+({LIST})")]
rows = []; cite = collections.defaultdict(lambda: collections.Counter())
for p in P:
    d = p["doc_id"]
    if not d.startswith(("hc-", "sc-", "aft-", "c13")): continue
    try: t = c.read(f"data/text/{d}.txt").decode("utf-8", "replace")
    except Exception: rows.append({"doc_id": d, "error": "no text"}); continue
    flat = re.sub(r"\s+", " ", t); low = flat.lower()
    core = {k: len(re.findall(rx, low)) for k, rx in CORE.items()}; core = {k: v for k, v in core.items() if v}
    weak = {k: len(re.findall(rx, low)) for k, rx in WEAK.items()}; weak = {k: v for k, v in weak.items() if v}
    cited = collections.Counter()
    for doc, unit, rx in PAT:
        for m in re.finditer(rx, flat):
            for n in re.findall(r"(?<![\d(])\d{1,3}[A-Z]?(?![\dA-Za-z)])", m.group(1)):
                if 0 < int(re.match(r"\d+", n).group()) <= 205: cited[f"{doc}#{unit}{n}"] += 1
    for k, v in cited.items(): cite[k][d] = v
    sig = "CORE" if core else "SERVICE_WORDS_ONLY" if weak.get("service_words") else "OTHER_FORCE_ONLY" if weak else "NONE"
    rows.append({"doc_id": d, "original_sha256": p["original_sha256"], "completeness_rule": p["completeness_rule"], "chars": len(flat), "signal": sig,
                 "core_terms": core, "weak_terms": weak, "provisions_cited": dict(cited)})
with open(out / "POOL_RELEVANCE_SIGNAL.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in rows: f.write(json.dumps(r, sort_keys=True) + "\n")
with open(out / "PROVISION_AUTHORITY_MAP.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for k in sorted(cite, key=lambda k: (-len(cite[k]), k)):
        f.write(json.dumps({"provision_id": k, "quotable_judgments_citing": len(cite[k]), "judgments": [{"doc_id": d, "mentions": n} for d, n in cite[k].most_common(40)]}, sort_keys=True) + "\n")
g = lambda d: re.match(r"(aft-[a-z]+|hc-[a-z]+|sc|c13)", d).group(1)
T = collections.Counter((g(r["doc_id"]), r.get("signal")) for r in rows)
for k, v in sorted(T.items()): print(v, k)
print("provisions with >=1 quotable authority:", len(cite), "top:", [(k.split("#")[0][:14] + "#" + k.split("#")[1], len(v)) for k, v in sorted(cite.items(), key=lambda kv: -len(kv[1]))[:14]])
