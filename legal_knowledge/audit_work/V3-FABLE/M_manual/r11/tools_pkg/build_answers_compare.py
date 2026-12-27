import json,glob,os,sys
A,B=sys.argv[1:3]; drop={'response_id','timings_ms','pack','_svc','_q'}
n=same=0;pk=0;diff=[]
def d(x,y,p=''):
    if type(x)!=type(y): return [(p,x,y)]
    if isinstance(x,dict): return [t for k in sorted(set(x)|set(y)) for t in (d(x[k],y[k],p+'.'+k) if k in x and k in y else [(p+'.'+k,x.get(k,'—'),y.get(k,'—'))])]
    if isinstance(x,list):
        if len(x)!=len(y): return [(p+'[len]',len(x),len(y))]
        return [t for i,(a,b) in enumerate(zip(x,y)) for t in d(a,b,f'{p}[{i}]')]
    return [] if x==y else [(p,x,y)]
for f in sorted(glob.glob(B+'/f*/*.json')):
    r=os.path.relpath(f,B)
    if os.path.basename(f)[0]=='_': continue
    g=os.path.join(A,r); 
    if not os.path.exists(g): print('no r8',r); continue
    a,b=[{k:v for k,v in json.load(open(q,encoding='utf-8')).items()} for q in (g,f)]
    pk+=bool(b.get('pack')); n+=1; a={k:v for k,v in a.items() if k not in drop}; b={k:v for k,v in b.items() if k not in drop}
    t=d(a,b)
    if t: diff.append((r,t))
    else: same+=1
print('answers',n,'same in every field',same,'with pack',pk)
for r,t in diff:
    print('DIFF',r.replace('\\','/'),len(t))
    for p,x,y in t[:14]: print('   ',p,'|',str(x)[:150],'->',str(y)[:150])
