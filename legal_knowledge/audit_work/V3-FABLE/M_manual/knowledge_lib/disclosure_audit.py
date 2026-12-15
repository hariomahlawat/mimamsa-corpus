"""Audit committed text files for runs of restricted manual wording. Reports locations and hashes, never the wording.

A run is 9 or more consecutive words (case and punctuation ignored) that occur in the private manual text (Part I
paragraphs and the notes of the annotated volumes) and do NOT occur in held public text: the Army Act sections, and the
India Code edition of the Army Rules including the notes it prints. Wording the manual shares with those public texts
is not counted.

What this can and cannot show
  - It finds verbatim or near-verbatim carry-over. It cannot find paraphrase; paraphrase is handled by provenance
    (which files hold manual-derived statements) in the report that accompanies this tool.
  - It reads one commit (default HEAD) through Git. It does not rewrite history and changes nothing.

  python -I disclosure_audit.py --repo <worktree> --rev e9c5777f --corpus ... --units ... --derived <private derived text folder> --out DISCLOSURE_AUDIT.json
"""
import argparse, collections, hashlib, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
N = 9
words = lambda s: re.findall(r"[a-z0-9]+", s.lower())
grams = lambda w: {tuple(w[i:i + N]) for i in range(len(w) - N + 1)}

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True); ap.add_argument("--rev", default="HEAD"); ap.add_argument("--corpus", required=True)
ap.add_argument("--units", required=True); ap.add_argument("--derived", help="folder of private derived manual text (*.txt); widens the manual side beyond the unit index")
ap.add_argument("--out", required=True); ap.add_argument("--paths", nargs="*", default=[""])
a = ap.parse_args()

public = set()
sec = os.path.join(a.corpus, "sections", "act-army-1950")
for fn in os.listdir(sec):
    if fn.endswith(".json"):
        public |= grams(words(json.load(open(os.path.join(sec, fn), encoding="utf-8")).get("text") or ""))
public |= grams(words(open(os.path.join(a.corpus, "text", "rules-army-rules-1954.txt"), encoding="utf-8", errors="replace").read()))
U = json.load(open(os.path.join(a.units, "provision_units.private.json"), encoding="utf-8"))
P1 = json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))
for u in U.values():
    public |= grams(words(u.get("statute_text_held") or ""))
manual = set()
for p in P1:
    manual |= grams(words(p["text"]))
for u in U.values():
    manual |= grams(words(u.get("manual_notes") or ""))
if a.derived:
    for fn in sorted(os.listdir(a.derived)):
        if fn.endswith(".txt"):
            manual |= grams(words(open(os.path.join(a.derived, fn), encoding="utf-8", errors="replace").read()))
manual -= public

git = lambda *x: subprocess.run(["git", "-C", a.repo, *x], capture_output=True, check=True).stdout
files = [l.split("\t", 1) for l in git("ls-tree", "-r", "-l", a.rev, "--", *[p for p in a.paths if p]).decode("utf-8", "replace").splitlines()]
TEXT = (".md", ".json", ".jsonl", ".csv", ".tsv", ".py", ".txt", ".yaml", ".yml", ".html", ".cs", ".ts", ".js", ".sql", ".xml", ".toml", ".cfg", ".ini")
out, scanned, skipped = [], 0, 0
for meta, path in files:
    size = meta.split()[3]
    if not path.lower().endswith(TEXT) or size == "-" or int(size) > 8_000_000:
        skipped += 1
        continue
    blob = meta.split()[2]
    w = words(git("cat-file", "blob", blob).decode("utf-8", "replace"))
    scanned += 1
    hit = [i for i in range(len(w) - N + 1) if tuple(w[i:i + N]) in manual]
    if not hit:
        continue
    runs, s, prev = [], hit[0], hit[0]
    for i in hit[1:] + [None]:
        if i is None or i != prev + 1:
            runs.append((s, prev + N)); s = i
        prev = i if i is not None else prev
    out.append({"path": path, "runs": len(runs), "longest_run_words": max(e - s for s, e in runs), "words_in_runs": sum(e - s for s, e in runs),
                "file_words": len(w), "run_hashes": [hashlib.sha256(" ".join(w[s:e]).encode()).hexdigest()[:12] for s, e in runs[:40]]})
out.sort(key=lambda r: -r["words_in_runs"])
res = {"note": "Runs of 9+ consecutive words shared with private manual text and absent from held public law text. Locations and hashes only.",
       "rev": git("rev-parse", a.rev).decode().strip(), "files_scanned": scanned, "files_skipped_binary_or_large": skipped,
       "manual_only_9grams": len(manual), "files_with_runs": len(out), "by_top_folder": dict(collections.Counter("/".join(r["path"].split("/")[:3]) for r in out).most_common()),
       "files": out}
json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)
print(json.dumps({k: res[k] for k in ("rev", "files_scanned", "files_with_runs", "by_top_folder")}, indent=1))
for r in out[:25]:
    print(r["runs"], r["longest_run_words"], r["words_in_runs"], r["path"])
