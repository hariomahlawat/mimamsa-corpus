"""Which held HC/SC judgments match the pipeline relevance filter ONLY through the word 'invalidation'? Read-only.
Patterns copied from pipeline/judgments.py KEYWORDS. Usage: python -I filter_cause.py <cache_root> <records.jsonl> <out.jsonl>"""
import sys, json, re, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
c = Cache(sys.argv[1])
KW = {"army act": r"(?i)\barmy\s+act\b", "air force act": r"(?i)\bair\s+force\s+act\b", "navy act": r"(?i)\bnavy\s+act\b",
      "armed forces tribunal": r"(?i:\barmed\s+forces\s+tribunal\b)|\bAFT\b", "court martial": r"(?i)\bcourt[\s-]+martial\b|\bcourts[\s-]+martial\b",
      "summary of evidence": r"(?i)\bsummary\s+of\s+evidence\b", "disability pension": r"(?i)\bdisability\s+pension\b",
      "entitlement rules": r"(?i)\bentitlement\s+rules\b", "invalided_strict": r"(?i)\binvalided\b|\binvalidment\b|\binvaliding\b",
      "invalidation": r"(?i)\binvalidation\b", "release medical board": r"(?i)\brelease\s+medical\s+board\b"}
KW = {k: re.compile(v) for k, v in KW.items()}
T = collections.Counter(); out = open(sys.argv[3], "w", encoding="utf-8", newline="\n")
for l in open(sys.argv[2], encoding="utf-8"):
    r = json.loads(l); d = r["doc_id"]
    if not d.startswith(("hc-", "sc-")): continue
    try: t = c.read(f"data/text/{d}.txt").decode("utf-8", "replace")
    except Exception: T["no_text"] += 1; continue
    hit = sorted(k for k, rx in KW.items() if rx.search(t))
    g = re.match(r"(hc-[a-z]+|sc)", d).group(1)
    cls = "NO_KEYWORD" if not hit else "ONLY_INVALIDATION" if hit == ["invalidation"] else "OTHER_KEYWORD"
    T[(g, cls)] += 1
    if cls != "OTHER_KEYWORD": out.write(json.dumps({"doc_id": d, "original_sha256": r["original_sha256"], "filter_match": cls, "chars": len(t)}, sort_keys=True) + "\n")
for k, v in sorted(T.items(), key=str): print(v, k)
