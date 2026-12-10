import json, sqlite3, sys
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2]); GATE=Path(sys.argv[3])
sys.path.insert(0,str(REPO/"tools/legal_audit")); import miml_surfaces as S
gate=json.loads(GATE.read_text(encoding="utf-8"))
con=sqlite3.connect(f"file:{(TREE/'accelerators/text-store/text.sqlite').as_posix()}?mode=ro&immutable=1",uri=True)
doc=dict(con.execute("select di,doc_id from docs"))
chunks={}; size=part=0; cur=[]
for di,b in con.execute('SELECT * FROM "texts"'):
    if isinstance(b,bytes) and b and not S.is_binary(b):
        cur.append((di,b.decode("utf-8","replace"))); size+=len(b)
    if size>=S.SQLITE_CHUNK: chunks[part]=cur; cur=[]; size=0; part+=1
if cur: chunks[part]=cur
def row_at(part,line):
    acc=""
    for k,(di,t) in enumerate(chunks[part]):
        acc = t if k==0 else acc+"\n"+t
        if len(acc.splitlines())>=line: return doc[di]
out=[]
for f in gate["findings"]:
    if f["path"].startswith("accelerators/"):
        part=int(f["path"].rsplit("#",1)[1])
        out.append([f["path"].split("!")[1],f["line"],f["check"],row_at(part,f["line"]) if f["line"] else "line 0 (9-gram run; see hashes)"])
print(json.dumps(out,indent=0))
