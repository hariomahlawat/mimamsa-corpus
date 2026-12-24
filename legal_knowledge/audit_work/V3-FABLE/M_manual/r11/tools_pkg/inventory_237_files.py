"""Independent check of INVENTORY_237.csv: read the pre-correction library's text store directly, not the service."""
import sqlite3,json,re,csv,collections,glob
p=glob.glob('<scratch>/r11-site-5393/app-work/text-store/*/text.sqlite')[0]; c=sqlite3.connect('file:'+p+'?mode=ro',uri=True)
E=json.load(open('<scratch>/r11-eval/text_corrections_next_build.json',encoding='utf-8'))['entries']; D=collections.defaultdict(dict)
for e in E: D[e['doc_id']][int(e['page'])]=e
O={r['doc_id']:r for r in csv.DictReader(open('<scratch>/r11-eval/INVENTORY_237.csv',encoding='utf-8-sig'))}
W=lambda t:[w.lower() for w in re.findall(r'[A-Za-z]{3,}',t)]; N=lambda t:re.findall(r'\d+',t)
def grp(d): return 'Rules 2023' if 'compensation' in d or d.endswith('2023') and 'entitle' in d else 'Rules 2008' if 'entitle' in d else 'letters' if d.startswith('xorder') else 'Army Rules notif.' if d.startswith(('notification','rules')) else 'Guwahati' if d.startswith('aft-guw') else 'HC/SC' if d[:2] in('hc','sc') else d.split('-')[0]
G=collections.defaultdict(collections.Counter); diff=[]; meth=collections.Counter(); worst=[]
for d,P in D.items():
    g=G[grp(d)]; g['docs']+=1; r=c.execute('select di,quoting_permitted from docs where doc_id=?',(d,)).fetchone()
    if not r: g['ABSENT']+=1; diff.append((d,'absent')); continue
    b=c.execute('select bytes from texts where di=?',(r[0],)).fetchone()[0]; pg={x[0]:x for x in c.execute('select page,byte_start,byte_len,method,low_confidence from pages where di=?',(r[0],))}
    empty=0; sh=[]
    for n,e in P.items():
        x=pg.get(n); t=b[x[1]:x[1]+x[2]].decode('utf-8','replace') if x else ''; g['pages']+=1; g['page not listed']+=not x; empty+=not W(t); meth[(grp(d),x[3] if x else None,x[4] if x else None)]+=1
        a=collections.Counter(N(t)); q=collections.Counter(N(e['corrected_text'])); lost=sum((q-a).values()); g['numbers']+=sum(q.values()); g['numbers lost']+=lost; g['pages, a number differs']+=lost>0
        s=set(W(t)); w=W(e['corrected_text']); sh.append(sum(z in s for z in w)/len(w) if w else 1)
        neg=collections.Counter(z for z in w if z in('not','only','provided','except','unless')); g['pages, a limiting word missing']+=sum((neg-collections.Counter(W(t))).values())>0
    g['no words']+=empty; g['quoting docs']+=r[1]; o=O.get(d)
    if not o or int(o['pages_with_no_words'] or 0)!=empty or int(o['corrected_pages'])!=len(P) or abs(float(o['average_share_of_words_searchable'])-sum(sh)/len(sh))>.02: diff.append((d,empty,o and o['pages_with_no_words'],round(sum(sh)/len(sh),2),o and o['average_share_of_words_searchable']))
for k,v in G.items(): print(k,dict(v))
print('differences from the inventory',len(diff),diff[:12]); print(sorted(meth.items(),key=str))
