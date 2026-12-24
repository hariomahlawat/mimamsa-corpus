"""usage: python -I build_cut.py <answers dir> <pack dir>"""
import json,random,sys,os,re
A,R=sys.argv[1:3]; os.makedirs(R,exist_ok=True); C1='SCRATCH/fable-qual/ce1/'
P=json.load(open(C1+'POINTS.json',encoding='utf-8')); T=json.load(open(C1+'TIERS.json')); Q=json.load(open('SCRATCH/cs-retrieval/a3check/qs.json',encoding='utf-8')); rnd=random.Random(24122618)
flow=lambda t:re.sub(r'(?<=[a-z,;])\n(?=[a-z])',' ',t).strip()
def text(e,with_):
    x=e['passage_end']; o=[f"{e['title']}, page {e['page']}"]+list(e.get('page_notices') or [])
    for k in ('opening',): 
        if e.get(k): o.append(flow(e[k]['text']))
    o.append(('… ' if e['starts_mid_sentence'] else '')+flow(e['text']))
    if e.get('rest'): o.append(flow(e['rest']['text']))
    end=' …' if e['ends_mid_sentence'] else ''
    if not with_: o[-1]+=end
    else:
        c=x['completes']; o+=[flow(p['text']) for p in c]
        if x['cut'] or (not c and end): o[-1]+=' …'
        for c in x['conditions']: o.append(f"[…] Later in {x['label']}, page {c[0]['page']}"); o+=[flow(p['text']) for p in c]
        if x['rest']: o.append(f"Read the rest of {x['label']} here"+('. It also names: '+', '.join(x['time_limits']) if x['time_limits'] else ''))
    if e.get('goes_on') and not (with_ and x['whole']): o.append(f"{e['goes_on']['label']} goes on after these words. Read all of it")
    return '\n'.join(o)
ids=[f'd{i:03d}' for i in range(40)]; sh=ids[:]; rnd.shuffle(sh); half={d:i%2 for i,d in enumerate(sh)}; files={(h,v):[] for h in(0,1) for v in(0,1)}; add={h:[] for h in(0,1)}; key={}; main=0
def new(): 
    while (u:=f'u{rnd.randrange(16**6):06x}') in key: pass
    return u
for d in ids:
    for e in json.load(open(f'{A}/{d}.json',encoding='utf-8'))['evidence']:
        main+=1; x=e.get('passage_end'); 
        if not x or not(x['completes'] or x['conditions']): continue
        s=rnd.randrange(2)
        for q,ver in enumerate('NW'): u=new(); key[u]={'d':d,'item':e['ref'],'ver':ver}; files[(half[d],(s+q)%2)].append((d,u,text(e,ver=='W')))
        for kind,t in ([('completes',' '.join(flow(p['text']) for p in x['completes']))] if x['completes'] else [])+[('condition',' '.join(flow(p['text']) for p in c)) for c in x['conditions']]:
            u=new(); key[u]={'d':d,'item':e['ref'],'ver':'A','kind':kind,'chars':len(t)}; add[1-half[d]].append((d,u,f"{e['title']}, {x['label'] or ''}: {t}"))
for (h,v),U in files.items():
    rnd.shuffle(U); X=[a for i,a in enumerate(add[h]) if i%2==v]; D=[]
    for d in sorted({x[0] for x in U+X}): D.append({'case':d,'question':Q[d],'points':[f"[{T[p['pid']]}] {p['text']}" for p in P[d] if T[p['pid']]!='supplementary'],'passages':[{'unit':u,'as_shown':t} for e,u,t in U if e==d],'extracts':[{'unit':u,'text':t} for e,u,t in X if e==d]})
    s=json.dumps({'cases':D},ensure_ascii=False,indent=1); open(f'{R}/pack_{h}{v}.json','w',encoding='utf-8').write(s); print(h,v,'passages',len(U),'extracts',len(X),'chars',len(s))
    assert len({(key[u]['d'],key[u]['item']) for _,u,_ in U})==len(U)
json.dump(key,open(f'{R}/KEY_SEALED.json','w')); print('main passages',main,'changed',sum(k['ver']=='N' for k in key.values()),'added texts',sum(k['ver']=='A' for k in key.values()))
for r in 'ab':
    for h in '01':
        for v in '01': open(f'{R}/prompt_{r}{h}{v}.txt','w',encoding='utf-8').write(open('SCRATCH/fable-qual/cut_read/PROMPT.txt',encoding='utf-8').read().replace('PACK',f'{R}/pack_{h}{v}.json').replace('OUT',f'{R}/j_{r}{h}{v}.json'))
