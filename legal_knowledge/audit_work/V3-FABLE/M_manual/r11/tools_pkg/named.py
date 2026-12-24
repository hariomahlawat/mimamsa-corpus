"""A question that names one provision: does any quoted passage carry its opening words?"""
import json,re,sys,random,urllib.request,urllib.error; from concurrent.futures import ThreadPoolExecutor
import m3_appx as m
src=open('holdback19/sv_ask.py',encoding='utf-8').read(); U=re.search(r"['\"](/api/[a-z/_-]*)['\"]",src); print('route',U and U[1])
random.seed(7)
D={'rules-army-rules-1954':('rule {} of the Army Rules 1954',187,14),'act-army-1950':('section {} of the Army Act 1950',196,10),'regulations-army-1987-vol-1':('paragraph {} of the Regulations for the Army',500,14),'act-armed-forces-tribunal-2007':('section {} of the Armed Forces Tribunal Act 2007',43,8),'act-bnss-2023':('section {} of the BNSS 2023',531,8)}
A=[(d,n,'What does '+f.format(n)+' say?') for d,(f,N,k) in D.items() for n in sorted(random.sample(range(2,N),k))]
sq=lambda t:re.sub(r'\W','',t.lower())
def one(a):
    d,n,q=a
    try: b=json.loads(m.op.open(m.B+f'/api/provision?doc={d}&number={n}',timeout=30).read())
    except urllib.error.HTTPError: return d,n,'not a held number',None
    t=b['text'] if isinstance(b['text'],str) else '\n'.join(b['text']); key=sq(t)[:40]
    r=json.loads(m.op.open(urllib.request.Request(m.B+ROUTE,data=json.dumps(BODY(q)).encode(),headers={'Content-Type':'application/json'}),timeout=60).read())
    E=[e for k in('evidence','further_provisions') for e in r.get(k) or []]; S=[sq(' '.join([(e.get('opening') or {}).get('text',''),e['text'],(e.get('rest') or {}).get('text','')])) for e in E]
    hit=[i+1 for i,s in enumerate(S) if key in s or key[6:36] in s]; fold=any(key[6:36] in sq(' '.join(p['text'] for p in (e.get('provision_rest') or {}).get('parts',[]))) for e in E)
    lab=[e['page'] for e in E if e['doc_id']==d and any(v['link'].endswith('/'+str(n)) for v in e.get('provisions') or [])]
    return d,n,('first' if hit[:1]==[1] else 'later' if hit else 'fold' if fold else 'MISSING'),(b['page'],lab,len(E))
import uuid,collections
csrf=json.loads(m.get('/api/session')[2])['csrf']; BODY=lambda q:{'question':q,'nonce':uuid.uuid4().hex}; ROUTE='/api/research/ask'
_R=urllib.request.Request
class RQ(_R):
    def __init__(s,u,data=None,headers={}): super().__init__(u,data=data,headers={**headers,'Accept':'application/json','X-CSRF-Token':csrf})
urllib.request.Request=RQ
with ThreadPoolExecutor(3) as x: R=list(x.map(one,A))
C=collections.defaultdict(collections.Counter)
for d,n,s,i in R: C[d][s]+=1
for d in C: print(d,dict(C[d]))
for d,n,s,i in R:
    if s in('MISSING','fold','later'): print(d[:24],n,s,'prints on p',i[0],'passages labelled with it',i[1],'of',i[2])
