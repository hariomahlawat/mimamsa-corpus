exec(open('part1/fuse.py',encoding='utf-8').read().split("for lab,a in(")[0].replace("print(","(lambda *a:None)("))
import builtins; P_=builtins.print
P_([u for u in U.most_common()][:40])
res={}; oth=collections.Counter()
base={}; n={}
for i in T:
    r=json.load(open(D+i+'.json',encoding='utf-8')); L=[e for e in r['evidence'] if e['doc_type']!='judgment']
    base[i]={(f,m.replace('-','').upper()) for f,m in set().union(*[shown(e['doc_id'],p,t,notes=False) or set() for e in L for p,t in parts(e)])}&need[i]
    n[i]=len({(e['doc_id'],e.get('page'),e['text'][:60]) for e in L if e['doc_id'] in U}); oth.update(e['doc_id'] for e in L if e['doc_id'] not in U)
def run(a,k=None):
    o={}
    for i,t in T.items(): o[i]=need[i]&{(inv.get(d),m) for d,m in rank(t,*a)[:(n[i] if k is None else k)]}
    return o
rnd=random.Random(1); ids=list(T)
P_('now',sum(map(len,base.values())),'law passages',sum(n.values()))
for lab,a in(('equal',(1,1,1)),('half',(1,1,.5)),('whole only',(1,1,0)),('meaning double',(1,2,1)),('meaning only',(0,1,1))):
    o=run(a); g=sum(len(o[i]-base[i]) for i in ids); l=sum(len(base[i]-o[i]) for i in ids); df=[len(o[i])-len(base[i]) for i in ids]
    b=sorted(sum(rnd.choices(df,k=80)) for _ in range(4000)); P_(f'{lab:15}',sum(map(len,o.values())),'gained',g,'lost',l,'95% of difference',b[100],b[3899],{ar:(sum(len(base[i]) for i in ids if i[0]==ar),sum(len(o[i]) for i in ids if i[0]==ar)) for ar in 'dsapi'})
P_('either',sum(len(o[i]|base[i]) for i in ids))
P_('other books',oth.most_common(12)); w=collections.Counter(collections.Counter(e['doc_id'] for e in json.load(open(D+i+'.json',encoding='utf-8'))['evidence'] if e['doc_id'] in U).most_common(1)[0][1] for i in T); P_('most passages of one book in an answer',w)
