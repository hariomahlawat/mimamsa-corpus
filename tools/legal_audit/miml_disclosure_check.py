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

  build-index  --root <store> --public <dir> [--public <dir> ...] [--public-manifest TSV]   (Admin, local only)
  check        --staged | --rev <rev> | --paths <files/dirs/archives...>   [--root <store>] [--pin f] [--fail-at 40]
               [--diagnostic] [--out f.json]

V3A-05 (strict by default). ``check`` verifies the index against its private manifest and the committed pin
(``miml_index_pin.verify``: artifact hash, key commitment, source inventory, non-zero manual coverage) before it
scans anything. Exit codes:

    0  PASS: pinned index verified AND no file reaches the threshold (the only success code)
    1  FAIL: at least one file has a run of --fail-at words or more
    2  UNVERIFIED: no store, no index, empty/wrong/unpinned index, zero coverage (nothing was proved)
    3  DIAGNOSTIC ONLY: --diagnostic ran against an index that is not pin-verified; no file reaches the
       threshold, but this is NOT a pass

``--require-index`` is accepted for compatibility and is now the default. Runs below the threshold are reported
under ``diagnostic`` and never affect the gate result.

Public comparison-set rule (owner decision, 2026-12-08): copies whose provenance is undocumented (class prefix
``C5_PROVENANCE_UNDOCUMENTED``, the 31 C5 copies) are never subtracted from the manual; ``--public-manifest``
refuses to use them and the build records how many were excluded.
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
import miml_index_pin  # noqa: E402
import miml_store  # noqa: E402
import miml_surfaces  # noqa: E402

N = 9
FAIL_AT = 40
INDEX_FORMAT = "miml-disclosure-index-1"
INDEX_NAME = "disclosure_index.json"
WORD_RE = re.compile(r"[a-z0-9]+")
TEXT_EXT = (".md", ".json", ".jsonl", ".csv", ".tsv", ".py", ".txt", ".yaml", ".yml", ".html", ".cs", ".ts", ".js",
            ".sql", ".xml", ".toml", ".cfg", ".ini", ".cshtml", ".razor", ".ps1", ".sh", ".log")
