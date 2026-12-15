import difflib, json, os, sys
from pathlib import Path
REPO=Path(sys.argv[1]); TREE=Path(sys.argv[2])
sys.path.insert(0,str(REPO/"tools/legal_audit"))
import miml_index_pin as P, miml_leak_guard as G
v=P.verify(os.environ["MIMAMSA_MIML_STORE"],"fingerprints"); fps=set(v["parsed"]["fingerprints"]); key=v["key"]; n=int(v["parsed"]["n"])
lines=(TREE/"research/a4_provision_versions.jsonl").read_text(encoding="utf-8").splitlines()
SRC={232:"notification-army-amendment-rules-1964-s-r-o-126-1964",327:"notification-army-2nd-amendment-rules-1965-s-r-o-215-1965",
     329:"notification-army-amendment-rules-1989-s-r-o-332-1989",332:"notification-army-amendment-rules-1989-s-r-o-332-1989",
     309:None,351:None}
out=[]
for ln,src in SRC.items():
    s=json.loads(lines[ln-1]).get("change_summary") or ""
    t,_=G._tokens_with_lines(s)
    pos=[i for i in range(len(t)-n+1) if G._fp(key,t[i:i+n]) in fps]
    runs=[]
    for p in pos:
        if runs and p<=runs[-1][1]: runs[-1][1]=p+n
        else: runs.append([p,p+n])
    rec={"line":ln,"runs":[e-s0 for s0,e in runs],"source":src}
    if src:
        st,_=G._tokens_with_lines((TREE/"text"/f"{src}.txt").read_bytes().decode("utf-8","replace"))
        cov=[]
        for s0,e in runs:
            seg=t[s0:e]; sm=difflib.SequenceMatcher(None,seg,st,autojunk=False)
            blocks=[b for b in sm.get_matching_blocks() if b.size>=4]
            cov.append(round(100*sum(b.size for b in blocks)/len(seg),1))
        rec["run_tokens_matched_in_source_pct"]=cov
    out.append(rec)
print(json.dumps(out))
