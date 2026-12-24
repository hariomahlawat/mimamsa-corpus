"""Batch 008: whole-page verification of the 185 Gazette pages of the Army Rules (1954 print, 19 amending notifications),
and the 99 minor differences between the typed copy and the Gazette. stage | upload | verify. (Owner directive, 24-25 Dec 2026, C8.)

Same design as Batch 005 version 2 (functions taken from astra_pension_packages.py): A = images and identifiers, B = transcriptions,
one declared control a package with three planted errors, key kept locally. Loose files only, because the reader cannot open ZIPs.
Upload and check are those of astra_extracted_upload.py. Environment: PKG_REGISTER, PKG_PDFS, PKG_STAGE, PKG_SEED, PKG_DIFFS.
"""
import json, os, random, re, sys
from pathlib import Path
H = Path(__file__).resolve().parent; STAGE = Path(os.environ["PKG_STAGE"])
U = {"__file__": str(H / "x.py"), "__name__": "u"}; exec((H / "astra_extracted_upload.py").read_text(encoding="utf-8").rsplit("\n{", 1)[0], U)
P = {"__file__": str(H / "x.py"), "__name__": "p"}; exec((H / "astra_pension_packages.py").read_text(encoding="utf-8").rsplit("\nmain(", 1)[0], P)
U.update(PREFIX="verification/astra/batch_008_army_rules_gazette_185/", OUT=H / "army_rules_gazette_185", X=STAGE / "batch", MESSAGE="R1.1: Batch 008, 185 Gazette pages of the Army Rules for Astra")
sha, csv_bytes, plant, FIRST = P["sha"], P["csv_bytes"], P["plant"], "notification-army-rules-1954-s-r-o-484-1954"

