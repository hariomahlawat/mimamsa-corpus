"""Read-only checks of local corrected MKR-2 builds and immutable review inputs."""
import collections, hashlib, json, pathlib, re, subprocess, sys, zlib

ROOT = pathlib.Path("C:/Mimamsa-Build/v3mkr2")
BUILD = "build/B-20261208-mkr2c-78d21136"
PIN = "4e3cfc03cf8fd9b237792bbcac1e906caafd63e8"
AUDIT = "legal_knowledge/audit_work/V3-STREAM-A/"
build = ROOT / "corrected-r3" / BUILD
bundle = build / "S8/bundle"
site = next((build / "S5/site/generations").iterdir())

def blob(path, ref=PIN):
    return subprocess.check_output(["git","show",f"{ref}:{path}"])

def jsonl(data):
    return [json.loads(x) for x in data.splitlines() if x.strip()]

def sha(path):
    with path.open("rb") as reader:
        return hashlib.file_digest(reader, "sha256").hexdigest()

def check_bundle(build):
    root = build/"S8/bundle"
    sums = root/"SHA256SUMS"
    expected = {}
    for x in sums.read_text(encoding="utf-8").splitlines():
        digest, name = x.split("  ",1)
        assert name not in expected
        expected[name] = digest
    names = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    names -= {"SHA256SUMS","SHA256SUMS.sig"}
    bad = [name for name in expected.keys() & names if sha(root/name) != expected[name]]
    print(build.parent.parent.name, "manifest", sha(build/"S9/STAGE.json"), "checksums", sha(sums),
          "listed",len(expected),"physical",len(names),"wrong hash",len(bad),"missing",len(expected.keys()-names),"extra",len(names-expected.keys()),flush=True)
    assert not bad and names == expected.keys()
    return expected

def hashes():
    builds = [ROOT / mode / BUILD for mode in ("corrected-r3","corrected-rebuild")]
    manifests = [[sha(b/f"S{i}/STAGE.json") for i in range(10)] for b in builds]
    print("same stage manifests",sum(a==b for a,b in zip(*manifests)),"same signature",sha(builds[0]/"S8/bundle/SHA256SUMS.sig")==sha(builds[1]/"S8/bundle/SHA256SUMS.sig"),flush=True)
    assert check_bundle(builds[0]) == check_bundle(builds[1])

def read_data():
    v = json.loads((site/"c16/verdicts.json").read_bytes())
    copies = {(x["doc_id"],x["sha256"]):x for x in v["copies"]}
    identities = {(x["doc_id"],x["source_copy"]["sha256"]):x for x in jsonl((bundle/"corpus-v2/identities.jsonl").read_bytes())}
    return v, copies, identities

