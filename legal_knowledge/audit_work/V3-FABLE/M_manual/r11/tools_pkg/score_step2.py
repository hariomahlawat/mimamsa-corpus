"""Step 2 of search candidate A: critical provisions shown. Key = named by writer AND marker. Shown = a passage of a held copy shares 60 letters in a row with the provision, or carries its label."""
import json,re,collections
FAM={'army_act':['act-army-1950'],'army_rules':['rules-army-rules-1954'],'regs_vol1':['regulations-army-1987-vol-1'],'regs_vol2':['regulations-army-1987-vol-2'],'aft_act':['act-armed-forces-tribunal-2007'],'entitlement_rules_2008':['rules-entitlement-casualty-pensionary-awards-2008'],'crpc_1973':['act-crpc-1973-consolidated','act-crpc-1973'],'evidence_act_1872':['act-evidence-1872'],'bnss_2023':['act-bnss-2023'],'bsa_2023':['act-bsa-2023']}
OLD={'act-crpc-1973-consolidated','act-crpc-1973','act-evidence-1872'}
sq=lambda t:re.sub(r'\W','',(t or '').lower()); num=lambda s:re.sub(r'^\D*','',str(s)).upper().split('(')[0].strip().rstrip('.')
U=collections.defaultdict(str)
for l in open('<scratch>/calib/units_candA_v3.jsonl',encoding='utf-8'): u=json.loads(l); U[u['doc'],num(u['n'])]+=sq(u['text'])+'|'
L=lambda f:json.load(open(f,encoding='utf-8')); key={}; wa=mb=0
for x in 'on':
    M={m['id']:m for m in L(f'm_{x}.json')}
    for w in L(f'w_{x}.json'):
        a={(c['file'].replace('.txt',''),num(c['number'])) for c in w['critical']}; b={(c['file'].replace('.txt',''),num(c['number'])) for c in M[w['id']]['critical']}; wa+=len(a); mb+=len(b); key[w['id']]=sorted(a&b)
print('writer',wa,'marker',mb,'both',sum(map(len,key.values())),{x:sum(len(v) for k,v in key.items() if k[0]==x) for x in 'on'},'questions without a key',[k for k,v in key.items() if not v])
print('no unit text for',[(k,c) for k,v in key.items() for c in v if not any(U.get((d,c[1])) for d in FAM[c[0]])])
def txt(e): return [e['text']]+[e[k]['text'] for k in('opening','rest') if e.get(k)]
def shown(e,c):
    if e['doc_id'] not in FAM[c[0]]: return False
    if any(num(p['label'].split()[-1])==c[1] for p in e.get('provisions') or []): return True
    u=''.join(U.get((d,c[1]),'') for d in FAM[c[0]])
    return any(s[i:i+60] in u for t in txt(e) for s in [sq(t)] for i in range(0,max(1,len(s)-59),7) if len(s[i:i+60])>=min(60,len(u)-2)>20)
R={a:{i:L(f'out_{a}/{i}.json') for i in key} for a in 'BA'}
for nm,qs in(('anywhere',('evidence','further_provisions')),('main list',('evidence',))):
    G={a:{i:{c for c in key[i] if any(shown(e,c) for q in qs for e in R[a][i].get(q) or [])} for i in key} for a in R}
    print(nm,{x:{a:sum(len(G[a][i]) for i in key if i[0]==x) for a in 'BA'} for x in 'on'}); print('  gained',[(i,*sorted(G['A'][i]-G['B'][i])) for i in key if G['A'][i]-G['B'][i]]); print('  LOST',[(i,*sorted(G['B'][i]-G['A'][i])) for i in key if G['B'][i]-G['A'][i]])
sig=lambda r:[(q,e['doc_id'],e['page'],e['text']) for q in('evidence','further_provisions') for e in r.get(q) or []]
print('changed',[i for i in key if sig(R['A'][i])!=sig(R['B'][i])])
for a in 'BA': print(a,'old Act in main list',{x:[i for i in key if i[0]==x and any(e['doc_id'] in OLD for e in R[a][i]['evidence'])] for x in 'on'},'passages',sum(len(sig(R[a][i])) for i in key))
json.dump(key,open('KEY.json','w'))
