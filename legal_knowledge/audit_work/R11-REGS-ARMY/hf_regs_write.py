"""Write the two owner-supplied volumes of the Regulations for the Army to the private HF dataset as new paths only.

    python -I hf_regs_write.py plan   --source <dir with the PDFs> --work <private dir> [--check]
    python -I hf_regs_write.py upload --work <private dir>
    python -I hf_regs_write.py verify --work <private dir> --download-root <fresh dir>

plan    builds originals, page-marked text, document metadata, paragraph records and manifest rows; validates the records
        against the repository schemas; writes HF_UPLOAD_MANIFEST.tsv (sha256, bytes, path) and PARAGRAPH_REGISTER.json.
        Both are committed to git before any upload. No text of the Regulations is written into this repository.
upload  one commit pinned to PARENT. Refuses if the dataset is not private, the branch has moved, any path exists, or
        a staged byte differs from the manifest.
verify  downloads every path at the new commit into a fresh folder and compares sha256 and size with the manifest; lists
        both trees and checks that nothing on the parent changed and that `main` did not move. Writes HF_WRITE_RECORD.json.

Network: IPv4 only, in this process (IPv6 HTTPS is reset on this host); xet off in this process. The locally saved
credential is used by huggingface_hub and is never read, printed or logged here.
"""
from __future__ import annotations
import argparse, csv, datetime as dt, hashlib, io, json, os, shutil, socket, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import regs_paragraphs as rp

REPO_ID, BRANCH = "hariomahlawat/mimamsa-corpus", "stream-a-mkr2"
PARENT = "0be2b74d4dfaa6157e8109f9310854e63c035770"
MAIN = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
BATCH = "r11_2026-12-16"
SUPPLIED = "2026-12-16T18:36:09+05:30"                                    # when the owner's files were copied to this machine
MANIFEST, REGISTER, RECORD = HERE / "HF_UPLOAD_MANIFEST.tsv", HERE / "PARAGRAPH_REGISTER.json", HERE / "HF_WRITE_RECORD.json"
TITLES = {"regulations-army-1987-vol-1": "Regulations for the Army, Volume I (paragraphs 1 to 550), typed copy",
          "regulations-army-1987-vol-2": "Regulations for the Army, Volume II (paragraphs 551 to 1405), typed copy"}
NOTE = ("Owner-supplied typed copy with a text layer; no title page, publisher or publication date is printed. Edition 1987 is inferred, "
        "not printed as a title: a draft amendment typed into Volume I at paragraph 364 names the 'Revised Edition, 1987'. Whether later "
        "amendments are complete is NOT verified. No access marking is printed; the owner states that both volumes are unclassified "
        "(2026-12-16). The owner designated this copy the project's authoritative reference; that is a project designation, not "
        "source authentication or legal validation.")