def derivatives():
    v, copies, identities = read_data()
    docs = {x["doc_id"]:x for x in jsonl((bundle/"data/documents.jsonl").read_bytes())}
    derived = {x["doc_id"]:x for x in jsonl((bundle/"data/derived_text.jsonl").read_bytes())}
    established = {x["doc_id"] for x in v["legacy"] if x["established"]}
    c16 = {x["doc_id"] for x in v["copies"] if x["served"]}
    selected = {x for x in blob("app/kbuild/specs/mkr2-2a9eeef4.doc-ids.txt","1cf71059").decode().splitlines() if x and not x.startswith("#")}
    recovery = {x["doc_id"]:x for x in jsonl(blob(AUDIT+"RECOVERY/TRUNCATED_RECOVERY_REGISTER.jsonl"))}
    print("population",len(selected),len(established),len(c16),len(docs),len(selected-(established|c16)),flush=True)
    assert not established & c16 and (established|c16)<=docs.keys()<=selected
    for doc in sorted(selected-(established|c16)):
        print("unserved",doc,[(k[1],x["outcome"],x["codes"]) for k,x in copies.items() if k[0]==doc] if doc in docs else (recovery[doc]["sha256"],recovery[doc]["build_reason"]))
    print("image OCR missing",collections.Counter((x["outcome"],x["served"]) for x in copies.values() if "C16_IMAGE_OCR_DERIVATIVE_MISSING" in x["codes"]))
    flagged = [d for d in established|c16 if docs[d]["source_copy"]["completeness"]=="TRUNCATED_AT_SOURCE"]
    print("flagged quoting, passages",collections.Counter((derived[d]["quoting_permitted"],len(derived[d]["passages"])>0) for d in flagged))
    receipts = {p.stem:p for p in (bundle/"registers").rglob("*.json")}
    resolved = {(r["doc_id"],r["sha256"],r["gate_id"]):r for r in json.loads((site/"c16/resolved_receipts.json").read_bytes())}
    counts = collections.Counter()
    pred = pathlib.Path("C:/MimamsaScratch/wp2/repro_pred/stage")
    succ = pathlib.Path("C:/MimamsaScratch/wp2pub/recon")
    for x in jsonl(blob(AUDIT+"WP2/WP2_INVENTORY.jsonl")):
        doc, source = x["doc_id"],x["source_copy_sha256"]
        assert copies[doc,source]["served"]
        g06 = resolved[doc,source,"G06_TEXT_DERIVATIVE_VERIFIED"]
        assert g06["verification"]=="SITE_VERIFIED"
        rs = g06["receipt_sha256"]
        path = receipts[rs]
        assert sha(path)==rs
        receipt = json.loads(path.read_bytes())
        native = receipt.get("derivative_sha256")
        assert native==x["g06_derivative_sha256"], (list(receipt), list(g06))
        assert native in {d["derivative_text_sha256"] for d in identities[doc,source]["text_derivatives"]}
        native_path=bundle/"text"/(native+".txt")
        assert sha(native_path)==native
        parsed=re.split(rb"(?m)^\[\[page ([1-9]\d*)\]\]\n",native_path.read_bytes())
        assert parsed[0]==b"" and len(parsed)>1
        pages = {int(parsed[i]): parsed[i+1].removesuffix(b"\n") for i in range(1,len(parsed),2)}
        assert list(pages) == list(range(1,len(pages)+1))
        payload=receipt["payload"]
        assert payload["units_total"]==len(pages)
        assert payload["units_with_text"]==sum(bool(p.strip()) for p in pages.values())
        assert payload["unit_text_sha256"]==[hashlib.sha256(p).hexdigest() for p in pages.values()]
        counts["native page hash list and counts equal receipt"]+=1
        ocr = next(d["sha256"] for d in x["derivatives"] if d["methods"]==["OCR_PAGE_IMAGE"])
        derivative = derived[doc]
        assert sha(bundle/derivative["text_path"])==derivative["text_sha256"]==ocr!=native
        assert sha(site/"derived"/f"{ocr}.txt")==ocr and docs[doc]["text_method"]=="ocr"
        r_native = next(d for d in x["derivatives"] if d["named_by_g06"])
        old = r_native["locations"]["generation_path_by_copy_sha"]["path"]
        new = f"derivatives/{native[:2]}/{native}.txt"
        counts["old/new native bytes"] += sha(pred/old)==sha(succ/new)==native
        counts["receipt distinct from site OCR"] += 1
        counts["source copy and provenance binding match"] += derivative["source_copy_sha256"]==source and sha(bundle/"originals"/f"{source}.pdf")==source
        counts["v1 text quoting permitted"] += derivative["quoting_permitted"]
        counts["v1 field says automated candidate"] += derivative["evidence_fidelity"]=="AUTOMATED_CANDIDATE_NOT_VERIFIED"
    print("derivatives",dict(counts))

def images():
    _, copies, identities = read_data()
    pilot = json.loads(blob(AUDIT+"WP1/WP1_P1B_RESULTS.json"))["copies"]
    affected = {(x["doc_id"],x["sha256"]) for x in pilot}
    counts, kinds, errors = collections.Counter(),collections.Counter(),[]
    repeated=0
    for key,x in identities.items():
        if key not in affected and (not copies[key]["served"] or x["embedded_images"]!=[]):
            continue
        if x["source_copy"]["detected_format"]!="PDF":
            continue
        pdf = bundle/"originals"/(key[1]+".pdf")
        assert sha(pdf)==key[1]
        proc = subprocess.run(["pdfimages","-list",str(pdf)],capture_output=True,text=True,timeout=20)
        rows = [line.split() for line in proc.stdout.splitlines()[2:] if line.strip()]
        rendered = [r for r in rows if r[2] in {"image","stencil"}]
        declared=len(x["embedded_images"])
        kinds.update(row[2] for row in rows)
        ids=[tuple(r[10:12]) for r in rendered if r[10].isdigit()]
        repeated += len(ids)!=len(set(ids))
        counts["affected" if key in affected else "zero identity",
               copies[key]["served"],len(rendered)==declared] += 1
        if proc.returncode or declared!=len(rendered):
            errors.append((key, declared, len(rendered), proc.returncode, len(proc.stderr.splitlines())))
    print("Poppler comparable populations", sorted(counts.items()),"kinds",dict(kinds),"repeated image-reference copies",repeated)
    for row in errors[:40]:
        print("image count discrepancy",row)

