import collections, json, os, sys
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2])
sys.path.insert(0,str(REPO/"tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G
v=P.verify(os.environ["MIMAMSA_MIML_STORE"],"fingerprints"); fps=set(v["parsed"]["fingerprints"]); key=v["key"]; n=int(v["parsed"]["n"])
def gl(s):
    t,_=G._tokens_with_lines(s); return [G._fp(key,t[i:i+n]) for i in range(len(t)-n+1)]
def walk(o,path=""):
    if isinstance(o,dict):
        for k,x in o.items(): yield from walk(x,f"{path}.{k}")
    elif isinstance(o,list):
        for x in o: yield from walk(x,path+"[]")
    elif isinstance(o,str): yield path,o
recs=[]; allf=set()
for ln,line in enumerate((TREE/"research/a4_provision_versions.jsonl").read_text(encoding="utf-8").splitlines(),1):
    d=json.loads(line); fields=collections.Counter(); rf=set()
    for p,s in walk(d):
        h=[f for f in gl(s) if f in fps]
        if h: fields[p]+=len(h); rf|=set(h)
    if rf:
        cb=d.get("created_by") or {}
        recs.append({"line":ln,"provision":d.get("provision_id") or d.get("provision") or d.get("id"),"instrument_id":cb.get("instrument_id"),
                     "instrument":cb.get("instrument"),"register_refs":cb.get("register_refs"),"fields":dict(fields),"fps":sorted(rf)})
        allf|=rf
# where else do these fps occur in the tree (any text/ file)
where=collections.defaultdict(set)
for p in sorted((TREE/"text").glob("*.txt")):
    for f in gl(p.read_bytes().decode("utf-8","replace")):
        if f in allf: where[f].add(p.stem)
for r in recs:
    r["fps_found_in_tree_texts"]=sum(1 for f in r["fps"] if where[f]); r["covering_texts"]=sorted({s for f in r["fps"] for s in where[f]})
    r["n_fps"]=len(r.pop("fps"))
print(json.dumps({"records":recs,"distinct":len(allf),"found_anywhere":sum(1 for f in allf if where[f])},indent=1))
