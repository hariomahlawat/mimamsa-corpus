import json,re,sys; sys.path.insert(0,'<scratch>/night25'); from tasks import TASKS
O='<scratch>/night25/ux_out/'
def full(e):
    t=e.get('text') or ''; 
    for k in('opening','rest','provision_rest'):
        o=e.get(k)
        if isinstance(o,dict): t+='\n'+(o.get('text') or '')+'\n'.join(p.get('text') or '' for p in o.get('parts',[]))
    return t
def has(e,doc,n):
    if not e['doc_id'].startswith(doc): return False
    if n is None: return True
    return any(re.search(r'\b%s$'%n,p['label']) for p in e.get('provisions') or []) or bool(re.search(r'(?m)(^|\n|\[)\s*%s\s*[\.\n]'%n,full(e)[:4000]))
J=[]
for u,who,q,need in TASKS:
    a=json.load(open(O+u+'.json',encoding='utf-8')); M=a['evidence']; F=a['further_provisions'] or []; print(f"\n{u} [{who}] {q}  pack={'yes' if a.get('pack') else 'NO'}")
    for i,e in enumerate(M): print('   ',e['ref'],e['doc_id'][:44],'p',e['page'],[p['label'] for p in e.get('provisions') or []],repr((e['text'] or '')[:75]), len((e['text'] or '').split()))
    if F: print('    further:',[(e['doc_id'][:22],[p['label'] for p in e.get('provisions') or []]) for e in F])
    L=(a.get('remedy_links') or [])+(a.get('also_close') or [])
    miss=0; und=0
    for doc,n,w,c,why in need:
        m=[i for i,e in enumerate(M) if has(e,doc,n)]; f=[i for i,e in enumerate(F) if has(e,doc,n)]; l=[x for x in L if x['doc_id'].startswith(doc) and (n is None or x['number']==str(n))]
        st='main%d'%(m[0]+1) if m else 'further' if f else 'link' if l else 'ABSENT'
        e=M[m[0]] if m else F[f[0]] if f else None; ws='' if not w or not e else ('words on page' if w in ' '.join((e['text'] or '').split()) else 'words one click' if w in ' '.join(full(e).split()) else 'WORDS NOT THERE')
        print('      need',c,doc[:20],n,why,'->',st,ws)
        if c=='C': miss+= st in('ABSENT','link'); und+= st=='further'
    J.append((u,miss,und)); 
print(J)
