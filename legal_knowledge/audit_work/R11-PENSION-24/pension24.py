"""24 Army pension and disability files approved by the owner on 2026-12-17: records, upload to the private HF dataset as new
paths only, verification.

    python -I -X utf8 pension24.py plan   --source <dir> --work <private dir> [--check]
    python -I -X utf8 pension24.py upload --work <private dir> --parent <HF commit>
    python -I -X utf8 pension24.py verify --work <private dir> --download-root <fresh dir>

--source holds fetch_log.tsv (the acquisition log: time, file, address, status, type, bytes), raw/<file>.pdf and, for every file, ocr/<stem>.txt (page-marked text: the PDF text layer where it reads as
text, otherwise Tesseract) and ocr/<stem>.json ({page: {method, conf, chars}}). Source: the Department of Ex-Servicemen
Welfare site; addresses and fetch times from the acquisition log (one logged request each, 2026-12-16).

data/text/<doc>.txt is what the library serves: pages with a usable text layer, and recognised pages at or above MIN_CONF.
The other pages are listed in the metadata (ocr_low_confidence_pages) and the unreviewed recognition of every recognised page
is kept apart in data/text_ocr/r11/. Number and date are as printed, read from the page image where recognition is doubtful.
Status is `unknown` for every file: later amendment, supersession or withdrawal has not been checked, and no letter is
marked as governing. No relation is proposed here. The manifest (sha256, bytes, path) is committed before the upload.
Network: IPv4 and no xet, in this process only; the saved credential is used by huggingface_hub and never read, printed
or logged here.
"""
from __future__ import annotations
import argparse, csv, datetime as dt, hashlib, io, json, os, re, socket, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ID, BRANCH, MAIN = "hariomahlawat/mimamsa-corpus", "stream-a-mkr2", "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
TAG = "r11_2026-12-17_pension24"
MIN_CONF = 80.0
MOD = "Ministry of Defence, Department of Ex-Servicemen Welfare"
UNCHECKED = "Later amendment, supersession or withdrawal has not been checked."
DESW = "https://desw.gov.in/sites/default/files/"
WDESW = "https://www.desw.gov.in/sites/default/files/"
# key: (file, sha256, url, fetched_at, doc_id, number as printed, issue date as printed, title (subject as printed), note)
L = [
 ("desw_006_20170904.pdf", "59196b02aa8d6e4a9a01f5128c739cc6a1181af3decda5a85e6ccd1b6a793779", DESW + "2107.09.04--Pen-Policy.pdf", "2026-12-16T15:09:41Z",
  "xorder-mod-desw-2017-09-04-7cpc-pension-casualty-awards", "No. 17(02)/2016-D(Pen/Pol)", "2017-09-04",
  "Implementation of the Government decision on the recommendations of the Seventh Central Pay Commission: revision of provisions regulating pension, gratuity, commutation of pension and family pension, including casualty pensionary awards, for Commissioned Officers, Junior Commissioned Officers and Other Ranks retiring or dying in harness on or after 1.1.2016",
  "The source address is printed with the year 2107 as on the department's site."),
 ("desw_010_20170629.pdf", "897307775ca5cca734d92576d8da24dd75448be4b854d3fdd55d145d612cf550", DESW + "2017-06.29-Pen-Legal.pdf", "2026-12-16T14:35:14Z",
  "xorder-mod-desw-2017-06-29-nana-court-orders", "F.No. 4(17)2015/D (Pen/Legal)", "2017-06-29",
  "Implementation of orders of Hon'ble Courts/AFTs in Neither Attributable to Nor Aggravated (NANA) by service cases", ""),
 ("desw_013_20170519.pdf", "d7cf1f6af3082ced57d22c3a1da084e1ebbb1df4f8", None, None,
  "xorder-mod-desw-2017-05-19-disability-element-retained-in-service", "No. 16(05)/2008/D(Pension/Policy)", "2017-05-19",
  "Grant of disability element to Armed Forces personnel retained in service despite disability attributable to or aggravated by military service", ""),
 ("desw_019_20160808.pdf", "34bbb692355e4256e1087f643692d3489e8d72bdf870dd75f26675aa8305aaad", DESW + "2016.08.08-Pen-Policy.pdf", "2026-12-16T14:35:23Z",
  "xorder-mod-desw-2016-08-08-calculation-two-types-of-disability", "No. 16(02)/2015-D(Pen/Pol)", "2016-08-08",
  "Method of calculation of disability where two types of IDs are involved", ""),
 ("desw_025_20160517.pdf", "1e83bb66d1c346b168e47acfd847dedd7f2838a9aeff6cc029dbf3b6a750eb22", DESW + "2016.05.17-Pen-Policy.pdf", "2026-12-16T14:35:27Z",
  "xorder-mod-desw-2016-05-17-time-limit-pension-appeals", "No. 1(3)/2008/D(Pen/Pol)", "2016-05-17",
  "Prescription of time limit for filing appeal for grant of Ordinary Family Pension, Special Family Pension, Liberalized Family Pension and disability/war injury pension/element etc.", ""),
 ("desw_048_20141015.pdf", "0c3db9b85737d6c008f224bae5e5e4f40972484a9cb3a7066004169fcdb2037d", DESW + "2014.10.15-Pen-Policy.pdf", "2026-12-16T14:35:30Z",
  "xorder-mod-desw-2014-10-15-appellate-committee-composition", "No. 1(3)/2002-D(Pension/Policy)/ Vol III", "2014-10-15",
  "Composition of Appellate Committee to consider appeal against rejection of claim for disability pension", ""),
 ("desw_049_20140915.pdf", "9d2a911750b41744f52d5ea8d2a1f56c01176f25f5", None, None,
  "xorder-mod-desw-2014-09-15-broad-banding-pre-1996-invalided", "No 12(16)/2009/D(Pen/Policy)", "2014-09-15",
  "Rationalization of casualty pensionary awards for the Armed Forces Officers and Personnel Below Officer Rank (PBOR) invalided out from service prior to 1.1.1996: extension of benefit of broad banding of percentage of disability/war injury", ""),
 ("desw_077_20120525.pdf", "3ad83aa67456bb3d84d8667d1dbb5c3aa24b", None, None,
  "xorder-mod-desw-2012-05-25-er-2008-appellate-committee", "No. 16(2)/2008/D(Pen/Pol)", "2012-05-25",
  "Entitlement Rules for Casualty Pensionary Award to Armed Forces Personnel, 2008 and composition of Appellate Committee to consider appeal against rejection of claim for disability pension", ""),
 ("desw_093_20110215.pdf", "37515e3f90dc", None, None,
  "xorder-mod-desw-2011-02-15-special-benefits-death-disability-pre-2006", "No 17(4)/2008(1)/D (Pen/Policy)/ - Vol-V", "2011-02-15",
  "Rationalization of casualty pensionary awards for the Armed Forces Officers and Personnel Below Officer Rank (PBOR): special benefits in cases of death and disability in service prior to 1.1.2006", ""),
 ("desw_117_20100119.pdf", "d44f1fd5b7dac578d0df92d85137c8fc61ce", None, None,
  "xorder-mod-desw-2010-01-19-disability-war-injury-element-revision", "No.10 (01)/D (Pen/Pol)/2009/Vol.II", "2010-01-19",
  "Revision of Disability/War Injury Element of pension in respect of Armed Forces Officers and PBOR pensioners based on the recommendations of Cabinet Secretary Committee Report", ""),
 ("desw_138_20090505.pdf", "f2c84cf84a065a091789ecd82438c554361b1682bb4ff706bdd85ee01f8a0079", WDESW + "2009.05.05-Pen-Policy.pdf", "2026-12-16T14:35:53Z",
  "xorder-mod-desw-2009-05-05-6cpc-disability-pension-post-2006", "No. 16(6)/2008(2)/D (Pension/Policy)", "2009-05-05",
  "Implementation of Govt. decision on the recommendations of the Sixth Central Pay Commission: revision of provisions regulating pensionary awards relating to disability pension, war injury pension, special family pension, liberalised family pension, dependent pension, special pension and invalid pension for the Armed Forces Officers and Personnel Below Officer Rank", ""),
 ("desw_139_20090504.pdf", "8be91c5b8c08049aca8732effb4e5cb51c15464ea0cf224962565397a052574b", WDESW + "2009.05.04-Pen-Policy.pdf", "2026-12-16T14:35:57Z",
  "xorder-mod-desw-2009-05-04-6cpc-casualty-awards-pre-2006", "No. 16(6)/2008(1)/D (Pension/Policy)", "2009-05-04",
  "Implementation of Govt. decision on the recommendations of the Sixth Central Pay Commission: rationalization of casualty pensionary awards for the Armed Forces Officers and Personnel Below Officer Rank (PBOR) retired, discharged, died or invalided out from service prior to 01.01.2006", ""),
 ("desw_171_20050901.pdf", "0f8ebf32adffbc376498de342be0f9db2e19f671e58fb2767da7d3c", None, None,
  "xorder-mod-desw-2005-09-01-decision-stages-disability-pension", None, "2005-09-01",
  "Restructuring of the stages of decision making for grant of disability pension/special family pension to Armed Forces Personnel/NOKs",
  "The letter number is partly illegible on the copy (No. 1(2)/200?/D(Pen-C)); left blank. Poor photocopy: pages 1, 2 and 7 are below the recognition threshold."),
 ("desw_200_20010207.pdf", "1bf9c75b7eca5b8acfd121e2f29ee0b50a6b", None, None,
  "xorder-mod-desw-2001-02-07-5cpc-medical-board-findings-modalities", "No. 1(2)/97/ D(Pen - C)", "2001-02-07",
  "Modalities for implementation of the recommendations of the Fifth Central Pay Commission contained in paras 164.10 and 164.22 of the report regarding the findings of the Medical Boards",
  "Text recognition reads the year as 2004; the page prints 7th February, 2001."),
 ("desw_201_20010131.pdf", "a4d8db3099f1dd4c92a3e7753e38da91c9", None, None,
  "xorder-mod-desw-2001-01-31-5cpc-casualty-pensionary-awards", "No. 1(2)/97/ D(Pen - C)", "2001-01-31",
  "Implementation of the Government decisions on the recommendations of the Fifth Central Pay Commission regarding disability pension, war injury pension, special family pension, liberalised family pension and dependent pension for the Armed Forces Officers and Personnel Below Officer Rank retiring, invaliding or dying in harness on or after 1.1.1996",
  "Text recognition reads the year as 2004; the page prints 31st January, 2001. Nine of 23 pages are below the recognition threshold."),
 ("desw_224_19981027.pdf", "0f7be8ef7a6e87ab30731276dc3065a1d536e4837e3151eb1d5dba8f19422bf4", DESW + "1998.10.27-Pen-Policy.pdf", "2026-12-16T14:36:15Z",
  "xorder-mod-1998-10-27-definition-of-duty-leave-travel", "No.1(1)/81/D(Pen-C)-Vol.II", "1998-10-27",
  "Entitlement Rules to Casualty Pensionary Awards in respect of Armed Forces personnel: definition of duty when proceeding from duty station to leave station or returning to duty from leave station provided entitled to travel on public expense",
  "Issued by the Ministry of Defence before the Department of Ex-Servicemen Welfare was formed; held on that department's site."),
 ("desw_299_19840706.pdf", "fc3d978998be2d30dc22ddf9ddab65d2812226dab7d7b02191ae1f90047faeac", DESW + "1984.07.06-Pen-Policy.pdf", "2026-12-16T14:36:19Z",
  "xorder-mod-1984-07-06-improvable-disability-period-of-award", "No.1(1)/83/Pen-C", "1984-07-06",
  "Period of grant of disability pension when the invaliding disability is capable of improvement",
  "Faint typescript: the only page is below the recognition threshold, so no text is served until a human transcription or better recognition is reviewed. Issued by the Ministry of Defence; held on the department's site."),
 ("deswc_03_20250430.pdf", "a3c0c05299f0", None, None,
  "xorder-mod-desw-2025-04-30-constant-attendant-allowance", "F.No.5(1)/2025/D(P/P)", "2025-04-30",
  "Constant Attendant Allowance (CAA) Enhancement for Soldiers", ""),
 ("deswc_06_20231227.pdf", "a3f18646befb", None, None,
  "xorder-mod-desw-2023-12-27-rounding-broad-banding-disability", "No. 17(2)/2017/D(Pen/Policy)", "2023-12-27",
  "Rounding off and broad banding of disability for the purpose of computing disability element", ""),
 ("deswc_26_20210902.pdf", "07212085042b", None, None,
  "xorder-mod-desw-2021-09-02-5cpc-casualty-awards-para-4-1", "No. 2(3)/2012/D(Pen/Pol)/Vol-II", "2021-09-02",
  "Implementation of the Government decision on the recommendations of the fifth CPC regarding casualty pensionary awards for the Armed Forces Officers and JCOs & Other Ranks",
  "The day is handwritten (02); text recognition reads it as 01."),
 ("deswc_27_20210617.pdf", "a15f217adc00", None, None,
  "xorder-mod-desw-2021-06-17-corrigendum-delegation-service-hq", "No. 1(5)/2020/D(Pen/Pol)", "2021-06-17",
  "Corrigendum: Delegation of Administrative powers to Service Headquarters", "The day is handwritten (17)."),
 ("deswc_31_20210201.pdf", "6954660c7403", None, None,
  "xorder-mod-desw-2021-01-28-second-appeal-processing-er-2008", "MoD ID No.1(11)/2020-D(Pen/Legal)", "2021-01-28",
  "Expeditious processing of Second Appeal cases: Entitlement Rules for Casualty Pensionary Awards to the Armed Forces Personnel, 2008",
  "The number and date are printed at the foot of the page (an inter-departmental note); the department's list dates it 01-02-2021."),
 ("deswc_37_20201005.pdf", "328fc1ebeaaf", None, None,
  "xorder-mod-desw-2020-10-05-family-pension-rates-pra-part-i", "F.No.14(02)/2019/D(Pen/Pol)", "2020-10-05",
  "Revision of Regulation relating to rate of Family Pension (Normal rate and Enhanced rate) of Pension Regulations for the Army, Part-I (2008) in line with the amendment of Sub Rule (3) of Rule 54 of CCS (Pension) Rules, 1972", ""),
 ("pra_part2_2008_desw.pdf", "e0fc015d271c6b80d6fb8aa66a8a93b974086fda084cbe36b4c61120852f4f05", DESW + "PRA-Pt-II(2008).pdf", "2026-12-16T14:36:23Z",
  "regulations-pension-army-part-ii-2008", None, None,
  "Pension Regulations for the Army, Part II (2008)",
  "Defence Services Regulations. Orders issued up to 30.06.2008 are incorporated (title page). The preface states that these regulations supersede the 1961 edition of Parts I and II; Part I (2008) is held separately. No issue date is printed."),
]


