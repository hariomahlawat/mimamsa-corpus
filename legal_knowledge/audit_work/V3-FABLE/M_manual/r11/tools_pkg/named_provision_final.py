"""C1, marks fixed 24 Dec: (gap) provisions whose next number the library lacks, their ends; (names) look-alike and shortened names. usage: npfinal.py gap <part> <of> | names"""
import sys; av=sys.argv[1:]; sys.argv=['x','2']; s=open('npB.py',encoding='utf-8').read(); exec(s.split('A=[]')[0]); exec(s[s.index('def ask'):s.index('def one')])
import csv
if av[0]=='gap':
    M={**{d:v[0] for d,v in D.items()},'rules-army-rules-1954':'Army Rule {}','act-crpc-1973':'section {} of the CrPC 1973','rules-aft-act2007':None,'act-evidence-1872':None,'regs-the-navy-pension-regulations-1964':'regulation {} of the Navy (Pension) Regulations 1964','regs-regulations-for-the-navy-part-ii':'regulation {} of the Regulations for the Navy Part II','rules-aft-procedure-investigation-rules-2008':'rule {} of the Armed Forces Tribunal (Procedure for Investigation of Misbehaviour or Incapacity of Chairperson and other Members) Rules 2008'}
    U=collections.defaultdict(set)
    for r in csv.DictReader(open('<scratch>/successor/handover_split_units.csv',encoding='utf-8-sig')):
        z=re.match(r'\d+',r['number'])
        if r['state'] in('same','gone','changed') and z: U[r['doc']].add(int(z[0]))
    L=[(d,n,f.format(n)) for d,f in M.items() if f and d in U for n in sorted(U[d]) if n+1 not in U[d] and n<max(U[d])]
    i,k=int(av[1]),int(av[2]); L=L[i::k]; C=collections.Counter()
    def go(a):
        r=ask('What does '+a[2]+' say?'); return a,r
    with ThreadPoolExecutor(3) as x: R=list(x.map(go,L))
    for (d,n,x),r in R:
        E=r.get('evidence') or []; C['asked']+=1
        if not E or E[0]['doc_id']!=d: C['first from elsewhere']+=1; print('ELSEWHERE',d[:28],n,(E[0]['doc_id'][:30],E[0]['text'][:50]) if E else None,str(r.get('named_missing'))[:120]); continue
        e=E[0]; t=((e.get('opening') or {}).get('text') or '')+e['text']+'\n'+((e.get('rest') or {}).get('text') or '')
        late=[z for q in range(n+1,n+4) for z in re.finditer(r'(?<![\d./(])'+str(q)+r'[A-Z]?\s?[.\]):—–-]\s*(?=[A-Z“"\[(—–-])',t) if z.start()>25]
        if late: C['next number inside']+=1
        print('NEXT?' if late else 'end  ',d[:24],n,'|',re.sub(r'\s+',' ',t[late[0].start()-20:late[0].start()+70]) if late else '...'+re.sub(r'\s+',' ',t[-95:]))
    print(dict(C))
else:
    NO=['rule 7 of the Air Force Rules','rule 22 of the Air Force Rules 1969','section 39 of the Border Security Force Act 1968','section 10 of the Territorial Army Act 1948','rule 13 of the Territorial Army Rules','section 45 of the Coast Guard Act 1978','section 30 of the Assam Rifles Act 2006','regulation 40 of the Navy (Discipline and Miscellaneous Provisions) Regulations 1965','rule 14 of the CCS (CCA) Rules 1965','section 9 of the National Cadet Corps Act','rule 11 of the Border Security Force Rules','section 41 of the Indian Army Act 1911','section 22 of the Administrative Tribunals Act 1985','regulation 16 of the Pension Regulations for the Air Force 1961','para 349 of the Regulations for the Air Force 1964','rule 6 of the Army and Air Force Rules','section 5 of the Armed Forces (Special Powers) Act 1958','rule 15 of the Central Armed Police Forces Rules','section 39 of the Army Act of Pakistan','para 349 of the Defence Service Regulations for the Navy','section 39 of the Foreign Army Act 1950','para 333 of Volume III of DSR','rule 10 of the Army Act (Leave) Rules']
    YES=[('section 39 of the Indian Army Act','act-army-1950'),('section 39 of the Army Act for JCOs and OR','act-army-1950'),('rule 7 of the AFT Procedure Rules','rules-aft-procedure-rules-2008'),('section 39 AA','act-army-1950'),('AR 22','rules-army-rules-1954'),('Rule 22 AR 1954','rules-army-rules-1954'),('s. 125 Army Act','act-army-1950'),('BNSS 521','act-bnss-2023'),('AFT Act s 22','act-armed-forces-tribunal-2007'),('DSR 364','regulations-army-1987-vol-1'),('para 364 Regs for the Army','regulations-army-1987-vol-1'),('section 8 of the Army and Air Force (Disposal of Private Property) Act','act-army-af-disposal-private-property-1950'),('section 65 of the Air Force Act','act-air-force-1950'),('section 84 of the Navy Act','act-navy-1957'),('IPC 302','act-ipc-1860'),('rule 5 Entitlement Rules 2008','rules-entitlement-casualty-pensionary-awards-2008'),('Army Act section 39 and Army Rule 22','act-army-1950'),('rule 22 of the Army Rules, not the Air Force Rules','rules-army-rules-1954')]
    for q in NO:
        r=ask('What does '+q+' say?'); E=r.get('evidence') or []; nm=str(r.get('named_missing') or r.get('not_held') or ''); print('NO ',q,'| notice',bool(nm),'|',(E[0]['doc_id'][:40],re.sub(r'\s+',' ',E[0]['text'])[:45]) if E else None,'|',nm[:170])
    for q,d in YES:
        r=ask('What does '+q+' say?'); E=r.get('evidence') or []; k=re.findall(r'\d+',re.sub(r'\b(19|20)\d\d\b','',q))[0]; ok=bool(E) and E[0]['doc_id']==d and re.match(r'\W{0,3}(\d\[)?'+k+r'\b',E[0]['text']); print('YES' if ok else 'YES FAILS',q,'|',(E[0]['doc_id'][:36],re.sub(r'\s+',' ',E[0]['text'])[:50]) if E else None,'| notice',str(r.get('named_missing') or r.get('not_held') or '')[:140])
