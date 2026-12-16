"""Versioned correction of the derived paragraph records written by hf_regs_write.py (batch r11_2026-12-16).

    python -I hf_regs_correct.py plan   --source <dir with the PDFs> --work <private dir> [--check]
    python -I hf_regs_correct.py upload --work <private dir>
    python -I hf_regs_correct.py verify --work <private dir> --download-root <fresh dir>

Why: the first splitter read "57 Appointments" as number 57A and did not read a number whose full stop was typed on the next
line, so paragraphs with printed text were left out of the records. Only data/sections/<the two volumes>/ may be added to or
replaced, plus one new batch note. Originals, page text and metadata are never touched. HF_CORRECTION_MANIFEST.tsv (old
sha256 or '-', new sha256, bytes, path) is committed before the upload; the earlier bytes stay at the parent revision.
"""
from __future__ import annotations
import argparse, datetime as dt, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hf_regs_write as w

PARENT, BATCH = "481e952a6d1e2a8e47a25a388b50b5f6e4c79b76", "r11_2026-12-16r1"
MANIFEST, RECORD = w.HERE / "HF_CORRECTION_MANIFEST.tsv", w.HERE / "HF_CORRECTION_RECORD.json"
NOTE = f"data/manifest_additions/{BATCH}_README.md"
PREFIX = tuple(f"data/sections/{d}/" for d in w.TITLES)


