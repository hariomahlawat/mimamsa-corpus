"""Every added part, in every statute: is there a later provision's heading between the passage and the part? usage: wrongprov.py <answers dir>..."""
import json,glob,re,sys,collections
G=glob.glob('SITE/generations/*/')[0]
S={}
for l in open(G+'records/derived_text.jsonl',encoding='utf-8'): r=json.loads(l); S[r['doc_id'],r['source_copy_sha256']]=r['text_sha256']; S.setdefault(r['doc_id'],r['text_sha256'])
P={}
def pages(d,c):
    k=S.get((d,c),S[d])
    if k not in P: P[k]={int(a):b for a,b in re.findall(r'\[\[page (\d+)\]\]\n?(.*?)(?=\[\[page \d+\]\]|\Z)',open(G+'derived/'+k+'.txt',encoding='utf-8').read(),re.S)}
    return P[k]
norm=lambda t:re.findall(r'[A-Za-z0-9]+',t)
def find(t,words,at=0): 
    m=re.compile(r'[^A-Za-z0-9]+'.join(map(re.escape,words))).search(t,at) if words else None; return m
NUM=re.compile(r'(?m)^[ \t“"\[]*(\d{1,4})\s?[A-Z]{0,2}\s?[.,][ \t]*\n?[ \t]*(?=[A-Z(\[“"])(.{0,50})'); LET=re.compile(r'(?m)^[ \t]*(?:(?i:sir,)|To,?[ \t]*$|(?i:subject\s?:|no\.\s?\S*\d+\S*/\S+|appendix\b|annexure\b|schedule\b|the .{0,12}schedule|chapter [ivxl\d]+|statement of objects))')
def scan(files):
    C=collections.Counter(); seen={}
    for g in files:
        for e in json.load(open(g,encoding='utf-8'))['evidence']:
            x=e.get('passage_end')
            if not x or e['doc_type'] in('judgment','order'): continue
            pg=pages(e['doc_id'],e['copy_sha256']); last=e.get('rest') or e; lp=last.get('page') or e['page']; m=find(pg[lp],norm(last['text'])[-10:]); a=m.end() if m else 0
            own=re.search(r'\d+',x['label'] or ''); own=int(own[0]) if own else None
            for kind,parts in [('completes',x['completes'])]+[('condition',c) for c in x['conditions']]+[('rest',x.get('rest',[]))]:
                for q in parts:
                    C['parts']+=1; w=find(pg[q['page']],norm(q['text'])[:12],a if q['page']==lp else 0)
                    if not w: C['not placed']+=1; continue
                    t=pg[lp][a:w.start()] if q['page']==lp else pg[lp][a:]+'\n'+'\n'.join(pg.get(p,'') for p in range(lp+1,q['page']))+'\n'+pg[q['page']][:w.start()]
                    t+='\n'+q['text']; h=[(int(z[1]),z[2]) for z in NUM.finditer(t)]
                    bad=[z for z in h if own is None or z[0]!=own]; l=LET.search(t)
                    if bad or l: seen.setdefault((e['doc_id'],x['label'],e['page']),[]).append((kind,q['page'],q['text'][:45],bad[:2],l[0].strip() if l else ''))
    return C,seen
if __name__=='__main__':
    for d in sys.argv[1:]:
        C,s=scan(sorted(glob.glob(d+'/[!_]*.json'))); print('==',d,dict(C),'provisions to look at',len(s))
        for k,v in s.items(): print(k,len(v),v[0])
