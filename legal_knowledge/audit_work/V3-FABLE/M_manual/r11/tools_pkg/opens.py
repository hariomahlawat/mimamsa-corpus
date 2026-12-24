"""Mark 1 and 9: every provision of my own list asked by number; the opened text must begin with that number and the printed heading, on a page that prints it."""
import json,re,sys,urllib.error,collections; sys.path.insert(0,'trunc'); from wrongprov2 import pages,S
from concurrent.futures import ThreadPoolExecutor
import m3_appx as m
O=json.load(open('split_oracle.json')); O['rules-the-army-and-air-force-disposal-of-private-property-rules-1953']={'whole':34,'lettered_in_body':[]}
O['rules-entitlement-casualty-pensionary-awards-2008']={'whole':14,'lettered_in_body':[]}
cp={}; [cp.setdefault(k[0],k[1]) for k in S if isinstance(k,tuple)]
def g(a):
    d,n=a
    try: r=m.op.open(m.B+f'/api/provision?doc={d}&number={n}',timeout=30); return a,json.loads(r.read())
    except urllib.error.HTTPError as e: return a,json.loads(e.read() or b'{}')
ask=[(d,n) for d,o in O.items() for n in list(map(str,range(1,o['whole']+1)))+o['lettered_in_body']+(['105I','265I'] if 'crpc' in d else [])]
with ThreadPoolExecutor(4) as x: R=list(x.map(g,ask))
C=collections.defaultdict(collections.Counter); bad=[]; T={}
sq=lambda t:re.sub(r'\W','',t.lower())
for (d,n),b in R:
    if 'provision' not in b: C[d]['NOT OPEN']+=1; bad.append((d[:28],n,b.get('state'),b.get('page'))); continue
    C[d]['opens']+=1; t=b['text'] if isinstance(b['text'],str) else '\n'.join(map(str,b['text'])); T[d,n]=t
    if not re.match(r'^[^A-Za-z0-9]{0,6}(?:\d{1,2}\[)?\W{0,3}\d{0,1}'+n+r'(?![0-9])',t.strip()): bad.append((d[:28],n,'starts otherwise',t[:70])); C[d]['starts otherwise']+=1
    P=pages(d,cp[d]).get(b['page'],''); C[d]['opening words on named page']+= sq(t[:60]) in sq(P) or sq(t[:35]) in sq(P)
    st=b.get('status') or {}; C[d]['status '+str(st.get('code'))]+=1; C[d]['date note']+= 'not verified' in json.dumps([st,b.get('source_notices')]) and bool(re.search(r'(?i)date|amend',json.dumps([st,b.get('source_notices')])))
for d in C: print(d,dict(C[d]))
print(len(bad)); [print(x) for x in bad[:40]]
json.dump({f'{d}|{n}':t for (d,n),t in T.items()},open('split_texts.json','w',encoding='utf-8'))
