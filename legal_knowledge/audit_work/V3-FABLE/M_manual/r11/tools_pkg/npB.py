"""Named provisions, fresh draw. Usage: np.py <wording 0-3> ; 100 held provisions, 13 instruments."""
import json,re,sys,random,uuid,urllib.request,urllib.error,collections,time; from concurrent.futures import ThreadPoolExecutor
import m3_appx as m
csrf=json.loads(m.get('/api/session')[2])['csrf']; w=int(sys.argv[1]); rnd=random.Random(551203)
D={'rules-army-rules-1954':('Army Rule {}',187,14),'act-army-1950':('AA section {}',196,10),'regulations-army-1987-vol-1':('DSR para {}',550,12),'regulations-army-1987-vol-2':('para {} of the Defence Service Regulations',(551,1500),10),'act-armed-forces-tribunal-2007':('section {} of the AFT Act',43,6),'act-bnss-2023':('section {} BNSS 2023',531,8),'act-bns-2023':('BNS section {}',358,7),'act-bsa-2023':('section {} of the BSA',170,5),'act-ipc-1860':('section {} of the Indian Penal Code 1860',511,5),'act-air-force-1950':('section {} of the Air Force Act',191,4),'act-navy-1957':('Navy Act section {}',188,4),'rules-aft-practice-rules-2009':('rule {} of the AFT Practice Rules',34,4),'rules-aft-procedure-rules-2008':('rule {} of the Armed Forces Tribunal (Procedure) Rules 2008',45,3),'rules-entitlement-casualty-pensionary-awards-2008':('rule {} of the 2008 Entitlement Rules',14,4),'regulations-pension-army-part-ii-2008':('regulation {} of the Pension Regulations for the Army, Part II',105,4)}
F=['What does {} say?','Explain {} and when it applies.','{}','Please remind me of the wording of {} before the hearing tomorrow.'][w]
sq=lambda t:re.sub(r'\W','',(t or '').lower())
def prov(d,n):
    try: b=json.loads(m.op.open(m.B+f'/api/provision?doc={d}&number={n}',timeout=30).read()); return b if 'provision' in b else None
    except urllib.error.HTTPError: return None
A=[]
for d,(f,N,k) in D.items():
    a,b=N if isinstance(N,tuple) else (2,N); c=list(range(a,b)); rnd.shuffle(c); g=0
    for n in c:
        if g==k: break
        p=prov(d,n)
        if p: A.append((d,n,f.format(n),p)); g+=1
def ask(q):
    r=urllib.request.Request(m.B+'/api/research/ask',data=json.dumps({'question':q,'nonce':uuid.uuid4().hex}).encode(),headers={'Content-Type':'application/json','Accept':'application/json','X-CSRF-Token':csrf})
    return json.loads(m.op.open(r,timeout=100).read())
def one(a):
    d,n,x,p=a; q=F.format(x); q=q[0].upper()+q[1:]; r=ask(q); t=p['text'] if isinstance(p['text'],str) else '\n'.join(p['text']); k=sq(t)[:40]; E=[e for z in('evidence','further_provisions') for e in r.get(z) or []]
    s='none' if not E else 'FIRST' if E[0]['doc_id']==d and sq(((E[0].get('opening') or {}).get('text') or '')+E[0]['text']).startswith(k[:min(40,len(k))]) else 'shown later/inside' if any(e['doc_id']==d and k in sq(e['text']) for e in E) else 'MISSING'
    return d,n,s,bool(r.get('pack')),len(E),(E[0]['doc_id'][:30],E[0]['page'],E[0]['text'][:70],E[0].get('kind'),E[0].get('page_restricted')) if E else str(r.get('named_missing'))[:200],p.get('page_restricted_notice'),q
t0=time.time()
with ThreadPoolExecutor(4) as x: R=list(x.map(one,A))
json.dump(R,open(f'npB_{w}.json','w')); print(w,F,len(R),dict(collections.Counter(r[2] for r in R)),'packs',sum(r[3] for r in R),round(time.time()-t0),'s')
for r in R:
    if r[2]!='FIRST' or not r[3]: print('  ',r[0][:26],r[1],r[2],'pack',r[3],'of',r[4],r[5],'| restricted:',str(r[6])[:60])