def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()
def dump(o) -> bytes: return (json.dumps(o, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def network():
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    orig = socket.getaddrinfo
    socket.getaddrinfo = lambda h, p, family=0, type=0, proto=0, flags=0: orig(h, p, socket.AF_INET, type, proto, flags)
    from huggingface_hub import HfApi
    return HfApi()


def rows(cols: list[str], data: list[dict]) -> bytes:
    b = io.StringIO(); w = csv.DictWriter(b, cols, lineterminator="\n"); w.writeheader(); w.writerows(data)
    return b.getvalue().encode("utf-8")


def files(source: Path) -> tuple[dict[str, bytes], dict]:
    out, reg, man, raw = {}, {}, [], []
    for doc, d in rp.build(source).items():
        v = rp.VOLUMES[doc]; h = v["sha256"]; pdf = (source / v["file"]).read_bytes()
        rawp, url = f"data/raw/manual_upload/0000/{h}.pdf", f"urn:mimamsa:owner-supplied:sha256:{h}"
        out[rawp] = pdf
        out[f"data/text/{doc}.txt"] = d["text"].encode("utf-8")
        meta = dict(schema_version="0.2.0", doc_id=doc, doc_type="regulations", title=TITLES[doc], number=None, issuing_authority=None, issue_date=None,
            effective_date=None, status="unknown", status_note="Typed copy; edition inferred as 1987; completeness of later amendments not verified.",
            source="manual_upload", source_url=url, source_aliases=[], retrieved_at=SUPPLIED, sha256=h, raw_path=rawp, mime_type="application/pdf",
            page_count=len(d["pages"]), access_marking=None, text_method="pdf_text", ocr_confidence=None, ocr_low_confidence_pages=[],
            relations=[], field_provenance=dict(title="human", status="human", status_note="human", curation_note="human"), language="en",
            original_filename=v["file"], text_path=f"data/text/{doc}.txt", text_quality="ok", needs_ocr=False,
            pages_without_text=[i for i, t in enumerate(d["pages"], 1) if not t.strip()], curation_note=NOTE)
        out[f"data/meta/{doc}.json"] = dump(meta)
        for r in d["recs"]:
            n = r["number"].lower()
            out[f"data/sections/{doc}/para{n}.json"] = dump(dict(schema_version="0.2.0", section_id=f"{doc}#para{n}", parent_doc_id=doc, unit="paragraph",
                number=r["number"], heading=r["heading"], chapter=None, order=r["order"], text=r["text"], page_start=r["page_start"], page_end=r["page_end"],
                status="unknown", status_note="The copy itself marks this wording as a draft amendment; whether it was issued is not known." if r["draft_wording"]
                else "Amendments after the typed copy are not verified.", amendment_history=[], notes=[], source_record=None,
                field_provenance=dict(text="rule", heading="rule", status="human")))
        reg[doc] = dict(sha256=h, bytes=len(pdf), pages=len(d["pages"]), first=v["first"], last=v["last"], with_text=len(d["recs"]),
                        lettered=[r["number"] for r in d["recs"] if r["number"][-1].isalpha()], printed_blank=d["blank"], not_in_copy=d["missing"],
                        draft_wording=[r["number"] for r in d["recs"] if r["draft_wording"]])
        man.append(dict(doc_id=doc, type="regulations", status="unknown", source_url=url, sha256=h, retrieved_at=SUPPLIED))
        raw.append(dict(sha256=h, raw_path=rawp, bytes=len(pdf), content_type="application/pdf", retrieved_at=SUPPLIED, source_url=url, doc_id=doc,
                        parent_doc_id="", category="regulations", title=TITLES[doc], original_filename=v["file"]))
    out[f"data/manifest_additions/{BATCH}_manifest.csv"] = rows(list(man[0]), man)
    out[f"data/manifest_additions/{BATCH}_raw_manifest.csv"] = rows(list(raw[0]), raw)
    out[f"data/manifest_additions/{BATCH}_README.md"] = (f"# {BATCH}: Regulations for the Army, two typed volumes (branch {BRANCH})\n\nNew paths only, at parent `{PARENT}`; "
        f"`main` is unchanged. The originals are byte copies of the owner's files.\n\n{NOTE}\n\n" + "".join(
        f"- `{k}`: {r['pages']} pages, {r['with_text']} paragraph records, {len(r['printed_blank'])} numbers printed blank, {len(r['not_in_copy'])} numbers not in the copy.\n"
        for k, r in reg.items()) + "\nThe owner's separate travel regulations file is excluded on the owner's instruction. Nothing here is released or legally approved.\n"
        "Upload manifest and verification record: GitHub, `legal_knowledge/audit_work/R11-REGS-ARMY/`.\n").encode("utf-8")
    return out, reg


def check_schemas(out: dict[str, bytes]) -> None:
    import jsonschema
    from referencing import Registry, Resource
    S = HERE.parents[2] / "schema"
    load = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in S.glob("*.schema.json")}
    regy = Registry().with_resources([(k, Resource.from_contents(v)) for n, v in load.items() for k in {n, v.get("$id", n)}])
    val = {k: jsonschema.Draft202012Validator(load[f"{k}.schema.json"], registry=regy) for k in ("document", "section")}
    bad = [(p, e.message[:120]) for p, b in out.items() for k in (["document"] if p.startswith("data/meta/") else ["section"] if p.startswith("data/sections/") else [])
           for e in val[k].iter_errors(json.loads(b))]
    if bad: sys.exit(f"{len(bad)} schema error(s): {bad[:3]}")


def manifest() -> dict[str, tuple[str, int]]:
    return {p: (h, int(n)) for h, n, p in (l.split("\t") for l in MANIFEST.read_text(encoding="utf-8").splitlines())}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "upload", "verify"]); ap.add_argument("--source", type=Path)
    ap.add_argument("--work", type=Path, required=True); ap.add_argument("--download-root", type=Path); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    if a.cmd == "plan":
        out, reg = files(a.source); check_schemas(out)
        tsv = "".join(f"{sha(b)}\t{len(b)}\t{p}\n" for p, b in sorted(out.items())).encode("utf-8")
        if a.check:
            ok = MANIFEST.read_bytes() == tsv and REGISTER.read_bytes() == dump(reg) and all((a.work / p).read_bytes() == b for p, b in out.items())
            print("check:", "identical" if ok else "DIFFERENT"); sys.exit(not ok)
        for p, b in out.items(): (a.work / p).parent.mkdir(parents=True, exist_ok=True); (a.work / p).write_bytes(b)
        MANIFEST.write_bytes(tsv); REGISTER.write_bytes(dump(reg))
        print(len(out), "files", sum(map(len, out.values())), "bytes, manifest sha256", sha(tsv), "; records valid"); return
    m = manifest(); api = network(); kw = dict(repo_type="dataset")
    if not api.repo_info(REPO_ID, **kw).private: sys.exit("the dataset is not private: stop")
    tree = lambda rev: {x.path: x.blob_id for x in api.list_repo_tree(REPO_ID, recursive=True, revision=rev, **kw) if hasattr(x, "blob_id")}
    head = lambda b: next(x.target_commit for x in api.list_repo_refs(REPO_ID, **kw).branches if x.name == b)
    if a.cmd == "upload":
        from huggingface_hub import CommitOperationAdd
        for p, (h, n) in m.items():
            b = (a.work / p).read_bytes()
            if sha(b) != h or len(b) != n: sys.exit(f"staged bytes differ from the committed manifest: {p}")
        if head(BRANCH) != PARENT or head("main") != MAIN: sys.exit("a branch has moved since the plan: stop")
        clash = set(m) & set(tree(PARENT))
        if clash: sys.exit(f"{len(clash)} path(s) already exist: {sorted(clash)[:3]}")
        c = api.create_commit(REPO_ID, [CommitOperationAdd(p, str(a.work / p)) for p in m], repo_type="dataset", revision=BRANCH, parent_commit=PARENT,
                              commit_message=f"{BATCH}: add the two typed volumes of the Regulations for the Army ({len(m)} new files)")
        RECORD.write_bytes(dump(dict(record_kind="hf_write_record", repo=REPO_ID, repo_type="dataset", branch=BRANCH, batch_id=BATCH, parent_revision=PARENT,
            commit=c.oid, files=len(m), bytes=sum(n for _, n in m.values()), manifest_sha256=sha(MANIFEST.read_bytes()), at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))))
        print("HF commit", c.oid); return
    rec = json.loads(RECORD.read_text(encoding="utf-8")); rev = rec["commit"]
    if a.download_root.exists() and any(a.download_root.iterdir()): sys.exit("the download folder must be fresh")
    from huggingface_hub import hf_hub_download, snapshot_download
    got = Path(snapshot_download(REPO_ID, repo_type="dataset", revision=rev, local_dir=a.download_root, allow_patterns=list(m), max_workers=4))
    bad = [p for p, (h, n) in m.items() if not (got / p).is_file() or (got / p).stat().st_size != n or sha((got / p).read_bytes()) != h]
    before, after = tree(PARENT), tree(rev)
    changed = [p for p, b in before.items() if after.get(p) != b]; added = set(after) - set(before)
    # huggingface_hub appends one storage rule per uploaded binary to the attributes file. Only that exact append is accepted.
    attr, attr_ok = ".gitattributes", True
    if attr in changed:
        old, new = (Path(hf_hub_download(REPO_ID, attr, repo_type="dataset", revision=v, local_dir=a.download_root / f"_attr_{v[:8]}")).read_bytes() for v in (PARENT, rev))
        want = {f"{p} filter=lfs diff=lfs merge=lfs -text" for p in m if p.endswith(".pdf")}
        tail = new[len(old):].decode("utf-8").split("\n")
        attr_ok = new.startswith(old) and {t for t in tail if t} == want and len([t for t in tail if t]) == len(want)
    other = [p for p in changed if p != attr]
    ok = not bad and not other and attr_ok and added == set(m) and head("main") == MAIN
    rec["verification"] = dict(at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), revision=rev, method="fresh download at the pinned commit compared with the manifest held in git; full tree compared with the parent",
        files=len(m), mismatched_or_missing=len(bad), originals={p: m[p][0] for p in m if p.startswith("data/raw/")}, parent_paths=len(before), parent_paths_changed_or_missing=len(other),
        attributes_file_change="two appended storage rules for the uploaded originals, nothing else" if attr in changed and attr_ok else "none" if attr not in changed else "UNEXPECTED",
        paths_added=len(added), added_equals_manifest=added == set(m), main_unchanged=head("main") == MAIN, private=True,
        all_ok=ok)
    RECORD.write_bytes(dump(rec)); print(json.dumps(rec["verification"], indent=1)); sys.exit(not rec["verification"]["all_ok"])


if __name__ == "__main__":
    main()
