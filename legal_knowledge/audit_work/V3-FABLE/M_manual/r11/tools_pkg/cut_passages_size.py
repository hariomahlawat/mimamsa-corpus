"""How often a statute passage is cut inside its provision, what is lost, and what completing it would cost. Used sets only."""
import sys,json,glob,re,statistics as st,collections
sys.path.insert(0,__import__('os').environ['PROVS']); from provs import *
Q=re.compile(r"provided (?:further |also )?that|\bunless\b|\bexcept\b|\bexception|shall not|will not|may not|no (?:person|officer|appeal|such)|within (?:a period of )?(?:\w+[- ]){1,3}(?:days|months|years|hours)|(?:days|months|years|hours) (?:from|of|after)|not (?:exceed|later|less|more)|subject to|\bonly if\b",re.I)
def run(files):
    C=collections.Counter(); rem=[]; ch=[]; add={k:[] for k in ('all','all<=600','all<=1200','limits<=500')}
    for g in files:
        r=json.load(open(g,encoding='utf-8')); m=0; a=collections.Counter()
        for e in r.get('evidence') or []:
            m+=len(e['text']); C['main']+=1; f=DOC.get(e['doc_id'])
            if not f: C['not in the five prints']+=1; continue
            S,T,off,W,ix=load(f); t=re.findall(r'[A-Za-z0-9]+',(e['rest']['text'] if e.get('rest') else e['text']))[-12:]
            if len(t)<6: continue
            x=re.compile(r'[^A-Za-z0-9]+'.join(map(re.escape,t))).search(T,off.get(e['page'],0)); 
            if not x: C['not placed']+=1; continue
            end=x.end(); n=[k for k in S if S[k][0]<=end-3<S[k][1]]
            if not n: continue
            oe=own_end(f,n[0]); 
            if end>oe: C['in the notes']+=1; continue
            left=T[end:oe]; C['placed']+=1
            if len(re.findall('[a-z]{2,}',left))<6: C['complete']+=1; continue
            C['cut']+=1; rem.append(len(left)); s=[z for z in re.split(r'(?<=[.;:])\s+(?=[(A-Z])|\n\n',left) if Q.search(z)]; C['cut, limiting words lost']+=bool(s); L=sum(map(len,s))
            if s: C['...lost words within 600']+=(max(left.find(z)+len(z) for z in s)<=600); C['...limit sentences <=500']+=L<=500
            a['all']+=len(left); a['all<=600']+=len(left) if len(left)<=600 else 0; a['all<=1200']+=len(left) if len(left)<=1200 else 0; a['limits<=500']+=L if L<=500 else 0
        ch.append(m); [add[k].append((m+a[k])/m) for k in add]
    print(dict(C)); q=sorted(rem); print('left over chars: quartiles',q[len(q)//4],q[len(q)//2],q[3*len(q)//4],'| main list median',st.median(ch)); print('main-list growth, median and worst tenth:',{k:(round(st.median(v),2),round(sorted(v)[int(.9*len(v))],2)) for k,v in add.items()})
for n,g in (('Y','SETS/holdback16/out_CONTROL/Y*.json'),('SV1 current vectors','SETS/holdback19/out_B/[disap]*.json'),('SV1 replacement','SETS/holdback19/out_S/[disap]*.json')): print('\n==',n); run(sorted(glob.glob(g)))
