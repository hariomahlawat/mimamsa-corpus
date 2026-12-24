"""Can marks 3 and 4 both be met? Shows only limiting sentences (my word list), shortest passages first, under a cap per answer. Used sets."""
import sys,json,glob,re,statistics as st; sys.path.insert(0,'.'); sys.path.insert(0,'SETS/holdback19'); from provs import *; from size import Q
def items(g):
    r=json.load(open(g,encoding='utf-8')); m=0; o=[]
    for e in r['evidence']:
        m+=len(e['text'])+len((e.get('opening') or {}).get('text',''))+len((e.get('rest') or {}).get('text','')); f=DOC.get(e['doc_id'])
        if not f: continue
        S,T,off,W,ix=load(f); t=re.findall(r'[A-Za-z0-9]+',(e.get('rest') or e)['text'])[-12:]
        x=re.compile(r'[^A-Za-z0-9]+'.join(map(re.escape,t))).search(T,off.get(e['page'],0)) if len(t)>5 else None
        n=[k for k in S if x and S[k][0]<=x.end()-3<S[k][1]]
        if not n or x.end()>own_end(f,n[0]): continue
        s=[len(z) for z in re.split(r'(?<=[.;:])\s+(?=[(A-Z])|\n\n',T[x.end():own_end(f,n[0])]) if Q.search(z)]
        if s and len(re.findall('[a-z]{2,}',T[x.end():own_end(f,n[0])]))>=6: o.append(s)
    return m,o
for nm,g in(('Y','SETS/holdback16/out_CONTROL/Y*.json'),('SV1','SETS/holdback19/out_B/[disap]*.json')):
    R=[items(x) for x in sorted(glob.glob(g))]; N=sum(len(o) for _,o in R)
    for cap in(.10,.15,.20,.25):
        one=al=0; L1=[]; L2=[]
        for m,o in R:
            u=0
            for s in sorted(o,key=min):
                if u+min(s)<=cap*m: u+=min(s); one+=1
            L1.append(1+u/m); u=0
            for s in sorted(o,key=sum):
                if u+sum(s)<=cap*m: u+=sum(s); al+=1
            L2.append(1+u/m)
        print(nm,'cap',cap,'| one limit each',f'{100*one/N:.0f}% median x{st.median(L1):.3f}','| all limits',f'{100*al/N:.0f}% median x{st.median(L2):.3f}')
