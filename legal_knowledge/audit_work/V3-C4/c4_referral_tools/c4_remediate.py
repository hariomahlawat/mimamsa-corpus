"""Replace MANUAL_DERIVED (rule R2) runs in referred files with Manual locators. Additive, in-place in the working tree.
Only R2 runs are touched; R1/R3/R4 runs and all other content stay byte-identical.
A run is replaced segment by segment: segments never cross a structural character (quote, comma, newline, tab, |, brackets,
braces, colon, semicolon, backslash), so CSV cells, JSON strings and code literals keep their structure.
Prints paths and counts only."""
import collections, hashlib, json, os, re, sys
from pathlib import Path

TOOLS, REPO, RUNS = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(TOOLS))
import miml_store as S
store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
fp = json.loads((store.root / "fingerprints.json").read_text(encoding="utf-8"))
KEY, N, FPS = bytes.fromhex(fp["key_hex"]), int(fp["n"]), set(fp["fingerprints"])
f12 = lambda ws: hashlib.blake2b(" ".join(ws).encode(), digest_size=12, key=KEY).hexdigest()
WORD = re.compile(r"[a-z0-9]+")
STRUCT = re.compile(r"[\"',\n\r\t|\[\]{}:;\\]")
COMM = {"NOTES_COMMENTARY", "PART_I_COMMENTARY"}
SHA = {}
for e in store.events():
    if e.get("kind") == "ADMIT_ORIGINAL":
        SHA[e["filename"]] = e.get("original_sha256", e.get("sha256", ""))[:8]


def is_r2(r):
    return r["fuzzy_token_coverage"] < 0.90 and r["manual_kind"] in COMM and r["fuzzy_token_coverage"] < 0.60 and r["run_words"] >= 12


R = json.load(open(RUNS, encoding="utf-8"))
byfile = collections.defaultdict(list)
for r in R:
    byfile[r["path"]].append(r)
targets = sorted(p for p, rs in byfile.items() if any(is_r2(r) for r in rs))
report = {}
for path in targets:
    fpath = REPO / path
    raw = fpath.read_bytes()
    text = raw.decode("utf-8")  # strict: refuse to touch a file that is not valid UTF-8
    low = text.lower()
    assert len(low) == len(text), path
    toks = [(m.start(), m.end(), m.group()) for m in WORD.finditer(low)]
    t = [x[2] for x in toks]
    pos = [i for i in range(len(t) - N + 1) if f12(t[i:i + N]) in FPS]
    runs = []
    for p in pos:
        if runs and p <= runs[-1][1] - N + 1:
            runs[-1][1] = p + N
        else:
            runs.append([p, p + N])
    rs = byfile[path]
    assert len(runs) == len(rs), (path, len(runs), len(rs))
    edits = []
    for (s, e), r in zip(runs, rs):
        assert toks[s][0] is not None
        if not is_r2(r):
            continue
        span_hash = hashlib.sha256(" ".join(t[s:e]).encode()).hexdigest()[:12]
        loc = (f"[MML locator {r['rendition']} (orig sha256 {SHA.get(r['rendition'], '?')}) p.{r['manual_page']} "
               f"region {r['manual_kind']} - wording withheld C4 2026-12-09 span-sha256 {span_hash}]")
        seg_start = s
        for i in range(s, e):
            last = i == e - 1
            if last or STRUCT.search(text[toks[i][1]:toks[i + 1][0]]):
                a, b = toks[seg_start][0], toks[i][1]
                edits.append((a, b, loc if seg_start == s else "[cont.]"))
                seg_start = i + 1
    for a, b, rep in sorted(edits, reverse=True):
        text = text[:a] + rep + text[b:]
    fpath.write_bytes(text.encode("utf-8"))
    report[path] = {"r2_runs": sum(is_r2(r) for r in rs), "segments_replaced": len(edits)}
print(json.dumps({"files": len(report), "by_file": report}, indent=1))
