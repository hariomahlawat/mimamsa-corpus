import difflib, json, os, sys
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2])
sys.path.insert(0,str(REPO/"tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G
v=P.verify(os.environ["MIMAMSA_MIML_STORE"],"fingerprints"); fps=set(v["parsed"]["fingerprints"]); key=v["key"]; n=int(v["parsed"]["n"])
try:
    import fitz
except Exception:
    import pymupdf as fitz
docs={json.loads(l)["doc_id"]:json.loads(l) for l in (TREE/"data/documents.jsonl").open(encoding="utf-8")}
out=[]
for di in sys.argv[3].split(","):
    t,_=G._tokens_with_lines((TREE/"text"/f"{di}.txt").read_bytes().decode("utf-8","replace"))
    pos=[i for i in range(len(t)-n+1) if G._fp(key,t[i:i+n]) in fps]
    runs=[]
    for p in pos:
        if runs and p<=runs[-1][1]: runs[-1][1]=p+n
        else: runs.append([p,p+n])
    pdf=TREE/"originals"/f"{docs[di]['source_copy']['sha256']}.pdf"
    with fitz.open(pdf) as doc: pt,_=G._tokens_with_lines("\n".join(pg.get_text() for pg in doc))
    sm=difflib.SequenceMatcher(None,t,pt,autojunk=False)
    matched=set()
    for b in sm.get_matching_blocks():
        if b.size>=4: matched.update(range(b.a,b.a+b.size))
    out.append({"doc_id":di,"runs":len(runs),"run_tokens":sum(e-s for s,e in runs),
                "run_tokens_aligned_to_original_pct":round(100*sum(1 for s,e in runs for i in range(s,e) if i in matched)/max(1,sum(e-s for s,e in runs)),1),
                "min_run_pct":min(round(100*sum(1 for i in range(s,e) if i in matched)/(e-s),1) for s,e in runs)})
print(json.dumps(out,indent=0))
