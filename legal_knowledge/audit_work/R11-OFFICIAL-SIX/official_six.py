"""Six official files approved by the owner on 2026-12-16: records, upload to the private HF dataset as new paths only, verification.

    python -I -X utf8 official_six.py plan   --batch a|b --source <dir> --work <private dir> [--check]
    python -I -X utf8 official_six.py upload --batch a|b --work <private dir> --parent <HF commit>
    python -I -X utf8 official_six.py verify --batch a|b --work <private dir> --download-root <fresh dir>

Batch a: the Inter-Services Organisations Act 2023, its commencement notification and Rules 2025, the Entitlement Rules 2008 and
the 1978 adjustment-of-jurisdiction rules. Batch b: the Entitlement Rules 2023 with the Guide to Medical Officers 2023.
--source holds the PDFs under raw/ and, for scans, <key>.txt (page-marked OCR) and <key>_conf.json (mean confidence per page).

data/text/<doc>.txt is what the library serves. For a scan it holds only pages at or above MIN_CONF; the others are listed in
the metadata (ocr_low_confidence_pages) and their unreviewed text is kept apart in data/text_ocr/r11/. For the High Court
compilation it holds only the four pages that print the 1978 rules; the whole file is preserved as the original.
The manifest (sha256, bytes, path) is committed before the upload. Network: IPv4 and no xet, in this process only; the saved
credential is used by huggingface_hub and never read, printed or logged here.
"""
from __future__ import annotations
import argparse, csv, datetime as dt, hashlib, io, json, os, re, socket, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ID, BRANCH, MAIN = "hariomahlawat/mimamsa-corpus", "stream-a-mkr2", "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
MIN_CONF = 80.0
EDITIONS = "Three editions are known (1982, 2008, 2023); which applies turns on the date of the case and needs a legal reviewer. "
UNCHECKED = "Later amendment or repeal has not been checked."
DOCS = {
 "act-inter-services-organisations-2023": dict(batch="a", file="iso_act_2023_gazette_248104.pdf", sha="3e76c9c37b39568d8d6214aa38812fb237f3356428ec5e4ed892ccdab70c5ab5",
   url="https://egazette.gov.in/WriteReadData/2023/248104.pdf", at="2026-12-16T14:13:13Z", raw="egazette/2023", type="act", number="Act 28 of 2023", authority="Parliament",
   title="The Inter-services Organisations (Command, Control and Discipline) Act, 2023", issued="2023-08-15", effective="2024-05-10",
   note="Brought into force on 10 May 2024 by S.R.O. 13(E) of 8 May 2024. " + UNCHECKED, curation="Gazette copy as first published."),
 "notification-iso-act-2023-commencement-sro-13e-2024": dict(batch="a", file="iso_act_commencement_sro13e_254112.pdf", sha="c91a1caf4051521bbee5d0184816ab5261eac4140a063d24855531f37dd24a93",
   url="https://egazette.gov.in/WriteReadData/2024/254112.pdf", at="2026-12-16T14:15:10Z", raw="egazette/2024", type="notification", number="S.R.O. 13(E)", authority="Ministry of Defence",
   title="Commencement of the Inter-services Organisations (Command, Control and Discipline) Act, 2023: S.R.O. 13(E) of 8 May 2024", issued="2024-05-08", effective="2024-05-10",
   note="Appoints 10 May 2024 as the commencement date of Act 28 of 2023.", curation="Title supplied; the notification prints none. Hindi and English.",
   relations=[("implements", "act-inter-services-organisations-2023", "Inter-Services Organisations (Command, Control and Discipline) Act, 2023", "2024-05-10", "the Central Government hereby appoints the 10th day of May, 2024", 2, "extracted", None)]),
 "rules-inter-services-organisations-2025": dict(batch="a", file="iso_rules_2025_egazette_263405.pdf", sha="599dde4ac603cbcf94d76f73a3908c16acdbf4a3fb27bb2233e8c48b0c6a5623",
   url="https://egazette.gov.in/WriteReadData/2025/263405.pdf", at="2026-12-16T14:20:23Z", raw="egazette/2025", type="rules", number="S.R.O. 10(E)", authority="Ministry of Defence",
   title="The Inter-services Organisations (Command, Control and Discipline) Rules, 2025", issued="2025-05-27", effective="2025-05-27", parent="act-inter-services-organisations-2023",
   note="In force from publication in the Gazette (27 May 2025), as rule 1 states. " + UNCHECKED, curation="Gazette copy as first published. Hindi and English.",
   relations=[("implements", "act-inter-services-organisations-2023", "Inter-services Organisations (Command, Control and Discipline) Act, 2023", None, "In exercise of the powers conferred by section 11 of the Inter-services Organisations", 3, "extracted", None)]),
 "rules-entitlement-casualty-pensionary-awards-2008": dict(batch="a", file="er2008_desw.pdf", ocr="er2008", sha="e268b638ffcace899ba896dc9898a75b2068192a5efaa25c08778145df824d21",
   url="https://desw.gov.in/sites/default/files/ER-2008.pdf", at="2026-12-16T14:12:59Z", raw="official_copies/2010", type="rules", number=None, authority="Ministry of Defence",
   title="Entitlement Rules for Casualty Pensionary Awards to Armed Forces Personnel, 2008", issued="2010-01-18", effective="2008-01-01",
   note=EDITIONS + "Not marked as current: a letter of 21 September 2023 issued a 2023 edition. Circulated by departmental letter of 18 January 2010; Gazette publication not established.",
   curation="Scan. Pages 1 to 8: covering letter and the rules. Annexed older papers, kept out of the served text until reviewed: pages 9 to 12, Ministry of Defence letter of 16 April 1996 (ex-gratia awards, cadets); "
            "13 to 20, General Headquarters memorandum of 25 November 1946 to medical officers; 21, entitlement rules for periods of emergency; 22 to 23, classification of diseases.",
   relations=[("supersedes", None, "Entitlement Rules for Casualty Pensionary Awards to Armed Forces Personnel, 1982", None, "supersede the Entitlement Rules for Casualty", 2, "llm_proposed",
               "Proposed from the rules' own words. A Supreme Court decision of 15 September 2026 (2026 INSC 993) deals with both editions. Awaiting legal review.")]),
 "rules-criminal-courts-court-martial-adjustment-1978": dict(batch="a", file="hcraj_general_rules.pdf", pages=(408, 411), sha="a723ded8dabe145a313d9cc153409b037a093f25261442c97e85b57221a84529",
   url="https://hcraj.nic.in/hcraj/Allfiles/GeneralRules_CivilCriminal_02092020.pdf", at="2026-12-16T14:20:41Z", raw="hc/2020", type="rules", number="S.O. 488", authority="Central Government",
   title="The Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules, 1978 (as reproduced in High Court rules)", issued=None, effective=None,
   note="As reproduced in High Court rules. Gazette text not held; a reported 1987 amendment is not verified; whether the rules continue under the Bharatiya Nagarik Suraksha Sanhita, 2023 is not established.",
   curation="The original is the Rajasthan High Court's 438-page General Rules (as amended to 2 September 2020). Only pages 408 to 411 (Appendix G), which print these rules, are in the text. Rules 3 to 9 were compared word by word "
            "with the Uttarakhand High Court's copy: typing differences only. Made by the Central Government under section 475 of the Code of Criminal Procedure, 1973, not by the High Court.",
   relations=[("supersedes", None, "Criminal Courts and Court-Martial (Adjustment of Jurisdiction) Rules, 1968", None, "in supersession of the Criminal Courts and Court-Martial", 408, "llm_proposed", "Proposed from the rules' own words. Awaiting legal review.")]),
 "rules-entitlement-casualty-pension-disability-2023": dict(batch="b", file="er2023_desw.pdf", ocr="er2023", sha="68bd4f3b1b8a648ffa91c68e770a290598795ab1cae1b145070451a7fd3a13e6",
   url="https://desw.gov.in/sites/default/files/Entitlement%20Rules%202023.pdf", at="2026-12-16T14:24:29Z", raw="official_copies/2023", type="rules", number=None, authority="Ministry of Defence",
   title="Entitlement Rules for Casualty Pension and Disability Compensation Awards to Armed Forces Personnel, 2023, with the Guide to Medical Officers, 2023", issued="2023-09-21", effective="2023-09-21",
   note=EDITIONS + "Issued by departmental letter of 21 September 2023, stated to apply from that date; Gazette publication not established.",
   curation="Scan. Page 1: covering letter; 2 to 19: the rules; 36 to 187: Guide to Medical Officers, 2023. Annexed older papers, kept out of the served text until reviewed: pages 20 to 27, General Headquarters memorandum to medical officers; "
            "28, 30 and 31, classification of diseases; 29, entitlement rules for periods of emergency; 32 to 35, Ministry of Defence letter on ex-gratia awards to cadets. Some form and table pages of the Guide are also held back for weak recognition.",
   relations=[("supersedes", "rules-entitlement-casualty-pensionary-awards-2008", "Entitlement Rules for Casualty Pensionary Awards to Armed Force Personnel, 2008", "2023-09-21", "in supersession of all previous orders/rules on the subject", 1, "llm_proposed",
               "Proposed from the covering letter and rule 1. Which cases the 2023 rules govern is not settled here. Awaiting legal review.")]),
}


