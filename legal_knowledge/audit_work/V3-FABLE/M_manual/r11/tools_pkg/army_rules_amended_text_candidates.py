# Compares text inserted by the held amending notifications with the typed Army Rules. Output is a list of candidates, not findings. Args: transcriptions json, typed PDF.
import json,re,difflib,fitz
N=json.load(open(__import__('sys').argv[1]))['N']; T=fitz.open(__import__('sys').argv[2]); nz=lambda t:re.findall(r'[a-z0-9]+',t.lower())
W=[];pg=[]
for i,p in enumerate(T):
    w=nz(re.sub(r'(\w)-\s*\n\s*(\w)',r'\1\2',p.get_text())); W+=w; pg+=[i+1]*len(w)
ix={}
for i in range(len(W)-3): ix.setdefault(tuple(W[i:i+4]),[]).append(i)
tot=0
for d,x in N.items():
    full='\n'.join(re.sub(r'\[non-English text\]|\[\?|\?\]','',x[p]) for p in sorted(x,key=int)); 
    if not re.search(r'Army\s+Rules|Army \(',full): print('--',d[-20:],'no Army Rules text'); continue
    full=re.sub(r'(\w)-\s+(\w)',r'\1\2',full); g=nz(full); hit=[None]*len(g); last=None
    # anchor runs of 4 words that occur in the typed copy, then compare between the anchors
    i=0; runs=[]
    while i<len(g)-4:
        c=ix.get(tuple(g[i:i+4]))
        if not c: i+=1; continue
        best=(0,0)
        for j in c:
            k=0
            while i+k<len(g) and j+k<len(W) and g[i+k]==W[j+k]: k+=1
            best=max(best,(k,j))
        runs.append((i,best[1],best[0])); i+=best[0]
    out=[]
    for a,b in zip(runs,runs[1:]):
        ga,gb=a[0]+a[2],b[0]; ta,tb=a[1]+a[2],b[1]
        if 0<=tb-ta<=12 and 0<=gb-ga<=12 and a[2]+b[2]>=14 and (gb>ga or tb>ta):
            u,v=' '.join(g[ga:gb]),' '.join(W[ta:tb])
            if u.replace(' ','')!=v.replace(' ',''): out.append((pg[ta-1],' '.join(g[ga-4:ga]),u,v,' '.join(g[gb:gb+3])))
    tot+=len(out); print('\n##',d[13:],'words',len(g),'matched',sum(r[2] for r in runs if r[2]>7))
    for o in out: print(f"  typed p{o[0]} ...{o[1]} | Gazette [{o[2]}] typed [{o[3]}] | {o[4]}")
print(tot)
