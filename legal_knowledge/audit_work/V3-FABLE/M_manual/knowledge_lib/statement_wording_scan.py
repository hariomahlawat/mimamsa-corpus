"""Find public statements that share a long run of words with manual text that is not held public law.

The evidence checker limits manual wording against the unit index. This scan uses the full private manual text (which is wider) and
removes every 9-word run that occurs in held Acts, rules and regulations. A statement (not a quote of held law) with a surviving run of
13 words or more is listed in WITHHELD_STATEMENTS.json; sanitise_candidates.py then keeps that statement out of the Git copy.
Output holds candidate ids and run lengths only.

  python -I statement_wording_scan.py <public candidates.json> [...]      (writes WITHHELD_STATEMENTS.json beside this file)
"""
import glob, json, os, re, sys
PRIV = "E:/Mimamsa-Data/v3-fable/mml/derived"
words = lambda s: re.findall(r"[a-z0-9]+", (s or "").lower())
MAN = set()
for f in glob.glob(PRIV + "/*.txt"):
    w = words(open(f, encoding="utf-8", errors="replace").read())
    MAN |= {tuple(w[i:i + 9]) for i in range(len(w) - 8)}
C = "E:/Mimamsa-Data/v3-fable/corpus/data"
PUB = set()
for f in glob.glob(C + "/sections/*/*.json") + glob.glob(C + "/text/rules-*.txt") + glob.glob(C + "/text/act-*.txt") + glob.glob(C + "/text/reg*.txt"):
    w = words(open(f, encoding="utf-8", errors="replace").read())
    PUB |= {tuple(w[i:i + 9]) for i in range(len(w) - 8)}
MAN -= PUB
print("manual grams", len(MAN))


def runs(s):
    w = words(s); hit = [tuple(w[i:i + 9]) in MAN for i in range(len(w) - 8)]
    out, i = [], 0
    while i < len(hit):
        if hit[i]:
            j = i
            while j < len(hit) and hit[j]:
                j += 1
            out.append(j - i + 8); i = j
        else:
            i += 1
    return out


def walk(o, path=""):
    if isinstance(o, str):
        yield path, o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, path + "." + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, path + f"[{i}]")


HERE = os.path.dirname(os.path.abspath(__file__))
WF = os.path.join(HERE, "WITHHELD_STATEMENTS.json")
W = json.load(open(WF, encoding="utf-8")) if os.path.exists(WF) else {"note": "Statements kept out of the Git copy because they share a run of 13 or more words with manual text that is not held public law. Ids and run lengths only. Entries are never removed by the scan.", "withheld": {}}
for f in sys.argv[1:]:
    D = json.load(open(f, encoding="utf-8"))
    for c in D["candidates"]:
        for p, s in walk(c):
            r = [x for x in runs(s) if x >= 13] if not p.endswith('.quote') else []
            if r:
                print(os.path.basename(os.path.dirname(f)), c.get("id"), p, r, len(words(s)))
                W["withheld"][c["id"]] = {"field": p.lstrip("."), "longest_run_words": max(r)}
json.dump(W, open(WF, "w", encoding="utf-8", newline=chr(10)), indent=1, sort_keys=True)
