import sys,json,re,glob,collections,statistics as st
sys.path.insert(0,'SETS/holdback19'); from provs import *
from size import Q
D='SETS/holdback19/'; ids=[p['id'] for p in json.load(open(D+'PROBLEMS.json',encoding='utf-8'))]
R={a:{i:json.load(open(f'{D}{dict(B="out_B",E="out_E2")[a]}/{i}.json',encoding='utf-8')) for i in ids} for a in 'BE'}; KEY=json.load(open(D+'KEY_FINAL.json'))
n=lambda t:' '.join(re.findall(r'[a-z0-9]+',t.lower()))
def base(e): return ' '.join([(e.get('opening') or {}).get('text',''),e['text'],(e.get('rest') or {}).get('text','')])
def vis(e): x=e.get('passage_end') or {}; return base(e)+' '+' '.join(p['text'] for p in x.get('completes',[])+[p for c in x.get('conditions',[]) for p in c])
def fold(e): x=e.get('passage_end') or {}; return ' '.join(p['text'] for p in x.get('rest',[]))
W={}
for f in 'disap':
    for q in json.load(open(D+f'w_{f}.json',encoding='utf-8')): W[q['id']]=q['critical']
LIM=lambda a:bool(Q.search(a)); C=collections.Counter(); miss=[]; rec=[]
for i in ids:
    keep={tuple(x) for x in KEY.get(i,[])}
    for c in W[i]:
        if (c['file'],c['number'].replace('-','')) not in keep and (c['file'],c['number']) not in keep: continue
        f=c['file']; doc=[d for d,x in DOC.items() if x==f]; a=n(c['anchor']); C['limbs']+=1
        def has(rep,g,main=True): return any(a in n(g(e)) for k in (('evidence',) if main else ('evidence','further_provisions')) for e in rep.get(k) or [] if e['doc_id'] in doc or ('entitlement' in e['doc_id'] and f.startswith('ent')))
        b,v,o=has(R['B'][i],base),has(R['E'][i],vis),has(R['E'][i],fold); prov=any((f,c['number'].replace('-','')) in (shown(e['doc_id'],e['page'],base(e)) or ()) for e in R['B'][i]['evidence'])
        C['before']+=b; C['now visible']+=v; C['now folded only']+=o and not v
        if prov and not b: C['provision shown, words cut']+=1; C[' ..now visible']+=v; C[' ..folded']+=o and not v; C[' ..still missing']+=not v and not o; (rec if v or o else miss).append((i,f,c['number'],c['part'],'visible' if v else 'folded' if o else '-',LIM(c['anchor'])))
        if b and not v: C['LOST']+=1
print(dict(C)); print('recovered',rec); print('missing',miss)
# script marks: limiting sentences, wrong provision, exact, length
K=collections.Counter(); g=[]; g2=[]; out=[]
for i in ids:
    a=sum(len(base(e)) for e in R['B'][i]['evidence']); v=sum(len(vis(e)) for e in R['E'][i]['evidence']); fo=sum(len(fold(e)) for e in R['E'][i]['evidence']); 
    if a: g.append(v/a); g2.append((v+fo)/a)
    for e in R['E'][i]['evidence']:
        f=DOC.get(e['doc_id']); x=e.get('passage_end') or {}
        if not f: K['other docs with added words']+=bool(x); continue
        S,T,off,WW,ix=load(f); t=re.findall(r'[A-Za-z0-9]+',(e['rest'] or {}).get('text') or e['text'])[-12:] if e.get('rest') else re.findall(r'[A-Za-z0-9]+',e['text'])[-12:]
        m=re.compile(r'[^A-Za-z0-9]+'.join(map(re.escape,t))).search(T,off.get(e['page'],0)) if len(t)>5 else None
        nn=[k for k in S if m and S[k][0]<=m.end()-3<S[k][1]]
        if not nn: K['not placed']+=1; continue
        s0,_=S[nn[0]]; oe=own_end(f,nn[0]); left=T[m.end():oe]; add=n(vis(e)[len(base(e)):]); fd=n(fold(e))
        for part in [p for p in x.get('completes',[])]+[p for c in x.get('conditions',[])+[x.get('rest',[])] for p in c]:
            K['parts']+=1; w=re.findall(r'[A-Za-z0-9]+',part['text']); z=re.compile(r'[^A-Za-z0-9]+'.join(map(re.escape,w[:40]))).search(T,off.get(part['page'],0))
            if not z: K['part not found in print']+=1; continue
            if not (s0<=z.start()<oe+3): K['part outside its provision']+=1; out.append((i,f,nn[0],part['page'],part['text'][:60]))
        if len(re.findall('[a-z]{2,}',left))<6: continue
        K['cut']+=1; ss=[z for z in re.split(r'(?<=[.;:])\s+(?=[(A-Z])|\n\n',left) if Q.search(z)]
        if not ss: continue
        K['cut, limiting words lost']+=1; hv=[n(z)[:60] in add for z in ss]; hf=[n(z)[:60] in fd for z in ss]
        K['..all visible']+=all(hv); K['..some visible']+=any(hv); K['..all visible or folded']+=all(p or q for p,q in zip(hv,hf)); K['..any visible or folded']+=any(hv) or any(hf); K['..none']+=not any(hv) and not any(hf)
print(dict(K)); print('length visible: median',round(st.median(g),3),'worst tenth',round(sorted(g)[int(.9*len(g))],3),'| with folded',round(st.median(g2),3),round(sorted(g2)[int(.9*len(g2))],3)); print('outside',len(out),out[:14])