def build(source: Path):
    out, reg = w.files(source); w.check_schemas(out)
    was = {p: h for p, (h, _) in w.manifest().items()}                     # what the first batch wrote
    same = [p for p in out if p.startswith(("data/raw/", "data/text/", "data/meta/")) and was.get(p) != w.sha(out[p])]
    gone = [p for p in was if p.startswith(PREFIX) and p not in out]
    if same or gone: sys.exit(f"a file outside the paragraph records would change, or a record would disappear: {(same + gone)[:3]}")
    new = {p: b for p, b in out.items() if p.startswith(PREFIX) and was.get(p) != w.sha(b)}
    added = sorted(p.rsplit("/", 1)[1][4:-5] for p in new if p not in was)
    new[NOTE] = (f"# {BATCH}: correction of paragraph records (branch {w.BRANCH})\n\nAt parent `{PARENT}`. {len(added)} paragraphs that have printed text were missing "
        f"from batch {w.BATCH}: {', '.join(added)}. The others replaced here changed only in their order number or in where the paragraph before them ends. "
        "Originals, page text and metadata are unchanged.\n\n" + "".join(f"- `{k}`: {r['with_text']} paragraph records, {len(r['printed_blank'])} numbers printed blank, "
        f"{len(r['not_in_copy'])} numbers not in the copy.\n" for k, r in reg.items()) + f"\nThese counts replace those in `{w.BATCH}_README.md`. Earlier bytes stay at the parent revision.\n").encode("utf-8")
    tsv = "".join(f"{was.get(p, '-')}\t{w.sha(b)}\t{len(b)}\t{p}\n" for p, b in sorted(new.items())).encode("utf-8")
    return new, reg, tsv, added


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "upload", "verify"]); ap.add_argument("--source", type=Path)
    ap.add_argument("--work", type=Path, required=True); ap.add_argument("--download-root", type=Path); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    if a.cmd == "plan":
        new, reg, tsv, added = build(a.source)
        if a.check:
            ok = MANIFEST.read_bytes() == tsv and w.REGISTER.read_bytes() == w.dump(reg) and all((a.work / p).read_bytes() == b for p, b in new.items())
            print("check:", "identical" if ok else "DIFFERENT"); sys.exit(not ok)
        for p, b in new.items(): (a.work / p).parent.mkdir(parents=True, exist_ok=True); (a.work / p).write_bytes(b)
        MANIFEST.write_bytes(tsv); w.REGISTER.write_bytes(w.dump(reg)); print(len(new), "files;", "added", added, "; manifest sha256", w.sha(tsv)); return
    m = {p: (old, h, int(n)) for old, h, n, p in (l.split("\t") for l in MANIFEST.read_text(encoding="utf-8").splitlines())}
    if any(p != NOTE and not p.startswith(PREFIX) for p in m): sys.exit("a path outside the paragraph records: stop")
    api = w.network(); kw = dict(repo_type="dataset")
    if not api.repo_info(w.REPO_ID, **kw).private: sys.exit("the dataset is not private: stop")
    tree = lambda rev: {x.path: x.blob_id for x in api.list_repo_tree(w.REPO_ID, recursive=True, revision=rev, **kw) if hasattr(x, "blob_id")}
    head = lambda b: next(x.target_commit for x in api.list_repo_refs(w.REPO_ID, **kw).branches if x.name == b)
    if a.cmd == "upload":
        from huggingface_hub import CommitOperationAdd
        for p, (_, h, n) in m.items():
            b = (a.work / p).read_bytes()
            if w.sha(b) != h or len(b) != n: sys.exit(f"staged bytes differ from the committed manifest: {p}")
        if head(w.BRANCH) != PARENT or head("main") != w.MAIN: sys.exit("a branch has moved since the plan: stop")
        t = tree(PARENT); wrong = [p for p, (old, _, _) in m.items() if (old == "-") == (p in t)]
        if wrong: sys.exit(f"the parent is not as planned: {wrong[:3]}")
        c = api.create_commit(w.REPO_ID, [CommitOperationAdd(p, str(a.work / p)) for p in m], repo_type="dataset", revision=w.BRANCH, parent_commit=PARENT,
                              commit_message=f"{BATCH}: correct derived paragraph records of the Regulations for the Army ({len(m)} files); originals unchanged")
        RECORD.write_bytes(w.dump(dict(record_kind="hf_write_record", repo=w.REPO_ID, repo_type="dataset", branch=w.BRANCH, batch_id=BATCH, parent_revision=PARENT, commit=c.oid,
            files=len(m), added=sum(o == "-" for o, _, _ in m.values()), replaced=sum(o != "-" for o, _, _ in m.values()), manifest_sha256=w.sha(MANIFEST.read_bytes()),
            at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))); print("HF commit", c.oid); return
    from huggingface_hub import snapshot_download
    rec = json.loads(RECORD.read_text(encoding="utf-8")); rev = rec["commit"]
    if a.download_root.exists() and any(a.download_root.iterdir()): sys.exit("the download folder must be fresh")
    want = {p: h for p, (h, _) in w.manifest().items()} | {p: h for p, (_, h, _) in m.items()}       # both batches as they stand now
    got = Path(snapshot_download(w.REPO_ID, repo_type="dataset", revision=rev, local_dir=a.download_root, allow_patterns=list(want), max_workers=4))
    bad = [p for p, h in want.items() if not (got / p).is_file() or w.sha((got / p).read_bytes()) != h]
    before, after = tree(PARENT), tree(rev)
    changed = {p for p, b in before.items() if after.get(p) != b}; added = set(after) - set(before)
    v = dict(at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), revision=rev, method="fresh download of both batches at the pinned commit compared with the manifests held in git; full tree compared with the parent",
        files=len(want), mismatched_or_missing=len(bad), originals={p: h for p, h in want.items() if p.startswith("data/raw/")}, parent_paths=len(before),
        replaced_equals_manifest=changed == {p for p, x in m.items() if x[0] != "-"}, added_equals_manifest=added == {p for p, x in m.items() if x[0] == "-"}, main_unchanged=head("main") == w.MAIN, private=True)
    v["all_ok"] = not bad and v["replaced_equals_manifest"] and v["added_equals_manifest"] and v["main_unchanged"]
    rec["verification"] = v; RECORD.write_bytes(w.dump(rec)); print(json.dumps(v, indent=1)); sys.exit(not v["all_ok"])


if __name__ == "__main__":
    main()
