import json,glob,r5pages_g as G
L={x['Id']:x for x in json.load(open('<scratch>/successor/headprobe/list.json',encoding='utf-8'))}
q={}
def pg(d,p):
    if (d,p) not in q:
        r=G.g(f'/api/documents/{d}/text?from={p}&to={p}'); x=(r.get('pages') or [{}])[0]; q[d,p]=x.get('quotable')
    return q[d,p]
import collections; C=collections.Counter()
for x in L.values():
    a,b=pg(x['DocId'],x['before']['Page']),pg(x['DocId'],x['after']['Page']); C[x['DocId'],'before',a,'after',b]+=1
for k,v in C.items(): print(v,k)
n=bad=0
for f in glob.glob('r7/hd*/*.json'):
    r=json.load(open(f,encoding='utf-8'))
    if 'evidence' not in r: continue
    for l in('evidence','further_provisions'):
        for e in r.get(l) or []:
            if e['doc_type'] in('rules','regulations') and (e['doc_id'].startswith(('rules-army','rules-ent','regulations-army'))):
                for p in {e['page'],*(((e.get(k) or {}).get('page') or e['page']) for k in('opening','rest') if e.get(k))}:
                    n+=1
                    if not pg(e['doc_id'],p): bad+=1; print('NOT QUOTABLE SHOWN',f,e['doc_id'],p)
print('page uses checked',n,'not quotable',bad)
for k in range(1,15):
    r=G.g(f'/api/provision?doc=rules-entitlement-casualty-pensionary-awards-2008&number={k}'); t=r.get('text') if isinstance(r,dict) else None
    v=r.get('provision',{}) if isinstance(r,dict) else {}; print(k,v.get('heading'),'|',v.get('page') or v.get('start_page'),'|',str(t)[:110])
