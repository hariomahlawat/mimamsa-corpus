import hashlib, json, os, sqlite3, sys
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2]); GATE=Path(sys.argv[3])
sys.path.insert(0,str(REPO/"tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G, miml_surfaces as S
v=P.verify(os.environ["MIMAMSA_MIML_STORE"],"fingerprints"); fps=set(v["parsed"]["fingerprints"]); key=v["key"]; n=int(v["parsed"]["n"])
gate=json.loads(GATE.read_text(encoding="utf-8"))
flagged_text={Path(f["path"]).stem for f in gate["findings"] if f["path"].startswith("text/")}
con=sqlite3.connect(f"file:{(TREE/'accelerators/text-store/text.sqlite').as_posix()}?mode=ro&immutable=1",uri=True)
doc={di:d for di,d in con.execute("select di,doc_id from docs")}
# replicate chunking of _sqlite_units for table texts
size,part,res=0,0,[]
eq=neq=0; neq_resid=[]
for di,b in con.execute('SELECT * FROM "texts"'):
    txt=None
    if isinstance(b,bytes) and b and not S.is_binary(b):
        size+=len(b); txt=b
    elif isinstance(b,str): size+=len(b); txt=b.encode()
    d=doc.get(di); tf=TREE/"text"/f"{d}.txt"
    same = txt is not None and tf.exists() and hashlib.sha256(tf.read_bytes()).hexdigest()==hashlib.sha256(txt).hexdigest()
    if same:
        eq+=1
        if d in flagged_text: res.append((part,d,"same_bytes_as_flagged_text_file"))
    else:
        neq+=1
        if txt is not None:
            t,_=G._tokens_with_lines(txt.decode("utf-8","replace"))
            h=sum(1 for i in range(len(t)-n+1) if G._fp(key,t[i:i+n]) in fps)
            if h: neq_resid.append((part,d,h))
    if size>=S.SQLITE_CHUNK: size,part=0,part+1
print(json.dumps({"rows_equal_to_text_file":eq,"rows_not_equal":neq,"rows_not_equal_with_residue":neq_resid,
                  "rows_duplicating_flagged_text_files":res},indent=0))