def stage():
    import fitz
    R = [x for x in json.load(open(os.environ["PKG_REGISTER"], encoding="utf-8"))["entries"] if x["doc_id"].startswith("notification-army")]
    yr = lambda d: int(d.rsplit("-", 1)[1]); R.sort(key=lambda x: (x["doc_id"] != FIRST, yr(x["doc_id"]), x["doc_id"], x["page"])); assert len(R) == 185
    need, src = {x["source_copy_sha256"] for x in R}, {}
    for d in os.environ["PKG_PDFS"].split(";"):
        for r, _, fs in os.walk(d):
            for f in fs:
                if f.split(".")[0] in need or f.endswith(".pdf"):
                    p = os.path.join(r, f); h = sha(open(p, "rb").read()); h in need and src.setdefault(h, p)
    assert set(src) == need, len(need - set(src))
    a, b = R[:53], R[53:]; assert all(x["doc_id"] == FIRST for x in a)
    cut = lambda g, n: [g[i * len(g) // n:(i + 1) * len(g) // n] for i in range(n)]; G = cut(a, 4) + cut(b, 11)
    rnd = random.Random(int(sha(json.dumps([x["corrected_page_text_sha256"] for x in R]).encode()) + os.environ["PKG_SEED"].encode().hex(), 16)); key, F, idx = [], {}, []
    readme = (H / "army_rules_gazette_185" / "README_FOR_ASTRA.md").read_bytes(); docs = {}
    for k, g in enumerate(G, 1):
        c = [i for i, x in enumerate(g) if len(x["corrected_text"]) > 900]; rnd.shuffle(c)
        for i in c:
            t, log = plant(g[i]["corrected_text"], rnd)
            if len(log) == 3: break
        assert len(log) == 3; pa, pb = f"P{k:02d}_A_IMAGES/", f"P{k:02d}_B_TRANSCRIPTIONS/"; ra, rb = [], []
        for n, x in enumerate(g, 1):
            it = f"P{k:02d}-{n:02d}"; txt = t if n - 1 == i else x["corrected_text"]
            if n - 1 == i: key.append({"item_id": it, "doc_id": x["doc_id"], "page": x["page"], "true_text_sha256": x["corrected_page_text_sha256"], "control_text_sha256": sha(txt.encode()), "planted": log, "true_text": x["corrected_text"]})
            d = docs.setdefault(x["source_copy_sha256"], None) or fitz.open(src[x["source_copy_sha256"]], filetype="pdf"); docs[x["source_copy_sha256"]] = d
            q = d[x["page"] - 1]; r = q.rect; m = fitz.Matrix(200 / 72, 200 / 72); o = {}
            for w, z in (("full", r), ("top", fitz.Rect(r.x0, r.y0, r.x1, r.y0 + r.height * .55)), ("bottom", fitz.Rect(r.x0, r.y0 + r.height * .45, r.x1, r.y1))): o[w] = q.get_pixmap(matrix=m, clip=z, colorspace=fitz.csGRAY).tobytes("png"); F[pa + f"images/{it}_{w}.png"] = o[w]
            F[pb + f"transcriptions/{it}.txt"] = txt.encode(); base = {"item_id": it, "document_id": x["doc_id"], "pdf_page": x["page"], "source_copy_sha256": x["source_copy_sha256"]}
            ra.append({**base, **{f"image_sha256_{w}": sha(o[w]) for w in o}}); rb.append({**base, "transcription_sha256": sha(txt.encode())}); idx.append({"package": f"P{k:02d}", **ra[-1], "transcription_sha256": rb[-1]["transcription_sha256"]})
        F[pa + "PAGES.csv"], F[pb + "TRANSCRIPTIONS.csv"], F[pa + "finding.schema.json"] = csv_bytes(ra), csv_bytes(rb), (H / "finding.schema.json").read_bytes()
    where = lambda r: [y["item_id"] for y in idx if y["document_id"] == FIRST and re.search(r"(?m)^\W{0,3}" + r + r"\s?[.\]]", next(x["corrected_text"] for x in R if x["doc_id"] == FIRST and x["page"] == y["pdf_page"]))]
    L = [json.loads(l) for l in open(os.environ["PKG_DIFFS"], encoding="utf-8")]; L = [r for r in L if r["severity"] != "changes_meaning_or_reference"]
    F["C_MINOR_DIFFERENCES.csv"] = csv_bytes([{"n": i, "rule": r["provision"], "typed_copy_page": r["page"], "typed_words": r["original_span"], "gazette_words_as_read": r["proposed_text"], "typed_context": r["original_context"], "gazette_items_to_look_at": " ".join(where(re.sub(r"\D.*", "", r["provision"].replace("r.", "").strip()) or "0")[:4])} for i, r in enumerate(L, 1)])
    F["README.md"], F["PAGE_INDEX.csv"] = readme, csv_bytes(idx); ks = json.dumps(key, ensure_ascii=False, indent=1).encode(); (STAGE / "LOCAL_KEY_DO_NOT_UPLOAD.json").write_bytes(ks); F["CONTROL_KEY_SHA256.txt"] = (sha(ks) + "\n").encode()
    F["SHA256SUMS"] = "".join(f"{sha(d)}  {n}\n" for n, d in sorted(F.items())).encode(); rows = []
    assert not [n for n in F if "KEY_DO" in n]
    for n, d in sorted(F.items()): p = U["X"] / n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(d); rows.append({"hf_path": U["PREFIX"] + n, "bytes": len(d), "sha256": sha(d)})
    U["write"](U["OUT"] / "HF_STAGED_MANIFEST.csv", rows); (U["OUT"] / "PAGE_INDEX.csv").write_bytes(F["PAGE_INDEX.csv"]); print(len(rows), "files", sum(r["bytes"] for r in rows) >> 20, "MB", len(idx), "pages", len(key), "controls", len(L), "minor differences, without an item:", sum(not where(re.sub(r"\D.*", "", r["provision"].replace("r.", "").strip()) or "0") for r in L))

{"stage": stage, "upload": U["upload"], "verify": U["verify"]}[sys.argv[1]]()