def recover():
    import tempfile
    cache = ROOT/"cache-rebuild-c/cas"
    def orig(digest):
        candidate=bundle/"originals"/(digest+".pdf")
        if candidate.is_file():
            return candidate
        return cache/digest[:2]/digest
    def extract(path, kind, pages=None):
        args = ["-f","1","-l",str(pages)] if pages else []
        extra = ["-enc","UTF-8",str(path),"-"] if kind=="pdftotext" else [str(path)]
        return subprocess.run([kind,*args,*extra],capture_output=True,timeout=25)
    regs=jsonl(blob(AUDIT+"RECOVERY/TRUNCATED_RECOVERY_REGISTER.jsonl"))
    documents={x["doc_id"]:x for x in jsonl((bundle/"data/documents.jsonl").read_bytes())}
    seen=collections.Counter()
    official = []
    for rec in regs:
        source=orig(rec["sha256"])
        data=source.read_bytes()
        assert hashlib.sha256(data).hexdigest()==rec["sha256"]
        result=extract(source,"pdfinfo")
        seen[rec["build_reason"],"Poppler open" if result.returncode==0 else "Poppler refuse"]+=1
        recovered=rec["recovered_by"]
        if not recovered:
            official.append((source, data))
            continue
        selected=documents[rec["doc_id"]]
        assert selected["source_copy"]["sha256"]==rec["sha256"]
        assert selected["provenance"]["source_url"]==rec["source_url"]
        assert all(documents[doc]["source_copy"]["sha256"]==recovered["sha256"] and
                   documents[doc]["issue_date"]==rec["issue_date"] for doc in recovered["doc_ids"])
        seen["original provenance preserved"]+=1
        seen["published alternate link"]+=recovered["sha256"] in selected["alternate_copy_sha256"]
        complete=orig(recovered["sha256"])
        assert sha(complete)==recovered["sha256"] and len(data)<complete.stat().st_size
        assert complete.read_bytes().startswith(data)
        expected = rec["signature_byterange_complete_bytes"]
        assert expected==complete.stat().st_size
        case=rec["case_numbers"][0]
        n,y=re.search(r"(\d+)\s*/\s*(\d{4})",case).groups()
        truncated_text=extract(source,"pdftotext").stdout
        complete_text=extract(complete,"pdftotext").stdout
        normalized = lambda data: b" ".join(data.split())
        lid=bool(re.search(rf"\b{n}\s*/\s*{y}\b",complete_text.decode("utf-8",errors="replace")))
        seen["strict prefix, size and case in complete extract" if lid else "strict prefix and size only"]+=1
        seen["Poppler extracted all text equal"] += truncated_text==complete_text
        seen["Poppler normalized extracted all text equal"] += normalized(truncated_text)==normalized(complete_text)
    prefix_pairs = [(a.name,b.name) for a,x in official for b,y in official if len(x)<len(y) and y.startswith(x)]
    print("Recovery independently measured", dict(seen), "manual strict-prefix pairs",len(prefix_pairs))
    for first,second in prefix_pairs:
        print("manual prefix pair",first,second)

def load_pinned_module(name, path):
    import types
    module=types.ModuleType(name)
    sys.modules[name]=module
    exec(compile(blob(path,"1cf71059"),path,"exec"),module.__dict__)
    return module

def pdf(data):
    data = zlib.compress(data)
    stream=b"q 16 0 0 16 0 0 cm /Im0 Do Q q 8 0 0 8 24 0 cm /Im0 Do Q"
    bodies=[b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 40 40] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /BitsPerComponent 8 /ColorSpace /DeviceRGB /Filter /FlateDecode /Length "+str(len(data)).encode()+b" >>\nstream\n"+data+b"\nendstream",
            b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    out=b"%PDF-1.4\n%\xb5\xb6\xb7\xb8\n"
    offsets=[]
    for i,body in enumerate(bodies,1):
        offsets.append(len(out))
        out+=f"{i} 0 obj\n".encode()+body+b"\nendobj\n"
    xref=len(out)
    out+=b"xref\n0 6\n0000000000 65535 f \n"+b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    return out+b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(xref).encode()+b"\n%%EOF\n"

