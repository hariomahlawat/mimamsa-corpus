"""Readability of every page: share of words of 3+ letters that are common English words; Devanagari share. Usage: scan.py <part> <of>"""
import json,re,sys,glob,collections,os
G=glob.glob('<data>/exp-sites/r11-site-exp18g/site/generations/*/')[0]; D={}
for l in open(G+'records/derived_text.jsonl',encoding='utf-8'):
    r=json.loads(l); D.setdefault((r['doc_id'],r['text_sha256']),r)
K=sorted(D); W=re.compile(r'[A-Za-z]{3,}'); DEV=re.compile(r'[\u0900-\u097F]')
if sys.argv[1]=='vocab':
    df=collections.Counter(); n=0
    for d,k in K[::9]:
        t=open(G+'derived/'+k+'.txt',encoding='utf-8').read(); df.update(set(w.lower() for w in W.findall(t))); n+=1
    v=[w for w,c in df.items() if c>=8]; json.dump(v,open('lang/vocab.json','w')); print('docs',len(K),'sample',n,'vocab',len(v)); sys.exit()
V=set(json.load(open('lang/vocab.json'))); i,n=int(sys.argv[1]),int(sys.argv[2]); out=open(f'lang/p{i}.tsv','w',encoding='utf-8'); c=0
for d,k in K[i::n]:
    t=open(G+'derived/'+k+'.txt',encoding='utf-8').read(); q=re.split(r'\[\[page (\d+)\]\]',t)
    for p,x in zip(q[1::2],q[2::2]):
        w=W.findall(x); g=sum(z.lower() in V for z in w); vis=len(re.sub(r'\s','',x)); short=len(re.findall(r'(?<![A-Za-z])[A-Za-z]{1,2}(?![A-Za-z])',x)); out.write(f'{d}\t{p}\t{len(w)}\t{g}\t{len(DEV.findall(x))}\t{vis}\t{short}\n'); c+=1
print(i,'pages',c)
