"""What is shown for a named provision (opening+text+rest) against the printed pages: nothing of the next provision, and nothing of its own missing. Own page text, own heading pattern."""
import sys,re; SEED=int(sys.argv[1]); sys.argv=['x','2']; s=open('npB.py',encoding='utf-8').read(); exec(s.split('A=[]')[0].replace('551203',str(SEED))); exec(s[s.index('def ask'):s.index('def one')])
sys.path.insert(0,'trunc'); from wrongprov2 import pages,S
cp={}; [cp.setdefault(k[0],k[1]) for k in S if isinstance(k,tuple)]
D={d:(f,N,k*4) for d,(f,N,k) in D.items() if d!='rules-aft-procedure-rules-2008'}; D['rules-army-rules-1954']=('Army Rule {}',187,120); D['regulations-army-1987-vol-1']=(D['regulations-army-1987-vol-1'][0],550,60)
def get(a):
    d,n,x=a; p=prov(d,n); 
    if not p: return None
    r=ask(x); E=r.get('evidence') or []
    return (d,n,p,E[0] if E else None)
A=[]
for d,(f,N,k) in D.items():
    a,b=N if isinstance(N,tuple) else (2,N); c=list(range(a,b)); rnd.shuffle(c); A+=[(d,n,f.format(n)) for n in c[:k]]
with ThreadPoolExecutor(4) as x: R=[r for r in x.map(get,A) if r]
C=collections.Counter(); out=[]
hd=lambda k:re.compile(r'(?m)^[^\w\n]{0,4}(?:\d{1,2}\[)?\s?'+str(k)+r'\s?[.\]]\s*[—–-]*\s*(?:\n\s*)?[A-Z“"\[(]')
for d,n,p,e in R:
    C['asked']+=1
    if not e or e['doc_id']!=d or not hd(n).search(e['text'][:40]+'\nX'): C['first is not it']+=1; out.append((d[:22],n,'NOT FIRST',(e or {}).get('text','')[:50])); continue
    rest=e.get('rest') or {}; rt=rest.get('text') or ''
    if rt: C['with rest']+=1
    P=pages(d,cp[d]); nx=[k for k in range(n+1,n+5) for m in [hd(k).search(rt)] if m]; nt=[k for k in range(n+1,n+3) if hd(k).search(e['text'][5:])]
    if nx: C['NEXT IN REST']+=1; out.append((d[:22],n,'next in rest',nx,rt[-160:]))
    if nt: C['next in text']+=1; out.append((d[:22],n,'next in text',nt,e['text'][-120:]))
    own=p['text'] if isinstance(p['text'],str) else '\n'.join(p['text']); f=[q['text'] for q in (e.get('provision_rest') or {}).get('parts',[])]
    w=lambda t:re.findall(r'[a-z]{3,}',t.lower()); sh=w(e['text']+' '+rt+' '+' '.join(f)); ow=w(own); miss=len(ow)-sum((collections.Counter(ow)&collections.Counter(sh)).values())
    if miss>6 and not(e.get('goes_on') or (e.get('provision_rest') or {}).get('more')): C['OWN WORDS MISSING, NOT SAID']+=1; out.append((d[:22],n,'missing words',miss,'of',len(ow),own[-110:]))
    elif miss>6: C['more said']+=1
    extra=len(w(rt))-sum((collections.Counter(w(rt))&collections.Counter(ow)).values())
    if rt and extra>4: C['REST HAS OTHER WORDS']+=1; out.append((d[:22],n,'extra in rest',extra,rt[-160:]))
    if rt and rt.strip() and rt.strip().split('\n')[-1].isupper(): C['rest ends in capitals']+=1; out.append((d[:22],n,'capitals',rt[-90:]))
print(dict(C)); [print(o) for o in out[:45]]
