import json,glob,os,re,collections,itertools
S=[('b7_80','pr237/f80','r8/f80'),('svc2/n_r7','pr237/f18','r8/f18'),('svc2/s_r7','pr237/f48','r8/f48'),('b7_wh','pr237/f_wh','r8/f_wh')]+[('b7_nc_'+x,'pr237/f_nc_'+x,'r8/f_nc_'+x) for x in 'case ctl fc fn g_long g_num g_small h_and h_far h_num k_com k_non'.split()]
J=lambda p:json.load(open(p,encoding='utf-8')); V={'response_id','timings_ms','pack'}
def df(a,b,p=''):
    if type(a)!=type(b): yield p,a,b
    elif isinstance(a,dict):
        for k in set(a)|set(b): yield from df(a.get(k),b.get(k),p+'/'+k)
    elif isinstance(a,list):
        if len(a)!=len(b): yield p+' len',len(a),len(b)
        for i,(x,y) in enumerate(zip(a,b)): yield from df(x,y,p+'/'+str(i))
    elif a!=b: yield p,a,b
W=lambda t:[x.lower() for x in re.findall(r'\w+',t)]
def rep(r):
    out=set(); q=[(e['ref'],e['doc_id'],(e[k].get('page') if k!='text' else 0) or e['page'],set(zip(*(W(e['text'] if k=='text' else e[k]['text'] )[i:] for i in range(12))))) for l in('evidence','further_provisions') for e in r.get(l) or [] for k in('text','opening','rest') if k=='text' or e.get(k)]
    for x,y in itertools.combinations(q,2):
        if x[1:3]==y[1:3] and x[3]&y[3]: out.add((x[1],x[2],len(x[3]&y[3])))
    return out
tot=collections.Counter(); ch=0; nopack=0
for a,b,c in S:
    for f in sorted(glob.glob(c+'/*.json')):
        n=os.path.basename(f)
        if n[0]=='_': continue
        A,B,C=J(a+'/'+n),J(b+'/'+n),J(f); nopack+=not C.get('pack')
        d=[x for x in df({k:v for k,v in B.items() if k not in V},{k:v for k,v in C.items() if k not in V})]
        if d: ch+=1; print(c,n,'|',[(p,str(x)[:50],str(y)[:50]) for p,x,y in d][:7])
        ra,rc=rep(A),rep(C); tot['r7']+=len(ra); tot['r8']+=len(rc)
        if rc-ra: print('   REPEATED NEW',c,n,rc-ra)
print('changed against the tested repair',ch,'no pack',nopack,'answers pairs with 12 words twice',dict(tot))
