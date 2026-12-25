import json,glob,collections
C=collections.Counter(); ex={}; V={'response_id','pack','pack_id','issued','elapsed','timing','timings','ms','request_id','expires','at','nonce'}
def d(a,b,p):
    if isinstance(a,dict) and isinstance(b,dict): [d(a.get(k),b.get(k),p+'/'+k) for k in a.keys()|b.keys() if k not in V]
    elif isinstance(a,list) and isinstance(b,list) and len(a)==len(b): [d(x,y,p+'[]') for x,y in zip(a,b)]
    elif a!=b: C[p]+=1; ex.setdefault(p,(str(a)[:150],str(b)[:150]))
n=same=pk=0
for g in sorted(glob.glob('<scratch>/answers_before/[disap]*.json')):
    a=json.load(open(g,encoding='utf-8')); b=json.load(open(g.replace('answers_before','answers_after'),encoding='utf-8')); k=sum(C.values()); d(a,b,''); n+=1; same+=sum(C.values())==k; pk+=bool(b.get('pack'))
print(n,'answers, identical apart from ids and times:',same,'| pack on',pk); [print(v,p,ex[p]) for p,v in C.most_common(12)]