def synthetic():
    import ast
    import copy
    import tempfile
    importer="app/importer/mimamsa_importer/c16.py"
    completeness=load_pinned_module("assurance_pdf_completeness","app/kbuild/mimamsa_kbuild/pdf_completeness.py")
    images=load_pinned_module("assurance_pdf_images","app/importer/mimamsa_importer/pdf_images.py")
    valid=pdf(b"\xff\x00\x00\x00\xff\x00\x00\x00\xff\xff\xff\xff")
    with tempfile.TemporaryDirectory() as scratch:
        path=pathlib.Path(scratch)/"image.pdf"
        path.write_bytes(valid)
        observed=subprocess.run(["pdfimages","-list",str(path)],check=True,capture_output=True,text=True)
        assert len(observed.stdout.splitlines())==4
        assert observed.stdout.splitlines()[2].split()[10:12]==observed.stdout.splitlines()[3].split()[10:12]
        digests=images.image_hashes(valid)
        assert digests is not None and len(digests)==1

        # Execute the exact pinned site_facts function, substituting unrelated dependencies.
        # The IMAGE_ACCOUNTING adapter and site enumerator remain the actual functions.
        from types import SimpleNamespace
        def recompute(**kwargs):
            return {"IMAGE_ACCOUNTING":{"occurrences":kwargs["occurrences"]}}
        env={"record_issues":lambda *args,**kwargs:[],
             "receipts":SimpleNamespace(recompute_site_facts=recompute),
             "pdf_images":images,"_detect":lambda data:"PDF",
             "_sha":lambda data:hashlib.sha256(data).hexdigest()}
        tree=ast.parse(blob(importer,"1cf71059").decode())
        functions = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {"site_facts","_pdf_occurrences"}]
        exec(compile(ast.Module(body=functions,type_ignores=[]),importer,"exec"),env)
        source=hashlib.sha256(valid).hexdigest()
        rec={"source_copy":{"sha256":source},"doc_id":"synthetic","embedded_images":[]}
        args={"original":valid,"derivative":None,"derivatives":{},"register":None,
              "exclusion_register":None,"ledger":0,"anchors":[],"relationships":[],
              "admissions":[],"exchange_issue_count":0}
        facts=env["site_facts"](rec,**args)
        assert facts[source,"IMAGE_ACCOUNTING"]["occurrences"]==[]
        with_images=copy.deepcopy(rec)
        with_images["embedded_images"]=[{"image_sequence_id":f"IMG:{source}:{i+1}","ocr_state":"NOT_REQUIRED"} for i in range(1)]
        assert len(env["site_facts"](with_images,**args)[source,"IMAGE_ACCOUNTING"]["occurrences"])==1
        print("R7 synthetic PDF Poppler occurrence count=2, identical repeated xref, pinned site gets one resource when declared and zero when identity declares no images")
        cases={
          "valid":valid,
          "truncated update":valid+b"6 0 obj\n<< /Example",
          "truncated update after comment":valid+b"% first comment\n6 0 obj\n<< /Example",
          "truncated update with marker inside unterminated literal":valid+b"6 0 obj\n(%%EOF",
          "trailing ordinary data with PDF-like token":valid+b"xref optional sidecar metadata",
        }
        for label,data in cases.items():
            path.write_bytes(data)
            proc=subprocess.run(["pdfinfo",str(path)],capture_output=True)
            print("F2",label,completeness.classify(data)["class"],"opens in Poppler",proc.returncode==0)
        matte=next((bundle/"originals").glob("cc1422f940098*.pdf"))
        matte_data=matte.read_bytes()
        assert images.image_hashes(matte_data) is None
        assert re.search(rb"/Matte\s*\[", matte_data)
        print("actual Matte independently found in PDF bytes; pinned site refuses")

def resource_hashes():
    """Recompute producer-compatible hashes with the pinned site parser; Poppler is checked separately."""
    images=load_pinned_module("assurance_pdf_images","app/importer/mimamsa_importer/pdf_images.py")
    _,copies,identities=read_data()
    success=bad=0
    pilot = json.loads(blob(AUDIT+"WP1/WP1_P1B_RESULTS.json"))["copies"]
    for x in pilot:
        k=x["doc_id"],x["sha256"]
        rec=identities[k]
        path=bundle/"originals"/(k[1]+".pdf")
        data=path.read_bytes()
        assert hashlib.sha256(data).hexdigest()==k[1]
        computed=images.image_hashes(data)
        declared=[item["image_sha256"] for item in rec["embedded_images"]]
        if computed==declared:
            assert copies[k]["served"]
            success+=1
        else:
            print("Resource hash mismatch", k, "pinned parser result", "unverifiable" if computed is None else len(computed),
                  "declared",len(declared),"site served",copies[k]["served"],flush=True)
            bad+=1
    print("Resource-hash independent rerun",success,bad)

