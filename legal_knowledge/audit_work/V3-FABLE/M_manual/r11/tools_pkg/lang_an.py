import glob,collections,csv,json
P=collections.defaultdict(dict)
for f in glob.glob('lang/p*.tsv'):
    for l in open(f,encoding='utf-8'):
        d,p,w,g,dv,vis,sh=l.rstrip('\n').split('\t'); P[d][int(p)]=tuple(map(int,(w,g,dv,vis,sh)))
h=collections.Counter(); 
def cls(x):
    w,g,dv,vis,sh=x
    if vis<60: return 'empty'
    if dv>=.3*vis: return 'devanagari'
    if w<8: return 'junk' if vis>=120 else 'empty'
    r=g/w
    return 'english' if r>=.62 and sh<2.2*w else 'junk' if r<.42 or sh>=2.2*w else 'doubtful'
for d in P:
    for p,x in P[d].items():
        if x[0]>=8: h[round(20*x[1]/x[0])/20]+=1
print('share of common words: pages',sorted(h.items()))
C={d:{p:cls(x) for p,x in P[d].items()} for d in P}; print(collections.Counter(c for d in C for c in C[d].values()))
U=collections.defaultdict(list)
for r in csv.DictReader(open('<scratch>/successor/handover_split_units.csv',encoding='utf-8-sig')):
    if r['state'] in('same','gone','changed'): U[r['doc']].append((r['number'],int(r['page'])))
rows=[]
for d,c in C.items():
    n=collections.Counter(c.values()); j=n['junk']+n['devanagari']
    if j and n['english']: u=U.get(d,[]); rows.append((d,len(c),n['english'],n['junk'],n['devanagari'],n['doubtful'],n['empty'],len(u),sum(c.get(p) in('junk','devanagari') for _,p in u)))
print('mixed documents',len(rows),'with provisions',sum(r[7]>0 for r in rows)); 
print('doc|pages|english|junk|devanagari|doubtful|empty|provisions|provisions on unreadable pages')
for r in sorted([r for r in rows if r[7]],key=lambda r:-r[8]): print(*r,sep='|')
def kind(d): return d.split('-')[0]
print('mixed by kind',collections.Counter(kind(r[0]) for r in rows)); print('wholly unreadable',[(d[:50],len(c)) for d,c in C.items() if not any(v in('english','doubtful') for v in c.values()) and any(v in('junk','devanagari') for v in c.values())][:40])
json.dump(C,open('lang/classes.json','w')); json.dump(rows,open('lang/rows.json','w'))
o=[r for r in rows if not r[7] and kind(r[0]) not in('hc','sc','aft')]; print(len(o)); [print(*r[:7],sep='|') for r in sorted(o,key=lambda r:-(r[3]+r[4]))[:45]]