# V3A-05: containers are public output surfaces too (fixture archives, exported logs, databases).
CONTAINER_EXT = (".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".sqlite", ".sqlite3", ".db")
MAX_BYTES = 8_000_000


def _wanted(path: str) -> bool:
    low = path.lower()
    return low.endswith(TEXT_EXT + CONTAINER_EXT) or "." not in low.rsplit("/", 1)[-1]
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


def _public_file(p: Path, cls: str | None):
    """(class, text) for one held public file, or None. Statute section JSON contributes heading and text."""
    fn = p.name
    if fn.endswith(".json"):
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return None
        return (cls or "STATUTE_SECTION", f"{j.get('heading') or ''} {j.get('text') or ''}") if isinstance(j, dict) else None
    if fn.endswith(".txt"):
        cls = cls or ("JUDGMENT" if re.match(r"(sc|hc|aft)-", fn) else "ACT_FULL_TEXT" if fn.startswith("act-")
                      else "OTHER_PUBLIC_INSTRUMENT")
        return cls, p.read_text(encoding="utf-8", errors="replace")
    return None


def public_texts(dirs: list[Path], *, manifest_tsv: Path | None = None, roots: dict[str, Path] | None = None,
                 register: dict | None = None, report: dict | None = None):
    """Yield (class, text) for every held public file after the owner rules (``miml_index_pin.public_inputs``:
    restricted-register items and undocumented-provenance classes are dropped and counted). ``report`` receives
    the recorded public inventory and the exclusion counts for the index manifest."""
    inputs, meta = miml_index_pin.public_inputs(dirs, manifest_tsv, roots, register)
    used = []
    for cls, rec, sha, p in inputs:
        got = _public_file(p, cls)
        if got is None:
            meta["excluded"]["NON_TEXT_INPUT_NOT_SUBTRACTED"] = meta["excluded"].get("NON_TEXT_INPUT_NOT_SUBTRACTED", 0) + 1
            continue
        used.append((got[0], rec, sha, p))
        yield got
    if report is not None:
        report["public_inventory"] = miml_index_pin.public_inventory_of(used)
        report["public_meta"] = meta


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


def grams_of(d: dict) -> dict[int, str]:
    if d.get("format") != INDEX_FORMAT or d.get("n") != N:
        raise ValueError("unknown disclosure index format")
    return {int(h, 16): r for r, hs in d["grams_by_region"].items() for h in hs}


def load_index(path: Path) -> tuple[dict[int, str], bytes]:
    """Parse an index WITHOUT pin verification (tests, Admin diagnostics). Refuses an empty index or a key that is
    not 32 bytes; release and pre-commit checks use ``miml_index_pin.verify`` instead."""
    d = json.loads(path.read_text(encoding="utf-8"))
    grams = grams_of(d)
    key = miml_index_pin.artifact_key(d)
    if not grams:
        raise miml_index_pin.IndexUnverified("MIML_NO_COVERAGE", "disclosure index holds zero manual 9-grams")
    return grams, key


def per_rendition_entries(manual: list[tuple[str, str | None, str]], grams: dict[int, str], key: bytes) -> dict[str, int]:
    """For each rendition, how many of its own 9-grams survive in the index (coverage evidence for the manifest)."""
    return {rid: sum(1 for k in manual_grams(text, key, sha) if k in grams) for text, sha, rid in manual}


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
    return [(n, _git(repo, "show", f":{n}")) for n in names if n and _wanted(n)]


def rev_files(repo: Path, rev: str) -> list[tuple[str, bytes]]:
    out = []
    for line in _git(repo, "ls-tree", "-r", "-l", "-z", rev).decode("utf-8", "replace").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        size = meta.split()[3]
        if _wanted(path) and size != "-" and int(size) <= MAX_BYTES:
            out.append((path, _git(repo, "cat-file", "blob", meta.split()[2])))
    return out


def added_by(repo: Path, rev: str, path: str) -> str | None:
    try:
        return _git(repo, "log", "--diff-filter=A", "--format=%h|%ad|%s", "--date=short", "-1", rev, "--",
                    path).decode("utf-8", "replace").strip()[:120] or None
    except subprocess.CalledProcessError:
        return None


def units_from_files(files, unscanned: dict | None = None):
    """(logical path, bytes) for every file and every member of an archive or database among them."""
    for path, data in files:
        yield from miml_surfaces.expand(path, data, 0, unscanned)


def units_from_paths(paths, unscanned: dict | None = None):
    """Files, directories (recursively, sorted) and their archive/database members. Names are relative to the
    parent of each given directory (so the directory name is kept), or the bare file name."""
    for p in paths:
        p = Path(p)
        if p.is_file():
            yield from miml_surfaces.expand_path(p, p.name, unscanned)
        elif p.is_dir():
            for q in sorted(q for q in p.rglob("*") if q.is_file()):
                yield from miml_surfaces.expand_path(q, q.relative_to(p.parent).as_posix(), unscanned)
        elif unscanned is not None:
            unscanned["missing_path"] = unscanned.get("missing_path", 0) + 1


def scan_units(units, grams: dict[int, str], key: bytes, unscanned: dict | None = None,
               counter: list | None = None) -> list[dict]:
    res = []
    for path, data in units:
        if miml_surfaces.is_binary(data):
            if unscanned is not None:
                miml_surfaces.note_unscanned_binary(unscanned, path, data)
            continue
        if counter is not None:
            counter[0] += 1
        r = scan_text(path, data.decode("utf-8", errors="replace"), grams, key)
        if r:
            res.append(r)
    res.sort(key=lambda r: (-r["longest_run"], -r["words_in_runs"], r["path"]))
    return res


def scan(files: list[tuple[str, bytes]], grams: dict[int, str], key: bytes, unscanned: dict | None = None,
         counter: list | None = None) -> list[dict]:
    return scan_units(units_from_files(files, unscanned), grams, key, unscanned, counter)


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
def _roots(specs: list[str]) -> dict[str, Path]:
    out = {}
    for s in specs:
        name, _, d = s.partition("=")
        out[name.strip("<>")] = Path(d)
    return out


def build_and_attest(store: miml_store.PrivateTextStore, dirs: list[Path], *, manifest_tsv=None, roots=None,
                     register=None, key: bytes | None = None) -> tuple[dict, str, dict]:
    """Build the index from the store's derived renditions, write it and its BUILT_BY_TOOL manifest.
    Returns (stats, manifest sha256, pin entry)."""
    manual = [(store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD"), r["original_sha256"], rid)
              for rid, r in sorted(store.renditions().items()) if r["derived_sha256"]]
    if not manual:
        raise miml_index_pin.IndexUnverified("MIML_NO_COVERAGE", "the store holds no derived manual rendition")
    key = key or os.urandom(32)
    rep: dict = {}
    grams, stats = build_index([(t, sha) for t, sha, _ in manual],
                               public_texts(dirs, manifest_tsv=manifest_tsv, roots=roots, register=register, report=rep),
                               key=key)
    stats["renditions_indexed"] = len(manual)
    per = per_rendition_entries(manual, grams, key)
    if not grams or min(per.values()) < 1:
        raise miml_index_pin.IndexUnverified("MIML_NO_COVERAGE", "a manual rendition contributes zero surviving 9-grams")
    path = store.root / INDEX_NAME
    save_index(path, grams, key, stats, sorted({r[1].split("/")[0] for r in rep["public_inventory"]}))
    m = miml_index_pin.make_manifest(
        "disclosure_index", artifact_bytes=path.read_bytes(), key=key, n=N, inventory=miml_index_pin.source_inventory(store),
        entries=len(grams), per_rendition=per, attestation="BUILT_BY_TOOL", public_inventory=rep["public_inventory"],
        public_meta=rep["public_meta"], extra_coverage={k: stats[k] for k in ("manual_9grams", "surviving_9grams", "surviving_by_region")})
    _, msha = miml_index_pin.write_manifest(store.root, m)
    return stats, msha, miml_index_pin.pin_entry(m, msha)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Manual disclosure check (locations, lengths and hashes only)")
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-index")
    b.add_argument("--public", type=Path, action="append", default=[], help="held public text folder (repeatable)")
    b.add_argument("--public-manifest", type=Path, help="PUBLIC_COMPARISON_SET.tsv (class, path, sha256, ...)")
    b.add_argument("--public-root", action="append", default=[], help="NAME=DIR for a <NAME>/ prefix in --public-manifest")
    c = sub.add_parser("check")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--staged", action="store_true", help="pre-commit: scan the staged versions of staged files")
    g.add_argument("--rev", help="scan every text or container file in this revision")
    g.add_argument("--paths", nargs="+", type=Path, help="files, directories, archives, databases (logs, exports, bundles)")
    c.add_argument("--repo", type=Path, default=Path.cwd())
    c.add_argument("--fail-at", type=int, default=FAIL_AT)
    c.add_argument("--pin", type=Path, help=f"index pin file (default: committed {miml_index_pin.PIN_REL}, or env {miml_index_pin.PIN_ENV})")
    c.add_argument("--require-index", action="store_true", help="accepted for compatibility: strict is the default")
    c.add_argument("--diagnostic", action="store_true",
                   help="run against an index that is not pin-verified; never exits 0 (3 = no failing file, not a pass)")
    c.add_argument("--out", type=Path, help="write the full JSON report (paths, lengths, hashes only)")
    c.add_argument("--provenance", action="store_true", help="with --rev: add the commit that added each SENTENCE/PASSAGE file")
    c.add_argument("--allow-region", action="append", default=[], choices=["APPENDIX_FORMS", "GENERAL_INDEX"],
                   help="ignore manual runs from this region. No blanket regional exemption is approved (owner, "
                        "2026-12-08): a run with it is DIAGNOSTIC ONLY and never exits 0")
    a = ap.parse_args(argv)
    root = a.root or os.environ.get(miml_store.STORE_ENV)

    if a.cmd == "build-index":
        if not a.public and not a.public_manifest:
            ap.error("build-index needs --public and/or --public-manifest")
        try:
            stats, msha, pin = build_and_attest(miml_store.PrivateTextStore(root), a.public, manifest_tsv=a.public_manifest,
                                                roots=_roots(a.public_root))
        except miml_index_pin.IndexUnverified as exc:
            print(json.dumps({"built": False, "code": exc.code, "message": exc.message}))
            return 2
        print(json.dumps({"stats": stats, "pin_entry": {"disclosure_index": pin}}, indent=1))
        return 0

    diagnostic = bool(a.diagnostic or a.allow_region or a.fail_at > FAIL_AT)
    try:
        v = miml_index_pin.verify(root, "disclosure_index", pin=a.pin)
        grams, key, index_rec = grams_of(v["parsed"]), v["key"], v["record"]
    except miml_index_pin.IndexUnverified as exc:
        if not a.diagnostic or exc.code in ("MIML_NO_STORE", "MIML_INDEX_MISSING", "MIML_INDEX_MALFORMED"):
            print(f"MIML disclosure check UNVERIFIED ({exc.code}): {exc.message}. Nothing was proved.", file=sys.stderr)
            print(json.dumps({"gate": "UNVERIFIED", "index": miml_index_pin.unverified_record("disclosure_index", exc)}))
            return 2
        try:   # diagnostic: still never an empty index or a bad key
            grams, key = load_index(Path(root) / INDEX_NAME)
        except (miml_index_pin.IndexUnverified, ValueError) as exc2:
            print(json.dumps({"gate": "UNVERIFIED", "index": {"verified": False, "message": str(exc2)}}))
            return 2
        index_rec = miml_index_pin.unverified_record("disclosure_index", exc)
    if a.allow_region:
        grams = {h: r for h, r in grams.items() if r not in a.allow_region}
        print(f"note: runs from {','.join(a.allow_region)} are not counted (--allow-region): DIAGNOSTIC ONLY", file=sys.stderr)
    if a.staged:
        units = units_from_files(staged_files(a.repo))
    elif a.rev:
        units = units_from_files(rev_files(a.repo, a.rev))
    else:
        units = None
    unscanned: dict = {}
    counter = [0]
    results = scan_units(units if units is not None else units_from_paths(a.paths, unscanned), grams, key, unscanned, counter)
    if a.rev and a.provenance:
        for r in results:
            if r["class"] in ("SENTENCE", "PASSAGE"):
                r["added_by_commit"] = added_by(a.repo, a.rev, r["path"].split("!")[0])
    s = summary(results, counter[0], a.fail_at)
    failing = len(s["failing"])
    gate = "FAIL" if failing else ("DIAGNOSTIC_ONLY_NOT_A_PASS" if diagnostic else "PASS")
    head = {"gate": gate, "index": index_rec, "fail_at_words": a.fail_at, "failing": failing,
            "allow_region": a.allow_region, "text_units_scanned": counter[0], "unscanned": unscanned,
            "diagnostic": {"files_with_runs": s["files_with_runs"], "files_by_class": s["files_by_class"]}}
    if a.out:
        a.out.write_text(json.dumps({**head, "summary": s, "files": results}, indent=1) + "\n", encoding="utf-8")
    for r in results:
        if r["longest_run"] >= a.fail_at:
            print(f"FAIL {r['path']}: run of {r['longest_run']} words matching the manual (hashes {','.join(r['run_hashes'][:3])})")
    print(json.dumps(head | {"index": {k: index_rec.get(k) for k in ("verified", "code", "manifest_sha256", "coverage_entries",
                                                                     "coverage_renditions", "attestation", "pin_source")}}))
    return 1 if failing else 3 if diagnostic else 0


if __name__ == "__main__":
    raise SystemExit(main())
