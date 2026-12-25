import json,collections,re,sys,random
exec(open('part1/lost.py',encoding='utf-8').read().split("O=[]")[0].replace("print(","(lambda *a:None)("))
U=collections.Counter(name(x).split('#')[0] for t in T.values() for q in t['queries'] for l in('words','meaning') for x in q['deep'][l]); print([u for u in U.most_common() if 'entitle' in u[0] or 'pension' in u[0]]); print('queries per question',collections.Counter(len(t['queries']) for t in T.values()))
e=[name(x) for t in T.values() for q in t['queries'] for x in q['deep']['words'] if 'entitle' in name(x)]; print(set(e)and sorted(set(e))[:12])
norm=lambda u:(u.split('#')[0],re.sub(r'^[a-z]*','',u.split('#')[1]).upper()) if '#' in u else (u,'')
inv={b.split('#')[0]:f for f,b in B.items()}
need={i:{(f,n.replace('-','').upper()) for f,n in map(tuple,k)} for i,k in K.items()}
def rank(t,ws,wm,wq,c=60,cap=300,mode='rrf',svc=True):
    s=collections.Counter()
    for j,q in enumerate(t['queries']):
        a=1 if j==0 else wq
        for l,w in(('words',ws),('meaning',wm)):
            for r,x in enumerate(q['deep'][l][:cap],1):
                u=norm(name(x)); v=a*w/(c+r)
                if mode=='max': s[u]=max(s[u],v)
                else: s[u]+=v
    return [u for u,_ in s.most_common()]
def score(fn,N):
    h=0
    for i,t in T.items():
        top={(inv.get(d),n) for d,n in fn(t)[:N]}; h+=len(need[i]&top)
    return h
for lab,a in(('words only',(1,0,1)),('meaning only',(0,1,1)),('both, all queries equal',(1,1,1)),('both, sentences half',(1,1,.5)),('both, whole question only',(1,1,0)),('meaning double',(1,2,1)),('meaning double, c=10',(1,2,1,10)),('both, c=10',(1,1,1,10)),('both, best single place',(1,1,1,60,300,'max'))):
    print(f'{lab:28}',{N:score(lambda t:rank(t,*a),N) for N in(5,7,10,15,20,30,50)})
law=[sum(1 for e in json.load(open(D+i+'.json',encoding='utf-8'))['evidence'] if e['doc_type']!='judgment') for i in T]; print('law passages per answer now',sum(law)/80,'needed',sum(map(len,need.values())))
sh=collections.Counter(); 
for i in T:
    r=json.load(open(D+i+'.json',encoding='utf-8'))
