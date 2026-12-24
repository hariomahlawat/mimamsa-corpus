import json,glob,re,collections,random
G=glob.glob(__import__('os').environ['SITE']+'/generations/*/')[0]; O={json.loads(l)['d']:json.loads(l) for f in glob.glob('o_?.jsonl') for l in open(f,encoding='utf-8')}
R=collections.defaultdict(set); [R[x['doc_id']].add(x['page']) for x in json.load(open(__import__('os').environ['REGISTER'],encoding='utf-8'))['entries']]
T={}; Y={}
for l in open(G+'records/documents.jsonl',encoding='utf-8'): r=json.loads(l); T[r['doc_id']]=r.get('doc_type') or (r.get('metadata') or {}).get('doc_type')
H={}; Q={}
for l in open(G+'records/derived_text.jsonl',encoding='utf-8'): r=json.loads(l); H[r['doc_id']]=r['text_sha256']; Q[r['doc_id']]=r['quoting_permitted']
def pg(d):
    t=open(G+'derived/'+H[d]+'.txt',encoding='utf-8').read(); return {int(a):b for a,b in re.findall(r'\[\[page (\d+)\]\]\n?(.*?)(?=\[\[page \d+\]\]|\Z)',t,re.S)}
W=lambda t:re.findall(r"(?<![A-Za-z'])[a-z]{3,}(?![A-Za-z'])",re.sub(r'([a-z])-\s*\n\s*([a-z])',r'\1\2',t))
clean=[d for d,o in O.items() if not o['scan'] and o['n']>2]; r=random.Random(3); r.shuffle(clean); df=collections.Counter()
for d in clean[:1800]: df.update({w for t in pg(d).values() for w in W(t)})
V={w for w,n in df.items() if n>=3}; print('vocabulary',len(V))
def rate(t): w=W(t); return len(w),sum(x not in V for x in w)/max(1,len(w))
base=[rate(t)[1] for d in clean[1800:2000] for t in pg(d).values() if len(W(t))>60]; base.sort(); print('clean pages, unknown share: median %.3f 95th %.3f'%(base[len(base)//2],base[int(.95*len(base))]),len(base))
out=[]
for d,o in O.items():
    if not o['scan']: continue
    P=pg(d)
    for p in o['scan']:
        n,u=rate(P.get(p,'')); out.append((d,p,T.get(d),p in R[d],bool(Q[d]),n,round(u,4)))
json.dump(out,open('garble.json','w')); C=collections.defaultdict(collections.Counter)
for d,p,t,reg,q,n,u in out: C[t]['pages']+=1; C[t]['transcribed']+=reg; b='few words' if n<=60 else '<2%' if u<.02 else '2-5%' if u<.05 else '5-10%' if u<.1 else '>10%'; C[t]['left '+b]+=(not reg); C[t]['doc quoting on']+=(q and not reg)
for t,c in C.items(): print(t,dict(c))
A=collections.defaultdict(list); [A[d].append(u) for d,p,t,reg,q,n,u in out if not reg and n>60]
print('worst documents'); [print(f'{sum(v)/len(v):.3f}',len(v),T[d],d[:85]) for d,v in sorted(A.items(),key=lambda x:-sum(x[1])/len(x[1]))[:16]]
print('statutes'); [print(f'{sum(v)/len(v):.3f}',len(v),d[:85]) for d,v in A.items() if T[d] in('act','rules','regulations')]
