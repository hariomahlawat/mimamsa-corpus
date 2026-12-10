"""Classify MIML release-gate findings (read-only; store only via miml_index_pin.verify). Output: counts, hashes, paths."""
import collections, hashlib, json, re, sqlite3, sys
from pathlib import Path
from urllib.parse import urlparse

REPO = Path(sys.argv[1]); TREE = Path(sys.argv[2]); GATE = Path(sys.argv[3]); TSV = Path(sys.argv[4]); OUT = Path(sys.argv[5])
sys.path.insert(0, str(REPO / "tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G, miml_surfaces as S, miml_disclosure_check as D  # noqa

v12 = P.verify(__import__("os").environ["MIMAMSA_MIML_STORE"], "fingerprints"); fps = set(v12["parsed"]["fingerprints"]); key = v12["key"]; n = int(v12["parsed"]["n"])
v9 = P.verify(__import__("os").environ["MIMAMSA_MIML_STORE"], "disclosure_index"); grams, key9 = D.grams_of(v9["parsed"]), v9["key"]
gate = json.loads(GATE.read_text(encoding="utf-8"))
units = sorted({f["path"] for f in gate["findings"]})

docs = {}
for l in (TREE / "data/documents.jsonl").open(encoding="utf-8"):
    d = json.loads(l); docs[d["doc_id"]] = d
dbp = TREE / "accelerators/text-store/text.sqlite"
db = sqlite3.connect(f"file:{dbp.as_posix()}?mode=ro", uri=True)
di2doc = dict(db.execute("select di, doc_id from docs").fetchall())
tsv_sha = {r.split("\t")[2] for r in TSV.read_text(encoding="utf-8").splitlines()[1:]}
tsv_names = {r.split("\t")[1].rsplit("/", 1)[-1] for r in TSV.read_text(encoding="utf-8").splitlines()[1:]}

def unit_bytes(u):
    if "!" in u:
        c, m = u.split("!", 1)
        for name, data in S.expand_path(TREE / c, c, {}):
            if name == u:
                return data
        raise KeyError(u)
    return (TREE / u).read_bytes()

def matches(text):
    toks, lines = G._tokens_with_lines(text)
    pos = [i for i in range(len(toks) - n + 1) if G._fp(key, toks[i:i + n]) in fps]
    hits, last = 0, -1
    for p in pos:
        if lines[p] != last:
            hits += 1; last = lines[p]
    runs, e = 0, -1
    for p in pos:
        if p > e:
            runs += 1
        e = max(e, p + n - 1)
    return toks, pos, hits, runs

OFFICIAL_HOSTS = ("indiacode.gov.in", "egazette.gov.in", "aftrbghy.nic.in", "indian-high-court-judgments.s3.ap-south-1.amazonaws.com",
                  "indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com", "archive.org")
res, stmt_fps_cache = [], None

def statute_fp_index():
    """12-gram residue fingerprints occurring in tree text/ files of official primary statutory/notification documents."""
    idx = collections.defaultdict(set)
    for p in sorted((TREE / "text").glob("*.txt")):
        doc = docs.get(p.stem)
        if not doc or doc["doc_type"] not in ("act", "rules", "regulations", "notification"):
            continue
        toks, _ = G._tokens_with_lines(p.read_bytes().decode("utf-8", "replace"))
        for i in range(len(toks) - n + 1):
            f = G._fp(key, toks[i:i + n])
            if f in fps:
                idx[f].add(p.stem)
    return idx

for u in units:
    data = unit_bytes(u)
    text = data.decode("utf-8", "replace")
    toks, pos, hits, runs = matches(text)
    r9 = D.scan_text(u, text, grams, key9) or {}
    rec = {"unit": u, "unit_sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "shingle_hits_full": hits,
           "shingle_runs": runs, "longest_9gram_run": r9.get("longest_run", 0),
           "gate_reported": sum(1 for f in gate["findings"] if f["path"] == u)}
    doc_id = None
    if u.startswith("text/"):
        doc_id = Path(u).stem
    elif u.startswith("accelerators/text-store/text.sqlite!texts#"):
        doc_id = di2doc.get(int(u.rsplit("#", 1)[1]))
        t = TREE / "text" / f"{doc_id}.txt"
        rec["sqlite_row_equals_text_file"] = t.exists() and hashlib.sha256(t.read_bytes()).hexdigest() == rec["unit_sha256"]
    rec["doc_id"] = doc_id
    if doc_id and doc_id in docs:
        d = docs[doc_id]; pv = d["provenance"]
        host = urlparse(pv.get("source_url") or "").hostname
        rec.update({"doc_type": d["doc_type"], "issuing_authority": d.get("issuing_authority"), "source_system": pv["source_system"],
                    "source_host": host, "official_host": host in OFFICIAL_HOSTS, "acquisition_channel": pv["acquisition_channel"],
                    "raw_sha256": d["source_copy"]["sha256"], "eligibility": d["restriction"]["eligibility"],
                    "access_marking": d["restriction"]["access_marking"], "hf_revision": (pv.get("hf") or {}).get("revision"),
                    "in_public_inventory_by_sha": rec["unit_sha256"] in tsv_sha, "in_public_inventory_by_name": f"{doc_id}.txt" in tsv_names})
    if u.startswith("research/"):
        if stmt_fps_cache is None:
            stmt_fps_cache = statute_fp_index()
        hitf = {G._fp(key, toks[p:p + n]) for p in pos}
        covered = {f for f in hitf if f in stmt_fps_cache}
        rec.update({"distinct_residue_fps": len(hitf), "fps_found_in_official_statute_texts": len(covered),
                    "official_texts_covering": sorted({s for f in covered for s in stmt_fps_cache[f]})})
    res.append(rec)
OUT.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
print(json.dumps([{k: r.get(k) for k in ("unit", "shingle_hits_full", "shingle_runs", "longest_9gram_run", "doc_id", "doc_type", "source_host",
                                          "in_public_inventory_by_name", "sqlite_row_equals_text_file", "fps_found_in_official_statute_texts",
                                          "distinct_residue_fps", "official_texts_covering")} for r in res], indent=0))
