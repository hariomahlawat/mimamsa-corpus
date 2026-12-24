"""Every held provision of a document: is most of its own text shown, or is it said that it goes on? And does the next number's heading stand in it? usage: sweep.py <doc> <part> <of>"""
import sys; doc,i,k=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); sys.argv=['x','2']; s=open('npB.py',encoding='utf-8').read(); exec(s.split('A=[]')[0]); exec(s[s.index('def ask'):s.index('def one')])
f,N,_=D[doc]; a,b=N if isinstance(N,tuple) else (1,N+1); w=lambda t:re.findall(r'[a-z]{3,}',t.lower()); C=collections.Counter(); CUT=[]
def go(n):
    p=prov(doc,n)
    return (n,p,ask('What does '+f.format(n)+' say?')) if p else None
with ThreadPoolExecutor(3) as x: R=[r for r in x.map(go,list(range(a,b))[i::k]) if r]
for n,p,r in R:
    C['asked']+=1; own=p['text'] if isinstance(p['text'],str) else '\n'.join(p['text']); E=r.get('evidence') or []
    if not E or E[0]['doc_id']!=doc: C['elsewhere']+=1; print(n,'ELSEWHERE',str(r.get('named_missing'))[:150]); continue
    e=E[0]; t=((e.get('opening') or {}).get('text') or '')+' '+e['text']+' '+((e.get('rest') or {}).get('text') or ''); fold=' '.join([x['text'] for x in E[1:2] if x['doc_id']==doc and x['page']==e['page']+1 and e.get('kind')=='discovery']+[q['text'] for q in (e.get('provision_rest') or {}).get('parts',[])])
    ow,sh=collections.Counter(w(own)),collections.Counter(w(t+' '+fold)); miss=sum((ow-sh).values()); said=bool(e.get('goes_on') or (e.get('provision_rest') or {}).get('more'))
    if miss>max(8,.15*sum(ow.values())) and not said: C['NOT SAID']+=1; print(n,'NOT SAID missing',miss,'of',sum(ow.values()),repr(e['text'][-70:]))
    if miss>8:
        C['cut, said' if said else 'cut']+=1; z=re.sub(r'\s+','',own); y=re.sub(r'\s+','',(fold or t).strip()); i=z.find(y[-25:]); CUT.append((n,miss,sum(ow.values()),bool(e.get('rest')),bool(fold),z[i+25:i+95] if i>=0 else '?',len(t)))
    m=[(q,z) for q in range(n+1,n+8) for z in re.finditer(r'(?m)(?:^|(?<=[.\]—] )|(?<=\n))\s*(?:\d?\[)?'+str(q)+r'[A-Z]?\s?[.—–-]\s*[A-Z][a-z]+',t) if z.start()>25]
    if m: C['next inside']+=1; print(n,'NEXT INSIDE',m[0][0],repr(t[m[0][1].start():m[0][1].start()+60]))
print(doc,dict(C))

json.dump(CUT,open('cut_'+doc+'.json','w',encoding='utf-8'),ensure_ascii=False); [print('CUT',*x) for x in CUT if x[5]!='?' and re.match(r'\W{0,3}\d',x[5]) or x[6]<400]
