import json,re,collections,glob,os
HD=re.compile(r'^\W*(?:\d{1,4}[A-Z]{0,2}\s?[.\-–)]|\(?[ivxIVX]+[.)])\s*[A-Z][^\n]{2,110}$')
S=[('80','tr_N5'),('48/n','svc2/n_v5'),('18','svc2/s_v5'),('q','part1/q_off'),('b','part1/b_off'),('nc','nc/case_r6')]
tot=collections.Counter(); ex={}
for lab,d in S:
    fs=[f for f in glob.glob(d+'/*.json')]; c=collections.Counter()
    for f in fs:
        r=json.load(open(f,encoding='utf-8'))
        if not isinstance(r,dict): continue
        for l in('evidence','further_provisions'):
            for e in r.get(l) or []:
                if e.get('doc_type')=='judgment': continue
                c['law']+=1; L=[x.strip() for x in e['text'].strip().split('\n') if x.strip()]
                if not L: continue
                last=L[-1]; one=len(L)==1 and len(L[0])<90
                k='only heading' if one and HD.match(L[0]) and not re.search(r'[a-z]\.$',L[0]) else 'ends with next heading' if len(L)>1 and HD.match(last) and len(last)<110 and not re.search(r'[;,]$|[a-z)]\.$',last) else None
                if k: c[k]+=1; tot[k,e['doc_id']]+=1; ex.setdefault((k,e['doc_id'],e['page'],last[:80]),os.path.basename(f))
    print(lab,len(fs),dict(c))
for k,v in tot.most_common(25): print(v,k)
for k,v in list(ex.items())[:45]: print(k,v)
