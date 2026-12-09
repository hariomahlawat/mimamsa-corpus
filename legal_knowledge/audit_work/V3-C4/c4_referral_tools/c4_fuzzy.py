"""PRIVATE stage 2: OCR-tolerant alignment of each referred run against named verified public documents.
Adds best_doc_fuzzy / fuzzy_ratio to runs.json (written as runs2.json in the private folder). Prints counts only."""
import collections, difflib, hashlib, json, os, re, sys
from pathlib import Path

REPO_TOOLS, CHECKOUT, PUB, OUT = map(Path, sys.argv[1:5])
sys.path.insert(0, str(REPO_TOOLS))
import miml_store as S
sys.path.insert(0, str(Path(__file__).resolve().parent))
from c4_notes_lib import strip_notes
store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
fp = json.loads((store.root / "fingerprints.json").read_text(encoding="utf-8"))
KEY, N, FPS = bytes.fromhex(fp["key_hex"]), int(fp["n"]), set(fp["fingerprints"])
WORD = re.compile(r"[a-z0-9]+")
f12 = lambda ws: hashlib.blake2b(" ".join(ws).encode(), digest_size=12, key=KEY).hexdigest()

if os.environ.get("C4_MODE") == "short":
    _d = json.loads((store.root / "disclosure_index.json").read_text(encoding="utf-8"))
    KEY, N = bytes.fromhex(_d["key_hex"]), int(_d["n"])
    FPS = {int(h, 16) for hs in _d["grams_by_region"].values() for h in hs}
    def f12(ws):
        return int.from_bytes(hashlib.blake2b(" ".join(ws).encode(), digest_size=8, key=KEY).digest(), "big")

# candidate verified public documents (statutory + judgments), positional 4-gram index
docs = {}
for p in (PUB / "held_pdf_text").glob("*.txt"):
    docs["c5_documented/" + p.name] = WORD.findall(p.read_text(encoding="utf-8", errors="replace").lower())
STAT = re.compile(r"^(act-|rules-|regs-|notif-|xorder-|ref-)")
for root, _, fns in os.walk(PUB / "held_filtered"):
    for fn in fns:
        p = Path(root) / fn
        if fn.endswith(".txt") and (STAT.match(fn) or re.match(r"(sc|hc|aft)-", fn)):
            _t = p.read_text(encoding="utf-8", errors="replace")
            if os.environ.get("C4_STRIP_NOTES") and STAT.match(fn):
                _t, _n = strip_notes(_t)
                if _n:
                    print(json.dumps({"notes_stripped_from": fn, "lines": _n}), flush=True)
            docs["text/" + fn] = WORD.findall(_t.lower())
        elif fn.endswith(".json"):
            try:
                j = json.loads(p.read_text(encoding="utf-8"))
                docs.setdefault("sections/" + p.parent.name, []).extend(WORD.findall(f"{j.get('heading') or ''} {j.get('text') or ''}".lower()))
            except Exception:
                pass
for p in (PUB / "acquired_bodies").glob("*.txt"):
    docs["acquired_judgment/" + p.name] = WORD.findall(p.read_text(encoding="utf-8", errors="replace").lower())
if os.environ.get("C4_DOC_LIST"):
    _dl = json.load(open(os.environ["C4_DOC_LIST"], encoding="utf-8"))
    docs = {}
    for _lab, _p in _dl.items():
        _p = Path(_p)
        if _p.is_dir():
            _t = " ".join(f"{(j := json.loads(x.read_text(encoding='utf-8'))).get('heading') or ''} {j.get('text') or ''}" for x in sorted(_p.glob("*.json")))
        else:
            _t = _p.read_text(encoding="utf-8", errors="replace")
            if os.environ.get("C4_STRIP_NOTES"):
                _t = strip_notes(_t)[0]
        docs[_lab] = WORD.findall(_t.lower())
    print(json.dumps({"doc_list": len(docs)}), flush=True)
idx = collections.defaultdict(list)
for d, t in docs.items():
    for i in range(len(t) - 3):
        h = hash((t[i], t[i + 1], t[i + 2], t[i + 3]))
        idx[h].append((d, i))
print(json.dumps({"docs": len(docs), "index_keys": len(idx)}), flush=True)

R = json.load(open(OUT / "runs.json", encoding="utf-8"))
byfile = collections.defaultdict(list)
for r in R:
    byfile[r["path"]].append(r)
for path, rs in byfile.items():
    text = (CHECKOUT / path).read_bytes().decode("utf-8", errors="replace")
    t, l = [], []
    for ln, line in enumerate(text.splitlines(), 1):
        for w in WORD.findall(line.lower()):
            t.append(w); l.append(ln)
    pos = [i for i in range(len(t) - N + 1) if f12(t[i:i + N]) in FPS]
    runs = []
    for p in pos:
        if runs and p <= runs[-1][1] - N + 1 and os.environ.get("C4_MODE") != "short" or runs and p == runs[-1][1] - N + 1:
            runs[-1][1] = p + N
        else:
            runs.append([p, p + N])
    assert len(runs) == len(rs), path
    for (s, e), r in zip(runs, rs):
        span = t[s:e]
        votes = collections.Counter()
        for i in range(len(span) - 3):
            for d, j in idx.get(hash(tuple(span[i:i + 4])), [])[:400]:
                votes[(d, j - i)] += 1
        best = (0.0, None)
        for (d, off), _ in votes.most_common(8):
            dt = docs[d]
            a, b = max(0, off - 5), min(len(dt), off + len(span) + 5)
            ratio = difflib.SequenceMatcher(None, span, dt[a:b], autojunk=False).find_longest_match  # noqa
            sm = difflib.SequenceMatcher(None, span, dt[a:b], autojunk=False)
            matched = sum(m.size for m in sm.get_matching_blocks())
            rr = matched / len(span)
            if rr > best[0]:
                best = (round(rr, 3), d)
        r["fuzzy_token_coverage"], r["fuzzy_best_doc"] = best
json.dump(R, open(OUT / os.environ.get("C4_OUT_NAME", "runs2.json"), "w", encoding="utf-8"), indent=1)
b = lambda x: ">=0.9" if x >= 0.9 else "0.8-0.9" if x >= 0.8 else "0.6-0.8" if x >= 0.6 else "<0.6"
for k in sorted({r["manual_kind"] for r in R}):
    rs = [r for r in R if r["manual_kind"] == k]
    print(k, len(rs), dict(collections.Counter(b(r["fuzzy_token_coverage"]) for r in rs)))
