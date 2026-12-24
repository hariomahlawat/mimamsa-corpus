"""Verification packages for the 121 pension pages (owner, 24 Dec 2026): build | check | upload | verify.

Ten packages. Each has two ZIPs: A (page images, identifiers, reading form) and B (transcriptions, opened after A is read).
One item in each package is a declared control: its B text carries three planted errors. No page is repeated, so nothing in
the packages shows which item it is (version 1 repeated pages, which gave the controls away). The key, with the true text,
stays local; its SHA-256 is published. The page is still reviewed: the scorer compares the reader's own reading with the
true text. A control text can never be approved as a correction: its hash is not in the register. HF writes are additive, pinned to the live head, and verified by re-download.

Environment: PKG_REGISTER (text_corrections.json), PKG_PDFS (';'-separated folders of originals), PKG_STAGE (work folder).
"""
import csv, glob, hashlib, io, json, os, random, re, sys, tempfile, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE = Path(os.environ["PKG_STAGE"]); REPO = "hariomahlawat/mimamsa-corpus"
PREFIX = "verification/astra/batch_005_v2_pension_121_pages/"
E08, E23 = "rules-entitlement-casualty-pensionary-awards-2008", "rules-entitlement-casualty-pension-disability-2023"
T0 = (2026, 12, 24, 0, 0, 0)
sha = lambda b: hashlib.sha256(b).hexdigest()

def csv_bytes(rows):
    s = io.StringIO(); w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows); return s.getvalue().encode()

