"""Wider disclosure assessment: the verbatim scan of disclosure_audit.py, with a much wider public comparison set and a per-file classification.

Step 1  as before: 9-word runs that occur in private manual text and not in the Army Act or the held Army Rules document.
Step 2  every such 9-gram found in the repository is then looked for in ALL held public text: every section of every held Act,
        every held rules, regulations, notification and reference document, and every held judgment. A gram found there is
        public wording the manual also prints (or that a court quoted) and is removed, with the class of public text that explained it.
Step 3  what remains is classified by the longest surviving run in the file:
          NONE          nothing survives
          SHORT         longest surviving run under 15 words (a heading, a title, a stock phrase)
          SENTENCE      15 to 39 words
          PASSAGE       40 words or more
        and by who wrote the file as far as Git records it (the commit that added it).
Reports locations, lengths and hashes only; never wording. Reads one revision through Git; changes nothing.

  python -I disclosure_audit_wide.py --repo <worktree> --rev HEAD --corpus ... --units ... --derived <private derived text> --out DISCLOSURE_AUDIT_WIDE.json
"""
import argparse, collections, hashlib, json, os, re, subprocess

N = 9
words = lambda s: re.findall(r"[a-z0-9]+", s.lower())


def grams(w):
    return {tuple(w[i:i + N]) for i in range(len(w) - N + 1)}


ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True); ap.add_argument("--rev", default="HEAD"); ap.add_argument("--corpus", required=True)
ap.add_argument("--units", required=True); ap.add_argument("--derived"); ap.add_argument("--out", required=True)
a = ap.parse_args()

narrow = set()
sec = os.path.join(a.corpus, "sections", "act-army-1950")
for fn in os.listdir(sec):
    if fn.endswith(".json"):
        narrow |= grams(words(json.load(open(os.path.join(sec, fn), encoding="utf-8")).get("text") or ""))
narrow |= grams(words(open(os.path.join(a.corpus, "text", "rules-army-rules-1954.txt"), encoding="utf-8", errors="replace").read()))
U = json.load(open(os.path.join(a.units, "provision_units.private.json"), encoding="utf-8"))
P1 = json.load(open(os.path.join(a.units, "part1_paras.private.json"), encoding="utf-8"))
for u in U.values():
    narrow |= grams(words(u.get("statute_text_held") or ""))
manual = set()
for p in P1:
    manual |= grams(words(p["text"]))
for u in U.values():
    manual |= grams(words(u.get("manual_notes") or ""))
if a.derived:
    for fn in sorted(os.listdir(a.derived)):
        if fn.endswith(".txt"):
            manual |= grams(words(open(os.path.join(a.derived, fn), encoding="utf-8", errors="replace").read()))
manual -= narrow
del narrow

git = lambda *x: subprocess.run(["git", "-C", a.repo, *x], capture_output=True, check=True).stdout
files = [l.split("\t", 1) for l in git("ls-tree", "-r", "-l", a.rev).decode("utf-8", "replace").splitlines()]
TEXT = (".md", ".json", ".jsonl", ".csv", ".tsv", ".py", ".txt", ".yaml", ".yml", ".html", ".cs", ".ts", ".js", ".sql", ".xml", ".toml", ".cfg", ".ini")
hits, scanned = {}, 0           # path -> (word list length, [positions])
found = set()
filewords = {}
for meta, path in files:
    size = meta.split()[3]
    if not path.lower().endswith(TEXT) or size == "-" or int(size) > 8_000_000:
        continue
    w = words(git("cat-file", "blob", meta.split()[2]).decode("utf-8", "replace"))
    scanned += 1
    pos = [i for i in range(len(w) - N + 1) if tuple(w[i:i + N]) in manual]
    if pos:
        hits[path] = pos; filewords[path] = w
        found.update(tuple(w[i:i + N]) for i in pos)
del manual

# Step 2: explain found grams from the wide public set, streaming
explained = {}                  # gram -> class


