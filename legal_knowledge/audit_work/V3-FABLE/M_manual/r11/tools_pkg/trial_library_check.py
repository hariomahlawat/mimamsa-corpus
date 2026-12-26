import json,re,sys
from pathlib import Path
W=Path('<data>/exp-sites/prodq-p2'); A=W/'replies/full'; B=W/'replies/reference'
L=lambda p: json.loads(p.read_text(encoding='utf-8'))
def diff(a,b,p=''):
    if type(a)!=type(b): yield p; return
    if isinstance(a,dict):
        for k in sorted(set(a)|set(b)):
            if k not in a or k not in b: yield p+'/'+k+' (one side)'
            else: yield from diff(a[k],b[k],p+'/'+k)
    elif isinstance(a,list):
        if len(a)!=len(b): yield p+' length'
        for i,(x,y) in enumerate(zip(a,b)): yield from diff(x,y,p+'/*')
    elif a!=b: yield p
import collections
c=collections.Counter(); n=eq=nopack=empty=0
for f in sorted(B.glob('*.json')):
    n+=1; a,b=L(A/f.name),L(f); d=set(diff(a,b)); c.update(d)
    eq+= not {x for x in d if x.split('/')[1].split(' ')[0] not in('response_id','timings_ms','pack')}
    nopack+= not a.get('pack')
print('compared',n,'equal outside response_id, timings_ms, pack',eq,'without pack',nopack,'full',len(list(A.glob('*'))))
print('differing fields',dict(c)); print('top keys',list(a))
ph=L(W/'context.json')['phrases']; R=re.compile(r'[^\W_]+'); w=lambda t:' '+' '.join(x.lower() for x in R.findall(t))+' '
def st(x,k=''):
    if isinstance(x,str): yield k,x
    elif isinstance(x,dict):
        for q,v in x.items(): yield from st(v,k+'/'+q)
    elif isinstance(x,list):
        for v in x: yield from st(v,k)
ab={i:w(t) for i,t in ph['absent'].items()}; pr={i:w(t) for i,t in ph['present'].items()}
h=collections.Counter(); hp=set()
for f in A.glob('*.json'):
    for k,t in st(L(f)):
        t=w(t)
        for i,x in ab.items():
            if x in t: h[k]+=1
        for i,x in pr.items():
            if x in t: hp.add(i)
print('older phrases by field',dict(h),'| served phrases seen in replies',len(hp))
x=L(W/'context.json'); print({k:(v if not isinstance(v,(dict,list)) else type(v).__name__) for k,v in x.items() if 'pass' not in k.lower()})
print('ref site',x.get('reference_settings',{}).get('Mimamsa:Site'),'| ref vectors',x.get('reference_settings',{}).get('Mimamsa:Research:Agent:Meaning:VectorsSha256'),'| ref register',x.get('reference_settings',{}).get('Mimamsa:Quotation:RegisterSha256'))
print([k for k in x.get('reference_settings',{}) if 'ector' in k or 'Quot' in k])