def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()
def dump(o) -> bytes: return (json.dumps(o, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
def flat(s: str) -> str: return re.sub(r"\s+", " ", s)
def paths(batch: str): return HERE / f"HF_UPLOAD_MANIFEST_{batch}.tsv", HERE / f"HF_WRITE_RECORD_{batch}.json"


def rows(data: list[dict]) -> bytes:
    b = io.StringIO(); w = csv.DictWriter(b, list(data[0]), lineterminator="\n"); w.writeheader(); w.writerows(data); return b.getvalue().encode("utf-8")


def build(batch: str, src: Path) -> dict[str, bytes]:
    import fitz
    out, man, raw, tag = {}, [], [], f"r11_2026-12-16_official_{batch}"
    for doc, d in DOCS.items():
        if d["batch"] != batch: continue
        b = (src / "raw" / d["file"]).read_bytes()
        if sha(b) != d["sha"]: sys.exit(f"{d['file']}: sha256 differs from the record")
        with fitz.open(stream=b, filetype="pdf") as f: pages = [p.get_text().replace("\r", "") for p in f]
        low, conf = [], None
        if "ocr" in d:
            full = (src / f"{d['ocr']}.txt").read_text(encoding="utf-8"); c = json.loads((src / f"{d['ocr']}_conf.json").read_text())
            parts = dict((int(n), t) for n, t in re.findall(r"\[\[page (\d+)\]\]\n(.*?)(?=\[\[page \d+\]\]\n|\Z)", full, re.S))
            if sorted(parts) != list(range(1, len(pages) + 1)) or len(c) != len(pages): sys.exit(f"{doc}: the OCR does not cover every page once")
            low = [i for i, x in enumerate(c, 1) if x is None or x < MIN_CONF]; kept = {i: t for i, t in parts.items() if i not in low}
            conf = round(sum(c[i - 1] for i in kept) / len(kept) / 100, 4)
            out[f"data/text_ocr/r11/{doc}.txt"] = full.encode("utf-8")
        else:
            lo, hi = d.get("pages", (1, len(pages))); kept = {i: pages[i - 1] for i in range(lo, hi + 1)}
        text = "".join(f"[[page {i}]]\n{t.rstrip()}\n" for i, t in sorted(kept.items()))
        out[f"data/text/{doc}.txt"] = text.encode("utf-8")
        rel = []
        for typ, target, ref, eff, ev, page, confd, note in d.get("relations", []):
            if ev not in flat(kept[page]): sys.exit(f"{doc}: the evidence is not printed on page {page}")
            rel.append(dict(schema_version="0.2.0", source_doc_id=doc, type=typ, target_doc_id=target, target_ref_raw=ref, effective_date=eff, evidence=ev,
                            evidence_location=dict(doc_id=doc, page=page), confidence=confd, **(dict(review_note=note) if note else {})))
        rawp = f"data/raw/{d['raw']}/{d['sha']}.pdf"; out[rawp] = b
        out[f"data/meta/{doc}.json"] = dump(dict(schema_version="0.2.0", doc_id=doc, doc_type=d["type"], title=d["title"], number=d["number"], issuing_authority=d["authority"], issue_date=d["issued"],
            effective_date=d["effective"], status="unknown", status_note=d["note"], source=d["raw"].split("/")[0], source_url=d["url"], source_aliases=[], retrieved_at=d["at"], sha256=d["sha"], raw_path=rawp,
            mime_type="application/pdf", page_count=len(pages), access_marking=None, text_method="ocr" if "ocr" in d else "pdf_text", ocr_confidence=conf, ocr_low_confidence_pages=low, relations=rel,
            field_provenance=dict(title="human", status="human", status_note="human", issue_date="human", effective_date="human", issuing_authority="human", curation_note="human", relations="llm"),
            language="en", parent_doc_id=d.get("parent"), original_filename=d["url"].rsplit("/", 1)[1], text_path=f"data/text/{doc}.txt", text_quality="ok", needs_ocr=False, pages_without_text=[], curation_note=d["curation"]))
        man.append(dict(doc_id=doc, type=d["type"], status="unknown", source_url=d["url"], sha256=d["sha"], retrieved_at=d["at"]))
        raw.append(dict(sha256=d["sha"], raw_path=rawp, bytes=len(b), content_type="application/pdf", retrieved_at=d["at"], source_url=d["url"], doc_id=doc, parent_doc_id=d.get("parent") or "", category=d["type"], title=d["title"],
                        original_filename=d["url"].rsplit("/", 1)[1]))
    out[f"data/manifest_additions/{tag}_manifest.csv"] = rows(man); out[f"data/manifest_additions/{tag}_raw_manifest.csv"] = rows(raw)
    out[f"data/manifest_additions/{tag}_README.md"] = (f"# {tag}: official files approved by the owner on 2026-12-16 (branch {BRANCH})\n\nNew paths only; `main` is unchanged. Originals are byte copies of the files downloaded from the addresses in the metadata.\n\n"
        + "".join(f"- `{m['doc_id']}`\n" for m in man) + "\nStatus is `unknown` throughout. No edition of the entitlement rules is marked as governing, and supersession is recorded only as a proposal awaiting legal review. "
        "`data/text_ocr/r11/` holds unreviewed text recognition of every page of a scan, including pages left out of `data/text/`; do not use it as evidence.\n\nManifest and verification record: GitHub, `legal_knowledge/audit_work/R11-OFFICIAL-SIX/`.\n").encode("utf-8")
    import jsonschema
    from referencing import Registry, Resource
    S = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (HERE.parents[2] / "schema").glob("*.schema.json")}
    reg = Registry().with_resources([(k, Resource.from_contents(v)) for n, v in S.items() for k in {n, v.get("$id", n)}]); val = jsonschema.Draft202012Validator(S["document.schema.json"], registry=reg)
    bad = [(p, e.message[:160]) for p, b in out.items() if p.startswith("data/meta/") for e in val.iter_errors(json.loads(b))]
    if bad: sys.exit(f"schema: {bad[:4]}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "upload", "verify"]); ap.add_argument("--batch", choices=["a", "b"], required=True); ap.add_argument("--source", type=Path)
    ap.add_argument("--work", type=Path, required=True); ap.add_argument("--parent"); ap.add_argument("--download-root", type=Path); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    MAN, REC = paths(a.batch)
    if a.cmd == "plan":
        out = build(a.batch, a.source); tsv = "".join(f"{sha(b)}\t{len(b)}\t{p}\n" for p, b in sorted(out.items())).encode("utf-8")
        if a.check: ok = MAN.read_bytes() == tsv and all((a.work / p).read_bytes() == b for p, b in out.items()); print("check:", "identical" if ok else "DIFFERENT"); sys.exit(not ok)
        for p, b in out.items(): (a.work / p).parent.mkdir(parents=True, exist_ok=True); (a.work / p).write_bytes(b)
        MAN.write_bytes(tsv); print(len(out), "files", sum(map(len, out.values())), "bytes; manifest sha256", sha(tsv)); return
    m = {p: (h, int(n)) for h, n, p in (l.split("\t") for l in MAN.read_text(encoding="utf-8").splitlines())}
    os.environ["HF_HUB_DISABLE_XET"] = "1"; orig = socket.getaddrinfo
    socket.getaddrinfo = lambda h, p, family=0, type=0, proto=0, flags=0: orig(h, p, socket.AF_INET, type, proto, flags)
    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download, snapshot_download
    api, kw = HfApi(), dict(repo_type="dataset")
    if not api.repo_info(REPO_ID, **kw).private: sys.exit("the dataset is not private: stop")
    tree = lambda rev: {x.path: (x.blob_id, x.lfs.sha256 if getattr(x, "lfs", None) else None) for x in api.list_repo_tree(REPO_ID, recursive=True, revision=rev, **kw) if hasattr(x, "blob_id")}
    head = lambda b: next(x.target_commit for x in api.list_repo_refs(REPO_ID, **kw).branches if x.name == b)
    if a.cmd == "upload":
        for p, (h, n) in m.items():
            b = (a.work / p).read_bytes()
            if sha(b) != h or len(b) != n: sys.exit(f"staged bytes differ from the committed manifest: {p}")
        if head(BRANCH) != a.parent or head("main") != MAIN: sys.exit("a branch has moved: stop")
        t = tree(a.parent); clash = set(m) & set(t); held = {x[1] for x in t.values()} & {h for p, (h, _) in m.items() if p.startswith("data/raw/")}
        if clash or held: sys.exit(f"already in the dataset: paths {sorted(clash)[:3]}, originals {sorted(held)}")
        c = api.create_commit(REPO_ID, [CommitOperationAdd(p, str(a.work / p)) for p in m], repo_type="dataset", revision=BRANCH, parent_commit=a.parent, commit_message=f"r11_2026-12-16_official_{a.batch}: add official files ({len(m)} new files)")
        REC.write_bytes(dump(dict(record_kind="hf_write_record", repo=REPO_ID, repo_type="dataset", branch=BRANCH, batch_id=f"r11_2026-12-16_official_{a.batch}", parent_revision=a.parent, commit=c.oid, files=len(m),
            manifest_sha256=sha(MAN.read_bytes()), at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))); print("HF commit", c.oid); return
    rec = json.loads(REC.read_text(encoding="utf-8")); rev, par = rec["commit"], rec["parent_revision"]
    if a.download_root.exists() and any(a.download_root.iterdir()): sys.exit("the download folder must be fresh")
    got = Path(snapshot_download(REPO_ID, repo_type="dataset", revision=rev, local_dir=a.download_root, allow_patterns=list(m), max_workers=4))
    bad = [p for p, (h, n) in m.items() if not (got / p).is_file() or sha((got / p).read_bytes()) != h]
    before, after, attr = tree(par), tree(rev), ".gitattributes"; changed = {p for p, b in before.items() if after.get(p) != b}; attr_ok = True
    if attr in changed:      # huggingface_hub appends one storage rule per uploaded binary: only that exact append is accepted
        old, new = (Path(hf_hub_download(REPO_ID, attr, repo_type="dataset", revision=v, local_dir=a.download_root / f"_attr_{v[:8]}")).read_bytes() for v in (par, rev))
        attr_ok = new.startswith(old) and sorted(x for x in new[len(old):].decode().split("\n") if x) == sorted(f"{p} filter=lfs diff=lfs merge=lfs -text" for p in m if p.endswith(".pdf"))
    v = dict(at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), revision=rev, method="fresh download at the pinned commit compared with the manifest held in git; full tree compared with the parent", files=len(m), mismatched_or_missing=len(bad),
        originals={p: h for p, (h, _) in m.items() if p.startswith("data/raw/")}, parent_paths=len(before), parent_paths_changed_or_missing=len(changed - {attr}), attributes_file_change="none" if attr not in changed else "appended storage rules for the originals only" if attr_ok else "UNEXPECTED",
        added_equals_manifest=set(after) - set(before) == set(m), main_unchanged=head("main") == MAIN, private=True)
    v["all_ok"] = not bad and not changed - {attr} and attr_ok and v["added_equals_manifest"] and v["main_unchanged"]
    rec["verification"] = v; REC.write_bytes(dump(rec)); print(json.dumps(v, indent=1)); sys.exit(not v["all_ok"])


if __name__ == "__main__":
    main()