def zip_bytes(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in sorted(files.items()):
            i = zipfile.ZipInfo(n, T0); i.compress_type = zipfile.ZIP_STORED if n.endswith((".png", ".pdf")) else zipfile.ZIP_DEFLATED; i.external_attr = 0o644 << 16; z.writestr(i, d)
    return b.getvalue()

def plant(text, rnd):
    """Three planted changes: a number, a modal or negation, a cross-reference or second number. Returns text and the list."""
    out, log = text, []
    def sub(rx, f, kind):
        nonlocal out
        used = [l["at"] for l in log]; m = [m for m in re.finditer(rx, out) if all(abs(m.start() - u) > 60 for u in used)]
        if not m: return
        m = rnd.choice(m); new = f(m.group(0))
        if new == m.group(0): return
        out = out[:m.start()] + new + out[m.end():]; log.append({"kind": kind, "at": m.start(), "was": m.group(0), "now": new})
    def num(s):
        i = rnd.randrange(len(s)); return s[:i] + str((int(s[i]) + rnd.randint(1, 8)) % 9 + (1 if i == 0 else 0)) + s[i+1:]
    sub(r"(?<![\d./])\d{2,4}(?![\d./])", num, "number")
    sub(r"\b(?:shall not|will not|is not|not be|shall|may|and)\b", lambda s: {"shall not": "shall", "will not": "will", "is not": "is", "not be": "be", "shall": "may", "may": "shall", "and": "or"}[s], "modal_or_negation")
    sub(r"(?<=[Pp]ara )\d+|(?<=[Rr]ule )\d+|(?<![\d./])\d{2,4}(?![\d./])", num, "reference_or_number")
    return out, log

README = open(HERE / "ASTRA_README.md", encoding="utf-8").read() if (HERE / "ASTRA_README.md").exists() else ""

def build():
    import fitz
    R = json.load(open(os.environ["PKG_REGISTER"], encoding="utf-8"))["entries"]
    P = [x for x in R if x["doc_id"] == E08 or (x["doc_id"] == E23 and x["page"] <= 19) or x["doc_id"].startswith("xorder")]
    P.sort(key=lambda x: (0 if x["doc_id"] == E08 else 1 if x["doc_id"] == E23 else 2, x["doc_id"], x["page"])); assert len(P) == 121
    need, src = {x["source_copy_sha256"] for x in P}, {}
    for d in os.environ["PKG_PDFS"].split(";"):
        for r, _, fs in os.walk(d):
            for f in fs:
                p = os.path.join(r, f)
                if f in need or f.endswith(".pdf"):
                    h = sha(open(p, "rb").read())
                    if h in need: src.setdefault(h, p)
    assert set(src) == need
    a, b, c = P[:23], P[23:42], P[42:]
    G = [a[:12], a[12:], b[:10], b[10:]]; n = len(c)
    G += [c[i * n // 6:(i + 1) * n // 6] for i in range(6)]; assert sum(map(len, G)) == 121
    rnd = random.Random(int(sha(json.dumps([x["corrected_page_text_sha256"] for x in P]).encode()) + os.environ["PKG_SEED"].encode().hex(), 16)); key, items = [], []
    for k, g in enumerate(G):
        L = [(x, x["corrected_text"], False) for x in g]
        cand = [i for i, x in enumerate(g) if len(x["corrected_text"]) > 900]; rnd.shuffle(cand)
        for i in cand:
            t, log = plant(g[i]["corrected_text"], rnd)
            if len(log) == 3: break
        assert len(log) == 3; L[i] = (g[i], t, True)
        for i, (x, t, ctl) in enumerate(L, 1):
            it = f"P{k+1:02d}-{i:02d}"; items.append((k, it, x, t))
            if ctl: key.append({"item_id": it, "doc_id": x["doc_id"], "page": x["page"], "true_text_sha256": x["corrected_page_text_sha256"], "control_text_sha256": sha(t.encode()), "planted": log, "true_text": x["corrected_text"]})
    def render(j):  # cached in the work folder; the PNG bytes are the same on a rebuild
        cd = STAGE / "png"; cd.mkdir(exist_ok=True); fn = {n: cd / f"{j[0][:16]}_{j[1]}_{n}.png" for n in ("full", "top", "bottom")}
        if all(f.exists() for f in fn.values()): return {n: f.read_bytes() for n, f in fn.items()}
        d = fitz.open(src[j[0]], filetype="pdf"); g = d[j[1] - 1]; r = g.rect; m = fitz.Matrix(200 / 72, 200 / 72); o = {}
        for n, clip in (("full", r), ("top", fitz.Rect(r.x0, r.y0, r.x1, r.y0 + r.height * .55)), ("bottom", fitz.Rect(r.x0, r.y0 + r.height * .45, r.x1, r.y1))): o[n] = g.get_pixmap(matrix=m, clip=clip, colorspace=fitz.csGRAY).tobytes("png"); fn[n].write_bytes(o[n])
        return o
    img = {j: render(j) for j in sorted({(x["source_copy_sha256"], x["page"]) for _, _, x, _ in items})}
    out, allrows = {}, []
    ks = json.dumps(key, ensure_ascii=False, indent=1).encode(); (STAGE / "LOCAL_KEY_DO_NOT_UPLOAD.json").write_bytes(ks); assert len(items) == 121 == len({(x["doc_id"], x["page"]) for _, _, x, _ in items})
    for k in range(10):
        A, B, ra, rb, form = {}, {}, [], [], []
        for kk, it, x, t in items:
            if kk != k: continue
            o = img[(x["source_copy_sha256"], x["page"])]
            for n, d in o.items(): A[f"images/{it}_{n}.png"] = d
            B[f"transcriptions/{it}.txt"] = t.encode()
            base = {"item_id": it, "document_id": x["doc_id"], "pdf_page": x["page"], "source_copy_sha256": x["source_copy_sha256"]}
            ra.append({**base, "image_sha256_full": sha(o["full"]), "image_sha256_top": sha(o["top"]), "image_sha256_bottom": sha(o["bottom"])})
            rb.append({**base, "transcription_sha256": sha(t.encode())}); allrows.append({"package": f"P{k+1:02d}", **ra[-1], "transcription_sha256": rb[-1]["transcription_sha256"]})
        A["PAGES.csv"], B["TRANSCRIPTIONS.csv"] = csv_bytes(ra), csv_bytes(rb)
        A["README.md"] = B["README.md"] = README.encode(); A["finding.schema.json"] = (HERE / "finding.schema.json").read_bytes()
        out[f"P{k+1:02d}_A_IMAGES.zip"], out[f"P{k+1:02d}_B_TRANSCRIPTIONS.zip"] = zip_bytes(A), zip_bytes(B)
    out["ORIGINAL_PDFS.zip"] = zip_bytes({f"{h}.pdf": open(p, "rb").read() for h, p in src.items()})
    out["PAGE_INDEX.csv"], out["README.md"], out["CONTROL_KEY_SHA256.txt"] = csv_bytes(allrows), README.encode(), (sha(ks) + "\n").encode()
    out["finding.schema.json"] = (HERE / "finding.schema.json").read_bytes()
    out["SHA256SUMS"] = "".join(f"{sha(d)}  {n}\n" for n, d in sorted(out.items())).encode()
    out[NOTE] = WITHDRAWN
    return out, key

OLD = "verification/astra/batch_005_pension_121_pages/"
NOTE = "WITHDRAWN.md"  # goes into the version 1 folder, which stays unchanged otherwise
WITHDRAWN = ("# Version 1 is withdrawn\n\nDo not use this folder. Each package repeated one page from another package as its control, so the controls could be "
             "picked out from the index without reading. Use `" + PREFIX + "`.\n").encode()
local = lambda h: STAGE / "hf" / Path(h).name

def again(f, tries=12):
    """The line to the server can drop: try again, with growing pauses. The checks themselves are unchanged."""
    for i in range(tries):
        try: return f()
        except Exception as e:
            if i == tries - 1: raise
            print("retry", i + 1, type(e).__name__, flush=True); time.sleep(min(20, 2 + 2 * i))

def rows(out): return [{"hf_path": (OLD if n == NOTE else PREFIX) + n, "bytes": len(d), "sha256": sha(d)} for n, d in sorted(out.items())]

def main(cmd):
    M, C = HERE / "HF_STAGED_MANIFEST.csv", HERE / "HF_COMMITS.csv"
    if cmd in ("build", "check"):
        out, key = build(); r = rows(out)
        if cmd == "check": print("rebuild identical:", M.read_bytes().replace(b"\r\n", b"\n") == csv_bytes(r)); return
        for n, d in out.items(): (STAGE / "hf").mkdir(exist_ok=True); (STAGE / "hf" / n).write_bytes(d)
        M.write_bytes(csv_bytes(r)); (HERE / "PAGE_INDEX.csv").write_bytes(out["PAGE_INDEX.csv"])
        for x in r: print(x["bytes"] // 1024, "KB", x["hf_path"].split("/", 2)[2])
        print("controls", len(key), [len(k["planted"]) for k in key])
        return
    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
    a, r = HfApi(), list(csv.DictReader(open(M, encoding="utf-8")))
    if cmd == "upload":
        assert not C.exists(), "already uploaded"; assert a.dataset_info(REPO).private, "dataset is not private"
        head = a.dataset_info(REPO).sha; old = set(a.list_repo_files(REPO, repo_type="dataset", revision=head)); assert not [x for x in r if x["hf_path"] in old]
        ops = []
        for x in r:
            p = local(x["hf_path"]); assert sha(p.read_bytes()) == x["sha256"]; ops.append(CommitOperationAdd(x["hf_path"], str(p)))
        c = a.create_commit(REPO, operations=ops, repo_type="dataset", parent_commit=head, commit_message="R1.1: verification packages for the 121 pension pages (Astra), version 2: no repeated pages",
            commit_description="Additive only. Candidate AI transcriptions with page images for independent AI review; ten declared control items carry planted errors. No corpus text changes.")
        C.write_bytes(csv_bytes([{"hf_commit": c.oid, "parent_commit": head, "files_added": len(ops), "bytes_added": sum(int(x["bytes"]) for x in r)}])); print(c.oid)
    if cmd == "verify":
        c = next(csv.DictReader(open(C, encoding="utf-8"))); tmp = STAGE / ("verify_" + c["hf_commit"][:12]); tmp.mkdir(exist_ok=True)
        def one(x):
            d = Path(again(lambda: hf_hub_download(REPO, x["hf_path"], repo_type="dataset", revision=c["hf_commit"], local_dir=tmp))).read_bytes()
            return {"hf_path": x["hf_path"], "expected_sha256": x["sha256"], "downloaded_sha256": sha(d), "result": "MATCH" if sha(d) == x["sha256"] else "MISMATCH"}
        with ThreadPoolExecutor(2) as ex: res = list(ex.map(one, r))
        L = lambda s: set(again(lambda: a.list_repo_files(REPO, repo_type="dataset", revision=s))); now, was = L(c["hf_commit"]), L(c["parent_commit"])
        ok = now - was == {x["hf_path"] for x in r} and not was - now
        res.append({"hf_path": "<tree difference from parent>", "expected_sha256": "", "downloaded_sha256": "", "result": "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED" if ok else "UNEXPECTED"})
        (HERE / "HF_VERIFICATION.csv").write_bytes(csv_bytes(res)); print({k: sum(x["result"] == k for x in res) for k in {x["result"] for x in res}})

main(sys.argv[1])
