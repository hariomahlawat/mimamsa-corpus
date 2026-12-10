import collections, hashlib, json, os, sqlite3, sys
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2]); PUB=Path(sys.argv[3]); TSV=Path(sys.argv[4])
sys.path.insert(0,str(REPO/"tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G
v=P.verify(os.environ["MIMAMSA_MIML_STORE"],"fingerprints"); fps=set(v["parsed"]["fingerprints"]); key=v["key"]; n=int(v["parsed"]["n"])
rows={r.split("\t")[1].rsplit("/",1)[-1]:r.split("\t") for r in TSV.read_text(encoding="utf-8").splitlines()[1:]}
db=sqlite3.connect(f"file:{(TREE/'accelerators/text-store/text.sqlite').as_posix()}?mode=ro",uri=True)
def grams(text):
    t,_=G._tokens_with_lines(text); return t,[G._fp(key,t[i:i+n]) for i in range(len(t)-n+1)]
out={}
for di in (1,2,3,28):
    doc_id,dsha,pipe,pver=db.execute("select doc_id,text_sha256,pipeline_name,pipeline_version from docs where di=?",(di,)).fetchone()
    data=db.execute("select bytes from texts where di=?",(di,)).fetchone()[0]
    t,g=grams(data.decode("utf-8","replace"))
    hit={f for f in g if f in fps}
    row=rows.get(f"{doc_id}.txt")
    pubtext=(PUB/row[1].split("/",1)[1]).read_bytes() if row else b""
    pt,pg=grams(pubtext.decode("utf-8","replace")); pgs=set(pg)
    tf=TREE/"text"/f"{doc_id}.txt"
    out[f"texts#{di}"]={"doc_id":doc_id,"pipeline":f"{pipe} {pver}","row_sha":hashlib.sha256(data).hexdigest()[:16],"row_tokens":len(t),
        "text_file_exists":tf.exists(),"text_file_sha":hashlib.sha256(tf.read_bytes()).hexdigest()[:16] if tf.exists() else None,
        "public_copy_sha":row[2][:16] if row else None,"public_copy_tokens":len(pt),"public_class":row[0] if row else None,
        "residue_fps":len(hit),"residue_fps_in_public_copy":len(hit&pgs),"row_12grams_in_public_copy_pct":round(100*sum(1 for f in g if f in pgs)/max(1,len(g)),1)}
# a4: which records carry residue, and their instruments
a4=TREE/"research/a4_provision_versions.jsonl"; inst=collections.Counter(); recs=0
for line in a4.read_text(encoding="utf-8").splitlines():
    t,g=grams(line)
    if any(f in fps for f in g):
        d=json.loads(line); recs+=1
        inst[(d.get("created_by") or {}).get("instrument_id") or "?"]+=sum(1 for f in g if f in fps)
out["a4"]={"records_with_residue":recs,"residue_12grams_by_created_by_instrument":dict(inst)}
print(json.dumps(out,indent=1))