def stage_chains():
    def canonical_sha(record):
        return hashlib.sha256(json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    pin_spec = json.loads(blob("app/kbuild/specs/mkr2c-78d21136.spec.json","1cf71059"))
    spec_sha=canonical_sha(pin_spec)
    fetch=hashlib.sha256(blob("app/kbuild/specs/mkr2c-78d21136.fetch.json","1cf71059")).hexdigest()
    print("immutable spec and fetch",spec_sha,fetch)
    for label in ("corrected-r3","corrected-rebuild"):
        parent=output=None
        root=ROOT/label/BUILD
        for i in range(10):
            m = json.loads((root / f"S{i}/STAGE.json").read_bytes())
            assert m["spec_sha256"]==spec_sha
            assert m["previous_stage_manifest_sha256"]==parent
            assert m["input_digest"]==canonical_sha([spec_sha,f"S{i}",output])
            assert m["output_digest"]==canonical_sha(sorted([o["path"],o["sha256"],o["bytes"]] for o in m["outputs"]))
            assert m["network_used"]==(i==1) and m["status"]=="COMPLETE"
            parent=canonical_sha(m)
            output=m["output_digest"]
        sums=root/"S8/bundle/SHA256SUMS"
        print(label,"canonical S9",parent,"raw S9",sha(root/"S9/STAGE.json"),
              "SHA256SUMS",sha(sums),"entries",len(sums.read_text(encoding="utf-8").splitlines()))

def signatures():
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    for label in ("corrected-r3","corrected-rebuild"):
        root=ROOT/label/BUILD
        trust=json.loads((root/"S8/dev-trust/trust_list.json").read_bytes())["keys"]
        assert len(trust)==1
        k=trust[0]
        public=bytes.fromhex(k["public_key_hex"])
        assert k["holder"]=="DEVELOPMENT" and k["key_id"]=="dev-"+hashlib.sha256(public).hexdigest()
        assert not k["revoked"] and k["purposes"]==["release"]
        key=Ed25519PublicKey.from_public_bytes(public)
        data=(root/"S8/bundle/SHA256SUMS").read_bytes()
        signature=(root/"S8/bundle/SHA256SUMS.sig").read_bytes()
        key.verify(signature,data)
        try:
            key.verify(signature,data+b"\n")
        except InvalidSignature:
            print(label,"Ed25519 development signature valid; changed bytes refused")
        else:
            raise AssertionError("changed bytes wrongly verified")

def budget():
    import os,tempfile,types
    package=types.ModuleType("assurance_kbuild")
    package.__path__=[]
    sys.modules[package.__name__]=package
    errors=load_pinned_module("assurance_kbuild.errors","app/kbuild/mimamsa_kbuild/errors.py")
    resources=load_pinned_module("assurance_kbuild.resources","app/kbuild/mimamsa_kbuild/resources.py")
    config=resources.Budget(True,1,96<<20,128,"BELOW_NORMAL","LOW",{"logical_cpus":os.cpu_count()})
    with tempfile.TemporaryDirectory() as tmp:
        tree=pathlib.Path(tmp)
        (tree/"probe").write_bytes(bytes(256))
        try:
            resources.check_disk(config,tree,"synthetic")
        except errors.BuildRefused as exc:
            assert exc.code=="BUILD_DISK_BUDGET"
            print("pinned output disk budget rejected 256 bytes over 128 byte cap",flush=True)
        else:
            raise AssertionError("disk cap failed")
        (tree/"probe").unlink()
        old=os.environ.get("MIMAMSA_KBUILD_MIN_FREE_BYTES")
        os.environ["MIMAMSA_KBUILD_MIN_FREE_BYTES"]=str(1<<60)
        try:
            resources.check_disk(config,tree,"synthetic")
        except errors.BuildRefused as exc:
            assert exc.code=="BUILD_DISK_FLOOR"
            print("pinned disk floor refused impossible synthetic floor",flush=True)
        else:
            raise AssertionError("disk floor failed")
        finally:
            if old is None:
                del os.environ["MIMAMSA_KBUILD_MIN_FREE_BYTES"]
            else:
                os.environ["MIMAMSA_KBUILD_MIN_FREE_BYTES"]=old
    try:
        resources.apply_budget(config)
    except errors.BuildRefused as exc:
        print("host could not apply pinned job settings",exc.code,exc,flush=True)
        return
    print("Windows applied job settings",config.applied,flush=True)
    child=subprocess.run([sys.executable,"-c","try:\n x=bytearray(112<<20)\nexcept MemoryError:\n print('allocation refused')\nelse:\n raise SystemExit(7)"],
                         text=True,capture_output=True,timeout=25)
    print("under-job allocation probe",child.returncode,child.stdout.strip(),"job memory snapshot",resources.memory_snapshot(),flush=True)
    assert child.returncode==0 and child.stdout.strip()=="allocation refused"

def index_lineage():
    import sqlite3
    a=bundle/"accelerators"
    with sqlite3.connect((a/"text-store/text.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True) as texts, \
         sqlite3.connect((a/"search-index/search.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True) as search:
        de=collections.Counter()
        for x in jsonl(blob(AUDIT+"WP2/WP2_INVENTORY.jsonl")):
            doc=x["doc_id"]
            ocr=next(d for d in x["derivatives"] if d["methods"]==["OCR_PAGE_IMAGE"])
            expected=ocr["sha256"]
            m=texts.execute("SELECT derivative_id,text_sha256,texts.bytes,quoting_permitted FROM docs JOIN texts USING(di) WHERE doc_id=?",(doc,)).fetchall()
            s=search.execute("SELECT derivative_id,length(lens) FROM docs WHERE doc_id=?",(doc,)).fetchall()
            assert len(m)==len(s)==1
            assert m[0][0]==s[0][0] and s[0][1]>0
            assert m[0][1]==hashlib.sha256(m[0][2]).hexdigest()==expected!=x["g06_derivative_sha256"]
            assert m[0][3]==0
            de["text-store and lexical-index bind same OCR derivative"]+=1
        print("Signed SQLite index and text-store lineage",dict(de))

def missing_image_ocr():
    _,copies,identities=read_data()
    root=pathlib.Path("C:/MimamsaScratch/wp2pub/recon/image_ocr")
    admissions=jsonl((bundle/"corpus-v2/admissions.jsonl").read_bytes())
    superseded={a["supersedes_admission_id"] for a in admissions}
    effective={(a["subject"]["doc_id"],a["subject"]["source_copy_sha256"]):a
               for a in admissions if a["admission_id"] not in superseded}
    counter=collections.Counter()
    missing=set()
    for k,v in copies.items():
        if "C16_IMAGE_OCR_DERIVATIVE_MISSING" not in v["codes"]:
            continue
        assert not effective[k]["application_eligible"] and not v["served"]
        counter[v["outcome"]]+=1
        artifacts = {i["ocr_derivative_sha256"] for i in identities[k]["embedded_images"] if i["ocr_state"]=="DONE"}
        omitted={h for h in artifacts if not (bundle/"text"/f"{h}.txt").is_file()}
        assert omitted
        missing.update(omitted)
    recoverable={h for h in missing if (root/h[:2]/f"{h}.txt").is_file() and sha(root/h[:2]/f"{h}.txt")==h}
    print("Image OCR outcome counts",dict(counter),"distinct absent bundle hashes",len(missing),
          "present and verified in local successor generation",len(recoverable))

def jpeg_mask():
    import io, tempfile
    import fitz
    from PIL import Image
    png=io.BytesIO()
    Image.new("RGB",(2,2),(40,100,200)).save(png,"JPEG",quality=90)
    jpeg=png.getvalue()
    samples=bytes([32,128,216,254])
    def manual_pdf(with_matte,with_color_key):
        cm=b" /Mask [0 255 0 255 0 255]" if with_color_key else b""
        sm=b" /SMask 6 0 R" if with_matte else b""
        def stream(d, body):
            return b"<< "+d+b" /Length "+str(len(body)).encode()+b" >>\nstream\n"+body+b"\nendstream"
        bodies=[b"<< /Type /Catalog /Pages 2 0 R >>",
                b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 40 40] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>",
                stream(b"/Type /XObject /Subtype /Image /Width 2 /Height 2 /BitsPerComponent 8 /ColorSpace /DeviceRGB /Filter /DCTDecode"+sm+cm,jpeg),
                stream(b"",b"q 16 0 0 16 0 0 cm /Im0 Do Q"),
                stream(b"/Type /XObject /Subtype /Image /Width 2 /Height 2 /BitsPerComponent 8 /ColorSpace /DeviceGray /Matte [0 0 0]",samples)]
        out=b"%PDF-1.4\n%\xb5\xb6\xb7\xb8\n"
        offsets=[]
        for i,body in enumerate(bodies,1):
            offsets.append(len(out))
            out+=f"{i} 0 obj\n".encode()+body+b"\nendobj\n"
        xref=len(out)
        out+=b"xref\n0 7\n0000000000 65535 f \n"+b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
        return out+b"trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n"+str(xref).encode()+b"\n%%EOF\n"
    images=load_pinned_module("assurance_pdf_images","app/importer/mimamsa_importer/pdf_images.py")
    with tempfile.TemporaryDirectory() as tmp:
        path=pathlib.Path(tmp)/"jpeg.pdf"
        for label,matte,key in [("plain",False,False),("jpeg+soft-mask+Matte",True,False),("jpeg+colour-key Mask",False,True)]:
            data=manual_pdf(matte,key)
            path.write_bytes(data)
            prod=fitz.open(stream=data,filetype="pdf")
            info=prod.extract_image(4)
            hashes=images.image_hashes(data)
            proc=subprocess.run(["pdfimages","-list",str(path)],capture_output=True,text=True,check=True)
            print(label,"producer ext",info["ext"],"producer hash is raw JPEG",info["image"]==jpeg,
                  "site returned hash",hashes is not None,"matches producer",hashes==[hashlib.sha256(info["image"]).hexdigest()],
                  "Poppler entries", [line.split()[2] for line in proc.stdout.splitlines()[2:]])

def truncated_candidates():
    flagged = {x["doc_id"] for x in jsonl((bundle/"data/documents.jsonl").read_bytes())
               if x["source_copy"]["completeness"]=="TRUNCATED_AT_SOURCE"}
    wp2 = {x["doc_id"] for x in jsonl(blob(AUDIT+"WP2/WP2_INVENTORY.jsonl"))}
    for path in (bundle/"data/candidates.jsonl",site/"records/candidates.jsonl"):
        rows=jsonl(path.read_bytes())
        truncated=[x for x in rows if x["source_doc_id"] in flagged]
        print(path.parent.name,len(rows),len({x["source_doc_id"] for x in truncated}),
              collections.Counter(x["candidate_type"] for x in truncated),
              collections.Counter(x["status"] for x in truncated),
              sum(bool(a["quote"]) for x in truncated for a in x["anchors"]),
              "WP2 OCR candidate rows",sum(x["source_doc_id"] in wp2 for x in rows))

def poppler_payload_sample():
    import tempfile
    result=collections.Counter()
    _,copies,identities=read_data()
    samples=("c6c47a3264c5d4d9fd9b7a7defe7b0909bbfc1cd6f9f7efdf61238603ed96e68",
             "9e4cf8b76e93afc493bd5f622a00aac8e00cc5d60f7fb28de7176bd17af10d4f")
    with tempfile.TemporaryDirectory() as tmp:
        for source in samples:
            key=next(k for k in identities if k[1]==source)
            assert copies[key]["served"]
            pdf=bundle/"originals"/(source+".pdf")
            prefix=pathlib.Path(tmp)/source
            listing=subprocess.run(["pdfimages","-list",str(pdf)],capture_output=True,text=True,check=True)
            count=collections.Counter((row[2],"inline" if row[10]=="[inline]" else "xref")
                                      for line in listing.stdout.splitlines()[2:] if (row:=line.split()))
            subprocess.run(["pdfimages","-j",str(pdf),str(prefix)],capture_output=True,check=True)
            jpgs=sorted(prefix.parent.glob(source+"-*.jpg"))
            expected=[im["image_sha256"] for im in identities[key]["embedded_images"]]
            assert [sha(path) for path in jpgs]==expected
            result["exact ordered JPEG SHA-256 values match identity"]+=len(jpgs)
            result["rendered inline images outside identity"]+=count["image","inline"]
        print("Poppler independent actual JPEG byte sample",dict(result))

globals()[sys.argv[1]]()
