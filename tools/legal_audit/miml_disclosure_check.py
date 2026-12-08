#!/usr/bin/env python3
"""Manual disclosure check: pre-commit gate (roadmap R3.5 Q18) and wide repository scan (R2.5 Q5).

Method follows Fable's ``knowledge_lib/disclosure_audit_wide.py`` (research commit 9eb55bd5):
nine-word runs (lower-case ``[a-z0-9]+`` tokens) that occur in the manual's derived text and NOT in any held
public text. The public comparison set is wide: every held statute section and heading, every held Act,
rules, regulations, notification and reference text, every held judgment, and any further public folder
given (e.g. a held Gazette copy of the Army Rules appendices, once one exists). Consecutive matching
positions in a scanned file form a run; the class is taken from the longest surviving run:

    NONE      nothing survives
    SHORT     under 15 words (heading, title, stock phrase)
    SENTENCE  15 to 39 words
    PASSAGE   40 words or more   -> the pre-commit check FAILS

Difference from the reference tool: the manual-minus-public subtraction is done once, at index build, on the
Admin build machine, and the result is kept INSIDE the private store as keyed BLAKE2b-64 hashes with a coarse
manual-region tag (APPENDIX_FORMS / GENERAL_INDEX / BODY). A commit-time check then needs no manual text and no
public corpus, and takes seconds. Output is paths, run lengths, run hashes and region counts only: never words.

  build-index  --root <store> --public <dir> [--public <dir> ...]      (Admin, local only)
  check        --staged | --rev <rev> | <paths...>   [--root <store>] [--fail-at 40] [--require-index] [--out f.json]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_store  # noqa: E402

N = 9
FAIL_AT = 40
INDEX_FORMAT = "miml-disclosure-index-1"
INDEX_NAME = "disclosure_index.json"
WORD_RE = re.compile(r"[a-z0-9]+")
TEXT_EXT = (".md", ".json", ".jsonl", ".csv", ".tsv", ".py", ".txt", ".yaml", ".yml", ".html", ".cs", ".ts", ".js",
            ".sql", ".xml", ".toml", ".cfg", ".ini", ".cshtml", ".razor", ".ps1", ".sh", ".log")
MAX_BYTES = 8_000_000
# Typeset annotated volume (MML 2.pdf): appendices of forms on PDF pp. 232-327, general index pp. 329-339
# (OPUS_DIRECTIVE_MANUAL_INCORPORATION.md section 2, P6 and P7).
TYPESET_SHA = "db2119182ed2e4ccca22dd225d955327f6398ee98303e1c94615ba85b4396f65"
REGION_PAGES = {TYPESET_SHA: (("APPENDIX_FORMS", 232, 327), ("GENERAL_INDEX", 329, 339))}


def words(text: str) -> list[str]:
    return WORD_RE.findall(text.lower())


def gram_key(key: bytes, w: list[str], i: int) -> int:
    return int.from_bytes(hashlib.blake2b(" ".join(w[i:i + N]).encode(), digest_size=8, key=key).digest(), "big")


def classify(longest: int) -> str:
    return "NONE" if longest == 0 else "SHORT" if longest < 15 else "SENTENCE" if longest < 40 else "PASSAGE"


# ---------------------------------------------------------------- index build (Admin, build machine)
def manual_grams(text: str, key: bytes, original_sha: str | None) -> dict[int, str]:
    """gram hash -> region, for one derived rendition. PDF pages are split on form feeds."""
    regions = REGION_PAGES.get(original_sha or "", ())
    out: dict[int, str] = {}
    for page_no, page in enumerate(text.split("\f"), 1):
        region = next((r for r, a, b in regions if a <= page_no <= b), "BODY")
        w = words(page)
        for i in range(len(w) - N + 1):
            out.setdefault(gram_key(key, w, i), region)
    return out


def public_texts(dirs: list[Path]):
    """Yield (class, text) for every held public file. Statute section JSON contributes heading and text."""
    for d in dirs:
        for dp, _, fns in os.walk(d):
            for fn in sorted(fns):
                p = Path(dp) / fn
                if fn.endswith(".json"):
                    try:
                        j = json.loads(p.read_text(encoding="utf-8"))
                    except (ValueError, OSError):
                        continue
                    if isinstance(j, dict):
                        yield "STATUTE_SECTION", f"{j.get('heading') or ''} {j.get('text') or ''}"
                elif fn.endswith(".txt"):
                    cls = ("JUDGMENT" if re.match(r"(sc|hc|aft)-", fn) else "ACT_FULL_TEXT" if fn.startswith("act-")
                           else "OTHER_PUBLIC_INSTRUMENT")
                    yield cls, p.read_text(encoding="utf-8", errors="replace")


def build_index(manual: list[tuple[str, str | None]], public, *, key: bytes) -> tuple[dict[int, str], dict]:
    grams: dict[int, str] = {}
    for text, sha in manual:
        for k, r in manual_grams(text, key, sha).items():
            grams.setdefault(k, r)
    total = len(grams)
    removed = collections.Counter()
    for cls, text in public:
        w = words(text)
        for i in range(len(w) - N + 1):
            k = gram_key(key, w, i)
            if k in grams:
                del grams[k]
                removed[cls] += 1
    stats = {"manual_9grams": total, "removed_by_public_class": dict(removed), "surviving_9grams": len(grams),
             "surviving_by_region": dict(collections.Counter(grams.values()))}
    return grams, stats


def save_index(path: Path, grams: dict[int, str], key: bytes, stats: dict, public_desc: list[str]) -> None:
    if miml_store.git_root_of(path.parent) is not None:
        raise miml_store.StoreRefused("disclosure index must stay outside every Git working tree")
    regions = sorted(set(grams.values()))
    by = {r: sorted(f"{k:016x}" for k, v in grams.items() if v == r) for r in regions}
    path.write_text(json.dumps({"format": INDEX_FORMAT, "n": N, "key_hex": key.hex(), "stats": stats,
                                "public_sets": public_desc, "grams_by_region": by}) + "\n", encoding="utf-8")


def load_index(path: Path) -> tuple[dict[int, str], bytes]:
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("format") != INDEX_FORMAT or d.get("n") != N:
        raise ValueError("unknown disclosure index format")
    return {int(h, 16): r for r, hs in d["grams_by_region"].items() for h in hs}, bytes.fromhex(d["key_hex"])


# ---------------------------------------------------------------- scanning
def runs(pos: list[int]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for p in pos:
        if out and p == out[-1][1] - N + 1:
            out[-1] = (out[-1][0], p + N)
        else:
            out.append((p, p + N))
    return out


def scan_text(path: str, text: str, grams: dict[int, str], key: bytes) -> dict | None:
    w = words(text)
    pos = [i for i in range(len(w) - N + 1) if gram_key(key, w, i) in grams]
    if not pos:
        return None
    rs = runs(pos)
    longest = max(e - s for s, e in rs)
    regions = collections.Counter(grams[gram_key(key, w, i)] for i in pos)
    return {"path": path, "class": classify(longest), "longest_run": longest, "runs": len(rs),
            "words_in_runs": sum(e - s for s, e in rs), "file_words": len(w), "regions": dict(regions),
            "run_hashes": [hashlib.sha256(" ".join(w[s:e]).encode()).hexdigest()[:12]
                           for s, e in sorted(rs, key=lambda r: r[0] - r[1])[:10]]}


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def staged_files(repo: Path) -> list[tuple[str, bytes]]:
    names = _git(repo, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode("utf-8").split("\0")
    return [(n, _git(repo, "show", f":{n}")) for n in names if n and n.lower().endswith(TEXT_EXT)]


def rev_files(repo: Path, rev: str) -> list[tuple[str, bytes]]:
    out = []
    for line in _git(repo, "ls-tree", "-r", "-l", "-z", rev).decode("utf-8", "replace").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        size = meta.split()[3]
        if path.lower().endswith(TEXT_EXT) and size != "-" and int(size) <= MAX_BYTES:
            out.append((path, _git(repo, "cat-file", "blob", meta.split()[2])))
    return out


def added_by(repo: Path, rev: str, path: str) -> str | None:
    try:
        return _git(repo, "log", "--diff-filter=A", "--format=%h|%ad|%s", "--date=short", "-1", rev, "--",
                    path).decode("utf-8", "replace").strip()[:120] or None
    except subprocess.CalledProcessError:
        return None


def scan(files: list[tuple[str, bytes]], grams: dict[int, str], key: bytes) -> list[dict]:
    res = []
    for path, data in files:
        if b"\x00" in data[:8192]:
            continue
        r = scan_text(path, data.decode("utf-8", errors="replace"), grams, key)
        if r:
            res.append(r)
    res.sort(key=lambda r: (-r["longest_run"], -r["words_in_runs"], r["path"]))
    return res


def summary(results: list[dict], scanned: int, fail_at: int) -> dict:
    top = lambda p: "/".join(p.split("/")[:3])
    folders = collections.defaultdict(collections.Counter)
    for r in results:
        folders[top(r["path"])][r["class"]] += 1
    return {"files_scanned": scanned, "files_with_runs": len(results),
            "files_by_class": dict(collections.Counter(r["class"] for r in results)),
            "fail_at_words": fail_at, "failing": [r["path"] for r in results if r["longest_run"] >= fail_at],
            "by_top_folder": {k: dict(v) for k, v in sorted(folders.items(),
                                                             key=lambda kv: (-kv[1]["PASSAGE"], -kv[1]["SENTENCE"], kv[0]))}}


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Manual disclosure check (locations, lengths and hashes only)")
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-index")
    b.add_argument("--public", type=Path, action="append", required=True, help="held public text folder (repeatable)")
    c = sub.add_parser("check")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--staged", action="store_true", help="pre-commit: scan the staged versions of staged files")
    g.add_argument("--rev", help="scan every text file in this revision")
    g.add_argument("--paths", nargs="+", type=Path)
    c.add_argument("--repo", type=Path, default=Path.cwd())
    c.add_argument("--fail-at", type=int, default=FAIL_AT)
    c.add_argument("--require-index", action="store_true", help="fail (exit 2) when no private index is available")
    c.add_argument("--out", type=Path, help="write the full JSON report (paths, lengths, hashes only)")
    c.add_argument("--provenance", action="store_true", help="with --rev: add the commit that added each SENTENCE/PASSAGE file")
    c.add_argument("--allow-region", action="append", default=[], choices=["APPENDIX_FORMS", "GENERAL_INDEX"],
                   help="ignore manual runs from this region (e.g. statutory forms also printed in the Gazette). "
                        "Off by default; using it is an owner policy choice and is recorded in the report")
    a = ap.parse_args(argv)
    root = a.root or os.environ.get(miml_store.STORE_ENV)

    if a.cmd == "build-index":
        store = miml_store.PrivateTextStore(root)
        manual = [(store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD"), r["original_sha256"])
                  for rid, r in store.renditions().items() if r["derived_sha256"]]
        key = os.urandom(32)
        grams, stats = build_index(manual, public_texts(a.public), key=key)
        stats["renditions_indexed"] = len(manual)
        save_index(store.root / INDEX_NAME, grams, key, stats, [p.name for p in a.public])
        print(json.dumps(stats))
        return 0

    idx = Path(root) / INDEX_NAME if root else None
    if not idx or not idx.exists():
        msg = "MIML disclosure check SKIPPED: no private disclosure index on this machine"
        print(msg, file=sys.stderr)
        return 2 if a.require_index else 0
    grams, key = load_index(idx)
    if a.allow_region:
        grams = {h: r for h, r in grams.items() if r not in a.allow_region}
        print(f"note: runs from {','.join(a.allow_region)} are not counted (--allow-region)", file=sys.stderr)
    if a.staged:
        files = staged_files(a.repo)
    elif a.rev:
        files = rev_files(a.repo, a.rev)
    else:
        files = [(str(p), p.read_bytes()) for p in a.paths if p.is_file()]
    results = scan(files, grams, key)
    if a.rev and a.provenance:
        for r in results:
            if r["class"] in ("SENTENCE", "PASSAGE"):
                r["added_by_commit"] = added_by(a.repo, a.rev, r["path"])
    s = summary(results, len(files), a.fail_at)
    if a.out:
        a.out.write_text(json.dumps({**s, "files": results}, indent=1) + "\n", encoding="utf-8")
    for r in results:
        if r["longest_run"] >= a.fail_at:
            print(f"FAIL {r['path']}: run of {r['longest_run']} words matching the manual (hashes {','.join(r['run_hashes'][:3])})")
    print(json.dumps({k: s[k] for k in ("files_scanned", "files_with_runs", "files_by_class")} | {"failing": len(s["failing"])}))
    return 1 if s["failing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
