"""ident.py <new build> <old build>: every file against SHA256SUMS; which data files and settings differ."""
import sys,hashlib,json,os,time
from concurrent.futures import ThreadPoolExecutor
def sums(b): return {l.split(None,1)[1].strip().lstrip('*').replace('\\','/'):l.split()[0].lower() for l in open(b+'/SHA256SUMS',encoding='utf-8-sig').read().splitlines() if l.strip()}
def h(p):
    m=hashlib.sha256()
    with open(p,'rb') as f:
        while x:=f.read(1<<22): m.update(x)
    return m.hexdigest()
n,o=sys.argv[1:3]; t=time.time(); N,O=sums(n),sums(o)
with ThreadPoolExecutor(3) as ex: R=dict(zip(N,ex.map(lambda f:h(n+'/'+f) if os.path.exists(n+'/'+f) else None,N)))
bad=[f for f in N if R[f]!=N[f]]; disk={os.path.relpath(os.path.join(d,f),n).replace('\\','/') for d,_,F in os.walk(n) for f in F}
print('files',len(N),'bad',bad,'unlisted',sorted(disk-set(N))[:9]); print('SHA256SUMS itself',h(n+'/SHA256SUMS'))
data=lambda s:{f:x for f,x in s.items() if not f.startswith('app/')}
a,b=data(N),data(O); print('data files',len(a),'changed',[f for f in a if f in b and a[f]!=b[f]],'new',sorted(set(a)-set(b)),'gone',sorted(set(b)-set(a)))
J=lambda b:json.load(open(b+'/build.json',encoding='utf-8-sig')); x,y=J(n),J(o)
for k in sorted(set(x)|set(y)):
    if k!='settings' and x.get(k)!=y.get(k): print('build.json',k,str(y.get(k))[:110],'->',str(x.get(k))[:110])
for k in sorted(set(x['settings'])|set(y['settings'])):
    if x['settings'].get(k)!=y['settings'].get(k): print('setting',k,'|',y['settings'].get(k),'->',x['settings'].get(k))
print('seconds',round(time.time()-t))