def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()
def dump(o) -> bytes: return (json.dumps(o, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
def paths(): return HERE / "HF_UPLOAD_MANIFEST.tsv", HERE / "HF_WRITE_RECORD.json"


def rows(data: list[dict]) -> bytes:
    b = io.StringIO(); w = csv.DictWriter(b, list(data[0]), lineterminator="\n"); w.writeheader(); w.writerows(data); return b.getvalue().encode("utf-8")


def fetch_log(src: Path) -> dict[str, tuple[str, str, int]]:
    """file name -> (fetched_at, address, bytes) for each 200 response; the full sha256 is taken from the file itself."""
    out = {}
    for r in csv.reader((src / "fetch_log.tsv").read_text(encoding="utf-8").splitlines(), delimiter="\t"):
        if len(r) >= 6 and r[3] == "200" and r[1].endswith(".pdf"): out[r[1]] = (r[0], r[2], int(r[5]))
    return out


def build(src: Path) -> dict[str, bytes]:
    import fitz
    out, man, raw, log, review = {}, [], [], fetch_log(src), []
    for f, hpre, url, at, doc, number, issued, title, note in L:
        b = (src / "raw" / f).read_bytes(); h = sha(b)
        if not h.startswith(hpre): sys.exit(f"{f}: sha256 differs from the register")
        at2, url2, n = log[f]
        if n != len(b) or (url and url != url2) or (at and at != at2): sys.exit(f"{f}: differs from the fetch log")
        url, at = url2, at2
        with fitz.open(stream=b, filetype="pdf") as d: npages = len(d)
        info = json.loads((src / "ocr" / (Path(f).stem + ".json")).read_text())
        full = (src / "ocr" / (Path(f).stem + ".txt")).read_text(encoding="utf-8")
        parts = dict((int(k), t) for k, t in re.findall(r"\[\[page (\d+)\]\]\n(.*?)(?=\[\[page \d+\]\]\n|\Z)", full, re.S))
        if sorted(parts) != list(range(1, npages + 1)) or sorted(map(int, info)) != list(range(1, npages + 1)): sys.exit(f"{doc}: the text does not cover every page once")
        ocrp = [i for i in range(1, npages + 1) if info[str(i)]["method"] == "ocr"]
        low = [i for i in ocrp if (info[str(i)]["conf"] or 0) < MIN_CONF]
        kept = {i: t for i, t in parts.items() if i not in low}
        okc = [info[str(i)]["conf"] for i in ocrp if i not in low]
        method = "ocr" if ocrp and len(ocrp) == npages else "mixed" if ocrp else "pdf_text"
        if ocrp: out[f"data/text_ocr/r11/{doc}.txt"] = "".join(f"[[page {i}]]\n{parts[i].rstrip()}\n" for i in ocrp).encode("utf-8")
        out[f"data/text/{doc}.txt"] = "".join(f"[[page {i}]]\n{t.rstrip()}\n" for i, t in sorted(kept.items())).encode("utf-8")
        typ = "regulations" if doc.startswith("regulations-") else "executive_order"
        year = (issued or "2008")[:4]; rawp = f"data/raw/official_copies/{year}/{h}.pdf"; out[rawp] = b
        empty = [i for i, t in kept.items() if not t.strip()]
        curation = " ".join(x for x in (note, "Recognised pages below the threshold, kept out of the served text until reviewed: " + ", ".join(map(str, low)) + "." if low else "") if x)
        out[f"data/meta/{doc}.json"] = dump(dict(schema_version="0.2.0", doc_id=doc, doc_type=typ, title=title, number=number, issuing_authority="Ministry of Defence" if doc.startswith(("xorder-mod-19", "regulations-")) else MOD,
            issue_date=issued, effective_date=None, status="unknown", status_note=UNCHECKED + " Not marked as governing for any case.", source="official_copies", source_url=url, source_aliases=[], retrieved_at=at, sha256=h,
            raw_path=rawp, mime_type="application/pdf", page_count=npages, access_marking=None, text_method=method, ocr_confidence=round(sum(okc) / len(okc), 1) if okc else None, ocr_low_confidence_pages=low, relations=[],
            field_provenance=dict(title="human", number="human", issue_date="human", issuing_authority="human", status="human", status_note="human", curation_note="human"),
            language="en", parent_doc_id=None, original_filename=url.rsplit("/", 1)[1], text_path=f"data/text/{doc}.txt", text_quality="ok", needs_ocr=False, pages_without_text=sorted(set(low) | set(empty)),
            **(dict(curation_note=curation) if curation else {})))
        man.append(dict(doc_id=doc, type=typ, status="unknown", source_url=url, sha256=h, retrieved_at=at))
        raw.append(dict(sha256=h, raw_path=rawp, bytes=len(b), content_type="application/pdf", retrieved_at=at, source_url=url, doc_id=doc, parent_doc_id="", category=typ, title=title, original_filename=url.rsplit("/", 1)[1]))
        review += [dict(doc_id=doc, page=i, conf=info[str(i)]["conf"]) for i in low]
    if len({m["doc_id"] for m in man}) != len(L) or len({m["sha256"] for m in man}) != len(L): sys.exit("duplicate doc_id or file")
    out[f"data/manifest_additions/{TAG}_manifest.csv"] = rows(man); out[f"data/manifest_additions/{TAG}_raw_manifest.csv"] = rows(raw)
    out[f"data/manifest_additions/{TAG}_ocr_review.csv"] = rows(review)
    out[f"data/manifest_additions/{TAG}_README.md"] = (f"# {TAG}: Army pension and disability files approved by the owner on 2026-12-17 (branch {BRANCH})\n\n"
        "New paths only; `main` is unchanged. Originals are byte copies of the files downloaded from the Department of Ex-Servicemen Welfare site, at the addresses and times in the metadata.\n\n"
        + "".join(f"- `{m['doc_id']}`\n" for m in man) + "\nStatus is `unknown` throughout: later amendment, supersession or withdrawal has not been checked and no letter is marked as governing. "
        "No relation between letters is proposed here. Number and date are as printed on the copy. "
        f"Recognised pages below confidence {MIN_CONF:g} are listed in `{TAG}_ocr_review.csv` and kept out of `data/text/`; `data/text_ocr/r11/` holds unreviewed recognition of every recognised page; do not use it as evidence.\n\n"
        "Manifest and verification record: GitHub, `legal_knowledge/audit_work/R11-PENSION-24/`.\n").encode("utf-8")
    import jsonschema
    from referencing import Registry, Resource
    S = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (HERE.parents[2] / "schema").glob("*.schema.json")}
    reg = Registry().with_resources([(k, Resource.from_contents(v)) for n, v in S.items() for k in {n, v.get("$id", n)}]); val = jsonschema.Draft202012Validator(S["document.schema.json"], registry=reg)
    bad = [(p, e.message[:160]) for p, b in out.items() if p.startswith("data/meta/") for e in val.iter_errors(json.loads(b))]
    if bad: sys.exit(f"schema: {bad[:4]}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "upload", "verify"]); ap.add_argument("--source", type=Path)
    ap.add_argument("--work", type=Path, required=True); ap.add_argument("--parent"); ap.add_argument("--download-root", type=Path); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    MAN, REC = paths()
    if a.cmd == "plan":
        out = build(a.source); tsv = "".join(f"{sha(b)}\t{len(b)}\t{p}\n" for p, b in sorted(out.items())).encode("utf-8")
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
        c = api.create_commit(REPO_ID, [CommitOperationAdd(p, str(a.work / p)) for p in m], repo_type="dataset", revision=BRANCH, parent_commit=a.parent, commit_message=f"{TAG}: add Army pension and disability files ({len(m)} new files)")
        REC.write_bytes(dump(dict(record_kind="hf_write_record", repo=REPO_ID, repo_type="dataset", branch=BRANCH, batch_id=TAG, parent_revision=a.parent, commit=c.oid, files=len(m),
            manifest_sha256=sha(MAN.read_bytes()), at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))); print("HF commit", c.oid); return
    rec = json.loads(REC.read_text(encoding="utf-8")); rev, par = rec["commit"], rec["parent_revision"]
    if a.download_root.exists() and any(a.download_root.iterdir()): sys.exit("the download folder must be fresh")
    got = Path(snapshot_download(REPO_ID, repo_type="dataset", revision=rev, local_dir=a.download_root, allow_patterns=list(m), max_workers=4))
    bad = [p for p, (h, n) in m.items() if not (got / p).is_file() or sha((got / p).read_bytes()) != h]
    before, after, attr = tree(par), tree(rev), ".gitattributes"; changed = {p for p, b in before.items() if after.get(p) != b}; attr_ok = True
    if attr in changed:      # huggingface_hub appends one storage rule per binary it stored in LFS: only that exact append is accepted
        old, new = (Path(hf_hub_download(REPO_ID, attr, repo_type="dataset", revision=v, local_dir=a.download_root / f"_attr_{v[:8]}")).read_bytes() for v in (par, rev))
        attr_ok = new.startswith(old) and sorted(x for x in new[len(old):].decode().split("\n") if x) == sorted(f"{p} filter=lfs diff=lfs merge=lfs -text" for p in m if p.endswith(".pdf") and after[p][1])   # small files are stored without LFS and get no rule
    v = dict(at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), revision=rev, method="fresh download at the pinned commit compared with the manifest held in git; full tree compared with the parent", files=len(m), mismatched_or_missing=len(bad),
        originals={p: h for p, (h, _) in m.items() if p.startswith("data/raw/")}, parent_paths=len(before), parent_paths_changed_or_missing=len(changed - {attr}), attributes_file_change="none" if attr not in changed else "appended storage rules for the originals only" if attr_ok else "UNEXPECTED",
        added_equals_manifest=set(after) - set(before) == set(m), main_unchanged=head("main") == MAIN, private=True)
    v["all_ok"] = not bad and not changed - {attr} and attr_ok and v["added_equals_manifest"] and v["main_unchanged"]
    rec["verification"] = v; REC.write_bytes(dump(rec)); print(json.dumps(v, indent=1)); sys.exit(not v["all_ok"])


if __name__ == "__main__":
    main()
