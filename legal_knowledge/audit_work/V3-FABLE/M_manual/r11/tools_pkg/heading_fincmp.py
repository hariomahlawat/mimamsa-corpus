"""fincmp.py: r7's stored answers against the final head of PR 237. Marks a4, a6, a7, a8, and every passage that is gone."""
import sys,json,re,os,glob,collections
sys.path[:0]=['<scratch>/fable-qual/r7','<scratch>/fable-qual/holdback19']
from hdcmp import got,HD,full,X,K
W=lambda s:re.sub(r'\s+',' ',s).strip(); LAW=('act','rules','regulations')
def pieces(e): return [(e['page'],e['text'])]+[((e[k].get('page') or e['page']),e[k]['text']) for k in('opening','rest') if e.get(k)]
def al(r): return [(l,e) for l in('evidence','further_provisions') for e in r.get(l) or []]
def pair(a,b,key=None,show=True):
    T=[collections.Counter(),collections.Counter()]; ch=longer=0; gone=new=[] ; gone=[];new=[];dup=[];L=[];lostp=[];gain=[];n=0
    for f in sorted(glob.glob(b+'/*.json')):
        i=os.path.basename(f)[:-5]
        if i.startswith('_'): continue
        if not os.path.exists(f'{a}/{i}.json'): print('  NO BASE',i); continue
        A,B=[json.load(open(f'{d}/{i}.json',encoding='utf-8')) for d in(a,b)]
        if not isinstance(B,dict) or 'evidence' not in B: print('  no evidence',i); continue
        if not B.get('pack') and A.get('pack'): print('  NO PACK',i)
        n+=1; k={tuple(x) for x in ((key or {}).get(i) or [])}
        for t,r in zip(T,(A,B)):
            t['main']+=len(got(r,'evidence')&k); t['any']+=len((got(r,'evidence')|got(r,'further_provisions'))&k); t['letters']+=sum(len(full(e)) for e in r['evidence']); t['passages']+=len(r['evidence'])
            t['bare']+=sum(bool(HD.match(full(e))) for _,e in al(r) if e['doc_type'] in LAW); t['withheld']+=sum((e['doc_id'],p) in X for _,e in al(r) for p,_ in pieces(e))
        if k:
            g=[got(r,'evidence')|got(r,'further_provisions') for r in(A,B)]; lostp+=[(i,*x) for x in (g[0]-g[1])&k]; gain+=[(i,*x) for x in (g[1]-g[0])&k]
        sg=lambda r:[(l,e['doc_id'],e['page'],full(e)) for l,e in al(r)]
        ch+=sg(A)!=sg(B)
        if len(B['evidence'])>len(A['evidence']): L.append((i,len(A['evidence']),len(B['evidence'])))
        tb=collections.defaultdict(str)
        for _,e in al(B):
            for p,t in pieces(e): tb[e['doc_id'],p]+=' ¦ '+W(t)
        ta=collections.defaultdict(str)
        for _,e in al(A):
            for p,t in pieces(e): ta[e['doc_id'],p]+=' ¦ '+W(t)
        gone+=[(i,e['ref'],e['doc_id'],p,W(t)) for _,e in al(A) for p,t in pieces(e) if W(t) not in tb[e['doc_id'],p]]
        new+=[(i,e['ref'],e['doc_id'],p,W(t)) for _,e in al(B) for p,t in pieces(e) if W(t) not in ta[e['doc_id'],p]]
        for nm,r in(('r7',A),('new',B)):
            s=[(e['ref'],e['doc_id'],p,W(t)) for _,e in al(r) for p,t in pieces(e)]
            dup+=[(nm,i,x[0],y[0],x[1],x[2]) for j,x in enumerate(s) for y in s[j+1:] if x[1:3]==y[1:3] and x[0]!=y[0] and (x[3] in y[3] or y[3] in x[3])]
    a4=100*(T[1]['letters']/max(1,T[0]['letters'])-1)
    print(f'{b}: {n} answers, changed {ch}, main list {a4:+.2f} % letters\n  r7  {dict(T[0])}\n  new {dict(T[1])}\n  needed lost {lostp} gained {gain}\n  longer {L}\n  twice {dup}\n  gone {len(gone)} new {len(new)}')
    if show:
        for h,z in(('-',gone),('+',new)):
            for x in z: print('  ',h,*x[:4],'|',x[4][:260],'...' if len(x[4])>260 else '')
    return n
if __name__=='__main__':
    a=sys.argv[1:]; s=sum(pair(x,y,K if '80' in y else None) for x,y in zip(a[::2],a[1::2])); print('answers in all',s)