def sweep(text, cls):
    w = words(text)
    for i in range(len(w) - N + 1):
        g = tuple(w[i:i + N])
        if g in found and g not in explained:
            explained[g] = cls


sroot = os.path.join(a.corpus, "sections")
for act in sorted(os.listdir(sroot)):
    for fn in os.listdir(os.path.join(sroot, act)):
        if fn.endswith(".json"):
            d = json.load(open(os.path.join(sroot, act, fn), encoding="utf-8"))
            sweep((d.get("heading") or "") + " " + (d.get("text") or ""), "OTHER_ACT_OR_HEADING")
troot = os.path.join(a.corpus, "text")
for fn in sorted(os.listdir(troot)):
    if not fn.endswith(".txt"):
        continue
    cls = "JUDGMENT" if re.match(r"(sc|hc|aft)-", fn) else "ACT_FULL_TEXT" if fn.startswith("act-") else "OTHER_PUBLIC_INSTRUMENT"
    sweep(open(os.path.join(troot, fn), encoding="utf-8", errors="replace").read(), cls)


def runs_of(pos):
    r, s, prev = [], pos[0], pos[0]
    for i in pos[1:] + [None]:
        if i is None or i != prev + 1:
            r.append((s, prev + N)); s = i
        prev = i if i is not None else prev
    return r


def added_by(path):
    try:
        l = git("log", "--diff-filter=A", "--format=%h|%ad|%s", "--date=short", "-1", a.rev, "--", path).decode("utf-8", "replace").strip()
        return l[:120]
    except Exception:
        return None


out = []
for path, pos in hits.items():
    w = filewords[path]
    before = runs_of(pos)
    keep = [i for i in pos if tuple(w[i:i + N]) not in explained]
    after = runs_of(keep) if keep else []
    longest = max((e - s for s, e in after), default=0)
    cls = "NONE" if not after else "SHORT" if longest < 15 else "SENTENCE" if longest < 40 else "PASSAGE"
    out.append({"path": path, "runs_before": len(before), "longest_before": max(e - s for s, e in before), "runs_after": len(after), "longest_after": longest,
                "words_in_runs_after": sum(e - s for s, e in after), "class": cls, "file_words": len(w),
                "explained_by": dict(collections.Counter(explained[tuple(w[i:i + N])] for i in pos if tuple(w[i:i + N]) in explained)),
                "run_hashes_after": [hashlib.sha256(" ".join(w[s:e]).encode()).hexdigest()[:12] for s, e in after[:20]]})
for r in out:
    if r["class"] in ("SENTENCE", "PASSAGE"):
        r["added_by_commit"] = added_by(r["path"])
out.sort(key=lambda r: (-r["longest_after"], -r["words_in_runs_after"]))
top = lambda p: "/".join(p.split("/")[:3])
by_folder = collections.defaultdict(collections.Counter)
for r in out:
    by_folder[top(r["path"])][r["class"]] += 1
res = {"note": "Verbatim scan with a wide public comparison set. Locations, lengths and hashes only. Paraphrase is not detectable by this method.",
       "rev": git("rev-parse", a.rev).decode().strip(), "files_scanned": scanned, "files_with_runs_narrow_public_set": len(hits),
       "distinct_9grams_found": len(found), "explained_by_wide_public_set": dict(collections.Counter(explained.values())),
       "files_by_class": dict(collections.Counter(r["class"] for r in out)),
       "by_top_folder": {k: dict(v) for k, v in sorted(by_folder.items(), key=lambda kv: -(kv[1]["PASSAGE"] * 1000 + kv[1]["SENTENCE"]))},
       "files": out}
json.dump(res, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
print(json.dumps({k: res[k] for k in ("rev", "files_scanned", "files_with_runs_narrow_public_set", "distinct_9grams_found", "explained_by_wide_public_set", "files_by_class")}, indent=1))
for r in out[:30]:
    print(r["class"], r["longest_after"], r["words_in_runs_after"], r["path"])
