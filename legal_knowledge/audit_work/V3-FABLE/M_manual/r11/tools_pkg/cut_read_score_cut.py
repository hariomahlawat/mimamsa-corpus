"""usage: python -I score_cut.py <pack dir>"""
import json,sys,collections
R=sys.argv[1]; K=json.load(open(R+'/KEY_SEALED.json')); J={r:{x['unit']:x for h in '01' for v in '01' for x in json.load(open(f'{R}/j_{r}{h}{v}.json',encoding='utf-8'))} for r in 'ab'}
assert all(set(J[r])==set(K) for r in 'ab'),[(len(J[r]),len(K)) for r in 'ab']
U=collections.defaultdict(dict); [U[(k['d'],k['item'])].__setitem__(k['ver'],u) for u,k in K.items() if k['ver'] in 'NW']; V=list(U.values())
m=lambda u,r,c=None:J[r][u]['misleads'] and (c is None or J[r][u]['cause']==c)
c={(ver,w,cause):sum(f(m(v[ver],r,cause) for r in 'ab') for v in V) for ver in 'NW' for w,f in(('either',any),('both',all)) for cause in(None,'limit')}
[print(k,n) for k,n in c.items()]
a,b=c['N','either','limit'],c['W','either','limit']; print('MARK 1 at least halved:','TOO FEW' if a<2 else 'met' if 2*b<=a else 'NOT MET',a,'->',b)
new=[v for v in V if all(m(v['W'],r) for r in 'ab') and not all(m(v['N'],r) for r in 'ab')]; print('MARK 2 newly misleading to both:','met' if not new else 'NOT MET',len(new)); [print('  ',K[v['W']]['d'],K[v['W']]['item'],[(J[r][v['W']]['cause'],J[r][v['W']]['why']) for r in 'ab'],'without:',[J[r][v['N']]['misleads'] for r in 'ab']) for v in new]
A=[u for u,k in K.items() if k['ver']=='A']; n=sum(all(J[r][u]['bears'] for r in 'ab') for u in A); print('MARK 3 added texts that bear, both readers:','met' if 2*n>=len(A) else 'NOT MET',n,'of',len(A),{k:(sum(all(J[r][u]['bears'] for r in 'ab') for u in A if K[u]['kind']==k),sum(K[u]['kind']==k for u in A)) for k in('completes','condition')},'by reader',{r:sum(J[r][u]['bears'] for u in A) for r in 'ab'})
P=[u for u in K if K[u]['ver'] in 'NW']; print('agree: misleads',sum(J['a'][u]['misleads']==J['b'][u]['misleads'] for u in P),'of',len(P),'| bears',sum(J['a'][u]['bears']==J['b'][u]['bears'] for u in A),'of',len(A))
