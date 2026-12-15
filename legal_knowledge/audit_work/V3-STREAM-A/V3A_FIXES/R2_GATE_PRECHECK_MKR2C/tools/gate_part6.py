import collections, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2]); GATE=Path(sys.argv[3])
sys.path.insert(0,str(REPO/"tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G
v=P.verify(os.environ["MIMAMSA_MIML_STORE"],"fingerprints"); fps=set(v["parsed"]["fingerprints"]); key=v["key"]; n=int(v["parsed"]["n"])
docs={}; dt={}
for l in (TREE/"data/documents.jsonl").open(encoding="utf-8"):
    d=json.loads(l); docs[d["doc_id"]]=d
for l in (TREE/"data/derived_text.jsonl").open(encoding="utf-8"):
    d=json.loads(l); dt[d["doc_id"]]=collections.Counter(p["method"] for p in d.get("pages",[]))
# 1) unscanned PDFs: bound to a document record, with a scanned text?
sha2doc={}
for d in docs.values():
    for s in [d["source_copy"]["sha256"]]+list(d.get("alternate_copy_sha256") or []): sha2doc.setdefault(s,[]).append(d["doc_id"])
pdfs=sorted((TREE/"originals").glob("*"))
unbound=[p.name for p in pdfs if p.stem not in sha2doc]
name_ne_sha=0; notext=0; restricted=0
for p in pdfs:
    if p.suffix==".pdf" and hashlib.sha256(p.read_bytes()).hexdigest()!=p.stem: name_ne_sha+=1
    for di in sha2doc.get(p.stem,[]):
        if not (TREE/"text"/f"{di}.txt").exists(): notext+=1
        if docs[di]["restriction"]["eligibility"]!="ELIGIBLE_ALL_USERS" or docs[di]["restriction"]["access_marking"]: restricted+=1
ext=collections.Counter(p.suffix for p in pdfs)
# 2) flagged text files: residue fps also present in the original PDF's own text layer?
gate=json.loads(GATE.read_text(encoding="utf-8"))
flag=sorted({Path(f["path"]).stem for f in gate["findings"] if f["path"].startswith("text/")})
per=[]
tmp=Path(tempfile.mkdtemp(prefix="gp6_"))
for di in flag:
    d=docs[di]; t,_=G._tokens_with_lines((TREE/"text"/f"{di}.txt").read_bytes().decode("utf-8","replace"))
    hit={G._fp(key,t[i:i+n]) for i in range(len(t)-n+1) if G._fp(key,t[i:i+n]) in fps}
    pdf=TREE/"originals"/f"{d['source_copy']['sha256']}.pdf"
    found=None
    if pdf.exists():
        o=tmp/"x.txt"; subprocess.run(["pdftotext","-enc","UTF-8",str(pdf),str(o)],capture_output=True)
        if o.exists():
            pt,_=G._tokens_with_lines(o.read_text(encoding="utf-8",errors="replace"))
            pf={G._fp(key,pt[i:i+n]) for i in range(len(pt)-n+1)}
            found=len(hit&pf); o.unlink()
    per.append({"doc_id":di,"methods":dict(dt.get(di,{})),"residue_fps":len(hit),"original_present":pdf.exists(),"fps_in_original_text_layer":found,
                "raw_sha_ok":pdf.exists() and hashlib.sha256(pdf.read_bytes()).hexdigest()==d['source_copy']['sha256']})
print(json.dumps({"originals_files":len(pdfs),"by_ext":dict(ext),"unbound_to_document":len(unbound),"name_not_sha":name_ne_sha,
                  "bound_doc_without_text":notext,"bound_doc_restricted_or_marked":restricted,"flagged":per},indent=0))
