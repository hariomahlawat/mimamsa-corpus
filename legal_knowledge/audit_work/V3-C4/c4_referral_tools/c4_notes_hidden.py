"""PRIVATE: 12-word Manual fingerprints that were subtracted from the index only because India Code editorial NOTES carry them.
Writes the extra fingerprint set to the private store and scans a tree for hits. Prints counts and paths only."""
import collections, json, os, subprocess, sys
from pathlib import Path

TOOLS, PUB, REPO, REV, TREE, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5]), Path(sys.argv[6])
sys.path.insert(0, str(TOOLS)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_leak_guard as G
import miml_store as S
from c4_notes_lib import strip_notes, notes_only

store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
fps, key, n = G.load_fingerprints(store.root / "fingerprints.json")
NOTE_FILES = {"rules-army-rules-1954.txt", "regs-regulations-for-the-navy-part-ii.txt", "regs-regulations-for-the-navy-part-iii.txt"}
manual = set()
for rid, r in store.renditions().items():
    if r["derived_sha256"]:
        manual |= G.shingle_fps(store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD"), key, n)
notes = set()
for fn in NOTE_FILES:
    p = next((PUB / "held_filtered" / "text").rglob(fn))
    notes |= G.shingle_fps(notes_only(p.read_text(encoding="utf-8", errors="replace")), key, n)
cand = (manual & notes) - fps
c0 = len(cand)
for d in ("held_filtered/sections", "held_filtered/text", "held_filtered/text_ocr", "acquired_bodies", "held_pdf_text"):
    for p in G.iter_dir(PUB / d) if hasattr(G, "iter_dir") else (PUB / d).rglob("*"):
        if not p.is_file():
            continue
        t = G._read_text(p)
        if not t:
            continue
        if p.name in NOTE_FILES:
            t = strip_notes(t)[0]
        cand -= G.shingle_fps(t, key, n)
OUT.mkdir(exist_ok=True)
(OUT / "notes_only_fingerprints.json").write_text(json.dumps({"n": n, "count": len(cand), "fingerprints": sorted(cand)}), encoding="utf-8")
paths = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", REV], capture_output=True, text=True).stdout.split("\n")
per = collections.Counter(); lines = collections.defaultdict(set)
for rel in filter(None, paths):
    p = TREE / rel
    if not p.is_file():
        continue
    t = G._read_text(p)
    if not t:
        continue
    for f in G.fingerprint_findings(rel, t, cand, key, n, limit=10 ** 9):
        per[rel] += 1; lines[rel].add(f.line)
json.dump({"rev": REV, "per_file": per, "lines": {k: sorted(v) for k, v in lines.items()}}, open(OUT / f"notes_only_hits_{REV[:8]}.json", "w"), indent=1)
print(json.dumps({"manual_and_notes_not_in_index": c0, "notes_only_after_other_public": len(cand), "rev": REV[:8],
                  "hits": sum(per.values()), "files": len(per)}))
