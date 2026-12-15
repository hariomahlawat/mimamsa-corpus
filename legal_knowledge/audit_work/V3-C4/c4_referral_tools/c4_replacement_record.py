"""Per-run replacement record for the C4 remediation (owner decision 1, 2026-12-09). No wording: locators, hashes, counts.
Recomputes each R2 run's span from the pre-remediation tree, the Manual paragraph number preceding the run (number only),
and writes a CSV."""
import collections, csv, hashlib, json, os, re, sys
from pathlib import Path

TOOLS, BEFORE, RUNS, REG, OUTCSV = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5])
REMEDIATION_COMMIT = sys.argv[6]
sys.path.insert(0, str(TOOLS))
import miml_store as S
store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
fp = json.loads((store.root / "fingerprints.json").read_text(encoding="utf-8"))
KEY, N, FPS = bytes.fromhex(fp["key_hex"]), int(fp["n"]), set(fp["fingerprints"])
f12 = lambda ws: hashlib.blake2b(" ".join(ws).encode(), digest_size=12, key=KEY).hexdigest()
WORD = re.compile(r"[a-z0-9]+")
PARA = re.compile(r"^\s{0,12}(\d{1,3})\s?\.\s+\S")
COMM = {"NOTES_COMMENTARY", "PART_I_COMMENTARY"}
is_r2 = lambda r: r["manual_kind"] in COMM and r["fuzzy_token_coverage"] < 0.60 and r["run_words"] >= 12

names, osha = {}, {}
for e in store.events():
    if e.get("kind") == "ADMIT_ORIGINAL":
        names[e["rendition_id"]] = e["filename"]; osha[e["filename"]] = e["sha256"]
mlines = {}
for rid in store.renditions():
    raw = store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD")
    mlines[names[rid]] = [l.replace("\f", "") for l in raw.split("\n")]


def para_of(rend, line):
    ls = mlines.get(rend) or []
    for j in range(min(line, len(ls)) - 1, max(-1, line - 400), -1):
        m = PARA.match(ls[j])
        if m:
            return m.group(1)
    return ""


added = {r["path"]: r["added_by_commit"].split("|")[0] for r in csv.DictReader(open(REG, encoding="utf-8"))}
R = json.load(open(RUNS, encoding="utf-8"))
by = collections.defaultdict(list)
for r in R:
    by[r["path"]].append(r)
rows = []
for path, rs in sorted(by.items()):
    if not any(is_r2(r) for r in rs):
        continue
    text = (BEFORE / path).read_bytes().decode("utf-8", errors="replace").lower()
    t = WORD.findall(text)
    pos = [i for i in range(len(t) - N + 1) if f12(t[i:i + N]) in FPS]
    runs = []
    for p in pos:
        if runs and p <= runs[-1][1] - N + 1:
            runs[-1][1] = p + N
        else:
            runs.append([p, p + N])
    assert len(runs) == len(rs)
    for (s, e), r in zip(runs, rs):
        if not is_r2(r):
            continue
        rows.append({"path": path, "file_line_before": r["file_line"], "run_words": e - s, "reason_code": "R2_MANUAL_COMMENTARY_NO_VERIFIED_PUBLIC_SOURCE",
                     "manual_rendition": r["rendition"], "manual_original_sha256": osha.get(r["rendition"], ""),
                     "manual_page": r["manual_page"], "manual_para_candidate": para_of(r["rendition"], r["manual_line"]),
                     "manual_region": r["manual_kind"], "edition_status": "UNVERIFIED (edition and authenticity not established)",
                     "replaced_span_sha256_12": hashlib.sha256(" ".join(t[s:e]).encode()).hexdigest()[:12],
                     "file_added_by_commit": added.get(path, ""), "replaced_in_commit": REMEDIATION_COMMIT,
                     "decision_ref": "legal_knowledge/audit_work/V3-C4/MIML_REMEDIATION_RECORD_2026-12-09.md"})
with open(OUTCSV, "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
c = collections.Counter(r["path"] for r in rows)
print(json.dumps({"runs": len(rows), "files": len(c), "words": sum(r["run_words"] for r in rows),
                  "para_found": sum(bool(r["manual_para_candidate"]) for r in rows)}))
