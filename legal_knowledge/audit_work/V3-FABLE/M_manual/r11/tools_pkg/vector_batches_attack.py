from vector_batches import *
print('batch sizes',{s:sum(len(x)==s for x in K) for s in {len(x) for x in K}},'stored but not in the list',len(set(V)-set(k for y in K for k in y)))
random.seed(20261225); J=random.sample([j for j in range(len(K)) if len(K[j])==16],4)
for j in J:
    o=emb(T[j]); st=np.array([V[k] for k in K[j]]); m=np.abs(o-st).max(1); print(j,'len',max(len(enc(t)) for t in T[j]),'own v stored max %.6f'%m.max(),'identical rows',int((o==st).all(1).sum()),flush=True)
allT=[t for y in T for t in y]; longs=[t for t in allT if len(enc(t))>=250][:200]
COMP={'other library texts':lambda:random.sample(allT,15),'long library texts':lambda:random.sample(longs,15),'one letter repeated':lambda:['a '*300]*15,'signs':lambda:['§¶†‡ '*80]*15,'Chinese':lambda:['的是不了在人有我他这 '*40]*15,'emoji':lambda:['😀🔥 '*100]*15,'numbers':lambda:['9999999999 '*60]*15,'empty':lambda:['']*15}
tg=[(j,0) for j in J[:3]]; single={x:emb([T[x[0]][x[1]]])[0] for x in tg}
for name,f in COMP.items():
    r=[]
    for x in tg:
        o=emb([T[x[0]][x[1]]]+f())[0]; r.append((float(np.abs(o-V[K[x[0]][x[1]]]).max()),float(o@V[K[x[0]][x[1]]]),float(o@single[x])))
    print(f'{name:22s} max diff to stored',' '.join('%.3f'%y[0] for y in r),'| cos to stored',' '.join('%.3f'%y[1] for y in r),'| cos to alone',' '.join('%.3f'%y[2] for y in r),flush=True)
print('stored v alone cos',' '.join('%.3f'%float(single[x]@V[K[x[0]][x[1]]]) for x in tg))
