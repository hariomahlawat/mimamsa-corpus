"""r3 identity check (T10/T16): for each R4 run that aligns >= 0.90 with the acquired India Code TA Rules compilation, report
the Manual heading the run sits under (from targets.json) and the compilation heading at the aligned position. Prints
headings (instrument identifiers) and counts only.
usage: MIMAMSA_MIML_STORE=<store> python -I c4_identity_check.py <store> <checkout eb33cf5b> <doclist_acq.json> <r4_idx.json>"""
import collections, difflib, hashlib, json, re, sys
from pathlib import Path

P, CHECKOUT, DOCLIST, R4IDX = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
sys.path.insert(0, str(Path(__file__).resolve().parent))
from c4_notes_lib import strip_notes

fp = json.loads((P / "fingerprints.json").read_text(encoding="utf-8"))
KEY, N, FPS = bytes.fromhex(fp["key_hex"]), fp["n"], set(fp["fingerprints"])
f12 = lambda ws: hashlib.blake2b(" ".join(ws).encode(), digest_size=12, key=KEY).hexdigest()
W = re.compile(r"[a-z0-9]+")
R2 = json.load(open(P / "c4review" / "runs2.json", encoding="utf-8"))
A = json.load(open(P / "c4review" / "runs4_acq.json", encoding="utf-8"))
T = json.load(open(P / "c4review" / "targets.json", encoding="utf-8"))
idx = json.load(open(R4IDX))
d6 = strip_notes(open(json.load(open(DOCLIST))["D06 TA Rules compilation"], encoding="utf-8").read())[0].split("\n")
toks, tl = [], []
for n, l in enumerate(d6):
    for w in W.findall(l.lower()):
        toks.append(w); tl.append(n)
HEAD = re.compile(r"^\s*(APPENDIX\s+[IVXLC]+\b.*|[A-Z][A-Z ,.()\-]{8,90})$")


def head_at(line):
    for j in range(line, -1, -1):
        s = d6[j].strip()
        if HEAD.match(d6[j]) and re.search(r"(RULES|APPENDIX|MODIFICATION|SCHEDULE|ACT)", s):
            return re.sub(r"\s+", " ", s)[:80]


bypath = collections.defaultdict(list)
for i, r in enumerate(R2):
    bypath[r["path"]].append(i)
res = collections.Counter()
for k, i in enumerate(idx):
    if i >= len(R2) or A[i]["fuzzy_token_coverage"] < 0.9 or A[i]["fuzzy_best_doc"] != "D06 TA Rules compilation":
        continue
    r = R2[i]
    tk = [w for line in (CHECKOUT / r["path"]).read_text(encoding="utf-8", errors="replace").splitlines() for w in W.findall(line.lower())]
    pos = [p for p in range(len(tk) - N + 1) if f12(tk[p:p + N]) in FPS]
    spans = []
    for p in pos:
        if spans and p <= spans[-1][1] - N + 1:
            spans[-1][1] = p + N
        else:
            spans.append([p, p + N])
    s, e = spans[bypath[r["path"]].index(i)]
    m = difflib.SequenceMatcher(None, tk[s:e], toks, autojunk=False).find_longest_match(0, e - s, 0, len(toks))
    res[(T[k].get("title"), head_at(tl[m.b]))] += 1
for (a, b), c in res.items():
    print(c, "| manual heading:", a, "| compilation heading at aligned position:", b)
